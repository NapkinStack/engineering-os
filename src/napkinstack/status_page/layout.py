"""Where each lot stands on the map: columns by depth, rows centred, ports on the card edges.

Numbers only, no HTML, no colour. The rules are the spec's "Order of the cards" and "Ports".
Pure and deterministic: the same lots give the same map.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .model import Lot
from .state import depths

CARD_W = 176
CARD_H = 104
COL_GAP = 48
ROW_PITCH = 120
PORT_SPAN = 72
PORT_GAP = 10
PASSES = 4  # sweeps: four, each left to right then right to left

Point = tuple[float, float]


@dataclass(frozen=True)
class Link:
    """One edge of the map, drawn as a straight line from `start` to `end`."""

    before: str
    after: str
    start: Point  # right edge of `before`
    end: Point  # left edge of `after`
    jumps: bool  # true when the link skips at least one column


@dataclass(frozen=True)
class Map:
    """The whole map: size to the card edges, one card corner per lot, one link per pair."""

    width: int
    height: int
    cards: dict[str, Point]  # top-left corner of each lot's card
    links: tuple[Link, ...]


def place(lots: tuple[Lot, ...]) -> Map:
    """The map of the lots, pure and deterministic; an empty map without a lot."""
    ordered = tuple(lots)
    if not ordered:
        return Map(0, 0, {}, ())
    depth = depths(ordered)
    columns = _columns(ordered, depth)
    pairs = _pairs(ordered)
    ordered_columns = _passes(columns, pairs)
    height = max(len(column) * ROW_PITCH for column in ordered_columns) - (ROW_PITCH - CARD_H)
    cards = _cards(ordered, ordered_columns, height)
    width = len(ordered_columns) * (CARD_W + COL_GAP) - COL_GAP
    return Map(width, height, cards, _links(ordered, cards, depth, pairs))


def _columns(lots: tuple[Lot, ...], depth: dict[str, int]) -> list[list[int]]:
    """Lot positions per column, in the cycle file's order."""
    columns: list[list[int]] = [[] for _ in range(max(depth.values()) + 1)]
    for index, lot in enumerate(lots):
        columns[depth[lot.id]].append(index)
    return columns


def _pairs(lots: tuple[Lot, ...]) -> set[tuple[int, int]]:
    """One `(before, after)` position pair per `after` mention, repeats merged."""
    index = {lot.id: pos for pos, lot in enumerate(lots)}
    return {(index[before], pos) for pos, lot in enumerate(lots) for before in lot.after}


def _passes(columns: list[list[int]], pairs: set[tuple[int, int]]) -> list[list[int]]:
    """Left-to-right then back, four times each; each sweep starts from the previous sweep's order.

    The order with fewest crossings wins, ties keep the first found, the file order included.
    """
    best = columns
    best_score = _crossings(columns, pairs)
    sweeps: list[tuple[range, int]] = []
    for _ in range(PASSES):
        sweeps.append((range(len(columns)), -1))  # left to right: the column on the left
        sweeps.append((range(len(columns) - 1, -1, -1), 1))  # back: the column on the right
    working = [list(column) for column in columns]
    for sweep, side in sweeps:
        for column_no in sweep:
            means = _mean_positions(working, column_no, side, pairs)
            working[column_no] = sorted(working[column_no], key=lambda pos: (means[pos], pos))
        score = _crossings(working, pairs)
        if score < best_score:
            best, best_score = [list(column) for column in working], score
    return best


def _mean_positions(
    columns: list[list[int]], column_no: int, side: int, pairs: set[tuple[int, int]]
) -> dict[int, float]:
    """Mean position of each lot's linked neighbours in the one column on `side` of it.

    `side` is -1 when sweeping left to right, 1 when sweeping right to left. A lot
    without such a neighbour keeps its height in its column.
    """
    heights = _column_heights(columns)
    column_of = {pos: no for no, column in enumerate(columns) for pos in column}
    means: dict[int, float] = {}
    for pos in columns[column_no]:
        neighbours = [
            heights[other]
            for before, after in pairs
            for other in (before, after)
            if (before == pos or after == pos) and other != pos and column_of[other] == column_no + side
        ]
        if neighbours:
            means[pos] = sum(neighbours) / len(neighbours)
        else:
            means[pos] = heights[pos]
    return means


