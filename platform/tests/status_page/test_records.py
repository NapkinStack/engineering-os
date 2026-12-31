"""The check records nstack keeps in git notes, made here with invented values."""

import json
import os
import subprocess
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path

import pytest

from napkinstack.status_page.model import Budget
from napkinstack.status_page.sources import records as records_module
from napkinstack.status_page.sources.records import read_records

NOTES = "refs/notes/nstack/checks"
FETCHED = "refs/notes/nstack-remote/checks"
BUDGET = {"lines": 41, "max_lines": 400, "files": 1, "max_files": 15}


def _git(root, *args, input_text=None):
    result = subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=Invented", "-c", "user.email=i@example.invalid", *args],
        capture_output=True,
        text=True,
        input=input_text,
        env=dict(os.environ),
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    return root


def _commit(root, message):
    _git(root, "commit", "-q", "--allow-empty", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _line(
    commit, minute=0, passed=True, check=(), budget=BUDGET, output="", **more
):
    record = {
        "record": "attested-checks/v1",
        "commit": commit,
        "at": f"2024-03-01T10:{minute:02}:00.000000+00:00",
        "base_commit": "b" * 40,
        "pull": {"number": 7, "branch": "invented"},
        "checks": [
            {"name": "PR scope and review budget", "passed": True, "steps": [{"output": output, "budget": budget}]},
            {
                "name": "Module checks",
                "passed": passed,
                "steps": [{"exit": 0 if passed else 1}],
                **dict(check),
            },
        ],
    }
    return json.dumps({**record, **more})


def _note(root, commit, *lines, ref=NOTES):
    _git(root, "notes", f"--ref={ref}", "add", "-f", "-F", "-", commit, input_text="\n".join(lines) + "\n")


def test_a_record_is_read_with_what_the_rules_need(tmp_path):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    _note(root, commit, _line(commit, passed=False))
    records = read_records(root)
    assert records.unread == ()
    [run] = records.runs
    assert (run.pull, run.commit, run.base) == (7, commit, "b" * 40)
    assert run.at == datetime(2024, 3, 1, 10, 0, tzinfo=UTC)
    assert (run.ran, run.passed) == (True, False)
    assert run.budget == Budget(lines=41, max_lines=400, files=1, max_files=15)
    assert records.parents[commit] == ()


def test_a_kept_or_waiting_check_did_not_run(tmp_path):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    _note(
        root,
        commit,
        _line(commit, 1, check={"kept_from": "2024-02-28T00:00:00+00:00"}),
        _line(commit, 2, check={"waiting": True}),
        _line(commit, 3, check={"steps": [{"kept_from": "2024-02-28T00:00:00+00:00"}]}),
    )
    assert [run.ran for run in read_records(root).runs] == [False, False, False]


def test_the_local_and_the_fetched_notes_are_read_once_each(tmp_path):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    _note(root, commit, _line(commit, 1))
    _note(root, commit, _line(commit, 1), _line(commit, 2), ref=FETCHED)
    assert [run.at.minute for run in read_records(root).runs] == [1, 2]


def test_a_voided_run_is_not_a_run(tmp_path):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    void = json.dumps(
        {"record": "attested-checks/v1", "commit": commit, "at": "2024-03-02T00:00:00+00:00",
         "void": "invented", "voids": ["2024-03-01T10:01:00.000000+00:00"]}
    )  # fmt: skip
    _note(root, commit, _line(commit, 1), _line(commit, 2), void)
    records = read_records(root)
    assert [run.at.minute for run in records.runs] == [2]
    assert records.unread == ()


def test_what_cannot_be_read_is_said_and_never_green(tmp_path):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    _note(
        root,
        commit,
        "not json",
        _line(commit, 1, record="attested-checks/v9"),
        _line(commit, 2, at="yesterday"),
        _line(commit, 3, checks="broken", pull="broken"),
    )
    records = read_records(root)
    [run] = records.runs
    assert (run.pull, run.ran, run.passed, run.budget) == (None, None, None, None)
    assert [item.reason for item in records.unread] == [
        "1 record of another version than attested-checks/v1, not read",
        "3 records not wholly read",
    ]


@pytest.mark.parametrize(
    "budget",
    [None, "41/400", {}, {**BUDGET, "lines": "41"}, {**BUDGET, "files": True}, {**BUDGET, "max_files": None}, {**BUDGET, "lines": -1}],
)
def test_a_budget_of_another_shape_is_not_read(tmp_path, budget):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    _note(root, commit, _line(commit, budget=budget))
    assert read_records(root).runs[0].budget is None


def test_the_size_is_never_read_out_of_a_sentence(tmp_path):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    _note(root, commit, _line(commit, budget=None, output="Review budget : 41/400 lines, 1/15 files\n"))
    assert read_records(root).runs[0].budget is None


def test_the_parents_of_the_recorded_commits_are_read(tmp_path):
    root = _repo(tmp_path)
    first = _commit(root, "one")
    second = _commit(root, "two")
    gone = "c" * 40
    _note(root, second, _line(second, base_commit=gone))
    records = read_records(root)
    assert records.parents[second] == (first,)
    assert gone not in records.parents


@pytest.mark.parametrize("base", ["--not", "--bogus", "--all", "-", "^HEAD", "main", "B" * 40, "\ud800", 7])
def test_a_base_that_is_no_commit_id_never_reaches_git(tmp_path, base):
    root = _repo(tmp_path)
    first = _commit(root, "one")
    second = _commit(root, "two")
    _note(root, second, _line(second, base_commit=base))
    records = read_records(root)
    assert [run.base for run in records.runs] == [None]
    assert records.parents == {first: (), second: (first,)}
    assert [item.reason for item in records.unread] == ["1 record not wholly read"]


def test_a_void_s_names_that_are_not_text_name_nothing(tmp_path):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    head = f'{{"record": "attested-checks/v1", "commit": "{commit}", "at": "2024-03-02T00:00:00+00:00"'
    _note(root, commit, _line(commit), f'{head}, "void": "invented", "voids": [{"[" * 60_000}{"]" * 60_000}]}}')
    assert len(read_records(root).runs) == 1


def test_no_notes_is_unread_not_empty(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "one")
    records = read_records(root)
    assert records.runs is None
    assert [item.reason for item in records.unread] == ["no check records in this clone"]


def test_not_a_repository(tmp_path):
    records = read_records(tmp_path)
    assert records.runs is None
    assert len(records.unread) == 1


def test_reading_writes_nothing(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    _note(root, commit, _line(commit))
    before = _git(root, "for-each-ref"), _git(root, "count-objects", "-v")
    read_records(root)
    assert (_git(root, "for-each-ref"), _git(root, "count-objects", "-v")) == before


def test_git_timing_out_is_unread(tmp_path, monkeypatch):
    def late(*args, **kwargs):
        raise subprocess.TimeoutExpired("git", 30)

    monkeypatch.setattr(records_module, "_run", late)
    assert read_records(tmp_path).runs is None


def test_a_line_separator_inside_an_output_does_not_cut_its_record(tmp_path):
    root = _repo(tmp_path)
    commit = _commit(root, "one")
    record = json.loads(_line(commit, output="one\u2028two\x85Review budget"))
    _note(root, commit, json.dumps(record, ensure_ascii=False))
    records = read_records(root)
    assert (len(records.runs), records.unread) == (1, ())


def test_the_notes_are_never_all_in_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(records_module, "_AT_ONCE", 2)
    root = _repo(tmp_path)
    size = 500_000
    for no in range(12):
        commit = _commit(root, f"commit {no}")
        _note(root, commit, _line(commit, minute=no, output="x" * size))
    tracemalloc.start()
    try:
        records = read_records(root)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert [run.at.minute for run in records.runs] == list(range(12))
    assert peak < 12 * size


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
    found = read_records(clone)
    assert [item.reason for item in found.unread] == ["1 record not wholly read"]
    assert run(clone, *missing) == before
