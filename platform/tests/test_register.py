"""
The register says what is true (`docs/governance/workstreams.md`).

The register is this repository's roadmap and the place every defect number resolves to. Two
copies of the same state drift: a row cited by number that has no row (D103), a row whose
status is open and that the table of open work does not list (D104), a decision whose index
says one status and whose file another. These cases read the files themselves.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / "docs/governance/workstreams.md"
sys.path.insert(0, str(ROOT / "platform"))

import register  # noqa: E402  the register with its fragments folded (D403)
INDEXES = [ROOT / "docs/adr/README.md", ROOT / "docs/pdr/README.md"]


def section(text: str, title: str) -> str:
    """The lines under a `## title` heading, up to the next one."""
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert match, f"{REGISTER.name}: no section '## {title}'. Action: restore it."
    return match.group(1)


def rows(block: str) -> list[list[str]]:
    """The cells of each table row, header and separator excluded."""
    found = []
    for line in block.splitlines():
        if line.startswith("|") and not re.match(r"\|\s*[-:#]", line):
            found.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return found


def unresolved(text: str) -> list[str]:
    own = {cells[0] for cells in rows(text)}
    return sorted(set(re.findall(r"\bD\d+\b", text)) - own, key=lambda d: int(d[1:]))


def cited_with_no_row(root: Path) -> list[str]:
    """The numbers the register cites with no row of their own, its fragments folded (D403)."""
    return unresolved(register.folded(root))


def open_not_listed(root: Path) -> list[str]:
    """The record's open rows absent from the table of open work, its fragments folded (D403)."""
    text = register.folded(root)
    listed = " ".join(cells[0] for cells in rows(section(text, "Open")))
    return [cells[0] for cells in rows(section(text, "The record"))
            if len(cells) > 2 and re.match(r"\**Open\b", cells[2]) and not re.search(rf"\b{re.escape(cells[0])}\b", listed)]


def test_every_defect_number_cited_has_its_row() -> None:
    cited = cited_with_no_row(ROOT)
    assert not cited, (f"{REGISTER.relative_to(ROOT)}: cited with no row of their own: {', '.join(cited)}. "
                       "Action: add each one's row to 'The record', or stop citing it.")


def with_fragment(tmp_path: Path, row: str) -> Path:
    """This repository's register and fragments, and one more fragment holding `row`."""
    shutil.copytree(REGISTER.parent, tmp_path / "docs/governance")
    (tmp_path / f"docs/governance/workstreams.d/{row.split()[1]}.md").write_text(row + "\n", encoding="utf-8")
    return tmp_path


def test_a_number_a_fragment_cites_resolves_to_a_row(tmp_path) -> None:
    assert cited_with_no_row(with_fragment(tmp_path, "| D99998 | **Cites D99999** | Done |")) == ["D99999"]


def test_an_open_row_in_a_fragment_is_checked_against_the_table_of_open_work(tmp_path) -> None:
    assert open_not_listed(with_fragment(tmp_path, "| D99998 | **Unlisted** | **Open** |")) == ["D99998"]


def test_every_open_row_is_in_the_table_of_open_work() -> None:
    missing = open_not_listed(ROOT)
    assert not missing, (f"{REGISTER.relative_to(ROOT)}: open in 'The record', absent from 'Open': {', '.join(missing)}. "
                         "Action: list each one in the table of open work, with what it waits for.")


def test_a_decision_s_status_is_the_same_in_its_file_and_its_index() -> None:
    differ = []
    for index in INDEXES:
        for cells in rows(index.read_text(encoding="utf-8")):
            link = re.search(r"\]\(\./([^)]+)\)", cells[0])
            if not link or len(cells) < 3:
                continue
            record = index.parent / link.group(1)
            status = re.search(r"^- \*\*Status\*\*: \**(\w+)", record.read_text(encoding="utf-8"), re.M)
            listed = re.match(r"\**(\w+)", cells[2])
            if not status or not listed or status.group(1) != listed.group(1):
                differ.append(f"{record.relative_to(ROOT)}: file says "
                              f"{status.group(1) if status else 'nothing'}, index says {listed.group(1) if listed else 'nothing'}")
    assert not differ, "\n".join(differ) + "\nAction: correct the one that is wrong; the file is the decision."
