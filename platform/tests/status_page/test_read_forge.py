import json
import subprocess
from datetime import date

import pytest

import napkinstack.status_page.sources.forge as forge_module
from napkinstack.status_page.sources.deliverable_lines import named_deliverables
from napkinstack.status_page.sources.forge import Issue, read_forge

FAKE = r"""#!/usr/bin/env python3
import json
import sys
import time
from pathlib import Path

base = Path(__file__).parent
with (base / "calls.jsonl").open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\n")
scenario = json.loads((base / "scenario.json").read_text(encoding="utf-8"))
args = sys.argv[1:]
kind = "issues"
if args[:2] == ["pr", "list"]:
    kind = "merged" if "--state" in args and args[args.index("--state") + 1] == "merged" else "open"
entry = scenario.get(kind, {})
if entry.get("sleep"):
    time.sleep(entry["sleep"])
if entry.get("exit"):
    print("token-12345 leaked", file=sys.stderr)
    sys.exit(entry["exit"])
sys.stdout.write(entry.get("output", "[]"))
"""


def _pr(number, **overrides):
    data = {
        "number": number,
        "author": {"login": "ada"},
        "isDraft": False,
        "body": "Deliverable: D1\n",
        "createdAt": "2024-02-01T12:00:00+00:00",
        "mergedAt": None,
    }
    data.update(overrides)
    return data


def _forge(tmp_path, scenario=None):
    root = tmp_path / "forge"
    root.mkdir()
    script = root / "fake-gh"
    script.write_text(FAKE, encoding="utf-8")
    script.chmod(0o755)
    (root / "scenario.json").write_text(json.dumps(scenario or {}), encoding="utf-8")
    return root, script


def _read(tmp_path, scenario=None, since=date(2024, 1, 1)):
    root, script = _forge(tmp_path, scenario)
    return read_forge(root, since, command=str(script)), root, script


def _calls(root):
    path = root / "calls.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_named_deliverables_dedup_uppercase_in_order():
    assert named_deliverables("Deliverable: d2\nDeliverable: D1\nDeliverable: D2\n") == ("D2", "D1")
    assert named_deliverables("No deliverable here.\n") == ()
    assert named_deliverables("Deliverable: D0\nDeliverable: DX\n") == ()


def test_happy_path_parses_sorts_and_keeps_draft(tmp_path):
    scenario = {
        "open": {
            "output": json.dumps(
                [
                    _pr(
                        12,
                        isDraft=True,
                        body="Deliverable: d1\nDeliverable: D2\nDeliverable: D1\n",
                        author={"login": "app/botty", "is_bot": True},
                    ),
                    _pr(3, author=None),
                ]
            )
        },
        "merged": {
            "output": json.dumps(
                [
                    _pr(9, mergedAt="2024-03-01T10:00:00+02:00"),
                    _pr(
                        4,
                        author={"login": ""},
                        createdAt="2024-01-10T09:00:00Z",
                        mergedAt="2024-02-01T09:00:00Z",
                    ),
                ]
            )
        },
        "issues": {
            "output": json.dumps(
                [
                    {"number": 8, "body": "Text\n<!-- nstack:deliverable D12 -->\n"},
                    {"number": 2, "body": "No marker here."},
                    {"number": 5, "body": "<!-- nstack:deliverable D3 -->"},
                ]
            )
        },
    }
    result, _, _ = _read(tmp_path, scenario)
    assert result.unread == ()
    assert [item.number for item in result.open] == [3, 12]
    assert result.open[0].author is None
    assert result.open[1].author == "botty[bot]"
    assert result.open[1].draft is True
    assert result.open[1].deliverables == ("D1", "D2")
    assert result.open[1].opened_at.tzinfo is not None
    assert result.open[1].merged_at is None
    assert [item.number for item in result.merged] == [4, 9]
    assert result.merged[0].author is None
    assert result.merged[0].merged_at is not None
    assert result.issues == (Issue(5, "D3"), Issue(8, "D12"))


def test_author_uses_login_only(tmp_path):
    scenario = {
        "open": {
            "output": json.dumps(
                [
                    _pr(12, author={"login": "app/dependabot", "is_bot": True}),
                    _pr(3, author={"login": "ada"}),
                    _pr(5, author={"login": ""}),
                ]
            )
        },
    }
    result, _, _ = _read(tmp_path, scenario)
    assert result.unread == ()
    assert [item.author for item in result.open] == ["ada", None, "dependabot[bot]"]


