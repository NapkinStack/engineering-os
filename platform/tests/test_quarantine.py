"""PDR-0029 §3.3: a test flaky twice is due for quarantine; a quarantine is owned, tracked and dated
(M14), said past its date, and keeps the cycle from closing (C12)."""
from __future__ import annotations

import datetime
import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

from napkinstack import attest
from napkinstack.fitness import manifests, plan

TODAY = datetime.date.today()
NOW = datetime.datetime.now(datetime.timezone.utc)


def git(root: Path, *args: str, when: datetime.date | None = None) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="ada@example.invalid",
               GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="ada@example.invalid")
    if when is not None:
        env["GIT_COMMITTER_DATE"] = env["GIT_AUTHOR_DATE"] = f"{when.isoformat()}T12:00:00+00:00"
    return subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, check=True).stdout.strip()


def entry(**changes) -> dict:
    data = {"test": "sign-in › keeps the email typed", "issue": "#214", "owner": "@alice",
            "until": (TODAY + datetime.timedelta(days=20)).isoformat()}
    return {key: value for key, value in {**data, **changes}.items() if value is not None}


def module(root: Path, quarantined, name: str = "capture") -> Path:
    folder = root / "modules" / name
    (folder / "tests").mkdir(parents=True, exist_ok=True)
    data = {"module": {"name": name, "responsibility": "Records sound.", "owner": "acme/team",
                       "lifecycle": "active", "criticality": "standard", "user_facing": False},
            "commands": {"check": "true", "test": "true"},
            "evidence": {"quarantined": quarantined}}
    (folder / "MANIFEST.yaml").write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    for page in ("AGENTS.md", "README.md"):
        (folder / page).write_text(f"# {name}\n", encoding="utf-8")
    (folder / "code.py").write_text("x = 1\n", encoding="utf-8")
    return folder


def checked(root: Path, capsys) -> tuple[int, str]:
    capsys.readouterr()
    code = manifests.run(root)
    return code, capsys.readouterr().out


# --- M14 ------------------------------------------------------------------------------------

@pytest.mark.parametrize("quarantined, said", [
    ({"test": "x"}, "must be a list"),
    (["sign-in"], "is a mapping"),
    ([entry(issue=None)], "names no issue"),
    ([entry(owner=None)], "names no owner"),
    ([entry(test=None)], "entry 1 names no test"),
    ([entry(owner="  ")], "names no owner"),
    ([entry(until=None)], "has no until"),
    ([entry(until="soon")], "has no until"),
    ([entry(why="slow")], "unknown key 'why'"),
    ([entry(until=(TODAY + datetime.timedelta(days=31)).isoformat())], "more than 30 days after"),
    ([entry(until=(TODAY - datetime.timedelta(days=1)).isoformat())], "before"),
])
def test_m14_refuses_a_quarantine_nobody_owns_tracks_or_dates(tmp_path, capsys, quarantined, said):
    module(tmp_path, quarantined)
    code, out = checked(tmp_path, capsys)
    assert code == 1 and "[M14]" in out and said in out, out


def test_m14_accepts_a_quarantine_within_its_month_and_m12_knows_the_key(tmp_path, capsys):
    module(tmp_path, [entry(until=(TODAY + datetime.timedelta(days=30)).isoformat())])
    code, out = checked(tmp_path, capsys)
    assert code == 0 and "[M14]" not in out and "[M12]" not in out, out


def test_m14_measures_the_month_from_the_commit_that_set_the_date(tmp_path, capsys):
    """Set 40 days ago until 25 days after: accepted, and past due now — said with its owner, never a failure."""
    git(tmp_path, "init", "-q")
    set_on = TODAY - datetime.timedelta(days=40)
    module(tmp_path, [entry(until=(set_on + datetime.timedelta(days=25)).isoformat())])
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "quarantine", when=set_on)
    code, out = checked(tmp_path, capsys)
    assert code == 0, out
    assert "WARNING [M14] capture" in out and "past due since" in out and "@alice" in out and "#214" in out, out


def test_m14_refuses_a_renewal_that_reaches_past_the_month_of_its_own_commit(tmp_path, capsys):
    git(tmp_path, "init", "-q")
    set_on = TODAY - datetime.timedelta(days=40)
    module(tmp_path, [entry(until=(set_on + datetime.timedelta(days=25)).isoformat())])
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "quarantine", when=set_on)
    module(tmp_path, [entry(until=(set_on + datetime.timedelta(days=45)).isoformat())])  # not committed: set today
    code, out = checked(tmp_path, capsys)
    assert code == 0 and "past due" not in out, out
    git(tmp_path, "commit", "-qam", "renewed", when=set_on + datetime.timedelta(days=5))
    code, out = checked(tmp_path, capsys)
    assert code == 1 and "more than 30 days after" in out, out


# --- the plan: Needs you, C12 ---------------------------------------------------------------

CHARTER = {"status": "accepted", "decider": "@alice",
           "success_criteria": ["Customers receive their invoice the day their order ships"]}
TABLE = "\n## What needs a person\n\n| Deliverable | Who | The literal gesture |\n|---|---|---|\n"


def write(root: Path, relative: str, front: dict, body: str = "\n# Cycle\n") -> None:
    path = root / "docs" / "project" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n" + yaml.safe_dump(front, sort_keys=False) + "---\n" + body, encoding="utf-8")


