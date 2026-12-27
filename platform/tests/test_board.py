"""D139, PDR-0016, ADR-0008: the plan shown on the forge, one way. Every case proves its rule
fails (P5) and names itself (P6). Run by platform/tests/run.sh.
"""

from __future__ import annotations

import datetime

from napkinstack import board

from test_plan import CHARTER, cycle, deliverable, framed

TODAY = datetime.date(2026, 10, 21)


def project(tmp_path, **cycles):
    framed(tmp_path, cycles=cycles or {"03-the-window.md": cycle(start=datetime.date(2026, 10, 17), goal="A window",
                                                                   deliverables=[
                                                                       deliverable(id="D1", state="accepted"),
                                                                       deliverable(id="D2", state="ready", title="Export"),
                                                                       deliverable(id="D3", state="dropped")])})
    return tmp_path


def by_key(found):
    shown, _ = found
    return {item.key: item for item in shown}


def test_an_accepted_cycle_is_a_milestone_due_on_its_end(tmp_path):
    shown = by_key(board.desired(project(tmp_path), today=TODAY))
    milestone = shown["03"]
    assert milestone.kind == "cycle" and milestone.state == "open"
    assert milestone.title == "Cycle 03-the-window"  # no heading of its own: the file's name
    assert milestone.due == "2026-11-07"
    assert "A window" in milestone.body and "1 of 2 accepted" in milestone.body
    assert board.marker("cycle", "03") in milestone.body


def test_each_deliverable_is_an_issue_closed_as_its_state_says(tmp_path):
    shown = by_key(board.desired(project(tmp_path), today=TODAY))
    accepted, ready, dropped = shown["D1"], shown["D2"], shown["D3"]
    assert (accepted.state, accepted.reason) == ("closed", "completed")
    assert (ready.state, ready.reason) == ("open", None)
    assert (dropped.state, dropped.reason) == ("closed", "not_planned")
    assert ready.title == "D2 — Export" and ready.cycle == "03"
    assert ready.labels == ["deliverable", "state: ready"]
    assert "- [ ] Given an order" in ready.body and "- [x] Given an order" in accepted.body
    assert "docs/project/cycles/03-the-window.md" in ready.body
    assert board.marker("deliverable", "D2") in ready.body


def test_a_proposed_cycle_is_not_shown_and_a_closed_one_is_closed(tmp_path):
    shown = by_key(board.desired(project(
        tmp_path, **{"01-old.md": cycle(status="closed", outcome="completed", ended_on="2026-10-01"),
                     "02-next.md": cycle(status="proposed", deliverables=[deliverable(state="proposed", acceptance=None)])}),
        today=TODAY))
    assert "02" not in shown and shown["01"].state == "closed"


def test_the_holder_is_said_and_assigned_when_a_handle(tmp_path):
    holders = {"D2": "@alice"}
    ready = by_key(board.desired(project(tmp_path), holders=holders, today=TODAY))["D2"]
    assert "held by** @alice" in ready.body and ready.assignee == "alice"
    noreply = {"D2": "Carol <12345+carol-gh@users.noreply.github.com>"}
    assert by_key(board.desired(project(tmp_path), holders=noreply, today=TODAY))["D2"].assignee == "carol-gh"
    plain = {"D2": "Bob <bob@example.org>"}
    assert by_key(board.desired(project(tmp_path), holders=plain, today=TODAY))["D2"].assignee is None


def test_the_pull_requests_naming_a_deliverable_are_listed(tmp_path):
    ready = by_key(board.desired(project(tmp_path), pulls={"D2": [12, 15]}, today=TODAY))["D2"]
    assert "**Pull requests**: #12, #15" in ready.body


def test_no_charter_no_cycle_nothing_shown(tmp_path):
    assert board.desired(tmp_path, today=TODAY) == ([], [])


# --- applied to a forge ------------------------------------------------------------------

import io
import json
import subprocess
import urllib.error
import urllib.parse

import pytest

from napkinstack import hold


