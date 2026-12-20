from pathlib import Path
import time
import xml.etree.ElementTree as ET
import pandas as pd
from lineTracker import run_line_tracker

REPO_ROOT = Path(__file__).resolve().parent.parent


def resolve_version_path(file_root: Path, file_name: str, index: str | int) -> str:
    path = Path(file_name)
    return str(file_root / f"{path.stem}_{index}{path.suffix}")


def calc_accuracy(correct: int, total: int) -> float:
    if total == 0:
        return 0.0
    return (correct / total) * 100


def evaluate_datasets(
    dataset_dirs: list[tuple[str, Path]],
    threshold: float | None = None,
    window: int | None = None,
    verbose: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Evaluate line tracking accuracy across multiple dataset directories."""
    summary_rows = []
    all_details = []

    for label, file_root in dataset_dirs:
        file_root = Path(file_root).expanduser()
        if not file_root.exists():
            continue

        xml_files = sorted(file_root.glob("*.xml"))
        if not xml_files:
            continue

        dataset_start_time = time.time()
        total_lines = 0
        correct_count = 0
        incorrect_count = 0
        change_count = 0
        spurious_count = 0
        eliminate_count = 0

        for file_path in xml_files:
            root = ET.parse(file_path).getroot()
            root_name = root.get("FILE")
            test_name = root.get("NAME")

            if verbose:
                print("\n" + "=" * 60)
                print(f"[{label}] TEST: {test_name}")
                print(f" FILE: {root_name}")
                print("=" * 60)

            root_file_name = resolve_version_path(file_root, root_name, 1)

            for version in root.findall("VERSION"):
                v_num = version.get("NUMBER")
                # Skip version 1 because the XML only lists trivial 1-to-1 self mappings for it.
                if v_num == "1":
                    continue

                version_file_name = resolve_version_path(file_root, root_name, v_num)
                matchings = run_line_tracker(
                    root_file_name, version_file_name, threshold=threshold, window=window
                )
                locations = version.findall("LOCATION")

                num_locations = len(locations)
                correct = 0
                change_err = 0
                spurious_err = 0
                elim_err = 0

                for location in locations:
                    old_line = int(location.get("ORIG"))
                    expected_new = {int(location.get("NEW"))}
                    for alt in location.findall("ALT"):
                        if alt.get("NEW") is not None:
                            expected_new.add(int(alt.get("NEW")))

                    pred = matchings.get(old_line, -1)

                    if pred in expected_new:
                        correct += 1
                    elif expected_new == {-1} and pred != -1:
                        spurious_err += 1   # predicted a match when the line was actually deleted
                    elif expected_new != {-1} and pred == -1:
                        elim_err += 1       # predicted deleted (-1) when the line still existed
                    else:
                        change_err += 1     # matched to the wrong surviving line

                incorrect = num_locations - correct
                accuracy = calc_accuracy(correct, num_locations)

                if verbose:
                    print(f"\n  Version {v_num} Results: {correct}/{num_locations} correct")
                    print(f"  Accuracy: {accuracy:.2f}%")

                total_lines += num_locations
                correct_count += correct
                incorrect_count += incorrect
                change_count += change_err
                spurious_count += spurious_err
                eliminate_count += elim_err

                all_details.append({
                    "Dataset": label,
                    "Test": test_name,
                    "File": root_name,
                    "Version": v_num,
                    "Total": num_locations,
                    "Correct": correct,
                    "Incorrect": incorrect,
                    "Change": change_err,
                    "Spurious": spurious_err,
                    "Eliminate": elim_err,
                    "Accuracy": accuracy,
                })

        dataset_elapsed = time.time() - dataset_start_time
        dataset_accuracy = calc_accuracy(correct_count, total_lines)

        summary_rows.append({
            "Dataset": label,
            "Total": total_lines,
            "Correct": correct_count,
            "Incorrect": incorrect_count,
            "Change": change_count,
            "Spurious": spurious_count,
            "Eliminate": eliminate_count,
            "Accuracy (%)": round(dataset_accuracy, 2),
            "Runtime (s)": round(dataset_elapsed, 2),
        })

    summary_df = pd.DataFrame(summary_rows)
    details_df = pd.DataFrame(all_details)

    # add combined row if we ran more than one dataset
    if len(summary_rows) > 1:
        combined_total = summary_df["Total"].sum()
        combined_correct = summary_df["Correct"].sum()
        combined_accuracy = calc_accuracy(combined_correct, combined_total)
        combined_row = {
            "Dataset": "Combined dataset",
            "Total": combined_total,
            "Correct": combined_correct,
            "Incorrect": summary_df["Incorrect"].sum(),
            "Change": summary_df["Change"].sum(),
            "Spurious": summary_df["Spurious"].sum(),
            "Eliminate": summary_df["Eliminate"].sum(),
            "Accuracy (%)": round(combined_accuracy, 2),
            "Runtime (s)": round(summary_df["Runtime (s)"].sum(), 2),
        }
        summary_df = pd.concat([summary_df, pd.DataFrame([combined_row])], ignore_index=True)

    print("\n" + "=" * 80)
    print(" EVALUATION SUMMARY")
    print("=" * 80)
    print(summary_df.to_string(index=False))

    return summary_df, details_df


def run_evaluation(
    dataset_dir: str | Path | None = None,
    threshold: float | None = None,
    window: int | None = None,
    verbose: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run evaluation on a specified directory or default Provided + New datasets."""
    if dataset_dir is not None:
        dataset_path = Path(dataset_dir)
        datasets = [(dataset_path.name, dataset_path)]
    else:
        datasets = [("Provided dataset", REPO_ROOT / "EvaluationDataset")]
        new_dataset = REPO_ROOT / "dataset"
        if new_dataset.exists() and list(new_dataset.glob("*.xml")):
            datasets.append(("New dataset", new_dataset))

    return evaluate_datasets(datasets, threshold=threshold, window=window, verbose=verbose)


if __name__ == "__main__":
    run_evaluation()
