"""The cycle as a stack of sheets, and its celebration's final frame."""

import re
from datetime import datetime
from itertools import pairwise

import page_builders as build
import pytest

from napkinstack.status_page.model import Deliverable, State
from napkinstack.status_page.render import render
from napkinstack.status_page.stack import stack


def _items(*states: State) -> tuple[Deliverable, ...]:
    return tuple(build.deliverable(f"D{n}", s, title="Title") for n, s in enumerate(states))


def _tops(markup: str) -> list[float]:
    """The height of each sheet's far corner, in the order written."""
    return [float(y) for y in re.findall(r'class="sheet" d="M[\d.]+ ([\d.]+)', markup)]


def _height(markup: str) -> float:
    found = re.search(r'viewBox="0 0 128 ([\d.]+)"', markup)
    assert found
    return float(found[1])


@pytest.mark.parametrize("states", [(), (State.DEFERRED, State.DROPPED)])
def test_nothing_that_counts_has_no_stack(states: tuple[State, ...]) -> None:
    assert stack(_items(*states)) == ""


def test_it_is_decorative_and_groups_the_states_from_the_bottom() -> None:
    markup = stack(
        _items(
            State.UNKNOWN, State.FREE, State.PROGRESS, State.REVIEW, State.ACCEPTED, State.DONE, State.DROPPED
        )
    )
    assert markup.startswith('<svg class="stack" aria-hidden="true"')
    assert re.findall(r'<g class="(\w+)">', markup) == ["done", "review", "progress", "free", "unknown"]
    assert len(_tops(markup)) == 6
    assert _tops(markup) == sorted(_tops(markup), reverse=True)
    assert "style=" not in markup


@pytest.mark.parametrize(("count", "pitch"), [(1, 0), (20, 5), (21, 100 / 21), (40, 2.5)])
def test_each_deliverable_is_a_sheet_at_its_pitch(count: int, pitch: float) -> None:
    markup = stack(_items(*[State.FREE] * count))
    tops = _tops(markup)
    assert len(tops) == count
    assert all(low - high == pytest.approx(pitch, abs=0.01) for low, high in pairwise(tops))
    assert _height(markup) <= 150


def test_the_sheets_stand_off_by_a_fixed_pattern() -> None:
    markup = stack(_items(*[State.FREE] * 6))
    assert re.findall(r'class="sheet" d="M([\d.]+)', markup) == ["64", "66", "63", "65", "64", "66"]
    assert markup == stack(_items(*[State.FREE] * 6))


def _blocks(markup: str) -> list[float]:
    return [float(h) for h in re.findall(r'class="block" d="[^"]*?v([\d.]+)', markup)]


def test_over_40_each_state_is_one_block() -> None:
    markup = stack(_items(*[State.DONE] * 30, *[State.FREE] * 11))
    assert not _tops(markup)
    done, free = _blocks(markup)
    assert done / free == pytest.approx(30 / 11, abs=0.01)
    assert done + free == pytest.approx(100) and _height(markup) <= 150


def test_a_block_of_one_in_200_is_still_4px_high() -> None:
    markup = stack(_items(*[State.DONE] * 199, State.FREE))
    assert _blocks(markup) == [96, 4] and _height(markup) <= 150


@pytest.mark.parametrize("count", [1, 3, 24, 40, 41])
def test_a_finished_stack_holds_its_check_on_the_top_sheet(count: int) -> None:
    markup = stack(_items(*[State.DONE] * count))
    assert markup.count('class="check"') == 1 and markup.count('class="mark"') == 1
    assert markup.count('<g class="top">') == 1
    bands = re.findall(r'<g class="band b(\d)">', markup)
    assert bands == [str(n) for n in range(1 if count > 40 else min(8, count))]


@pytest.mark.parametrize("states", [(State.DONE, State.REVIEW), (State.DONE, State.UNKNOWN)])
def test_an_unfinished_stack_has_no_check(states: tuple[State, ...]) -> None:
    markup = stack(_items(*states))
    assert "check" not in markup and "band" not in markup


def test_the_stack_stands_left_of_the_state_rows_before_the_day_bar() -> None:
    items = _items(State.DONE, State.FREE)
    cycle = build.cycle()
    project = build.project(read_at=datetime(2026, 12, 6, 9, 0))
    page = build.page(items, project=project, cycle=cycle, needs=())
    markup = render(page).split("</style>")[1]
    assert f'<div class="standing">\n{stack(items)}\n<dl class="states">' in markup
    assert markup.index('<dl class="states">') < markup.index('<ul class="days"')