class GitHub:
    """Milestones, issues, labels and search, kept in memory as GitHub keeps them."""

    def __init__(self):
        self.milestones, self.issues, self.labels, self.calls, self.pulls = {}, {}, {}, [], []
        self.assignable = {"alice"}
        self.next = 1

    def __call__(self, request, timeout=None):
        method, url = request.get_method(), urllib.parse.urlsplit(request.full_url)
        body = json.loads(request.data) if request.data else None
        self.calls.append((method, url.path, body))
        path = url.path.removeprefix("/repos/acme/p")
        query = urllib.parse.parse_qs(url.query)
        answer = self.answer(method, path, query, body)

        class Answer(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        return Answer(json.dumps(answer).encode())

    def page(self, items, query):
        return items if query.get("page", ["1"])[0] == "1" else []

    def answer(self, method, path, query, body):
        if path == "/pulls":
            return self.page(self.pulls, query)
        if path.startswith("/assignees/"):
            if path.rsplit("/", 1)[1] not in self.assignable:
                raise urllib.error.HTTPError(path, 404, "Not Found", {}, io.BytesIO(b"{}"))
            return None
        if path == "/labels":
            if method == "POST":
                self.labels[body["name"]] = body
                return body
            return self.page(list(self.labels.values()), query)
        if path == "/milestones":
            if method == "POST":
                number, self.next = self.next, self.next + 1
                self.milestones[number] = {"number": number, "state": "open", **body}
                return self.milestones[number]
            return self.page(list(self.milestones.values()), query)
        if path.startswith("/milestones/"):
            self.milestones[int(path.rsplit("/", 1)[1])].update(body)
            return self.milestones[int(path.rsplit("/", 1)[1])]
        if path == "/issues":
            if method == "POST":
                number, self.next = self.next, self.next + 1
                # Made by the workflow's token: an App, which GitHub does not count as a collaborator.
                self.issues[number] = self.shape({"number": number, "state": "open", "author_association": "NONE",
                                                  "user": {"login": "github-actions[bot]", "type": "Bot"}}, body)
                return self.issues[number]
            wanted = query.get("labels", [""])[0]
            return self.page([issue for issue in self.issues.values()
                              if not wanted or wanted in {label["name"] for label in issue["labels"]}], query)
        if path.startswith("/issues/"):
            number = int(path.rsplit("/", 1)[1])
            self.issues[number] = self.shape(self.issues[number], body)
            return self.issues[number]
        raise AssertionError(f"unexpected {method} {path}")

    def shape(self, issue, body):
        issue = {**issue, **{key: value for key, value in body.items() if key not in ("labels", "milestone", "assignees")}}
        if "labels" in body:
            issue["labels"] = [{"name": name} for name in body["labels"]]
        if "milestone" in body:
            issue["milestone"] = {"number": body["milestone"]} if body["milestone"] else None
        if "assignees" in body:
            issue["assignees"] = [{"login": login} for login in body["assignees"]]
        return issue


@pytest.fixture
def forge(tmp_path, monkeypatch):
    site = GitHub()
    monkeypatch.setattr(hold.urllib.request, "urlopen", site)
    monkeypatch.setattr(board, "PACE", 0)
    monkeypatch.setenv("GH_TOKEN", "token")
    monkeypatch.delenv("GITHUB_API_URL", raising=False)
    root = project(tmp_path)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/acme/p.git"], cwd=root, check=True)
    monkeypatch.setattr(hold, "fetch", lambda root, again=False: None)  # nobody holds anything
    return root, site


def test_a_first_run_makes_the_milestone_the_issues_and_their_labels(forge, capsys):
    root, site = forge
    assert board.run(root, today=TODAY) == 0
    assert [m["title"] for m in site.milestones.values()] == ["Cycle 03-the-window"]
    assert site.milestones[1]["due_on"].startswith("2026-11-0")
    titles = {issue["title"]: issue for issue in site.issues.values()}
    assert set(titles) == {"D1 — Send an invoice", "D2 — Export", "D3 — Send an invoice"}
    assert titles["D1 — Send an invoice"]["state"] == "closed" and titles["D2 — Export"]["state"] == "open"
    assert all(issue["milestone"] == {"number": 1} for issue in site.issues.values())
    assert {"deliverable", "state: ready", "state: accepted", "state: dropped"} <= set(site.labels)
    assert "made milestone" in capsys.readouterr().out


def test_a_second_run_changes_nothing(forge, capsys):
    root, site = forge
    board.run(root, today=TODAY)
    before = len(site.calls)
    capsys.readouterr()
    board.run(root, today=TODAY)
    assert not [call for call in site.calls[before:] if call[0] != "GET"]
    assert "in step with the cycle files" in capsys.readouterr().out


def test_a_title_edited_on_the_forge_is_put_back_and_said(forge, capsys):
    root, site = forge
    board.run(root, today=TODAY)
    issue = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    issue["title"] = "Export (renamed by hand)"
    capsys.readouterr()
    board.run(root, today=TODAY)
    assert issue["number"] and site.issues[issue["number"]]["title"] == "D2 — Export"
    out = capsys.readouterr().out
    assert "updated issue D2 — Export: title" in out and "the plan is edited in the cycle files" in out


def test_an_issue_without_the_marker_is_never_touched(forge):
    root, site = forge
    site.issues[99] = {"number": 99, "state": "open", "title": "D2 — Export", "body": "a person's own issue",
                       "labels": [{"name": "deliverable"}], "milestone": None, "assignees": []}
    board.run(root, today=TODAY)
    assert site.issues[99]["body"] == "a person's own issue" and site.issues[99]["state"] == "open"
    assert not [call for call in site.calls if call[1].endswith("/issues/99")]


def test_a_deliverable_removed_from_the_file_closes_its_issue_never_deletes_it(forge, capsys):
    root, site = forge
    board.run(root, today=TODAY)
    path = root / "docs/project/cycles/03-the-window.md"
    path.write_text(path.read_text(encoding="utf-8").replace("id: D2", "id: D9"), encoding="utf-8")
    capsys.readouterr()
    board.run(root, today=TODAY)
    old = next(issue for issue in site.issues.values() if "deliverable D2 -->" in issue["body"])
    assert old["state"] == "closed" and old["state_reason"] == "not_planned"
    assert not [call for call in site.calls if call[0] == "DELETE"]


def test_a_dry_run_applies_nothing(forge, capsys):
    root, site = forge
    board.run(root, dry_run=True, today=TODAY)
    assert not [call for call in site.calls if call[0] != "GET"]
    assert "dry run" in capsys.readouterr().out


def test_without_a_token_nothing_is_called_and_it_is_said(forge, monkeypatch, capsys):
    root, site = forge
    monkeypatch.delenv("GH_TOKEN")
    assert board.run(root, today=TODAY) == 0
    assert site.calls == [] and "not shown" in capsys.readouterr().out


def test_a_refusal_is_said_and_the_run_succeeds(forge, monkeypatch, capsys):
    root, _ = forge

    def refuse(request, timeout=None):
        raise OSError("HTTP Error 403: Resource not accessible by integration")

    monkeypatch.setattr(hold.urllib.request, "urlopen", refuse)
    assert board.run(root, today=TODAY) == 0
    assert "not shown further" in capsys.readouterr().out


def test_the_pull_requests_naming_a_deliverable_appear_on_its_issue(forge):
    root, site = forge
    site.pulls = [{"number": 41, "body": "Deliverable: D2\n", "created_at": "2026-10-20T10:00:00Z"},
                  {"number": 40, "body": "deliverable: d2", "created_at": "2026-10-19T10:00:00Z"},
                  {"number": 39, "body": "Deliverable: D1", "created_at": "2026-10-18T10:00:00Z"}]
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    assert "**Pull requests**: #41, #40" in export["body"]


def test_a_lots_pull_request_appears_on_each_of_its_deliverables(forge):
    """D438: a lot writes one `Deliverable:` line each, and the first alone was read."""
    root, site = forge
    site.pulls = [{"number": 41, "body": "Deliverable: D1\nDeliverable: D2\n", "created_at": "2026-10-20T10:00:00Z"}]
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    assert "**Pull requests**: #41" in export["body"]


def test_a_deliverable_with_no_identifier_is_not_shown(tmp_path):
    root = project(tmp_path, **{"03-the-window.md": cycle(deliverables=[deliverable(id=None), deliverable(id="D2")])})
    assert [item.key for item in board.desired(root, today=TODAY)[0] if item.kind == "deliverable"] == ["D2"]


# --- what the independent review of ADR-0008 asked -----------------------------------------

def held(monkeypatch, who="@alice", ident="D2"):
    found = hold.Hold(event="claim", person=who, sessions=["s"], since=1, worked=1)
    monkeypatch.setattr(hold, "read", lambda root, cycle, wanted: found if wanted == ident else hold.Hold())


def test_the_holder_is_assigned_when_the_repository_can_assign_them(forge, monkeypatch):
    root, site = forge
    held(monkeypatch)
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    assert export["assignees"] == [{"login": "alice"}] and "held by** @alice" in export["body"]


def test_a_holder_the_repository_cannot_assign_is_said_in_the_body_only(forge, monkeypatch):
    root, site = forge
    held(monkeypatch, who="@stranger")
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    assert export["assignees"] == [] and "held by** @stranger" in export["body"]


def test_holds_unread_leave_the_assignees_as_they_are(forge, monkeypatch, capsys):
    root, site = forge
    held(monkeypatch)
    board.run(root, today=TODAY)
    monkeypatch.setattr(hold, "fetch", lambda root, again=False: (_ for _ in ()).throw(hold.Unreachable("no credential")))
    capsys.readouterr()
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    assert export["assignees"] == [{"login": "alice"}]
    assert "holders not shown" in capsys.readouterr().out


def test_a_person_s_milestone_holding_the_title_is_said_and_never_touched(forge, capsys):
    root, site = forge
    site.milestones[50] = {"number": 50, "title": "Cycle 03-the-window", "description": "ours, by hand", "state": "open"}
    site.next = 51
    board.run(root, today=TODAY)
    assert site.milestones[50]["description"] == "ours, by hand" and len(site.milestones) == 1
    assert "cycle 03 not shown: a milestone titled 'Cycle 03-the-window' exists" in capsys.readouterr().out


def test_a_renamed_cycle_file_keeps_its_milestone(forge):
    root, site = forge
    board.run(root, today=TODAY)
    path = root / "docs/project/cycles/03-the-window.md"
    path.rename(path.with_name("03-a-wider-window.md"))
    board.run(root, today=TODAY)
    assert len(site.milestones) == 1 and site.milestones[1]["title"] == "Cycle 03-a-wider-window"


def test_a_deliverable_moved_to_another_cycle_keeps_its_issue(forge):
    root, site = forge
    board.run(root, today=TODAY)
    from test_plan import write
    write(root, "cycles/04-next.md", cycle(status="closed", outcome="completed", ended_on="2026-10-20",
                                           deliverables=[deliverable(id="D2", title="Export", state="accepted")]))
    path = root / "docs/project/cycles/03-the-window.md"
    path.write_text(path.read_text(encoding="utf-8").replace("id: D2", "id: D7"), encoding="utf-8")
    before = {issue["number"] for issue in site.issues.values() if "deliverable D2 -->" in issue["body"]}
    board.run(root, today=TODAY)
    after = [issue for issue in site.issues.values() if "deliverable D2 -->" in issue["body"]]
    assert {issue["number"] for issue in after} == before
    assert after[0]["milestone"]["number"] != 1


def test_an_identifier_used_in_two_cycles_is_said_and_not_shown(tmp_path):
    from test_plan import write
    root = project(tmp_path)
    write(root, "cycles/02-before.md", cycle(status="closed", outcome="completed", ended_on="2026-10-01",
                                             deliverables=[deliverable(id="D2", state="accepted")]))
    shown, said = board.desired(root, today=TODAY)
    assert "D2" not in {item.key for item in shown}
    assert any(line.startswith("D2 not shown: its identifier is used in cycles 02, 03") for line in said)


def test_an_identifier_used_twice_in_one_cycle_is_said_so(tmp_path):
    from test_plan import write
    root = project(tmp_path)
    write(root, "cycles/04-next.md", cycle(status="closed", outcome="completed", ended_on="2026-10-20",
                                           deliverables=[deliverable(id="D8"), deliverable(id="D8")]))
    shown, said = board.desired(root, today=TODAY)
    assert "D8" not in {item.key for item in shown}
    line = next(line for line in said if line.startswith("D8 not shown"))
    assert line == ("D8 not shown: its identifier is used twice or more in cycle 04: other work takes an identifier of its own")


@pytest.mark.parametrize("before, left, shown_in", [
    ("closed", "deferred", "03"), ("stopped", "ready", "03"), ("closed", "ready", "03"), ("closed", "dropped", "03"),
    ("closed", "accepted", None)])
def test_a_deliverable_carried_over_under_its_id_is_shown_in_its_latest_cycle(tmp_path, before, left, shown_in):
    """D411 (#793): framing.md §4 brings a deferred deliverable back under its id, and the board then
    hid it — a cycle's milestone lacked two of its deliverables. One accepted already is a true duplicate."""
    from test_plan import write
    root = project(tmp_path)
    ended = {"outcome": "completed"} if before == "closed" else {"outcome": "reframed"}
    write(root, "cycles/02-before.md", cycle(status=before, ended_on="2026-10-01", **ended,
                                             deliverables=[deliverable(id="D2", state=left, title="Export")]))
    shown, said = board.desired(root, today=TODAY)
    found = [item for item in shown if item.key == "D2"]
    assert [item.cycle for item in found] == ([shown_in] if shown_in else []), said
    assert any(line.startswith("D2 not shown") for line in said) == (shown_in is None), said
    if found:
        assert (found[0].title, found[0].state) == ("D2 — Export", "open")


@pytest.mark.parametrize("left", ["deferred", "dropped", "ready"])
def test_an_identifier_given_to_other_work_never_takes_the_earlier_one_s_issue(forge, capsys, left):
    """Many projects restart their identifiers at D1 each cycle: under another title it is other work."""
    from test_plan import write
    root, site = forge
    write(root, "cycles/02-before.md", cycle(status="closed", outcome="completed", ended_on="2026-10-01",
                                             deliverables=[deliverable(id="D2", state=left, title="Import")]))
    shown, said = board.desired(root, today=TODAY)
    assert "D2" not in {item.key for item in shown}
    (line,) = [line for line in said if line.startswith("D2 not shown")]
    assert "cycles 02, 03" in line and "same title" in line, line


@pytest.mark.parametrize("before, now, same", [
    ("請求書の出力", "顧客の取り込み", False),
    ("Let the customer export the monthly report as PDF", "Let the customer export the monthly report as a spreadsheet by mail", False),
    ("Port the parser to C", "Port the parser to C++", False),
    ("Export the  report", "export the report", True)])
def test_a_title_is_compared_whole_in_any_script_but_for_case_and_spaces(tmp_path, before, now, same):
    root = project(tmp_path, **{
        "02-before.md": cycle(status="closed", outcome="completed", ended_on="2026-10-01",
                              deliverables=[deliverable(id="D2", state="deferred", title=before)]),
        "03-now.md": cycle(start=datetime.date(2026, 10, 17), deliverables=[deliverable(id="D2", state="ready", title=now)])})
    assert ("D2" in {item.key for item in board.desired(root, today=TODAY)[0]}) == same


def test_a_deliverable_of_a_cycle_still_running_is_not_carried_over(tmp_path):
    root = project(tmp_path, **{
        "02-still.md": cycle(start=datetime.date(2026, 10, 1), deliverables=[deliverable(id="D2", state="ready")]),
        "03-now.md": cycle(start=datetime.date(2026, 10, 17), deliverables=[deliverable(id="D2", state="ready")])})
    shown, said = board.desired(root, today=TODAY)
    assert "D2" not in {item.key for item in shown}
    (line,) = [line for line in said if line.startswith("D2 not shown")]
    assert "other work takes an identifier of its own" in line, line


def test_one_accepted_in_an_older_cycle_is_not_shown_though_the_last_deferred_it(tmp_path):
    root = project(tmp_path, **{
        f"0{number}-c.md": cycle(status="closed", outcome="completed", ended_on="2026-10-01",
                                 deliverables=[deliverable(id="D2", state=state)])
        for number, state in ((1, "accepted"), (2, "deferred"))},
        **{"03-now.md": cycle(start=datetime.date(2026, 10, 17), deliverables=[deliverable(id="D2", state="ready")])})
    assert "D2" not in {item.key for item in board.desired(root, today=TODAY)[0]}


@pytest.mark.parametrize("state", [["ready"], {"a": 1}])
def test_a_state_that_is_no_word_is_no_traceback(tmp_path, state):
    root = project(tmp_path, **{"03-now.md": cycle(start=datetime.date(2026, 10, 17),
                                                   deliverables=[deliverable(id="D2", state=state)])})
    board.desired(root, today=TODAY)


def test_the_latest_cycle_is_the_highest_number_not_the_last_in_the_alphabet(tmp_path):
    root = project(tmp_path, **{
        "9-old.md": cycle(status="closed", outcome="completed", ended_on="2026-10-01", deliverables=[deliverable(id="D2", state="deferred")]),
        "10-now.md": cycle(start=datetime.date(2026, 10, 17), deliverables=[deliverable(id="D2", state="ready")])})
    assert [item.cycle for item in board.desired(root, today=TODAY)[0] if item.key == "D2"] == ["10"]


def test_a_deliverable_a_re_framing_deferred_is_previewed_in_the_next_cycle(tmp_path):
    root = project(tmp_path, **{
        "03-now.md": cycle(start=datetime.date(2026, 10, 17), deliverables=[deliverable(id="D2", state="deferred")]),
        "04-next.md": cycle(status="proposed", deliverables=[deliverable(id="D2", state="ready")])})
    shown, said = board.desired(root, today=TODAY, statuses=board.SHOWN | {"proposed"})
    assert [item.cycle for item in shown if item.key == "D2"] == ["04"], said


def test_an_identifier_twice_in_one_cycle_is_not_shown(tmp_path):
    root = project(tmp_path, **{"03-now.md": cycle(start=datetime.date(2026, 10, 17), deliverables=[
        deliverable(id="D2", state="deferred"), deliverable(id="D2", state="deferred")])})
    shown, said = board.desired(root, today=TODAY)
    assert "D2" not in {item.key for item in shown} and any(line.startswith("D2 not shown") for line in said), said


def test_a_carried_over_deliverable_s_issue_moves_to_its_new_milestone_and_reopens(forge):
    root, site = forge
    path = root / "docs/project/cycles/03-the-window.md"
    path.write_text(path.read_text(encoding="utf-8").replace("status: accepted", "status: closed\noutcome: shipped\nended_on: 2026-10-20", 1)
                    .replace("state: ready", "state: deferred"), encoding="utf-8")
    board.run(root, today=TODAY)
    (issue,) = [one for one in site.issues.values() if "deliverable D2 -->" in one["body"]]
    assert (issue["state"], issue["state_reason"]) == ("closed", "not_planned")
    from test_plan import write
    write(root, "cycles/04-next.md", cycle(start=datetime.date(2026, 10, 20), deliverables=[deliverable(id="D2", state="ready", title="Export")]))
    board.run(root, today=TODAY)
    (again,) = [one for one in site.issues.values() if "deliverable D2 -->" in one["body"]]
    assert again["number"] == issue["number"] and (again["state"], again["state_reason"]) == ("open", "reopened")
    assert site.milestones[again["milestone"]["number"]]["title"].startswith("Cycle 04")


def test_the_heading_titles_the_milestone(tmp_path):
    from test_plan import write
    write(tmp_path, "cycles/03-the-window.md", cycle(), body="\n# Cycle 03 — the window\n")
    write(tmp_path, "charter.md", CHARTER)
    shown, _ = board.desired(tmp_path, today=TODAY)
    assert shown[0].title == "Cycle 03 — the window"


def test_a_closed_issue_whose_reason_changes_is_rewritten(forge, monkeypatch):
    root, site = forge
    board.run(root, today=TODAY)
    path = root / "docs/project/cycles/03-the-window.md"
    path.write_text(path.read_text(encoding="utf-8").replace("state: dropped", "state: accepted"), encoding="utf-8")
    board.run(root, today=TODAY)
    d3 = next(issue for issue in site.issues.values() if "deliverable D3 -->" in issue["body"])
    assert d3["state"] == "closed" and d3["state_reason"] == "completed"


def test_a_reopened_deliverable_reopens_its_issue(forge):
    root, site = forge
    board.run(root, today=TODAY)
    path = root / "docs/project/cycles/03-the-window.md"
    path.write_text(path.read_text(encoding="utf-8").replace("state: accepted", "state: in-progress", 1), encoding="utf-8")
    board.run(root, today=TODAY)
    d1 = next(issue for issue in site.issues.values() if "deliverable D1 -->" in issue["body"])
    assert d1["state"] == "open" and d1["state_reason"] == "reopened"


def test_a_due_date_returned_with_another_time_is_not_a_change(forge, capsys):
    root, site = forge
    board.run(root, today=TODAY)
    site.milestones[1]["due_on"] = "2026-11-07T08:00:00Z"  # GitHub's own time of day
    site.milestones[1]["description"] += "\r\n"
    capsys.readouterr()
    board.run(root, today=TODAY)
    assert "updated milestone" not in capsys.readouterr().out


def test_items_a_person_put_in_the_milestone_are_counted_and_said(forge, capsys):
    root, site = forge
    board.run(root, today=TODAY)
    site.milestones[1].update(open_issues=3, closed_issues=2)  # the display's 3 issues, and 2 of a person's
    capsys.readouterr()
    board.run(root, today=TODAY)
    assert "2 item(s) in Cycle 03-the-window not from the plan" in capsys.readouterr().out


def test_pull_requests_older_than_the_shown_cycles_are_not_read(forge):
    root, site = forge
    site.pulls = [{"number": 41, "body": "Deliverable: D2", "created_at": "2026-10-20T10:00:00Z"},
                  {"number": 3, "body": "Deliverable: D2", "created_at": "2026-01-01T10:00:00Z"}]
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    assert "#41" in export["body"] and "#3" not in export["body"]


def test_in_github_actions_what_is_not_shown_is_a_warning_and_in_the_summary(forge, monkeypatch, capsys, tmp_path):
    root, _ = forge
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr(hold, "fetch", lambda root, again=False: (_ for _ in ()).throw(hold.Unreachable("no credential")))
    board.run(root, today=TODAY)
    assert "::warning title=Plan on the forge::holders not shown" in capsys.readouterr().out
    assert "holders not shown" in summary.read_text(encoding="utf-8")


def test_a_secondary_rate_limit_stops_the_run_partially_shown(forge, monkeypatch, capsys):
    root, site = forge
    real = site.answer

    def limited(method, path, query, body):
        if method == "POST" and path == "/issues" and len(site.issues) >= 1:
            raise urllib.error.HTTPError(path, 403, "Forbidden", {},
                                         io.BytesIO(b'{"message": "You have exceeded a secondary rate limit."}'))
        return real(method, path, query, body)

    site.answer = limited
    assert board.run(root, today=TODAY) == 0
    assert "partially shown, the rest at the next run" in capsys.readouterr().out


# --- what the verifier of the build found -------------------------------------------------

class PacificGitHub(GitHub):
    """GitHub as it is: a milestone's due date kept as midnight, Pacific time, of the UTC day
    it was sent; label names unique whatever their case."""

    def answer(self, method, path, query, body):
        if path.startswith("/milestones") and body and "due_on" in body:
            sent = datetime.datetime.fromisoformat(body["due_on"].replace("Z", "+00:00"))
            pacific = (sent - datetime.timedelta(hours=8)).date()
            body = {**body, "due_on": f"{pacific}T08:00:00Z"}
        if path == "/labels" and method == "POST" and body["name"].lower() in {n.lower() for n in self.labels}:
            raise urllib.error.HTTPError(path, 422, "Unprocessable", {}, io.BytesIO(b'{"message": "Validation Failed"}'))
        return super().answer(method, path, query, body)


@pytest.fixture
def pacific(forge, monkeypatch):
    root, _ = forge
    site = PacificGitHub()
    monkeypatch.setattr(hold.urllib.request, "urlopen", site)
    return root, site


def test_the_due_date_is_the_cycle_s_own_on_github_and_never_rewritten(pacific, capsys):
    root, site = pacific
    board.run(root, today=TODAY)
    assert site.milestones[1]["due_on"].startswith("2026-11-07")
    capsys.readouterr()
    board.run(root, today=TODAY)
    assert "updated milestone" not in capsys.readouterr().out


def test_a_new_day_rewrites_nothing(forge, capsys):
    root, site = forge
    board.run(root, today=TODAY)
    capsys.readouterr()
    board.run(root, today=TODAY + datetime.timedelta(days=1))
    assert "updated" not in capsys.readouterr().out


def test_a_label_existing_in_another_case_is_used_as_it_is(pacific, capsys):
    root, site = pacific
    site.labels["Deliverable"] = {"name": "Deliverable"}
    board.run(root, today=TODAY)
    out = capsys.readouterr().out
    assert "not shown further" not in out and "made label deliverable" not in out
    capsys.readouterr()
    for issue in site.issues.values():  # GitHub names the label as it exists
        issue["labels"] = [{"name": "Deliverable" if l["name"] == "deliverable" else l["name"]} for l in issue["labels"]]
    board.run(root, today=TODAY)
    assert "updated issue" not in capsys.readouterr().out


def test_an_issue_whose_label_a_person_removed_is_still_the_display_s(forge):
    root, site = forge
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    export["labels"] = []
    board.run(root, today=TODAY)
    again = [issue for issue in site.issues.values() if "deliverable D2 -->" in issue["body"]]
    assert len(again) == 1 and {"name": "deliverable"} in again[0]["labels"]


@pytest.mark.parametrize("acceptance", [5, "one line"], ids=["a number", "a string"])
def test_odd_acceptance_criteria_never_break_the_run(tmp_path, acceptance):
    root = project(tmp_path, **{"03-the-window.md": cycle(deliverables=[deliverable(state="dropped", acceptance=acceptance)])})
    shown, _ = board.desired(root, today=TODAY)
    issue = next(item for item in shown if item.kind == "deliverable")
    assert "- [ ] o\n" not in issue.body


def test_an_unexpected_failure_is_said_and_the_run_succeeds(forge, monkeypatch, capsys):
    root, _ = forge
    monkeypatch.setattr(board, "_apply", lambda *args, **kwargs: {}["boom"])
    assert board.run(root, today=TODAY) == 0
    assert "not shown further" in capsys.readouterr().out


def test_a_closed_cycle_says_its_count_and_no_appetite(tmp_path):
    root = project(tmp_path, **{"01-old.md": cycle(status="closed", outcome="completed", ended_on="2026-10-01")})
    milestone = next(item for item in board.desired(root, today=TODAY)[0] if item.kind == "cycle")
    assert "0 of 1 accepted" in milestone.body and "day " not in milestone.body and "circuit" not in milestone.body


def test_the_heading_is_found_past_a_rule_in_the_body(tmp_path):
    from test_plan import write
    write(tmp_path, "cycles/03-w.md", cycle(), body="\n# Cycle 03 — the window\n\n---\n\nmore\n")
    write(tmp_path, "charter.md", CHARTER)
    assert board.desired(tmp_path, today=TODAY)[0][0].title == "Cycle 03 — the window"


def test_a_display_issue_moved_out_of_a_cycle_is_not_counted_as_a_person_s(forge, capsys):
    root, site = forge
    board.run(root, today=TODAY)
    path = root / "docs/project/cycles/03-the-window.md"
    path.write_text(path.read_text(encoding="utf-8").replace("id: D2", "id: D9"), encoding="utf-8")
    board.run(root, today=TODAY)
    site.milestones[1].update(open_issues=1, closed_issues=3)  # D9 open; D1, D3 and the old D2 closed: all the display's
    capsys.readouterr()
    board.run(root, today=TODAY)
    assert "not from the plan" not in capsys.readouterr().out


def test_a_refused_permission_is_not_called_a_rate_limit(forge, monkeypatch, capsys):
    root, _ = forge

    def refuse(request, timeout=None):
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {},
                                     io.BytesIO(b'{"message": "Resource not accessible by integration"}'))

    monkeypatch.setattr(hold.urllib.request, "urlopen", refuse)
    board.run(root, today=TODAY)
    out = capsys.readouterr().out
    assert "Resource not accessible by integration" in out and "partially shown" not in out


