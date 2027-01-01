"""The Guide tab: how a team works with nstack, and what the words and figures mean."""

import re

import page_builders as build
import pytest
from page_css import CSS
from page_html import _reaches, read

from napkinstack.purpose import PURPOSE
from napkinstack.status_page.assets import STYLE_FILES
from napkinstack.status_page.guide_tab import guide_tab
from napkinstack.status_page.guide_work import COMMANDS, ROAD, commands_and_words
from napkinstack.status_page.lots_map import icon
from napkinstack.status_page.model import State, Unread
from napkinstack.status_page.render import render

GUIDE_SHEET = re.sub(
    r"/\*.*?\*/", "", next(f for f in STYLE_FILES if f.name == "guide.css").read_text("utf-8"), flags=re.S
)


def guide():
    """The tab as a tree: what it says does not depend on the page read."""
    return read(guide_tab(build.page()))


def part(ident):
    (found,) = [one for one in guide().find("section") if one.attrs["id"] == ident]
    return found


def test_the_parts_in_order_each_named_by_its_title_and_led_to_by_a_link():
    sections = guide().find("section")
    assert [one.find("h3")[0].text for one in sections] == [
        "From an idea to a delivery",
        "Who does what",
        "Find a command or a word",
        "How to read a lot",
        "The life of a deliverable",
        "Where the figures come from",
    ]
    (nav,) = guide().find("nav")
    assert [one.attrs["href"] for one in nav.find("a")] == [f"#{one.attrs['id']}" for one in sections]
    for one in sections:
        assert one.attrs["aria-labelledby"] == one.find("h3")[0].attrs["id"]


def test_no_id_is_written_twice_on_a_page_with_the_same_lot():
    lots = (build.lot("B", ("D1",)),)
    page = build.page((build.deliverable("D1"),), lots, cycle=build.cycle())
    ids = re.findall(r' id="([^"]+)"', render(page))
    assert len(ids) == len(set(ids))


def test_the_words_of_the_guide_carry_no_dash_ellipsis_or_arrow():
    """What a command is for is said by `purpose.py`, in the words of `--help`."""
    own = re.sub(r'<div class="commands">.*?</ul></div>\n</div>', "", guide_tab(build.page()), flags=re.S)
    assert "nstack claim" in own and "nstack doctor" not in own
    assert not set("\u2014\u2026\u2192\u2190\u21d2\u21d0") & set(own)


def test_the_road_has_eight_steps_that_each_say_who_what_and_what_you_do():
    steps = part("the-road").find("li", "step")
    assert [one.find("span", "num")[0].text for one in steps] == list("12345678")
    assert [one.find("dt")[0].text for one in steps] == ["You"] * 8
    assert [one.find("p", "by")[0].text for one in steps] == [
        "You and an agent", "You decide", "You decide", "An agent or a person",
        "Its holder", "Someone else", "Its holder", "You decide",
    ]
    assert "by your CI or by the command below" in steps[5].find("p", "what")[0].text, "where a CI runs them"
    assert part("the-road").find("ol", "steps")[0].attrs["aria-live"] == "polite", "a step shown is read out"
    drawn = [one.find("dd", "example") for one in steps]
    assert [one[0].classes[1] if one else None for one in drawn] == [
        None, None, "free", "progress", "progress", "review", "done", "accepted",
    ]
    assert all(one[0].find("svg") for one in drawn if one)
    tabs = {one.attrs["href"] for one in part("the-road").find("a")}
    assert tabs == {"#overview", "#plan", "#who", "#history"}


def test_the_decider_has_three_choices_at_the_end_date_of_a_cycle():
    (you, *_) = part("who-decides").find("article")
    assert "Choose to ship, reframe or stop when a cycle reaches its end date" in [one.text for one in you.find("li")]


def test_each_command_the_guide_names_exists_and_says_its_purpose():
    shown = [name for _, names in COMMANDS for name in names]
    assert len(shown) == len(set(shown)) and set(shown) <= set(PURPOSE)
    assert {one.command for one in ROAD if one.command} <= set(shown)
    entries = read(commands_and_words()).find("li", "entry")
    for name, one in zip(shown, entries, strict=True):
        purpose, examples = PURPOSE[name]
        (summary,) = one.find("summary")
        assert summary.find("code")[0].text == f"nstack {name}"
        said = summary.find("span")[0].text[:-1] + " " + one.find("p")[0].text
        letters = [re.sub(r"\W", "", text).lower() for text in (said, purpose)]
        assert letters[0] == letters[1], "the whole purpose, in two parts"
        assert one.find("p", "try")[0].text == examples[0][1]


def test_the_example_is_a_lot_in_progress_numbered_at_six_places_and_not_read_out():
    (napkin,) = guide().find("ul", "napkin")
    assert napkin.attrs["aria-hidden"] == "true"
    (lot,) = napkin.find("li", "lot")
    assert "progress" in lot.classes
    assert [lot.find("p", cls)[0].text for cls in ("name", "is")] == [
        "BD101, D102 and 1 more",
        "In progressRobin",
    ]
    assert [one.classes for one in lot.find("p", "strip")[0].find("i")] == [
        ("done",),
        ("progress",),
        ("free",),
    ]
    assert [one.text for one in napkin.find("li", "marks")[0].find("span", "num")] == list("123456")


