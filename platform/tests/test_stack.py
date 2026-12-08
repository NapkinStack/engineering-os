"""A split deliverable as a stack (#669): each part opened on the branch of the part below. What the
engine reads of a part, measured before the method was written (05-workflow.md §4): its base is the
part below, and against it the budget, the modules and the authors are the part's alone; against the
default branch they hold every part beneath it; after a squash of the part below, the part is moved
onto the default branch with `git rebase --onto` and is again measured alone."""

import subprocess
from pathlib import Path

import pytest

from napkinstack import pull_request
from napkinstack.fitness import pr_scope

IDENTITY = {"GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for name, value in IDENTITY.items():
        monkeypatch.setenv(name, value)
    for name in ("MAX_LINES", "MAX_FILES", "NSTACK_AGENT"):
        monkeypatch.delenv(name, raising=False)


def git(root: Path, *args: str) -> str:
    # merge.ff set here: a workstation's `merge.ff false` refuses --squash.
    return subprocess.run(["git", "-c", "merge.ff=true", *args], cwd=root, capture_output=True, text=True,
                          check=True).stdout.strip()


def part(root: Path, branch: str, name: str, session: str) -> None:
    git(root, "switch", "-q", "-c", branch)
    (root / "modules/a" / name).write_text("".join(f"{n}\n" for n in range(300)), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", f"D7 ({branch[-1]}/2) — {name}\n\nAgent-Session: {session}")


def stack(tmp_path: Path) -> Path:
    """Two parts of 300 lines each in one module, under the default budget of 400."""
    root = tmp_path / "p"
    (root / "modules/a").mkdir(parents=True)
    git(root, "init", "-q", "--initial-branch=main")
    (root / ".copier-answers.yml").write_text("_commit: v0.38.0\n", encoding="utf-8")
    (root / "modules/a/x.txt").write_text("0\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    part(root, "part1", "one.txt", "s-one")
    part(root, "part2", "two.txt", "s-two")
    return root


def scope(root: Path, base: str, capsys) -> str:
    assert pr_scope.run(root, base) == 0
    return capsys.readouterr().out


def test_a_part_is_measured_against_the_part_below_alone(tmp_path, capsys):
    out = scope(stack(tmp_path), "part1", capsys)
    assert "300/400 lines, 1/15 files" in out and "P2" not in out, out


def test_against_the_default_branch_a_part_is_measured_with_every_part_beneath_it(tmp_path, capsys):
    """What `nstack attest` measures at its default base, the default branch: a warning the part alone
    does not earn."""
    out = scope(stack(tmp_path), "main", capsys)
    assert "600/400 lines, 2/15 files" in out and "WARNING [P2]" in out, out


def test_after_a_squash_of_the_part_below_the_part_moved_onto_the_default_branch_is_measured_alone(tmp_path, capsys):
    root = stack(tmp_path)
    below = git(root, "rev-parse", "part1")
    git(root, "switch", "-q", "main")
    git(root, "merge", "-q", "--squash", "part1")
    git(root, "commit", "-q", "-m", "D7 (1/2) — one.txt (#1)")
    git(root, "switch", "-q", "part2")
    assert "600/400 lines" in scope(root, "main", capsys)  # still carrying the commits the squash rewrote
    git(root, "rebase", "-q", "--onto", "main", below)
    assert "300/400 lines, 1/15 files" in scope(root, "main", capsys)


def test_a_part_s_authors_are_its_own_and_an_update_from_the_part_below_adds_none(tmp_path):
    """T2 per part: the verifier of a part is judged against that part's sessions only. An update merged
    by a hand that names no session adds none; an agent's merge names its own (D301), counted as the
    part's."""
    root = stack(tmp_path)
    assert pull_request.authors(root, "part1", "HEAD", "")[1] == {"s-two"}
    assert pull_request.authors(root, "main", "HEAD", "")[1] == {"s-one", "s-two"}
    git(root, "switch", "-q", "part1")
    (root / "modules/a/x.txt").write_text("1\n", encoding="utf-8")
    git(root, "commit", "-q", "-am", "D7 (1/2) — a review note\n\nAgent-Session: s-one")
    git(root, "switch", "-q", "part2")
    git(root, "merge", "-q", "--no-ff", "--no-edit", "part1")  # the one update, by a merge
    assert pull_request.authors(root, "part1", "HEAD", "")[1] == {"s-two"}
