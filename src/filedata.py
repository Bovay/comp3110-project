from dataclasses import dataclass
from simhash import Simhash
from pathlib import Path

"""
read_file

normalizes (removes leading and trailing whitespace) and tokenizes and indexes lines in a file

Args: p, a string that is the path of a file
Returns: norm_lines, a dictionary with key value pairs i: line where i is the 1-indexed line number, line is the contents of the lines

"""
def read_file(p: str) -> dict[int, str]:
    path = Path(p)
    with path.open("r", encoding="utf-8") as file:
        lines = file.readlines()

    norm_lines = {i+1: line.strip() for i, line in enumerate(lines)}

    return norm_lines


"""
calculate_similarities

Calculates the content and context fingerprints for every line in a file

-> Content similarity represents the similarity between individual lines
-> Context similarity represents the similarity between a line and its surrounding
   lines within the specified window

Args:
    lines: Dictionary mapping 1-indexed line numbers to their contents.
    window: Number of surrounding lines to include on each side.

Returns:
    A dictionary mapping line numbers to a tuple containing their content
    and context SimHash fingerprints.
"""
def calculate_similarities(lines: dict[int, str], window: int) -> dict[tuple[int, int]]:
    keys = list(lines.keys())
    positions = {key: i for i, key in enumerate(keys)}

    similarities = {}

    for index, content in lines.items():
        content_hash = Simhash(content)

        pos = positions[index]
        context = "".join(
            lines[k]
            for k in keys[max(0, pos - window):pos + window + 1]
        )

        context_hash = Simhash(context)
        similarities[index] = (content_hash, context_hash)

    return similarities

@dataclass
class FileData:
    lines: dict[int, str]
    num_lines: int
    keys: list[int]
    positions: dict[int, int]
    sim: dict[int, tuple[Simhash, Simhash]]