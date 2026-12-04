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