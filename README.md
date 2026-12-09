# comp3110-project
Comp 3110 repository for the group "Claude's Plan"

<hr>

## Problem

We are looking to create an application which takes in two files, and determines the changes from file 1 to file 2. With current existing solutions, they all lack something that another has, below is a list of requirements for this project

## Requirements

- Language independant
- Detect changing of lines
- Detect line splitting
- 25 test cases (for part 2)

## Idea Behind Implementation

We will break this project down into smaller steps, with each being listed inside of the `issues` tab on Github to ensure everyone is aware of ongoing tasks. Below is the intended idea behind the implementation to this problem:

1. Preprocessing
2. Detect unchanged lines
3. Generate candidate list
4. Resolve conflicts
5. Detect line splits

## Stages of the Project

1. Given two different versions of a file, print out which lines of the old file match to which line of the new file?
2. Evaluate the tool using a new dataset (Contribute a new dataset and evaluate your tool using the new and old dataset)
3. Can you extend your tool to identify bug introducing changes from bug fix changes? (Bonus)

## How to Run

Before running this project, its recommended you create a python venv to allow for the required python requirements to be installed locally. This can be done by running the following command in the terminal:

```bash
python -m venv .venv
```

Once the venv has been created, you must activate it to then install the required libraries:


For Windows:
```bash
.venv\Scripts\Activate.ps1
```

For Unix:
```bash
source .venv/bin/activate
```

Once the virtual enviornment is setup, you can install the required libraries to run this program by running the following:

```bash
pip install -r requirements.txt
```

### Running the Project

Run commands from the root directory of the repository (so relative dataset paths resolve properly):

- **Run the evaluation test suite** (`EvaluationDataset/eclipseTest`):
  ```bash
  python src/test_line_tracker.py
  ```

- **Run the line tracker on two files**:
  Pass the paths to the two files you want to compare (or run without arguments to use the default `ResourceInfo` sample):
  ```bash
  python src/main.py <old_file> <new_file>
  ```
