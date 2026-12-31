"""The forge's part of the page, over the engine's own access: a forge answering on this machine."""

import http.server
import json
import subprocess
import threading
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
    yield server
    server.shutdown()
    server.server_close()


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
    assert {call[2] for call in forge.calls} == {"Bearer t0ken"}


def test_one_line_names_one_deliverable_as_the_engine_reads_it(forge, root):
    forge.said = {"open": [_pr(1, body="Deliverable: D1, D2\n")]}
    assert read_forge(root, SINCE).open[0].deliverables == ("D1",)


def test_an_issue_the_board_did_not_make_is_never_a_deliverable_s(forge, root):
    marked = "<!-- nstack:deliverable D1 -->"
    forge.said = {"issues": [_issue(1, marked, author_association="NONE"), _issue(2, marked, pull_request={}), _issue(4, marked), _issue(3, marked)]}
    assert read_forge(root, SINCE).issues == (Issue(3, "D1"),)  # the older of the board's two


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


def test_a_refusal_costs_its_own_part_alone(forge, root):
    forge.status, forge.said = {"open": 403}, {"merged": [_pr(1, merged_at="2024-02-02T12:00:00Z")]}
    result = read_forge(root, SINCE)
    assert result.open is None and result.merged[0].number == 1 and result.issues == ()
    assert [item.what for item in result.unread] == [OPEN]
    assert "403" in result.unread[0].reason and "t0ken" not in result.unread[0].reason


@pytest.mark.parametrize("bad", [b"{not json", b"{}", b"42", b"null"])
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


def test_an_issue_of_another_shape_refuses_the_issues(forge, root):
    forge.said = {"issues": [_issue("3", "<!-- nstack:deliverable D1 -->")]}
    assert read_forge(root, SINCE).issues is None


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
