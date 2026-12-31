"""Where each lot stands on the map: `status_page.layout.place`."""

import os
import random
import subprocess
import sys

import page_builders as build
import pytest
from page_command import SRC

from napkinstack.status_page.layout import place


def lots(*graph):
    """One lot per word, in the file's order: `c:ab` comes after a and b."""
    parts = (word.partition(":") for word in graph)
    return tuple(build.lot(ident, (f"{ident}1",), after) for ident, _, after in parts)


# A card is 176 by 104; columns stand 48 apart and rows 120.
@pytest.mark.parametrize(
    ("graph", "size", "cards"),
    [
        ([], (0, 0), {}),
        (["a"], (176, 104), {"a": (0, 0)}),
        (["a", "b:a", "c:b"], (624, 104), {"a": (0, 0), "b": (224, 0), "c": (448, 0)}),
        (["a", "b", "c"], (176, 344), {"a": (0, 0), "b": (0, 120), "c": (0, 240)}),
        (["a", "b", "c:b"], (400, 224), {"a": (0, 0), "b": (0, 120), "c": (224, 60)}),
        (["a", "b:a", "free"], (400, 224), {"a": (0, 0), "free": (0, 120), "b": (224, 60)}),
        # In the file's order the two links would cross: the second column is swapped.
        (["a", "b", "x:b", "y:a"], (400, 224), {"a": (0, 0), "b": (0, 120), "y": (224, 0), "x": (224, 120)}),
        # Two orders cross as little: the one found first, the file's, stays.
        (
            ["a", "b:a", "x:b", "y:a"],
            (624, 224),
            {"a": (0, 60), "b": (224, 0), "y": (224, 120), "x": (448, 60)},
        ),
        # Only links between neighbouring columns count as crossings, not a link that jumps one.
        (
            ["a", "b", "c:ab", "d:a", "e", "f:ed"],
            (624, 344),
            {"a": (0, 0), "b": (0, 120), "e": (0, 240), "d": (224, 60), "c": (224, 180), "f": (448, 120)},
        ),
    ],
    ids=["none", "one", "a row", "a column", "centred", "no link", "uncrossed", "tie", "jump not counted"],
)
def test_where_the_cards_stand(graph, size, cards):
    placed = place(lots(*graph))
    assert ((placed.width, placed.height), placed.cards) == (size, cards)


def crossings(placed):
    """Pairs of links between the same two neighbouring columns that cross."""
    drawn = [(placed.cards[one.before], placed.cards[one.after]) for one in placed.links if not one.jumps]
    return sum(
        a[0] == c[0] and (a[1] - c[1]) * (b[1] - d[1]) < 0
        for at, (a, b) in enumerate(drawn)
        for c, d in drawn[at + 1 :]
    )


@pytest.mark.parametrize(
    "graph",
    [
        "d b:a f:c a c e:ad",
        "c:b d:ab a b e:ac",
        "f:d c:b d:ab b a e:b",
        "b c:a g:bcf e:bd f:ab d a",
        "d:a f:c e:ab b c a",
        "b c e:d a d:abc g:c f:b",
    ],
)
def test_the_order_of_the_rows_draws_these_graphs_without_a_crossing(graph):
    assert crossings(place(lots(*graph.split()))) == 0


def test_one_link_per_pair_from_right_edge_to_left_edge_and_a_jump_is_marked():
    placed = place(lots("c:ab", "b:aa", "a"))
    assert [(one.before, one.after, one.jumps) for one in placed.links] == [
        ("b", "c", False),
        ("a", "c", True),
        ("a", "b", False),
    ]
    only = place(lots("a", "b:a")).links[0]
    assert (only.start, only.end) == ((176, 52), (224, 52))


def test_a_port_stands_on_the_middle_of_its_own_card():
    (link,) = place(lots("a", "b", "c:b")).links
    assert link.start == (176, 172)


@pytest.mark.parametrize(
    ("feeds", "offsets"),
    [
        (3, [-10, 0, 10]),
        (8, [-35, -25, -15, -5, 5, 15, 25, 35]),
        (9, [-36, -27, -18, -9, 0, 9, 18, 27, 36]),
        (12, [-36 + 72 * no / 11 for no in range(12)]),
    ],
    ids=["10px apart", "still 10px", "span full", "shared out"],
)
def test_the_ports_of_a_side_are_10px_apart_within_72px_centred_on_the_card(feeds, offsets):
    names = [f"f{no}" for no in range(feeds)]
    after = tuple(names)
    placed = place((*lots(*names), build.lot("end", ("D1",), after)))
    middle = placed.cards["end"][1] + 52
    ends = sorted(link.end for link in placed.links)
    assert [x for x, _ in ends] == [224] * feeds
    assert [y - middle for _, y in ends] == pytest.approx(offsets)


# side: "start" orders the links leaving a, "end" those reaching `of`; top first.
@pytest.mark.parametrize(
    ("graph", "side", "of", "order"),
    [
        (["a", "b:ad", "c:a", "d"], "start", "a", "cb"),
        (["l", "h", "t:lh"], "end", "t", "lh"),
        (["a", "z:a", "b:az"], "start", "a", "zb"),
        # q and r at one height: the nearer column decides before the file's order.
        (["a", "r:q", "q:a", "t:qr"], "end", "t", "qr"),
        (["a", "b:a", "c:ab"], "start", "a", "bc"),
    ],
    ids=["height of the other card", "of the file", "nearer column", "column before file", "file"],
)
def test_ports_follow_the_other_end_so_the_lines_do_not_cross(graph, side, of, order):
    links = [one for one in place(lots(*graph)).links if (one.before if side == "start" else one.after) == of]
    other = "after" if side == "start" else "before"
    found = [getattr(one, other) for one in sorted(links, key=lambda one: getattr(one, side)[1])]
    assert found == list(order)


def test_port_order_holds_on_many_graphs():
    """On random lots, a port toward a higher card never sits below one toward a lower."""
    rng = random.Random(7)
    for _ in range(200):
        ids = "abcdefgh"[: rng.randint(2, 8)]
        graph = [
            f"{one}:{''.join(rng.sample(ids[:no], rng.randint(0, min(2, no))))}" for no, one in enumerate(ids)
        ]
        placed = place(lots(*graph))
        for one in ids:
            pairs = sorted(
                (placed.cards[link.after][1], link.start[1]) for link in placed.links if link.before == one
            )
            assert [y for _, y in pairs] == sorted(y for _, y in pairs), graph


@pytest.mark.parametrize(
    ("graph", "said"), [(["a:b", "b:a"], "loop"), (["a:n"], "comes after n")], ids=["loop", "unknown"]
)
def test_a_graph_that_cannot_be_drawn_is_said(graph, said):
    with pytest.raises(ValueError, match=said):
        place(lots(*graph))


def test_the_same_map_whatever_the_hash_seed():
    script = (
        "import sys; sys.path.insert(0, sys.argv[1])\n"
        "from status_page.layout import place\n"
        "from status_page.model import Lot\n"
        "graph = [('a', ''), ('b', 'a'), ('c', 'ab')]\n"
        "print(place(tuple(Lot(i, i, (), tuple(after)) for i, after in graph)))\n"
    )
    results = set()
    for seed in range(6):
        env = {**os.environ, "PYTHONHASHSEED": str(seed)}
        done = subprocess.run([sys.executable, "-c", script, SRC], capture_output=True, text=True, env=env)
        assert done.returncode == 0, done.stderr
        results.add(done.stdout)
    assert len(results) == 1
