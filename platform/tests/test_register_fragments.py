"""D403, #775: each pull request writes its register row as a fragment of its own,
`docs/governance/workstreams.d/D<n>.md`, so two concurrent pull requests never touch one line;
the version pull request folds them into the register (`python platform/register.py fold`).
The register's tests read the register with its fragments folded. Run by platform/tests/run.sh.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform"))

import register  # noqa: E402

TEXT = """# Workstreams

## Open

| # | What | Waits for |
|---|---|---|
| D9 | x | y |

## The record

| # | Workstream or defect | Status |
|---|---|---|
| D7 | **Seven** | Done |
| D10 | **Ten** | Done |
| v0.6.0 | **A version** | Done |

### Defects of the first audit

| # | Observation | Handled by |
|---|---|---|
| D1 | one | C0 |
"""


def tree(tmp_path: Path, fragments: dict[str, str]) -> Path:
    (tmp_path / "docs/governance/workstreams.d").mkdir(parents=True)
    (tmp_path / "docs/governance/workstreams.md").write_text(TEXT, encoding="utf-8")
    for name, row in fragments.items():
        (tmp_path / "docs/governance/workstreams.d" / name).write_text(row, encoding="utf-8")
    return tmp_path


def test_the_folded_register_holds_each_fragment_s_row_after_the_last_numbered_row_in_order(tmp_path):
    root = tree(tmp_path, {"D100.md": "| D100 | **Hundred** | Done |\n", "D11.md": "| D11 | **Eleven** | Done |\n"})
    lines = register.folded(root).splitlines()
    assert lines[lines.index("| D10 | **Ten** | Done |") + 1:][:3] == [
        "| D11 | **Eleven** | Done |", "| D100 | **Hundred** | Done |", "| v0.6.0 | **A version** | Done |"]


def test_fold_writes_the_register_and_removes_the_fragments(tmp_path):
    root = tree(tmp_path, {"D11.md": "| D11 | **Eleven** | Done |\n"})
    assert register.main(["fold", "--root", str(root)]) == 0
    assert "| D11 | **Eleven** | Done |" in (root / "docs/governance/workstreams.md").read_text(encoding="utf-8")
    assert not list((root / "docs/governance/workstreams.d").glob("D*.md"))


def test_fold_keeps_the_folder_s_readme(tmp_path):
    root = tree(tmp_path, {"README.md": "what this folder is\n", "D11.md": "| D11 | **Eleven** | Done |\n"})
    register.main(["fold", "--root", str(root)])
    assert (root / "docs/governance/workstreams.d/README.md").exists()


@pytest.mark.parametrize("name, row, said", [
    ("D11.md", "| D12 | **Twelve** | Done |\n", "D11.md holds the row of D12"),
    ("D11.md", "| D11 | a | Done |\n| D13 | b | Done |\n", "D11.md: one row, found 2"),
    ("D11.md", "D11 — eleven\n", "D11.md: one row, found 0"),
    ("D10.md", "| D10 | **Ten again** | Done |\n", "D10 already has its row in workstreams.md"),
    ("notes.md", "| D11 | x | Done |\n", "notes.md: a fragment is named D<n>.md"),
    ("d11.md", "| D11 | x | Done |\n", "d11.md: a fragment is named D<n>.md"),
    ("D011.md", "| D11 | x | Done |\n", "D011.md: a fragment is named D<n>.md"),
    ("D11", "| D11 | x | Done |\n", "D11: a fragment is named D<n>.md"),
    ("D11.txt", "| D11 | x | Done |\n", "D11.txt: a fragment is named D<n>.md"),
    ("D11.md~", "| D11 | x | Done |\n", "D11.md~: a fragment is named D<n>.md"),
    ("D11.md", "| **D11** | x | Done |\n", "D11.md holds the row of no D<n>"),
    ("D11.md", "| D11x | x | Done |\n", "D11.md holds the row of no D<n>"),
    ("D11.md", "| # | What | Status |\n|---|---|---|\n| D11 | x | Done |\n", "D11.md: one row, found 3"),
    ("D1.md", "| D1 | **One again** | Done |\n", "D1 already has its row in workstreams.md"),
])

def test_a_wrong_fragment_is_refused_naming_the_file_and_the_action(tmp_path, name, row, said):
    root = tree(tmp_path, {name: row})
    with pytest.raises(register.Wrong, match=said):
        register.folded(root)


def test_a_wrong_fragment_stops_the_fold_and_changes_nothing(tmp_path, capsys):
    root = tree(tmp_path, {"D11.md": "| D11 | ok | Done |\n", "D12.md": "| D13 | wrong | Done |\n"})
    assert register.main(["fold", "--root", str(root)]) == 1
    assert "D12.md holds the row of D13" in capsys.readouterr().out
    assert (root / "docs/governance/workstreams.md").read_text(encoding="utf-8") == TEXT
    assert (root / "docs/governance/workstreams.d/D11.md").exists()


def test_with_no_fragment_the_register_is_unchanged(tmp_path):
    assert register.folded(tree(tmp_path, {})) == TEXT


def test_this_repository_s_fragments_fold():
    register.folded(ROOT)


def test_fold_runs_as_a_script(tmp_path):
    root = tree(tmp_path, {"D11.md": "| D11 | **Eleven** | Done |\n"})
    done = subprocess.run([sys.executable, str(ROOT / "platform/register.py"), "fold", "--root", str(root)],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "folded 1 fragment" in done.stdout


def test_an_open_workstream_s_fragment_folds_beside_its_line_in_the_open_table(tmp_path):
    # D9 is listed in the Open table by hand; its record row comes as a fragment (#778's verifier).
    root = tree(tmp_path, {"D9.md": "| D9 | **Nine** | **Open** |\n"})
    lines = register.folded(root).splitlines()
    assert lines[lines.index("| D10 | **Ten** | Done |") + 1] == "| D9 | **Nine** | **Open** |"


@pytest.mark.parametrize("text, said", [
    ("# Workstreams\n\n| D7 | x | Done |\n", "no '## The record' section"),
    ("# Workstreams\n\n## The record\n\nnothing yet\n", "no numbered row in '## The record'"),
])
def test_a_register_with_no_place_for_the_rows_is_said(tmp_path, text, said):
    root = tree(tmp_path, {"D11.md": "| D11 | x | Done |\n"})
    (root / "docs/governance/workstreams.md").write_text(text, encoding="utf-8")
    with pytest.raises(register.Wrong, match=said):
        register.folded(root)


def test_a_folder_in_the_fragments_is_refused_as_misnamed(tmp_path):
    root = tree(tmp_path, {})
    (root / "docs/governance/workstreams.d/D11.md").mkdir()
    with pytest.raises(register.Wrong, match="D11.md: a fragment is named D<n>.md"):
        register.folded(root)
