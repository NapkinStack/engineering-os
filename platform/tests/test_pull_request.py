"""
Pull request rules read from the description (PDR-0003, PDR-0002): every rule proves it
fails (P5) and names itself (P6). Run by platform/tests/run.sh.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from conftest import RUN_DAY
from napkinstack import cli, pull_request
from test_guardrails import VALID, degrade, write_module
from test_plan import CHARTER, cycle, deliverable, framed, write

IDENTITY = {"GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
USER_FACING = degrade(module__user_facing=True)
HIGH = degrade(module__criticality="high")
PROTOTYPE_FACING = degrade(module__criticality="prototype", module__user_facing=True)
CRITICAL = degrade(module__criticality="critical", docs__runbook="docs/runbook.md")


def git(root, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, env={**os.environ, **IDENTITY}, check=True,
                          capture_output=True, text=True).stdout.strip()


def change(root, manifest=VALID, frame: bool = True) -> tuple[str, str]:
    """A repository whose second commit changes the module `login`; returns (base, head).
    `frame`: an accepted charter and cycle, whose deliverable D1 is ready."""
    git(root, "init", "-q", "--initial-branch=main")
    git(root, "commit", "-q", "--allow-empty", "-m", "base")
    base = git(root, "rev-parse", "HEAD")
    write_module(root, "login", manifest, {"src/page.txt": "page\n"})
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "change")
    if frame:  # a commit may bring the framing in: its cycle is accepted with its lots (C13)
        framed(root, cycles={"01-first.md": cycle(lots=[{"id": "L1", "deliverables": ["D1"], "alone": "the only one"}])})
    return base, git(root, "rev-parse", "HEAD")


def sheet(*rows: tuple[str, ...], verifier: str = "session verifier-7 — ran the sheet before the diff",
          confirmed: bool = False) -> str:
    columns = "| # | Given · when · then | Kind | Result | Evidence | Commit |"
    if confirmed:  # the optional column of T4: present in the template, read only when needed
        columns = columns + " Confirmed |"
    lines = ["## Test sheet", "", f"Verifier: {verifier}", "",
             columns, "|" + "---|" * (columns.count("|") - 1)]
    return "\n".join([*lines, *(f"| {' | '.join(row)} |" for row in rows), "", "## Summary", ""])


def check(root, base: str, head: str, body: str, monkeypatch, labels: str = "",
          deliverable_line: str | None = "Deliverable: D1") -> int:
    text = body.replace("{head}", head[:7])
    monkeypatch.setenv("PR_BODY", f"{deliverable_line}\n\n{text}" if deliverable_line else text)
    monkeypatch.setenv("PR_HEAD_SHA", head)
    monkeypatch.setenv("PR_LABELS", labels)
    return cli.main(["pr-check", "--root", str(root), "--base", base])


PASSED = ("S1", "Given an account, when the password is valid, then the dashboard", "automated",
          "passed", "https://ci.example/run/1", "{head}")
OLD = "1111111"  # a commit that is not the head: the evidence was produced before the last fix
EXPLORED_OLD = ("S2", "Given the form, when it is submitted, then the page confirms",
                "explored", "passed", "https://ci.example/shot/2", OLD)
AUTOMATED_OLD = ("S3", "Given a user, when they sign in, then the session opens",
                 "automated", "passed", "https://ci.example/run/3", OLD)
HUMAN = ("S8", "Given a real mailbox, when a reset is asked, then the email arrives",
         "human only — no test mailbox", "not verified", "—", "—")
TEMPLATE = ("S1", "<Given …, when …, then …>", "<automated · explored · human only — reason>",
            "<passed · failed · not verified>", "<link>", "<commit>")

SHEET_CASES = {
    "T1 user-facing module without a sheet": (USER_FACING, "No sheet here.", "FAIL [T1] Test sheet missing", 1),
    "T1 high criticality without a sheet": (HIGH, "", "(criticality high)", 1),
    "T1 the template's row only": (USER_FACING, sheet(TEMPLATE), "FAIL [T1]", 1),
    "T1 a standard module needs none": (VALID, "", "Test sheet      : not required", 0),
    # The matrix of 05-workflow.md §7: at `prototype` the sheet is never required, and that is
    # what the value buys. A throwaway a user sees costs no verifier (M11a).
    "T1 a user-facing prototype needs none": (PROTOTYPE_FACING, "", "Test sheet      : not required", 0),
    # P6 on a threshold: the refusal says what the value below would have changed, so that
    # the reader can judge the declaration instead of only obeying it.
    "T1 the refusal names the value below": (HIGH, "", "at standard it would be required only", 1),
    "T2 no verifier": (USER_FACING, sheet(PASSED, verifier="<@handle, or session and the agent session's identifier>"),
                       "FAIL [T2] Test sheet: no verifier", 1),
    "T2 a verifier named in prose only (D32)": (USER_FACING, sheet(PASSED, verifier="a fresh agent session"),
                                               "FAIL [T2] Test sheet: the verifier is not named", 1),
    "T2 'session' inside a sentence names no session": (
        USER_FACING, sheet(PASSED, verifier="a session other than the author's"),
        "FAIL [T2] Test sheet: the verifier is not named", 1),
    "T2 a handle inside a sentence is a name": (USER_FACING, sheet(PASSED, verifier="@dana — ran it on staging"),
                                                "Pull request rules: compliant.", 0),
    "T2 missing column": (USER_FACING, "## Test sheet\n\nVerifier: x\n\n| # | Kind | Result |\n|---|---|---|\n| S1 | explored | passed |\n",
                          "FAIL [T2] Test sheet: columns missing", 1),
    "T2 unknown kind": (USER_FACING, sheet(("S1", "Given x", "guessed", "passed", "link", "{head}")), "FAIL [T2] scenario S1: kind", 1),
    "T2 unknown result": (USER_FACING, sheet(("S1", "Given x", "explored", "ok", "link", "{head}")), "FAIL [T2] scenario S1: result", 1),
    "T3 passed without evidence": (USER_FACING, sheet(("S1", "Given x", "explored", "passed", "—", "{head}")), "FAIL [T3] scenario S1", 1),
    # T4 stops being a ratchet. An explored scenario keeps the commit its evidence was produced
    # on, and the sheet confirms at the head: one line instead of a full round (D71).
    "T4 an explored scenario confirmed at the head passes": (
        USER_FACING, sheet((*EXPLORED_OLD, "{head} — only modules/login/src/page.txt changed since"),
                           confirmed=True), "Pull request rules: compliant.", 0),
    # A second confirmation joins the first: each clause of the cell starts with its commit (#288).
    "T4 the head confirmed after an earlier confirmation passes": (
        USER_FACING, sheet((*EXPLORED_OLD, f"{OLD} — the first fix; {{head}} — the default branch merged in"),
                           confirmed=True), "Pull request rules: compliant.", 0),
    "T4 the head named inside a clause is no confirmation": (
        USER_FACING, sheet((*EXPLORED_OLD, f"{OLD} — read again at {{head}}"), confirmed=True),
        "not confirmed on it: S2", 1),
    "T4 an explored scenario with no confirmation is refused": (
        USER_FACING, sheet(EXPLORED_OLD), "add the head commit in a Confirmed column", 1),
    # At `critical` nothing stands in for a re-run. That is the rerun_at_head row of the matrix,
    # and the first thing the top value has ever cost that `high` does not.
    "T4 at criticality critical a confirmation does not stand in": (
        CRITICAL, sheet((*EXPLORED_OLD, "{head} — nothing that touches it"), confirmed=True),
        "At criticality critical every scenario is re-run at the head", 1),
    # An automated scenario is cheap to re-run and CI re-runs it anyway: no relief for it.
    "T4 an automated scenario is re-run, never confirmed": (
        USER_FACING, sheet((*AUTOMATED_OLD, "{head} — nothing that touches it"), confirmed=True),
        "run them again on the head commit", 1),
    "T5 failed": (USER_FACING, sheet(("S1", "Given x", "explored", "**failed** — the button is hidden", "link", "{head}")),
                  "FAIL [T5] scenario S1: failed", 1),
    "T5 not verified": (USER_FACING, sheet(("S1", "Given x", "automated", "not verified", "—", "—")),
                        "FAIL [T5] scenario S1: not verified", 1),
    "compliant, human only listed apart": (USER_FACING, sheet(PASSED, HUMAN),
                                           "For the approver, human only: S8 — no test mailbox", 0),
}


def test_a_fix_costs_a_confirmation_not_a_round(tmp_path, capsys, monkeypatch):
    """D71, measured on the pilot: six scenarios, three blockers fixed after the first
    verification, and T4 called the whole sheet stale each time — six rounds on one read-only
    module, three of whose eleven defects were introduced by the late rounds themselves.

    The same sheet now passes with one confirmation: the automated scenarios are replayed by CI at
    the head, the three explored by hand keep the commit their evidence was produced on and are
    confirmed on the head. And the refusal, when a confirmation is missing, names that scenario
    alone — not the five that are fine."""
    base, head = change(tmp_path, USER_FACING)
    explored = [(f"S{n}", f"Given step {n}, when it runs, then the page shows it", "explored",
                 "passed", f"https://ci.example/shot/{n}", OLD) for n in (1, 2, 3)]
    automated = [(f"S{n}", f"Given step {n}, when it runs, then the log says so", "automated",
                  "passed", f"https://ci.example/run/{n}", "{head}") for n in (4, 5, 6)]
    confirmation = "{head} — three fixes under src/, none inside this scenario's path"
    whole = sheet(*[(*row, confirmation) for row in explored], *[(*row, "") for row in automated],
                  confirmed=True)
    assert check(tmp_path, base, head, whole, monkeypatch) == 0, capsys.readouterr().out
    assert "compliant" in capsys.readouterr().out

    one_missing = sheet((*explored[0], ""), *[(*row, confirmation) for row in explored[1:]],
                        *[(*row, "") for row in automated], confirmed=True)
    assert check(tmp_path, base, head, one_missing, monkeypatch) == 1
    output = capsys.readouterr().out
    assert "not confirmed on it: S1." in output, output
    assert "S2" not in output.split("not confirmed on it:")[1], output


@pytest.mark.parametrize(("manifest", "body", "expected", "code"), SHEET_CASES.values(), ids=SHEET_CASES.keys())
def test_test_sheet(tmp_path, capsys, monkeypatch, manifest, body, expected, code):
    base, head = change(tmp_path, manifest)
    result = check(tmp_path, base, head, body, monkeypatch)
    output = capsys.readouterr().out
    assert expected in output, output
    assert result == code, output


AGENT = "330339777+napkinstack-agent[bot]@users.noreply.github.com"
AUTHORSHIP = {
    "the pull request's author": ({}, "", "@alice", "alice", "FAIL [T2] Test sheet: the verifier @alice is an author", 1),
    "a commit's author": ({"GIT_AUTHOR_EMAIL": "123+bob@users.noreply.github.com"}, "", "@bob", "alice",
                          "the verifier @bob is an author", 1),
    "a co-author": ({}, "Co-authored-by: Carol <7+carol@users.noreply.github.com>", "@Carol", "alice",
                    "the verifier @carol is an author", 1),
    "the App, named as a person": ({"GIT_AUTHOR_EMAIL": AGENT}, "Agent-Session: author-1", "@napkinstack-agent",
                                   "alice", "the verifier @napkinstack-agent is an author", 1),
    "the App, named as a bot": ({"GIT_AUTHOR_EMAIL": AGENT}, "Agent-Session: author-1", "@napkinstack-agent[bot]",
                                "alice", "the verifier @napkinstack-agent is an author", 1),
    "one author among the names": ({}, "", "@dana, then @alice", "alice", "the verifier @alice is an author", 1),
    "the session, with a full stop (D40)": ({"GIT_AUTHOR_EMAIL": AGENT}, "Agent-Session: author-1", "session author-1.",
                                            "alice", "the verifier, session author-1, wrote commits", 1),
    "the session, in capitals (D40)": ({"GIT_AUTHOR_EMAIL": AGENT}, "Agent-Session: author-1", "session AUTHOR-1",
                                       "alice", "the verifier, session author-1, wrote commits", 1),
    "the session that wrote it": ({"GIT_AUTHOR_EMAIL": AGENT}, "Agent-Session: author-1", "session author-1",
                                  "napkinstack-agent[bot]", "the verifier, session author-1, wrote commits", 1),
    "an agent commit naming no session": ({"GIT_AUTHOR_EMAIL": AGENT}, "", "session verifier-7",
                                          "napkinstack-agent[bot]", "an agent's commits name no session", 1),
    "a Dependabot commit, a session verifying (D339)": (
        {"GIT_AUTHOR_EMAIL": "49699333+dependabot[bot]@users.noreply.github.com", "GIT_COMMITTER_EMAIL": "noreply@github.com"},
        "", "session verifier-7", "dependabot[bot]", "Pull request rules: compliant.", 0),
    "a Renovate commit, a session verifying (D339)": (
        {"GIT_AUTHOR_EMAIL": "29139614+renovate[bot]@users.noreply.github.com",
         "GIT_COMMITTER_EMAIL": "29139614+renovate[bot]@users.noreply.github.com"},
        "", "session verifier-7", "renovate[bot]", "Pull request rules: compliant.", 0),
    "Dependabot is still an author (D339)": (
        {"GIT_AUTHOR_EMAIL": "49699333+dependabot[bot]@users.noreply.github.com"}, "", "@dependabot", "alice",
        "the verifier @dependabot is an author", 1),
    "another App's commit naming no session (D339)": (
        {"GIT_AUTHOR_EMAIL": "12345678+another-agent[bot]@users.noreply.github.com"}, "", "session verifier-7",
        "alice", "an agent's commits name no session", 1),
    "a workflow's commit naming no session (D339)": (
        {"GIT_AUTHOR_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com"}, "", "session verifier-7",
        "alice", "an agent's commits name no session", 1),
    "another session: compliant": ({"GIT_AUTHOR_EMAIL": AGENT}, "Agent-Session: author-1", "session verifier-7",
                                   "napkinstack-agent[bot]", "Pull request rules: compliant.", 0),
    "another person: compliant": ({"GIT_AUTHOR_EMAIL": AGENT}, "Agent-Session: author-1", "@dana",
                                  "napkinstack-agent[bot]", "Pull request rules: compliant.", 0),
}


@pytest.mark.parametrize(("identity", "trailer", "verifier", "opener", "expected", "code"),
                         AUTHORSHIP.values(), ids=AUTHORSHIP.keys())
def test_the_verifier_is_not_an_author(tmp_path, capsys, monkeypatch, identity, trailer, verifier, opener,
                                       expected, code):
    """D32: T2 compares the verifier with the change's authors, people and sessions."""
    base, _ = change(tmp_path, USER_FACING)
    (tmp_path / "modules" / "login" / "src" / "page.txt").write_text("page, fixed\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    subprocess.run(["git", "commit", "-q", "-m", "fix", *(["-m", trailer] if trailer else [])], cwd=tmp_path,
                   env={**os.environ, **IDENTITY, **identity}, check=True)
    head = git(tmp_path, "rev-parse", "HEAD")
    monkeypatch.setenv("PR_AUTHOR", opener)
    result = check(tmp_path, base, head, sheet(PASSED, verifier=verifier), monkeypatch)
    output = capsys.readouterr().out
    assert expected in output, output
    assert result == code, output


