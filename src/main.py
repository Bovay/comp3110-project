import argparse
from pathlib import Path
from runner import run_line_tracker


def main() -> None:
    """Parse CLI arguments and run the line tracker on two files."""
    project_root = Path(__file__).resolve().parent.parent
    default_old = project_root / "EvaluationDataset" / "ResourceInfo_1.java"
    default_new = project_root / "EvaluationDataset" / "ResourceInfo_2.java"

    parser = argparse.ArgumentParser(description="Match lines between two versions of a file.")
    parser.add_argument("old_file", nargs="?", default=str(default_old), help="Path to the original file")
    parser.add_argument("new_file", nargs="?", default=str(default_new), help="Path to the updated file")
    parser.add_argument("--threshold", type=int, default=17, help="Maximum acceptable matching distance")
    parser.add_argument("--window", type=int, default=7, help="Number of surrounding lines for context similarity")
    args = parser.parse_args()

    sim = run_line_tracker(args.old_file, args.new_file, threshold=args.threshold, window=args.window)
    print(sim)


if __name__ == "__main__":
    main()
