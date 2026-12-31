"""Deliverable lines in free text: `Deliverable: D12`, once each, in order."""

from __future__ import annotations

import re

_DELIVERABLE = re.compile(r"^Deliverable:[ \t]*(D[1-9][0-9]*(?:[ \t]*,[ \t]*D[1-9][0-9]*)*)\b", re.I | re.M)


def named_deliverables(text: str) -> tuple[str, ...]:
    """The deliverable ids named by `Deliverable:` lines, uppercased and deduplicated."""
    return tuple(
        dict.fromkeys(
            name.strip().upper() for match in _DELIVERABLE.findall(text) for name in match.split(",")
        )
    )
