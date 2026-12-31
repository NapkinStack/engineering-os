"""`filters.py`: the search and filters of Plan, as the page holds them without the script."""

import re

import page_builders as build
from page_builders import deliverable as item
from page_css import CSS

from napkinstack.status_page.model import Deliverable, Lot, Page, State
from napkinstack.status_page.plan_tab import plan_tab


def page(items: tuple[Deliverable, ...] = (), lots: tuple[Lot, ...] = ()) -> Page:
    return build.page(items, lots)


MIXED = page(
    (
        item("D1", State.DONE, "acme-zoe[bot]"),
        item("D2", State.UNKNOWN),
        item("D3", State.FREE, "Ann Lee"),
        item("D4", State.DROPPED, "Ann Lee"),
    ),
    (build.lot("B", ("D1",)), build.lot("C", ("D2", "D3"), ("B",), name="The <third>")),
)


def options(markup: str, ident: str) -> list[tuple[str, str]]:
    select = re.search(rf'<select id="{ident}"[^>]*>(.*?)</select>', markup)
    assert select, f"no select {ident}"
    return re.findall(r'<option value="([^"]*)">(.*?)</option>', select.group(1))


def test_the_form_stands_above_the_track_head_and_waits_for_the_script() -> None:
    markup = plan_tab(MIXED)
    assert markup.startswith('<form class="filters" role="search" autocomplete="off" hidden data-total="4">')
    assert markup.index("</form>") < markup.index('class="track-head"')


def test_no_form_without_a_deliverable() -> None:
    assert "<form" not in plan_tab(page(lots=(build.lot("B"),)))
    assert "<form" not in plan_tab(page())


def test_the_search_is_labelled_and_says_its_key() -> None:
    markup = plan_tab(MIXED)
    assert '<label for="filter-search">Search</label>' in markup
    assert '<input id="filter-search" type="search" autocomplete="off" aria-keyshortcuts="/">' in markup
    assert "<kbd>/</kbd>" in markup


def test_one_pill_per_state_present_in_the_usual_order() -> None:
    markup = plan_tab(MIXED)
    pills = re.findall(
        r'<button type="button" class="pill (\w+)" aria-pressed="false" data-state="(\w+)">'
        r"<svg.*?</svg>([^<]+)</button>",
        markup,
    )
    assert pills == [
        ("free", "free", "Free"),
        ("done", "done", "Delivered"),
        ("dropped", "dropped", "Dropped"),
        ("unknown", "unknown", "Not read"),
    ]


def test_the_lot_select_names_each_lot_and_the_rest() -> None:
    assert options(plan_tab(MIXED), "filter-lot") == [
        ("", "All lots"),
        ("0", "Lot B"),
        ("1", "The &lt;third&gt;"),
        ("none", "Not in a lot"),
    ]


def test_the_holder_select_names_each_full_name_alphabetically() -> None:
    assert options(plan_tab(MIXED), "filter-holder") == [
        ("", "All holders"),
        ("0", "acme-zoe[bot]"),
        ("1", "Ann Lee"),
        ("none", "No holder"),
    ]


def test_a_select_with_a_single_choice_is_not_written() -> None:
    markup = plan_tab(page((item("D1"), item("D2"))))
    assert "<select" not in markup
    one = page((item("D1", holder="Ann"),), (build.lot("B", ("D1",)),))
    assert "<select" not in plan_tab(one)


def test_the_status_line_at_rest_counts_in_the_right_number() -> None:
    assert '<span role="status">4 deliverables</span>' in plan_tab(MIXED)
    assert '<span role="status">1 deliverable</span>' in plan_tab(page((item("D1"),)))


def test_each_row_carries_its_rank_state_holders_and_lots() -> None:
    rows = re.findall(
        r'<li class="row-item" data-n="(\d+)" data-state="(\w+)"'
        r' data-holders="([\d ]*)" data-lots="([\d ]*)">',
        plan_tab(MIXED),
    )
    assert sorted(rows) == [
        ("0", "done", "0", "0"),
        ("1", "unknown", "", "1"),
        ("2", "free", "1", "1"),
        ("3", "dropped", "1", ""),
    ]


def test_a_plan_that_cannot_be_drawn_keeps_its_filters() -> None:
    broken = page((item("D1"), item("D2")), (build.lot("B", ("D1",), ("B",)),))
    markup = plan_tab(broken)
    assert options(markup, "filter-lot") == [("", "All lots"), ("0", "Lot B"), ("none", "Not in a lot")]


def test_two_lots_of_one_id_are_two_choices() -> None:
    lots = (build.lot("B", ("D1",), name="First"), build.lot("B", ("D2",), name="Second"))
    markup = plan_tab(page((item("D1"), item("D2")), lots))
    assert options(markup, "filter-lot") == [("", "All lots"), ("0", "First"), ("1", "Second")]


def test_no_forbidden_character_in_the_words() -> None:
    form = plan_tab(MIXED).split("</form>")[0]
    assert not re.search("[\u2014\u2026\u2190-\u21ff]", form)


def test_the_controls_never_print_and_the_line_only_while_filtered() -> None:
    printed = CSS[CSS.index("/* Filters on paper") :]
    printed = printed[: printed.index("\n}")]
    for selector in (".filters:not(.filtered)", ".find", ".choices", ".clear"):
        assert selector in printed
