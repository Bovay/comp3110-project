import argparse
from pathlib import Path
from filedata import FileData, read_file, calculate_similarities
from lineTracker import get_similarities, get_unmatched, resolve_line_splits


def main(old_file_path: str | Path, new_file_path: str | Path,
threshold:int = 17, window:int = 7, formula:dict = {"Content Coefficient": 0.6, "Context Coefficient": 0.4}):
    
    old_lines = read_file(str(Path(old_file_path).expanduser()))
    new_lines = read_file(str(Path(new_file_path).expanduser()))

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



if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    default_old = project_root / "EvaluationDataset" / "eclipseTest" / "ResourceInfo_1.java"
    default_new = project_root / "EvaluationDataset" / "eclipseTest" / "ResourceInfo_2.java"

    parser = argparse.ArgumentParser(description="Match lines between two versions of a file.")
    parser.add_argument("old_file", nargs="?", default=str(default_old), help="Path to the original file")
    parser.add_argument("new_file", nargs="?", default=str(default_new), help="Path to the updated file")
    parser.add_argument("--threshold", type=int, default=17, help="Maximum acceptable matching distance")
    parser.add_argument("--window", type=int, default=7, help="Number of surrounding lines for context similarity")
    args = parser.parse_args()

    sim = main(args.old_file, args.new_file, threshold=args.threshold, window=args.window)
    print(sim)
