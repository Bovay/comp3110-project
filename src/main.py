import argparse
from bugTracker import analyze_bug_fix, find_bug_fix_commits, format_bug_report, open_repo
from evaluation import run_evaluation
from lineTracker import run_line_tracker


def main() -> None:
    """Parse CLI arguments and run line tracking, evaluation, or SZZ bug tracing."""
    parser = argparse.ArgumentParser(description="Match lines between two versions of a file.")
    parser.add_argument("old_file", nargs="?", help="Path to the original file")
    parser.add_argument("new_file", nargs="?", help="Path to the updated file")
    parser.add_argument(
        "--eval",
        action="store_true",
        help="Run the evaluation suite",
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="Evaluate only a specified dataset directory",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-test verbose output, showing only summary table",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Maximum acceptable matching distance",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=None,
        help="Number of surrounding lines for context similarity",
    )
    parser.add_argument(
        "--szz",
        nargs="+",
        metavar="ARG",
        help="Identify bug-introducing commits: --szz <repo_path_or_url> [fix_commit]",
    )
    args = parser.parse_args()

    if args.szz:
        if len(args.szz) > 2:
            parser.error("--szz accepts <repo_path_or_url> and an optional <fix_commit>.")
        with open_repo(args.szz[0]) as repo_path:
            if len(args.szz) == 1:
                commits = find_bug_fix_commits(repo_path)
                if not commits:
                    print("No bug-fix commits found.")
                    return
                print("Candidate bug-fix commits:")
                for sha, subject in commits:
                    print(f"  {sha}  {subject}")
                return

            fix_commit = args.szz[1]
            traces = analyze_bug_fix(repo_path, fix_commit)
            print(format_bug_report(repo_path, fix_commit, traces))
        return

    if args.eval:
        if args.old_file is not None or args.new_file is not None:
            parser.error("--eval cannot be combined with file path arguments.")
        run_evaluation(
            dataset_dir=args.dataset,
            threshold=args.threshold,
            window=args.window,
            verbose=not args.quiet,
        )
        return

    if args.old_file is None or args.new_file is None:
        parser.error("Provide both <old_file> and <new_file>, or pass --eval to run the evaluation suite.")

    matchings = run_line_tracker(
        args.old_file,
        args.new_file,
        threshold=args.threshold,
        window=args.window,
    )

    print("Old file line\tNew file line")
    for old_line, new_line in sorted(matchings.items()):
        print(f"{old_line}\t{new_line}")


if __name__ == "__main__":
    main()
