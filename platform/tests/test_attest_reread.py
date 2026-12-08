"""PDR-0029 stage 2, §2.2 (D362): the re-read costs no second run. A step declares what it reads;
one that passed in the commit's record, on the same base, engine and person — and labels, where it
reads them — is kept, not run again. The session-link step and pr-check always run: what they read
(the description, the signed sheet, the forge) changes between a landing attest and its re-read.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from napkinstack import attest

from test_attest import IDENTITY, git, project, records  # noqa: F401  (the identity fixture is autouse there)


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for name, value in IDENTITY.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(attest.provenance, "engine", lambda: ("0.17.0", None))


def steps(root: Path) -> tuple[attest.Check, ...]:
    def count(name: str, **flags) -> attest.Step:
        return attest.Step(name, name, f"echo {name} >> {root}/../runs", **flags)

    return (attest.Check("Tree", (count("tree", kept=True),)),
            attest.Check("Scope", (count("scope", kept=True, labels=True),)),
            attest.Check("Hooks", (count("hooks", kept=True), count("history", kept=True), count("said"))),
            attest.Check("Sheet", (count("sheet"),)))


def ran(root: Path) -> list[str]:
    path = root.parent / "runs"
    found = path.read_text(encoding="utf-8").split() if path.is_file() else []
    path.unlink(missing_ok=True)
    return found


def setup(tmp_path, monkeypatch) -> tuple[Path, str]:
    root = tmp_path / "p"
    root.mkdir()
    head = project(root)
    monkeypatch.setattr(attest, "CHECKS", steps(root))
    return root, head


def test_a_step_that_reads_the_tree_is_kept_on_the_same_commit_base_engine_and_person(tmp_path, monkeypatch, capsys):
    root, head = setup(tmp_path, monkeypatch)
    assert attest.run(root, "HEAD", None, "") == 0
    assert ran(root) == ["tree", "scope", "hooks", "history", "said", "sheet"]
    first = records(root, head)[0]["at"]
    capsys.readouterr()
    assert attest.run(root, "HEAD", None, "") == 0
    assert ran(root) == ["said", "sheet"], "the re-read runs only what reads the description, the sheet or the forge"
    record = records(root, head)[-1]
    hooks = next(check for check in record["checks"] if check["name"] == "Hooks")
    assert hooks["passed"] and [step.get("kept_from") for step in hooks["steps"]] == [first, first, None], hooks
    out = capsys.readouterr().out
    assert f"ok   [attest] Tree: kept from the record of {first}" in out, out
    assert f"ok   [attest] Hooks: 2 of 3 steps kept from the record of {first}" in out, out
    # A third read keeps from the first run, not from the re-read that kept it.
    assert attest.run(root, "HEAD", None, "") == 0 and ran(root) == ["said", "sheet"]
    assert records(root, head)[-1]["checks"][0]["steps"][0]["kept_from"] == first


def test_again_runs_every_step(tmp_path, monkeypatch):
    root, _ = setup(tmp_path, monkeypatch)
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    assert attest.run(root, "HEAD", None, "", again=True) == 0 and len(ran(root)) == 6


def test_another_person_keeps_nothing(tmp_path, monkeypatch):
    root, _ = setup(tmp_path, monkeypatch)
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    monkeypatch.setenv("GIT_COMMITTER_NAME", "other")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "other@example.invalid")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "other")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "other@example.invalid")
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6


def test_another_engine_or_base_keeps_nothing(tmp_path, monkeypatch):
    root, head = setup(tmp_path, monkeypatch)
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    monkeypatch.setattr(attest.provenance, "engine", lambda: ("0.17.1", None))
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    (root / "b.md").write_text("b\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "second\n\nAgent-Session: a-session")
    git(root, "checkout", "-q", head)
    assert attest.run(root, "main", None, "") == 0 and len(ran(root)) == 6, "another base commit"


def test_a_step_that_reads_the_labels_runs_again_when_they_change(tmp_path, monkeypatch):
    root, _ = setup(tmp_path, monkeypatch)
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    assert attest.run(root, "HEAD", None, "large-change") == 0
    assert ran(root) == ["scope", "said", "sheet"]


def test_a_failed_step_is_never_kept(tmp_path, monkeypatch):
    root, _ = setup(tmp_path, monkeypatch)
    flaky = root.parent / "fail-once"
    flaky.write_text("", encoding="utf-8")
    checks = list(steps(root))
    checks[0] = attest.Check("Tree", (attest.Step("tree", "tree", f"echo tree >> {root}/../runs; "
                                                  f"if [ -f {flaky} ]; then rm {flaky}; false; fi", kept=True),))
    monkeypatch.setattr(attest, "CHECKS", tuple(checks))
    assert attest.run(root, "HEAD", None, "") == 1 and len(ran(root)) == 6
    assert attest.run(root, "HEAD", None, "") == 0
    assert ran(root) == ["tree", "said", "sheet"], "the failed step ran again, the passed ones were kept"


def test_a_void_keeps_nothing_and_a_step_kept_from_a_voided_run_is_said(tmp_path, monkeypatch):
    root, head = setup(tmp_path, monkeypatch)
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 2
    kept = records(root, head)[-1]["checks"][2]
    assert not attest.kept_from_voided(root, kept, head)
    assert attest.void(root, "HEAD", "a flake hid a defect", base="HEAD") == 0
    assert attest.kept_from_voided(root, kept, head), "a step kept from a voided run is unsound"
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6


def test_the_project_s_steps_declare_what_they_read():
    """§2.2's table: the session-link step and pr-check are never kept; Module checks keeps by its own rule."""
    flags = {(check.name, step.label): (step.kept, step.labels) for check in attest.CHECKS for step in check.steps}
    assert [step.label for check in attest.CHECKS for step in check.steps if step.dated] == [
        "Manifests, boundaries, skills, plan, hygiene"], "fitness reads the date (a removal date passed)"
    assert flags == {
        ("Fitness functions", "Manifests, boundaries, skills, plan, hygiene"): (True, False),  # the same day: dated
        ("PR scope and review budget", "One PR = one module"): (True, True),
        ("Hooks and secrets", "Hooks on every file"): (True, False),
        ("Hooks and secrets", "Secrets in the whole git history"): (True, False),
        ("Hooks and secrets", "No private session link in a message"): (False, False),
        ("Test sheet and cycle", "Test sheet and cycle"): (False, False),
        ("Module checks", "Every changed module"): (False, False),
    }


