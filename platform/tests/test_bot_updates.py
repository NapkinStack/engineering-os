"""#762: a dependency bot's pull request on a module that owes a test sheet failed T1 and K3 — the bot
writes neither, no session owns it, and it stayed red until someone edited its description by hand.
Decided on 2026-12-12: a pull request whose every commit is by one of the dependency bots owes no
deliverable and no hand-run sheet; the module's automated checks are its evidence, the approval stays,
and `critical` still owes its sheet. The exemption is said, never silent."""

from __future__ import annotations

import os
import subprocess

from napkinstack import cli
from test_guardrails import write_module
from test_plan import framed
from test_pull_request import CRITICAL, HIGH, IDENTITY, USER_FACING

DEPENDABOT = "49699333+dependabot[bot]@users.noreply.github.com"


def _git(root, *args: str, author: str = "test@example.invalid", committer: str | None = None) -> str:
    env = {**os.environ, **IDENTITY, "GIT_AUTHOR_EMAIL": author, "GIT_COMMITTER_EMAIL": committer or author}
    return subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True, text=True).stdout.strip()


def bump(root, manifest=USER_FACING, author: str = DEPENDABOT, committer: str | None = None,
         message: str = "Bump actions/setup-node from 4 to 5") -> tuple[str, str]:
    """A repository whose module `login` exists at the base; one commit by `author` changes it."""
    _git(root, "init", "-q", "--initial-branch=main")
    write_module(root, "login", manifest, {"src/page.txt": "page\n"})
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    base = _git(root, "rev-parse", "HEAD")
    (root / "modules/login/src/page.txt").write_text("page v5\n", encoding="utf-8")
    _git(root, "commit", "-q", "-am", message, author=author, committer=committer)
    framed(root)
    return base, _git(root, "rev-parse", "HEAD")


def pr_check(root, base: str, head: str, monkeypatch, body: str = "Bumps the action.") -> int:
    monkeypatch.setenv("PR_BODY", body)
    monkeypatch.setenv("PR_HEAD_SHA", head)
    monkeypatch.setenv("PR_LABELS", "")
    return cli.main(["pr-check", "--root", str(root), "--base", base])


def test_a_dependency_bot_s_update_owes_no_deliverable_and_no_hand_run_sheet(tmp_path, monkeypatch, capsys):
    base, head = bump(tmp_path)
    assert pr_check(tmp_path, base, head, monkeypatch) == 0
    out = capsys.readouterr().out
    assert "FAIL [T1]" not in out and "FAIL [K3]" not in out, out
    assert ("[dependency update] every commit is by dependabot[bot]: no deliverable and no hand-run test sheet "
            "are owed") in out, out
    assert "Test sheet      : not required — a dependency bot's update" in out, out


def test_a_forge_signed_commit_of_the_bot_is_still_the_bot_s(tmp_path, monkeypatch, capsys):
    """Dependabot's commits may be committed by the forge (web-flow, signed): the author is the bot."""
    base, head = bump(tmp_path, committer="noreply@github.com")
    assert pr_check(tmp_path, base, head, monkeypatch) == 0
    assert "[dependency update]" in capsys.readouterr().out


def test_a_person_s_commit_in_it_ends_the_exemption(tmp_path, monkeypatch, capsys):
    base, head = bump(tmp_path)
    (tmp_path / "modules/login/src/page.txt").write_text("page v5, fixed\n", encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "fix the bump")
    assert pr_check(tmp_path, base, _git(tmp_path, "rev-parse", "HEAD"), monkeypatch) == 1
    out = capsys.readouterr().out
    assert "FAIL [T1]" in out and "FAIL [K3]" in out and "[dependency update]" not in out, out


