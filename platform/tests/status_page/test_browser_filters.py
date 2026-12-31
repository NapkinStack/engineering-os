"""Searching and filtering Plan, in a real browser."""

from pathlib import Path
from typing import Any

import page_builders as build
import pytest

from napkinstack.status_page.model import Deliverable, Page, State
from napkinstack.status_page.render import render

# The ids of the rows of Plan in sight.
SEEN = (
    "[...document.querySelectorAll('#plan .row-item')].filter(r => r.offsetParent)"
    ".map(r => r.querySelector('.id').textContent)"
)
LINE = "#plan [role=status]"
SEARCH = "#filter-search"
FOCUS = "document.activeElement.id"


def _item(
    ident: str, title: str, state: State, holder: str | None = None, pr: int | None = None
) -> Deliverable:
    return build.deliverable(ident, state, holder, title=title, pull_request=pr)


def _page() -> Page:
    items = (
        _item("D1", "Résumé the inbox", State.DONE, "acme-zoé[bot]", 41),
        _item("D2", "Send the mail", State.FREE),
        _item("D3", "Read the mail", State.REVIEW, "Ann Lee", 57),
        _item("D4", "Old idea", State.DROPPED, "Ann Lee"),
        _item("D5", "Alone", State.FREE),
    )
    lots = (build.lot("B", ("D1", "D2")), build.lot("C", ("D3", "D4"), ("B",)))
    return build.page(items, lots)


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("filters") / "index.html"
    file.write_text(render(_page()), encoding="utf-8")
    return file.as_uri()


def _pill(tab: Any, word: str) -> Any:
    return tab.get_by_role("button", name=word, exact=True)


def test_at_rest_every_row_and_the_total(opened: Any) -> None:
    tab = opened("#plan")
    assert tab.evaluate(SEEN) == ["D1", "D2", "D3", "D4", "D5"]
    assert tab.inner_text(LINE) == "5 deliverables"
    assert not tab.is_visible("#plan .clear")
    assert tab.locator("#plan summary", has_text="Filters").is_hidden()


@pytest.mark.parametrize(
    "words,ids",
    [
        ("RESUME inbox", ["D1"]),
        ("zoe", ["D1"]),
        ("acme-zoé", ["D1"]),
        ("#57", ["D3"]),
        ("d2", ["D2"]),
        ("mail ann", ["D3"]),
        ("mail nothing", []),
    ],
)
def test_every_word_is_looked_for_without_case_or_accents(opened: Any, words: str, ids: list[str]) -> None:
    tab = opened("#plan")
    tab.fill(SEARCH, words)
    assert tab.evaluate(SEEN) == ids
    said = f"{len(ids)} of 5 deliverables shown" if ids else "No deliverable matches."
    assert tab.inner_text(LINE) == said
    assert tab.evaluate(FOCUS) == "filter-search"


def test_pills_add_up_and_combine_with_the_selects(opened: Any) -> None:
    tab = opened("#plan")
    _pill(tab, "Free").click()
    assert tab.evaluate(SEEN) == ["D2", "D5"]
    assert _pill(tab, "Free").get_attribute("aria-pressed") == "true"
    assert tab.evaluate("document.activeElement.textContent") == "Free"
    _pill(tab, "Dropped").click()
    assert tab.evaluate(SEEN) == ["D2", "D4", "D5"]
    tab.select_option("#filter-lot", label="Lot C")
    assert tab.evaluate(SEEN) == ["D4"]
    tab.select_option("#filter-lot", label="Not in a lot")
    assert tab.evaluate(SEEN) == ["D5"]
    tab.select_option("#filter-holder", label="Ann Lee")
    assert tab.inner_text(LINE) == "No deliverable matches."
    tab.select_option("#filter-holder", label="No holder")
    assert tab.evaluate(SEEN) == ["D5"]


def test_a_lot_opened_by_its_address_stands_clear_of_the_names_of_the_track(opened: Any) -> None:
    tab = opened("#lot-B", viewport={"width": 1280, "height": 200})
    edge = "(s) => document.querySelector(s).getBoundingClientRect()"
    assert tab.evaluate("scrollY") > 0
    assert tab.evaluate(edge + ".top", "#lot-B h3") >= tab.evaluate(edge + ".bottom", ".track-head")