def test_the_authors_are_the_commits_the_pull_request_brings(tmp_path, capsys, monkeypatch):
    """CI checks out a merge commit, and updating a branch merges the base in: neither is the
    change's author, and the base's own commits are not either. An agent's merge names its
    session, as every commit it makes (D301)."""
    agent = {**os.environ, **IDENTITY, "GIT_AUTHOR_EMAIL": AGENT, "GIT_COMMITTER_EMAIL": AGENT}
    base, _ = change(tmp_path, USER_FACING)
    git(tmp_path, "checkout", "-q", "-b", "feature")
    (tmp_path / "modules" / "login" / "src" / "page.txt").write_text("page, fixed\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    subprocess.run(["git", "commit", "-q", "-m", "fix", "-m", "Agent-Session: author-1"], cwd=tmp_path,
                   env=agent, check=True)
    git(tmp_path, "checkout", "-q", "main")
    (tmp_path / "NOTES.md").write_text("on main\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    subprocess.run(["git", "commit", "-q", "-m", "main moves on"], cwd=tmp_path, env=agent, check=True)
    git(tmp_path, "checkout", "-q", "feature")
    subprocess.run(["git", "merge", "-q", "main", "-m", "Merge main", "-m", "Agent-Session: author-1"],
                   cwd=tmp_path, env=agent, check=True)
    head = git(tmp_path, "rev-parse", "HEAD")
    monkeypatch.setenv("PR_AUTHOR", "napkinstack-agent[bot]")
    result = check(tmp_path, "main", head, sheet(PASSED, verifier="session verifier-7"), monkeypatch)
    output = capsys.readouterr().out
    assert "Pull request rules: compliant." in output and result == 0, output


def test_a_file_moved_out_of_a_user_facing_module(tmp_path, capsys, monkeypatch):
    """D38: git reports the rename under its new name; the module it left changes too."""
    base, _ = change(tmp_path, USER_FACING)
    write_module(tmp_path, "other", degrade(module__name="other"))
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "another module")
    base = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "mv", "modules/login/src/page.txt", "modules/other/page.txt")
    git(tmp_path, "commit", "-q", "-m", "move")
    head = git(tmp_path, "rev-parse", "HEAD")
    assert check(tmp_path, base, head, "No sheet.", monkeypatch) == 1
    assert "modules/login (criticality standard, user-facing)" in capsys.readouterr().out


def test_a_criticality_moved_in_a_framed_project_is_delivery_work(tmp_path, capsys, monkeypatch):
    """D184: the decider's call, so it names its deliverable or says out of cycle, as any change does."""
    framed(tmp_path)
    base, head = revise(tmp_path, {"MANIFEST.yaml": yaml.safe_dump(degrade(VALID, module__criticality="prototype"))})
    assert check(tmp_path, base, head, "", monkeypatch, deliverable_line=None) == 1
    assert "FAIL [K" in capsys.readouterr().out


def test_a_short_row_is_a_finding_not_a_crash(tmp_path, capsys, monkeypatch):
    """D40: a row missing its last cells is read as empty ones."""
    base, head = change(tmp_path, USER_FACING)
    body = "## Test sheet\n\nVerifier: @dana\n\n| # | Given · when · then | Kind | Result | Evidence | Commit |\n" \
           "|---|---|---|---|---|---|\n| S1 | Given x, when y, then z | automated | passed |\n"
    assert check(tmp_path, base, head, body, monkeypatch) == 1
    assert "FAIL [T3] scenario S1: passed without evidence" in capsys.readouterr().out


SHEET = "## Test sheet\n\nVerifier: @dana\n\n| # | Given · when · then | Kind | Result | Evidence | Commit |\n" \
        "|---|---|---|---|---|---|\n"


def test_a_pipe_in_a_cell_is_said_not_read_as_missing_evidence(tmp_path, capsys, monkeypatch):
    """#317: GitHub splits a cell at a bare | even in a code span, and so does the check; the extra
    cell is named, never mistaken for evidence that is not there."""
    base, head = change(tmp_path, USER_FACING)
    body = SHEET + f"| S1 | Given x, when y, then z | automated | passed | `ab|cd` | `{head[:7]}` |\n"
    assert check(tmp_path, base, head, body, monkeypatch) == 1
    out = capsys.readouterr().out
    assert "FAIL [T2] scenario S1: a | splits its row (7 cells, the header 6)" in out and r"\|" in out
    assert "T3" not in out


SEVEN = SHEET.replace("| Commit |", "| Commit | Confirmed |").replace("|---|---|---|---|---|---|", "|---|---|---|---|---|---|---|")


@pytest.mark.parametrize("cells", ["`ab|cd` | `{head}`", "ab | cd | `{head}`"], ids=["in a code span", "bare"])
def test_a_pipe_is_said_under_the_template_s_seven_columns_too(tmp_path, capsys, monkeypatch, cells):
    """A short row plus one pipe has as many cells as the header."""
    base, head = change(tmp_path, USER_FACING)
    body = SEVEN + "| S1 | Given x, when y, then z | automated | passed | " + cells.format(head=head[:7]) + " |\n"
    assert check(tmp_path, base, head, body, monkeypatch) == 1
    out = capsys.readouterr().out
    assert "a | splits its row" in out and "T3" not in out


@pytest.mark.parametrize("tail", ["|", " ok by me |"], ids=["an empty cell", "a remark"])
def test_cells_beyond_the_header_on_a_readable_row_stay_ignored(tmp_path, capsys, monkeypatch, tail):
    base, head = change(tmp_path, USER_FACING)
    body = SHEET + f"| S1 | Given x, when y, then z | automated | passed | a log | `{head[:7]}` |{tail}\n"
    assert check(tmp_path, base, head, body, monkeypatch) == 0, capsys.readouterr().out


@pytest.mark.parametrize("evidence", ["log says `foo", "``a`b``", "`` ` `` is the quote"])
def test_a_backtick_with_no_pipe_splits_nothing(tmp_path, capsys, monkeypatch, evidence):
    base, head = change(tmp_path, USER_FACING)
    body = SEVEN + f"| S1 | Given x, when y, then z | explored | passed | {evidence} | `{head[:7]}` | — |\n"
    assert check(tmp_path, base, head, body, monkeypatch) == 0, capsys.readouterr().out


@pytest.mark.parametrize("sheet, cells", [
    (SHEET, "— | — | remark"), (SEVEN, "— |  | `abcdef1`")], ids=["a remark beyond the header", "a hash in Confirmed"])
def test_a_human_only_row_owes_no_commit_and_reads_well(tmp_path, capsys, monkeypatch, sheet, cells):
    base, head = change(tmp_path, USER_FACING)
    body = sheet + f"| S1 | Given x, when y, then z | human only — a real call | not verified | {cells} |\n"
    assert check(tmp_path, base, head, body, monkeypatch) == 0, capsys.readouterr().out


def test_a_pipe_written_as_the_table_asks_is_a_cell_s_text(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path, USER_FACING)
    body = SHEET + f"| S1 | Given x, when y, then z | automated | passed | `ab\\|cd` | `{head[:7]}` |\n"
    assert check(tmp_path, base, head, body, monkeypatch) == 0, capsys.readouterr().out


def test_pr_check_on_an_unknown_base(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path, USER_FACING)
    assert check(tmp_path, "nope", head, "", monkeypatch) == 1
    assert "FAIL [pr-check] base 'nope' not found" in capsys.readouterr().out


def test_the_template_s_text_left_in_a_description_is_named(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path)
    body = ("# <title: what this changes, from the behaviour's point of view>\n\n**DONE**\n<one sentence per change>\n"
            "\n**VERIFIED**\n<one sentence per change>\n")
    assert check(tmp_path, base, head, body, monkeypatch) == 0
    warning = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("WARNING [template]"))
    assert "'<one sentence per change>'" in warning and "'<title: what this changes, from the behaviour's point of ...'" in warning, warning
    assert warning.count("<one sentence per change>") == 1, warning


def test_a_filled_description_and_html_stay_silent(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path)
    body = ("# Sign-in keeps the email\n\n**DONE**\nthe form keeps what was typed\n\n<details>\n\n<!-- c -->\n\n"
            "<img src=\"x\">\n\n</details>\n\n<br/>\n\n</summary>\n\n```\n\n<a value in the code>\n\n```\n\n"
            "~~~mermaid\n\n<a node label>\n\n~~~\n")
    assert check(tmp_path, base, head, body, monkeypatch) == 0
    assert "[template]" not in capsys.readouterr().out


def test_a_placeholder_in_the_test_sheet_is_t2_s_not_the_template_warning(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path, USER_FACING)
    body = sheet(TEMPLATE, verifier="<@handle, or session and the agent session's identifier>")
    body = body.replace("\n\n## Summary", "\n\n<what the verifier adds, or none>\n\n## Summary")
    check(tmp_path, base, head, body, monkeypatch)
    assert "[template]" not in capsys.readouterr().out


def test_without_a_description_nothing_is_checked(tmp_path, capsys, monkeypatch):
    base, _ = change(tmp_path, USER_FACING)
    monkeypatch.delenv("PR_BODY", raising=False)
    assert cli.main(["pr-check", "--root", str(tmp_path), "--base", base]) == 0
    assert "not checked" in capsys.readouterr().out


def test_description_from_a_file(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path, USER_FACING)
    body = tmp_path.parent / f"{tmp_path.name}-body.md"
    body.write_text("Deliverable: D1\n\n" + sheet(PASSED).replace("{head}", head[:7]), encoding="utf-8")
    monkeypatch.delenv("PR_BODY", raising=False)
    monkeypatch.setenv("PR_HEAD_SHA", head)
    assert cli.main(["pr-check", "--root", str(tmp_path), "--base", base, "--body-file", str(body)]) == 0, \
        capsys.readouterr().out


def revise(root, edits: dict[str, str | None], manifest=VALID) -> tuple[str, str]:
    """The module `login` in the base commit; the head commit applies `edits` inside it —
    path to new content, None to delete, "." for the whole module. Returns (base, head).
    Not framed: a change counted as delivery work fails K1."""
    git(root, "init", "-q", "--initial-branch=main")
    folder = write_module(root, "login", manifest,
                          {"src/page.txt": "page\n", "docs/runbook.md": "run\n", "src/.gitkeep": ""})
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    base = git(root, "rev-parse", "HEAD")
    for path, content in edits.items():
        target = folder / path
        if content is None:
            git(root, "rm", "-rq", str(target.relative_to(root)))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "change")
    return base, git(root, "rev-parse", "HEAD")


ENVELOPE = {"MANIFEST.yaml": yaml.safe_dump(degrade(USER_FACING, module__responsibility="Signs in.")),
            "AGENTS.md": "y\n", "README.md": "y\n", "docs/runbook.md": "y\n", "docs/adr/0001-x.md": "y\n"}
MODULE_CASES = {
    "the envelope only: no sheet, no cycle": (USER_FACING, ENVELOPE, "Modules touched : 0", 0),
    "an empty placeholder: no change": (HIGH, {"src/.gitkeep": None, "tests/.gitkeep": ""}, "Modules touched : 0", 0),
    "a source file: a change": (USER_FACING, {"src/page.txt": "new\n"}, "FAIL [T1]", 1),
    "the stricter of base and head": (USER_FACING, {"MANIFEST.yaml": yaml.safe_dump(VALID), "src/page.txt": "new\n"},
                                      "modules/login (criticality standard, user-facing)", 1),
    "a deleted module: a change": (USER_FACING, {".": None}, "FAIL [T1] Test sheet missing", 1),
    "a criticality raised: a change": (VALID, {"MANIFEST.yaml": yaml.safe_dump(degrade(VALID, module__criticality="critical"))},
                                       "modules/login (criticality critical", 1),
    "a criticality lowered: a change": (HIGH, {"MANIFEST.yaml": yaml.safe_dump(degrade(HIGH, module__criticality="prototype"))},
                                        "modules/login (criticality high", 1),
    "user-facing withdrawn: a change": (USER_FACING, {"MANIFEST.yaml": yaml.safe_dump(degrade(USER_FACING, module__user_facing=False))},
                                        "modules/login (criticality standard, user-facing", 1),
}


@pytest.mark.parametrize(("manifest", "edits", "expected", "code"), MODULE_CASES.values(), ids=MODULE_CASES.keys())
def test_what_changes_a_module(tmp_path, capsys, monkeypatch, manifest, edits, expected, code):
    """A module changes when its behaviour may: not its manifest, AGENTS.md, README.md,
    docs/ or an empty placeholder (D24, PDR-0003 and PDR-0002 clarifications) — unless the manifest
    moves what the module owes: its criticality or its user-facing surface (D184)."""
    base, head = revise(tmp_path, edits, manifest)
    result = check(tmp_path, base, head, "", monkeypatch, deliverable_line=None)
    output = capsys.readouterr().out
    assert expected in output, output
    assert result == code, output