def test_a_person_co_authoring_it_or_another_bot_ends_it(tmp_path, monkeypatch, capsys):
    base, head = bump(tmp_path, message="Bump x\n\nCo-authored-by: dana <1+dana@users.noreply.github.com>")
    assert pr_check(tmp_path, base, head, monkeypatch) == 1
    assert "[dependency update]" not in capsys.readouterr().out
    other = tmp_path / "other"
    other.mkdir()
    base, head = bump(other, author="7+agent-app[bot]@users.noreply.github.com")
    assert pr_check(other, base, head, monkeypatch) == 1
    assert "[dependency update]" not in capsys.readouterr().out


def test_a_critical_module_still_owes_its_sheet(tmp_path, monkeypatch, capsys):
    base, head = bump(tmp_path, CRITICAL)
    assert pr_check(tmp_path, base, head, monkeypatch) == 1
    out = capsys.readouterr().out
    assert "FAIL [T1]" in out and "FAIL [K3]" not in out, out
    assert "no deliverable is owed, and the test sheet stays owed: modules/login is critical" in out, out


def test_an_opener_other_than_the_bot_ends_it(tmp_path, monkeypatch, capsys):
    """A commit's author is written by whoever commits, from a fork too; the opener is the forge's word."""
    base, head = bump(tmp_path)
    monkeypatch.setenv("PR_AUTHOR", "mallory")
    assert pr_check(tmp_path, base, head, monkeypatch) == 1
    out = capsys.readouterr().out
    assert "[dependency update]" not in out and "FAIL [T1]" in out, out
    monkeypatch.setenv("PR_AUTHOR", "dependabot[bot]")
    assert pr_check(tmp_path, base, head, monkeypatch) == 0
    assert "[dependency update]" in capsys.readouterr().out


def test_a_co_author_other_than_the_bot_ends_it_whatever_its_address(tmp_path, monkeypatch, capsys):
    for name, (trailers, code) in {
        "plain": ("Co-authored-by: Dana <dana@example.com>", 1),
        "beside the bot": (f"Co-authored-by: dependabot <{DEPENDABOT}>\nCo-authored-by: Dana <dana@example.com>", 1),
        "upper case": ("CO-AUTHORED-BY: Dana <dana@example.com>", 1),
        "space before the colon": ("Co-authored-by : Dana <dana@example.com>", 1),
        "no angle brackets": ("Co-authored-by: dana@example.com", 1),
        "another noreply": ("Co-authored-by: Dana <5+dana@users.noreply.github.com>", 1),
        "two addresses in one value": (f"Co-authored-by: d <{DEPENDABOT}> <dana@example.com>", 1),
        "the bot's own": (f"Co-authored-by: dependabot <{DEPENDABOT}>", 0),
    }.items():
        root = tmp_path / name.replace(" ", "-").replace("'", "")
        root.mkdir()
        base, head = bump(root, message=f"Bump x\n\n{trailers}")
        assert pr_check(root, base, head, monkeypatch) == code, name
        assert ("[dependency update]" in capsys.readouterr().out) == (code == 0), name


def test_two_bots_are_no_one_bot_s_update(tmp_path, monkeypatch, capsys):
    base, _ = bump(tmp_path)
    (tmp_path / "modules/login/src/page.txt").write_text("page v6\n", encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "Update x", author="2+renovate[bot]@users.noreply.github.com")
    assert pr_check(tmp_path, base, _git(tmp_path, "rev-parse", "HEAD"), monkeypatch) == 1
    assert "[dependency update]" not in capsys.readouterr().out


def _forge_merged(root, edit: bool, by: str = "noreply@github.com") -> tuple[str, str]:
    """The bot's branch, then the forge's "Update branch" merge of a newer main — with a person's edit in
    the merge itself when `edit`, committed by `by`. Returns main's tip (the base) and the merge."""
    bump(root)
    _git(root, "branch", "bump")
    _git(root, "reset", "-q", "--hard", "HEAD~1")
    (root / "README.md").write_text("readme\n", encoding="utf-8")
    _git(root, "add", "README.md")
    _git(root, "commit", "-q", "-m", "docs on main")
    base = _git(root, "rev-parse", "HEAD")
    _git(root, "checkout", "-q", "bump")
    _git(root, "merge", "-q", "--no-commit", "main")
    if edit:
        (root / "modules/login/src/page.txt").write_text("page v5, and mine\n", encoding="utf-8")
        _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "Merge branch 'main' into bump", author=by, committer=by)
    framed(root)
    return base, _git(root, "rev-parse", "HEAD")