def test_an_emptied_list_heading_and_block_are_hidden(opened: Any) -> None:
    tab = opened("#plan")
    tab.fill(SEARCH, "old")
    assert not tab.is_visible("#lot-B")
    assert tab.locator("#lot-C ul.rows").first.is_hidden()
    assert tab.locator("#lot-C h4", has_text="Set apart").is_visible()
    tab.fill(SEARCH, "read")
    assert tab.locator("#lot-C h4", has_text="Set apart").is_hidden()
    assert tab.locator("#lot-C ul.apart").is_hidden()


def test_clear_empties_all_and_escape_the_search(opened: Any) -> None:
    tab = opened("#plan")
    tab.fill(SEARCH, "mail")
    _pill(tab, "Free").click()
    tab.select_option("#filter-lot", label="Lot B")
    tab.click("#plan .clear")
    assert tab.evaluate(SEEN) == ["D1", "D2", "D3", "D4", "D5"]
    assert tab.input_value(SEARCH) == "" and tab.input_value("#filter-lot") == ""
    assert _pill(tab, "Free").get_attribute("aria-pressed") == "false"
    assert tab.evaluate(FOCUS) == "filter-search"
    tab.fill(SEARCH, "mail")
    tab.press(SEARCH, "Escape")
    assert tab.input_value(SEARCH) == ""
    assert tab.inner_text(LINE) == "5 deliverables"
    tab.press(SEARCH, "Enter")
    assert tab.evaluate("location.search") == ""


def test_the_slash_opens_plan_and_focuses_the_search(opened: Any) -> None:
    tab = opened("#overview")
    tab.keyboard.press("/")
    assert tab.evaluate("location.hash") == "#plan"
    assert tab.evaluate(FOCUS) == "filter-search"
    assert tab.input_value(SEARCH) == ""
    tab.keyboard.press("/")
    assert tab.input_value(SEARCH) == "/"


@pytest.mark.parametrize("modifier", ["Control", "Meta", "Alt"])
def test_the_slash_with_a_modifier_is_left_alone(opened: Any, modifier: str) -> None:
    tab = opened("#overview")
    tab.keyboard.press(f"{modifier}+/")
    assert tab.evaluate(FOCUS) != "filter-search"


def test_the_slash_does_nothing_in_a_select_or_over_the_panel(opened: Any) -> None:
    tab = opened("#plan")
    tab.focus("#filter-lot")
    tab.keyboard.press("/")
    assert tab.evaluate(FOCUS) == "filter-lot"
    tab.click("#tab-overview")
    tab.click(".lot a >> nth=0")
    tab.keyboard.press("/")
    assert tab.locator("#panel[open]").count() == 1
    assert tab.evaluate("location.hash") == "#overview"


def test_the_slash_can_be_turned_off_and_stays_off(opened: Any) -> None:
    tab = opened("#plan")
    switch = tab.get_by_role("button", name="Shortcut /", exact=True)
    assert switch.get_attribute("aria-pressed") == "true"
    switch.click()
    tab.reload()
    assert switch.get_attribute("aria-pressed") == "false"
    tab.keyboard.press("/")
    assert tab.evaluate(FOCUS) != "filter-search"
    switch.click()
    tab.keyboard.press("/")
    assert tab.evaluate(FOCUS) == "filter-search"


def test_a_finger_has_no_slash_since_it_has_no_switch(opened: Any) -> None:
    tab = opened("#plan", has_touch=True, is_mobile=True)
    tab.keyboard.press("/")
    assert tab.evaluate(FOCUS) != "filter-search"


def test_a_pressed_pill_shows_without_the_page_colours(opened: Any) -> None:
    tab = opened("#plan")
    tab.emulate_media(forced_colors="active")
    _pill(tab, "Free").click()
    look = "p => (s => s.borderWidth + s.outlineStyle + s.backgroundColor)(getComputedStyle(p))"
    assert _pill(tab, "Free").evaluate(look) != _pill(tab, "Delivered").evaluate(look)


def test_a_long_name_never_breaks_the_label_of_a_select(opened: Any, tmp_path: Path) -> None:
    items = (_item("D1", "One", State.FREE, "x" * 90), _item("D2", "Two", State.FREE))
    page = build.page(items, (build.lot("B", ("D1", "D2"), name="y" * 90),), project=_page().project)
    file = tmp_path / "long.html"
    file.write_text(render(page), encoding="utf-8")
    tab = opened("#plan", page=file.as_uri(), viewport={"width": 390, "height": 800})
    tab.click("#plan .choices > summary")
    for label in tab.locator("#plan .choose label").all():
        assert label.bounding_box()["height"] < 30
    assert tab.evaluate("document.documentElement.scrollWidth") <= 390