def test_a_framework_update_is_neither_delivery_nor_a_sheet(tmp_path, capsys, monkeypatch):
    """D24: `nstack update` migrates the skeleton's `contracts` module, criticality high."""
    git(tmp_path, "init", "-q", "--initial-branch=main")
    contracts = tmp_path / "contracts"
    (contracts / "tests").mkdir(parents=True)
    (contracts / "README.md").write_text("contracts\n", encoding="utf-8")
    (contracts / "MANIFEST.yaml").write_text(yaml.safe_dump(degrade(HIGH, module__user_facing=None)), encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "NapkinStack v0.2.0")
    base = git(tmp_path, "rev-parse", "HEAD")
    (contracts / "MANIFEST.yaml").write_text(yaml.safe_dump(HIGH), encoding="utf-8")
    (contracts / "README.md").write_text("contracts, updated\n", encoding="utf-8")
    (contracts / "tests" / ".gitkeep").write_text("", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "NapkinStack v0.2.0 -> v0.3.0")
    result = check(tmp_path, base, git(tmp_path, "rev-parse", "HEAD"), "", monkeypatch, deliverable_line=None)
    output = capsys.readouterr().out
    assert "Pull request rules: compliant." in output, output
    assert result == 0, output


BROKEN = cycle(start=RUN_DAY - datetime.timedelta(days=22))  # ended yesterday
CYCLE_CASES = {
    # PDR-0007: a project with no accepted charter is unframed. The cycle rules bound work
    # inside a cycle; where there is none they have nothing to say, and they say nothing.
    "unframed, no charter: the cycle rules do not fire": (
        lambda r: (r / "docs" / "project").mkdir(parents=True), "", "", "Pull request rules: compliant.", 0),
    "unframed, charter proposed: acceptance is the act, not the file": (
        lambda r: framed(r, {**CHARTER, "status": "proposed"}, cycles={}), "", "", "Pull request rules: compliant.", 0),
    "a charter that cannot be read is C1, never a silent fall back to unframed": (
        lambda r: write(r, "charter.md", "# Charter with no front matter"), "", "",
        "FAIL [C1] docs/project/charter.md cannot be read", 1),
    "K1 between two cycles names the cycle (D47)": (lambda r: framed(r, cycles={}), "Deliverable: D1", "",
                                                    "FAIL [K1] no accepted cycle", 1),
    "K1 names the cycle accepted while the last one ran (#354)": (lambda r: framed(r, cycles={
        "02-next.md": cycle(status="proposed", accepted_on="2026-11-03")}), "Deliverable: D1", "",
        "Action: set 02-next.md's status: accepted and its start, in a pull request the decider approves", 1),
    "K2 circuit breaker": (lambda r: framed(r, cycles={"01-first.md": BROKEN}), "Deliverable: D1", "",
                           "FAIL [K2] circuit breaker: 01-first.md ended on", 1),
    # The cycle form: `end` is the first day the cycle is over. K2 let the end date through (D138).
    # The engine reads the held day (conftest): this lambda runs at test time, so it reads it too (D335).
    "K2 on the end date itself": (lambda r: framed(r, cycles={"01-first.md": cycle(
        start=RUN_DAY - datetime.timedelta(weeks=3))}), "Deliverable: D1", "",
        "FAIL [K2] circuit breaker: 01-first.md ended on", 1),
    "K3 no deliverable named": (framed, "", "", "FAIL [K3] no deliverable named", 1),
    "K3 deliverable outside the cycle": (framed, "Deliverable: D9", "", "FAIL [K3] deliverable D9 is not in 01-first.md", 1),
    "K3 deliverable not ready": (lambda r: framed(r, cycles={"01-first.md": cycle(deliverables=[
        deliverable(state="proposed", acceptance=None)])}), "Deliverable: D1", "", "FAIL [K3] deliverable D1 is 'proposed'", 1),
    "K4 label without justification": (None, "", "out-of-cycle", "FAIL [K4] label out-of-cycle without its justification", 1),
    "out of cycle, justified": (None, "Out of cycle: a production incident", "bug,out-of-cycle", "Pull request rules: compliant.", 0),
    "in the cycle": (framed, "Deliverable: D1", "", "Pull request rules: compliant.", 0),
}


def deferred_in_a_closed_cycle(root):
    framed(root, cycles={"01-first.md": cycle(status="closed", deliverables=[deliverable(id="D108", state="deferred")]),
                         "02-next.md": cycle(deliverables=[deliverable(id="D120")])})


@pytest.mark.parametrize(("body", "warned"), [
    ("Out of cycle: D108", True),  # #555: planned work, said to come back by re-framing
    ("Out of cycle: production crash on start", False),
    ("Out of cycle: D999", False),  # an id no cycle file lists
], ids=["a deliverable of a closed cycle", "an incident", "an id of no cycle"])
def test_out_of_cycle_naming_planned_work_points_to_reframing(tmp_path, capsys, monkeypatch, body, warned):
    base, head = change(tmp_path, frame=False)
    deferred_in_a_closed_cycle(tmp_path)
    result = check(tmp_path, base, head, body, monkeypatch, "out-of-cycle", deliverable_line=None)
    output = capsys.readouterr().out
    assert result == 0, output
    assert "Pull request rules: compliant." in output, output
    assert ("names D108, a deliverable of 01-first: planned work comes back by re-framing" in output) is warned, output
    assert ("WARNING [K3]" in output) is warned, output


def test_out_of_cycle_reads_the_running_cycle_first_and_stays_silent_unframed(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path, frame=False)
    framed(tmp_path, cycles={"01-first.md": cycle(deliverables=[deliverable(id="D108")]),
                             "02-later.md": cycle(status="proposed", deliverables=[deliverable(id="D108")])})
    check(tmp_path, base, head, "Out of cycle: D108", monkeypatch, "out-of-cycle", deliverable_line=None)
    assert "a deliverable of the running cycle 01-first" in capsys.readouterr().out
    framed(tmp_path, cycles={"01-first.md": cycle(status="closed", deliverables=[deliverable(id="D108")])})
    check(tmp_path, base, head, "Out of cycle: D108", monkeypatch, "out-of-cycle", deliverable_line=None)
    assert "WARNING [K3]" not in capsys.readouterr().out


def test_out_of_cycle_naming_a_deliverable_of_the_running_cycle_says_write_its_line(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path, frame=False)
    deferred_in_a_closed_cycle(tmp_path)
    assert check(tmp_path, base, head, "Out of cycle: D120", monkeypatch, "out-of-cycle", deliverable_line=None) == 0
    output = capsys.readouterr().out
    assert "a deliverable of the running cycle 02-next: it is delivery work" in output, output
    assert "Deliverable: D120" in output and "re-framing" not in output, output


@pytest.mark.parametrize(("prepare", "body", "labels", "expected", "code"), CYCLE_CASES.values(), ids=CYCLE_CASES.keys())
def test_cycle(tmp_path, capsys, monkeypatch, prepare, body, labels, expected, code):
    base, head = change(tmp_path, frame=False)
    if prepare:
        prepare(tmp_path)
    result = check(tmp_path, base, head, body, monkeypatch, labels, deliverable_line=None)
    output = capsys.readouterr().out
    assert expected in output, output
    assert result == code, output


def test_cycle_rules_spare_work_outside_the_modules(tmp_path, capsys, monkeypatch):
    """Delivery work only: framing documents, updates and CI changes (PDR-0002, clarification)."""
    git(tmp_path, "init", "-q", "--initial-branch=main")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "base")
    base = git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "notes.md").write_text("notes\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "docs")
    assert check(tmp_path, base, git(tmp_path, "rev-parse", "HEAD"), "", monkeypatch, deliverable_line=None) == 0, \
        capsys.readouterr().out


STAGE_CASES = {
    "no accepted charter": (lambda r: (r / "docs" / "project").mkdir(parents=True),
                            "Project unframed — no accepted charter: the cycle rules (K1 to K3, K5) do not apply", True),
    "charter proposed": (lambda r: framed(r, {**CHARTER, "status": "proposed"}, cycles={}), "Project unframed", True),
    "charter and cycle accepted": (framed, "Project framed", False),
    "between two cycles": (lambda r: framed(r, cycles={}), "Project framed", False),
    "not a project": (None, "Modules touched", False),
}


@pytest.mark.parametrize(("prepare", "expected", "unframed"), STAGE_CASES.values(), ids=STAGE_CASES.keys())
def test_every_judging_run_names_the_stage(tmp_path, capsys, monkeypatch, prepare, expected, unframed):
    """PDR-0007: the state is never silent, and never declared — read from the tracked files.
    And a framed project is never told the word: 'unframed' appears nowhere in its output."""
    base, head = change(tmp_path, frame=False)
    if prepare:
        prepare(tmp_path)
    check(tmp_path, base, head, "", monkeypatch, deliverable_line="Deliverable: D1")
    output = capsys.readouterr().out
    assert expected in output, output
    assert ("unframed" in output) == unframed, output
    if prepare is None:
        assert "Project " not in output, output      # a repository that is no project has no stage


# --- What two verifier sessions found (D93) ---
# Measured on 2026-10-12, on the third project: the check answered "compliant" and nothing of
# what it had read; a change whose agent commits named no session was refused only once a
# session had run the whole sheet; and the playbook sent a library's verifier to a verb the
# module did not declare.

def agent_change(tmp_path, trailer: str | None) -> tuple[str, str]:
    base, _ = change(tmp_path, USER_FACING)
    (tmp_path / "modules" / "login" / "src" / "page.txt").write_text("page, fixed\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    subprocess.run(["git", "commit", "-q", "-m", "fix", *(["-m", trailer] if trailer else [])], cwd=tmp_path,
                   env={**os.environ, **IDENTITY, "GIT_AUTHOR_EMAIL": AGENT}, check=True)
    return base, git(tmp_path, "rev-parse", "HEAD")


def _merge_in(tmp_path, base: str, trailer: str | None, committer: str = AGENT) -> str:
    """The base merged into the change's branch by an agent, as `git merge origin/main` makes it."""
    head = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "checkout", "-q", base)
    (tmp_path / "other.txt").write_text("the default branch moved\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    subprocess.run(["git", "commit", "-q", "-m", "elsewhere"], cwd=tmp_path, env={**os.environ, **IDENTITY}, check=True)
    moved = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "checkout", "-q", head)
    subprocess.run(["git", "merge", "-q", "--no-ff", moved, "-m", "Merge the default branch",
                    *(["-m", trailer] if trailer else [])], cwd=tmp_path, check=True,
                   env={**os.environ, **IDENTITY, "GIT_AUTHOR_EMAIL": AGENT, "GIT_COMMITTER_EMAIL": committer})
    return git(tmp_path, "rev-parse", "HEAD")


def test_an_agent_s_merge_with_no_session_is_read_in_ci(tmp_path, capsys, monkeypatch):
    """D301, #557: the hook says it early; CI holds it (P3). An agent's merge naming no session leaves
    the verifier untold from the author; the forge's own merge, committed by GitHub, is not asked."""
    base, _ = agent_change(tmp_path, "Agent-Session: author-1")
    monkeypatch.setenv("PR_AUTHOR", "napkinstack-agent[bot]")
    head = _merge_in(tmp_path, base, None)
    assert check(tmp_path, base, head, sheet(PASSED, verifier="session verifier-7"), monkeypatch) == 1
    assert "an agent's commits name no session" in capsys.readouterr().out
    git(tmp_path, "reset", "-q", "--hard", "HEAD~1")
    named = _merge_in(tmp_path, base, "Agent-Session: author-1")
    assert check(tmp_path, base, named, sheet(PASSED, verifier="session verifier-7"), monkeypatch) == 0, \
        capsys.readouterr().out
    git(tmp_path, "reset", "-q", "--hard", "HEAD~1")
    own = _merge_in(tmp_path, base, "Agent-Session: verifier-7")  # the verifier resolved a conflict
    assert check(tmp_path, base, own, sheet(PASSED, verifier="session verifier-7"), monkeypatch) == 1
    assert "wrote commits of this change" in capsys.readouterr().out
    git(tmp_path, "reset", "-q", "--hard", "HEAD~1")
    forge = _merge_in(tmp_path, base, None, committer="noreply@github.com")
    assert check(tmp_path, base, forge, sheet(PASSED, verifier="session verifier-7"), monkeypatch) == 0, \
        capsys.readouterr().out


def test_the_check_says_what_it_read_of_the_sheet(tmp_path, capsys, monkeypatch):
    base, head = agent_change(tmp_path, "Agent-Session: author-1")
    monkeypatch.setenv("PR_AUTHOR", "napkinstack-agent[bot]")
    assert check(tmp_path, base, head, sheet(PASSED, HUMAN, verifier="session verifier-7"), monkeypatch) == 0
    output = capsys.readouterr().out
    assert "Read: 2 scenario(s) — 1 passed, 1 not verified; verifier: session verifier-7" in output, output
    assert "session(s) of the change" in output and "NOTE" not in output, output


def test_a_change_no_session_could_verify_is_said_before_one_tries(tmp_path, capsys, monkeypatch):
    """With a person as verifier nothing is refused — and the author learns now, not after a
    session has run the sheet, that none could sign it."""
    base, head = agent_change(tmp_path, None)
    monkeypatch.setenv("PR_AUTHOR", "napkinstack-agent[bot]")
    assert check(tmp_path, base, head, sheet(PASSED, verifier="@dana"), monkeypatch) == 0
    output = capsys.readouterr().out
    assert "NOTE: an agent's commits name no session" in output and "only a person can verify" in output, output
    assert "a commit added now does not name the earlier ones" in output, output
    assert check(tmp_path, base, head, sheet(PASSED, verifier="session verifier-7"), monkeypatch) == 1
    refused = capsys.readouterr().out
    assert "FAIL [T2]" in refused and "or have a person run the sheet" in refused, refused


HAND = {
    "no trace of the person named": ({"alice"}, "@dana", "the verifier @dana left no trace on this pull request", 1),
    "the person's edit, review or comment": ({"alice", "dana"}, "@dana", "Pull request rules: compliant.", 0),
    "the bot named with its suffix": ({"dana-bot"}, "@dana-bot[bot]", "Pull request rules: compliant.", 0),
    "two named, each with a hand": ({"dana", "erin"}, "@dana, with @erin", "Pull request rules: compliant.", 0),
    "two named, one without": ({"erin"}, "@dana, with @erin", "the verifier @dana left no trace", 1),
    "a session is no account": ({"alice"}, "session verifier-7, asked by @dana", "Pull request rules: compliant.", 0),
    "a session's hand is never read": ("token refused (HTTP 401)", "session verifier-7, asked by @dana",
                                       "Pull request rules: compliant.", 0),
    "the traces not read": ("token refused (HTTP 401)", "@dana", "WARNING [T2] whether @dana's hand is on", 0),
    "a pull request with more than one page": ("more traces than one page", "@dana", "not read: more traces", 0),
}


