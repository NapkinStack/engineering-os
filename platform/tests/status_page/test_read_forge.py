"""The forge's part of the page, over the engine's own access: a forge answering on this machine."""

import http.server
import json
import subprocess
import threading
import time
import urllib.parse
from datetime import date

import pytest

from napkinstack import settings
from napkinstack.status_page.sources.forge import ISSUES, MERGED, OPEN, Issue, read_forge, read_merged

SINCE = date(2024, 1, 1)


class _Forge(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = urllib.parse.urlsplit(self.path)
        asked = dict(urllib.parse.parse_qsl(path.query))
        self.server.calls.append((path.path, asked, self.headers["Authorization"]))
        kind = "issues" if path.path.endswith("/issues") else {"open": "open", "closed": "merged"}[asked["state"]]
        answer = self.server.said.get(kind, [])
        page, size = int(asked["page"]), int(asked["per_page"])
        body = answer if isinstance(answer, bytes) else json.dumps(answer[(page - 1) * size : page * size]).encode()
        self.send_response(self.server.status.get(kind, 200))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def forge(monkeypatch):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Forge)
    server.calls, server.said, server.status = [], {}, {}
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setenv("GITHUB_API_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("GH_TOKEN", "t0ken")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("NSTACK_AGENT", raising=False)
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield server
    server.shutdown()
    server.server_close()
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def root(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", "https://github.com/acme/shop.git"], check=True)
    return tmp_path


def _pr(number, **fields):
    return {
        "number": number,
        "user": {"login": "ada", "type": "User"},
        "draft": False,
        "body": "Deliverable: D1\n",
        "created_at": "2024-02-01T12:00:00Z",
        "updated_at": "2024-02-02T12:00:00Z",
        "merged_at": None,
        **fields,
    }


def _issue(number, body, **fields):
    return {"number": number, "body": body, "user": {"login": "ada", "type": "User"}, "author_association": "MEMBER", **fields}


def test_each_part_is_read_and_sorted(forge, root):
    forge.said = {
        "open": [_pr(12, draft=True, user={"login": "botty[bot]", "type": "Bot"}, body="Deliverable: d1\nDeliverable: D2\n"), _pr(3, user=None, body=None)],
        "merged": [_pr(9, merged_at="2024-03-01T10:00:00Z"), _pr(4, merged_at="2024-02-01T09:00:00Z"), _pr(5)],
        "issues": [_issue(8, "Text\n<!-- nstack:deliverable D12 -->\n"), _issue(2, "No marker."), _issue(5, "<!-- nstack:deliverable D3 -->")],
    }
    result = read_forge(root, SINCE)
    assert result.unread == ()
    first, second = result.open
    assert (first.number, first.author, first.deliverables) == (3, None, ())
    assert (second.number, second.author, second.draft, second.deliverables) == (12, "botty[bot]", True, ("D1", "D2"))
    assert second.opened_at.tzinfo is not None and second.merged_at is None
    assert [item.number for item in result.merged] == [4, 9]  # 5 was closed, never merged
    assert result.issues == (Issue(5, "D3"), Issue(8, "D12"))
    asked = {path.rsplit("/", 1)[1]: query for path, query, _ in forge.calls if query["state"] != "open"}
    assert asked["issues"]["labels"] == "deliverable" and asked["issues"]["state"] == "all"
    assert {call[2] for call in forge.calls} == {"Bearer t0ken"}


def test_one_line_names_one_deliverable_as_the_engine_reads_it(forge, root):
    forge.said = {"open": [_pr(1, body="Deliverable: D1, D2\n")]}
    assert read_forge(root, SINCE).open[0].deliverables == ("D1",)


def test_an_issue_the_board_did_not_make_is_never_a_deliverable_s(forge, root):
    marked = "<!-- nstack:deliverable D1 -->"
    forge.said = {"issues": [_issue(1, marked, author_association="NONE"), _issue(2, marked, pull_request={}), _issue(4, marked), _issue(3, marked)]}
    assert read_forge(root, SINCE).issues == (Issue(3, "D1"),)  # the older of the board's two


@pytest.mark.parametrize(("milestone", "cycle"), [
    ({"description": "Goal\n<!-- nstack:cycle 03 -->"}, 3), ({"description": "A person's own"}, None),
    ({"description": "<!-- nstack:deliverable 3 -->"}, None), ({"description": "<!-- nstack:cycle x -->"}, None),
    pytest.param({"description": f"<!-- nstack:cycle {'9' * 5000} -->"}, None, id="too long"), ({"description": None}, None), (None, None)])
def test_an_issue_says_the_cycle_its_milestone_names(forge, root, milestone, cycle):
    """Many projects restart their identifiers at D1 each cycle: D1 alone does not say whose issue it is."""
    forge.said = {"issues": [_issue(3, "<!-- nstack:deliverable D1 -->", milestone=milestone)]}
    assert read_forge(root, SINCE).issues == (Issue(3, "D1", cycle),)


def test_every_page_is_read(forge, root):
    forge.said = {"open": [_pr(number) for number in range(1, 251)]}
    assert len(read_forge(root, SINCE).open) == 250


def test_merged_reading_stops_at_the_first_one_untouched_since(forge, root):
    old = _pr(1, updated_at="2023-12-31T23:00:00Z", merged_at="2023-12-31T23:00:00Z")
    late = _pr(2, updated_at="2024-05-01T00:00:00Z", merged_at="2023-12-30T00:00:00Z")  # commented on afterwards
    forge.said = {"merged": [late, _pr(3, merged_at="2024-01-01T00:00:00Z"), *[old] * 200]}
    found, unread = read_merged(root, SINCE)
    assert ([item.number for item in found], unread) == ([3], None)
    assert len(forge.calls) == 1
    assert forge.calls[0][1]["sort"] == "updated" and forge.calls[0][1]["direction"] == "desc"


def test_one_updated_on_the_day_itself_does_not_stop_the_reading(forge, root):
    on_the_day = _pr(2, updated_at="2024-01-01T00:00:00Z")  # closed that day, never merged
    forge.said = {"merged": [on_the_day, _pr(3, updated_at="2024-01-01T00:00:00Z", merged_at="2024-01-01T00:00:00Z")]}
    assert [item.number for item in read_forge(root, SINCE).merged] == [3]


@pytest.mark.parametrize(("zone", "kept"), [("UTC", [2]), ("UTC-2", [1, 2]), ("UTC+2", [])])
def test_a_day_starts_at_midnight_where_the_page_is_read(forge, root, monkeypatch, zone, kept):
    """POSIX names: `UTC-2` is two hours ahead of UTC, so its 1 January starts at 22:00Z the day before."""
    monkeypatch.setenv("TZ", zone)
    time.tzset()
    moments = {2: "2024-01-01T00:30:00Z", 1: "2023-12-31T22:30:00Z"}
    forge.said = {"merged": [_pr(number, updated_at=at, merged_at=at) for number, at in moments.items()]}
    assert [item.number for item in read_forge(root, SINCE).merged] == kept


def test_one_returned_on_two_pages_is_kept_once(forge, root):
    """One updated while the pages are read moves, and the next page returns another again."""
    merged = [_pr(number, merged_at="2024-02-02T12:00:00Z") for number in range(1, 101)]
    forge.said = {"merged": [*merged, merged[-1]], "open": [_pr(7), _pr(7)]}
    result = read_forge(root, SINCE)
    assert [item.number for item in result.merged] == list(range(1, 101))
    assert [item.number for item in result.open] == [7]


@pytest.mark.parametrize(("kind", "what"), [("open", OPEN), ("merged", MERGED), ("issues", ISSUES)])
def test_a_refusal_costs_its_own_part_alone(forge, root, kind, what):
    forge.status = {kind: 403}
    result = read_forge(root, SINCE)
    parts = {"open": result.open, "merged": result.merged, "issues": result.issues}
    assert parts == {"open": (), "merged": (), "issues": (), kind: None}
    assert [item.what for item in result.unread] == [what]
    assert "403" in result.unread[0].reason and "t0ken" not in result.unread[0].reason


@pytest.mark.parametrize(("name", "value"), [
    ("GH_TOKEN", "t0ken\r"), ("GH_TOKEN", "t0ken\u2026"), ("GITHUB_API_URL", "https://ada:p4ss@forge.invalid:p4ss"),
    ("GITHUB_API_URL", "p4ss"), ("GITHUB_API_URL", "p4ss://forge.invalid"), ("GITHUB_API_URL", "https://ada:p4ss@forge.invalid/a b")])
def test_a_malformed_token_or_address_is_said_without_its_text(forge, root, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    result = read_forge(root, SINCE)
    assert {item.reason for item in result.unread} == {"the token or GITHUB_API_URL is malformed"}
    assert len(result.unread) == 3


@pytest.mark.parametrize("bad", [b"{not json", b"{}", b"42", b"null", b"[null, 1]", b"\xff", pytest.param(b"[" * 200_000, id="nested")])
def test_an_answer_that_is_no_list_is_not_read_as_nothing(forge, root, bad):
    forge.said = {"issues": bad}
    result = read_forge(root, SINCE)
    assert result.issues is None and result.open == () and result.merged == ()
    assert [item.what for item in result.unread] == [ISSUES]


@pytest.mark.parametrize("fields", [
    {"number": True}, {"number": 0}, {"created_at": "2024-02-01T12:00:00"}, {"created_at": "not a date"}, {"created_at": None},
    {"draft": "yes"}, {"body": 42}, {"merged_at": "2024-02-01T12:00:00"}, {"user": "ada"}, {"user": {"login": 42}}])
def test_a_field_of_another_shape_refuses_the_part(forge, root, fields):
    forge.said = {"open": [{**_pr(7), **fields}]}
    result = read_forge(root, SINCE)
    assert result.open is None and [item.what for item in result.unread] == [OPEN]


def test_a_missing_field_refuses_the_part(forge, root):
    entry = _pr(7)
    del entry["user"]
    forge.said = {"open": [entry]}
    assert read_forge(root, SINCE).unread[0].reason == "missing field: user"


@pytest.mark.parametrize("fields", [
    {"number": "3"}, {"number": "abc"}, {"number": None}, {"user": "ada"}, {"user": {"type": []}, "author_association": []},
    {"author_association": []}, {"body": 42}, {"milestone": "03"}, {"milestone": {"description": 3}}])
def test_an_issue_of_another_shape_refuses_the_issues_alone(forge, root, fields):
    forge.said = {"issues": [{**_issue(3, "<!-- nstack:deliverable D1 -->"), **fields}]}
    result = read_forge(root, SINCE)
    assert result.issues is None and result.open == () and [item.what for item in result.unread] == [ISSUES]


@pytest.mark.parametrize("body", [b"cut", pytest.param(b"[" * 200_000, id="nested")])
def test_a_refusal_with_a_broken_body_costs_its_own_part_alone(forge, root, monkeypatch, body):
    """The body a refusal announces and does not send whole, or one nested past reading."""
    send = _Forge.end_headers

    def longer(self):
        if self.path.split("?")[0].endswith("/issues"):
            self.send_header("Content-Length", str(len(body) + (10 if body == b"cut" else 0)))
        send(self)

    monkeypatch.setattr(_Forge, "end_headers", longer)
    forge.said, forge.status = {"issues": body}, {"issues": 403}
    result = read_forge(root, SINCE)
    assert result.issues is None and result.open == () and result.unread[0].reason.startswith("HTTP 403")


def test_an_issue_with_no_body_field_refuses_the_issues(forge, root):
    entry = _issue(3, "")
    del entry["body"]
    forge.said = {"issues": [entry]}
    assert read_forge(root, SINCE).unread[0].reason == "missing field: body"


def test_with_no_token_nothing_is_asked_and_each_part_says_so(forge, root, monkeypatch):
    monkeypatch.delenv("GH_TOKEN")
    result = read_forge(root, SINCE)
    assert (result.open, result.merged, result.issues, forge.calls) == (None, None, None, [])
    assert [item.what for item in result.unread] == [OPEN, MERGED, ISSUES]
    assert {item.reason for item in result.unread} == {"no GitHub remote, or no token"}
    assert read_merged(root, SINCE)[1].what == MERGED


def test_a_person_s_own_login_is_read_and_never_by_an_agent(forge, root, monkeypatch):
    monkeypatch.delenv("GH_TOKEN")
    monkeypatch.setattr(settings, "_gh_token", lambda: "0wn")
    assert read_forge(root, SINCE).unread == ()
    assert {call[2] for call in forge.calls} == {"Bearer 0wn"}
    forge.calls.clear()
    monkeypatch.setenv("NSTACK_AGENT", "ada")
    assert read_forge(root, SINCE).open is None and forge.calls == []


def test_a_project_with_no_forge_says_it(forge, root):
    (root / ".copier-answers.yml").write_text("forge: none\n")
    assert {item.reason for item in read_forge(root, SINCE).unread} == {"forge none"}
    assert forge.calls == []
