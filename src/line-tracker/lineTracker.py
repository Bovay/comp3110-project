from pathlib import Path # needed to read a path in read_file
from simhash import Simhash # CONTENT similarity between two lines
# NOTE: Leventshtein distance  is albeit more slower, but more accurate
# it only makes to use Simhash for really huge datasets
# it might be better to use levenshtein distance for this project
# we can use the rapidfuzz library for levenshtein distance
# from rapidfuzz.distance import Levenshtein
# NOTE: We can also use cosine similarity from scikit-learn instead of simhash to implement context similarity

from scipy.optimize import linear_sum_assignment

# For now I did simhash as per the lecture slides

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

    return norm_lines, len(norm_lines)


"""
get_similarities

sorts most similar lines in the new file to a line in the old file (for each old line) using sim hash, doesn't include that line if it doesn't meet the threshold
-> It does so by calculatin the content similarity (similarity bewteen lines themselves) and context similarity (the window of 15 lines they are in)
-> total similarity = 0.6 * content similarity + 0.4 * context similarity

Args: old_file_path, new_file_path
    old_file_path : file path to the old version of the file
    new_file_path : file path to the new version of the file
    threshold : how similar we want the lines to be

Returns: a dictionary with key-value pair such that: key -> old line, value-> 15 most similar lines such that (similarity, line #)


NOTE: Similarity is measured by hamming distance which is :
        
        0 < d < 64

from identical to completley dissimilar
   
"""
def get_similarities(old_file_path: str, new_file_path: str, threshold:int = 64) -> list[list[float]]:
    old_lines, num_old_lines = read_file(old_file_path)
    new_lines, num_new_lines = read_file(new_file_path)

    old_keys = list(old_lines.keys())
    new_keys = list(new_lines.keys())

    old_positions = {key: i for i, key in enumerate(old_keys)}
    new_positions = {key: i for i, key in enumerate(new_keys)}

    sim_old = {}
    for old_index, old_content in old_lines.items():
        # Content
        content_hash = Simhash(old_content)

        # Context
        old_pos = old_positions[old_index]
        old_context = "".join(
            old_lines[k]
            for k in old_keys[max(0, old_pos - 7):old_pos + 8]
        )

        # Total
        context_hash = Simhash(old_context)
        sim_old[old_index] = (content_hash, context_hash)

    sim_new = {}
    for new_index, new_content in new_lines.items():
        # Content
        content_hash = Simhash(new_content)

        # Context
        new_pos = new_positions[new_index]
        new_context = "".join(
            new_lines[k]
            for k in new_keys[max(0, new_pos - 7):new_pos + 8]
        )

        # Total
        context_hash = Simhash(new_context)
        sim_new[new_index] = (content_hash, context_hash)

    candidate_matches = [
        [64] * (num_new_lines + num_old_lines)
        for _ in range(num_old_lines)
    ]

    for i in old_lines.keys():
        old_ctnt, old_ctxt = sim_old[i]
        for j in new_lines.keys():
            new_ctnt, new_ctxt = sim_new[j]

            total_ctnt = old_ctnt.distance(new_ctnt)
            total_ctxt = old_ctxt.distance(new_ctxt)
            
            total_distance = 0.6 * total_ctnt + 0.4 * total_ctxt
            candidate_matches[old_positions[i]][new_positions[j]] = total_distance

    row_ind, col_ind = linear_sum_assignment(candidate_matches)

    distance = candidate_matches[old_positions[168]][new_positions[158]]
    print(distance)

    matchings = {}

    for row, col in zip(row_ind, col_ind):
        old_line = old_keys[row]

        if col < num_new_lines:
            distance = candidate_matches[row][col]

            if distance < threshold:
                new_line = new_keys[col]
                matchings[old_line] = new_line
            else:
                matchings[old_line] = -1
        else:
            matchings[old_line] = -1

    return matchings





print(get_similarities(
    "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\ArrayReference_1.java", 
    "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\ArrayReference_2.java", 17))
