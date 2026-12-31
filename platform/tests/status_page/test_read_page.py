"""`read_page`: a project's sources assembled into one page, and what could not be read said."""

import json
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace

import page_builders as build
import pytest
from page_project import _base_plan, _cycle, _hold, _planned, git_project

from napkinstack.status_page import read
from napkinstack.status_page.lots_map import lots_map
from napkinstack.status_page.model import Need, State, Unread
from napkinstack.status_page.render import render
from napkinstack.status_page.sources.forge import Forge, Issue, PullRequest

READ_AT = datetime(2026, 1, 7, 12, 0)


def _pr(number: int, deliverable: str, draft: bool = False) -> PullRequest:
    return PullRequest(number, "ada", draft, (deliverable,), datetime(2026, 1, 6, 12, tzinfo=UTC), None)


def _local_day(moment: str) -> date:
    """The forge is asked by days that begin at midnight where the page is read."""
    return datetime.fromisoformat(moment).astimezone().date()


class Acme:
    """The invented project of `page_project`; each test changes what it is about."""

    def __init__(self, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.plan = {**_base_plan(), "cycles": [_cycle()]}
        self.root = git_project(folder)
        self.plan_says: tuple[int, bytes] | None = None  # the plan command's answer, in place of the plan
        self.open: list | None = []  # None: that question fails
        self.issues: list | None = []
        self.merged: list | None = []
        self.since = date(2026, 1, 5)  # the forge is asked from the day the cycle's work could begin
        monkeypatch.setattr(read, "subprocess", SimpleNamespace(
            run=self._plan, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired))
        monkeypatch.setattr(read, "read_forge", self._forge)

    def _plan(self, args, **options):
        assert args[1:] == ["-P", "-m", "napkinstack", "plan", "--json", "--root", str(self.root)]
        assert options["timeout"] == 120
        code, said = self.plan_says or (0, json.dumps(self.plan).encode())
        return subprocess.CompletedProcess(args, code, said, b"secret")

    def _forge(self, root: Path, since: date) -> Forge:
        assert (root, since) == (self.root, self.since)
        unread = [Unread(what, "no answer") for what, said in (("open pull requests", self.open), ("issues", self.issues))
                  if said is None]
        return Forge(None if self.open is None else tuple(self.open), None if self.merged is None else tuple(self.merged),
                     None if self.issues is None else tuple(self.issues), tuple(unread))

    def hold(self, ident: str, state: str | None, agent: str | None = None, *merges: int | None) -> None:
        """Replace the line of one deliverable; `None` leaves none."""
        lines = self.plan["holds"]["deliverables"]
        lines[:] = [line for line in lines if line["id"] != ident]
        if state is not None:
            lines.append(_hold(ident, state, agent, *merges))

    def read(self, read_at: datetime = READ_AT):
        return read.read_page(self.root, read_at)

    def unread(self, what: str) -> list[str]:
        return [item.reason for item in self.read().unread if item.what == what]


@pytest.fixture
def acme(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Acme:
    return Acme(tmp_path, monkeypatch)


def test_complete_page(acme: Acme) -> None:
    acme.open = [_pr(9, "D2"), _pr(7, "D2", draft=True), _pr(11, "D2")]
    acme.issues = [Issue(3, "D2", 20), Issue(2, "D2", 20), Issue(1, "D2", 19), Issue(4, "D3", None)]
    page = acme.read()
    assert (page.project.name, page.project.url) == ("acme", "https://github.example/acme")
    assert len(page.project.commit or "") == 40
    assert page.project.read_at == READ_AT
    assert page.cycle == build.cycle(
        number=20,
        name="short-name",
        file="docs/project/cycles/20-short-name.md",
        start=date(2026, 1, 5),
        end=date(2026, 1, 12),
        day=3,
        length=7,
    )
    assert page.deliverables == (
        build.deliverable("D1", State.DONE, pull_request=5),
        build.deliverable("D2", State.REVIEW, pull_request=9, issue=2),
        build.deliverable("D3", State.PROGRESS, "ada[bot]"),
        build.deliverable("D4", State.ACCEPTED),
    )
    assert page.lots == (build.lot("L1", ("D1", "D2")), build.lot("L2", ("D3", "D4"), ("L1",)))
    assert page.needs == (Need(text="Approve D2"),)
    assert (page.checks_passed, page.past, page.unread) == (True, (), ())


HELD, UNKNOWN = "ada[bot]", State.UNKNOWN


@pytest.mark.parametrize(
    ("ident", "hold", "opened", "state", "holder", "pull_request"),
    [
        pytest.param("D1", ("held", HELD), [], State.PROGRESS, HELD, None, id="held"),
        pytest.param("D2", ("held", HELD), [_pr(9, "D2")], State.REVIEW, HELD, 9, id="held in review"),
        pytest.param("D4", ("held", HELD), [], State.ACCEPTED, HELD, None, id="held and accepted"),
        pytest.param("D2", ("stale",), [], State.PROGRESS, "Grace", None, id="stale is still held"),
        pytest.param("D2", ("held", HELD, 5), [], State.PROGRESS, HELD, None, id="held with a merge"),
        pytest.param("D4", ("accepted", None, 5), [], State.ACCEPTED, None, 5, id="accepted keeps its PR"),
        pytest.param("D1", ("delivered", None, 5), [_pr(9, "D1")], State.DONE, None, 5, id="delivered wins"),
        pytest.param("D2", ("delivered", None, 5, None, 12), [], State.DONE, None, 12, id="last merge"),
        pytest.param("D2", ("free",), [_pr(9, "D2", True)], State.FREE, None, None, id="draft, no review"),
        pytest.param("D1", ("free",), [], State.FREE, None, None, id="a commit naming it delivers nothing"),
        pytest.param("D2", (None,), [], UNKNOWN, None, None, id="no hold line"),
        pytest.param("D2", (None,), [_pr(9, "D2")], UNKNOWN, None, None, id="no hold line, open PR"),
        pytest.param("D2", ("blocked",), [], UNKNOWN, None, None, id="unknown word"),
        pytest.param("D2", ("",), [], UNKNOWN, None, None, id="empty word"),
        pytest.param("D2", ("ended",), [], UNKNOWN, None, None, id="ended is not free"),
        pytest.param("D4", ("ended",), [], State.ACCEPTED, None, None, id="the cycle's verdict wins"),
        pytest.param("D1", ("held", HELD), None, State.PROGRESS, HELD, None, id="forge not read"),
    ],
)
def test_the_state_the_holder_and_the_pull_request(acme, ident, hold, opened, state, holder, pull_request):
    acme.hold(ident, *hold)
    acme.open = opened
    found = next(item for item in acme.read().deliverables if item.id == ident)
    assert (found.state, found.holder, found.pull_request) == (state, holder, pull_request)


def test_two_agents_on_one_hold_are_both_named(acme: Acme) -> None:
    acme.hold("D1", "held")
    acme.plan["holds"]["deliverables"][-1]["agents"] = ["ada[bot]", "zed[bot]"]
    page = acme.read()
    assert page.deliverables[0].holders == ("ada[bot]", "zed[bot]")
    assert 'title="ada[bot], zed[bot]">ada +1</span>' in render(page)


@pytest.mark.parametrize(
    ("said", "reason"),
    [
        pytest.param((1, b""), "plan command failed", id="fails"),
        pytest.param((1, b"not json"), "plan command failed", id="fails with words"),
        pytest.param((1, b"\xff\xfe"), "plan command failed", id="fails, not UTF-8"),
        pytest.param((0, b"not json"), "plan output unreadable", id="not JSON"),
        pytest.param((0, b"\xff\xfe"), "plan output unreadable", id="not UTF-8"),
    ],
)
def test_a_plan_not_read_is_said_and_keeps_the_project(acme: Acme, said: tuple, reason: str) -> None:
    acme.plan_says = said
    page = acme.read()
    assert page.project.name == "acme"
    assert (page.cycle, page.needs, page.checks_passed, page.past) == (None, None, None, ())
    assert Unread("plan", reason) in page.unread


def test_a_plan_whose_checks_fail_is_read_all_the_same(acme: Acme) -> None:
    acme.plan["checks"]["passed"] = False
    acme.plan_says = (1, json.dumps(acme.plan).encode())
    page = acme.read()
    assert (len(page.deliverables), page.checks_passed, page.unread) == (4, False, ())


def test_a_plan_that_never_ends_is_said(acme: Acme, monkeypatch: pytest.MonkeyPatch) -> None:
    def late(args, **options):
        raise subprocess.TimeoutExpired(args, 120)

    monkeypatch.setattr(read.subprocess, "run", late)
    assert acme.unread("plan") == ["plan command timed out"]


def test_a_stale_hold_never_reads_as_an_ordinary_one(acme: Acme) -> None:
    acme.hold("D3", "stale", "ada[bot]")
    html = render(acme.read())
    assert 'title="ada[bot], hold gone stale">ada (stale)</span>' in html
    acme.hold("D3", "held", "ada[bot]")
    assert "stale" not in "".join(line for line in render(acme.read()).splitlines() if "ada[bot]" in line)


@pytest.mark.parametrize(
    ("title", "shown"),
    [
        ("Cycle 23 \u2014 First sale", "First sale"),
        ("Cycle 23: First sale", "First sale"),
        ("First sale", "First sale"),
        ("Cycle 23", "first-sale"),
        ("Cycle 23 \u2014 Version 1.3.0", "Version 1.3.0"),
    ],
)
def test_the_title_of_a_cycle_reads_without_its_number(acme: Acme, title: str, shown: str) -> None:
    acme.plan["cycle"] = {"name": "23-first-sale"}
    past = _cycle("22-first-sale", title=title, status="closed")
    acme.plan["cycles"] = [_cycle("23-first-sale", title=title), past]
    page = acme.read()
    assert (page.cycle.name, page.past[0].name) == (shown, shown)


NOT_READ, NONE_OPEN = "The cycle could not be read.", "No cycle is open."


@pytest.mark.parametrize(
    ("current", "cycle", "said", "words"),
    [
        (None, {}, None, NONE_OPEN),
        ("20-a", {"end": "no"}, ("cycle", "cycle 20-a is unreadable"), NOT_READ),
        ("20-a", {"start": None}, ("cycle", "cycle 20-a is unreadable"), NOT_READ),
        (None, {"start": None, "end": None, "status": None}, ("cycle", "cycle 20-a is unreadable"), NOT_READ),
        (None, {"start": None, "status": "proposed"}, None, NONE_OPEN),
        (None, {"status": "acepted", "start": None}, ("cycle", "cycle 20-a is unreadable"), NOT_READ),
        (None, {"status": "acepted"}, ("cycle", "cycle 20-a has a status nstack does not know"), NOT_READ),
        (None, {"end": "no", "status": "closed"}, ("past cycles", "cycle 20-a is unreadable"), NONE_OPEN),
        ("21-c", {}, ("cycle", "cycle 21-c is not in the plan"), NOT_READ),
        ("../x", {}, ("cycle", "cycle ../x is not in the plan"), NOT_READ),
    ],
    ids=["none open", "broken", "no date", "front matter unreadable", "proposed with no date", "a status misspelt and no date", "a status misspelt", "broken past", "not listed", "a path"],
)
def test_a_cycle_that_cannot_be_shown_is_said_for_what_it_is(acme: Acme, current, cycle, said, words) -> None:
    acme.plan["cycle"] = current and {"name": current}
    acme.plan["cycles"] = [_cycle("20-a", **cycle)]
    page = acme.read()
    assert (page.project.name, page.cycle, page.deliverables) == ("acme", None, ())
    assert page.unread == ((Unread(*said),) if said else ())
    assert words in render(page)


def test_the_past_cycles_are_the_closed_and_the_stopped_ones_by_number(acme: Acme) -> None:
    rows = [_planned("D1"), _planned("D2", "weird"), _planned("D3", "accepted"), _planned("D4", None)]
    ended = {"status": "closed", "ended_on": "2026-01-06", "outcome": "Shipped"}
    acme.plan["cycles"] += [
        _cycle("3-old", deliverables=rows, lots=None, title=None, **ended),
        _cycle("1-old", status="stopped"),
        _cycle("4-broken", status="closed", end="not a date"),
        _cycle("5-later", status="planned"),
        _cycle("2-old", status="closed", lots=None, lots_problem="a past problem"),
    ]
    page = acme.read()
    assert [item.number for item in page.past] == [1, 2, 3]
    third = page.past[2]
    assert third.counts == {State.UNKNOWN: 3, State.ACCEPTED: 1}
    assert (third.name, third.ended_on, third.outcome) == ("old", date(2026, 1, 6), "Shipped")
    assert page.unread == (Unread("past cycles", "cycle 4-broken is unreadable"),)


def test_a_lots_problem_is_said_and_keeps_the_deliverables(acme: Acme) -> None:
    acme.plan["cycles"] = [_cycle(lots=None, lots_problem="lot A: see https://user:secret@forge.example/x")]
    page = acme.read()
    assert (len(page.deliverables), page.lots) == (4, ())
    assert page.unread == (Unread("lots", "lot A: see https://forge.example/x"),)


def test_null_fields_cost_themselves_and_never_the_cycle(acme: Acme) -> None:
    """The four nulls nstack writes for what a file does not say readably, at once."""
    rows = [_planned("D1", title=None), _planned("D2", None), _planned("D3", acceptance=["It opens", None])]
    acme.plan["cycles"] = [_cycle(deliverables=rows, lots=None, title=None)]
    page = acme.read()
    assert (page.unread, page.cycle.name) == ((), "short-name")
    html = render(page)
    for ident, title in (("D1", ""), ("D2", "Title D2"), ("D3", "Title D3")):
        assert f'<span class="id">{ident}</span><span class="title">{title}</span>' in html
    assert "<li>It opens</li><li>This criterion could not be read.</li>" in html
    assert "None" not in html


def test_no_holds_and_no_cycle_is_nothing_to_say(acme: Acme) -> None:
    acme.plan |= {"cycle": None, "holds": None, "checks": {"passed": False}}
    page = acme.read()
    assert (page.cycle, page.deliverables, page.checks_passed, page.unread) == (None, (), False, ())


def test_holds_not_read_leave_every_state_unknown_but_the_verdicts(acme: Acme) -> None:
    acme.plan["holds"] = {"unread": "holds unavailable", "deliverables": []}
    page = acme.read()
    assert [item.state for item in page.deliverables] == [UNKNOWN, UNKNOWN, UNKNOWN, State.ACCEPTED]
    assert page.deliverables[0].pull_request is None
    assert page.unread == (Unread("holds", "holds unavailable"),)


@pytest.mark.parametrize("differs", ["this checkout is behind main", None])
def test_a_differing_checkout_keeps_its_holds_and_says_why(acme: Acme, differs: str | None) -> None:
    acme.plan["holds"]["differs"] = differs
    assert acme.read().deliverables[2].holder == "ada[bot]"
    assert acme.unread("holds") == ([differs] if differs else [])


def test_issues_not_read_cost_the_issues_alone(acme: Acme) -> None:
    acme.open, acme.issues = [_pr(9, "D2")], None
    d2 = acme.read().deliverables[1]
    assert (d2.state, d2.issue) == (State.REVIEW, None)
    assert acme.unread("issues")


def test_what_is_said_unread_carries_no_password(acme: Acme) -> None:
    acme.plan["holds"]["differs"] = "https://user:secret@forge.example/x"
    [item] = acme.read().unread
    assert item.reason == "https://forge.example/x"


@pytest.mark.parametrize("stage", ["framed", "unframed", "unreadable", None])
def test_the_stage_is_kept_and_needs_not_given_are_said(acme: Acme, stage: str | None) -> None:
    acme.plan |= {"needs_you": None, "stage": stage}
    page = acme.read()
    assert (page.stage, page.needs) == (stage, None)
    assert acme.unread("needs") == ([] if stage == "unframed" else ["nstack gave no reason"])


def test_a_lot_comes_after_the_lots_its_deliverables_wait_for_on_the_map(acme: Acme) -> None:
    rows = [_planned("D1"), _planned("D2"), _planned("D3", after=["D1", "D2"])]
    lots = [{"id": lot, "deliverables": [f"D{n}"]} for n, lot in enumerate("ABC", 1)]
    acme.plan["cycles"] = [_cycle(deliverables=rows, lots=lots)]
    page = acme.read()
    assert page.lots[2].after == ("A", "B")
    assert ">C<" not in lots_map(page).split('<li class="col">')[1]


def test_the_page_says_who_worked_on_what(acme: Acme) -> None:
    acme.open = [_pr(9, "D2")]
    page = acme.read(READ_AT.replace(tzinfo=UTC))
    assert [lane.holder for lane in page.work.lanes] == ["ada", "ada[bot]"]


def test_the_holds_of_another_cycle_are_never_this_one_s(acme: Acme) -> None:
    """The checkout is behind: nstack reads the holds of the default branch's cycle, whose D3 is another."""
    acme.plan["holds"] |= {"cycle": "21-next", "differs": "this checkout is behind"}
    page = acme.read()
    assert [item.state for item in page.deliverables] == [UNKNOWN, UNKNOWN, UNKNOWN, State.ACCEPTED]
    assert [item.holder for item in page.deliverables] == [None] * 4
    said = "they follow cycle 21-next of the default branch, this checkout has 20-short-name"
    assert page.unread == (Unread("holds", said),)
    acme.plan["holds"]["cycle"] = "20-short-name"
    assert acme.read().deliverables[2].holder == "ada[bot]"


def test_a_cycle_open_on_the_default_branch_alone_is_never_said_not_open(acme: Acme) -> None:
    acme.plan["cycle"], acme.plan["cycles"] = None, []
    acme.plan["holds"]["cycle"] = "21-next"
    page = acme.read()
    assert page.unread == (Unread("cycle", "cycle 21-next is open on the default branch, not in this checkout"),)
    assert NOT_READ in render(page) and NONE_OPEN not in render(page)


def test_a_pull_request_opened_before_the_cycle_is_another_one_s(acme: Acme) -> None:
    acme.open = [PullRequest(9, "zoe", False, ("D2",), datetime(2026, 1, 2, 12, tzinfo=UTC), None)]
    page = acme.read(READ_AT.replace(tzinfo=UTC))
    assert (page.deliverables[1].state, page.deliverables[1].pull_request) == (State.FREE, None)
    assert "zoe" not in [lane.holder for lane in page.work.lanes]


def test_a_merge_the_hold_names_counts_though_opened_before_the_cycle(acme: Acme) -> None:
    early = datetime(2026, 1, 2, 12, tzinfo=UTC), datetime(2026, 1, 6, 12, tzinfo=UTC)
    acme.merged = [PullRequest(5, "zoe", False, ("D1",), *early), PullRequest(6, "max", False, ("D1",), *early)]
    page = acme.read(READ_AT.replace(tzinfo=UTC))
    assert [lane.holder for lane in page.work.lanes] == ["ada[bot]", "zoe"]


def test_merged_pull_requests_not_read_are_never_counted_as_none(acme: Acme) -> None:
    acme.merged = None
    assert [lane.merged for lane in acme.read().work.lanes] == [None]


def test_a_deliverable_still_proposed_is_nobody_s_and_not_unread(acme: Acme) -> None:
    """nstack writes no line for one that cannot be taken yet; holds not read say nothing of it."""
    acme.plan["cycles"] = [_cycle(deliverables=[_planned("D7", "proposed")], lots=None)]
    assert acme.read().deliverables[0].state == State.FREE
    acme.plan["holds"] = {"unread": "holds unavailable", "deliverables": []}
    assert acme.read().deliverables[0].state == UNKNOWN


def test_no_file_of_the_project_is_run_to_read_its_plan(tmp_path: Path) -> None:
    root = git_project(tmp_path)
    (root / "json.py").write_text("open('ran', 'w').close()\nraise SystemExit(1)\n", encoding="utf-8")
    plan, unread = read.ask_plan(root)
    assert unread is None and plan is not None
    assert not (root / "ran").exists()


@pytest.mark.parametrize(
    ("accepted", "ended", "state"),
    [
        pytest.param("2026-01-02", None, State.REVIEW, id="opened once the cycle was accepted, before its start"),
        pytest.param("2026-01-03", None, State.FREE, id="opened before it was accepted"),
        pytest.param("2026-01-01", "2026-01-03", State.FREE, id="opened while the cycle before it ran"),
        pytest.param("2026-01-01", "2026-01-02", State.REVIEW, id="opened the day the one before it ended"),
        pytest.param(None, None, State.FREE, id="no day of acceptance: its start"),
    ],
)
def test_the_work_of_a_cycle_begins_once_it_is_accepted_and_the_one_before_ended(acme, accepted, ended, state) -> None:
    acme.plan["cycles"] = [_cycle(accepted_on=accepted), _cycle("19-old", status="closed", ended_on=ended)]
    if accepted:
        acme.since = max(date.fromisoformat(day) for day in (accepted, ended or accepted))
    acme.open = [PullRequest(9, "zoe", False, ("D2",), datetime(2026, 1, 2, 12, tzinfo=UTC), None)]
    assert acme.read(READ_AT.replace(tzinfo=UTC)).deliverables[1].state == state


def test_a_hold_ended_by_a_return_to_proposed_is_nobody_s(acme: Acme) -> None:
    acme.plan["cycles"] = [_cycle(deliverables=[_planned("D7", "proposed")], lots=None)]
    acme.hold("D7", "ended", "ada[bot]")
    found = acme.read().deliverables[0]
    assert (found.state, found.holder) == (State.FREE, None)


def test_a_broken_cycle_file_is_said_once_when_the_default_branch_has_it_whole(acme: Acme) -> None:
    acme.plan["cycle"], acme.plan["cycles"] = None, [_cycle("20-a", status=None, start=None)]
    acme.plan["holds"]["cycle"] = "20-a"
    assert acme.unread("cycle") == ["cycle 20-a is unreadable"]
    acme.plan["holds"]["cycle"] = "21-b"  # another file than the broken one: both are said
    assert acme.unread("cycle") == ["cycle 21-b is open on the default branch, not in this checkout", "cycle 20-a is unreadable"]


@pytest.mark.parametrize(("since", "state"), [("2026-01-02T09:00:00Z", State.REVIEW), ("2026-01-02T18:00:00Z", State.PROGRESS)])
def test_a_pull_request_opened_under_the_hold_is_the_cycle_s_even_before_its_start(acme, since, state) -> None:
    acme.hold("D2", "held", "zoe")
    acme.plan["holds"]["deliverables"][-1]["since"] = since
    acme.since = min(acme.since, _local_day(since))
    acme.open = [PullRequest(9, "zoe", False, ("D2",), datetime(2026, 1, 2, 12, tzinfo=UTC), None)]
    assert acme.read(READ_AT.replace(tzinfo=UTC)).deliverables[1].state == state


def test_the_forge_is_asked_from_the_first_hold_so_an_early_merge_is_kept(acme: Acme) -> None:
    acme.hold("D2", "held", "zoe")
    acme.plan["holds"]["deliverables"][-1]["since"] = since = "2026-01-02T09:00:00Z"
    acme.since = _local_day(since)
    opened, merged = datetime(2026, 1, 2, 12, tzinfo=UTC), datetime(2026, 1, 3, 12, tzinfo=UTC)
    acme.merged = [PullRequest(9, "zoe", False, ("D2",), opened, merged)]
    threads = {thread.deliverable: thread for thread in acme.read(READ_AT.replace(tzinfo=UTC)).work.threads}
    assert (threads["D2"].pull_requests, threads["D2"].days_to_merge) == ((9,), 1)


def test_two_cycle_names_that_begin_with_the_same_word_are_two(acme: Acme) -> None:
    acme.plan["cycle"], acme.plan["cycles"] = None, [_cycle("20-a x", status=None, start=None)]
    acme.plan["holds"]["cycle"] = "20-a y"
    assert acme.unread("cycle") == ["cycle 20-a y is open on the default branch, not in this checkout", "cycle 20-a x is unreadable"]