def test_a_step_kept_through_a_re_read_is_not_kept_once_a_merged_void_names_its_first_run(tmp_path, monkeypatch):
    """Another clone voided the first run; its void line reaches this note by a merge of notes, naming that
    run alone: the re-read that kept from it stays the latest record, and nothing is kept through it."""
    import json

    root, head = setup(tmp_path, monkeypatch)
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    first = records(root, head)[0]["at"]
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 2
    note = git(root, "notes", f"--ref={attest.NOTES}", "show", head)
    void = {"record": attest.RECORD, "commit": head, "at": "0000-01-01T00:00:00+00:00", "void": True,
            "voids": [first], "reason": "voided on another clone"}
    git(root, "notes", f"--ref={attest.NOTES}", "add", "--force", "-m", note + "\n" + json.dumps(void), head)
    assert attest.latest(root, head)["at"] != first, "the re-read is still the record"
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6


def test_a_step_whose_command_changed_is_not_kept(tmp_path, monkeypatch):
    root, _ = setup(tmp_path, monkeypatch)
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    checks = list(steps(root))
    checks[0] = attest.Check("Tree", (attest.Step("tree", "tree", f"echo tree >> {root}/../runs # v2", kept=True),))
    monkeypatch.setattr(attest, "CHECKS", tuple(checks))
    assert attest.run(root, "HEAD", None, "") == 0 and ran(root) == ["tree", "said", "sheet"]


def test_a_step_whose_rules_read_the_date_is_kept_on_the_same_day_only(tmp_path, monkeypatch):
    import datetime

    root, _ = setup(tmp_path, monkeypatch)
    checks = list(steps(root))
    checks[0] = attest.Check("Tree", (attest.Step("tree", "tree", f"echo tree >> {root}/../runs", kept=True,
                                                  dated=True),))
    monkeypatch.setattr(attest, "CHECKS", tuple(checks))
    assert attest.run(root, "HEAD", None, "") == 0 and len(ran(root)) == 6
    assert attest.run(root, "HEAD", None, "") == 0 and ran(root) == ["said", "sheet"]

    tomorrow = datetime.date.today() + datetime.timedelta(days=1)

    class Tomorrow(datetime.date):
        @classmethod
        def today(cls):
            return tomorrow

    monkeypatch.setattr(attest.datetime, "date", Tomorrow)
    assert attest.run(root, "HEAD", None, "") == 0 and ran(root) == ["tree", "said", "sheet"]
