import argparse
from evaluation import run_evaluation
from lineTracker import run_line_tracker


def main() -> None:
    """Parse CLI arguments and either run evaluation or match two files."""
    parser = argparse.ArgumentParser(description="Match lines between two versions of a file.")
    parser.add_argument("old_file", nargs="?", help="Path to the original file")
    parser.add_argument("new_file", nargs="?", help="Path to the updated file")
    parser.add_argument(
        "--eval",
        action="store_true",
        help="Run the evaluation suite on EvaluationDataset",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=17,
        help="Maximum acceptable matching distance",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=7,
        help="Number of surrounding lines for context similarity",
    )
    args = parser.parse_args()

    if args.eval:
        if args.old_file is not None or args.new_file is not None:
            parser.error("--eval cannot be combined with file path arguments.")
        run_evaluation(threshold=args.threshold, window=args.window)
        return

    if args.old_file is None or args.new_file is None:
        parser.error("Provide both <old_file> and <new_file>, or pass --eval to run the evaluation suite.")

    sim = run_line_tracker(args.old_file, args.new_file, threshold=args.threshold, window=args.window)
    print(sim)


if __name__ == "__main__":
    main()