@pytest.mark.parametrize(("traces", "verifier", "expected", "code"), HAND.values(), ids=HAND.keys())
def test_a_person_named_verifier_left_a_trace_on_the_pull_request(tmp_path, capsys, monkeypatch, traces,
                                                                  verifier, expected, code):
    """#363: an agent named `@napkinstack-admin` verifier and filled every result itself; that account
    never touched the pull request. A person verifies by writing the sheet into the description, by a
    review or by a comment: the forge keeps each one's author. None: the sheet says who should have
    verified, not who did. Unread, it is said, never failed."""
    base, head = change(tmp_path, USER_FACING)
    monkeypatch.setenv("PR_AUTHOR", "alice")
    monkeypatch.setattr(pull_request, "traces", lambda root: traces)
    result = check(tmp_path, base, head, sheet(PASSED, verifier=verifier), monkeypatch)
    output = capsys.readouterr().out
    assert expected in output, output
    assert result == code, output
    assert "session" not in verifier or "hand is on this pull request" not in output, output  # no hand asked of a session


def test_no_sheet_in_play_nothing_is_said_of_comments_not_read(tmp_path, capsys, monkeypatch):
    """D315: a change no module asks a sheet of, and a description with none: no word of comments."""
    base, head = change(tmp_path)
    monkeypatch.setattr(pull_request, "signed_sheet", lambda path: None)
    check(tmp_path, base, head, "A change.", monkeypatch)
    assert "comments are not read" not in capsys.readouterr().out
    assert not pull_request.sheet_in_play(tmp_path, base, "A change.")
    # A sheet the description fills, though no module asks one: it is judged, so said.
    check(tmp_path, base, head, sheet(PASSED, verifier="@dana"), monkeypatch)
    assert "comments are not read" in capsys.readouterr().out
    assert pull_request.sheet_in_play(tmp_path, base, sheet(PASSED, verifier="@dana"))


def test_off_github_the_hand_is_not_read(tmp_path, capsys, monkeypatch):
    base, head = change(tmp_path, USER_FACING)
    monkeypatch.setattr(pull_request.project, "forge", lambda root: "gitlab")
    monkeypatch.setattr(pull_request, "traces", lambda root: pytest.fail("read off GitHub"))
    check(tmp_path, base, head, sheet(PASSED, verifier="@dana"), monkeypatch)
    assert "WARNING [T2]" not in capsys.readouterr().out


class Answer:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        import json
        return json.dumps(self.data).encode()


def test_the_traces_are_the_authors_of_reviews_comments_and_description_edits(tmp_path, monkeypatch):
    """One GraphQL read, as CI gives it: the pull request's number, its repository and a token."""
    sent = {}

    def answer(request, timeout):
        import json
        sent.update(json.loads(request.data), auth=request.get_header("Authorization"), url=request.full_url)
        return Answer({"data": {"repository": {"pullRequest": {
            "reviews": {"totalCount": 1, "nodes": [{"author": {"login": "Dana"}}]},
            "comments": {"totalCount": 2, "nodes": [{"author": {"login": "erin"}}, {"author": None}]},
            "userContentEdits": {"totalCount": 1, "nodes": [{"editor": {"login": "frank"}}]}}}}})

    for name in ("GH_TOKEN", "GITHUB_TOKEN", "PR_NUMBER", "GITHUB_REPOSITORY", "GITHUB_GRAPHQL_URL"):
        monkeypatch.delenv(name, raising=False)
    assert pull_request.traces(tmp_path) is None  # no pull request number: a run on a workstation
    monkeypatch.setenv("PR_NUMBER", "643")
    monkeypatch.setenv("GITHUB_REPOSITORY", "acme/app")
    assert "no token" in pull_request.traces(tmp_path)
    monkeypatch.setenv("GITHUB_TOKEN", "t0ken")
    monkeypatch.setattr(pull_request.urllib.request, "urlopen", answer)
    assert pull_request.traces(tmp_path) == {"dana", "erin", "frank"}
    monkeypatch.setenv("NSTACK_ATTESTING", "abc1234")  # attest records the head: judged on the forge's run
    assert pull_request.traces(tmp_path) is None
    monkeypatch.delenv("NSTACK_ATTESTING")
    monkeypatch.setenv("PR_NUMBER", "²")
    assert pull_request.traces(tmp_path) is None
    monkeypatch.setenv("PR_NUMBER", "643")
    monkeypatch.setattr(pull_request.urllib.request, "urlopen", lambda request, timeout: Answer({"data": {
        "repository": {"pullRequest": {"reviews": {"totalCount": 1, "nodes": [{"author": {"login": "app[bot]"}}]},
                                        "comments": {"totalCount": 0, "nodes": []},
                                        "userContentEdits": None}}}, "errors": [{"type": "FORBIDDEN"}]}))
    assert "refused part of the query (FORBIDDEN)" in pull_request.traces(tmp_path)
    monkeypatch.setattr(pull_request.urllib.request, "urlopen", lambda request, timeout: Answer({"data": {
        "repository": {"pullRequest": {"reviews": {"totalCount": 1, "nodes": [{"author": {"login": "App[bot]"}}]},
                                        "comments": {"totalCount": 0, "nodes": []},
                                        "userContentEdits": None}}}}))
    assert "did not answer (TypeError)" in pull_request.traces(tmp_path)
    monkeypatch.setattr(pull_request.urllib.request, "urlopen", lambda request, timeout: Answer({"data": {
        "repository": {"pullRequest": {"reviews": {"totalCount": 1, "nodes": [{"author": {"login": "App[bot]"}}]},
                                        "comments": {"totalCount": 0, "nodes": []},
                                        "userContentEdits": {"totalCount": 0, "nodes": []}}}}}))
    assert pull_request.traces(tmp_path) == {"app"}
    assert sent["variables"] == {"owner": "acme", "name": "app", "number": 643}, sent
    assert sent["auth"] == "Bearer t0ken" and sent["url"] == "https://api.github.com/graphql", sent
    monkeypatch.setattr(pull_request.urllib.request, "urlopen", lambda request, timeout: Answer({"data": {
        "repository": {"pullRequest": {"reviews": {"totalCount": 101, "nodes": []},
                                        "comments": {"totalCount": 0, "nodes": []},
                                        "userContentEdits": {"totalCount": 0, "nodes": []}}}}}))
    assert "more traces than one page" in pull_request.traces(tmp_path)
    monkeypatch.setattr(pull_request.urllib.request, "urlopen", lambda request, timeout: Answer({"errors": [{}]}))
    assert isinstance(pull_request.traces(tmp_path), str)


def test_the_verifiers_remarks_have_a_line_and_are_not_the_verifier(tmp_path, capsys, monkeypatch):
    base, head = agent_change(tmp_path, "Agent-Session: author-1")
    body = sheet(PASSED, verifier="@dana").replace(
        "\n## Summary", "\nVerifier's remarks: S1 passed by a probe of mine, not by the test cited\n\n## Summary")
    assert pull_request.read_sheet(body)[0] == "@dana"
    assert check(tmp_path, base, head, body, monkeypatch) == 0, capsys.readouterr().out
    skeleton = Path(__file__).resolve().parents[2] / "skeleton"
    assert "\nVerifier's remarks: <" in (skeleton / ".github/pull_request_template.md").read_text(encoding="utf-8")
    playbook = (skeleton / ".nstack/playbooks/verification.md").read_text(encoding="utf-8")
    for needed in ("**`Verifier's remarks:`**", "its `test` verb when it declares no `e2e`", "has\n   nothing to start"):
        assert needed in playbook, needed


def test_a_commit_whose_tree_is_the_heads_is_the_head_for_a_sheet(tmp_path, capsys, monkeypatch):
    """Merging the default branch into a pull request that already carried it changes a hash
    and no file: the sheet is not sent back for it. One file changed, and it is."""
    base, verified = agent_change(tmp_path, "Agent-Session: author-1")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "Merge the default branch: nothing new")
    head = git(tmp_path, "rev-parse", "HEAD")
    body = sheet(("S1", "Given a user, when they sign in, then the session opens", "automated", "passed",
                  "https://ci.example/run/1", verified[:7]), verifier="@dana")
    assert check(tmp_path, base, head, body, monkeypatch) == 0, capsys.readouterr().out
    (tmp_path / "modules" / "login" / "src" / "page.txt").write_text("page, changed again\n", encoding="utf-8")
    git(tmp_path, "commit", "-q", "-am", "a change after the verification")
    assert check(tmp_path, base, git(tmp_path, "rev-parse", "HEAD"), body, monkeypatch) == 1
    assert "FAIL [T4]" in capsys.readouterr().out


# --- C9: an accepted charter changes only through a PDR (PDR-0002 §3) ---
# Found on 2026-10-15: a third project rewrote its accepted charter in place three times, one of
# them a product choice with a legal reach, and no decision record was written. The rule lived in
# a page no agent loads; the check says it where the change is, as a warning.

def charter_change(root, with_pdr: bool, status: str = "accepted") -> tuple[str, str]:
    git(root, "init", "-q", "--initial-branch=main")
    write(root, "charter.md", {**CHARTER, "status": status})
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    base = git(root, "rev-parse", "HEAD")
    write(root, "charter.md", {**CHARTER, "status": status}, body="\n# Document\n\nA new constraint.\n")
    if with_pdr:
        (root / "docs" / "pdr").mkdir(parents=True, exist_ok=True)
        (root / "docs" / "pdr" / "0001-a-new-constraint.md").write_text("# PDR-0001\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "change")
    return base, git(root, "rev-parse", "HEAD")


CHARTER_CHANGES = {
    "an accepted charter changed alone": (True, False, "accepted", True),
    "an accepted charter changed with its PDR": (False, True, "accepted", False),
    "a proposed charter, still being framed": (False, False, "proposed", False),
}


@pytest.mark.parametrize(("_", "with_pdr", "status", "warned"), [(k, *v[1:]) for k, v in CHARTER_CHANGES.items()],
                         ids=CHARTER_CHANGES.keys())
def test_c9_an_accepted_charter_changed_without_a_pdr_is_said(tmp_path, capsys, monkeypatch, _, with_pdr, status,
                                                                warned):
    base, head = charter_change(tmp_path, with_pdr, status)
    assert check(tmp_path, base, head, "A change.", monkeypatch, deliverable_line=None) == 0
    output = capsys.readouterr().out
    assert ("WARNING [C9]" in output) is warned, output
    if warned:
        assert "docs/project/charter.md" in output and "Action:" in output and "PDR" in output, output


# --- C11: a cycle a pull request leaves proposed is not accepted by its approval (D312) ---
# Found downstream on 2026-11-29: the next cycle, proposed with no accepted_on while one ran, was
# approved by the decider as its acceptance; nothing said the approval accepted nothing, and a
# second push and a second approval followed.

def cycle_change(root, next_cycle: dict | None, running: bool = True, charter: str = "accepted") -> tuple[str, str]:
    git(root, "init", "-q", "--initial-branch=main")
    framed(root, {**CHARTER, "status": charter},
           cycles={"01-first.md": cycle() if running else cycle(status="closed", outcome="Shipped")})
    if next_cycle is None:  # a proposal already on the base, which this pull request leaves alone
        write(root, "cycles/02-next.md", cycle(status="proposed"))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    base = git(root, "rev-parse", "HEAD")
    if next_cycle == "closure":
        write(root, "cycles/01-first.md", cycle(status="closed", outcome="Shipped", goal="Invoices, closed"))
    elif next_cycle is None:
        write(root, "cycles/01-first.md", cycle(goal="Customers receive their invoices, signed"))
    else:
        write(root, "cycles/02-next.md", next_cycle)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "next cycle")
    return base, git(root, "rev-parse", "HEAD")


CYCLE_PROPOSALS = {
    "a next cycle proposed while one runs, with no accepted_on": (cycle(status="proposed"), True, "add accepted_on: ",
                                                                   "accepted"),
    "a next cycle proposed with no cycle running": (cycle(status="proposed"), False, "set status: accepted", "accepted"),
    "a next cycle the decider accepted while one runs": (cycle(status="proposed", accepted_on="2026-11-29"), True, None,
                                                          "accepted"),
    "a next cycle accepted": (cycle(), False, None, "accepted"),
    "the running cycle changed, a proposal on the base untouched": (None, True, None, "accepted"),
    "a project still being framed": (cycle(status="proposed"), False, None, "proposed"),
    "a closure, no next cycle": ("closure", False, None, "accepted"),
}


@pytest.mark.parametrize(("_", "next_cycle", "running", "action", "charter"), [(k, *v) for k, v in CYCLE_PROPOSALS.items()],
                         ids=CYCLE_PROPOSALS.keys())
def test_c11_a_cycle_left_proposed_is_said_not_accepted_by_the_approval(tmp_path, capsys, monkeypatch, _,
                                                                        next_cycle, running, action, charter):
    base, head = cycle_change(tmp_path, next_cycle, running, charter)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    check(tmp_path, base, head, "A cycle.", monkeypatch, deliverable_line=None)
    output = capsys.readouterr().out
    assert ("WARNING [C11]" in output) is (action is not None), output
    if action:
        assert "02-next.md" in output and f"Action: {action}" in output, output
        # on the check the decider approves beside, not only in its log
        assert "::warning title=C11 cycle not accepted by the approval::02-next.md stays proposed" in output, output


def test_k3_tells_a_ready_deliverable_to_move(tmp_path, capsys, monkeypatch):
    """Measured on 2026-10-15: a deliverable stayed `ready` after seven pull requests had merged in
    its name. A delivery pull request nobody holds is told to claim it — the hold says it is in
    progress (D183) —, never to change the cycle file; a warning, the state being the decider's record."""
    base, head = change(tmp_path)
    assert check(tmp_path, base, head, "A change.", monkeypatch) == 0
    output = capsys.readouterr().out
    assert "WARNING [K3]" in output and "nstack claim" in output and "01-first.md" in output, output


