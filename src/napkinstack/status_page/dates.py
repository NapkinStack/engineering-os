"""Days and counted words as the page writes them.

Month names are in English whatever the system locale says.
"""

from __future__ import annotations

from datetime import date

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def day_label(day: date, *, year: bool = True) -> str:
    """One day: "1 Dec 2026", or "1 Dec" without the year."""
    label = f"{day.day} {MONTHS[day.month - 1]}"
    return f"{label} {day.year}" if year else label


def plural(count: int, word: str) -> str:
    """A counted word: "1 day", "2 days"."""
    return f"{count} {word}" if count == 1 else f"{count} {word}s"
