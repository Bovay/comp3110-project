# comp3110-project
Comp 3110 repository for the group "Claude's Plan"

<hr>

## Overview

This tool takes two versions of a source file and prints which 1-based line in the old file maps to which line in the new file (or `-1` if the line was deleted). It works across any programming language and handles additions, deletions, edits, variable renames, moved blocks, splits, and merges.

## How It Works

Our line tracker (`src/filedata.py`, `src/lineTracker.py`) follows the 5-step LHDiff design:

1. **Preprocessing:** Cleans whitespace and casing, splits `camelCase` and `snake_case` names into sub-words, and collects weighted context tokens from the surrounding `±5` lines.
2. **Unchanged blocks:** Uses `difflib.SequenceMatcher` to lock obvious unchanged code blocks first.
3. **Candidate shortlist:** Uses 64-bit `simhash` to narrow each unmatched old line down to its top 30 candidate new lines.
4. **Scoring and matching:** Scores candidate pairs with 50% Levenshtein text distance (`rapidfuzz`) and 50% TF-IDF context cosine distance (and context alone for punctuation-only lines like `}`), then finds the best 1-to-1 match with the Hungarian algorithm (`scipy`, default `threshold=0.47`).
5. **Splits and merges:** Checks leftover unmatched lines for lines that were merged into one or split across multiple lines.

## Bonus: Tracing Bug-Introducing Commits

`src/bugTracker.py` extends our line tracker to trace bug-fixing Git commits backward through history (based on the SZZ approach). For each code line modified or deleted in a fix commit, it walks commit-by-commit using `run_line_tracker`. It steps past moves, spacing edits, variable renames, and file renames (where regular `git blame` stops), and stops as soon as an older commit changed the line's logic (operators, numbers, strings, or keywords) or no older line maps to it.

## Datasets

- **`EvaluationDataset/`:** The provided 23-file Eclipse Java benchmark (298 Version 2+ ground-truth mappings).
- **`dataset/`:** Our new dataset of 7 real file pairs (87 manually verified XML mappings) from [`BitcoinTrader`](https://github.com/avnoor-ludhar/BitcoinTrader) across SQL, Python, and TypeScript/React:
  - `Queries.sql` (`ce256ad` -> `2fb4146`)
  - `FastAPI.py` (`1107b0c` -> `af46e15`)
  - `TechnicalController.py` (`1107b0c` -> `af46e15`)
  - `BuySellSignals.py` (`ce256ad` -> `af46e15`)
  - `SentimentPieChart.tsx` (`85c90c0` -> `af46e15`)
  - `TechnicalLineComponent.tsx` (`1107b0c` -> `af46e15`)
  - `BTC.tsx` (`789a16e` -> `de21d75`)

## Setup

Create a Python 3.10+ virtual environment and install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\Activate.ps1     # Windows PowerShell
pip install -r requirements.txt
```

## How to Run

**Track lines between two files:**
```bash
python src/main.py <old_file> <new_file>
```
Optional flags: `--threshold <float>` (default `0.47`), `--window <int>` (default `5`).

**Run the evaluation suite** (runs both `EvaluationDataset/` and `dataset/`):
```bash
python src/main.py --eval
```
Optional flags: `--quiet` (summary table only), `--dataset <path>` (run one folder).

**Version 1 evaluation:** The `version-1-evaluation` branch includes Version 1 mappings, which are excluded from the main branch because they are the original files which from an evaluation standpoint would be trivial 1-to-1 self-mappings.

**Trace bug-introducing commits (Bonus):**
```bash
python src/main.py --szz <repo_path_or_url>                # list bug-fix commits
python src/main.py --szz <repo_path_or_url> <fix_commit>   # trace a fix commit
```

**Run unit tests:**
```bash
python -m unittest discover -s tests -v
```

## Acknowledgements

- **LHDiff:** M. Asaduzzaman, C. K. Roy, K. A. Schneider, and M. Di Penta, *"LHDiff: A Language-Independent Hybrid Approach for Tracking Source Code Lines,"* ICSM 2013.
- **Evaluation Dataset:** S. P. Reiss, *"Tracking Source Locations,"* ICSE 2008.
- **SZZ:** J. Śliwerski, T. Zimmermann, and A. Zeller, *"When Do Changes Induce Fixes?"* MSR 2005; S. Kim, T. Zimmermann, K. Pan, and E. J. Whitehead Jr., *"Automatic Identification of Bug-Introducing Changes,"* ASE 2006.
- **Libraries:** `simhash`, `rapidfuzz`, `scipy`, `numpy`, and `pandas`.
