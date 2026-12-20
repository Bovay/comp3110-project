"""5-step line tracking across two versions of a file (based on LHDiff).

1. Normalize lines, split identifiers, and build surrounding context (`filedata`).
2. Lock obvious unchanged code blocks with `SequenceMatcher`.
3. Shortlist top-k candidates with 64-bit SimHash if there are many unmatched lines.
4. Score candidates (Levenshtein content + TF-IDF cosine context) and match 1-to-1 with Hungarian.
5. Check for merged lines (many-to-1) and split lines (1-to-many).
"""

from difflib import SequenceMatcher
from pathlib import Path
import re
import numpy as np
from rapidfuzz.distance import Levenshtein
from scipy.optimize import linear_sum_assignment

from filedata import FileData, build_file_data, compute_tfidf_vectors, get_simhash

DEFAULT_THRESHOLD = 0.47
DEFAULT_WINDOW = 5
CONTENT_WEIGHT = 0.50
CONTEXT_WEIGHT = 0.50
CANDIDATE_K = 30
MAX_CONTENT_DIST = 0.65
MAX_SPLIT_SPAN = 6
MIN_SPLIT_LINE_LEN = 12
MIN_SINGLE_ANCHOR_LEN = 14
MIN_MERGE_IMPROVEMENT = 0.05

COMMENT_PREFIX = re.compile(r"^(?://|/\*|\*(?:\s|\*|$)|#(?:\s|$))")


def is_substantive(norm_line: str) -> bool:
    """Return True if the line contains at least one letter or digit (not just braces/punctuation)."""
    return any(ch.isalnum() for ch in norm_line)


def is_comment(norm_line: str) -> bool:
    """Return True if the line looks like a single-line or block comment."""
    return bool(COMMENT_PREFIX.match(norm_line))


