"""Read pull requests and issues from the forge through its command (GitHub first)."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from ..model import Unread
from .deliverable_lines import named_deliverables

_PR_FIELDS = "number,author,isDraft,body,createdAt,mergedAt"
MERGED = "merged pull requests"  # what a problem of theirs names
_MARKER = re.compile(r"<!--\s*nstack:deliverable\s+(D[1-9][0-9]*)\s*-->")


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


@dataclass(frozen=True)
class Forge:
    open: tuple[PullRequest, ...] | None
    merged: tuple[PullRequest, ...] | None
    issues: tuple[Issue, ...] | None
    unread: tuple[Unread, ...]


class _Bad(Exception):
    """One entry does not have the shape the forge was asked for."""


def _required(entry: dict[str, Any], key: str) -> Any:
    if key not in entry:
        raise _Bad(f"missing field: {key}")
    return entry[key]


def _number(value: Any) -> int:
    if type(value) is not int or value < 1:
        raise _Bad("field number is not a positive integer")
    return value


def _datetime(value: Any, field: str) -> datetime:
    if not isinstance(value, str):
        raise _Bad(f"field {field} is not a string")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise _Bad(f"field {field} is not a date") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise _Bad(f"field {field} has no time zone")
    return parsed


def _author(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise _Bad("field author is not an object or null")
    login = value.get("login")
    if login is not None and not isinstance(login, str):
        raise _Bad("field author login is not a string")
    if not login:
        return None
    if login.startswith("app/"):
        name = login[4:]
        return f"{name}[bot]" if name else None
    return login


def _pull_request(entry: Any) -> PullRequest:
    if not isinstance(entry, dict):
        raise _Bad("entry is not an object")
    draft = _required(entry, "isDraft")
    if not isinstance(draft, bool):
        raise _Bad("field isDraft is not a boolean")
    body = _required(entry, "body")
    if not isinstance(body, str):
        raise _Bad("field body is not a string")
    merged = _required(entry, "mergedAt")
    return PullRequest(
        number=_number(_required(entry, "number")),
        author=_author(_required(entry, "author")),
        draft=draft,
        deliverables=named_deliverables(body),
        opened_at=_datetime(_required(entry, "createdAt"), "createdAt"),
        merged_at=None if merged is None else _datetime(merged, "mergedAt"),
    )


def _issue(entry: Any) -> Issue | None:
    if not isinstance(entry, dict):
        raise _Bad("entry is not an object")
    number = _number(_required(entry, "number"))
    body = _required(entry, "body")
    if not isinstance(body, str):
        raise _Bad("field body is not a string")
    match = _MARKER.search(body)
    if match is None:
        return None
    return Issue(number=number, deliverable=match.group(1).upper())


def _fetch(
    root: Path, command: str, args: tuple[str, ...], what: str
) -> tuple[list[Any] | None, Unread | None]:
    try:
        result = subprocess.run(
            [command, *args],
            cwd=root,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return None, Unread(what=what, reason="forge command timed out")
    except OSError:
        return None, Unread(what=what, reason="forge command unavailable")
    if result.returncode != 0:
        return None, Unread(what=what, reason="forge command failed")
    try:
        data = json.loads(result.stdout)
    except (ValueError, RecursionError):
        return None, Unread(what=what, reason="forge response is not valid JSON")
    if not isinstance(data, list):
        return None, Unread(what=what, reason="forge response is not a list")
    if len(data) >= 1000:
        return None, Unread(
            what=what, reason="forge response has at least 1000 results; the list may be truncated"
        )
    if any(not isinstance(entry, dict) for entry in data):
        return None, Unread(what=what, reason="forge response contains a non-object entry")
    return data, None


def _read_prs(
    root: Path, command: str, args: tuple[str, ...], what: str
) -> tuple[tuple[PullRequest, ...] | None, Unread | None]:
    data, unread = _fetch(root, command, args, what)
    if data is None:
        return None, unread
    try:
        parsed = tuple(sorted((_pull_request(entry) for entry in data), key=lambda item: item.number))
    except _Bad as exc:
        return None, Unread(what=what, reason=str(exc))
    return parsed, None


def _read_issues(
    root: Path, command: str, args: tuple[str, ...]
) -> tuple[tuple[Issue, ...] | None, Unread | None]:
    data, unread = _fetch(root, command, args, "issues")
    if data is None:
        return None, unread
    try:
        parsed = tuple(
            sorted(
                (issue for entry in data if (issue := _issue(entry)) is not None),
                key=lambda item: item.number,
            )
        )
    except _Bad as exc:
        return None, Unread(what="issues", reason=str(exc))
    return parsed, None


def read_merged(
    root: Path, since: date, command: str
) -> tuple[tuple[PullRequest, ...] | None, Unread | None]:
    return _read_prs(
        root,
        command,
        (
            "pr",
            "list",
            "--state",
            "merged",
            "--search",
            f"merged:>={since.isoformat()}",
            "--limit",
            "1000",
            "--json",
            _PR_FIELDS,
        ),
        MERGED,
    )


def read_forge(root: Path, since: date, command: str = "gh") -> Forge:
    """Read open and merged pull requests and deliverable issues; failures stay per part."""
    open_prs, open_unread = _read_prs(
        root,
        command,
        ("pr", "list", "--state", "open", "--limit", "1000", "--json", _PR_FIELDS),
        "open pull requests",
    )
    merged_prs, merged_unread = read_merged(root, since, command)
    issues, issues_unread = _read_issues(
        root,
        command,
        (
            "issue",
            "list",
            "--state",
            "all",
            "--label",
            "deliverable",
            "--limit",
            "1000",
            "--json",
            "number,body",
        ),
    )
    unread = tuple(item for item in (open_unread, merged_unread, issues_unread) if item is not None)
    return Forge(open=open_prs, merged=merged_prs, issues=issues, unread=unread)