def test_calls_use_limit_search_and_fields(tmp_path):
    result, root, _ = _read(tmp_path, {}, since=date(2024, 5, 6))
    assert result == forge_module.Forge(open=(), merged=(), issues=(), unread=())
    calls = _calls(root)
    assert len(calls) == 3
    assert all("--limit" in call and "1000" in call for call in calls)
    assert calls[0][:3] == ["pr", "list", "--state"] and "open" in calls[0]
    assert calls[1][:3] == ["pr", "list", "--state"] and "merged" in calls[1]
    assert "merged:>=2024-05-06" in calls[1]
    assert "number,author,isDraft,body,createdAt,mergedAt" in calls[1]
    assert calls[2][:3] == ["issue", "list", "--state"] and "all" in calls[2]
    assert "deliverable" in calls[2] and "number,body" in calls[2]


def test_missing_command_marks_all_unread(tmp_path):
    root = tmp_path / "forge"
    root.mkdir()
    result = read_forge(root, date(2024, 1, 1), command=str(root / "no-such-command"))
    assert result.open is None and result.merged is None and result.issues is None
    assert [item.what for item in result.unread] == ["open pull requests", "merged pull requests", "issues"]
    assert all(str(root) not in item.reason for item in result.unread)


def test_nonzero_exit_fails_one_part_only(tmp_path):
    scenario = {"open": {"exit": 3}, "merged": {"output": json.dumps([_pr(1)])}}
    result, _, script = _read(tmp_path, scenario)
    assert result.open is None
    assert result.merged[0].number == 1
    assert result.issues == ()
    assert len(result.unread) == 1 and result.unread[0].what == "open pull requests"
    assert "token-12345" not in result.unread[0].reason
    assert str(script) not in result.unread[0].reason


@pytest.mark.parametrize("bad", ["{not json", "{}", "42", json.dumps([42])])
def test_unreadable_or_shaped_response(tmp_path, bad):
    result, _, _ = _read(tmp_path, {"issues": {"output": bad}})
    assert result.issues is None
    assert result.open == () and result.merged == ()
    assert len(result.unread) == 1 and result.unread[0].what == "issues"


def test_at_least_1000_results_is_unread(tmp_path):
    result, _, _ = _read(tmp_path, {"open": {"output": json.dumps([_pr(1)] * 1000)}})
    assert result.open is None
    assert len(result.unread) == 1
    assert "1000" in result.unread[0].reason


@pytest.mark.parametrize(
    "change",
    [
        lambda data: data.update(number=True),
        lambda data: data.update(number=0),
        lambda data: data.pop("createdAt"),
        lambda data: data.update(createdAt="2024-02-01T12:00:00"),
        lambda data: data.update(createdAt="not a date"),
        lambda data: data.update(isDraft="yes"),
        lambda data: data.update(body=42),
        lambda data: data.update(mergedAt="2024-02-01T12:00:00"),
        lambda data: data.update(author="ada"),
        lambda data: data.update(author={"login": 42}),
        lambda data: data.pop("author"),
    ],
)
def test_bad_pull_request_field(tmp_path, change):
    data = _pr(7)
    change(data)
    result, _, _ = _read(tmp_path, {"open": {"output": json.dumps([data])}})
    assert result.open is None
    assert len(result.unread) == 1 and result.unread[0].what == "open pull requests"


def test_bad_issue_field(tmp_path):
    result, _, _ = _read(
        tmp_path,
        {"issues": {"output": json.dumps([{"number": "3", "body": "<!-- nstack:deliverable D1 -->"}])}},
    )
    assert result.issues is None
    assert len(result.unread) == 1 and result.unread[0].what == "issues"


def test_timeout_marks_all_unread(monkeypatch, tmp_path):
    def _raise(*args, **kwargs):
        raise subprocess.TimeoutExpired("gh", 30)

    monkeypatch.setattr(forge_module.subprocess, "run", _raise)
    root = tmp_path / "forge"
    root.mkdir()
    result = read_forge(root, date(2024, 1, 1))
    assert result.open is None and result.merged is None and result.issues is None
    assert all("timed out" in item.reason for item in result.unread)
