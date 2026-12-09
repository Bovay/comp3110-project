from pathlib import Path # needed to read a path in read_file
from dataclasses import dataclass
from filedata import FileData
from simhash import Simhash # CONTENT similarity between two lines
from scipy.optimize import linear_sum_assignment
from rapidfuzz.distance import Levenshtein
import re

"""
Matches lines between two file versions using weighted content and context
similarity (0.6 and 0.4 by default).

Args:
    old_file_path: Path to the original file.
    new_file_path: Path to the updated file.
    threshold: Maximum acceptable matching distance.
    window: Number of surrounding lines used for context similarity.

Returns:
    A dictionary mapping original line numbers to their corresponding new
    line numbers, or -1 if no suitable match is found.

Note:
    Similarity is measured using 64-bit SimHash Hamming distance (0 = identical,
    64 = maximally dissimilar).
"""
def get_similarities(old_data: FileData, new_data: FileData,  
threshold:int, formula:dict) -> tuple[dict[int, int], list[list[float]]]:

    candidate_matches = [
        [64] * (new_data.num_lines + old_data.num_lines)
        for _ in range(old_data.num_lines)
    ]

    for i in old_data.lines.keys():
        old_ctnt, old_ctxt = old_data.sim[i]
        for j in new_data.lines.keys():
            new_ctnt, new_ctxt = new_data.sim[j]

            total_ctnt = old_ctnt.distance(new_ctnt)
            total_ctxt = old_ctxt.distance(new_ctxt)

            # "formula" is passed as an argument to the function
            total_distance = formula["Content Coefficient"] * total_ctnt + formula["Context Coefficient"] * total_ctxt
            candidate_matches[old_data.positions[i]][new_data.positions[j]] = total_distance

    row_ind, col_ind = linear_sum_assignment(candidate_matches)

    matchings = {}

    for row, col in zip(row_ind, col_ind):
        old_line = old_data.keys[row]

        if col < new_data.num_lines:
            distance = candidate_matches[row][col]

            if distance < threshold:
                new_line = new_data.keys[col]
                matchings[old_line] = new_line
            else:
                matchings[old_line] = -1
        else:
            matchings[old_line] = -1

    return matchings, candidate_matches


# Gets lines that were unmatched in the old file
def get_unmatched(matchings: dict[int, int]):
    old_unmatched = [
        old for old, new in matchings.items() if new == -1
    ]

    return old_unmatched


def resolve_line_splits(old_data: FileData, new_data: FileData, unmatched: list[int], threshold:int = 17, leven_threshold: int = 0.10,max_merge_size:int = 10) -> dict[int, int]:

    candidates = []

    for old_line in unmatched:
        line_combined = [old_line]
        combined = old_data.lines[old_line]
        line_split = {
            "old_lines": line_combined,
            "concat" : combined,
            "new_line": -1,
            "distance": float("inf")
        }

        for i in range(old_line + 1, min(old_line + max_merge_size, old_data.num_lines + 1)):
            
            combined += old_data.lines[i]
            line_combined.append(i)

            best_distance = (None, float("inf"));

            if len(combined) < 20: # If there is less than 30 characters, not enough to constitute a merge
                continue

            combined_hash = Simhash(combined)

            for j in new_data.lines.keys():
                new_hash = new_data.sim[j][0]
                simhash_distance = combined_hash.distance(new_hash)

                # Levenshtein on promising candidates
                if simhash_distance <= threshold:
                    distance = Levenshtein.normalized_distance(
                        combined,
                        new_data.lines[j]
                    )

                    if(distance < best_distance[1]):
                        best_distance = (j, distance)

            if(best_distance[1] < line_split["distance"]):
                line_split["old_lines"] = line_combined.copy()
                line_split["concat"] = combined
                line_split["distance"] = best_distance[1]
                line_split["new_line"] = best_distance[0]

        if line_split["distance"] < leven_threshold:
            candidates.append(line_split)

    # print(candidates)

    split_line_scores = {i: (None, float("inf")) for i in old_data.lines}

    # Assign lines to candidates per threshold
    # for c in candidates:
    #     for l in c["old_lines"]:
    #         if c["distance"] < split_line_scores[l][1]:
    #             split_line_scores[l] = (c["new_line"], c["distance"])

    # split_line_scores = {k: v for k,v in split_line_scores.items() if v[1] != float("inf")}

    candidates.sort(key=lambda c: c["distance"])

    selected_candidates = []
    used_old_lines = set()
    used_new_lines = set()

    for candidate in candidates:
        old_lines = set(candidate["old_lines"])
        new_line = candidate["new_line"]

        if old_lines & used_old_lines or new_line in used_new_lines:
            continue

        selected_candidates.append(candidate)
        used_old_lines.update(old_lines)
        used_new_lines.add(new_line)

    split_line_scores = {}

    for candidate in selected_candidates:
        for old_line in candidate["old_lines"]:
            split_line_scores[old_line] = (
                candidate["new_line"],
                candidate["distance"]
            )

    return split_line_scores