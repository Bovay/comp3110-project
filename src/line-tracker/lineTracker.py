from pathlib import Path # needed to read a path in read_file
from simhash import Simhash # CONTENT similarity between two lines
# NOTE: Leventshtein distance is albeit more slower, but more accurate
# it only makes to use Simhash for really huge datasets
# it might be better to use levenshtein distance for this project
from rapidfuzz.distance import Levenshtein

"""
read_file

normalizes (removes leading and trailing whitespace) and tokenizes and indexes lines in a file

Args: p, a string that is the path of a file
Returns: norm_lines, a dictionary with key value pairs i: line where i is the 1-indexed line number, line is the contents of the line

Example return:
{ 11: 'package org.eclipse.jdt.internal.compiler.ast;', 13: 'import org.eclipse.jdt.internal.compiler.IAbstractSyntaxTreeVisitor;', 14: 'import org.eclipse.jdt.internal.compiler.impl.*;', ...}

Note. reason to make the dictionary and not a list is because we skip empty lines like line 12 in the example above
A dictionary will track all "unskipped lines" (i.e. non empty) and their numbers

"""
def read_file(p: str) -> dict[int, str]:
    path = Path(p)
    with path.open("r", encoding="utf-8") as file:
        lines = file.readlines()

    norm_lines = {i+1: line.strip() for i, line in enumerate(lines) if(line.strip()) } # normalize the lines
    return norm_lines


"""
group_lines

provides matchings between identical lines between old and new versions of a file, as well as candidates (removed lines in old, added in new)

Args: old_file_path, new_file_path
    old_file_path : file path to the old version of the file
    new_file_path : file path to the new version of the file

Returns: 
    A tuple containing three lists
        matchings : list of tuples of indices of old lines and new lines that are identical
        unmatchedOld : list of integers of unmatched lines in the old file
        unmatchedNew : list of integers of unmatched lines in the new file

NOTE: This uses a "greedy approach", i.e. an old line matches with the first occurence of it in the new file. Context wise, it might not be "logically speaking" correct if an early identical line matches with a really late identical line. It could or could not be an issue, we'll see

"""
def group_lines(old_file_path: str, new_file_path: str) -> tuple[list[tuple[int, int]], list[int], list[int]]:
    old_lines = read_file(old_file_path)
    new_lines = read_file(new_file_path)

    ## Debug

    # for i in range(163, 177):
    #     old = old_lines.get(i, "")
    #     new = new_lines.get(i, "")

    #     print(f"{i:4} | Old: {old:<60} | New: {new}")

    matchings = []

    # Tracking what lines in the new file have been tracked
    matchedOld = set()
    matchedNew = set()

    for old_index, old_content in old_lines.items(): 
        for new_index, new_content in new_lines.items():
            if(old_content == new_content and new_index not in matchedNew):
                matchings.append((old_index, new_index))
                matchedOld.add(old_index)
                matchedNew.add(new_index)
                break
        

    unmatchedOld = [i for i in old_lines.keys() if i not in matchedOld]
    unmatchedNew = [i for i in new_lines.keys() if i not in matchedNew]

    return matchings, unmatchedOld, unmatchedNew


print(group_lines(
    "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\ArrayReference_1.java", 
    "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\ArrayReference_2.java"))