def test_k3_says_a_deliverables_line_is_not_read(tmp_path, capsys, monkeypatch):
    """#768: `Deliverables: D1, D2` matched no `Deliverable:` line, so K3 said "no deliverable named"
    and the lot's row check could not run; fixed, the next attest found T2. The form stays one: K3
    names the line it does not read. Beside a `Deliverable:` line it is a warning — the ids it lists
    would go unjudged; with no such line, nothing new is said."""
    base, head = change(tmp_path)
    assert check(tmp_path, base, head, "Deliverables: D1, D2", monkeypatch, deliverable_line=None) == 1
    output = capsys.readouterr().out
    assert "FAIL [K3] no deliverable named" in output and "'Deliverables: D1, D2' is not read" in output, output
    assert "one \"Deliverable: D<n>\" line per deliverable" in output, output
    assert check(tmp_path, base, head, "Deliverables: D2", monkeypatch) == 0
    output = capsys.readouterr().out
    assert "WARNING [K3] 'Deliverables: D2' is not read" in output, output
    assert check(tmp_path, base, head, "A change.", monkeypatch) == 0
    assert "Deliverables" not in capsys.readouterr().out
    assert check(tmp_path, base, head, "", monkeypatch, deliverable_line=None) == 1
    assert "is not read" not in capsys.readouterr().out


def test_k3_on_a_fork_says_a_member_can_hold_it_for_the_author(tmp_path, capsys, monkeypatch):
    """#542: a hold is a branch pushed to the repository, which an outsider cannot do. A fork's pull
    request is told a member holds it for its author, and that unheld is acceptable; a member's keeps
    the plain command."""
    base, head = change(tmp_path)
    monkeypatch.setenv("PR_AUTHOR", "outsider")
    monkeypatch.setenv("PR_FROM_FORK", "true")
    assert check(tmp_path, base, head, "A change.", monkeypatch) == 0
    fork = capsys.readouterr().out
    assert "nstack claim D1 --person @outsider" in fork and "acceptable" in fork, fork
    monkeypatch.setenv("PR_FROM_FORK", "false")
    assert check(tmp_path, base, head, "A change.", monkeypatch) == 0
    member = capsys.readouterr().out
    assert "WARNING [K3]" in member and "Action: nstack claim D1 —" in member, member
    assert "acceptable" not in member and "--person" not in member, member


def test_ci_tells_pr_check_whether_the_pull_request_comes_from_a_fork():
    workflow = yaml.safe_load((Path(__file__).parents[2] / "skeleton/.github/workflows/pull-request.yml")
                              .read_text(encoding="utf-8"))
    step = next(step for step in workflow["jobs"]["description"]["steps"] if "pr-check" in step.get("run", ""))
    assert step["env"]["PR_FROM_FORK"] == ("${{ github.event.pull_request.head.repo.full_name "
                                           "!= github.repository }}"), step["env"]


def _judge_job() -> dict:
    return yaml.safe_load((Path(__file__).parents[2] / "skeleton/.github/workflows/pull-request.yml")
                          .read_text(encoding="utf-8"))["jobs"]["description"]


@pytest.mark.parametrize(("code", "same", "state", "exit_code"), [
    (0, "true", "success", 0), (3, "true", "pending", 0), (1, "true", "failure", 1),
    (0, "false", None, 0), (3, "false", None, 3), (1, "false", None, 1)])
def test_the_judge_writes_the_required_name_as_a_status_from_this_repository_only(
        tmp_path, code, same, state, exit_code):
    """#761: a job cannot stay pending, so on a pull request from this repository the job is the judge
    and writes `Test sheet and cycle` as a status — pending while the sheet waits (pr-check's exit 3),
    the job itself green then; from a fork, whose token cannot write a status, pr-check's code is the
    job's, as before. Run here: the step's own script, nstack and curl stubbed."""
    job = _judge_job()
    step = next(step for step in job["steps"] if "pr-check" in step.get("run", ""))
    stubs = tmp_path / "bin"
    stubs.mkdir()
    (stubs / "nstack").write_text(f"#!/bin/sh\nexit {code}\n")
    (stubs / "curl").write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {tmp_path}/curl\n')
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    env = {"PATH": f"{stubs}:{os.environ['PATH']}", "SAME_REPOSITORY": same, "GH_TOKEN": "t", "BASE_REF": "main",
           "REPOSITORY": "o/r", "PR_HEAD_SHA": "abc", "RUN_URL": "u", "GITHUB_API_URL": "https://api.github.com"}
    done = subprocess.run(["bash", "-e", "-c", step["run"]], env=env, capture_output=True, text=True)
    assert done.returncode == exit_code, done
    sent = (tmp_path / "curl").read_text() if (tmp_path / "curl").exists() else ""
    if state is None:
        assert not sent, sent
    else:
        body = json.loads(sent.split("-d\n", 1)[1])
        assert (body["state"], body["context"]) == (state, "Test sheet and cycle"), body
        assert "https://api.github.com/repos/o/r/statuses/abc" in sent, sent


def test_the_judge_is_named_apart_from_the_required_name_only_where_it_writes_it():
    """The required name is a status on a pull request from this repository, the job's own elsewhere —
    a fork's run and a merge group, where the job is skipped and counts as passed. A first step writes
    pending, so a run that stops before its verdict never leaves an earlier green on the same head."""
    job = _judge_job()
    name = " ".join(job["name"].split())
    assert name == ("${{ github.event.pull_request.head.repo.full_name == github.repository "
                    "&& 'Test sheet and cycle — judge' || 'Test sheet and cycle' }}"), name
    assert job["permissions"]["statuses"] == "write" and job["permissions"]["contents"] == "read", job
    first = job["steps"][0]
    assert first["if"] == "github.event.pull_request.head.repo.full_name == github.repository", first
    assert '\\"state\\":\\"pending\\"' in first["run"] and "Test sheet and cycle" in first["run"], first


def test_ci_gives_pr_check_the_pull_request_s_number_and_a_read_token():
    """Without them the verifier's hand is never read, and nothing says so on a forged sheet (#363)."""
    workflow = yaml.safe_load((Path(__file__).parents[2] / "skeleton/.github/workflows/pull-request.yml")
                              .read_text(encoding="utf-8"))
    assert workflow["permissions"] == {"contents": "read", "pull-requests": "read"}, workflow["permissions"]
    # D218 (#394): only the pull request's own events run it — a review's failed run stayed beside the
    # later green one and blocked the merge; a review is read at the next run, which an edit starts.
    # merge_group (#677) is no review: a queue entry, where the job is skipped and counts as passed.
    assert set(workflow[True]) == {"pull_request", "merge_group"}, workflow[True]
    step = next(step for step in workflow["jobs"]["description"]["steps"] if "pr-check" in step.get("run", ""))
    assert step["env"]["PR_NUMBER"] == "${{ github.event.pull_request.number }}", step["env"]
    assert step["env"]["GH_TOKEN"] == "${{ github.token }}", step["env"]



def test_t4_an_automated_row_stands_on_the_same_inputs_and_an_explored_or_critical_one_does_not():
    """D223 (#406): an automated row run before a merge-in that changed nothing its module reads."""
    row = ("S1", "Given x", "automated", "passed", "https://ci.example/run/1", OLD)
    for same, strict, kind, expected in ((True, False, "automated", False), (False, False, "automated", True),
                                         (True, True, "automated", True), (True, False, "explored", True)):
        failures = []
        body = sheet((*row[:2], kind, *row[3:]))
        pull_request.check_sheet(body, "a" * 40, ["a reason"], lambda rule, message: failures.append(rule),
                                 strict=strict, same_inputs=lambda commit: None if same and commit == OLD else "")
        assert ("T4" in failures) is expected, (same, strict, kind, failures)


def test_t4_says_why_an_automated_row_was_not_kept_by_its_inputs():
    """#491: the row's commit had no record; T4 named no reason, and the verifier re-ran rows an attest
    of that commit would have kept."""
    messages = []
    body = sheet(("S1", "Given x", "automated", "passed", "https://ci.example/run/1", OLD),
                 ("S2", "Given y", "automated", "passed", "https://ci.example/run/2", OLD))
    why = {"S1": "no record", "S2": ""}
    rows = iter(("S1", "S2"))
    pull_request.check_sheet(body, "a" * 40, ["a reason"], lambda rule, message: messages.append(message),
                             same_inputs=lambda commit: why[next(rows)])
    t4 = next(message for message in messages if "verified on another commit" in message)
    assert "S1, S2" in t4 and "Not kept by its inputs — S1: no record" in t4 and "S2:" not in t4, t4


# --- #532: a Confirmed clause in the form a person writes, and a refusal that quotes what it read ---

@pytest.mark.parametrize("written", ["{head}: what moved, and why it stands", "{head}, what moved",
                                     "`{head}`: what moved", "{head} — what moved", "{head}—what moved",
                                     "{head}", "``{head}`` — what moved", "1111111 — before; {head}: what moved since"])
def test_a_confirmation_in_a_person_s_form_confirms(tmp_path, capsys, monkeypatch, written):
    base, head = change(tmp_path, USER_FACING)
    body = sheet((*EXPLORED_OLD, written), confirmed=True)
    assert check(tmp_path, base, head, body, monkeypatch) == 0, capsys.readouterr().out


@pytest.mark.parametrize(("written", "quoted"), [
    ("{head}x: a longer word", "S2: '{head}x: a longer word'"),
    ("see {head}: what moved", "S2: 'see {head}: what moved'"),
    ("", "S2: no Confirmed cell"),
    ("see " + "x" * 200, "S2: 'see " + "x" * 113 + "...'"),
])
def test_an_unconfirmed_scenario_s_refusal_quotes_its_cell(tmp_path, capsys, monkeypatch, written, quoted):
    base, head = change(tmp_path, USER_FACING)
    body = sheet((*EXPLORED_OLD, written), confirmed=True)
    assert check(tmp_path, base, head, body, monkeypatch) == 1
    output = capsys.readouterr().out
    assert "not confirmed on it: S2" in output and f"Read — {quoted.replace('{head}', head[:7])}" in output, output


def signed(*rows, verifier: str = "session verifier-7 — ran the sheet before the diff", at: str = "2026-11-28T10:00:00Z",
           author: str = "dana", more: bool = False, head: str = "") -> dict:
    """What `signed_sheet` returns for a comment or a review that holds a sheet (D305)."""
    body = sheet(*rows, verifier=verifier).replace("{head}", head[:7])
    return {"body": body, "author": author, "at": at, "more": more}


S4 = ("S4", "Given a locked account, when it signs in, then a message says so", "automated", "passed",
      "https://ci.example/run/4", "{head}")
UNSIGNED = {"body": None, "author": "", "at": "", "more": False}


def signed_check(root, base, head, monkeypatch, description: str, answer, capsys) -> tuple[int, str]:
    monkeypatch.setenv("PR_AUTHOR", "alice")
    monkeypatch.setattr(pull_request, "signed_sheet", lambda path: answer)
    monkeypatch.setattr(pull_request, "traces", lambda path: {"alice", "dana"})
    result = check(root, base, head, description, monkeypatch)
    return result, capsys.readouterr().out


def test_a_sheet_signed_in_a_comment_is_judged_in_place_of_the_description_s(tmp_path, monkeypatch, capsys):
    """#562: the author's edit erased the verifier's sheet in the description. Signed in a comment, it
    stands whatever the description holds — erased, or never signed."""
    base, head = change(tmp_path, USER_FACING)
    answer = signed(PASSED, head=head)
    for description in (sheet(PASSED, verifier="<@handle, or session and the agent session's identifier>"),
                        sheet(("S1", "Given an account, when the password is valid, then the dashboard", "", "", "", "")),
                        "No sheet here."):
        result, out = signed_check(tmp_path, base, head, monkeypatch, description, answer, capsys)
        assert result == 0 and "Signed sheet    : the latest comment or review of @dana" in out, out
        assert "WARNING [T2] the sheet is signed in the description" not in out, out
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED),
                               signed(("S1", "Given x", "explored", "passed", "—", head[:7]), head=head), capsys)
    assert result == 1 and "FAIL [T3] scenario S1" in out, out  # the signed sheet is the one judged


def test_a_table_after_the_sheet_in_a_comment_is_not_read_as_its_rows(tmp_path, monkeypatch, capsys):
    """D309: in a comment no template heading ends the sheet; the verifier's next table — the mutants
    it killed — was read as scenarios ("4 of 5"). The sheet is its first table, the one GitHub renders."""
    base, head = change(tmp_path, USER_FACING)
    answer = signed(PASSED, head=head)
    answer["body"] = answer["body"].replace("## Summary", "Mutants, all killed:\n\n| Mutant | Result |\n|---|---|\n"
                                            "| M1 return early | killed: test_x |\n")
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED), answer, capsys)
    assert result == 0, out
    assert "M1" not in out, out
    verifier, header, rows = pull_request.read_sheet(answer["body"])
    assert [row["#"] for row in rows] == ["S1"] and header[0] == "#"


def test_a_failed_row_a_blank_line_cut_off_still_fails(tmp_path, monkeypatch, capsys):
    """D309: rows after a blank line are no table of their own — GitHub shows them as text —, so they
    stay the sheet's: a failed one is judged, never dropped."""
    base, head = change(tmp_path, USER_FACING)
    answer = signed(PASSED, head=head)
    failed = "| S4 | Given a locked account, when it signs in, then a message says so | automated | failed — no message | https://ci.example/run/4 | {head} |"
    answer["body"] = answer["body"].replace("\n\n## Summary", "\n\n" + failed.replace("{head}", head[:7]) + "\n\n## Summary")
    assert [row["#"] for row in pull_request.read_sheet(answer["body"])[2]] == ["S1", "S4"]
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED), answer, capsys)
    assert result == 1 and "S4" in out, out


def test_a_sheet_signed_in_a_browser_s_crlf_is_read(tmp_path, monkeypatch):
    body = signed(PASSED)["body"].replace("\n", "\r\n")
    verifier, header, rows = pull_request.read_sheet(body)
    assert verifier and header[0] == "#" and [row["#"] for row in rows] == ["S1"]


@pytest.mark.parametrize("heading", ["## Test sheet — D161 (#1582), verified at 82571cc3", "## Test sheet: D161",
                                     "## Test sheet (D161, D162)", "## Test sheet - re-signed", "## test sheet   "])
