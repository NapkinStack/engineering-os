"""The cycle as a stack of paper sheets, one per deliverable, the delivered ones at the bottom.

Decorative: the state rows beside it say the same in words. Its sheets are placed by
computed attributes and painted by the sheet's classes. A wholly delivered stack holds
the final frame of its celebration: the check on the top sheet.
"""

from __future__ import annotations

from math import ceil

from .model import Deliverable, State
from .state import APART, DELIVERED

# Bottom to top: the class of a group and the states it holds.
_GROUPS = (
    ("done", DELIVERED),
    ("review", {State.REVIEW}),
    ("progress", {State.PROGRESS}),
    ("free", {State.FREE}),
    ("unknown", {State.UNKNOWN}),
)

# A sheet seen three quarters: half its width and half its depth.
_HALF = 62
_DEEP = 22
_CENTRE = 64
# What the pile rises by, all pitches together: 150px high at most with its top sheet.
_RISE = 100.0
_PITCH = 5.0
_SHEETS = 40  # over it, one block per state
_LEAST = 4.0
# A sheet stands a little off the one below, the same way at every reading.
_SHIFT = (0, 2, -1, 1)
_BANDS = 8  # of the celebration's wave


def stack(deliverables: tuple[Deliverable, ...]) -> str:
    """The drawing, or nothing when no deliverable counts."""
    states = [item.state for item in deliverables if item.state not in APART]
    if not states:
        return ""
    counts = [(name, sum(state in held for state in states)) for name, held in _GROUPS]
    present = [(name, count) for name, count in counts if count]
    finished = all(state in DELIVERED for state in states)
    total = len(states)
    if total > _SHEETS:
        height, groups = _blocks(present, total, finished)
    else:
        height, groups = _sheets(present, total, finished)
    return (
        f'<svg class="stack" aria-hidden="true" viewBox="0 0 128 {height}" width="128" height="{height}">'
        f"{groups}</svg>"
    )


def _sheets(present: list[tuple[str, int]], total: int, finished: bool) -> tuple[int, str]:
    pitch = min(_PITCH, _RISE / total)
    height = ceil(2 * _DEEP + pitch * (total - 1) + 2)
    bands = min(_BANDS, total)
    groups, rank = "", 0
    for name, count in present:
        drawn: dict[int, str] = {}
        for _ in range(count):
            x, y = _CENTRE + _SHIFT[rank % len(_SHIFT)], height - 1 - 2 * _DEEP - rank * pitch
            sheet = f'<path class="sheet" d="{_face(x, y)}"/>'
            if finished and rank == total - 1:
                sheet = _top(x, y, sheet)
            band = rank * bands // total
            drawn[band] = drawn.get(band, "") + sheet
            rank += 1
        inside = "".join(
            f'<g class="band b{band}">{sheets}</g>' if finished else sheets for band, sheets in drawn.items()
        )
        groups += f'<g class="{name}">{inside}</g>'
    return height, groups


def _blocks(present: list[tuple[str, int]], total: int, finished: bool) -> tuple[int, str]:
    height = ceil(2 * _DEEP + _RISE + 2)
    groups, base = "", height - 1.0
    for (name, _), tall in zip(present, _heights([count for _, count in present], total), strict=True):
        base -= tall
        y = base - 2 * _DEEP
        # The outline of the block, then the two near edges of its upper face.
        drawn = (
            f'<path class="block" d="M{_CENTRE - _HALF} {_px(y + _DEEP)}l{_HALF} {-_DEEP}l{_HALF} {_DEEP}'
            f'v{_px(tall)}l{-_HALF} {_DEEP}l{-_HALF} {-_DEEP}z"/>'
            f'<path class="block" d="M{_CENTRE - _HALF} {_px(y + _DEEP)}l{_HALF} {_DEEP}l{_HALF} {-_DEEP}"/>'
        )
        if finished:
            drawn = f'<g class="band b0">{drawn}{_top(_CENTRE, y, "")}</g>'
        groups += f'<g class="{name}">{drawn}</g>'
    return height, groups


def _heights(counts: list[int], total: int) -> list[float]:
    """Each block's share of the rise; a share under `_LEAST` takes it from the others."""
    small: set[int] = set()
    while True:
        left = _RISE - _LEAST * len(small)
        rest = sum(count for at, count in enumerate(counts) if at not in small)
        heights = [_LEAST if at in small else left * count / rest for at, count in enumerate(counts)]
        under = {at for at, tall in enumerate(heights) if tall < _LEAST}
        if not under:
            return heights
        small |= under


def _face(x: float, y: float) -> str:
    """The parallelogram of one sheet, from its far corner."""
    return f"M{_px(x)} {_px(y)}l{_HALF} {_DEEP}l{-_HALF} {_DEEP}l{-_HALF} {-_DEEP}z"


def _top(x: float, y: float, sheet: str) -> str:
    """The top sheet of a delivered pile: its pen mark, which the celebration fades, and its check."""
    mark = (
        f"M{_px(x - 12)} {_px(y + 19)}c7-5 10-6 15-7 6 3 9 4 13 8-6 3-9 5-14 7-6-2-9-4-14-8"
        f"M{_px(x - 12)} {_px(y + 24)}c5 3 9 5 14 7 5-2 9-4 14-7"
    )
    check = f"M{_px(x - 14)} {_px(y + 21)}c5 2 8 5 10 8 6-8 13-13 22-16"
    return f'<g class="top">{sheet}<path class="mark" d="{mark}"/><path class="check" d="{check}"/></g>'


def _px(value: float) -> str:
    return f"{round(value, 3):g}"