def test_the_workflow_runs_on_merges_daily_and_by_hand_never_on_a_hold():
    """A hold's commits hold no file: GitHub reads the workflows of the pushed commit, so a push to
    nstack/hold/** can start none — the holders are shown by a daily run instead."""
    import yaml
    from pathlib import Path

    workflow = yaml.safe_load((Path(__file__).resolve().parents[2] / "skeleton/.github/workflows/plan-on-the-forge.yml")
                              .read_text(encoding="utf-8"))
    triggers = workflow.get(True) or workflow["on"]
    assert triggers["push"]["branches"] == ["main"] and triggers["schedule"] and "workflow_dispatch" in triggers
    assert workflow["permissions"] == {} and workflow["jobs"]["board"]["permissions"] == {
        "contents": "read", "issues": "write", "pull-requests": "read"}


def test_a_pull_request_opened_since_the_last_run_is_an_update_never_called_a_hand_edit(forge, capsys):
    """Seen on the third project: a run after a new pull request said "restored", as if a person had
    edited the issue."""
    root, site = forge
    board.run(root, today=TODAY)
    site.pulls = [{"number": 45, "body": "Deliverable: D2", "created_at": "2026-10-20T10:00:00Z"}]
    capsys.readouterr()
    board.run(root, today=TODAY)
    out = capsys.readouterr().out
    assert "updated issue D2 — Export: body" in out and "restored" not in out