def test_a_sheet_heading_with_a_suffix_is_the_sheet_s(heading):
    """#766: a verifier titled the signed sheet `## Test sheet — D161 …`; the comment was skipped, the
    description's unsigned sheet judged, and T2 said "no verifier named" of a sheet that named one."""
    body = signed(PASSED)["body"].replace("## Test sheet", heading, 1)
    verifier, header, rows = pull_request.read_sheet(body)
    assert verifier and header[0] == "#" and [row["#"] for row in rows] == ["S1"], body


@pytest.mark.parametrize("heading", ["## Test sheets", "## Test sheetless notes", "### Test sheet",
                                     "## Test sheet-like notes"])
def test_a_heading_that_only_begins_with_the_words_is_not_the_sheet(heading):
    body = signed(PASSED)["body"].replace("## Test sheet", heading, 1)
    assert pull_request.read_sheet(body) == ("", [], [])


def test_a_second_test_sheet_heading_beside_the_sheet_does_not_hide_it():
    """#766's other side: a heading may go on, so `## Test sheet — notes` is a sheet heading too; the
    first section holding a table is the sheet, before or after the notes."""
    body = signed(PASSED)["body"]
    notes = "## Test sheet — notes\n\nRe-signed after the rebase; nothing else moved.\n\n"
    for text in (notes + body, body.replace("## Summary", notes + "## Summary")):
        verifier, header, rows = pull_request.read_sheet(text)
        assert verifier and [row["#"] for row in rows] == ["S1"], text
    assert pull_request.template_text(notes + "<a placeholder left>\n\n" + body) == []
    # the verifier of #769: notes after the sheet, holding a placeholder, are set aside too
    assert pull_request.template_text(body + "\n\n" + notes + "<a placeholder left>\n") == [], body


def test_the_signed_section_wins_and_a_verifier_line_apart_is_kept():
    """The verifier of #769: a table-less heading holding the Verifier line lost it, and an earlier run's
    unsigned table beat the signed one."""
    body = signed(PASSED)["body"]
    table = body[body.index("| #"):body.index("\n\n## Summary")]
    apart = f"## Test sheet — D161\n\nVerifier: session v\n\n## Test sheet — rows\n\n{table}\n"
    assert pull_request.read_sheet(apart)[0] == "session v" and pull_request.read_sheet(apart)[2]
    old = table.replace("| S1 |", "| S0 |")
    earlier = f"## Test sheet (previous run)\n\n{old}\n\n{body}"
    verifier, header, rows = pull_request.read_sheet(earlier)
    assert verifier and [row["#"] for row in rows] == ["S1"], earlier


def test_the_verifier_named_is_the_signed_sheet_s_not_the_description_s(tmp_path, monkeypatch, capsys):
    base, head = change(tmp_path, USER_FACING)
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED, verifier="session verifier-7"),
                               signed(PASSED, verifier="@alice", head=head), capsys)
    assert result == 1 and "FAIL [T2] Test sheet: the verifier @alice is an author" in out, out


def test_a_scenario_the_description_lists_and_the_signed_sheet_lacks_fails(tmp_path, monkeypatch, capsys):
    """An author adds S4 after the verifier signed: the signed sheet, read alone, would not say it."""
    base, head = change(tmp_path, USER_FACING)
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED, S4), signed(PASSED, head=head), capsys)
    assert result == 1, out
    assert "FAIL [T1] Test sheet: the description lists scenario(s) S4 that the signed sheet does not hold" in out, out
    assert "signs again, in a new comment" in out, out
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED, S4), signed(PASSED, S4, head=head), capsys)
    assert result == 0, out
    # The signed sheet may hold more than the description: the author's rows are the floor.
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED), signed(PASSED, S4, head=head), capsys)
    assert result == 0, out


def test_no_signed_sheet_judges_the_description_and_names_the_new_place(tmp_path, monkeypatch, capsys):
    base, head = change(tmp_path, USER_FACING)
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED, verifier="@dana"), UNSIGNED, capsys)
    assert result == 0, out
    assert "WARNING [T2] the sheet is signed in the description: sign it in a comment of your own" in out, out
    assert "`verified` label" in out and "Signed sheet" not in out, out
    # Nothing to warn about where the description holds no verifier: the sheet is not signed anywhere.
    result, out = signed_check(tmp_path, base, head, monkeypatch, "No sheet here.", UNSIGNED, capsys)
    assert result == 1 and "FAIL [T1] Test sheet missing" in out and "signed in the description" not in out, out


def test_where_the_pull_request_is_not_read_the_description_is_judged_as_ever(tmp_path, monkeypatch, capsys):
    base, head = change(tmp_path, USER_FACING)
    monkeypatch.setenv("PR_AUTHOR", "alice")
    monkeypatch.setattr(pull_request, "traces", lambda path: {"alice", "dana"})
    for answer in (None, "no token (GH_TOKEN or GITHUB_TOKEN) or no repository"):
        monkeypatch.setattr(pull_request, "signed_sheet", lambda path, answer=answer: answer)
        assert check(tmp_path, base, head, sheet(PASSED, verifier="@dana"), monkeypatch) == 0
        out = capsys.readouterr().out
        assert "signed in the description" not in out and "Signed sheet" not in out, out
        assert ("is not read: no token" in out) is bool(answer), out
        # D315: with no pull request number, the comments are not read and nothing said it — an attest
        # without a token recorded 5 of 5 on the description's sheet where the forge's run refused it.
        assert ("WARNING [T2] the pull request's comments are not read here" in out) is (answer is None), out
    # D315: required, the description's sheet left as the template's — the signed one may be in a comment —: said.
    monkeypatch.setattr(pull_request, "signed_sheet", lambda path: None)
    check(tmp_path, base, head, sheet(PASSED, verifier="<@handle, or session and the agent session's identifier>"),
          monkeypatch)
    assert "the pull request's comments are not read here" in capsys.readouterr().out
    monkeypatch.setattr(pull_request.project, "forge", lambda root: "gitlab")
    monkeypatch.setattr(pull_request, "signed_sheet", lambda path: pytest.fail("read off GitHub"))
    assert check(tmp_path, base, head, sheet(PASSED, verifier="@dana"), monkeypatch) == 0, capsys.readouterr().out


def graphql(comments: list, reviews: list, total: tuple[int, int] | None = None) -> dict:
    return {"data": {"repository": {"pullRequest": {
        "reviews": {"totalCount": total[0] if total else len(reviews), "nodes": reviews},
        "comments": {"totalCount": total[1] if total else len(comments), "nodes": comments}}}}}


def node(body: str, at: str, login: str | None = "dana", kind: str = "User", association: str = "COLLABORATOR",
         **more) -> dict:
    return {"body": body, "createdAt": at, "authorAssociation": association,
            "author": {"__typename": kind, "login": login} if login else None, **more}


def test_the_latest_comment_or_review_holding_a_signed_sheet_is_the_one_read(tmp_path, monkeypatch):
    mine, theirs = sheet(PASSED, verifier="@dana"), sheet(PASSED, verifier="@erin")
    unsigned = sheet(PASSED, verifier="<@handle>")
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "GITHUB_GRAPHQL_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PR_NUMBER", "643")
    monkeypatch.setenv("GITHUB_REPOSITORY", "acme/app")
    monkeypatch.setenv("GITHUB_TOKEN", "t0ken")
    sent = {}

    def answer(data):
        def urlopen(request, timeout):
            import json
            sent.update(json.loads(request.data))
            return Answer(data)
        monkeypatch.setattr(pull_request.urllib.request, "urlopen", urlopen)

    answer(graphql([node("looks good", "2026-11-28T09:00:00Z"), node(mine, "2026-11-28T10:00:00Z"),
                    node(unsigned, "2026-11-28T12:00:00Z"), node(None, "2026-11-28T13:00:00Z")],
                   [node(theirs, "2026-11-28T11:00:00Z", "erin")]))
    found = pull_request.signed_sheet(tmp_path)
    assert found == {"body": theirs, "author": "erin", "at": "2026-11-28T11:00:00Z", "more": False, "refused": [],
                     "earlier": [["2026-11-28T10:00:00Z", mine]], "labelled": None}  # a review, the latest; the earlier kept
    assert "reviews(last: 100)" in sent["query"] and "comments(last: 100)" in sent["query"], sent
    answer(graphql([node(mine, "2026-11-28T10:00:00Z"), node(theirs, "2026-11-28T09:00:00Z", None)], []))
    found = pull_request.signed_sheet(tmp_path)
    assert found["author"] == "dana" and found["refused"] == [  # a deleted account signs nothing
        "@a deleted account's of 2026-11-28T09:00:00Z: its account is deleted"], found
    answer(graphql([node("looks good", "2026-11-28T09:00:00Z")], [], total=(0, 130)))
    assert pull_request.signed_sheet(tmp_path) == {"body": None, "author": "", "at": "", "more": True, "refused": [],
                                                   "earlier": [], "labelled": None}
    answer({"data": {"repository": {"pullRequest": {"reviews": None, "comments": {"totalCount": 0, "nodes": []}}}}})
    assert "did not answer (TypeError)" in pull_request.signed_sheet(tmp_path)
    monkeypatch.delenv("PR_NUMBER")
    assert pull_request.signed_sheet(tmp_path) is None  # a run on a workstation


def test_whether_the_verified_label_exists_is_read_in_the_same_query(tmp_path, monkeypatch):
    """D307 (#574): the label the verifier adds is a repository's; SIGNED asks it beside the pull request."""
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "GITHUB_GRAPHQL_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PR_NUMBER", "643")
    monkeypatch.setenv("GITHUB_REPOSITORY", "acme/app")
    monkeypatch.setenv("GITHUB_TOKEN", "t0ken")
    sent = []

    def answer(label):
        data = graphql([], [])
        data["data"]["repository"]["label"] = label

        def urlopen(request, timeout):
            import json
            sent.append(json.loads(request.data)["query"])
            return Answer(data)
        monkeypatch.setattr(pull_request.urllib.request, "urlopen", urlopen)

    answer(None)
    assert pull_request.signed_sheet(tmp_path)["labelled"] is False
    answer({"name": "verified"})
    assert pull_request.signed_sheet(tmp_path)["labelled"] is True
    assert len(sent) == 2 and all('label(name: "verified")' in query for query in sent), "one query, no new call"
    refused = graphql([], [])
    refused["data"]["repository"]["label"] = None
    refused["errors"] = [{"type": "FORBIDDEN", "path": ["repository", "label"]}]
    monkeypatch.setattr(pull_request.urllib.request, "urlopen", lambda request, timeout: Answer(refused))
    found = pull_request.signed_sheet(tmp_path)  # a token refused the label: the sheet is read, the label unknown
    assert isinstance(found, dict) and found["labelled"] is None, found
    refused["errors"].append({"type": "FORBIDDEN", "path": ["repository", "pullRequest", "reviews"]})
    assert "refused part of the query (FORBIDDEN)" in pull_request.signed_sheet(tmp_path)


def test_a_repository_without_the_verified_label_is_told_wherever_the_sheet_is_signed(tmp_path, monkeypatch, capsys):
    """#574: a project took v0.35.0, its verifier signed in a comment, and no label could start the check."""
    base, head = change(tmp_path, USER_FACING)
    for description in (sheet(PASSED), "No sheet in the description."):  # signed in a comment
        result, out = signed_check(tmp_path, base, head, monkeypatch, description,
                                   {**signed(PASSED, head=head), "labelled": False}, capsys)
        assert "WARNING [G11] this repository has no `verified` label" in out, out
        assert "nstack settings --apply creates it" in out, out
    for answer in ({**signed(PASSED, head=head), "labelled": True}, signed(PASSED, head=head)):  # held, or not read
        result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED), answer, capsys)
        assert "[G11]" not in out, out
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED), {**UNSIGNED, "labelled": False},
                               capsys)
    assert out.count("nstack settings --apply") == 1, "signed in the description: the [T2] warning names it, once"
    (tmp_path / "plain").mkdir()
    docs, docs_head = change(tmp_path / "plain")  # a module that owes no sheet
    result, out = signed_check(tmp_path / "plain", docs, docs_head, monkeypatch, "No sheet.", {**UNSIGNED, "labelled": False},
                               capsys)
    assert "[G11]" not in out, "no sheet owed, no label needed"


def test_more_than_one_page_is_said(tmp_path, monkeypatch, capsys):
    base, head = change(tmp_path, USER_FACING)
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED), {**signed(PASSED, head=head), "more": True}, capsys)
    assert result == 0 and "WARNING [T2] this pull request holds more than one page of comments or reviews" in out, out


def test_the_forge_declares_the_label_the_verifier_adds():
    from napkinstack import doctor, settings
    assert "verified" in doctor.LABELS and {"verified"} <= set(settings.LABEL_COLOURS) & set(settings.LABEL_MEANING)
    skeleton = Path(__file__).resolve().parents[2] / "skeleton"
    assert "types: [opened, edited, synchronize, reopened, labeled, unlabeled]" in (
        skeleton / ".github/workflows/pull-request.yml").read_text(encoding="utf-8")  # a label starts the run; a comment never


FAILED = (PASSED[0], PASSED[1], "automated", "failed — the dashboard did not open", PASSED[4], PASSED[5])


def _graphql_answer(monkeypatch, comments: list, reviews: list) -> None:
    for name in ("GH_TOKEN", "GITHUB_GRAPHQL_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PR_NUMBER", "643")
    monkeypatch.setenv("GITHUB_REPOSITORY", "acme/app")
    monkeypatch.setenv("GITHUB_TOKEN", "t0ken")
    monkeypatch.setattr(pull_request.urllib.request, "urlopen", lambda request, timeout: Answer(graphql(comments, reviews)))


