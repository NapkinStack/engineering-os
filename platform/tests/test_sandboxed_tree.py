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


@pytest.fixture
def stub(monkeypatch):
    """A device where a file should be, as a sandbox mounts one (/dev/null): a test cannot make a device
    without the superuser, so a fifo stands for one here; the real sandbox's below mounts /dev/null itself."""
    monkeypatch.setattr(attest, "DEVICES", (*attest.DEVICES, __import__("stat").S_ISFIFO))
    return os.mkfifo


def test_a_clean_tree_this_session_writes_holds_nothing(tmp_path):
    assert attest.unwritable(_repo(tmp_path)) == []


def test_an_ignored_stub_is_named(tmp_path, stub):
    root = _repo(tmp_path)
    stub(root / ".mcp.json")
    assert attest.unwritable(root) == [".mcp.json"]


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFOs and Unix sockets are POSIX")
def test_a_fifo_or_a_socket_a_tool_left_is_no_sandbox_s(tmp_path, monkeypatch):
    import socket

    root = _repo(tmp_path)
    os.mkfifo(root / ".github/dev.fifo")
    # Bound by a relative path: a socket's path holds at most 104 to 108 bytes, and a long
    # TMPDIR (a sandbox's, a Mac's /var/folders/…) passes that limit.
    monkeypatch.chdir(root)
    try:
        sock = socket.socket(socket.AF_UNIX)
        sock.bind("dev.sock")
    except PermissionError:  # a sandbox's seccomp filter may refuse Unix sockets, or binding one
        pytest.skip("this environment forbids Unix sockets")
    with sock:
        assert attest.unwritable(root) == []


def test_a_submodule_is_not_asked(tmp_path):
    sub = tmp_path / "sub"
    git(tmp_path, "init", "-q", "-b", "main", str(sub))
    (sub / "f").write_text("f\n", encoding="utf-8")
    git(sub, "add", "f")
    git(sub, "commit", "-q", "-m", "sub")
    root = _repo(tmp_path)
    git(root, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub), "sub")
    git(root, "commit", "-q", "-m", "submodule")
    assert attest.unwritable(root) == []
    git(root, "worktree", "add", "-q", str(tmp_path / "wt"))  # there the submodule is an empty folder
    assert attest.unwritable(tmp_path / "wt") == []


@pytest.mark.skipif(not Path("/usr/bin/sleep").exists() or os.name != "posix", reason="no sleep to run")
def test_a_program_of_the_tree_that_runs_is_said_in_use(tmp_path):
    import shutil

    root = _repo(tmp_path)
    (root / "bin").mkdir()
    shutil.copy("/usr/bin/sleep", root / "bin/sleep")  # its own name: a multi-call coreutils picks by it
    git(root, "add", "bin/sleep")
    git(root, "commit", "-q", "-m", "tool")
    running = subprocess.Popen([str(root / "bin/sleep"), "30"])
    try:
        try:
            os.close(os.open(root / "bin/sleep", os.O_WRONLY | os.O_APPEND))
            pytest.skip("this kernel lets a running program be opened for writing")
        except OSError:
            pass  # the kernel says it is busy: nstack must say so too
        busy: list[str] = []
        found = attest.unwritable(root, busy=busy)
        said = attest.sandboxed(root, "update", "the update", "nstack update --ref v1")
        assert running.poll() is None, "the program still runs"
    finally:
        running.kill()
        running.wait()
    assert found == ["bin/sleep"] and busy == ["bin/sleep"], found
    assert "Action: close the program that uses bin/sleep — it holds it now — then run nstack update --ref v1" \
           " again" in said, said
    assert "outside the sandbox" not in said and "chmod" not in said, said


