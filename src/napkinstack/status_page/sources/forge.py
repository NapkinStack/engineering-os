"""Read pull requests and issues from the project's forge, through the engine's own access to it."""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from napkinstack import board, hold, project, settings
from napkinstack.pull_request import delivered

from ..model import Unread

OPEN = "open pull requests"  # what a problem of theirs names
MERGED = "merged pull requests"
ISSUES = "issues"

Access = tuple[str, str, str]  # the API, owner/name, the token


@dataclass(frozen=True)
class PullRequest:
    number: int
    author: str | None
    draft: bool
    deliverables: tuple[str, ...]
    opened_at: datetime
    merged_at: datetime | None


@dataclass(frozen=True)
class Issue:
    number: int
    deliverable: str
    cycle: int | None = None  # the cycle its milestone shows; an identifier may serve in several


@dataclass(frozen=True)
class Forge:
    open: tuple[PullRequest, ...] | None
    merged: tuple[PullRequest, ...] | None
    issues: tuple[Issue, ...] | None
    unread: tuple[Unread, ...]


class _Bad(Exception):
    """One entry does not have the shape the forge documents."""


def _required(entry: dict[str, Any], key: str) -> Any:
    if key not in entry:
        raise _Bad(f"missing field: {key}")
    return entry[key]


def _number(entry: dict[str, Any]) -> int:
    value = _required(entry, "number")
    if type(value) is not int or value < 1:
        raise _Bad("field number is not a positive integer")
    return value


def _body(entry: dict[str, Any]) -> str:
    """The description; the forge says null for one left empty."""
    value = _required(entry, "body")
    if value is not None and not isinstance(value, str):
        raise _Bad("field body is not a string or null")
    return value or ""


def _datetime(entry: dict[str, Any], key: str) -> datetime:
    value = _required(entry, key)
    if not isinstance(value, str):
        raise _Bad(f"field {key} is not a string")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise _Bad(f"field {key} is not a date") from None
    if parsed.tzinfo is None:
        raise _Bad(f"field {key} has no time zone")
    return parsed


def _author(entry: dict[str, Any]) -> str | None:
    """The author's name on the forge, an App's with its `[bot]`; none for a deleted account."""
    value = _required(entry, "user")
    if value is None:
        return None
    if not isinstance(value, dict):
        raise _Bad("field user is not an object or null")
    login = value.get("login")
    if login is not None and not isinstance(login, str):
        raise _Bad("field user login is not a string")
    return login or None


def _cycle(entry: dict[str, Any]) -> int | None:
    """The cycle of the board's milestone the issue is in; none in no milestone, or a person's own."""
    milestone = entry.get("milestone")
    if milestone is None:
        return None
    text = milestone.get("description") if isinstance(milestone, dict) else milestone
    if not isinstance(milestone, dict) or not (text is None or isinstance(text, str)):
        raise _Bad("field milestone is not an object with a description")
    found = board.MARKER.search(text or "")
    return int(found[2]) if found and found[1] == "cycle" and re.fullmatch("[0-9]{1,9}", found[2]) else None


def _checked_issue(entry: dict[str, Any]) -> dict[str, Any]:
    """The entry, once every field the board's own functions read has the shape they expect."""
    for check in (_number, _body, _author, _cycle):
        check(entry)
    association = entry.get("author_association")
    if association is not None and not isinstance(association, str):
        raise _Bad("field author_association is not a string")
    return entry


def _pull_request(entry: dict[str, Any]) -> PullRequest:
    draft = _required(entry, "draft")
    if not isinstance(draft, bool):
        raise _Bad("field draft is not a boolean")
    return PullRequest(
        number=_number(entry),
        author=_author(entry),
        draft=draft,
        deliverables=tuple(delivered(_body(entry))),
        opened_at=_datetime(entry, "created_at"),
        merged_at=None if _required(entry, "merged_at") is None else _datetime(entry, "merged_at"),
    )


def access(root: Path) -> Access | None:
    """The engine's access to the project's forge: the environment's token, else, for a person, their
    own gh login. An agent's session never takes a person's login."""
    name = hold.remote(root)
    found = hold._forge(root, name)
    if found or os.environ.get("NSTACK_AGENT") or project.forge(root) != "github":
        return found
    return hold._forge(root, name, settings._gh_token())


def _no_access(root: Path) -> str:
    name = project.forge(root)
    return f"forge {name}" if name != "github" else "no GitHub remote, or no token"


def _read[T](what: str, read: Callable[[], tuple[T, ...]]) -> tuple[tuple[T, ...] | None, Unread | None]:
    """One part of the forge; its failure is said, and costs that part alone."""
    try:
        return read(), None
    except (hold.Refused, _Bad) as error:
        return None, Unread(what=what, reason=str(error))


def _sorted(entries: list[dict[str, Any]]) -> tuple[PullRequest, ...]:
    """By number, each once: one updated while the pages are read moves, and another comes twice."""
    found = {item.number: item for item in map(_pull_request, entries)}
    return tuple(found[number] for number in sorted(found))


def _merged(forge: Access, since: date) -> tuple[PullRequest, ...]:
    """Merged on `since` or later, a day starting at midnight where the page is read. A merge updates
    its pull request: past the first one last updated before that, none was merged since."""
    start = datetime.combine(since, time()).astimezone()

    def older(entry: dict[str, Any]) -> bool:
        return _datetime(entry, "updated_at") < start

    closed = board._pages(forge, "/pulls?state=closed&sort=updated&direction=desc", older)
    return tuple(item for item in _sorted(closed) if item.merged_at and item.merged_at >= start)


def _issues(forge: Access) -> tuple[Issue, ...]:
    """The issues the board made, one for each deliverable: the engine says which are its own."""
    listed = board._pages(forge, "/issues?state=all&labels=deliverable")
    entries = [_checked_issue(item) for item in listed if "pull_request" not in item]
    own = board._own([item for item in entries if board._by_a_writer(item)], "body", "deliverable")
    found = (Issue(_number(item), ident, _cycle(item)) for ident, item in own.items())
    return tuple(sorted(found, key=lambda issue: issue.number))


def read_merged(root: Path, since: date) -> tuple[tuple[PullRequest, ...] | None, Unread | None]:
    forge = access(root)
    if forge is None:
        return None, Unread(what=MERGED, reason=_no_access(root))
    return _read(MERGED, lambda: _merged(forge, since))


def read_forge(root: Path, since: date) -> Forge:
    """The open and merged pull requests and the deliverables' issues; failures stay per part."""
    forge = access(root)
    if forge is None:
        reason = _no_access(root)
        return Forge(None, None, None, tuple(Unread(what=what, reason=reason) for what in (OPEN, MERGED, ISSUES)))
    opened, open_unread = _read(OPEN, lambda: _sorted(board._pages(forge, "/pulls?state=open")))
    merged, merged_unread = _read(MERGED, lambda: _merged(forge, since))
    issues, issues_unread = _read(ISSUES, lambda: _issues(forge))
    unread = tuple(item for item in (open_unread, merged_unread, issues_unread) if item is not None)
    return Forge(open=opened, merged=merged, issues=issues, unread=unread)
