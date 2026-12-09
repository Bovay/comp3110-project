from simhash import Simhash
from rapidfuzz.distance import Levenshtein
from pathlib import Path
from filedata import FileData, read_file, calculate_similarities
from lineTracker import get_similarities, get_unmatched, resolve_line_splits


def main(old_file_path: str, new_file_path: str, 
threshold:int = 17, window:int = 7, formula:dict = {"Content Coefficient": 0.6, "Context Coefficient": 0.4}):
    
    old_lines = read_file(old_file_path)
    new_lines = read_file(new_file_path)

    num_old_lines = len(old_lines)
    num_new_lines = len(new_lines)

    old_keys = list(old_lines.keys())
    new_keys = list(new_lines.keys())

    old_positions = {key: i for i, key in enumerate(old_keys)}
    new_positions = {key: i for i, key in enumerate(new_keys)}

    sim_old = calculate_similarities(old_lines, window)
    sim_new = calculate_similarities(new_lines, window)


    old_data = FileData(
        lines=old_lines,
        num_lines=num_old_lines,
        keys=old_keys,
        positions=old_positions,
        sim=sim_old
    )

    new_data = FileData(
        lines=new_lines,
        num_lines=num_new_lines,
        keys=new_keys,
        positions=new_positions,
        sim=sim_new
    )

    total_sim, matches = get_similarities(old_data, new_data, threshold, formula)

    # return total_sim

    # print(total_sim)
    # print(matches)

    unmatched = get_unmatched(total_sim)

    if unmatched:
        line_splits = resolve_line_splits(old_data, new_data, unmatched, threshold)

        for i, (new_line, distance) in line_splits.items():

            if total_sim[i] == -1:
                total_sim[i] = new_line
                continue

            new_position = new_data.positions[total_sim[i]]
            old_position = old_data.positions[i]

            if distance * 64 < matches[old_position][new_position]:
                total_sim[i] = new_line

    return total_sim



sim = main(
    "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\ResourceInfo_1.java",
    "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\ResourceInfo_2.java"
)

print(sim)

# sim = main(
#     "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\DoubleCache_1.java",
#     "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\DoubleCache_2.java"
# )

# print(sim)

# sim2 = get_similarities(
#     "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\ResourceCompareInput_1.java",
#     "C:\\Users\\irond\\Downloads\\Semester 6\\3110\\Final Project\\comp3110-project\\EvaluationDataset\\eclipseTest\\ResourceCompareInput_2.java",
# )
# print(sim2)