def test_a_sheet_counts_only_signed_by_the_verifier_it_names(tmp_path, monkeypatch):
    """F1 of the verification: anyone may comment. A sheet written by another than the verifier it names,
    by an outsider, or naming a session from a person's account, replaces nothing."""
    dana = node(sheet(FAILED, verifier="@dana"), "2026-11-28T09:00:00Z")
    spoofs = [node(sheet(PASSED, verifier="@mallory"), "2026-11-28T10:00:00Z", "mallory", association="NONE"),
              node(sheet(PASSED, verifier="@dana"), "2026-11-28T11:00:00Z", "alice"),
              node(sheet(PASSED, verifier="session verifier-9"), "2026-11-28T12:00:00Z", "alice"),
              node(sheet(PASSED, verifier="@erin"), "2026-11-28T13:00:00Z", "erin", association="CONTRIBUTOR")]
    _graphql_answer(monkeypatch, [dana, *spoofs], [])
    found = pull_request.signed_sheet(tmp_path)
    assert found["author"] == "dana" and found["body"] == dana["body"], found
    assert [why.split(": ", 1)[1] for why in found["refused"]] == [
        "its author is not read as a collaborator of the repository (a private organisation membership reads so: "
        "make it public)", "its author is not the verifier it names (@dana)",
        "a session's sheet is signed by an agent's App, not a person's account nor the workflows'",
        "its author is not read as a collaborator of the repository (a private organisation membership reads so: "
        "make it public)"], found
    agent = node(sheet(PASSED, verifier="session verifier-9"), "2026-11-28T14:00:00Z", "napkinstack-agent", kind="Bot",
                 association="NONE")
    _graphql_answer(monkeypatch, [dana, agent], [])
    assert pull_request.signed_sheet(tmp_path)["author"] == "napkinstack-agent"  # an agent signs from its App
    echoed = node(sheet(PASSED, verifier="session verifier-9"), "2026-11-28T15:00:00Z", "github-actions", kind="Bot")
    _graphql_answer(monkeypatch, [dana, echoed], [])
    assert pull_request.signed_sheet(tmp_path)["author"] == "dana"  # the workflows' account posts what a step writes


def test_a_sheet_edited_by_another_dismissed_or_empty_is_not_a_signature(tmp_path, monkeypatch):
    """F2, F5, F6: a collaborator may edit another's comment, and one editor read hides a sequence of them: a
    signature is never edited, it is posted again. A dismissed review is withdrawn; a heading and a verifier
    with no rows sign nothing."""
    dana = node(sheet(PASSED, verifier="@dana"), "2026-11-28T09:00:00Z")
    later = [node(sheet(PASSED, verifier="@dana"), "2026-11-28T10:00:00Z", lastEditedAt="2026-11-28T10:30:00Z"),
             node("## Test sheet\n\nVerifier: @dana\n", "2026-11-28T11:00:00Z")]
    review = node(sheet(PASSED, verifier="@dana"), "2026-11-28T08:00:00Z", state="DISMISSED",
                  submittedAt="2026-11-28T12:00:00Z")
    pending = node(sheet(PASSED, verifier="@dana"), "2026-11-28T13:00:00Z", state="PENDING")
    _graphql_answer(monkeypatch, [dana, *later], [review, pending])
    found = pull_request.signed_sheet(tmp_path)
    assert found["at"] == "2026-11-28T09:00:00Z", found
    assert [why.split(": ", 1)[1] for why in found["refused"]] == [
        "the review is dismissed", "the review is pending",
        "it was edited after it was posted: a signature is posted again, in a new comment"], found


def test_a_review_dates_from_its_submission(tmp_path, monkeypatch):
    """F4: a review begun before a comment and submitted after it is the later signature."""
    comment = node(sheet(FAILED, verifier="@dana"), "2026-11-28T10:00:00Z")
    review = node(sheet(PASSED, verifier="@dana"), "2026-11-28T09:00:00Z", state="COMMENTED", submittedAt="2026-11-28T11:00:00Z")
    _graphql_answer(monkeypatch, [comment], [review])
    found = pull_request.signed_sheet(tmp_path)
    assert found["body"] == review["body"] and found["at"] == "2026-11-28T11:00:00Z", found


def test_a_scenario_reworded_in_the_description_is_not_covered(tmp_path, monkeypatch, capsys):
    """F3: the author rewrites S1 after the signature; its number alone would cover it."""
    base, head = change(tmp_path, USER_FACING)
    reworded = (PASSED[0], "Given a completely different scenario, when it runs, then it passes", *PASSED[2:])
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(reworded), signed(PASSED, head=head), capsys)
    assert result == 1 and "the description words scenario(s) S1 otherwise than the signed sheet" in out, out
    spaced = (PASSED[0], "  " + PASSED[1].upper().replace(" ", "  "), *PASSED[2:])
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(spaced), signed(PASSED, head=head), capsys)
    assert result == 0, out  # case and spacing are not words


def test_a_sheet_not_counted_is_said(tmp_path, monkeypatch, capsys):
    base, head = change(tmp_path, USER_FACING)
    answer = {**signed(PASSED, head=head), "refused": ["@mallory's of 2026-11-28T10:00:00Z: its author is not a collaborator"]}
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(PASSED), answer, capsys)
    assert result == 0 and "WARNING [T2] a sheet in a comment or a review is not counted as signed: @mallory's" in out, out


def test_a_table_without_its_number_column_is_said_not_raised(tmp_path, monkeypatch, capsys):
    """S1 of the audit: the coverage compares rows by their `#`; a sheet headed otherwise is T2's to say."""
    base, head = change(tmp_path, USER_FACING)
    renamed = sheet(PASSED).replace("| # |", "| ID |")
    assert "| ID |" in renamed
    for description, answer in ((renamed, signed(PASSED, head=head)), (sheet(PASSED), {**signed(PASSED, head=head),
                                                                                       "body": renamed.replace("{head}", head[:7])})):
        result, out = signed_check(tmp_path, base, head, monkeypatch, description, answer, capsys)
        assert "Traceback" not in out and "KeyError" not in out, out


def test_a_commit_cell_moved_from_one_signature_to_the_next_is_said(tmp_path, monkeypatch, capsys):
    """S2 of the audit: the verifier's earlier signatures are the sheet's history (T4), where no record holds it."""
    base, head = change(tmp_path, USER_FACING)
    older = git(tmp_path, "rev-parse", "HEAD~1")
    explored = ("S2", "Given the form, when it is submitted, then the page confirms", "explored", "passed",
                "https://ci.example/shot/2")
    first = sheet((*explored, older[:7]), verifier="session verifier-7")
    answer = {**signed((*explored, head[:7]), head=head), "earlier": [["2026-11-28T09:00:00Z", first]]}
    monkeypatch.setattr(pull_request, "recorded_rows", lambda *args, **kwargs: [])
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet((*explored[:2], "", "", "", "")), answer, capsys)
    assert result == 1 and f"[T4] scenario S2: its Commit cell moved from {older[:7]} to {head[:7]}" in out, out


def test_a_signed_sheet_posted_re_runs_the_check_and_nothing_else():
    """ADR-0013 (D319, #607): posting the signed sheet re-runs Test sheet and cycle, with no label;
    the workflow judges nothing, checks nothing out, and no comment reaches a shell."""
    text = (Path(__file__).parents[2] / "skeleton/.github/workflows/sheet-signed.yml").read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    assert workflow[True] == {"issue_comment": {"types": ["created"]},
                              "pull_request_review": {"types": ["submitted"]}}, workflow[True]
    assert workflow["permissions"] == {"actions": "write", "pull-requests": "read"}, workflow["permissions"]
    (job,) = workflow["jobs"].values()
    assert "contains(github.event.comment.body || github.event.review.body, 'Verifier:')" in job["if"], job["if"]
    # a comment holding no sheet skips the job: on the workflow, its group would cancel a re-run waiting
    assert "concurrency" not in workflow and job["concurrency"]["cancel-in-progress"] is True, workflow
    assert "head.repo.full_name == github.repository" in job["if"], job["if"]  # a fork's review cannot write
    steps = job["steps"]
    assert not any("uses" in step for step in steps), steps  # no checkout, no action
    script = "".join(step.get("run", "") for step in steps)
    assert "${{" not in script and "body" not in script, script  # untrusted text never in a run:
    assert "actions/workflows/pull-request.yml/runs?head_sha=" in script and "/rerun" in script, script
    assert job["name"] not in yaml.safe_load(
        (Path(__file__).parents[2] / "skeleton/.github/workflows/pull-request.yml").read_text(encoding="utf-8")
    )["jobs"]["description"]["name"]


def test_the_sheet_signed_workflow_never_waits_on_the_runner_a_run_behind_it_needs():
    """D329 (#633): with one self-hosted runner, the job polled up to 27 minutes for a run queued
    behind it on that runner, which could not start until the poll ended. A run not completed is
    cancelled and re-run at once: a queued one cancels immediately, wherever it waits."""
    workflow = yaml.safe_load((Path(__file__).parents[2] / "skeleton/.github/workflows/sheet-signed.yml").read_text(encoding="utf-8"))
    (job,) = workflow["jobs"].values()
    script = "".join(step.get("run", "") for step in job["steps"])
    assert "/cancel" in script and "/rerun" in script, script
    assert job["timeout-minutes"] <= 5, job["timeout-minutes"]
    assert "seq 1 80" not in script, script


def test_a_scenario_the_signed_sheet_removes_is_the_author_s_to_drop_from_the_description():
    """#600: the verifier wrote `Removed: S2 — why` in the signed sheet, the description still lists S2:
    T1 fails, and its Action names the author's move, never a re-signature that cannot clear it."""
    from napkinstack.pull_request import check_covered

    head = "| # | Given · when · then | Kind | Result | Commit | Evidence |\n|---|---|---|---|---|---|\n"
    row = "| {i} | given {i} when run then ok | automated | passed | abcdef1 | log |\n"

    def page(ids, removed=""):
        return ("## Test sheet\n\nVerifier: session 00000000-0000-0000-0000-000000000000\n\n" + head
                + "".join(row.format(i=i) for i in ids) + (f"\n{removed}\n" if removed else ""))

    said = []
    check_covered(page(["S1", "S2", "S3"]), page(["S1"], "Removed: S2 — the attest itself"),
                  lambda code, text: said.append((code, text)))
    (code, text), = said
    action = text.split("Action:")[1]
    assert code == "T1" and "S2" in text and "S3" in text, text
    assert "the author removes S2 from the description" in action and "Removed: S2 — <why>" in action, action
    assert "the verifier signs again" in action and "S3" in action.split("the verifier signs again")[1], action


GH_STUB = r'''#!/usr/bin/env python3
"""A stand-in for `gh api`: the runs of the head, read and changed as GitHub would (#668)."""
import json, os, subprocess, sys
state_file = os.environ["STUB_STATE"]
state = json.load(open(state_file))
args = sys.argv[1:]
assert args[0] == "api", args
args = args[1:]
jq = args[args.index("--jq") + 1] if "--jq" in args else None
method = args[args.index("-X") + 1] if "-X" in args else "GET"
path = next(a for a in args if a.startswith("repos/"))
state["calls"].append(f"{method} {path}")
if method == "POST" and path.endswith("/rerun"):
    run = int(path.split("/")[-2])
    after = state["after_rerun"].pop(str(run), None)
    if after is not None:  # the concurrency group: what the re-run's attempt did to the other runs
        state["runs"] = after
    else:
        for found in state["runs"]:
            if found["id"] == run:
                found.update(status="in_progress", conclusion=None)
    answer = None
elif method == "POST":
    answer = None
elif "/pulls/" in path:
    answer = {"head": {"sha": "abc123"}}
elif "/runs?" in path:
    per_page = int(path.split("per_page=")[1].split("&")[0])
    answer = {"workflow_runs": sorted(state["runs"], key=lambda r: -r["id"])[:per_page]}
else:
    run = int(path.split("/")[-1])
    answer = next(r for r in state["runs"] if r["id"] == run)
json.dump(state, open(state_file, "w"))
if answer is not None:
    text = json.dumps(answer)
    if jq:
        text = subprocess.run(["jq", "-r", jq], input=text, capture_output=True, text=True, check=True).stdout
    sys.stdout.write(text)
'''


