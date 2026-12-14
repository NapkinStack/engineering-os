"""D402, #776, ADR-0008 decision 12: a deliverable names the open issues it takes up (`issues:`); the
board closes each as a duplicate of the deliverable's issue, once, with a comment that links the two —
never one tied to a deliverable dropped or deferred, and it reopens the one it closed when the
deliverable is cut. A person who reopens a taken issue is left alone. Run by platform/tests/run.sh.
"""

from __future__ import annotations

import io
import json
import urllib.error

import pytest

from napkinstack import board, cli
from napkinstack.fitness import plan

from test_board import TODAY, GitHub, by_key, forge  # noqa: F401 (forge is a fixture)
from test_plan import cycle, deliverable, framed

CYCLE = "docs/project/cycles/03-the-window.md"


def person_issue(number: int, state: str = "open", **extra) -> dict:
    return {"number": number, "state": state, "title": "Export is missing", "body": "please",
            "author_association": "NONE", "user": {"login": "dana", "type": "User"}, "labels": [],
            "milestone": None, "assignees": [], **extra}


class Taking(GitHub):
    """The forge, with one issue's comments and how it answers a duplicate close."""

    def __init__(self):
        super().__init__()
        self.comments: dict[int, list[dict]] = {}
        self.duplicate_refused = False
        self.close_refused = False
        self.comment_refused = False
        self.reopen_refused = False

    def answer(self, method, path, query, body):
        if path.endswith("/comments"):
            number = int(path.split("/")[2])
            if method == "POST" and self.comment_refused:
                raise urllib.error.HTTPError(path, 500, "Server Error", {}, io.BytesIO(b"{}"))
            if method == "POST":
                self.comments.setdefault(number, []).append(
                    {"body": body["body"], "author_association": "NONE",
                     "user": {"login": "github-actions[bot]", "type": "Bot"}})
                return self.comments[number][-1]
            return self.page(self.comments.get(number, []), query)
        if path.startswith("/issues/") and method == "GET":
            number = int(path.rsplit("/", 1)[1])
            if number not in self.issues:
                raise urllib.error.HTTPError(path, 404, "Not Found", {}, io.BytesIO(b"{}"))
            return self.issues[number]
        if path.startswith("/issues/") and method == "PATCH" and self.reopen_refused and (body or {}).get(
                "state") == "open":
            raise urllib.error.HTTPError(path, 500, "Server Error", {}, io.BytesIO(b"{}"))
        if path.startswith("/issues/") and method == "PATCH" and ((self.close_refused and path.endswith("/issues/40")) or (
                self.duplicate_refused and (body or {}).get("state_reason") == "duplicate")):
            raise urllib.error.HTTPError(path, 422, "Unprocessable", {}, io.BytesIO(b"{}"))
        return super().answer(method, path, query, body)


@pytest.fixture
def taking(forge, monkeypatch):  # noqa: F811
    root, _ = forge
    site = Taking()
    from napkinstack import hold
    monkeypatch.setattr(hold.urllib.request, "urlopen", site)
    site.issues[40] = person_issue(40)
    site.next = 41
    take(root, "D2", ["#40"])
    return root, site


def take(root, ident: str, issues: list, state: str | None = None) -> None:
    path = root / CYCLE
    text = path.read_text(encoding="utf-8")
    data = plan.read_front_matter(path)[0]
    for item in data["deliverables"]:
        if item["id"] == ident:
            item["issues"] = issues
            if state:
                item["state"] = state
    import yaml
    body = text.split("\n---\n", 1)[1] if text.startswith("---\n") else text
    path.write_text("---\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True) + "---\n" + body,
                    encoding="utf-8")


def display_number(site, ident: str) -> int:
    return next(n for n, issue in site.issues.items() if f"nstack:deliverable {ident} -->" in str(issue.get("body")))


def test_a_deliverable_carries_the_issues_it_takes_up(tmp_path):
    framed(tmp_path, cycles={"03-the-window.md": cycle(deliverables=[deliverable(id="D2", issues=["#40", "#7"])])})
    assert by_key(board.desired(tmp_path, today=TODAY))["D2"].takes == [40, 7]


def test_the_taken_issue_is_closed_as_a_duplicate_with_a_comment_linking_the_two(taking, capsys):
    root, site = taking
    assert board.run(root, today=TODAY) == 0
    shown = display_number(site, "D2")
    assert site.issues[40]["state"] == "closed" and site.issues[40]["state_reason"] == "duplicate"
    [comment] = site.comments[40]
    assert f"Duplicate of #{shown}" in comment["body"] and "<!-- nstack:took D2 -->" in comment["body"]
    assert f"closed #40 as a duplicate of #{shown} (D2)" in capsys.readouterr().out


