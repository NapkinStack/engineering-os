"""Read which nstack the project records, which one runs, and what each version changed."""

from __future__ import annotations

import re
from datetime import date
from functools import cache
from pathlib import Path

from napkinstack import project, provenance

from ..model import Release, Unread, Versions

# Shipped in the package: no network, and the same answer each time.
CHANGELOG = Path(project.__file__).with_name("CHANGELOG.md")
# What a version's first sentences open with, "D431: " or "D469 to D472: ".
_OPENS = re.compile(r"(?:^|(?<=\. ))(?:D\d+(?:, | and | to )?)+: (\S)")


def read_versions(root: Path) -> tuple[Versions, tuple[Unread, ...]]:
    releases = _releases(CHANGELOG)
    unread = () if releases else (Unread("nstack's CHANGELOG", "not found beside the engine"),)
    _, origin = provenance.engine()
    return Versions(provenance.recorded(root), f"v{provenance.version()}", origin is None, releases), unread


@cache
def _releases(path: Path) -> tuple[Release, ...]:
    """Once per run: the file is the engine's own, and the live page reads every few seconds."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ()
    return tuple(_release(*one) for one in project.sections(text))


def _release(title: str, lead: str, parts: dict[str, str]) -> Release:
    name, _, day = title.partition(" — ")
    try:
        on = date.fromisoformat(day.strip())
    except ValueError:
        on = None
    first = _OPENS.sub(lambda found: found[1].upper(), " ".join(lead.partition("\n\n")[0].split()))
    said = (parts.get(head, "") for head in ("In the engine", "In your project", "Migration"))
    return Release(name, on, project.without_records(first), *map(project.without_records, said))
