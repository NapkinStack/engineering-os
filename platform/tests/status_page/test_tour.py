"""The guided tour as the page is written: its button, its card and its words."""

import re
from datetime import datetime

import page_builders as build
from page_css import CSS

from napkinstack.status_page.render import render

TABS = ["overview", "plan", "who", "history", "decisions", "versions", "guide"]
HTML = render(build.page(project=build.project(read_at=datetime(2026, 12, 24, 19, 2))))
CARD = HTML[HTML.index('<div class="tour"') : HTML.index("<main")]


def test_the_tour_button_stands_before_the_theme_button_and_waits_for_the_script() -> None:
    header = HTML.split("<header>", 1)[1].split("</header>", 1)[0]
    found = re.search(r'<button type="button" class="tour-button"[^>]*>', header)
    assert found and 'aria-label="Take the tour"' in found[0] and " hidden" in found[0]
    assert header.index('class="tour-button"') < header.index('class="theme"')


def test_the_card_is_hidden_in_the_page_and_is_not_modal() -> None:
    opening = CARD.split(">", 1)[0]
    assert 'role="dialog"' in opening and " hidden" in opening and 'tabindex="-1"' in opening
    assert "aria-modal" not in opening and not CARD.startswith("<dialog")


def test_seven_steps_follow_the_tabs_and_each_is_counted_and_named() -> None:
    assert re.findall(r'data-tab="([a-z]+)"', CARD) == TABS
    assert re.findall(r">(\d of 7)<", CARD) == [f"{n} of 7" for n in range(1, 8)]
    for tab, title in zip(TABS, ["Overview", "Plan", "Who did what", "History", "Decisions", "Versions", "Guide"], strict=True):
        assert f'id="tour-title-{tab}">{title}</h2>' in CARD
        assert f'id="tour-text-{tab}"' in CARD


def test_the_words_are_for_anyone() -> None:
    words = re.sub(r"<[^>]*>", " ", CARD)
    assert not re.search("[\u2014\u2013\u2026\u2192\u2190]|\\.\\.\\.|->", words)
    for said in ("Back", "Next", "Close"):
        assert said in words
    assert 'data-last="Done"' in CARD


def test_the_card_holds_no_display_and_paper_holds_neither_card_nor_ring() -> None:
    base = re.search(r"\n\.tour \{([^}]*)\}", CSS)
    assert base and "display" not in base[1] and "width: 320px" in base[1]
    paper = "\n".join(re.findall(r"@media print \{(.*?)\n\}", CSS, re.DOTALL))
    assert re.search(r"header > \.tour-button[^{]*\{[^}]*display: none", paper)
    assert ".tour { display: none; }" in paper
    assert ".ringed { outline: none; }" in paper
