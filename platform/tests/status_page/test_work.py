"""`work.py`: who worked on what and when, from holds and pull requests."""

from datetime import UTC, date, datetime, timedelta, timezone

import page_builders
import pytest

from napkinstack.status_page.model import State
from napkinstack.status_page.sources.forge import PullRequest
from napkinstack.status_page.sources.plan import Hold
from napkinstack.status_page.work import build_work


def at(day, hour=12):
    return datetime(2026, 1, day, hour, tzinfo=UTC)


def item(ident, state):
    return page_builders.deliverable(ident, state)


def held(ident, agent="ada[bot]", since=5, last=7, state="held"):
    return Hold(ident, state, "grace", (agent,), (), at(since) if since else None, at(last) if last else None)


def pr(number, ident, author="ada[bot]", opened=6, merged=None, draft=False):
    return PullRequest(number, author, draft, (ident,), at(opened), at(merged) if merged else None)


def build(items, holds=(), opened=(), merged=()):
    return build_work(tuple(items), holds, opened, merged, UTC)


def test_a_held_deliverable_runs_from_the_hold_to_the_last_work():
    found = build([item("D1", "progress")], holds=(held("D1"),))
    assert found.threads == (
        page_builders.thread("D1", holders=("ada[bot]",), first=date(2026, 1, 5), last=date(2026, 1, 7)),
    )
    assert found.lanes == (page_builders.lane("ada[bot]", ("D1",), held=1, last_work=date(2026, 1, 7)),)


def test_a_delivered_deliverable_reads_from_its_pull_requests_never_from_the_record():
    """The hold of a delivered one is the delivery record: it names who recorded it."""
    record = Hold("D1", "delivered", "rex", ("rex[bot]",), (9,), at(20), at(20))
    found = build([item("D1", "done")], holds=(record,), merged=(pr(9, "D1", opened=5, merged=8),))
    assert found.threads == (
        page_builders.thread(
            "D1",
            holders=("ada[bot]",),
            first=date(2026, 1, 5),
            last=date(2026, 1, 8),
            pull_requests=(9,),
            state=State.DONE,
        ),
    )
    assert found.lanes == (
        page_builders.lane("ada[bot]", ("D1",), delivered=1, merged=1, last_work=date(2026, 1, 8)),
    )


def test_a_delivered_deliverable_with_no_pull_request_has_no_holder_and_no_date():
    found = build([item("D1", "accepted")])
    assert found.threads == (page_builders.thread("D1", first=None, last=None, state=State.ACCEPTED),)
    assert found.lanes == ()


def test_days_to_merge_count_from_the_hold_of_a_deliverable_still_held():
    found = build([item("D1", "progress")], holds=(held("D1", since=5),), merged=(pr(9, "D1", merged=8),))
    assert found.threads[0].days_to_merge == 3
    assert found.threads[0].state == State.PROGRESS


def test_a_merge_before_the_hold_gives_no_days():
    found = build(
        [item("D1", "progress")],
        holds=(held("D1", since=9, last=9),),
        merged=(pr(4, "D1", opened=5, merged=6),),
    )
    assert found.threads[0].days_to_merge is None


def test_one_day_of_work_starts_and_ends_that_day():
    found = build([item("D1", "progress")], holds=(held("D1", since=5, last=5),))
    assert (found.threads[0].first, found.threads[0].last) == (date(2026, 1, 5), date(2026, 1, 5))


def test_a_date_the_hold_does_not_give_stays_unread():
    found = build([item("D1", "progress")], holds=(held("D1", since=None, last=7),))
    assert (found.threads[0].first, found.threads[0].last) == (None, date(2026, 1, 7))


def test_days_are_those_of_the_reading_zone():
    late = Hold("D1", "held", None, ("ada[bot]",), (), at(5, 23), at(5, 23))
    found = build_work((item("D1", "progress"),), (late,), (), (), timezone(timedelta(hours=2)))
    assert found.threads[0].first == date(2026, 1, 6)


def test_a_person_and_the_same_login_on_a_pull_request_are_one_lane():
    hold = Hold("D1", "stale", "@Grace", (), (), at(5), at(6))
    found = build([item("D1", "progress")], holds=(hold,), opened=(pr(3, "D1", author="grace"),))
    assert [lane.holder for lane in found.lanes] == ["@Grace"]
    assert (found.lanes[0].held, found.lanes[0].opened) == (1, 1)


def test_two_authors_of_one_deliverable_both_carry_it():
    found = build(
        [item("D1", "done")],
        merged=(pr(1, "D1", merged=6), pr(2, "D1", author="bo", opened=7, merged=9)),
    )
    assert found.threads[0].holders == ("ada[bot]", "bo")
    assert [(lane.holder, lane.delivered, lane.merged, lane.last_work) for lane in found.lanes] == [
        ("ada[bot]", 1, 1, date(2026, 1, 6)),
        ("bo", 1, 1, date(2026, 1, 9)),
    ]


def test_a_draft_is_no_open_pull_request_but_is_work_seen():
    found = build(
        [item("D1", "progress")], holds=(held("D1", since=8, last=8),), opened=(pr(3, "D1", draft=True),)
    )
    assert found.threads[0].first == date(2026, 1, 6)
    assert found.threads[0].pull_requests == ()
    assert found.lanes[0].opened == 0


def test_a_pull_request_of_no_deliverable_of_the_cycle_is_not_counted():
    found = build([item("D1", "free")], merged=(pr(3, "D99", merged=8),))
    assert (found.lanes, found.threads) == ((), ())


@pytest.mark.parametrize(
    ("holds", "opened", "merged", "expected"),
    [
        (None, (), (), (None, 0, 0, 0)),
        ((), None, (), (0, 0, None, 0)),
        ((), (), None, (0, None, 0, None)),
    ],
)
def test_what_was_not_read_is_never_zero(holds, opened, merged, expected):
    open_pr = (pr(3, "D1"),) if opened is not None else None
    merged_pr = (pr(4, "D2", merged=8),) if merged is not None else None
    held_of = holds if holds is None else (held("D3"),)
    found = build_work(
        (item("D1", "review"), item("D2", "done"), item("D3", "progress")), held_of, open_pr, merged_pr, UTC
    )
    lane = found.lanes[0]
    got = (lane.held, lane.delivered, lane.opened, lane.merged)
    assert [value is None for value in got] == [value is None for value in expected]


def test_the_state_not_read_says_neither_merged_nor_not():
    found = build([item("D1", "unknown")], holds=(held("D1"),))
    assert found.threads[0].state == State.UNKNOWN
    assert found.lanes[0].delivered is None


def test_every_agent_of_a_hold_carries_it():
    hold = Hold("D1", "held", "grace", ("ada[bot]", "zed[bot]"), (), at(5), at(7))
    found = build([item("D1", "progress")], holds=(hold,))
    assert found.threads[0].holders == ("ada[bot]", "zed[bot]")
    assert [(lane.holder, lane.held) for lane in found.lanes] == [("ada[bot]", 1), ("zed[bot]", 1)]


@pytest.mark.parametrize(("minutes", "said"), [(9, True), (10, False)])
def test_at_work_is_a_last_work_of_less_than_ten_minutes_and_only_when_asked(minutes, said):
    items, holds = (item("D1", "progress"),), (held("D1"),)
    now = at(7) + timedelta(minutes=minutes)
    assert build_work(items, holds, (), (), UTC, now=now).lanes[0].at_work is said
    assert build_work(items, holds, (), (), UTC).lanes[0].at_work is False