def test_a_second_run_writes_nothing_more(taking):
    root, site = taking
    board.run(root, today=TODAY)
    before = len(site.calls)
    board.run(root, today=TODAY)
    assert not [call for call in site.calls[before:] if call[0] != "GET"]


def test_a_person_who_reopens_a_taken_issue_is_left_alone(taking):
    root, site = taking
    board.run(root, today=TODAY)
    site.issues[40]["state"], site.issues[40]["state_reason"] = "open", "reopened"
    before = len(site.calls)
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "open"
    assert not [call for call in site.calls[before:] if call[0] != "GET" and "/issues/40" in call[1]]


def test_a_deliverable_cut_reopens_the_issue_it_closed(taking, capsys):
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    capsys.readouterr()
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "open" and site.issues[40]["state_reason"] == "reopened"
    assert "<!-- nstack:released D2 -->" in site.comments[40][-1]["body"]
    assert "reopened #40: D2 is dropped" in capsys.readouterr().out


def test_an_issue_tied_to_a_deliverable_dropped_or_deferred_is_never_closed(taking):
    root, site = taking
    for state in ("dropped", "deferred"):
        take(root, "D2", ["#40"], state=state)
        board.run(root, today=TODAY)
        assert site.issues[40]["state"] == "open" and 40 not in site.comments, state


def test_an_outsider_s_marker_decides_nothing(taking):
    """Anyone may comment on a public repository: only a writer's marker says the board took it."""
    root, site = taking
    site.comments[40] = [{"body": "<!-- nstack:took D2 -->", "author_association": "NONE",
                          "user": {"login": "mallory", "type": "User"}}]
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"


def test_an_issue_a_person_already_closed_is_not_touched(taking):
    root, site = taking
    site.issues[40] = person_issue(40, state="closed", state_reason="completed")
    board.run(root, today=TODAY)
    assert site.issues[40]["state_reason"] == "completed" and 40 not in site.comments


@pytest.mark.parametrize("name", ["a pull request", "the display's own issue", "missing"])
def test_what_is_no_person_s_issue_is_said_and_never_touched(taking, capsys, name):
    root, site = taking
    if name == "a pull request":
        site.issues[40]["pull_request"] = {"url": "x"}
    elif name == "the display's own issue":
        site.issues[40]["body"] = "<!-- nstack:deliverable D1 -->"
        site.issues[40]["user"] = {"login": "github-actions[bot]", "type": "Bot"}
    else:
        del site.issues[40]
    board.run(root, today=TODAY)
    assert 40 not in site.comments  # the display's own issue is still updated as its deliverable's
    assert name == "the display's own issue" or not [
        call for call in site.calls if call[0] == "PATCH" and call[1].endswith("/issues/40")]
    assert "#40 not taken up by D2" in capsys.readouterr().out


def test_a_forge_refusing_a_duplicate_close_closes_it_not_planned(taking):
    root, site = taking
    site.duplicate_refused = True
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed" and site.issues[40]["state_reason"] == "not_planned"


def test_a_dry_run_lists_the_issue_it_would_close_and_writes_nothing(taking, capsys):
    root, site = taking
    board.run(root, dry_run=True, today=TODAY)
    assert not [call for call in site.calls if call[0] != "GET"]
    assert "would close #40 as a duplicate of D2's issue" in capsys.readouterr().out


def test_a_proposed_cycle_s_preview_names_the_issues_its_acceptance_would_close(tmp_path, capsys):
    framed(tmp_path, cycles={"04-next.md": cycle(status="proposed", deliverables=[deliverable(id="D5", issues=["#40"])])})
    board._preview(tmp_path, TODAY)
    assert "would close #40 as a duplicate of D5's issue" in capsys.readouterr().out


@pytest.mark.parametrize("value", [["40"], ["acme/p#40"], "#40", [40], ["#0"], {"#40": 1}, ["#40abc"]])
def test_c4_refuses_anything_but_a_list_of_issue_references(tmp_path, value):
    framed(tmp_path, cycles={"03-the-window.md": cycle(deliverables=[deliverable(issues=value)])})
    assert plan.run(tmp_path) == 1


def test_c4_takes_a_list_of_issue_references(tmp_path, capsys):
    framed(tmp_path, cycles={"03-the-window.md": cycle(deliverables=[deliverable(issues=["#40", "#7"])])})
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