def test_a_delivered_deliverable_closes_as_completed_and_its_criteria_are_ticked(tmp_path):
    shown = by_key(board.desired(project(tmp_path), today=TODAY, delivered={"D2"}))
    assert (shown["D2"].state, shown["D2"].reason) == ("closed", "completed")
    assert "state: delivered" in shown["D2"].labels and "- [x]" in shown["D2"].body
    assert "1 delivered" in shown["03"].body


def test_a_run_reads_the_records_closes_the_issue_and_a_failed_fetch_reopens_nothing(forge, monkeypatch):
    root, site = forge
    monkeypatch.setattr(hold, "delivered", lambda root, path, data: {"D2"})
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    assert export["state"] == "closed" and export["state_reason"] == "completed"
    monkeypatch.setattr(hold, "delivered", lambda root, path, data: set())
    monkeypatch.setattr(hold, "fetch", lambda root, again=False: (_ for _ in ()).throw(hold.Unreachable("no")))
    board.run(root, today=TODAY)
    export = next(issue for issue in site.issues.values() if issue["title"] == "D2 — Export")
    assert export["state"] == "closed"


def test_a_closed_cycle_counts_no_record_of_the_accepted_one(tmp_path):
    framed(tmp_path, cycles={"02-prev.md": cycle(start=datetime.date(2026, 9, 1), deliverables=[deliverable(id="D2", state="deferred")])
                             | {"status": "closed", "outcome": "completed", "ended_on": "2026-09-20"}})
    shown = by_key(board.desired(tmp_path, today=TODAY, delivered={"D2"}))
    assert "delivered" not in shown["02"].body


