"""D153: an update says what holds its working tree, and starts from wherever the default branch's
tip is checked out (#261). The third project's checkout held one untracked file its decider keeps
there: the update said "Working tree modified", named nothing, and its action, `git stash`, leaves
an untracked file in place. The clean way round, a worktree detached at the default branch's tip,
was refused as "a detached HEAD". And Copier's "Make sure Git >= 2.24" read as a broken
workstation on git 2.56.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from napkinstack import project

ROOT = Path(__file__).resolve().parents[2]
IDENTITY = {"GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for name, value in IDENTITY.items():
        monkeypatch.setenv(name, value)


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def old(tmp_path) -> Path:
    destination = tmp_path / "old"
    answers = {"project_name": "Demo", "github_repo": "acme/demo", "owner_team": "acme/platform"}
    assert project.init(destination, answers, str(ROOT), "v0.15.1") == 0
    return destination


def branches(root: Path) -> list[str]:
    return git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads/nstack/").split()


def test_an_untracked_file_is_named_and_given_an_action_that_moves_it(old, capsys):
    (old / "chosen").write_text("the decider's\n", encoding="utf-8")
    capsys.readouterr()
    assert project.update(old, "HEAD") == 1
    out = capsys.readouterr().out
    assert "untracked" in out and "chosen" in out and "git stash -u" in out, out
    assert "git worktree add --detach" in out, out
    assert (old / "chosen").is_file() and branches(old) == []


def test_a_modified_file_is_named(old, capsys):
    with (old / "README.md").open("a", encoding="utf-8") as readme:
        readme.write("local change\n")
    capsys.readouterr()
    assert project.update(old, "HEAD") == 1
    out = capsys.readouterr().out
    assert "FAIL [update] Working tree modified" in out and "README.md" in out, out
    assert branches(old) == []


def test_a_worktree_detached_at_the_default_branch_s_tip_is_updated(old, tmp_path, capsys):
    (old / "chosen").write_text("the decider's\n", encoding="utf-8")
    clean = tmp_path / "clean"
    git(old, "worktree", "add", "--detach", str(clean), "main")
    capsys.readouterr()
    assert project.update(clean, "HEAD") == 0, capsys.readouterr().out
    assert git(clean, "branch", "--show-current") == "nstack/update-HEAD"


def test_an_update_names_what_is_left_to_people_once_merged(old, capsys):
    """D307 (#574): each workstation's engine, and the settings a version adds, said by the command that
    makes them due."""
    capsys.readouterr()
    assert project.update(old, "HEAD") == 0
    out = capsys.readouterr().out
    after = out.split("After the merge: ", 1)[1]
    assert after.startswith("on each other workstation, bash .nstack/install-engine.sh"), out
    # D427: this workstation's comes first — attest would record the engine before, and pre-push refuse it
    first = out.index("Before nstack attest or the push, on this workstation: bash .nstack/install-engine.sh")
    laid = str(project._answers(old).get("_commit"))
    assert f"install-engine.sh — the engine at {laid}, unless" in out[first:], out
    assert first < out.index("Next step: ") < out.index("After the merge: "), out
    assert "nstack settings --apply makes it, under your own credential" in after, out


def test_an_update_stopped_on_a_conflict_names_the_same_steps(old, monkeypatch, capsys):
    """The update is made once the person resolves it: the steps are due all the same."""
    monkeypatch.setattr(project, "_carry", lambda root, base, previous: ([], ["old/README.md -> README.md"]))
    capsys.readouterr()
    assert project.update(old, "HEAD") == 1
    out = capsys.readouterr().out
    assert "conflicts with the project's adaptations" in out and "After the merge: on each other workstation" in out, out
    # D427: the new engine comes once the files are resolved, its script among them, and before the command that needs it
    laid = project._answers(old).get("_commit")
    out = out[out.index("FAIL [update]"):]  # what the versions crossed changed is quoted before (D461)
    order = ["keep the right version between", f"bash .nstack/install-engine.sh — the engine at {laid}, which", "nstack skills", "git commit"]
    assert [out.index(step) for step in order] == sorted(out.index(step) for step in order), out


def test_an_update_whose_commit_is_refused_names_the_same_steps(old, monkeypatch, capsys):
    """D427: the person commits by hand, then pushes: the engine is due before that push too."""
    monkeypatch.setattr(project, "_commit_update", lambda root, message: "the commit was refused")
    capsys.readouterr()
    assert project.update(old, "HEAD") == 1
    out = capsys.readouterr().out
    assert "the commit was refused" in out, out
    assert f"install-engine.sh — the engine at {project._answers(old).get('_commit')}, unless" in out, out
    assert out.index("git commit") < out.index("Before nstack attest or the push") < out.index("After the merge: "), out


def test_what_is_left_after_the_merge_follows_the_forge(old, monkeypatch):
    for forge, settings in (("github", True), ("gitlab", False), ("none", False)):
        monkeypatch.setattr(project, "forge", lambda root, forge=forge: forge)
        said = project.after_merge(old, "v9.9.9")
        assert "bash .nstack/install-engine.sh — the engine at v9.9.9" in said, said
        assert ("nstack settings" in said) is settings, (forge, said)


def test_a_detached_head_elsewhere_is_still_refused(old, tmp_path, capsys):
    git(old, "commit", "-q", "--allow-empty", "-m", "a second commit")
    elsewhere = tmp_path / "elsewhere"
    git(old, "worktree", "add", "--detach", str(elsewhere), "main~1")
    git(elsewhere, "commit", "-q", "--allow-empty", "-m", "a commit of its own")
    capsys.readouterr()
    assert project.update(elsewhere, "HEAD") == 1
    said = capsys.readouterr().out
    assert "a detached HEAD is checked out, not main" in said
    # D313: the way back from a worktree, and that the update makes its own branch
    assert "git switch --detach main" in said and "nstack update makes its own branch: make none before" in said


def test_an_ignore_line_a_decision_removed_never_comes_back_unasked(tmp_path, capsys):
    """D357: a decision record shares `.mcp.json` and removes its `.gitignore` line (04-ai-context §3).
    From v0.38.0 the framework rewrote the comment above that line: the update stops on a conflict
    whose *before updating* side, the one to keep, holds no such line. It is never put back unasked."""
    root = tmp_path / "shared"
    answers = {"project_name": "Demo", "github_repo": "acme/demo", "owner_team": "acme/platform"}
    assert project.init(root, answers, str(ROOT), "v0.38.0") == 0
    ignore = root / ".gitignore"
    ignore.write_text(ignore.read_text(encoding="utf-8").replace(".mcp.json\n", ""), encoding="utf-8")
    git(root, "commit", "-q", "-am", "DR-0001: the project shares its MCP configuration")
    capsys.readouterr()
    code = project.update(root, "HEAD")
    said = capsys.readouterr().out
    text = ignore.read_text(encoding="utf-8")
    if code == 0:
        assert ".mcp.json" not in text.splitlines(), text
        return
    assert "conflicts with the project's adaptations" in said and ".gitignore" in said, said
    # the project's side ends at the base section (merge.conflictStyle diff3, zdiff3) or at the separator
    before = re.split(r"^(?:\|{7}|={7})[^\n]*\n", text.split("<<<<<<< before updating\n", 1)[1], maxsplit=1,
                      flags=re.M)[0]
    outside = text.split("<<<<<<< before updating\n", 1)[0] + text.split(">>>>>>> after updating\n", 1)[1]
    assert ".mcp.json" not in before.splitlines() and ".mcp.json" not in outside.splitlines(), text


def test_the_skeleton_ignores_mcp_json_once_by_its_plain_name():
    """What keeps the line from coming back without a conflict: the framework never moves it nor adds a
    variant (`/.mcp.json`, `.mcp*.json`), which a project's removal would not cover."""
    lines = (ROOT / "skeleton/.gitignore").read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if "mcp" in line.lower() and not line.startswith("#")] == [".mcp.json"]


