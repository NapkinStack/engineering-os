"""D306 (#572): `nstack update` run in an agent's sandbox broke the tree at `git add` — an empty stub
mounted over `.mcp.json`, the framework's own files closed to writing, Copier merging around them. Any
agent tool's sandbox is meant: the commands that rewrite the tree and commit it ask what this session
can write before they change anything, by trying it as the sandbox decides it, never by the permission
bits alone. Run by platform/tests/run.sh."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from test_config import made  # noqa: F401 — the project source fixture
from test_config import _project

from napkinstack import attest, config, project

ROOT = Path(__file__).resolve().parents[2]
IDENTITY = {"GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
ROOTED = os.geteuid() == 0 if hasattr(os, "geteuid") else False
needs_bits = pytest.mark.skipif(ROOTED, reason="the superuser writes a file closed to writing")


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for name, value in IDENTITY.items():
        monkeypatch.setenv(name, value)


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / ".claude/skills/x").mkdir(parents=True)
    (root / ".agents/skills/x").mkdir(parents=True)
    (root / ".github").mkdir()
    for name in ("README.md", ".gitignore", ".github/CODEOWNERS", ".claude/skills/x/SKILL.md",
                 ".agents/skills/x/SKILL.md"):
        (root / name).write_text("text\n", encoding="utf-8")
    (root / ".gitignore").write_text(".mcp.json\n", encoding="utf-8")
    git(tmp_path, "init", "-q", "-b", "main", str(root))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "first")
    return root


def _stub(path: Path) -> None:
    """A device-like entry where a file should be, as a sandbox mounts one: a fifo, which is no file."""
    os.mkfifo(path)


def test_a_clean_tree_this_session_writes_holds_nothing(tmp_path):
    assert attest.unwritable(_repo(tmp_path)) == []


def test_an_ignored_stub_is_named(tmp_path):
    root = _repo(tmp_path)
    _stub(root / ".mcp.json")
    assert attest.unwritable(root) == [".mcp.json"]


@needs_bits
def test_a_tracked_file_closed_to_writing_is_named(tmp_path):
    root = _repo(tmp_path)
    (root / ".github/CODEOWNERS").chmod(0o444)
    assert attest.unwritable(root) == [".github/CODEOWNERS"]


@needs_bits
def test_a_folder_closed_to_writing_is_named_for_its_files(tmp_path):
    root = _repo(tmp_path)
    (root / ".github/ISSUE_TEMPLATE").mkdir()
    (root / ".github/ISSUE_TEMPLATE/bug.yml").write_text("text\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "more")
    for name in (".github/CODEOWNERS", ".github/ISSUE_TEMPLATE/bug.yml"):
        (root / name).chmod(0o444)
    for folder in (".github/ISSUE_TEMPLATE", ".github"):
        (root / folder).chmod(0o555)
    try:
        assert attest.unwritable(root) == [".github"]
    finally:
        for folder in (".github", ".github/ISSUE_TEMPLATE"):
            (root / folder).chmod(0o755)


@needs_bits
def test_git_s_folder_closed_to_writing_is_named_first(tmp_path):
    root = _repo(tmp_path)
    (root / ".github/CODEOWNERS").chmod(0o444)
    (root / ".git").chmod(0o555)
    try:
        assert attest.unwritable(root)[:2] == [".git", ".github/CODEOWNERS"]
    finally:
        (root / ".git").chmod(0o755)


@needs_bits
def test_the_skills_folders_are_left_to_nstack_skills(tmp_path):
    """Every agent tool's skills folder: `nstack skills` says when it cannot write one (D261)."""
    root = _repo(tmp_path)
    for name in (".claude/skills/x/SKILL.md", ".agents/skills/x/SKILL.md"):
        (root / name).chmod(0o444)
    assert attest.unwritable(root) == []


def test_a_path_a_sparse_checkout_leaves_out_is_not_asked(tmp_path):
    root = _repo(tmp_path)
    git(root, "update-index", "--skip-worktree", "README.md")
    (root / "README.md").unlink()
    _stub(root / "README.md")
    assert attest.unwritable(root) == []


def test_a_probe_changes_nothing(tmp_path):
    root = _repo(tmp_path)
    before = {name: os.stat(root / name).st_mtime_ns for name in ("README.md", ".github/CODEOWNERS")}
    attest.unwritable(root)
    assert {name: os.stat(root / name).st_mtime_ns for name in before} == before
    assert git(root, "status", "--porcelain", "--ignored") == ""


# --- the three commands refuse before anything changes ---