def test_a_dry_run_shows_what_a_proposed_cycle_s_acceptance_would_create(tmp_path, capsys):
    """#372: a decider reviewing a proposed cycle saw its breakdown only as a markdown file; the
    issues appeared once the acceptance merged. The dry run shows them first, marked, and nothing
    is made for a proposed cycle."""
    root = project(tmp_path, **{"04-next.md": cycle(status="proposed", goal="The export", deliverables=[
        deliverable(id="D7", state="ready", title="Export to CSV"), deliverable(id="D8", state="proposed",
                                                                                 title="Export to PDF", acceptance=None)])})
    board.run(root, dry_run=True, today=TODAY)
    out = capsys.readouterr().out
    assert "On acceptance of cycle 04 — previewed, nothing made:\n  milestone Cycle 04-next, ends " in out, out
    assert "  issue D7 — Export to CSV — ready\n" in out and "  issue D8 — Export to PDF — proposed\n" in out, out
    assert "04" not in by_key(board.desired(root, today=TODAY)), "a proposed cycle still makes no forge object"
    board.run(root, today=TODAY)
    assert "On acceptance" not in capsys.readouterr().out, "only a dry run says it"


def test_the_preview_says_what_the_acceptance_would_collide_with(tmp_path, capsys):
    """An identifier the next cycle gives to other work: accepted, the board would stop showing it.
    The preview says so, and a dropped one closed."""
    root = project(tmp_path, **{
        "03-the-window.md": cycle(start=datetime.date(2026, 10, 17), deliverables=[deliverable(id="D2", state="ready")]),
        "04-next.md": cycle(status="proposed", deliverables=[deliverable(id="D2", state="ready", title="Again"),
                                                             deliverable(id="D9", state="dropped", title="Gone")])})
    board.run(root, dry_run=True, today=TODAY)
    out = capsys.readouterr().out
    assert "NOTE on acceptance: D2 not shown: its identifier is used in cycles 03, 04" in out, out
    assert "  issue D9 — Gone — dropped, shown closed\n" in out, out



