"""A source that stops answering keeps what it said last, part by part, and the page says since when."""

from dataclasses import replace
from datetime import UTC, date, datetime

import page_builders as build
import pytest

from napkinstack.status_page.kept import answered, keep_forge, keep_plan
from napkinstack.status_page.model import Need, Reading, Unread
from napkinstack.status_page.read import ForgeAnswer
from napkinstack.status_page.render import render
from napkinstack.status_page.sources.forge import MERGED, Forge, Issue, PullRequest
from napkinstack.status_page.sources.plan import Hold, Plan
from napkinstack.status_page.sources.plan_cycles import Cycle

DAY = datetime(2026, 1, 7, tzinfo=UTC)
NOW = build.project(read_at=DAY.replace(day=8, hour=19))
PLAN = Plan("one", (), None, None, True, ())
FAILED = Unread("plan", "plan command failed")
NO_OPEN, NO_MERGED, NO_ISSUES = (
    Unread(what, "no answer") for what in ("open pull requests", MERGED, "issues")
)
PULL = PullRequest(1, None, False, ("D1",), DAY, None)


def _forge(opened, merged, issues, *unread) -> ForgeAnswer:
    said = tuple(item for item in unread if item.what == MERGED)
    return ForgeAnswer(Forge(opened, merged, issues, unread), merged, said)


FULL = _forge((PULL,), (PULL,), (Issue(2, "D1"),))


def test_a_plan_that_fails_stays_the_last_one_read() -> None:
    assert keep_plan((PLAN, None), (None, FAILED)) == ((PLAN, None), (FAILED,))
    assert keep_plan((None, FAILED), (None, FAILED)) == ((None, FAILED), ())
    assert keep_plan((None, FAILED), (PLAN, None)) == ((PLAN, None), ())


CYCLE = Cycle(1, "one", "", None, "accepted", date(2026, 1, 1), date(2026, 1, 9), None, None, (), (), None)
WHOLE = replace(PLAN, cycles=(CYCLE,), needs=(Need("a"),), holds=(Hold("D1", "held", None, (), ()),))


@pytest.mark.parametrize(("part", "what"), [("needs", "needs"), ("holds", "holds"), ("cycles", "cycle")])
def test_a_part_the_plan_could_not_read_is_kept_and_said_late(part, what) -> None:
    lost, other = Unread(what, "no answer"), Unread("past cycles", "seven")
    now = replace(WHOLE, **{part: () if part == "cycles" else None}, unread=(lost, other))
    kept = replace(WHOLE, unread=(other,))
    assert keep_plan((WHOLE, None), (now, None)) == ((kept, None), (Unread("plan", f"{what}: no answer"),))
    elsewhere = replace(now, cycle="two")
    assert keep_plan((WHOLE, None), (elsewhere, None)) == ((elsewhere, None), ()), "of another cycle"


def test_two_parts_lost_at_once_are_both_said() -> None:
    lost = Unread("needs", "no answer"), Unread("holds", "refused")
    late = keep_plan((WHOLE, None), (replace(WHOLE, needs=None, holds=None, unread=lost), None))[1]
    assert late == (Unread("plan", "needs: no answer; holds: refused"),)


def test_a_part_the_plan_says_is_empty_is_not_kept() -> None:
    now = replace(WHOLE, needs=None, holds=None)  # as a project no longer framed says it
    assert keep_plan((WHOLE, None), (now, None)) == ((now, None), ())


@pytest.mark.parametrize(
    ("now", "shown", "late"),
    [
        (_forge(None, None, None, NO_OPEN, NO_MERGED, NO_ISSUES), FULL, (NO_OPEN, NO_MERGED, NO_ISSUES)),
        (_forge(None, (), (), NO_OPEN), _forge((PULL,), (), ()), (NO_OPEN,)),
        (_forge((), None, (), NO_MERGED), _forge((), (PULL,), ()), (NO_MERGED,)),
        (_forge((), (), ()), _forge((), (), ()), ()),
    ],
)
def test_each_part_of_the_forge_is_kept_alone(now, shown, late) -> None:
    assert keep_forge(FULL, now) == (shown, late)


def test_a_part_never_read_stays_not_read() -> None:
    before, now = _forge((PULL,), (), None, NO_ISSUES), _forge(None, (), None, NO_OPEN, NO_ISSUES)
    assert keep_forge(before, now) == (_forge((PULL,), (), None, NO_ISSUES), (NO_OPEN,))
    assert answered(before) == ("open pull requests", MERGED)


def test_the_merges_of_an_ended_cycle_are_kept_too() -> None:
    before, now = ForgeAnswer(None, (PULL,)), ForgeAnswer(None, None, (NO_MERGED,))
    assert keep_forge(before, now) == (before, (NO_MERGED,))
    assert (answered(before), answered(now)) == ((MERGED,), ())


def _said(*reads: Reading, unread: tuple[Unread, ...] = ()) -> str:
    return render(build.page(project=NOW, reads=reads, unread=unread))


def test_the_page_says_when_each_was_read_and_why_not_since() -> None:
    fresh = Reading("plan", DAY.replace(day=8, hour=18, minute=59))
    late = Reading("open pull requests", DAY.replace(day=8, hour=18, minute=41), "no <answer>")
    html = _said(fresh, late)
    assert '<a href="#sources">Open pull requests were last read at 18:41</a>' in html
    assert "<li>plan: read at 18:59</li>" in html
    assert '<li class="unread">open pull requests: last read at 18:41, no &lt;answer&gt;</li>' in html
    assert "Every source was read" not in html


def test_another_day_is_named_and_several_are_counted() -> None:
    late = Reading("plan", DAY.replace(hour=23, minute=5), "plan command failed")
    assert ">The plan was last read on 7 Jan 2026 at 23:05</a>" in _said(late)
    html = _said(late, Reading("issues", DAY, "no answer"), unread=(NO_OPEN,))
    assert ">2 sources could not be read again</a>" in html
    assert ">1 source could not be read</a>" in html


def test_a_page_with_no_reading_times_says_what_it_always_said() -> None:
    html = _said()
    assert "<p>Every source was read.</p>" in html
    assert "read at" not in html
