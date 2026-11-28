"""
Pull request rules read from the description (PDR-0003, PDR-0002): every rule proves it
fails (P5) and names itself (P6). Run by platform/tests/run.sh.
"""

from __future__ import annotations

import datetime
import os
import subprocess
from pathlib import Path

import pytest
import yaml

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
    if frame:
        framed(root)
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


BROKEN = cycle(start=datetime.date.today() - datetime.timedelta(days=22))  # ended yesterday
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
    "K2 on the end date itself": (lambda r: framed(r, cycles={"01-first.md": cycle(
        start=datetime.date.today() - datetime.timedelta(weeks=3))}), "Deliverable: D1", "",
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
    assert "session" not in verifier or "WARNING [T2]" not in output, output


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


def test_k3_tells_a_ready_deliverable_to_move(tmp_path, capsys, monkeypatch):
    """Measured on 2026-10-15: a deliverable stayed `ready` after seven pull requests had merged in
    its name. A delivery pull request nobody holds is told to claim it — the hold says it is in
    progress (D183) —, never to change the cycle file; a warning, the state being the decider's record."""
    base, head = change(tmp_path)
    assert check(tmp_path, base, head, "A change.", monkeypatch) == 0
    output = capsys.readouterr().out
    assert "WARNING [K3]" in output and "nstack claim" in output and "01-first.md" in output, output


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


def test_ci_gives_pr_check_the_pull_request_s_number_and_a_read_token():
    """Without them the verifier's hand is never read, and nothing says so on a forged sheet (#363)."""
    workflow = yaml.safe_load((Path(__file__).parents[2] / "skeleton/.github/workflows/pull-request.yml")
                              .read_text(encoding="utf-8"))
    assert workflow["permissions"] == {"contents": "read", "pull-requests": "read"}, workflow["permissions"]
    # D218 (#394): only the pull request's own events run it — a review's failed run stayed beside the
    # later green one and blocked the merge; a review is read at the next run, which an edit starts
    assert set(workflow[True]) == {"pull_request"}, workflow[True]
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