def cosine_distance(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    """Measure how different two normalized context vectors are (0 = identical, 1 = no overlap)."""
    if not vec_a or not vec_b:
        return 0.5
    dot = sum(weight * vec_b.get(tok, 0.0) for tok, weight in vec_a.items())
    return max(0.0, 1.0 - min(1.0, dot))


def content_distance(old_norm: str, new_norm: str) -> float:
    """Compare two cleaned lines by edit distance, blocking blank/punctuation mismatches."""
    if not old_norm and not new_norm:
        return 0.0
    if not old_norm or not new_norm:
        return 1.0
    if is_substantive(old_norm) != is_substantive(new_norm):
        return 1.0
    return Levenshtein.normalized_distance(old_norm, new_norm)


def find_unchanged_anchors(old_data: FileData, new_data: FileData) -> dict[int, int]:
    """Step 2: Lock matching unchanged blocks upfront using SequenceMatcher."""
    old_norms = [old_data.norm_lines[k] for k in old_data.keys]
    new_norms = [new_data.norm_lines[k] for k in new_data.keys]
    anchors: dict[int, int] = {}

    # autojunk=False stops difflib from ignoring common lines in larger files.
    matcher = SequenceMatcher(None, old_norms, new_norms, autojunk=False)
    for block in matcher.get_matching_blocks():
        if block.size == 0:
            continue

        substantive: list[int] = []
        for offset in range(block.size):
            if is_substantive(old_norms[block.a + offset]):
                substantive.append(offset)

        # Anchor multi-line code blocks, or single long code lines (skip lone braces like '}').
        if len(substantive) >= 2:
            for offset in range(block.size):
                anchors[old_data.keys[block.a + offset]] = new_data.keys[block.b + offset]
        elif len(substantive) == 1:
            offset = substantive[0]
            if len(old_norms[block.a + offset]) >= MIN_SINGLE_ANCHOR_LEN:
                anchors[old_data.keys[block.a + offset]] = new_data.keys[block.b + offset]

    return anchors


def get_candidate_lines(
    old_data: FileData,
    new_data: FileData,
    old_line: int,
    unmatched_new: list[int],
    candidate_k: int = CANDIDATE_K,
) -> list[int]:
    """Step 3: Shortlist the top-k closest new lines using 64-bit SimHash Hamming distance."""
    if len(unmatched_new) <= candidate_k:
        return unmatched_new

    old_ctnt, old_ctxt = get_simhash(old_data, old_line)
    scored: list[tuple[float, int]] = []
    for new_line in unmatched_new:
        new_ctnt, new_ctxt = get_simhash(new_data, new_line)
        d_ctnt = (old_ctnt ^ new_ctnt).bit_count() / 64.0
        d_ctxt = (old_ctxt ^ new_ctxt).bit_count() / 64.0
        score = CONTENT_WEIGHT * d_ctnt + CONTEXT_WEIGHT * d_ctxt
        scored.append((score, new_line))

    scored.sort()
    return [line_no for _, line_no in scored[:candidate_k]]


def match_unmatched_lines(
    old_data: FileData,
    new_data: FileData,
    unmatched_old: list[int],
    unmatched_new: list[int],
    threshold: float,
) -> dict[int, int]:
    """Step 4: Score candidate pairs and find the best 1-to-1 matching via Hungarian."""
    n_old, n_new = len(unmatched_old), len(unmatched_new)
    if n_old == 0:
        return {}
    if n_new == 0:
        return {line: -1 for line in unmatched_old}

    new_col_index = {line: col for col, line in enumerate(unmatched_new)}

    # Extra dummy columns cost `threshold` so anything worse than threshold maps to -1 (deleted).
    cost_matrix = np.ones((n_old, n_new + n_old), dtype=np.float64)
    cost_matrix[:, n_new:] = threshold

    for row, old_line in enumerate(unmatched_old):
        old_norm = old_data.norm_lines[old_line]
        old_is_comment = is_comment(old_norm)
        old_is_substantive = is_substantive(old_norm)
        old_vec = old_data.context_vectors[old_line]
        candidates = get_candidate_lines(old_data, new_data, old_line, unmatched_new)

        for new_line in candidates:
            new_norm = new_data.norm_lines[new_line]
            # Never match blank lines to non-blank lines, or comments to code lines.
            if bool(old_norm) != bool(new_norm):
                continue
            if old_is_comment != is_comment(new_norm):
                continue

            text_dist = content_distance(old_norm, new_norm)
            if text_dist > MAX_CONTENT_DIST:
                continue

            new_vec = new_data.context_vectors[new_line]
            # If neither line has any neighbor context (e.g. a 1-line file), fall back to text distance.
            if not old_vec and not new_vec:
                ctx_dist = text_dist
            else:
                ctx_dist = cosine_distance(old_vec, new_vec)

            # Punctuation-only lines (like '}') have no unique text, so judge them by context alone.
            if old_norm and not old_is_substantive:
                score = ctx_dist
            else:
                score = CONTENT_WEIGHT * text_dist + CONTEXT_WEIGHT * ctx_dist
            cost_matrix[row, new_col_index[new_line]] = score

    rows, cols = linear_sum_assignment(cost_matrix)
    matchings: dict[int, int] = {}
    for row, col in zip(rows, cols):
        old_line = unmatched_old[row]
        if col < n_new and cost_matrix[row, col] < threshold:
            matchings[old_line] = unmatched_new[col]
        else:
            matchings[old_line] = -1
    return matchings


def greedy_concat(
    target_norm: str,
    data: FileData,
    start_line: int,
    available: set[int],
) -> tuple[list[int], float, float]:
    """Glue consecutive available lines together while edit distance keeps dropping."""
    target_is_comment = is_comment(target_norm)
    group = [start_line]
    text = data.norm_lines[start_line]
    cur_dist = Levenshtein.normalized_distance(target_norm, text)
    best_single = cur_dist

    max_line = min(start_line + MAX_SPLIT_SPAN, data.num_lines + 1)
    for next_line in range(start_line + 1, max_line):
        if next_line not in available:
            break
        next_norm = data.norm_lines[next_line]
        if not next_norm:
            continue
        if is_comment(next_norm) != target_is_comment:
            break

        # Stop as soon as adding another line makes the combined string worse, not better.
        joined_text = f"{text} {next_norm}"
        joined_dist = Levenshtein.normalized_distance(target_norm, joined_text)
        if joined_dist >= cur_dist:
            break

        group.append(next_line)
        text = joined_text
        cur_dist = joined_dist
        single_dist = Levenshtein.normalized_distance(target_norm, next_norm)
        if single_dist < best_single:
            best_single = single_dist

    return group, cur_dist, best_single


def find_best_concat(
    target_norm: str,
    target_vec: dict[str, float],
    seq_data: FileData,
    available: set[int],
    threshold: float,
) -> list[int] | None:
    """Find the best run of 2 or more consecutive available lines matching target_norm."""
    target_is_comment = is_comment(target_norm)
    best_score: float | None = None
    best_group: list[int] | None = None

    for start in sorted(available):
        start_norm = seq_data.norm_lines[start]
        if not start_norm or is_comment(start_norm) != target_is_comment:
            continue
        group, dist, best_single = greedy_concat(target_norm, seq_data, start, available)
        if len(group) < 2 or dist > best_single - MIN_MERGE_IMPROVEMENT:
            continue
        ctx_dist = cosine_distance(target_vec, seq_data.context_vectors[group[0]])
        score = CONTENT_WEIGHT * dist + CONTEXT_WEIGHT * ctx_dist
        if score < threshold and (best_score is None or score < best_score):
            best_score = score
            best_group = group

    return best_group


def extend_merged_group(
    seed_old: int,
    new_norm: str,
    old_data: FileData,
    unmatched_old: set[int],
) -> tuple[list[int], float, float]:
    """Expand a matched old line left/right into adjacent unmatched lines while distance drops."""
    target_is_comment = is_comment(new_norm)
    group = [seed_old]
    cur_dist = Levenshtein.normalized_distance(old_data.norm_lines[seed_old], new_norm)
    best_single = cur_dist

    for _ in range(MAX_SPLIT_SPAN):
        candidates: list[list[int]] = []
        left = group[0] - 1
        right = group[-1] + 1

        if left in unmatched_old:
            left_norm = old_data.norm_lines[left]
            if left_norm and is_comment(left_norm) == target_is_comment:
                candidates.append([left] + group)

        if right in unmatched_old:
            right_norm = old_data.norm_lines[right]
            if right_norm and is_comment(right_norm) == target_is_comment:
                candidates.append(group + [right])

        best_group: list[int] | None = None
        best_dist = cur_dist
        for candidate in candidates:
            joined = " ".join(old_data.norm_lines[k] for k in candidate)
            dist = Levenshtein.normalized_distance(joined, new_norm)
            if dist < best_dist:
                best_group = candidate
                best_dist = dist

        if best_group is None:
            break
        group = best_group
        cur_dist = best_dist

    return group, cur_dist, best_single


def resolve_splits_and_merges(
    old_data: FileData,
    new_data: FileData,
    matchings: dict[int, int],
    anchors: dict[int, int],
    threshold: float,
) -> dict[int, int]:
    """Step 5: Detect many-to-1 line merges and 1-to-many line splits."""
    updated = dict(matchings)
    anchored_old = set(anchors.keys())
    anchored_new = set(anchors.values())

    # Build reverse map of non-anchored 1-to-1 matches and collect leftover unmatched lines.
    matched_new_to_old: dict[int, int] = {}
    unmatched_old: set[int] = set()
    for old_line in old_data.keys:
        if old_line in anchored_old:
            continue
        new_line = updated[old_line]
        if new_line == -1:
            unmatched_old.add(old_line)
        else:
            matched_new_to_old[new_line] = old_line

    # try expanding matched lines if adjacent old lines got merged into them
    for new_line, seed_old in matched_new_to_old.items():
        new_norm = new_data.norm_lines[new_line]
        if len(new_norm) < MIN_SPLIT_LINE_LEN or not old_data.norm_lines[seed_old]:
            continue
        group, cur_dist, best_single = extend_merged_group(seed_old, new_norm, old_data, unmatched_old)
        # Only accept a merge if combining the lines beats a single line by at least 0.05.
        if len(group) >= 2 and cur_dist <= best_single - MIN_MERGE_IMPROVEMENT:
            ctx_dist = cosine_distance(old_data.context_vectors[group[0]], new_data.context_vectors[new_line])
            if CONTENT_WEIGHT * cur_dist + CONTEXT_WEIGHT * ctx_dist < threshold:
                for old_line in group:
                    updated[old_line] = new_line
                    unmatched_old.discard(old_line)

    # check for consecutive unmatched old lines that merged into an unmatched new line
    unmatched_new: set[int] = set()
    for new_line in new_data.keys:
        if new_line not in anchored_new and new_line not in matched_new_to_old:
            unmatched_new.add(new_line)

    for new_line in sorted(unmatched_new):
        new_norm = new_data.norm_lines[new_line]
        if len(new_norm) < MIN_SPLIT_LINE_LEN:
            continue
        group = find_best_concat(
            new_norm, new_data.context_vectors[new_line], old_data, unmatched_old, threshold
        )
        if group is not None:
            for old_line in group:
                updated[old_line] = new_line
                unmatched_old.discard(old_line)
            unmatched_new.discard(new_line)

    # check for one old line split across multiple new lines
    for old_line in sorted(unmatched_old):
        old_norm = old_data.norm_lines[old_line]
        if len(old_norm) < MIN_SPLIT_LINE_LEN:
            continue
        group = find_best_concat(
            old_norm, old_data.context_vectors[old_line], new_data, unmatched_new, threshold
        )
        if group is not None:
            updated[old_line] = group[0]
            for new_line in group:
                unmatched_new.discard(new_line)

    return updated


def run_line_tracker(
    old_file_path: str | Path,
    new_file_path: str | Path,
    threshold: float | None = None,
    window: int | None = None,
) -> dict[int, int]:
    """Track line correspondences from old_file_path to new_file_path (1-based, -1 if deleted)."""
    if threshold is None:
        threshold = DEFAULT_THRESHOLD
    if window is None:
        window = DEFAULT_WINDOW

    old_data = build_file_data(old_file_path, int(window))
    new_data = build_file_data(new_file_path, int(window))

    # lock obvious unchanged blocks first so we only match the changed/moved lines
    anchors = find_unchanged_anchors(old_data, new_data)
    anchored_new = set(anchors.values())
    unmatched_old = [k for k in old_data.keys if k not in anchors]
    unmatched_new = [k for k in new_data.keys if k not in anchored_new]

    # score remaining lines (TF-IDF context + SimHash shortlist) and solve 1-to-1 with Hungarian
    old_data.context_vectors, new_data.context_vectors = compute_tfidf_vectors(
        old_data.context_weights, new_data.context_weights, unmatched_old, unmatched_new
    )
    matched_remainder = match_unmatched_lines(
        old_data, new_data, unmatched_old, unmatched_new, float(threshold)
    )

    matchings: dict[int, int] = {}
    for old_line in old_data.keys:
        if old_line in anchors:
            matchings[old_line] = anchors[old_line]
        else:
            matchings[old_line] = matched_remainder.get(old_line, -1)

    # handle lines that were merged together or split across multiple lines
    return resolve_splits_and_merges(old_data, new_data, matchings, anchors, float(threshold))
