"""What the rules are given: the open cycle up to now, else the last one that ended."""

import time
from datetime import UTC, date, datetime

import page_builders as build

from napkinstack.status_page import read as read_module
from napkinstack.status_page.model import Unread
from napkinstack.status_page.read import _read_flow, ask_forge
from napkinstack.status_page.sources.forge import Forge, PullRequest
from napkinstack.status_page.sources.plan import Plan
from napkinstack.status_page.sources.records import Records

NOW = datetime(2026, 1, 20, 12, 0, tzinfo=UTC)
OPEN = build.cycle(name="Now", file="3.md", start=date(2026, 1, 15), end=date(2026, 1, 25), length=10)


def _past(number, ended_on):
    return build.past_cycle(
        number,
        name=f"Past {number}",
        file="p.md",
        start=date(2026, 1, 1),
        end=date(2026, 1, 11),
        ended_on=ended_on,
        outcome="shipped",
    )


def _merged(number, *day):
    at = datetime(2026, 1, *day, tzinfo=UTC)
    return PullRequest(number, None, False, ("D1",), at, at)


def _flow(monkeypatch, tmp_path, cycle=None, past=(), forge=None, merged=None):
    asked = []

    def read_merged(root, since):
        asked.append(since)
        return merged, None if merged is not None else Unread("merged pull requests", "no answer")

    monkeypatch.setattr(read_module, "read_merged", read_merged)
    monkeypatch.setattr(
        read_module, "read_records", lambda root: Records(None, {}, (Unread("check records", "none"),))
    )
    monkeypatch.setattr(read_module, "_current", lambda cycles, name: cycle)
    monkeypatch.setattr(read_module, "_first_day", lambda cycle, cycles: cycle.start)
    monkeypatch.setattr(read_module, "_past", lambda cycles: past)
    monkeypatch.setattr(read_module, "read_forge", lambda root, since: forge)
    answer = ask_forge(tmp_path, Plan(None, (), None, None, True, ()))
    return _read_flow(tmp_path, cycle, past, answer, NOW), asked


def _pulls(flow):
    return [item.pulls for item in flow.verdicts[1].findings]


def test_the_open_cycle_uses_the_pull_requests_already_read(monkeypatch, tmp_path):
    forge = Forge((), (_merged(1, 16), _merged(2, 17), _merged(3, 18), _merged(4, 2)), (), ())
    flow, asked = _flow(monkeypatch, tmp_path, OPEN, (_past(2, None),), forge)
    assert (flow.name, flow.first, flow.last, flow.live) == ("Now", OPEN.start, date(2026, 1, 24), True)
    assert _pulls(flow) == [(1, 2, 3)]
    assert asked == []


def test_with_none_open_the_last_ended_cycle_is_read_to_its_last_day_included(monkeypatch, tmp_path):
    merged = (_merged(1, 2), _merged(2, 3), _merged(3, 8, 11), _merged(4, 10))
    past = (_past(1, None), _past(2, date(2026, 1, 8)))
    flow, asked = _flow(monkeypatch, tmp_path, past=past, merged=merged)
    assert (flow.name, flow.last, flow.live) == ("Past 2", date(2026, 1, 8), False)
    assert _pulls(flow) == [(1, 2, 3)]
    assert asked == [date(2026, 1, 1)]


def test_a_planned_end_is_the_day_after_the_last_one(monkeypatch, tmp_path):
    flow, _ = _flow(monkeypatch, tmp_path, past=(_past(2, None),), merged=())
    assert flow.last == date(2026, 1, 10)


def test_no_cycle_reads_nothing_more(monkeypatch, tmp_path):
    assert _flow(monkeypatch, tmp_path) == (None, [])


def test_what_was_not_read_is_none(monkeypatch, tmp_path):
    late = Unread("merged pull requests", "no answer")
    forge = Forge(None, None, None, (Unread("open pull requests", "no answer"), late))
    flow, _ = _flow(monkeypatch, tmp_path, OPEN, forge=forge)
    assert flow.verdicts[1].unread == (late,)
    ended, _ = _flow(monkeypatch, tmp_path, past=(_past(2, None),))
    assert ended.verdicts[1].unread == (late,)
    assert [verdict.findings for verdict in flow.verdicts] == [None, None, None]
    assert flow.verdicts[0].unread == (Unread("check records", "none"),)


def test_each_bound_is_the_midnight_of_its_own_day_across_a_clock_change(monkeypatch, tmp_path):
    monkeypatch.setenv("TZ", "Europe/Paris")
    time.tzset()
    asked = []
    monkeypatch.setattr(read_module, "judge", lambda *given: asked.append(given[-1]) or ())
    summer = build.past_cycle(1, name="Summer", file="p.md", start=date(2025, 7, 1), end=date(2025, 7, 15))
    try:
        _flow(monkeypatch, tmp_path, past=(summer,), merged=())
    finally:
        monkeypatch.undo()
        time.tzset()
    assert [bound.isoformat() for bound in asked[0]] == [
        "2025-07-01T00:00:00+02:00",
        "2025-07-15T00:00:00+02:00",
    ]