def _column_heights(columns: list[list[int]]) -> dict[int, float]:
    """Each lot's height where its column is centred: rank minus half of the rest."""
    heights: dict[int, float] = {}
    for column in columns:
        shift = (len(column) - 1) / 2
        for rank, pos in enumerate(column):
            heights[pos] = rank - shift
    return heights


def _crossings(columns: list[list[int]], pairs: set[tuple[int, int]]) -> int:
    """Crossings of straight links; only two links of one and the same gap can cross."""
    heights = _column_heights(columns)
    column_of = {pos: no for no, column in enumerate(columns) for pos in column}
    links: dict[int, list[tuple[float, float]]] = defaultdict(list)
    for before, after in pairs:
        if column_of[after] - column_of[before] == 1:
            links[column_of[before]].append((heights[before], heights[after]))
    total = 0
    for group in links.values():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a1, b1 = group[i]
                a2, b2 = group[j]
                if (a1 - a2) * (b1 - b2) < 0:
                    total += 1
    return total


def _cards(lots: tuple[Lot, ...], ordered_columns: list[list[int]], height: int) -> dict[str, Point]:
    """Top-left corner of each card; each column centred vertically in the map."""
    cards: dict[str, Point] = {}
    for column_no, column in enumerate(ordered_columns):
        block = len(column) * ROW_PITCH - (ROW_PITCH - CARD_H)
        top = (height - block) // 2
        for row, pos in enumerate(column):
            cards[lots[pos].id] = (column_no * (CARD_W + COL_GAP), top + row * ROW_PITCH)
    return cards


def _links(
    lots: tuple[Lot, ...],
    cards: dict[str, Point],
    depth: dict[str, int],
    pairs: set[tuple[int, int]],
) -> tuple[Link, ...]:
    """One link per pair, ports spread on the card edges, ordered by the other end's height."""
    ports = _ports(lots, cards, pairs)
    links = []
    for pos_before, pos_after in sorted(pairs):
        before, after = lots[pos_before].id, lots[pos_after].id
        links.append(
            Link(
                before=before,
                after=after,
                start=ports[("right", before, after)],
                end=ports[("left", after, before)],
                jumps=abs(depth[before] - depth[after]) > 1,
            )
        )
    return tuple(links)


def _ports(
    lots: tuple[Lot, ...],
    cards: dict[str, Point],
    pairs: set[tuple[int, int]],
) -> dict[tuple[str, str, str], Point]:
    """Ports `PORT_GAP` apart while that holds inside `PORT_SPAN`, else `PORT_SPAN` in all.

    Centred on the card's middle; the offsets are not rounded.
    """
    sides: dict[tuple[str, str], list[str]] = defaultdict(list)
    for before, after in sorted(pairs):
        sides[("right", lots[before].id)].append(lots[after].id)
        sides[("left", lots[after].id)].append(lots[before].id)
    file_order = {lot.id: pos for pos, lot in enumerate(lots)}
    ports: dict[tuple[str, str, str], Point] = {}
    for (side, ident), others in sides.items():
        # Distinct other ends only: a repeated `after` still gives one link, so one port.
        # The height of the other card decides first; at equal height the column,
        # which is the card's x, then the lots' order in the file, so the map does
        # not follow the hash seed.
        others = sorted(
            set(others),
            key=lambda other: (cards[other][1], cards[other][0], file_order[other]),
        )
        count = len(others)
        gap = _port_gap(count)
        middle = CARD_H / 2
        for rank, other in enumerate(others):
            offset = (rank - (count - 1) / 2) * gap
            x = cards[ident][0] + (CARD_W if side == "right" else 0)
            # Spread around the middle of this card, not of the map.
            ports[(side, ident, other)] = (x, cards[ident][1] + middle + offset)  # y may be fractional
    return ports


def _port_gap(count: int) -> float:
    """10px gaps while they fit inside the span; once they do not, fill the span at equal gaps."""
    if count < 2 or PORT_GAP * (count - 1) <= PORT_SPAN:
        return float(PORT_GAP)
    return PORT_SPAN / (count - 1)