def test_copier_s_old_git_warning_is_not_shown(old, capfd):
    capfd.readouterr()
    project.update(old, "HEAD")
    seen = capfd.readouterr()
    assert "Make sure Git >= 2.24" not in seen.out + seen.err


# --- D201: an update to a version the registry does not list yet says the CI will fail ---
# On the third project, 2026-11-03, an update pull request to v0.24.0 was opened from an engine run
# from its sources, before the release was approved: its CI said only uv's "No solution found".

def _registry(tmp_path, monkeypatch, *versions: str, page: tuple[str, ...] | None = None) -> None:
    """The registry's release pages, one per version, and its project page — which PyPI's CDN serves up
    to 15 minutes old (D334): `page` lists what that copy still says."""
    root = tmp_path / "registry" / "pypi" / "napkinstack"
    for version in versions:
        (root / version).mkdir(parents=True)
        (root / version / "json").write_text(json.dumps({"info": {"version": version}}), encoding="utf-8")
    shown = page or versions
    (root / "json").write_text(json.dumps({"info": {"version": shown[-1]},
                                           "releases": {version: [] for version in shown}}), encoding="utf-8")
    monkeypatch.setenv("NSTACK_REGISTRY_URL", (tmp_path / "registry").as_uri())


@pytest.mark.parametrize("listed, page, said", [(("0.15.1",), None, True), (("0.15.1", "0.16.0"), None, False),
                                                (("0.15.1", "0.16.0"), ("0.15.1",), False), (None, None, False)],
                         ids=["not listed: said", "listed: silent", "project page still cached: silent",
                              "no answer: silent"])
def test_an_update_to_a_version_the_registry_does_not_list_says_the_ci_will_fail(old, tmp_path, monkeypatch, capsys,
                                                                                 listed, page, said):
    if listed:
        _registry(tmp_path, monkeypatch, *listed, page=page)
    capsys.readouterr()
    assert project.update(old, "v0.16.0") == 0
    out = capsys.readouterr().out
    note = "v0.16.0 is not on PyPI yet: this project's CI installs its engine from there"
    assert (note in out) is said, out
    if said:
        assert "napkinstack/0.16.0/" in out and "Action:" in out, out
