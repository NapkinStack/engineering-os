"""What was read, when, and what could not be: a line on Overview, the list in the Guide."""

from __future__ import annotations

from datetime import datetime
from html import escape

from .dates import day_label, plural
from .model import Page, Reading, State
from .sources.forge import OPEN
from .tokens import shown

_LAST = {
    "plan": "The plan was",
    "open pull requests": "Open pull requests were",
    "merged pull requests": "Merged pull requests were",
    "issues": "Issues were",
}


def unread_line(page: Page) -> str:
    """The needs have their headline; every other source not read is counted here,
    apart from those whose last values are still shown."""
    lines = []
    count = sum(item.what != "needs" for item in page.unread)
    if count:
        lines.append(f"{plural(count, 'source')} could not be read")
    late = [item for item in page.reads if item.reason is not None]
    if len(late) == 1:
        lines.append(f"{_LAST[late[0].what]} last read {_when(late[0], page.project.read_at)}")
    elif late:
        lines.append(f"{len(late)} sources could not be read again")
    return "\n".join(f'<p class="unread-line"><a href="#sources">{line}</a></p>' for line in lines)


def pulls_unread(page: Page) -> str:
    """Said beside the states when open pull requests were not read and a review could hide under one."""
    if not any(item.what == OPEN for item in page.unread):
        return ""
    if not any(item.state in (State.FREE, State.PROGRESS) for item in page.deliverables):
        return ""
    return (
        '<p class="unread-line">Open pull requests were not read: '
        "a deliverable in review may show as free or in progress.</p>"
    )


def sources(page: Page) -> str:
    """Every source with its time in the live page, else only those not read."""
    items = [_item(item, page.project.read_at) for item in page.reads]
    ledger = shown(page)
    unread = [*page.unread, *page.decisions_unread, *page.versions_unread, *(ledger.unread if ledger else ())]
    items += [f'<li class="unread">{escape(item.what)}: {escape(item.reason)}</li>' for item in unread]
    if not items:
        return "<p>Every source was read.</p>"
    return "<ul>\n" + "\n".join(items) + "\n</ul>"


def _item(item: Reading, now: datetime) -> str:
    when = _when(item, now)
    if item.reason is None:
        return f"<li>{escape(item.what)}: read {when}</li>"
    return f'<li class="unread">{escape(item.what)}: last read {when}, {escape(item.reason)}</li>'


def _when(item: Reading, now: datetime) -> str:
    day = "" if item.at.date() == now.date() else f"on {day_label(item.at)} "
    return f"{day}at {item.at:%H:%M}"