def test_six_notes_one_per_number_each_with_its_decorative_line():
    (notes,) = guide().find("ol", "notes")
    said = [one.text for one in notes.find("li")]
    assert [one.split(":")[0] for one in said] == [
        "1 Key",
        "2 Deliverables",
        "3 State sentence",
        "4 Holder",
        "5 Strip",
        "6 Link",
    ]
    assert all(one.endswith(".") for one in said)
    (lines,) = guide().find("svg", "leaders")
    assert lines.attrs["aria-hidden"] == "true" and len(lines.find("path")) == len(said)
    assert not [one for one in (lines, *lines.all()) if "style" in one.attrs]


# state, its word, a part of what makes it so
STATES = [
    ("free", "Free", "Nobody holds it"),
    ("progress", "In progress", "Someone holds it"),
    ("review", "In review", "ready for review"),
    ("done", "Delivered", "merged"),
    ("accepted", "Accepted", "accepted"),
    ("waiting", "Waiting", "of a lot only"),
    ("deferred", "Deferred", "later cycle"),
    ("dropped", "Dropped", "Given up"),
    ("unknown", "Not read", "not guessed"),
]


def test_the_life_of_a_deliverable_gives_each_state_its_drawing_and_meaning():
    life = part("the-life-of-a-deliverable")
    main, rarer = [one for one in life.children if one.tag in ("ol", "ul")]
    assert (main.tag, len(main.children), rarer.tag) == ("ol", 5, "ul")
    rows = [*main.children, *rarer.children]
    assert [(one.classes[0], one.find("p", "is")[0].text) for one in rows] == [
        (state, word) for state, word, _ in STATES
    ]
    for row, (state, _, meaning) in zip(rows, STATES, strict=True):
        said = [one.text for one in row.find("p") if "is" not in one.classes]
        assert len(said) == (2 if row in main.children else 1) and meaning in said[0]
        (drawn,) = row.find("p", "is")[0].find("svg")
        expected = read(icon(State(state))).find("svg")[0]
        assert [(one.tag, one.attrs) for one in drawn.all()] == [(n.tag, n.attrs) for n in expected.all()]


@pytest.mark.parametrize(
    ("word", "meaning"),
    [
        ("Cycle", "end date is a limit"),
        ("Deliverable", "numbered D"),
        ("Lot", "one pull request"),
        ("PR", "Pull request"),
        ("Main", "reference version"),
        ("Test sheet", "trials"),
        ("Verifier", "did not write"),
        ("Attest", "recorded as proof"),
        ("ADR", "decision record"),
        ("PDR", "what the product does"),
        ("Check date", "look back"),
        ("Reading", "was met"),
        ("Session", "conversation with an agent"),
        ("Holder", "taken the work"),
    ],
)
def test_each_word_used_is_defined(word, meaning):
    (words,) = [one for one in guide().find("div", "group") if one.attrs.get("id") == "words-used-here"]
    pairs = dict(zip([n.text for n in words.find("dt")], [n.text for n in words.find("dd")], strict=True))
    assert len(pairs) == 14 and meaning in pairs[word]


def _selectors():
    """Every selector of the sheet that styles the Guide, without its `#guide`."""
    preludes = re.findall(r"([^{}]+)\{", GUIDE_SHEET)
    found = [" ".join(one.split()) for prelude in preludes for one in prelude.split(",")]
    return [re.sub(r"^#guide >? ?", "", one) for one in found if one.startswith("#guide")]


# The parts of the tab that the sheet lays out: a part without its rule falls back to the browser's look.
LAID_OUT = (
    ["section", ".leaders", ".napkin", ".marks", ".marks .num", ".marks::after", "li.unread"]
    + ["ol.notes", "ol.notes > li", "ol.notes .num", "ol.life", "ol.life > li", "ol.life ~ ul"]
)


def test_no_rule_of_the_guide_is_dead_and_each_part_state_and_mark_has_its_own():
    written = read(guide_tab(build.page(unread=(Unread("plan", "the file is missing"),)))).all()
    selectors = _selectors()
    for one in selectors:
        # `a ~ b` and `:nth-child` say where, not what: the last element must exist.
        assert _reaches(re.sub(r":nth-child\([^)]*\)", "", one.replace("ol.life ~ ", "")), written), one
    assert not set(LAID_OUT) - set(selectors)
    for state, _, _ in STATES:
        assert any(one.endswith(f"li.{state} .i") for one in selectors), state
    placed = [one for one in selectors if re.fullmatch(r"\.marks \.n\d", one)]
    assert placed == [f".marks .n{no}" for no in range(1, 7)]


def test_the_sheet_of_the_guide_uses_only_tokens_that_exist():
    used = set(re.findall(r"var\(--([\w-]+)", GUIDE_SHEET))
    assert used and used <= set(re.findall(r"--([\w-]+):", CSS))


def test_the_leader_lines_are_drawn_and_let_the_pointer_through():
    wide = CSS[CSS.index("@media (min-width: 1040px)") :]
    assert "pointer-events: none" in wide.split("#guide .annotated .leaders {")[1].split("}")[0]
    assert "stroke:" in wide.split("#guide .annotated .leaders path {")[1].split("}")[0]
