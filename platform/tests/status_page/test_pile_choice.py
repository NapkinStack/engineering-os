"""Choosing a pile: `history_tab.py` writes one label card per pile, the script picks."""

import re
from datetime import date, datetime

import page_builders as build
from page_css import SCRIPT

from napkinstack.status_page.history_tab import history_tab
from napkinstack.status_page.model import Cycle, PastCycle, State

ACME = build.project(
    url="https://github.com/example/acme", commit="abc", read_at=datetime(2026, 12, 20, 9, 0)
)
NOW = build.cycle(
    name="Third", file="cycles/3.md", start=date(2026, 12, 15), end=date(2026, 12, 29), length=14
)
ITEM = build.deliverable("D1", title="Title")


def past(number: int, outcome: str | None = None) -> PastCycle:
    start, end = date(2026, 11, number), date(2026, 11, number + 1)
    return build.past_cycle(
        number,
        name=f"Name {number}",
        file=f"cycles/{number}.md",
        start=start,
        end=end,
        ended_on=end,
        outcome=outcome,
        counts={State.DONE: 2},
    )


def shelf(cycles: tuple[PastCycle, ...] = (), cycle: Cycle | None = NOW) -> str:
    return history_tab(build.page((ITEM,), project=ACME, cycle=cycle, past=cycles))


def cards(markup: str) -> list[tuple[bool, str]]:
    """(hidden, body) of each label card, in the order written."""
    found = re.findall(r'<div class="shelf-label"( hidden)?>(.*?)</div>', markup)
    return [(bool(hidden), body) for hidden, body in found]


def titles(markup: str) -> list[tuple[bool, str]]:
    return [(hidden, re.findall(r"<h3>(.*?)</h3>", body)[0]) for hidden, body in cards(markup)]


def test_one_card_per_pile_in_their_order_and_only_the_last_closed_one_is_seen() -> None:
    assert titles(shelf((past(2), past(1)))) == [(True, "Name 1"), (False, "Name 2"), (True, "Third")]


def test_a_current_cycle_numbered_as_the_last_closed_one_shows_no_second_card() -> None:
    assert titles(shelf((past(3),))) == [(False, "Name 3"), (True, "Third")]


def test_without_a_past_cycle_the_card_of_the_current_one_waits_for_the_script() -> None:
    assert titles(shelf()) == [(True, "Third")]


def test_without_a_current_cycle_the_past_ones_have_their_cards() -> None:
    assert titles(shelf((past(1), past(2)), cycle=None)) == [(True, "Name 1"), (False, "Name 2")]


def test_only_the_piles_on_the_shelf_have_a_card() -> None:
    markup = shelf(tuple(past(number) for number in range(1, 23)), cycle=None)
    assert [title for _, title in titles(markup)] == [f"Name {number}" for number in range(3, 23)]


def test_the_card_of_the_current_cycle_says_its_planned_dates_counts_and_file() -> None:
    assert cards(shelf())[0][1] == (
        "<h3>Third</h3><p>15 Dec to 28 Dec, 14 days, in progress</p><p>1 other</p>"
        '<p><a href="https://github.com/example/acme/blob/abc/cycles/3.md">Cycle file</a></p>'
    )


def test_an_outcome_is_one_line_escaped_with_the_marks_of_the_project() -> None:
    body = cards(shelf((past(1, "**shipped** <b>"),), cycle=None))[0][1]
    assert "<p>Outcome: <strong>shipped</strong> &lt;b&gt;</p>" in body


def test_no_outcome_no_line() -> None:
    assert "Outcome" not in shelf((past(1),))


def test_the_tabs_pattern_is_written_once_for_both() -> None:
    for once in ('"tablist"', '"tabpanel"', "ArrowLeft", '"aria-selected"'):
        assert SCRIPT.count(once) == 1, once
    assert SCRIPT.count("tabbed(") == 2


def test_only_the_page_tabs_write_the_address() -> None:
    assert SCRIPT.count("history.pushState") == 1