def test_the_forge_s_merge_keeps_it_and_a_merge_writing_a_change_ends_it(tmp_path, monkeypatch, capsys):
    clean, edited = tmp_path / "clean", tmp_path / "edited"
    clean.mkdir()
    edited.mkdir()
    base, head = _forge_merged(clean, edit=False)
    assert pr_check(clean, base, head, monkeypatch) == 0
    assert "[dependency update]" in capsys.readouterr().out
    base, head = _forge_merged(edited, edit=True)
    assert pr_check(edited, base, head, monkeypatch) == 1
    assert "[dependency update]" not in capsys.readouterr().out


def test_a_person_committing_the_bot_s_commit_ends_it(tmp_path, monkeypatch, capsys):
    """An amend keeps the bot as author and writes a person as committer: the change is no longer the bot's."""
    base, head = bump(tmp_path, committer="dana@example.com")
    assert pr_check(tmp_path, base, head, monkeypatch) == 1
    out = capsys.readouterr().out
    assert "[dependency update]" not in out and "FAIL [T1]" in out, out


def test_a_clean_merge_committed_by_a_person_ends_it(tmp_path, monkeypatch, capsys):
    """Only the forge's own merge is carried: the same clean merge, committed by a person, is a person's commit."""
    base, head = _forge_merged(tmp_path, edit=False, by="dana@example.com")
    assert pr_check(tmp_path, base, head, monkeypatch) == 1
    assert "[dependency update]" not in capsys.readouterr().out


def test_each_dependency_bot_alone_is_exempt_and_the_opener_is_read_in_any_case(tmp_path, monkeypatch, capsys):
    for index, author in enumerate(["29139614+renovate[bot]@users.noreply.github.com",
                                    "66853113+pre-commit-ci[bot]@users.noreply.github.com"]):
        root = tmp_path / str(index)
        root.mkdir()
        base, head = bump(root, author=author)
        assert pr_check(root, base, head, monkeypatch) == 0, author
        assert "[dependency update]" in capsys.readouterr().out, author
    root = tmp_path / "opener"
    root.mkdir()
    base, head = bump(root)
    monkeypatch.setenv("PR_AUTHOR", "Dependabot[bot]")
    assert pr_check(root, base, head, monkeypatch) == 0
    monkeypatch.setenv("PR_AUTHOR", "renovate[bot]")
    assert pr_check(root, base, head, monkeypatch) == 1


def test_a_high_module_owes_no_hand_run_sheet(tmp_path, monkeypatch, capsys):
    base, head = bump(tmp_path, HIGH)
    assert pr_check(tmp_path, base, head, monkeypatch) == 0
    assert "no hand-run test sheet" in capsys.readouterr().out


def test_a_conflict_resolved_by_hand_under_the_forge_s_name_ends_it(tmp_path, monkeypatch, capsys):
    """git cannot rebuild a merge whose conflict a hand resolved: it is not the forge's own."""
    bump(tmp_path)
    _git(tmp_path, "branch", "bump")
    _git(tmp_path, "reset", "-q", "--hard", "HEAD~1")
    (tmp_path / "modules/login/src/page.txt").write_text("page main\n", encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "main edit")
    base = _git(tmp_path, "rev-parse", "HEAD")
    _git(tmp_path, "checkout", "-q", "bump")
    subprocess.run(["git", "merge", "-q", "--no-commit", "main"], cwd=tmp_path, capture_output=True)
    (tmp_path / "modules/login/src/page.txt").write_text("page v5\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "Merge main", author="noreply@github.com")
    framed(tmp_path)
    assert pr_check(tmp_path, base, _git(tmp_path, "rev-parse", "HEAD"), monkeypatch) == 1
    assert "[dependency update]" not in capsys.readouterr().out