def test_plan_names_the_issues_a_deliverable_takes_up(tmp_path, capsys):
    framed(tmp_path, cycles={"03-the-window.md": cycle(deliverables=[deliverable(issues=["#40"])])})
    cli.main(["plan", "--root", str(tmp_path)])
    assert "takes #40" in capsys.readouterr().out



def test_an_issue_held_out_of_cycle_is_still_taken_and_its_holder_told(taking, monkeypatch, capsys):
    """A hold on the issue (D216) is the holder's: the board writes no hold, and says where the work goes."""
    from napkinstack import hold
    root, site = taking
    real = hold.read
    monkeypatch.setattr(hold, "read", lambda root, name, ident: (
        hold.Hold(event="claim", person="@alice") if ident == "issue-40" else real(root, name, ident)))
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"
    assert "held by @alice: the work goes on as D2 — nstack claim D2" in site.comments[40][0]["body"]
    assert "held by @alice" in capsys.readouterr().out


def test_a_proposed_cycle_s_preview_lists_every_deliverable_after_one_that_takes_an_issue(tmp_path, capsys):
    framed(tmp_path, cycles={"04-next.md": cycle(status="proposed", deliverables=[
        deliverable(id="D5", issues=["#40"]), deliverable(id="D6", issues=["#41"])])})
    board._preview(tmp_path, TODAY)
    out = capsys.readouterr().out
    assert "would close #40 as a duplicate of D5's issue" in out
    assert "would close #41 as a duplicate of D6's issue" in out


def test_a_dry_run_lists_the_issue_it_would_reopen_and_writes_nothing(taking, capsys):
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    before = len(site.calls)
    capsys.readouterr()
    board.run(root, dry_run=True, today=TODAY)
    assert not [call for call in site.calls[before:] if call[0] != "GET"]
    assert "would reopen #40: D2 is dropped" in capsys.readouterr().out


def test_a_cut_deliverable_leaves_alone_an_issue_a_person_reopened(taking):
    root, site = taking
    board.run(root, today=TODAY)
    site.issues[40]["state"], site.issues[40]["state_reason"] = "open", "reopened"
    take(root, "D2", ["#40"], state="dropped")
    before = len(site.comments[40])
    board.run(root, today=TODAY)
    assert len(site.comments[40]) == before and site.issues[40]["state"] == "open"


def test_a_cut_deliverable_leaves_closed_an_issue_a_person_closed_as_completed(taking):
    """The board took it, a person reopened it, fixed it and closed it: theirs, never reopened."""
    root, site = taking
    board.run(root, today=TODAY)
    site.issues[40]["state"], site.issues[40]["state_reason"] = "closed", "completed"
    take(root, "D2", ["#40"], state="dropped")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed" and site.issues[40]["state_reason"] == "completed"


def test_another_deliverable_cut_does_not_reopen_what_one_still_planned_took(taking):
    root, site = taking
    take(root, "D1", ["#40"], state="dropped")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"
    assert not [c for c in site.comments[40] if "nstack:released" in c["body"]]


def test_a_forge_refusing_every_close_leaves_no_comment_and_says_so(taking, capsys):
    root, site = taking
    site.close_refused = True
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "open" and 40 not in site.comments
    assert "#40 not closed for D2: the forge refused" in capsys.readouterr().out


def test_a_comment_refused_after_the_close_is_said(taking, capsys):
    root, site = taking
    site.comment_refused = True
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"
    out = capsys.readouterr().out
    assert "closed #40 for D2, but the forge refused its comment" in out
    assert "closed #40 as a duplicate" not in out


def test_an_accepted_deliverable_keeps_the_issue_it_took_closed(taking):
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="accepted")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed" and site.issues[40]["state_reason"] == "duplicate"


def test_an_issue_closed_not_planned_by_the_fallback_is_given_back_when_cut(taking, capsys):
    root, site = taking
    site.duplicate_refused = True
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "open"


def test_a_deliverable_cut_then_planned_again_takes_its_issue_again(taking):
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="ready")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"
    assert "nstack:took D2" in site.comments[40][-1]["body"]


def test_a_proposed_cycle_s_preview_names_no_issue_for_a_dropped_deliverable(tmp_path, capsys):
    framed(tmp_path, cycles={"04-next.md": cycle(status="proposed", deliverables=[
        deliverable(id="D5", issues=["#40"], state="dropped")])})
    board._preview(tmp_path, TODAY)
    assert "would close #40" not in capsys.readouterr().out