def test_the_panel_copy_shows_every_row(opened: Any) -> None:
    tab = opened("#plan")
    tab.fill(SEARCH, "nothing")
    tab.click("#tab-overview")
    tab.click(".lot a >> nth=0")
    assert tab.locator("#panel .row-item:visible").count() == 2
    assert tab.locator("#panel ul.rows").first.is_visible()
    tab.click("#panel p a[href^='#lot-']")
    tab.keyboard.press("Escape")
    assert tab.input_value(SEARCH) == "nothing"


def test_a_link_to_a_filtered_block_clears_the_filters(opened: Any) -> None:
    tab = opened("#plan")
    tab.fill(SEARCH, "mail send")
    assert not tab.is_visible("#lot-C")
    tab.click("#lot-B p a[href='#lot-C']")
    assert tab.is_visible("#lot-C")
    assert tab.input_value(SEARCH) == ""
    # The address already names it: no hashchange, the link alone must clear.
    tab.fill(SEARCH, "mail send")
    tab.click("#lot-B p a[href='#lot-C']")
    assert tab.is_visible("#lot-C")


def test_an_address_to_a_filtered_block_clears_the_filters(opened: Any) -> None:
    tab = opened("#plan")
    tab.fill(SEARCH, "send")
    tab.evaluate("location.hash = '#lot-C'")
    tab.wait_for_function("document.querySelector('#filter-search').value === ''")
    assert tab.is_visible("#lot-C")


def test_under_760px_the_choices_fold_and_say_how_many_are_on(opened: Any) -> None:
    tab = opened("#plan", viewport={"width": 390, "height": 800})
    assert tab.is_visible(SEARCH) and tab.is_visible(LINE)
    assert not _pill(tab, "Free").is_visible()
    summary = tab.locator("#plan .choices > summary")
    assert summary.inner_text() == "Filters"
    summary.click()
    _pill(tab, "Free").click()
    tab.select_option("#filter-lot", label="Lot B")
    assert summary.inner_text() == "Filters, 2 on"
    assert tab.evaluate("document.documentElement.scrollWidth") <= 390
    tab.set_viewport_size({"width": 800, "height": 800})
    tab.wait_for_function("document.querySelector('#plan .choices').open")
    assert _pill(tab, "Free").is_visible() and not summary.is_visible()


@pytest.mark.parametrize(
    "options,high",
    [
        ({}, 40),
        ({"viewport": {"width": 390, "height": 800}}, 44),
        ({"viewport": {"width": 1000, "height": 800}, "has_touch": True, "is_mobile": True}, 44),
    ],
)
def test_the_targets_are_large_enough(opened: Any, options: dict, high: int) -> None:
    tab = opened("#plan", **options)
    tab.evaluate("document.querySelector('#plan .choices').open = true")
    tab.fill(SEARCH, "a")
    for selector in (SEARCH, "#filter-lot", "#plan .pill >> nth=0", "#plan .clear"):
        assert tab.locator(selector).bounding_box()["height"] >= high, selector
    if options.get("has_touch"):
        assert not tab.is_visible("#plan .slash")


def test_print_keeps_the_count_only_while_filtered(opened: Any) -> None:
    tab = opened("#plan")
    tab.emulate_media(media="print")
    assert not tab.is_visible(SEARCH) and not tab.is_visible(LINE)
    tab.emulate_media(media="screen")
    tab.fill(SEARCH, "mail")
    tab.emulate_media(media="print")
    assert tab.is_visible(LINE) and not tab.is_visible(SEARCH) and not tab.is_visible("#plan .clear")
    assert not tab.is_visible("#plan .pill >> nth=0")
    assert tab.evaluate(SEEN) == ["D2", "D3"]


def test_without_the_script_the_page_is_as_before(opened: Any) -> None:
    tab = opened("#plan", java_script_enabled=False)
    assert not tab.is_visible(SEARCH)
    assert tab.locator("#plan .row-item:visible").count() == 5
