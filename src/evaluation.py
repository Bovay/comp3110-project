from runner import run_line_tracker
from pathlib import Path
import pandas as pd
import xml.etree.ElementTree as ET

file_root = "EvaluationDataset"

print(file_root)

def rename(fileName, index):
    fileNameTokens = fileName.split(".")
    return f"{file_root}\\{fileNameTokens[0]}_{index}.{fileNameTokens[1]}"

results = []

for file_path in Path(file_root).glob("*.xml"):
    tree = ET.parse(file_path)

    # Get the test's original file
    root = tree.getroot()
    rootName = root.get("FILE")
    testName = root.get("NAME")

    print("\n" + "=" * 60)
    print(f" TEST: {testName}")
    print(f" FILE: {rootName}")
    print("=" * 60)

    rootFileName = rename(rootName, 1)

    # Get all version of the file
    versions = root.findall("VERSION")

    for version in versions:
        vNum = version.get("NUMBER")
        versionFileName = rename(rootName, vNum)

        matchings = run_line_tracker(rootFileName, versionFileName, 17)
        locations = version.findall("LOCATION")

        num_locations = len(locations)
        num_correct = 0
        for location in locations:
            og = location.get("ORIG")
            nw = location.get("NEW")

            if(matchings[int(og)] == int(nw)):
                num_correct += 1

        perc_correct = (num_correct/num_locations) * 100


        print(f"\n  Results: {num_correct}/{num_locations} correct")
        print(f"  Accuracy: {perc_correct:.2f}%")


        results.append({
            "Test": root.get("NAME"),
            "File": rootName,
            "Version": vNum,
            "Total": num_locations,
            "Correct": num_correct,
            "Incorrect": num_locations - num_correct,
            "Accuracy": perc_correct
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
    "Accuracy": accuracy
}

print(df.to_string(index=False))