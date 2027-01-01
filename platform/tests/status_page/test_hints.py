"""A figure and a word explain themselves: what the page writes for the tooltip."""

import re
from datetime import datetime

import page_builders as build

from napkinstack.status_page.guide_tab import guide_tab
from napkinstack.status_page.hints import GUIDE_WORDS, STATE_MEANINGS
from napkinstack.status_page.model import Need, Page, State, Unread
from napkinstack.status_page.render import render

TERM = re.compile(r'<span class="term" ([^>]*)>(.*?)</span>')


def _page(**changes: object) -> Page:
    lots = (build.lot("A", ("D1",), name="Checkout lot"), build.lot("B", ("D2",), ("A",), name="Invoices"))
    items = tuple(
        build.deliverable(i, title=f"A deliverable of the cycle {i}", criteria=("lot",)) for i in ("D1", "D2")
    )
    values: dict[str, object] = {
        "project": build.project(read_at=datetime(2026, 12, 3, 9, 0)),
        "cycle": build.cycle(day=3, length=13),
        "deliverables": items,
        "lots": lots,
        "needs": (Need("Choose the lot"), Need("b"), Need("c")),
    }
    return build.page(**(values | changes))  # type: ignore[arg-type]


def _section(html: str, ident: str) -> str:
    return re.search(
        rf'<section id="{ident}" aria-labelledby.*?(?=\n<section id="\w+" aria|</main>)', html, re.S
    )[0]


def _terms(markup: str) -> list[tuple[str, str]]:
    """What each word button shows and says; the figures are apart."""
    return [
        (shown, attributes.removeprefix('data-tip="').removesuffix('"'))
        for attributes, shown in TERM.findall(markup)
        if attributes.startswith("data-tip=")
    ]


def _words(markup: str) -> list[str]:
    states = set(STATE_MEANINGS.values())
    return [shown for shown, meaning in _terms(markup) if meaning.replace("&#x27;", "'") not in states]


def test_each_tab_explains_its_words_where_they_first_appear() -> None:
    html = render(_page())
    assert _words(_section(html, "overview")) == ["Cycle", "lot", "lot"]  # the line at rest, then its copy
    assert _words(_section(html, "plan")) == ["lots", "deliverable"]
    assert _words(_section(html, "history")) == ["cycles"]
    assert _words(_section(html, "guide")) == ["lot", "Deliverables", "cycle"]
    html = render(_page(needs=None))  # a need is the project's own text
    for name in ("overview", "plan", "history", "decisions", "versions", "guide"):
        before = _section(html, name).split('class="term"')
        for shown in _words(_section(html, name)):
            first = next(part for part in before[1:] if f">{shown}</span>" in part)
            text = 'class="term"'.join(before[: before.index(first)])
            text = re.sub(r"<(h[1-3]|summary)[ >].*?</\1>|<li class=\"lot .*?</li>", "", text, flags=re.S)
            text = re.sub(r'<p class="question sr">.*?</p>', "", text)  # read aloud only: no word to press
            text = re.sub(r"<[^>]*>", " ", text)
            assert not re.search(rf"\b{shown.rstrip('s')}s?\b", text, re.I), (name, shown)
    meaning = dict(_terms(_section(html, "plan")))["lots"]
    assert meaning == GUIDE_WORDS["lot"]


def test_who_did_what_explains_its_words_where_they_are_written() -> None:
    without_cycle = _section(render(_page(cycle=None, deliverables=(), lots=())), "who")
    assert _words(without_cycle) == ["cycle"]


def test_the_four_states_beside_the_pile_say_what_they_mean() -> None:
    states = re.search(r'<dl class="states">.*?</dl>', render(_page()), re.S)[0]
    assert [shown for shown, _ in _terms(states)] == ["Free", "In progress", "In review", "Delivered"]
    assert dict(_terms(states))["Free"] == STATE_MEANINGS[State.FREE]


def test_no_word_is_a_button_in_a_heading_a_link_a_summary_or_a_card() -> None:
    html = render(_page(unread=(Unread("lots", "x"),)))
    for tag in ("h1", "h2", "h3", "a", "summary"):
        for inside in re.findall(rf"<{tag}[ >].*?</{tag}>", html, re.S):
            assert 'class="term"' not in inside, inside
    for card in re.findall(r'<li class="lot .*?</li>', html, re.S):
        assert 'class="term"' not in card
    assert 'class="term"' not in re.search(r'<ul class="napkin".*?</ul>', html, re.S)[0]


def test_the_page_holds_one_tooltip_hidden() -> None:
    html = render(_page())
    assert html.count('role="tooltip"') == 1
    assert '<div id="tip" class="tip" role="tooltip" hidden></div>' in html


def test_the_two_figures_of_the_overview_point_at_their_source_in_the_guide() -> None:
    html = render(_page())
    figures = re.findall(r'<span [^>]*data-figure aria-describedby="([^"]+)">((?:<span class="count">.*?</span>|.)*?)</span>', html)
    assert figures == [("figure-needs", "3"), ("figure-delivered", '<strong><span class="count">0</span> of 2</strong>')]
    for ident, _ in figures:
        source = re.search(rf'<p id="{ident}">(.+?)</p>', guide_tab(_page()), re.S)
        assert source and source[1].strip()


def test_one_and_nothing_are_figures_too_and_an_unread_one_is_none() -> None:
    assert 'figure-needs">One</span> thing waits' in render(_page(needs=(Need("a"),)))
    assert 'figure-needs">Nothing</span> waits' in render(_page(needs=()))
    assert 'data-figure aria-describedby="figure-needs"' not in render(_page(needs=None))
    unread = (build.deliverable("D1", State.UNKNOWN, title="t"),)
    assert 'data-figure aria-describedby="figure-delivered"' not in render(
        _page(deliverables=unread, lots=())
    )