def test_a_forge_giving_no_close_reason_still_gets_the_issue_back(taking):
    root, site = taking
    board.run(root, today=TODAY)
    del site.issues[40]["state_reason"]
    take(root, "D2", ["#40"], state="dropped")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "open"


def test_a_reopen_refused_is_tried_again_at_the_next_run(taking, capsys):
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    site.reopen_refused = True
    capsys.readouterr()
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed" and "nstack:released" not in site.comments[40][-1]["body"]
    assert "#40 not reopened for D2: the forge refused" in capsys.readouterr().out
    site.reopen_refused = False
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "open" and "nstack:released D2" in site.comments[40][-1]["body"]


def test_a_cut_deliverable_does_not_reopen_what_another_still_planned_takes_up(taking):
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D1", ["#40"])
    take(root, "D2", ["#40"], state="dropped")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"


def test_a_proposed_cycle_s_preview_lists_every_issue_a_deliverable_takes_up(tmp_path, capsys):
    framed(tmp_path, cycles={"04-next.md": cycle(status="proposed", deliverables=[
        deliverable(id="D5", issues=["#40", "#41"])])})
    board._preview(tmp_path, TODAY)
    out = capsys.readouterr().out
    assert "would close #40" in out and "would close #41" in out


def test_a_person_s_reopen_is_left_alone_when_two_deliverables_take_the_issue_up(taking):
    """B1: the memory is the issue's last marker, whichever deliverable wrote it."""
    root, site = taking
    take(root, "D1", ["#40"])
    board.run(root, today=TODAY)
    site.issues[40]["state"], site.issues[40]["state_reason"] = "open", "reopened"
    before = len(site.calls)
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "open"
    assert not [call for call in site.calls[before:] if call[0] != "GET" and "/issues/40" in call[1]]


def test_a_cut_deliverable_hands_its_issue_over_to_the_live_one_that_takes_it_up(taking, capsys):
    """N1: carried-over work under a new id — the issue stays closed and links the live deliverable."""
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    take(root, "D1", ["#40"])
    capsys.readouterr()
    board.run(root, today=TODAY)
    shown = display_number(site, "D1")
    assert site.issues[40]["state"] == "closed"
    assert f"Duplicate of #{shown}" in site.comments[40][-1]["body"]
    assert "<!-- nstack:took D1 -->" in site.comments[40][-1]["body"]
    assert f"linked #40 to #{shown} (D1): D2, which took it up, no longer does" in capsys.readouterr().out
    before = len(site.calls)
    board.run(root, today=TODAY)
    assert not [call for call in site.calls[before:] if call[0] != "GET"]
    take(root, "D1", ["#40"], state="dropped")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "open" and "nstack:released D1" in site.comments[40][-1]["body"]


def test_a_hand_over_leaves_alone_an_issue_a_person_closed_as_completed(taking):
    root, site = taking
    board.run(root, today=TODAY)
    site.issues[40]["state_reason"] = "completed"
    take(root, "D2", ["#40"], state="dropped")
    take(root, "D1", ["#40"])
    before = len(site.comments[40])
    board.run(root, today=TODAY)
    assert len(site.comments[40]) == before


def test_a_dry_run_lists_the_hand_over_and_writes_nothing(taking, capsys):
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    take(root, "D1", ["#40"])
    before = len(site.comments[40])
    capsys.readouterr()
    board.run(root, dry_run=True, today=TODAY)
    out = capsys.readouterr().out
    assert "would link #40" in out and "linked #40" not in out and len(site.comments[40]) == before


def test_holds_unread_keep_closed_what_a_live_deliverable_off_the_display_takes_up(taking, monkeypatch):
    """N2: a live deliverable the failed holds fetch keeps off the display still keeps its issue closed."""
    root, site = taking
    take(root, "D1", ["#40"])
    board.run(root, today=TODAY)  # D2 (first in the file) or D1 took it; both live
    holder = site.comments[40][-1]["body"].split("nstack:took ")[1].split(" ")[0]
    other = "D1" if holder == "D2" else "D2"
    site.issues[display_number(site, other)]["state"] = "closed"
    take(root, holder, ["#40"], state="dropped")
    monkeypatch.setattr(board, "_holders", lambda root, idents: None)
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"


