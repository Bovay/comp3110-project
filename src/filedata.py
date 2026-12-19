"""Helpers for reading files, cleaning lines, splitting identifiers, and building context vectors."""

from collections import Counter
from dataclasses import dataclass, field
import math
from pathlib import Path
import re
from simhash import Simhash

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]+|[^\w\s]")
CAMEL_PATTERN = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\d|$)|[0-9]+")


def read_file(file_path: str | Path) -> dict[int, str]:
    """Read a source file into a 1-indexed dictionary of stripped lines."""
    path = Path(file_path).expanduser()
    with path.open("r", encoding="utf-8", errors="replace") as f:
        return {idx: line.strip() for idx, line in enumerate(f, start=1)}


def normalize_line(line: str) -> str:
    """Collapse whitespace and convert a line to lowercase (LHDiff Step 1)."""
    return " ".join(line.split()).lower()


def tokenize_line(line: str) -> list[str]:
    """Split a line into lowercase words, camelCase/snake_case sub-words, and symbols."""
    tokens: list[str] = []
    for raw in TOKEN_PATTERN.findall(" ".join(line.split())):
        if not (raw[0].isalnum() or raw[0] == "_"):
            tokens.append(raw)
            continue

        # Keep the full identifier plus any sub-words so partial renames still share tokens.
        tokens.append(raw.lower())
        parts: list[str] = []
        for segment in raw.split("_"):
            if not segment:
                continue
            pieces = CAMEL_PATTERN.findall(segment)
            if pieces:
                for piece in pieces:
                    parts.append(piece.lower())
            else:
                parts.append(segment.lower())
        if len(parts) > 1:
            tokens.extend(parts)
    return tokens


def build_context(
    keys: list[int],
    tokens: dict[int, list[str]],
    window: int,
) -> tuple[dict[int, list[str]], dict[int, dict[str, float]]]:
    """Collect tokens within +/- window lines, giving closer neighbors higher weight."""
    context_tokens: dict[int, list[str]] = {}
    context_weights: dict[int, dict[str, float]] = {}
    total = len(keys)

    for pos, line_no in enumerate(keys):
        neighbor_tokens: list[str] = []
        weights: dict[str, float] = {}
        start = max(0, pos - window)
        end = min(total, pos + window + 1)

        for other_pos in range(start, end):
            if other_pos == pos:
                continue
            other_toks = tokens[keys[other_pos]]
            if not other_toks:
                continue
            neighbor_tokens.extend(other_toks)
            # Neighboring lines 1 away get weight 0.5, 2 away get 0.33, etc.
            decay = 1.0 / (1.0 + abs(other_pos - pos))
            for tok in other_toks:
                weights[tok] = weights.get(tok, 0.0) + decay

        context_tokens[line_no] = neighbor_tokens
        context_weights[line_no] = weights

    return context_tokens, context_weights


def to_tfidf_unit_vector(doc: dict[str, float], idf: dict[str, float]) -> dict[str, float]:
    """Scale term weights by IDF and normalize to unit length so dot product equals cosine."""
    vec: dict[str, float] = {}
    squared_sum = 0.0
    for term, weight in doc.items():
        if weight <= 0:
            continue
        # log1p dampens repeated words; multiplying by IDF boosts rare clue words.
        val = math.log1p(weight) * idf.get(term, 1.0)
        vec[term] = val
        squared_sum += val * val

    if squared_sum == 0.0:
        return {}
    norm = math.sqrt(squared_sum)
    return {term: val / norm for term, val in vec.items()}


def compute_tfidf_vectors(
    old_ctx: dict[int, dict[str, float]],
    new_ctx: dict[int, dict[str, float]],
    old_lines: list[int],
    new_lines: list[int],
) -> tuple[dict[int, dict[str, float]], dict[int, dict[str, float]]]:
    """Turn line context weights into normalized TF-IDF vectors for cosine comparison."""
    all_docs = list(old_ctx.values()) + list(new_ctx.values())
    num_docs = max(1, len(all_docs))

    # Count how many lines in both files mention each token so common boilerplate gets lower weight.
    doc_freq: Counter[str] = Counter()
    for doc in all_docs:
        doc_freq.update(doc.keys())

    # Rare tokens get a higher IDF score than common ones like '{' or 'return'.
    idf = {
        term: math.log((1.0 + num_docs) / (1.0 + freq)) + 1.0
        for term, freq in doc_freq.items()
    }

    old_vecs = {line_no: to_tfidf_unit_vector(old_ctx[line_no], idf) for line_no in old_lines}
    new_vecs = {line_no: to_tfidf_unit_vector(new_ctx[line_no], idf) for line_no in new_lines}
    return old_vecs, new_vecs


@dataclass
class FileData:
    lines: dict[int, str]
    norm_lines: dict[int, str]
    tokens: dict[int, list[str]]
    context_tokens: dict[int, list[str]]
    context_weights: dict[int, dict[str, float]]
    context_vectors: dict[int, dict[str, float]] = field(default_factory=dict)
    simhashes: dict[int, tuple[int, int]] = field(default_factory=dict)

    @property
    def keys(self) -> list[int]:
        return list(self.lines.keys())

    @property
    def num_lines(self) -> int:
        return len(self.lines)


def get_simhash(data: FileData, line_no: int) -> tuple[int, int]:
    """Compute (and save) the 64-bit SimHash fingerprints for a line and its context."""
    if line_no not in data.simhashes:
        content_hash = 0
        if data.tokens[line_no]:
            content_hash = Simhash(data.tokens[line_no]).value

        context_hash = 0
        if data.context_tokens[line_no]:
            context_hash = Simhash(data.context_tokens[line_no]).value

        data.simhashes[line_no] = (content_hash, context_hash)
    return data.simhashes[line_no]


def build_file_data(file_path: str | Path, window: int) -> FileData:
    """Load and preprocess a file into normalized lines, tokens, and context weights."""
    lines = read_file(file_path)
    keys = list(lines.keys())
    norm_lines = {k: normalize_line(lines[k]) for k in keys}
    tokens = {k: tokenize_line(lines[k]) for k in keys}
    context_tokens, context_weights = build_context(keys, tokens, window)

    return FileData(
        lines=lines,
        norm_lines=norm_lines,
        tokens=tokens,
        context_tokens=context_tokens,
        context_weights=context_weights,
    )
