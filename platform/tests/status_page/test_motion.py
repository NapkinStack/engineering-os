"""The finished cycle: Python decides, and the page holds its final frame."""

import re
from datetime import datetime

import page_builders as build
import pytest
from page_html import plain, unlined

from napkinstack.status_page.model import Need, Page, State
from napkinstack.status_page.render import render


def _page(states: tuple[State, ...], needs: tuple[Need, ...] = ()) -> Page:
    cycle = build.cycle()
    items = tuple(build.deliverable(f"D{n}", state, title="Title") for n, state in enumerate(states, 1))
    project = build.project(read_at=datetime(2026, 12, 6, 9, 0))
    return build.page(items, project=project, cycle=cycle, needs=needs)


def _figure(page: Page) -> str:
    return re.findall(r'<p class="figure">(.*?)</p>', plain(render(page)), re.DOTALL)[0]


def test_a_finished_cycle_says_all_and_underlines_it() -> None:
    figure = _figure(_page((State.DONE, State.ACCEPTED, State.DEFERRED, State.DROPPED)))
    assert re.match(r'<span class="all"><strong>All 2</strong><svg class="pen"[^>]*>.*?</svg></span>', figure)
    assert figure.endswith(" delivered, day 6 of 14")


def test_one_delivery_is_not_said_as_all() -> None:
    figure = _figure(_page((State.DONE,)))
    assert '<strong><span class="count">1</span> of 1</strong>' in figure
    assert 'class="pen"' in figure


@pytest.mark.parametrize(
    "states",
    [(), (State.DEFERRED,), (State.DONE, State.REVIEW), (State.DONE, State.UNKNOWN)],
)
def test_an_unfinished_cycle_is_not_underlined(states: tuple[State, ...]) -> None:
    figure = _figure(_page(states))
    assert "All" not in figure
    assert 'class="pen"' not in figure


def test_a_finished_cycle_keeps_the_headline_of_what_waits() -> None:
    markup = unlined(plain(render(_page((State.DONE, State.DONE), needs=(Need("Approve"),)))))
    assert '<p class="headline">One thing waits on you</p>' in markup
    assert "<strong>All 2</strong>" in markup
