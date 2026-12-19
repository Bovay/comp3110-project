"""Find which earlier commit introduced a bug by tracing bug-fix commits backward.

Uses our line tracker to follow modified/deleted lines back through git history
even when code moves around, gets reformatted, or has variables renamed.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import tempfile

from filedata import normalize_line
from lineTracker import is_comment, is_substantive, run_line_tracker

BUG_FIX_PATTERN = re.compile(
    r"\b(fix|fixed|fixes|fixing|bug|issue|crash|error|patch|hotfix|resolve|resolves)\b",
    re.IGNORECASE,
)

KEYWORDS = {
    "and", "or", "not", "in", "is", "if", "elif", "else",
    "return", "true", "false", "none", "null",
}


@dataclass
class TraceStep:
    commit: str
    line_no: int


@dataclass
class BugTrace:
    file_path: str
    suspect_line: int
    suspect_code: str
    change_type: str
    introducing_commit: str
    introducing_subject: str
    blame_commit: str
    history: list[TraceStep]


@contextmanager
def open_repo(repo_source: str | Path) -> Iterator[Path]:
    """Yield a local repo path, cloning into a temporary directory if given a remote URL."""
    source = str(repo_source)
    if source.startswith(("http://", "https://", "git@", "ssh://")):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "repo"
            subprocess.run(["git", "clone", "--quiet", source, str(target)], check=True)
            yield target
    else:
        yield Path(source).expanduser()


def run_git(repo_path: str | Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo_path), *args], capture_output=True, text=True, check=True
    ).stdout


def code_shape(line: str) -> str:
    """Normalize spacing and variable names so refactors match but logic edits stop."""
    if "'" in line or '"' in line or "`" in line:
        return "".join(line.split())

    parts: list[str] = []
    for tok in re.findall(r"[A-Za-z_]\w*|\S", line):
        low = tok.lower()
        if low in KEYWORDS:
            parts.append(low)
        elif tok[0].isalpha() or tok[0] == "_":
            parts.append("VAR")
        else:
            parts.append(tok)
    return " ".join(parts)


def line_at(lines: list[str], line_no: int) -> str:
    """Return the stripped 1-based line, or an empty string if out of bounds."""
    if 1 <= line_no <= len(lines):
        return lines[line_no - 1].strip()
    return ""


def get_commit_info(repo_path: str | Path, commit: str) -> tuple[str, str]:
    """Return (short_sha, commit_subject) for a commit."""
    out = run_git(repo_path, "log", "-1", "--oneline", "--abbrev=7", "--no-decorate", commit).strip()
    parts = out.split(" ", 1)
    return parts[0], (parts[1] if len(parts) > 1 else "")


def find_bug_fix_commits(repo_path: str | Path, limit: int = 30) -> list[tuple[str, str]]:
    """List recent commits whose subjects match common bug-fix keywords."""
    out = run_git(repo_path, "log", "--oneline", "--abbrev=7", "--no-decorate", f"-n{limit}")
    matches: list[tuple[str, str]] = []
    for row in out.splitlines():
        parts = row.strip().split(" ", 1)
        if len(parts) < 2:
            continue
        sha, subject = parts
        if BUG_FIX_PATTERN.search(subject):
            matches.append((sha, subject))
    return matches


def get_file_at_commit(repo_path: str | Path, commit: str, file_path: str) -> str | None:
    """Return UTF-8 text contents at a given commit, or None for missing/binary files."""
    result = subprocess.run(
        ["git", "-C", str(repo_path), "show", f"{commit}:{file_path}"],
        capture_output=True,
    )
    if result.returncode != 0 or b"\x00" in result.stdout:
        return None
    try:
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None


def get_file_history(repo_path: str | Path, start_commit: str, file_path: str) -> list[tuple[str, str]]:
    """Return [(commit_hash, path_at_commit), ...] newest-to-oldest, following renames."""
    out = run_git(
        repo_path, "log", "--follow", "-M20%", "--format=COMMIT:%H", "--name-only", start_commit, "--", file_path
    )
    history: list[tuple[str, str]] = []
    current_sha: str | None = None
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("COMMIT:"):
            current_sha = line.removeprefix("COMMIT:")
        elif current_sha is not None:
            history.append((current_sha, line))
            current_sha = None
    return history


def track_strings(old_text: str, new_text: str, suffix: str = ".txt") -> dict[int, int]:
    """Run our line tracker on two in-memory file snapshots."""
    with tempfile.TemporaryDirectory() as tmpdir:
        old_path = Path(tmpdir) / f"old{suffix}"
        new_path = Path(tmpdir) / f"new{suffix}"
        old_path.write_text(old_text, encoding="utf-8")
        new_path.write_text(new_text, encoding="utf-8")
        return run_line_tracker(old_path, new_path)


def find_suspect_lines(old_text: str, new_text: str, suffix: str = ".txt") -> list[tuple[int, str, str]]:
    """Find non-cosmetic lines in old_text that were deleted or modified in new_text."""
    mapping = track_strings(old_text, new_text, suffix=suffix)
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()

    suspects: list[tuple[int, str, str]] = []
    for old_no, raw_old in enumerate(old_lines, start=1):
        stripped = raw_old.strip()
        old_norm = normalize_line(stripped)
        if not is_substantive(old_norm) or is_comment(old_norm):
            continue

        mapped_new = mapping.get(old_no, -1)
        if mapped_new == -1:
            suspects.append((old_no, stripped, "deleted"))
        elif normalize_line(line_at(new_lines, mapped_new)) != old_norm:
            suspects.append((old_no, stripped, "modified"))

    return suspects


def trace_line_backward(
    repo_path: str | Path,
    file_path: str,
    parent_commit: str,
    start_line: int,
    history: list[tuple[str, str]] | None = None,
    snapshot_cache: dict[tuple[str, str], str | None] | None = None,
    mapping_cache: dict[tuple[str, str], dict[int, int]] | None = None,
) -> tuple[str, list[TraceStep]]:
    """Walk a suspect line backward across commits using `run_line_tracker`."""
    if history is None:
        history = get_file_history(repo_path, parent_commit, file_path)

    # Keep snapshots and line mappings in memory so if a fix changes multiple lines
    # in the same file, we don't re-run git show or the line tracker on the same commits.
    #   snapshots: {(commit_sha, file_path) -> file text or None}
    #   mappings:  {(older_sha, newer_sha)  -> {old_line_no: new_line_no, ...}}
    snapshots: dict[tuple[str, str], str | None] = {} if snapshot_cache is None else snapshot_cache
    mappings: dict[tuple[str, str], dict[int, int]] = {} if mapping_cache is None else mapping_cache

    def load_snapshot(sha: str, path: str) -> str | None:
        if (sha, path) not in snapshots:
            snapshots[(sha, path)] = get_file_at_commit(repo_path, sha, path)
        return snapshots[(sha, path)]

    suffix = Path(file_path).suffix or ".txt"
    if not history:
        return parent_commit, []

    cur_sha, cur_path = history[0]
    cur_text = load_snapshot(cur_sha, cur_path) or ""
    cur_lines = cur_text.splitlines()
    cur_line = start_line
    chain = [TraceStep(cur_sha[:7], cur_line)]

    for prev_sha, prev_path in history[1:]:
        prev_text = load_snapshot(prev_sha, prev_path)
        if prev_text is None:
            break

        pair = (prev_sha, cur_sha)
        if pair not in mappings:
            mappings[pair] = track_strings(prev_text, cur_text, suffix=suffix)

        # Look backward to find every line in the older commit that mapped to cur_line.
        predecessors: list[int] = []
        for old_no, new_no in mappings[pair].items():
            if new_no == cur_line:
                predecessors.append(old_no)
        if not predecessors:
            # Nothing in the older commit maps here, so cur_sha is where this line was first added.
            break

        prev_lines = prev_text.splitlines()
        # Stop if operators, numbers, strings, or keywords changed.
        if code_shape(line_at(prev_lines, predecessors[0])) != code_shape(line_at(cur_lines, cur_line)):
            break

        cur_sha = prev_sha
        cur_path = prev_path
        cur_text = prev_text
        cur_lines = prev_lines
        cur_line = predecessors[0]
        chain.append(TraceStep(cur_sha[:7], cur_line))

    return cur_sha, chain


def analyze_bug_fix(repo_path: str | Path, fix_commit: str) -> list[BugTrace]:
    """Identify bug-introducing commit(s) for all suspect lines changed by fix_commit."""
    parent_check = subprocess.run(
        ["git", "-C", str(repo_path), "rev-parse", "--verify", f"{fix_commit}~1"],
        capture_output=True,
        text=True,
    )
    if parent_check.returncode != 0:
        return []
    parent_commit = parent_check.stdout.strip()
    traces: list[BugTrace] = []

    # grab every modified file between parent and fix (works for merge commits too)
    modified_out = run_git(
        repo_path, "diff", "--name-only", "--diff-filter=M", parent_commit, fix_commit
    )
    for raw_path in modified_out.splitlines():
        file_path = raw_path.strip()
        if not file_path:
            continue

        old_text = get_file_at_commit(repo_path, parent_commit, file_path)
        new_text = get_file_at_commit(repo_path, fix_commit, file_path)
        if old_text is None or new_text is None:
            continue

        # get real code lines that the fix deleted or changed
        suffix = Path(file_path).suffix or ".txt"
        suspects = find_suspect_lines(old_text, new_text, suffix=suffix)
        if not suspects:
            continue

        history = get_file_history(repo_path, parent_commit, file_path)
        if not history:
            continue

        # Keep caches per file so two files edited in the same commit never share mappings.
        snapshots: dict[tuple[str, str], str | None] = {history[0]: old_text}
        mappings: dict[tuple[str, str], dict[int, int]] = {}

        # trace each suspect line backward and compare against git blame
        for line_no, code, change_type in suspects:
            intro_sha, chain = trace_line_backward(
                repo_path, file_path, parent_commit, line_no, history, snapshots, mappings
            )
            short_sha, subject = get_commit_info(repo_path, intro_sha)

            blame_out = run_git(
                repo_path, "blame", "-L", f"{line_no},{line_no}", "--porcelain", parent_commit, "--", file_path
            )
            first_line = blame_out.splitlines()[0]
            blame_sha = first_line.split()[0][:7]

            traces.append(
                BugTrace(
                    file_path=file_path,
                    suspect_line=line_no,
                    suspect_code=code,
                    change_type=change_type,
                    introducing_commit=short_sha,
                    introducing_subject=subject,
                    blame_commit=blame_sha,
                    history=chain,
                )
            )

    return traces


def format_bug_report(repo_path: str | Path, fix_commit: str, traces: list[BugTrace]) -> str:
    """Format SZZ analysis results as a concise human-readable report."""
    fix_sha, fix_subject = get_commit_info(repo_path, fix_commit)
    lines = [
        f"Bug-fix commit: {fix_sha} - {fix_subject}",
        f"Suspect lines traced: {len(traces)}",
        "-" * 72,
    ]
    if not traces:
        lines.append("No modified or deleted code lines found (only added lines or comments changed).")
        return "\n".join(lines)

    for trace in traces:
        chain_str = " -> ".join(f"{step.commit}:L{step.line_no}" for step in trace.history)
        lines.append(f"[{trace.file_path}:L{trace.suspect_line}] ({trace.change_type}) {trace.suspect_code}")
        lines.append(f"  Trace:      {chain_str}")
        lines.append(f"  LHDiff-SZZ: {trace.introducing_commit} - {trace.introducing_subject}")
        lines.append(f"  git blame:  {trace.blame_commit}")
    return "\n".join(lines)
