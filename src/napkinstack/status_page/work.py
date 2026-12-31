"""Who worked on what, and when: from holds and pull requests. Pure.

A deliverable still held is its holder's, from the hold's own times. Once delivered, its hold is
the delivery record, which names who recorded it, not who held it: its work then reads from the
pull requests that name it, their authors and their dates. What was not read is `None`, never zero.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, tzinfo

from .model import Deliverable, Lane, State, Thread, Work
from .sources.forge import PullRequest
from .sources.plan import Hold
from .state import DELIVERED

_AT_WORK = timedelta(minutes=10)  # since the last work
_ACTIVE = {"held", "stale"}  # the words of a hold somebody is on


def holders_of(hold: Hold | None) -> tuple[str, ...]:
    """Who holds it now: every agent, else the person; nobody when the hold is not active."""
    if hold is None or hold.state.lower() not in _ACTIVE:
        return ()
    return hold.agents or ((hold.person,) if hold.person else ())


def _key(name: str) -> str:
    """One holder under the hold's spelling and the forge's: `@Grace` is `grace`."""
    return name.lstrip("@").casefold()


def _naming(prs: tuple[PullRequest, ...] | None, ident: str) -> list[PullRequest]:
    return [item for item in prs or () if ident in item.deliverables]


def _thread(
    item: Deliverable,
    hold: Hold | None,
    opened: tuple[PullRequest, ...] | None,
    merged: tuple[PullRequest, ...] | None,
    zone: tzinfo | None,
) -> Thread:
    holders = holders_of(hold)
    active = hold if holders else None
    merges = _naming(merged, item.id)
    every = merges + _naming(opened, item.id)
    ready = [pull for pull in every if not pull.draft]
    if not holders:
        names = {_key(pull.author): pull.author for pull in ready if pull.author}
        holders = tuple(names[key] for key in sorted(names))
    since = active.since if active else None
    starts = [pull.opened_at for pull in every] + ([since] if since else [])
    ends = [pull.merged_at or pull.opened_at for pull in every]
    if active and active.last_worked:
        ends.append(active.last_worked)
    # A delivered one with no merged pull request read has no known first or last work.
    seen = active is not None or item.state not in DELIVERED or bool(merges)
    return Thread(
        deliverable=item.id,
        holders=holders,
        first=_day(min(starts, default=None), zone) if seen else None,
        last=_day(max(ends, default=None), zone) if seen else None,
        pull_requests=tuple(sorted(pull.number for pull in ready)),
        state=item.state,
        days_to_merge=_days_to_merge(since, merges, zone),
    )


def _day(moment: datetime | None, zone: tzinfo | None) -> date | None:
    return None if moment is None else moment.astimezone(zone).date()


def _days_to_merge(since: datetime | None, merges: list[PullRequest], zone: tzinfo | None) -> int | None:
    """Days from the hold to the first merge after it; only a hold still there says when it began."""
    after = [pull.merged_at for pull in merges if since and pull.merged_at and pull.merged_at >= since]
    if since is None or not after:
        return None
    return (min(after).astimezone(zone).date() - since.astimezone(zone).date()).days


def _lane(
    name: str,
    threads: tuple[Thread, ...],
    states: dict[str, State],
    holds: dict[str, Hold] | None,
    opened: list[PullRequest] | None,
    merged: list[PullRequest] | None,
    zone: tzinfo | None,
    now: datetime | None,
) -> Lane:
    """One holder's counts; `opened` and `merged` are the cycle's pull requests."""
    key = _key(name)
    mine = tuple(t.deliverable for t in threads if key in map(_key, t.holders))
    unread = any(states[ident] == State.UNKNOWN for ident in mine)
    held = None if holds is None else [h for h in holds.values() if key in map(_key, holders_of(h))]
    own_open = None if opened is None else [p for p in opened if _key(p.author or "") == key]
    own_merged = None if merged is None else [p for p in merged if _key(p.author or "") == key]
    seen = [h.last_worked for h in held or () if h.last_worked]
    seen += [p.merged_at or p.opened_at for p in (own_open or []) + (own_merged or [])]
    last = max(seen, default=None)
    return Lane(
        holder=name,
        held=None if held is None else len(held),
        delivered=None if merged is None or unread else sum(states[ident] in DELIVERED for ident in mine),
        opened=None if own_open is None else sum(not p.draft for p in own_open),
        merged=None if own_merged is None else len(own_merged),
        last_work=_day(last, zone),
        deliverables=mine,
        at_work=now is not None and last is not None and now - last < _AT_WORK,
    )


def build_work(
    deliverables: tuple[Deliverable, ...],
    holds: tuple[Hold, ...] | None,
    opened: tuple[PullRequest, ...] | None,
    merged: tuple[PullRequest, ...] | None,
    zone: tzinfo | None,
    now: datetime | None = None,
) -> Work:
    """The threads of the cycle's deliverables that show work, and one lane per holder; `now`,
    in the live page, says who is at work."""
    states = {item.id: item.state for item in deliverables}
    by_id = None if holds is None else {h.id: h for h in reversed(holds) if h.id in states}
    threads = tuple(
        thread
        for item in deliverables
        if (thread := _thread(item, (by_id or {}).get(item.id), opened, merged, zone))
        and (thread.holders or thread.first or thread.last or item.state in DELIVERED)
    )
    open_ours, merged_ours = (
        None if prs is None else [p for p in prs if states.keys() & set(p.deliverables)]
        for prs in (opened, merged)
    )
    names: dict[str, str] = {}
    authors = [p.author for prs in (open_ours, merged_ours) for p in prs or () if p.author and not p.draft]
    for name in [n for t in threads for n in t.holders] + authors:
        names.setdefault(_key(name), name)
    lanes = tuple(
        _lane(names[key], threads, states, by_id, open_ours, merged_ours, zone, now) for key in sorted(names)
    )
    return Work(lanes=lanes, threads=threads)