def test_the_display_s_issue_of_a_deliverable_gone_from_the_file_is_never_taken(taking, capsys):
    """M14: an issue carrying the display's marker is refused, even when its deliverable left the file."""
    root, site = taking
    site.issues[40] = {**person_issue(40), "body": "<!-- nstack:deliverable D9 -->",
                       "author_association": "MEMBER"}
    board.run(root, today=TODAY)  # the display closes its own orphan issue `not_planned`, never as taken
    assert site.issues[40].get("state_reason") != "duplicate" and not site.comments.get(40)
    assert "#40 not taken up by D2: a pull request or the display's own issue" in capsys.readouterr().out


def test_a_dry_run_says_no_issue_closed_or_reopened(taking, capsys):
    """M18/M19: a dry run's lines are only what it would do."""
    root, site = taking
    board.run(root, dry_run=True, today=TODAY)
    out = capsys.readouterr().out
    assert "would close #40" in out and "closed #40" not in out
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    capsys.readouterr()
    board.run(root, dry_run=True, today=TODAY)
    out = capsys.readouterr().out
    assert "would reopen #40" in out and "reopened #40" not in out


def test_c4_refuses_a_list_with_one_bad_reference(tmp_path):
    """M27: every reference is checked, not the first one only."""
    framed(tmp_path, cycles={"03-the-window.md": cycle(deliverables=[deliverable(issues=["#40", "40"])])})
    assert plan.run(tmp_path) == 1


def test_c4_refuses_issues_left_empty(tmp_path):
    """M30: `issues:` with no value is refused (the deliverable() helper drops a None value)."""
    framed(tmp_path, cycles={"03-the-window.md": cycle(deliverables=[deliverable()])})
    ident = plan.read_front_matter(tmp_path / CYCLE)[0]["deliverables"][0]["id"]
    take(tmp_path, ident, None)
    assert plan.run(tmp_path) == 1


def test_two_live_deliverables_taking_one_issue_up_write_one_comment(taking):
    """The one that took it keeps it: the other neither closes nor links it, run after run."""
    root, site = taking
    take(root, "D1", ["#40"])
    board.run(root, today=TODAY)
    board.run(root, today=TODAY)
    assert len(site.comments[40]) == 1 and site.issues[40]["state"] == "closed"


def test_a_hand_over_tells_the_issue_s_out_of_cycle_holder(taking, monkeypatch):
    from napkinstack import hold
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    take(root, "D1", ["#40"])
    real = hold.read
    monkeypatch.setattr(hold, "read", lambda root, name, ident: (
        hold.Hold(event="claim", person="@alice") if ident == "issue-40" else real(root, name, ident)))
    board.run(root, today=TODAY)
    assert "held by @alice: the work goes on as D1 — nstack claim D1" in site.comments[40][-1]["body"]


def test_a_refused_hand_over_is_said_and_tried_again(taking, capsys):
    root, site = taking
    board.run(root, today=TODAY)
    take(root, "D2", ["#40"], state="dropped")
    take(root, "D1", ["#40"])
    site.comment_refused = True
    capsys.readouterr()
    board.run(root, today=TODAY)
    out = capsys.readouterr().out
    assert "#40 not linked to D1: the forge refused" in out and "linked #40" not in out
    assert site.issues[40]["state"] == "closed"
    site.comment_refused = False
    board.run(root, today=TODAY)
    assert "nstack:took D1" in site.comments[40][-1]["body"]


def test_a_cut_deliverable_never_reopens_an_issue_another_one_took_last(taking):
    """The issue's last marker is another deliverable's, which names it no more: it stays closed."""
    root, site = taking
    board.run(root, today=TODAY)  # D2 took #40
    take(root, "D2", [])
    take(root, "D1", ["#40"], state="dropped")
    board.run(root, today=TODAY)
    assert site.issues[40]["state"] == "closed"
    assert not [c for c in site.comments[40] if "nstack:released" in c["body"]]


def test_a_list_with_one_bad_reference_takes_no_issue_up(tmp_path):
    framed(tmp_path, cycles={"03-the-window.md": cycle(deliverables=[deliverable(id="D2", issues=["#40", "40"])])})
    assert by_key(board.desired(tmp_path, today=TODAY))["D2"].takes == []


def test_plan_json_gives_the_issues_a_deliverable_takes_up(tmp_path, capsys):
    framed(tmp_path, cycles={"03-the-window.md": cycle(deliverables=[deliverable(issues=["#40", "#7"])])})
    cli.main(["plan", "--json", "--root", str(tmp_path)])
    out = json.loads(capsys.readouterr().out)
    assert [one["takes"] for one in out["holds"]["deliverables"]] == [[40, 7]]
