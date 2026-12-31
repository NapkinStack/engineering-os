"""Pull requests not read are said beside the states they could change, in Overview and in Plan."""

import page_builders as build
import pytest
from page_html import read

from napkinstack.status_page.model import State, Unread
from napkinstack.status_page.render import render

SAID = "Open pull requests were not read: a deliverable in review may show as free or in progress."


def said(what: str, state: State = State.PROGRESS, lots: bool = True) -> list[str]:
    """The sections of the page that say it."""
    items = (build.deliverable("D1", state),)
    page = build.page(
        items, (build.lot("A", ("D1",)),) if lots else (), cycle=build.cycle(), unread=(Unread(what, "no forge"),)
    )
    sections = read(render(page)).find("section")
    return [one.attrs["id"] for one in sections if any(p.text == SAID for p in one.find("p"))]


@pytest.mark.parametrize("lots", [True, False], ids=["with lots", "without lots"])
def test_it_is_said_beside_the_states(lots):
    assert said("open pull requests", lots=lots) == ["overview", "plan"]


@pytest.mark.parametrize("state", [State.FREE, State.PROGRESS])
def test_it_is_said_for_each_state_a_review_could_hide_under(state):
    assert said("open pull requests", state) == ["overview", "plan"]


@pytest.mark.parametrize("state", [State.DONE, State.ACCEPTED, State.DROPPED, State.DEFERRED])
def test_it_is_not_said_where_it_could_change_no_state(state):
    assert said("open pull requests", state) == []


def test_another_source_not_read_does_not_say_it():
    assert said("merged pull requests") == []
