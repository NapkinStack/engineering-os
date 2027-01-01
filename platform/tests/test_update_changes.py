"""D461: an update says what it changes in the project and what it leaves to do, where every session finds it:
in the command's output and in the update's own commit. It named an address alone, which an agent offline, or
one that opens later, never read; and nothing said that a session already open keeps the former rules."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from napkinstack import hold, project

ROOT = Path(__file__).resolve().parents[2]
CHANGELOG = """# Changelog

- **In your project** — what the update merges.

---

## v1.3.0 — 2026-03-01

Said to nobody.

**In the engine**

- **The engine's own** (D3).

**In your project**

- **The third** (D3,
  #30): `nstack hold --person @alice`, closes the gap.

**Migration.** Do the third step (D3).

```bash
echo third
```

---

## v1.2.0 — 2026-02-01

**In the engine**

- **Engine alone.**

## v1.1.0 — 2026-01-02

**In your project**

- **The first.** (D1 to D3)

**In this repository only**

- **Ours.**

**Migration** — do the first step.

## v1.0.0 — 2026-01-01

**In your project**

- **Already there.**
"""


def test_every_version_crossed_is_said_the_oldest_first():
    said = project.changes(CHANGELOG, "v1.0.0")
    order = ["v1.1.0 — 2026-01-02", "The first.", "Migration:\ndo the first step", "v1.2.0 — 2026-02-01", "Nothing in your project.",
             "v1.3.0 — 2026-03-01", "The third", "Do the third step", "echo third"]
    assert [said.index(part) for part in order] == sorted(said.index(part) for part in order), said
    for absent in ("Already there", "Engine alone", "The engine's own", "Ours", "Said to nobody", "**Migration", "---"):
        assert absent not in said, said


def test_a_project_pinned_to_a_commit_starts_from_its_version():
    assert project.changes(CHANGELOG, "v1.2.0-4-gabcdef1") == project.changes(CHANGELOG, "v1.2.0")


@pytest.mark.parametrize("previous", ["v1.3.0", "v9.0.0", "abcdef1", "None", "v1.2"])
def test_a_version_the_file_does_not_hold_says_nothing_rather_than_everything(previous):
    assert project.changes(CHANGELOG, previous) == ""


def test_the_text_notifies_nobody_and_names_no_record_of_the_framework():
    said = project.changes(CHANGELOG, "v1.2.0")
    assert "--person @<alice>" in said and "D3" not in said and "#30" not in said, said


def test_no_version_published_delivers_or_closes_anything_in_a_project():
    """The commit's text is read by the forge and by nstack: a `Deliverable:` line, or `closes #12`, would act."""
    said = project.changes((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), "v0.1.0")
    assert len(said.split()) > 10_000
    assert not hold._NAMED.findall(said)
    assert not re.findall(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+(?:[\w./-]+)?#\d+", said, re.I)


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def old(tmp_path, monkeypatch, capsys) -> Path:
    """A project at v0.52.0, updated to a commit whose CHANGELOG says what v0.53.0 changed."""
    for name in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{name}_NAME", "test")
        monkeypatch.setenv(f"GIT_{name}_EMAIL", "test@example.invalid")
    root = tmp_path / "old"
    answers = {"project_name": "Demo", "github_repo": "acme/demo", "owner_team": "acme/platform"}
    assert project.init(root, answers, str(ROOT), "v0.52.0") == 0
    capsys.readouterr()
    return root


SAID = "Before the next cycle is accepted"  # v0.53.0's Migration


def test_the_output_and_the_commit_say_the_same_and_that_open_sessions_end(old, capsys):
    assert project.update(old, "HEAD", session="s-1") == 0
    out, commit = capsys.readouterr().out, git(old, "log", "-1", "--format=%B")
    laid = project._answers(old)["_commit"]
    assert commit.splitlines()[0] == f"NapkinStack v0.52.0 -> {laid}"
    for text in (out, commit):
        assert SAID in text and "v0.53.0 — 2026-12-27" in text and "v0.52.0 — " not in text, text
        assert "CHANGELOG.md, every section above v0.52.0" in text, text
        assert re.search(r"each agent session already open", text, re.I), text
    assert git(old, "log", "-1", "--format=%(trailers:key=Agent-Session,valueonly)") == "s-1"
    assert out.index(SAID) < out.index("Branch nstack/update-HEAD") < out.index("After the merge: "), out


@pytest.mark.parametrize("fails", [OSError("no network"), RuntimeError("Copier changed"), ImportError("no Template")])
def test_a_reading_that_fails_never_stops_the_update(old, monkeypatch, capsys, fails):
    import copier._template

    read = copier._template.Template.local_abspath
    calls, kept = [], {}

    def abspath(self):  # one clone for each template, as Copier's cached property keeps it
        if calls:
            raise fails
        return kept.setdefault(id(self), None) or kept.update({id(self): read.func(self)}) or kept[id(self)]

    merge = project._merge
    monkeypatch.setattr(project, "_merge", lambda **update: (merge(**update), calls.append(1)))
    monkeypatch.setattr(project, "_carry", lambda *args: ([], []))
    monkeypatch.setattr(copier._template.Template, "local_abspath", property(abspath))
    assert project.update(old, "HEAD") == 0
    out = capsys.readouterr().out
    assert calls and SAID not in out and "CHANGELOG.md, every section above v0.52.0" in out, out
    assert "every section above v0.52.0" in git(old, "log", "-1", "--format=%B")


@pytest.mark.parametrize("stopped", ["conflict", "hook"])
def test_a_commit_finished_by_hand_carries_the_same_text(old, monkeypatch, capsys, stopped):
    if stopped == "conflict":
        monkeypatch.setattr(project, "_carry", lambda *args: ([], ["old/README.md -> README.md"]))
    else:
        monkeypatch.setattr(project, "_commit_update", lambda root, message: "the commit was refused")
    assert project.update(old, "HEAD", session="s-1") == 1
    out = capsys.readouterr().out
    assert out.index(SAID) < out.index("FAIL [update]"), out
    command = re.search(r"git add --all && git commit --file \S+", out)
    assert command, out
    subprocess.run(command[0].rstrip("."), shell=True, cwd=old, check=True, capture_output=True)
    commit = git(old, "log", "-1", "--format=%B")
    assert SAID in commit and commit.endswith("Agent-Session: s-1"), commit
    assert git(old, "status", "--porcelain") == ""