# --- D253: two runs at once made each issue twice ------------------------------------------------

def test_a_second_issue_of_one_deliverable_is_closed_the_oldest_kept(forge, capsys):
    """A run by hand beside the workflow's: both found no issue and both made one. The next run keeps
    the oldest of each, closes the others it made — never one without its marker —, and says it."""
    root, site = forge
    board.run(root, today=TODAY)
    for issue in list(site.issues.values()):  # the other run's copies, made a few seconds later
        number, site.next = site.next, site.next + 1
        site.issues[number] = {**issue, "number": number}
    copies = {number for number in site.issues if number > 4}
    capsys.readouterr()
    board.run(root, today=TODAY)
    out = capsys.readouterr().out
    for number in copies:
        assert site.issues[number]["state"] == "closed", site.issues[number]
        assert site.issues[number]["milestone"] is None and site.issues[number]["labels"] == [], \
            "out of the milestone's bar and the labels' views"
    assert sum(1 for issue in site.issues.values() if issue["title"] == "D2 — Export" and issue["state"] == "open") == 1
    assert "closed issue #" in out and "a second issue of D2" in out, out
    before = len(site.calls)
    board.run(root, today=TODAY)
    assert not [call for call in site.calls[before:] if call[0] != "GET"], "closing them once is enough"


