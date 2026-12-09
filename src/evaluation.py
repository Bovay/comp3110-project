from pathlib import Path
import xml.etree.ElementTree as ET
import pandas as pd
from lineTracker import run_line_tracker


def _resolve_version_path(file_root: Path, file_name: str, index: str | int) -> str:
    path = Path(file_name)
    return str(file_root / f"{path.stem}_{index}{path.suffix}")


def run_evaluation(
    dataset_dir: str | Path | None = None,
    threshold: int = 17,
    window: int = 7,
) -> pd.DataFrame:
    """Evaluate line tracking accuracy across all XML test cases in dataset_dir."""
    if dataset_dir is None:
        file_root = Path(__file__).resolve().parent.parent / "EvaluationDataset"
    else:
        file_root = Path(dataset_dir).expanduser()

    print(file_root)

    results = []

    for file_path in sorted(file_root.glob("*.xml")):
        tree = ET.parse(file_path)

        # Get the test's original file
        root = tree.getroot()
        root_name = root.get("FILE")
        test_name = root.get("NAME")

        print("\n" + "=" * 60)
        print(f" TEST: {test_name}")
        print(f" FILE: {root_name}")
        print("=" * 60)

        root_file_name = _resolve_version_path(file_root, root_name, 1)

        # Get all versions of the file
        versions = root.findall("VERSION")

        for version in versions:
            v_num = version.get("NUMBER")
            version_file_name = _resolve_version_path(file_root, root_name, v_num)

            matchings = run_line_tracker(
                root_file_name,
                version_file_name,
                threshold=threshold,
                window=window,
            )
            locations = version.findall("LOCATION")

            num_locations = len(locations)
            num_correct = 0
            for location in locations:
                og = location.get("ORIG")
                nw = location.get("NEW")

                if matchings[int(og)] == int(nw):
                    num_correct += 1

            perc_correct = (num_correct / num_locations) * 100

            print(f"\n  Results: {num_correct}/{num_locations} correct")
            print(f"  Accuracy: {perc_correct:.2f}%")

            results.append({
                "Test": test_name,
                "File": root_name,
                "Version": v_num,
                "Total": num_locations,
                "Correct": num_correct,
                "Incorrect": num_locations - num_correct,
                "Accuracy": perc_correct,
            })

    df = pd.DataFrame(results)

    print("\n" + "=" * 60)
    print(" FINAL RESULTS")
    print("=" * 60)

    total = df["Total"].sum()
    correct = df["Correct"].sum()
    incorrect = df["Incorrect"].sum()
    accuracy = (correct / total) * 100

    df.loc[len(df)] = {
        "Test": "Combined Total",
        "File": "",
        "Version": "",
        "Total": total,
        "Correct": correct,
        "Incorrect": incorrect,
        "Accuracy": accuracy,
    }

    print(df.to_string(index=False))
    return df


if __name__ == "__main__":
    run_evaluation()