def test_a_file_another_program_locks_is_said_in_use(tmp_path, monkeypatch):
    """Windows: a file another program opened without sharing its writing (an editor, an indexer)."""
    root = _repo(tmp_path)
    real = os.open

    def locked(path, flags, *rest):
        if str(path).endswith("CODEOWNERS") and flags & os.O_WRONLY:
            error = PermissionError(13, "The process cannot access the file because it is being used by another process")
            error.winerror = 32
            raise error
        return real(path, flags, *rest)

    monkeypatch.setattr(attest.os, "open", locked)
    said = attest.sandboxed(root, "config", "the change of setting", "nstack config approval agent")
    assert ".github/CODEOWNERS" in said and "close the program that uses .github/CODEOWNERS" in said, said
    assert "outside the sandbox" not in said, said


def test_git_that_cannot_read_the_repository_is_said(tmp_path, capsys):
    root = tmp_path / "plain"
    root.mkdir()
    said = attest.sandboxed(root, "update", "the update", "nstack update --ref v1")
    assert said and said.startswith("FAIL [update] git cannot read this repository from this session:"), said
    assert "Nothing was changed" in said


@needs_bits
def test_a_tracked_file_closed_to_writing_is_named(tmp_path):
    root = _repo(tmp_path)
    (root / ".github/CODEOWNERS").chmod(0o444)
    assert attest.unwritable(root) == [".github/CODEOWNERS"]
    said = attest.sandboxed(root, "update", "the update", "nstack update --ref v1")
    assert "Action: chmod u+w .github/CODEOWNERS — its own mode closes it to writing — then run nstack update" \
           " --ref v1 again" in said, said
    assert "outside the sandbox" not in said, "chmod opens it, outside the sandbox or in"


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


def test_a_path_a_sparse_checkout_leaves_out_is_not_asked(tmp_path, stub):
    root = _repo(tmp_path)
    git(root, "update-index", "--skip-worktree", "README.md")
    (root / "README.md").unlink()
    stub(root / "README.md")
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
def sandboxed(tmp_path, made, stub):  # noqa: F811
    root = _project(tmp_path, made)
    stub(root / ".mcp.json")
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


# Landlock, as Codex and Gemini CLI use it on Linux: the kernel refuses at open, where the permission
# bits `access()` reads still say yes — what tells a probe from a reading of the bits.
LANDLOCKED = """
import ctypes, json, os, sys
libc = ctypes.CDLL(None, use_errno=True)
WRITES = (1 << 1) | (1 << 4) | (1 << 5) | (1 << 6) | (1 << 7) | (1 << 8) | (1 << 9) | (1 << 10) | (1 << 11) | (1 << 12)
attr = ctypes.c_uint64(WRITES)
ruleset = libc.syscall(444, ctypes.byref(attr), ctypes.c_size_t(8), 0)  # landlock_create_ruleset
class Beneath(ctypes.Structure):
    _pack_ = 1
    _layout_ = "ms"
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]
null = Beneath(1 << 1, os.open("/dev/null", os.O_PATH))  # git opens it for writing, as every sandbox allows
if ruleset < 0 or libc.syscall(445, ruleset, 1, ctypes.byref(null), 0) or libc.prctl(38, 1, 0, 0, 0) or libc.syscall(446, ruleset, 0):  # no_new_privs, restrict_self
    sys.exit(77)
from napkinstack import attest
root = sys.argv[1]
print(json.dumps([attest.unwritable(__import__("pathlib").Path(root)), os.access(root + "/README.md", os.W_OK)]))
"""


def _landlock() -> bool:
    import platform

    return (platform.system() == "Linux" and platform.machine() == "x86_64"
            and "landlock" in Path("/sys/kernel/security/lsm").read_text(encoding="utf-8")
            if Path("/sys/kernel/security/lsm").exists() else False)


@pytest.mark.skipif(not _landlock(), reason="no Landlock here")
def test_landlock_is_found_where_the_bits_say_yes(tmp_path):
    import json
    import sys

    root = _repo(tmp_path)
    run = subprocess.run([sys.executable, "-c", LANDLOCKED, str(root)], capture_output=True, text=True)
    if run.returncode == 77:
        pytest.skip("Landlock refused to start here")
    found, bits = json.loads(run.stdout)
    assert bits, "the bits say yes: only a probe sees Landlock"
    assert found[:2] == [".git", "."] and "README.md" in found and ".github" in found, found