def test_an_outsider_s_issue_carrying_a_marker_is_never_the_display(forge, capsys):
    """Anyone may open an issue on a public repository and write the marker of a deliverable the
    plan will name: older than the display's, it would be kept, and the display's closed as a second."""
    root, site = forge
    number, site.next = site.next, site.next + 1
    site.issues[number] = {"number": number, "state": "open", "title": "Export", "labels": [], "milestone": None,
                           "assignees": [], "body": "spoofed\n\n" + board.marker("deliverable", "D2"),
                           "author_association": "NONE", "user": {"login": "outsider", "type": "User"}}
    board.run(root, today=TODAY)
    assert site.issues[number]["body"].startswith("spoofed") and site.issues[number]["state"] == "open"
    assert not [call for call in site.calls if call[1].endswith(f"/issues/{number}")], "never touched"
    shown = [issue for n, issue in site.issues.items() if n != number and issue["title"] == "D2 — Export"]
    assert len(shown) == 1 and shown[0]["state"] == "open", shown
    before = len(site.calls)
    board.run(root, today=TODAY)
    assert not [call for call in site.calls[before:] if call[0] != "GET"], "the display's own stays the display"


def test_an_outsider_s_older_issue_given_a_marker_never_closes_the_display_s(forge):
    """The marker written later into an outsider's older issue: theirs would be the oldest, and the
    display's own closed as a second issue of the deliverable (D253's path)."""
    root, site = forge
    number, site.next = site.next, site.next + 1
    site.issues[number] = {"number": number, "state": "open", "title": "A question", "labels": [], "milestone": None,
                           "assignees": [], "body": "a question", "author_association": "CONTRIBUTOR",
                           "user": {"login": "outsider", "type": "User"}}
    board.run(root, today=TODAY)
    site.issues[number]["body"] += "\n\n" + board.marker("deliverable", "D2")
    board.run(root, today=TODAY)
    shown = [issue for n, issue in site.issues.items() if n != number and issue["title"] == "D2 — Export"]
    assert len(shown) == 1 and shown[0]["state"] == "open", shown
    assert not [call for call in site.calls if call[1].endswith(f"/issues/{number}")]