def run_sheet_signed(tmp_path, runs, after_rerun):
    """The workflow's script run with a stubbed forge client and an instant `sleep`: its POSTs, its output."""
    import json
    workflow = yaml.safe_load((Path(__file__).parents[2] / "skeleton/.github/workflows/sheet-signed.yml").read_text(encoding="utf-8"))
    (job,) = workflow["jobs"].values()
    script = "".join(step.get("run", "") for step in job["steps"])
    stubs = tmp_path / "bin"
    stubs.mkdir()
    (stubs / "gh").write_text(GH_STUB, encoding="utf-8")
    (stubs / "sleep").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"runs": runs, "after_rerun": after_rerun, "calls": []}), encoding="utf-8")
    env = {**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}", "STUB_STATE": str(state),
           "GH_TOKEN": "x", "REPO": "o/r", "NUMBER": "7"}
    done = subprocess.run(["bash", "-e", "-c", script], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    return [call for call in json.loads(state.read_text())["calls"] if call.startswith("POST")], done.stdout


NEEDS_JQ = pytest.mark.skipif(not __import__("shutil").which("jq"), reason="the stub filters as --jq does, with jq")
RUN_PASSED = {"status": "completed", "conclusion": "success"}


@NEEDS_JQ
def test_a_newer_run_the_re_run_cancelled_is_re_run_in_its_place(tmp_path):
    """#668: a pull request event started run 2 while the job read the runs, which showed run 1 only;
    run 1's re-run joined the concurrency group and cancelled run 2. GitHub judges the required check
    on the newest suite, run 2's, cancelled: the merge was refused. The job re-runs run 2."""
    posts, out = run_sheet_signed(
        tmp_path, [{"id": 1, **RUN_PASSED}],
        {"1": [{"id": 2, "status": "completed", "conclusion": "cancelled"},
               {"id": 1, "status": "in_progress", "conclusion": None}]})
    assert posts == ["POST repos/o/r/actions/runs/1/rerun", "POST repos/o/r/actions/runs/2/rerun"], posts
    assert "run 2" in out, out


@NEEDS_JQ
def test_a_run_the_second_re_run_cancels_is_re_run_in_turn(tmp_path):
    """#668, the verifier's N1: a label toggled off and on starts runs 2 and 3; run 2's re-run, made
    before run 3 was listed, cancels it. The job watches the run it re-ran in turn: run 3 is re-run."""
    running = {"status": "in_progress", "conclusion": None}
    cancelled = {"status": "completed", "conclusion": "cancelled"}
    posts, _ = run_sheet_signed(
        tmp_path, [{"id": 1, **RUN_PASSED}],
        {"1": [{"id": 2, **cancelled}, {"id": 1, **running}],
         "2": [{"id": 3, **cancelled}, {"id": 2, **running}, {"id": 1, **cancelled}]})
    assert posts == [f"POST repos/o/r/actions/runs/{n}/rerun" for n in (1, 2, 3)], posts


@NEEDS_JQ
def test_the_re_run_s_own_attempt_cancelled_is_no_newer_run(tmp_path):
    """#668, the verifier's N3: only a run newer than the one re-run counts; its own attempt ended
    cancelled, with nothing newer listed, is not re-run again."""
    posts, _ = run_sheet_signed(tmp_path, [{"id": 1, **RUN_PASSED}],
                                {"1": [{"id": 1, "status": "completed", "conclusion": "cancelled"}]})
    assert posts == ["POST repos/o/r/actions/runs/1/rerun"], posts


@NEEDS_JQ
def test_a_newer_run_left_running_or_passed_is_not_re_run(tmp_path):
    """#668: only a newer run ended cancelled is re-run; one running is left to read the sheet, one
    passed already did; with no newer run, the one re-run is the only call."""
    for newer in ({"status": "in_progress", "conclusion": None}, RUN_PASSED):
        case = tmp_path / newer["status"]
        case.mkdir()
        posts, _ = run_sheet_signed(case, [{"id": 1, **RUN_PASSED}],
                                    {"1": [{"id": 2, **newer}, {"id": 1, "status": "in_progress", "conclusion": None}]})
        assert posts == ["POST repos/o/r/actions/runs/1/rerun"], (newer, posts)
    alone = tmp_path / "alone"
    alone.mkdir()
    posts, _ = run_sheet_signed(alone, [{"id": 1, **RUN_PASSED}], {})
    assert posts == ["POST repos/o/r/actions/runs/1/rerun"], posts


def test_no_delivered_template_mentions_an_account():
    """#742: `<@handle, …>` left in a description, as the template asks of the Verifier line, mentioned
    the real account `handle` on every pull request. No text a description, an issue or a form is
    made from holds a bare `@name` outside a code span; GitHub notifies no mention inside one."""
    skeleton = Path(__file__).resolve().parents[2] / "skeleton"
    sources = [skeleton / ".github" / "pull_request_template.md",
               *sorted(path for folder in (skeleton / ".github" / "ISSUE_TEMPLATE", skeleton / ".nstack" / "forms")
                       for path in folder.rglob("*") if path.is_file())]
    mention = re.compile(r"(?<![\w@`/.])@[A-Za-z0-9][A-Za-z0-9-]*")
    found = []
    for source in sources:
        text = re.sub(r"```.*?```", lambda fence: "\n" * fence[0].count("\n"),  # its lines kept, counted
                      source.read_text(encoding="utf-8"), flags=re.S)
        for number, line in enumerate(text.splitlines(), 1):
            for name in mention.findall(re.sub(r"`[^`]*`", "", line)):
                found.append(f"{source.relative_to(skeleton)}:{number}: {name}")
    assert not found, "\n".join(found)


def test_the_template_s_verifier_line_left_as_is_names_no_one():
    """#742: the Verifier line the template asks to leave as it is reads as no verifier, the old line
    too: before, `@handle` was taken for a person, and a sheet nobody signed warned "[T2] the sheet is
    signed in the description"."""
    template = (Path(__file__).resolve().parents[2] / "skeleton" / ".github" / "pull_request_template.md")
    text = template.read_text(encoding="utf-8")
    line = next(found for found in text.splitlines() if found.startswith("Verifier:"))
    assert not list(pull_request.HANDLES.finditer(line)), line
    assert pull_request.read_sheet(text)[0] == ""
    old = "Verifier: <@handle, or session and the agent session's identifier> — <on approval agent: what it is expert in>"
    for verifier in (line, old, "Verifier: <x> – <y>", "Verifier: <x>"):
        assert pull_request.read_sheet(sheet(PASSED).replace("Verifier: session verifier-7 — ran the sheet before "
                                                             "the diff", verifier))[0] == "", verifier
    assert pull_request.read_sheet(sheet(PASSED, verifier="@dana — <on approval agent: x>"))[0].startswith("@dana")


# --- #754: a lot's sheet ties each row to its deliverable, and each deliverable has one ---------------

def t2_lot(body: str, deliverables) -> list[str]:
    messages = []
    pull_request.check_sheet(body, "a" * 40, ["a reason"], lambda rule, message: messages.append(f"{rule} {message}"),
                             deliverables=deliverables)
    return [message for message in messages if message.startswith("T2")]


def lot_row(number: str, given: str) -> tuple[str, ...]:
    return (number, given, "automated", "passed", "https://ci.example/run/1", "a" * 7)


def test_t2_a_lot_s_sheet_has_rows_for_each_deliverable():
    body = sheet(lot_row("S1", "D1 — Given x, when y, then z"), lot_row("S2", "d2 – Given x, when y, then z"))
    assert t2_lot(body, ["D1", "D2"]) == []


def test_t2_names_a_deliverable_of_the_lot_with_no_scenario():
    body = sheet(lot_row("S1", "D1 — Given x, when y, then z"), lot_row("S2", "D1 — Given a, when b, then c"))
    failed = t2_lot(body, ["D1", "D2"])
    assert len(failed) == 1 and "D2 has no scenario in the sheet" in failed[0], failed


def test_t2_names_a_lot_s_row_that_says_no_deliverable_or_another():
    body = sheet(lot_row("S1", "D1 — Given x"), lot_row("S2", "Given y"), lot_row("S3", "D9 — Given z"),
                 lot_row("S4", "D2 — Given w"))
    failed = t2_lot(body, ["D1", "D2"])
    assert any("scenario S2" in one and "no deliverable" in one for one in failed), failed
    assert any("scenario S3" in one and "D9" in one for one in failed), failed
    assert len(failed) == 2, failed


def test_t2_reads_a_deliverable_column_too():
    columns = "| # | Deliverable | Given · when · then | Kind | Result | Evidence | Commit |"
    body = "\n".join(["## Test sheet", "", "Verifier: session verifier-7 — ran it", "", columns, "|---|---|---|---|---|---|---|",
                      "| S1 | D1 | Given x | automated | passed | https://ci.example/run/1 | aaaaaaa |",
                      "| S2 | D2 | Given y | automated | passed | https://ci.example/run/2 | aaaaaaa |", "", "## Summary", ""])
    assert t2_lot(body, ["D1", "D2"]) == []


def test_t2_asks_nothing_of_a_single_deliverable_s_rows():
    assert t2_lot(sheet(lot_row("S1", "Given x, when y, then z")), ["D1"]) == []


def test_pr_check_judges_a_lot_s_sheet_by_the_description_s_deliverables(tmp_path, capsys, monkeypatch):
    """#754: run reads the description's Deliverable: lines, the sheet's rows say theirs."""
    base, head = change(tmp_path, USER_FACING)
    body = sheet(("S1", "D1 — Given an account, when it signs in, then the dashboard", "automated", "passed",
                  "https://ci.example/run/1", "{head}"))
    check(tmp_path, base, head, body, monkeypatch, deliverable_line="Deliverable: D1\nDeliverable: D2")
    assert "D2 has no scenario in the sheet" in capsys.readouterr().out


@pytest.mark.parametrize(("given", "owner"), [
    ("D1 3c — Given x", "D1"), ("D1: Given x", "D1"), ("**D1** — Given x", "D1"), ("D1a — Given x", "D1"),
    ("D1 (1/2) — Given x", "D1"), ("D1-like Given x", None), ("D12-feature Given x", None), ("Given D1 —", None),
])
def test_t2_reads_a_row_s_deliverable_as_deliver_reads_a_title_opening_with_it(given, owner):
    """#754 verifier: the row's id reads as K3 and deliver read a title's, no wider."""
    assert pull_request._owners({"given · when · then": given}) == ([owner] if owner else [])


def test_t2_an_empty_deliverable_cell_falls_back_to_the_scenario_and_a_foreign_one_fails():
    columns = "| # | Deliverable | Given · when · then | Kind | Result | Evidence | Commit |"
    rows = ["| S1 |  | D1 — Given x | automated | passed | https://ci.example/run/1 | aaaaaaa |",
            "| S2 | D2 | Given y | automated | passed | https://ci.example/run/2 | aaaaaaa |",
            "| S3 | D9 | Given z | automated | passed | https://ci.example/run/3 | aaaaaaa |"]
    body = "\n".join(["## Test sheet", "", "Verifier: session verifier-7 — ran it", "", columns,
                      "|---|---|---|---|---|---|---|", *rows, "", "## Summary", ""])
    failed = t2_lot(body, ["D1", "D2"])
    assert len(failed) == 1 and "scenario S3: D9 is no deliverable" in failed[0], failed


def test_t2_a_row_naming_none_is_said_once_and_the_missing_deliverable_says_why():
    body = sheet(lot_row("S1", "D1 — Given x"), lot_row("S2", "Given y"))
    failed = t2_lot(body, ["D1", "D2"])
    assert len(failed) == 2 and "scenario S2: says no deliverable" in failed[0], failed
    assert "D2 has no scenario in the sheet that says it" in failed[1], failed


def test_t2_an_empty_scenario_is_said_once(tmp_path):
    messages = []
    pull_request.check_sheet(sheet(lot_row("S1", "D1 — Given x"), lot_row("S2", "D2 — Given y"),
                                   ("S3", "", "automated", "passed", "https://ci.example/run/1", "a" * 7)),
                             "a" * 40, ["a reason"], lambda rule, message: messages.append(message), deliverables=["D1", "D2"])
    said = [one for one in messages if "S3" in one]
    assert len(said) == 1 and said[0].startswith("scenario S3: given · when · then missing\n      Action: "), messages


def test_t2_a_lot_s_sheet_signed_in_a_comment_is_judged_by_the_description_s_deliverables(tmp_path, monkeypatch, capsys):
    """#754 verifier: the rows are the signed comment's, the deliverables the description's."""
    base, head = change(tmp_path, USER_FACING)
    monkeypatch.setenv("PR_AUTHOR", "alice")
    monkeypatch.setattr(pull_request, "signed_sheet", lambda path: signed(
        ("S1", "D1 — Given an account, when it signs in, then the dashboard", "automated", "passed",
         "https://ci.example/run/1", "{head}"), head=head))
    monkeypatch.setattr(pull_request, "traces", lambda path: {"alice", "dana"})
    check(tmp_path, base, head, "No sheet here.", monkeypatch, deliverable_line="Deliverable: D1\nDeliverable: D2")
    assert "D2 has no scenario in the sheet" in capsys.readouterr().out


WRITTEN = (("S1", "Given an account, when the password is valid, then the dashboard", "automated", "", "", ""),
           ("S2", "Given the form, when it is submitted, then the page confirms", "explored", "", "", ""))


@pytest.mark.parametrize("verifier", ["", "<@handle, or session and the agent session's identifier>",
                                      "session verifier-7", "dashes", "template", "human only"])
def test_a_sheet_written_and_not_yet_run_waits_for_its_verifier(tmp_path, capsys, monkeypatch, verifier):
    """#761: a sheet written before the code, as §7 asks, failed T2 on every pull request until its
    verifier signed — red was the expected path, and a fault looked the same. Rows written, every
    result empty, no signed sheet: the run waits (exit 3), said once, never failed."""
    base, head = change(tmp_path, USER_FACING)
    rows = WRITTEN
    if verifier == "dashes":  # the verifier of #772: a result written `—` is empty too
        rows, verifier = tuple(row[:3] + (dash, "—", "-") for row, dash in zip(WRITTEN, ("—", "*—*"))), ""
    if verifier == "template":  # the verifier of #772: the template's Result placeholder left as it is
        rows, verifier = tuple(row[:3] + ("<passed · failed · not verified>", "", "") for row in WRITTEN), ""
    if verifier == "human only":  # a human-only row waits as an automated one does
        rows, verifier = (WRITTEN[0], WRITTEN[1][:2] + ("human only — needs a phone",) + WRITTEN[1][3:]), ""
    assert check(tmp_path, base, head, sheet(*rows, verifier=verifier), monkeypatch) == 3
    out = capsys.readouterr().out
    assert "WAITING [T2] the sheet awaits its verifier's signature: S1, S2 have no result yet" in out, out
    assert "FAIL" not in out and "Pull request rules: waiting for the verifier's signature." in out, out


def test_waiting_is_never_a_fault_s_cover(tmp_path, capsys, monkeypatch):
    """Waiting covers only a sheet whose every result is empty: one result filled, a row with no
    scenario, a bad kind, or any other finding of the run is a fault, and the run fails."""
    base, head = change(tmp_path, USER_FACING)
    filled = (WRITTEN[0][:3] + ("passed", "https://ci.example/run/1", head[:7]), WRITTEN[1])
    no_scenario = (WRITTEN[0], ("S2", "—", "explored", "", "", ""))
    bad_kind = (WRITTEN[0], ("S2", "Given x, when y, then z", "by eye", "", "", ""))
    template_scenario = (WRITTEN[0], ("S2", "<Given …, when …, then …>", "automated", "", "", ""))
    split = (WRITTEN[0], ("S2", "Given x, when y, then z", "explored", "", "a | b", ""))
    for rows in (filled, no_scenario, bad_kind, template_scenario, split):
        assert check(tmp_path, base, head, sheet(*rows), monkeypatch) == 1
        out = capsys.readouterr().out
        assert "WAITING" not in out and "FAIL [T2]" in out, out
    assert check(tmp_path, base, head, sheet(*WRITTEN), monkeypatch, deliverable_line=None) == 1
    out = capsys.readouterr().out
    assert "FAIL [K3]" in out and "Pull request rules: waiting" not in out, out


def test_a_signed_sheet_with_no_result_is_a_fault_not_a_wait(tmp_path, monkeypatch, capsys):
    """The verifier signed: an empty result in the signed sheet is theirs to fill, not a wait."""
    base, head = change(tmp_path, USER_FACING)
    answer = signed(PASSED, head=head)
    answer["body"] = sheet(*WRITTEN, verifier="@dana")
    result, out = signed_check(tmp_path, base, head, monkeypatch, sheet(*WRITTEN), answer, capsys)
    assert result == 1 and "WAITING" not in out and "result ''" in out, out