def cycle(start: datetime.date, **changes) -> dict:
    return {"goal": "Customers receive their invoices", "status": "accepted", "appetite_weeks": 3,
            "start": start.isoformat(), "end": (start + datetime.timedelta(weeks=3)).isoformat(),
            "deliverables": [{"id": "D1", "title": "Send an invoice", "module": "capture", "state": "ready",
                              "acceptance": ["Given an order, when it ships, then an invoice is sent"]}], **changes}


def framed(root: Path, closed_on: datetime.date | None, until: datetime.date) -> None:
    write(root, "charter.md", CHARTER)
    if closed_on is not None:
        write(root, "cycles/01-first.md", cycle(closed_on - datetime.timedelta(weeks=3), status="closed",
                                                 outcome="completed", ended_on=closed_on.isoformat()))
    write(root, "cycles/02-second.md", cycle(TODAY - datetime.timedelta(days=3)), TABLE)
    module(root, [entry(until=until.isoformat())])


def test_a_cycle_does_not_close_on_a_quarantine_past_due(tmp_path, capsys):
    framed(tmp_path, closed_on=TODAY, until=TODAY - datetime.timedelta(days=2))
    capsys.readouterr()
    assert plan.run(tmp_path) == 1
    out = capsys.readouterr().out
    assert "[C12] docs/project/cycles/01-first.md" in out and "sign-in › keeps the email typed" in out, out
    assert "@alice" in out and "renew it" in out, out


def test_a_closure_before_the_quarantine_s_date_stays_green(tmp_path, capsys):
    """The debt stops the cycle's end, never the work: the running cycle's pull requests stay green."""
    framed(tmp_path, closed_on=TODAY - datetime.timedelta(days=5), until=TODAY - datetime.timedelta(days=2))
    capsys.readouterr()
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


def test_a_quarantine_past_due_needs_someone(tmp_path, capsys):
    framed(tmp_path, closed_on=None, until=TODAY - datetime.timedelta(days=2))
    capsys.readouterr()
    assert plan.needs(tmp_path) == 0
    out = capsys.readouterr().out
    assert "capture: the quarantine of 'sign-in › keeps the email typed' is past due since" in out, out
    assert "@alice, #214" in out and "before the cycle closes" in out, out


def test_a_quarantine_within_its_date_needs_nobody(tmp_path, capsys):
    framed(tmp_path, closed_on=None, until=TODAY + datetime.timedelta(days=2))
    capsys.readouterr()
    plan.needs(tmp_path)
    assert "quarantine" not in capsys.readouterr().out


# --- attest: the second flake ---------------------------------------------------------------

def record(commit: str, names: list[str], at: datetime.datetime = NOW, module_name: str = "capture") -> dict:
    return {"record": attest.RECORD, "commit": commit, "at": at.isoformat(timespec="microseconds"),
            "evidence": [{"module": module_name, "folder": f"modules/{module_name}/.evidence/e2e",
                          "audit": {"flaky": names, "flaky_count": len(names)}}]}


def note(root: Path, commit: str, *lines: dict) -> None:
    git(root, "notes", f"--ref={attest.NOTES}", "add", "-f", "-m",
        "\n".join(json.dumps(line) for line in lines), commit)


@pytest.fixture
def history(tmp_path):
    git(tmp_path, "init", "-q")
    commits = []
    for number in range(3):
        (tmp_path / "file.txt").write_text(f"{number}\n", encoding="utf-8")
        git(tmp_path, "add", "-A")
        git(tmp_path, "commit", "-q", "-m", f"change {number}")
        commits.append(git(tmp_path, "rev-parse", "HEAD"))
    return tmp_path, commits


NAME = "sign-in › keeps the email typed"


def test_a_test_flaky_on_two_commits_within_a_month_is_due(history):
    root, (first, _, last) = history
    note(root, first, record(first, [NAME], NOW - datetime.timedelta(days=12)))
    current = record(last, [NAME, "export › resumes"])
    note(root, last, current)
    assert attest.quarantine_due(root, current) == [
        f"quarantine due: capture: {NAME} (flaky at {', '.join(sorted([first[:7], last[:7]]))}, within 30 days)"]


@pytest.mark.parametrize("earlier", [
    pytest.param(lambda first: record(first, [NAME], NOW - datetime.timedelta(days=31)), id="older than a month"),
    pytest.param(lambda first: record(first, ["export › resumes"]), id="another test"),
    pytest.param(lambda first: record(first, [NAME], module_name="billing"), id="another module"),
])
def test_one_flake_in_a_month_is_due_for_nothing(history, earlier):
    root, (first, _, last) = history
    note(root, first, earlier(first))
    current = record(last, [NAME])
    note(root, last, current)
    assert attest.quarantine_due(root, current) == []


def test_runs_of_one_commit_count_once_and_a_voided_run_not_at_all(history):
    root, (first, middle, last) = history
    gone = record(first, [NAME], NOW - datetime.timedelta(days=2))
    note(root, first, gone, {"record": attest.RECORD, "commit": first, "void": True, "voids": [gone["at"]],
                             "at": NOW.isoformat()})
    current = record(last, [NAME])
    note(root, last, record(last, [NAME], NOW - datetime.timedelta(hours=1)), current)
    assert attest.quarantine_due(root, current) == []
    note(root, middle, record(middle, [NAME], NOW - datetime.timedelta(days=3)))
    assert len(attest.quarantine_due(root, current)) == 1


def test_a_quarantined_test_is_due_for_nothing(history):
    root, (first, _, last) = history
    module(root, [entry()])
    note(root, first, record(first, [NAME]))
    current = record(last, [NAME])
    assert attest.quarantine_due(root, current) == []