def _state(root: Path) -> tuple[str, str, str]:
    return (git(root, "rev-parse", "HEAD"), git(root, "branch", "--show-current"),
            git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads/nstack/"))


@pytest.fixture
def sandboxed(tmp_path, made):  # noqa: F811
    root = _project(tmp_path, made)
    _stub(root / ".mcp.json")
    return root


def _refused(root: Path, run, capsys, command: str, literal: str) -> None:
    before = _state(root)
    capsys.readouterr()
    assert run() == 1
    out = capsys.readouterr().out
    assert f"FAIL [{command}] this session cannot write what" in out and ".mcp.json" in out, out
    assert "Nothing was changed" in out and f"the person runs {literal} in a terminal of their own" in out, out
    assert "git stash" not in out, "the sandbox is named, not a stash"
    assert _state(root) == before and not git(root, "status", "--porcelain"), "nothing changed"


def test_update_refuses_in_a_sandbox(sandboxed, capsys):
    _refused(sandboxed, lambda: project.update(sandboxed, "v0.0.0-next"), capsys, "update",
             "nstack update --ref v0.0.0-next")


def test_a_change_of_forge_refuses_in_a_sandbox(sandboxed, capsys):
    _refused(sandboxed, lambda: project.change_forge(sandboxed, "gitlab", repository="acme/demo"), capsys,
             "update", "nstack update --forge gitlab --repository acme/demo")


def test_a_change_of_setting_refuses_in_a_sandbox(sandboxed, capsys):
    _refused(sandboxed, lambda: config.run(sandboxed, "approval", "agent"), capsys, "config",
             "nstack config approval agent")


@needs_bits
def test_a_framework_file_closed_to_writing_refuses_the_update(tmp_path, made, capsys):  # noqa: F811
    root = _project(tmp_path, made)
    (root / ".pre-commit-config.yaml").chmod(0o444)
    before = _state(root)
    capsys.readouterr()
    assert project.update(root, "v0.0.0-next") == 1
    out = capsys.readouterr().out
    assert ".pre-commit-config.yaml" in out and "files closed to writing" in out, out
    assert _state(root) == before


# --- a merge stopped midway leaves the project at its commit ---

@pytest.mark.parametrize("run", [lambda root: project.update(root, "v0.0.0-next"),
                                 lambda root: project.change_forge(root, "gitlab", repository="acme/demo")],
                         ids=["update", "forge"])
def test_a_merge_stopped_midway_is_undone(tmp_path, made, monkeypatch, capsys, run):  # noqa: F811
    root = _project(tmp_path, made)
    before = _state(root)

    def stopped(**_):
        (root / "README.md").write_text("half written\n", encoding="utf-8")
        (root / "new-file").write_text("half written\n", encoding="utf-8")
        raise OSError(30, "Read-only file system", str(root / ".pre-commit-config.yaml"))

    monkeypatch.setattr(project, "_merge", stopped)
    assert run(root) == 1
    assert "Read-only file system" in capsys.readouterr().out
    assert _state(root) == before and not git(root, "status", "--porcelain"), "back at its commit"


def _bwrap() -> bool:
    import shutil

    return bool(shutil.which("bwrap")) and subprocess.run(["bwrap", "--dev-bind", "/", "/", "true"],
                                                          capture_output=True).returncode == 0


@pytest.mark.skipif(not _bwrap(), reason="no bubblewrap, or no user namespaces here")
@pytest.mark.parametrize("binds", [
    lambda root: ["--bind", "/dev/null", str(root / ".mcp.json"), "--ro-bind", str(root / ".github"), str(root / ".github")],
    lambda root: ["--ro-bind", str(root / ".git"), str(root / ".git")],
], ids=["stub and protected folder", "git's folder read-only"])
def test_a_real_sandbox_refuses_the_update_and_changes_nothing(tmp_path, made, binds):  # noqa: F811
    """The sandbox itself, as agent tools build theirs on Linux: bind mounts, read-only."""
    import sys

    root = _project(tmp_path, made)
    (root / ".mcp.json").touch()  # ignored by the skeleton: where a sandbox mounts its stub
    before = _state(root)
    nstack = Path(sys.executable).with_name("nstack")
    run = subprocess.run(["bwrap", "--dev-bind", "/", "/", *binds(root), str(nstack), "update", "--ref", "v0.0.0-next"],
                         cwd=root, capture_output=True, text=True)
    assert run.returncode == 1 and "this session cannot write what the update rewrites" in run.stdout, run.stdout + run.stderr
    assert _state(root) == before and not git(root, "status", "--porcelain")
