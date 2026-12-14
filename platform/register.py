"""The register's fragments (D403, #775).

Each pull request writes its row of `docs/governance/workstreams.md` as a file of its own,
`docs/governance/workstreams.d/D<n>.md`: two pull requests open at once never touch one line, so
merging one never sends the other back for a new approval. The version pull request folds them
into the register — `python platform/register.py fold` — where the CHANGELOG is written too. The
same practice as towncrier's `newsfragments/`, changesets' `.changeset/` and scriv's `changelog.d/`,
which assemble one file per change at the release.

Until then the register's tests read the register with its fragments folded (`folded`), so a
number a pull request cites resolves the day it merges.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REGISTER = Path("docs/governance/workstreams.md")
FRAGMENTS = Path("docs/governance/workstreams.d")
NAME = re.compile(r"D([1-9][0-9]*)\.md")
ROW = re.compile(r"\| (D[1-9][0-9]*) \|")
RECORD = "## The record"


class Wrong(Exception):
    """A fragment the fold cannot place: the file, what is wrong, the action."""


def fragments(root: Path) -> list[tuple[int, Path, str]]:
    """Each fragment's number, file and row, by number; README.md is the folder's own."""
    found = []
    for path in sorted((root / FRAGMENTS).iterdir()) if (root / FRAGMENTS).is_dir() else []:
        if path.name == "README.md":
            continue
        name = NAME.fullmatch(path.name)
        if not name or not path.is_file():
            raise Wrong(f"{path.name}: a fragment is named D<n>.md, after the row it holds — rename it")
        rows = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("|")]
        if len(rows) != 1:
            raise Wrong(f"{path.name}: one row, found {len(rows)} — the fragment holds its workstream's row only")
        own = ROW.match(rows[0])
        if not own or own[1] != f"D{name[1]}":
            raise Wrong(f"{path.name} holds the row of {own[1] if own else 'no D<n>'} — name the file after its row")
        found.append((int(name[1]), path, rows[0]))
    return sorted(found)


def folded(root: Path) -> str:
    """The register with every fragment's row placed after the record's last numbered row."""
    text = (root / REGISTER).read_text(encoding="utf-8")
    pieces = fragments(root)
    if not pieces:
        return text
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if line.rstrip("\n") == RECORD), None)
    if start is None:
        raise Wrong(f"{REGISTER.name} has no '{RECORD}' section — restore its heading, the rows fold under it")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))
    # The record's rows only, its sub-tables included: an open workstream's line in the Open table
    # is written by hand beside its fragment, and is no row of the record.
    whole = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    have = {match[1] for line in lines[start:whole] if (match := ROW.match(line))}
    for number, path, _ in pieces:
        if f"D{number}" in have:
            raise Wrong(f"D{number} already has its row in {REGISTER.name} — {path.name} is folded already: delete it")
    numbered = [i for i in range(start, end) if ROW.match(lines[i])]
    if not numbered:
        raise Wrong(f"{REGISTER.name} has no numbered row in '{RECORD}' — the fragments fold after its last one")
    last = numbered[-1]
    rows = [row + "\n" for _, _, row in pieces]
    return "".join(lines[:last + 1] + rows + lines[last + 1:])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="register.py", description=(
        "Folds the register's fragments (docs/governance/workstreams.d/D<n>.md) into "
        "docs/governance/workstreams.md and deletes them. Run it in the version pull request."))
    parser.add_argument("command", choices=["fold"])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    try:
        text, pieces = folded(args.root), fragments(args.root)
    except Wrong as error:
        print(f"FAIL [register] {error}")
        return 1
    (args.root / REGISTER).write_text(text, encoding="utf-8")
    for _, path, _ in pieces:
        path.unlink()
    print(f"folded {len(pieces)} fragment{'s' if len(pieces) != 1 else ''} into {REGISTER}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
