"""The register is one table: every row has its header's cells. A `|` unescaped in a cell — even
inside backticks, as GitHub reads a table — splits it, and the row's state lands in a column of
its own (D154: D129's `checks: forge | attested`, D141's `--github-repo | --repository`).
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform"))

import register  # noqa: E402  the register with its fragments folded (D403)
CELL = re.compile(r"(?<!\\)\|")


def broken_rows(root: Path) -> list[str]:
    """Each row whose cells are not its table's, the register's fragments folded (D403)."""
    width, broken = None, []
    for number, line in enumerate(register.folded(root).splitlines(), 1):
        if not line.startswith("|"):
            width = None
            continue
        cells = len(CELL.findall(line.strip())) - 1
        if width is None:
            width = cells
        elif cells != width:
            broken.append(f"workstreams.md (fragments folded):{number}: {cells} cells, the table has {width} — escape a | as \\|")
    return broken


def test_every_row_of_the_register_has_its_table_s_cells():
    broken = broken_rows(ROOT)
    assert not broken, "\n".join(broken)


def test_a_fragment_s_row_is_checked_with_the_register(tmp_path):
    (tmp_path / "docs/governance/workstreams.d").mkdir(parents=True)
    (tmp_path / "docs/governance/workstreams.md").write_text(
        (ROOT / "docs/governance/workstreams.md").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "docs/governance/workstreams.d/D99998.md").write_text(
        "| D99998 | `a | b` | Done |\n", encoding="utf-8")
    assert len(broken_rows(tmp_path)) == 1
