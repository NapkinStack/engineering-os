"""What cannot be read is said so: transcript folders, git that fails, a clone with parts missing."""

import json
import subprocess
import sys
from datetime import UTC, date
from pathlib import Path

import pytest

from status_page.sources import git, records, sessions

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="no such permissions or links there")


def _loop(path: Path) -> None:
    """A link to itself: listed, but what it is cannot be asked."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(path)


def _closed(path: Path) -> None:
    path.parent.mkdir(parents=True)
    path.touch(mode=0o000)


@pytest.mark.parametrize(
    ("make", "at"),
    [(_loop, "project"), (_loop, "project/s1.jsonl"), (_closed, "project/s1.jsonl")],
    ids=["project folder", "transcript link", "transcript file"],
)
def test_a_transcript_out_of_reach_is_unread_not_missing(tmp_path: Path, make, at: str) -> None:
    make(tmp_path / at)
    found = sessions.read_sessions(["s1"], [tmp_path])
    assert (found.found, found.missing) == ((), ())
    assert [item.reason for item in found.unread] == ["session transcript unreadable"]


def test_without_a_home_folder_there_is_no_transcript_folder(monkeypatch) -> None:
    def homeless() -> Path:
        raise RuntimeError("no home")

    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", homeless)
    assert sessions.default_roots() == ()


@pytest.mark.parametrize("fails", ["times out", "exits with an error"])
def test_a_log_that_fails_leaves_the_trailers_unread(tmp_path: Path, monkeypatch, fails: str) -> None:
    def run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
        if args[0] == "log" and fails == "times out":
            raise subprocess.TimeoutExpired("git", 30)
        return subprocess.CompletedProcess(args, int(args[0] == "log"), "a" * 40, "")

    monkeypatch.setattr(git, "_run", run)
    named, problem = git.read_trailers(tmp_path, date(2026, 1, 6), UTC)
    assert (named, problem.reason) == ({}, "commit trailers not read")


def test_without_a_commit_there_is_nothing_to_say(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert git.read_trailers(tmp_path, date(2026, 1, 6), UTC) == ({}, None)


def test_a_partial_clone_says_a_record_is_not_here_and_does_not_fetch_it(tmp_path: Path) -> None:
    def run(where: Path, *args: str) -> str:
        who = ("-c", "user.name=Invented", "-c", "user.email=invented@example.invalid")
        done = subprocess.run(["git", "-C", str(where), *who, *args], check=True, capture_output=True)
        return done.stdout.decode().strip()

    origin, clone = tmp_path / "origin", tmp_path / "clone"
    subprocess.run(["git", "init", "-q", str(origin)], check=True)
    run(origin, "config", "uploadpack.allowFilter", "true")
    run(origin, "commit", "-q", "--allow-empty", "-m", "one")
    record = json.dumps({"record": "attested-checks/v1"})
    run(origin, "notes", "--ref=nstack/checks", "add", "-m", record, "HEAD")
    run(tmp_path, "clone", "-q", "--filter=blob:none", origin.as_uri(), str(clone))
    run(clone, "fetch", "-q", "--filter=blob:none", "origin", "refs/notes/*:refs/notes/*")
    missing = ("rev-list", "--objects", "--all", "--missing=print")
    before = run(clone, *missing)
    assert "?" in before, "the note itself was left behind"
    found = records.read_records(clone)
    assert [item.reason for item in found.unread] == ["1 record not wholly read"]
    assert run(clone, *missing) == before


def test_a_git_command_that_fails_leaves_the_records_unread(tmp_path: Path, monkeypatch) -> None:
    def broken(*args: object) -> None:
        raise subprocess.CalledProcessError(128, "git")

    monkeypatch.setattr(records, "_notes", lambda root: {("blob", "commit")})
    monkeypatch.setattr(records, "_fed", broken)
    found = records.read_records(tmp_path)
    assert (found.runs, [item.reason for item in found.unread]) == (None, ["git failed"])