def test_an_issue_a_collaborator_made_by_hand_run_is_the_display(forge):
    """A member or collaborator runs `nstack board` with their own token: its issues are the display's."""
    root, site = forge
    board.run(root, today=TODAY)
    for issue in site.issues.values():
        issue.update(author_association="OWNER", user={"login": "alice", "type": "User"})
    before = len(site.calls)
    board.run(root, today=TODAY)
    assert not [call for call in site.calls[before:] if call[0] != "GET"]


@pytest.mark.parametrize(("user", "association", "counted"), [
    ({"type": "Bot"}, "NONE", True), ({"type": "Bot"}, "CONTRIBUTOR", True),
    ({"type": "User"}, "OWNER", True), ({"type": "User"}, "MEMBER", True),
    ({"type": "User"}, "COLLABORATOR", True), ({"type": "User"}, "CONTRIBUTOR", False),
    ({"type": "User"}, "FIRST_TIME_CONTRIBUTOR", False), ({"type": "User"}, "FIRST_TIMER", False),
    ({"type": "User"}, "MANNEQUIN", False), ({"type": "User"}, "NONE", False),
    ({"type": "User"}, None, False), (None, "NONE", False), (None, None, False),
])
def test_an_issue_counts_only_when_an_app_or_a_writer_made_it(user, association, counted):
    """Every association the forge returns, and a field missing: only an App or a writer counts (#709)."""
    issue = {key: value for key, value in (("user", user), ("author_association", association)) if value}
    assert board._by_a_writer(issue) is counted


def test_a_second_milestone_of_one_cycle_is_said_never_touched(forge, capsys):
    root, site = forge
    board.run(root, today=TODAY)
    number, site.next = site.next, site.next + 1
    site.milestones[number] = {**site.milestones[1], "number": number}
    capsys.readouterr()
    board.run(root, today=TODAY)
    out = capsys.readouterr().out
    assert f"milestone #{number} is a second one of cycle" in out, out
    assert site.milestones[number]["state"] == site.milestones[1]["state"]



def test_the_oldest_is_kept_whatever_order_the_forge_lists_them_in(forge, monkeypatch):
    """GitHub lists issues newest first: the oldest is kept by its number, not by its place."""
    root, site = forge
    board.run(root, today=TODAY)
    for issue in list(site.issues.values()):
        number, site.next = site.next, site.next + 1
        site.issues[number] = {**issue, "number": number}
    listed = site.page
    monkeypatch.setattr(site, "page", lambda items, query: list(reversed(listed(items, query))))
    board.run(root, today=TODAY)
    open_ones = sorted(n for n, issue in site.issues.items() if issue["title"] == "D2 — Export" and issue["state"] == "open")
    assert len(open_ones) == 1 and open_ones[0] <= 4, open_ones


def test_holds_unread_never_leave_an_open_deliverable_without_an_open_issue(forge, monkeypatch):
    root, site = forge
    board.run(root, today=TODAY)
    d2 = next(n for n, issue in site.issues.items() if issue["title"] == "D2 — Export")
    number, site.next = site.next, site.next + 1
    site.issues[number] = {**site.issues[d2], "number": number}
    site.issues[d2]["state"] = "closed"  # a person closed the older one by hand
    monkeypatch.setattr(board, "_holders", lambda root, idents: None)
    board.run(root, today=TODAY)
    assert any(issue["title"] == "D2 — Export" and issue["state"] == "open" for issue in site.issues.values()), \
        {n: issue["state"] for n, issue in site.issues.items() if issue["title"] == "D2 — Export"}


def test_a_deliverable_of_the_running_cycle_is_previewed_carried_over(tmp_path, capsys):
    """One cycle runs at a time (C5): when the next is accepted, this one is closed, its work left over."""
    root = project(tmp_path, **{
        "03-the-window.md": cycle(start=datetime.date(2026, 10, 17), deliverables=[deliverable(id="D2", state="ready")]),
        "04-next.md": cycle(status="proposed", deliverables=[deliverable(id="D2", state="ready")])})
    board.run(root, dry_run=True, today=TODAY)
    assert "D2 not shown" not in capsys.readouterr().out
