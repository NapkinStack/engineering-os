"""What is true of the whole sheet however it is written; how the page looks: `test_browser_look.py`."""

import re

import pytest
from page_css import CSS, SCRIPT, paths, pattern, plain, rules
from page_html import elements_of
from page_showcase import every_page

from napkinstack.status_page.model import State
from napkinstack.status_page.render import render

RULES = list(rules())
ELEMENTS = [element for page in every_page() for element in elements_of(render(page))]
PATHS = paths(ELEMENTS)
WRITTEN = {name for element in ELEMENTS for name in element.classes}
SELECTORS = {selector for rule in RULES for selector in rule.selectors}
THEMES = ("light", "dark")
# The script puts a block of Plan there, its letter dressed as the title; the Guide's road is walked by it.
ROAD = re.compile(r"\.(?:road\.on|road-line|dot|piece|moves|playing)(?![\w-])")
WALKED = {one for one in SELECTORS if ROAD.search(one)}
MOVED = WALKED | {one for one in SELECTORS if one.startswith(".panel-slot ") or ".letter" in one}


def _reaches(selector: str) -> bool:
    return bool(pattern(selector, WRITTEN).search(PATHS))


def _tokens(theme: str, at: str = "") -> dict[str, str]:
    names = {":root", f':root[data-theme="{theme}"]'} if not at else {":root", ":root:not([data-theme])"}
    found: dict[str, str] = {}
    for rule in RULES:
        if rule.at in ("", at) and names.intersection(rule.selectors):
            found |= rule.body
    return {name: value for name, value in found.items() if name != "color-scheme"}


def test_the_reading_tells_a_rule_that_reaches_nothing() -> None:
    lines = paths(
        elements_of('<ul id="u" class="a"><li class="b c"><p><i class="on"></i></p><i></i></li></ul>')
    )
    for selector, met in {
        "ul#u.a > li.b.c": True,
        ".a i:not(.on)": True,
        ".a > i": False,
        "p > i:not(.on)": False,
        "li:is(.b, .z) p + i": True,
        "ol.a": False,
        ".b.a": False,
        "li:has(p) i::before": True,
    }.items():
        assert bool(pattern(selector, {"a", "b", "c", "on", "z"}).search(lines)) is met, selector


def test_no_rule_reaches_nothing() -> None:
    """A rule written for a class the page never writes left a card unfinished."""
    assert {one for one in SELECTORS - MOVED if not _reaches(one)} == set()


def test_a_class_the_page_never_writes_is_set_by_a_script() -> None:
    named = {name for one in SELECTORS for name in re.findall(r"\.([a-z][\w-]*)", one)} - WRITTEN
    source = SCRIPT
    assert {name for name in named if not re.search(rf"""["'`. ]{name}\b""", source)} == set()


def test_every_state_written_has_its_own_rule() -> None:
    """A state without a drawing would show as a hole."""
    bare = set()
    for state in State:
        # Each selector that names the state, up to the element that carries it.
        named = [re.match(rf".*?\.{state}(?![\w-])[^\s>:]*", plain(one)) for one in SELECTORS]
        styled = [pattern(one[0], WRITTEN) for one in named if one]
        for element in ELEMENTS:
            if state in element.classes and not any(one.search(paths([element])) for one in styled):
                bare.add(" ".join((element.tag, *element.classes)))
    assert bare == set()


def test_no_colour_stands_outside_the_tokens() -> None:
    names = "white|black|gr[ae]y|silver|red|green|blue|orange|yellow|purple|brown|pink"
    colour = re.compile(
        rf"#[0-9a-f]{{3,8}}\b|\b(?:rgb|hsl|hwb|lab|lch|oklab|oklch)a?\(|\b(?:{names})\b", re.I
    )
    hard = [
        f"{one}: {value}" for rule in RULES for one, value in rule.body.items() if not one.startswith("--")
    ]
    assert [one for one in hard if colour.search(one.partition(":")[2])] == []


def test_every_token_named_exists_and_every_token_serves() -> None:
    known = {name for rule in RULES for name in rule.body if name.startswith("--")}
    named = set(re.findall(r"var\((--[\w-]+)", CSS))
    read = set(re.findall(r"--[a-z][\w-]*", SCRIPT))
    assert named - known - read == set()
    assert known - named - read == set()


def test_the_system_theme_and_the_chosen_one_are_the_same() -> None:
    assert _tokens("dark", "@media (prefers-color-scheme: dark)") == _tokens("dark")
    assert _tokens("light") == _tokens("no theme chosen")
    schemes = {
        one: rule.body["color-scheme"]
        for rule in RULES
        if "color-scheme" in rule.body
        for one in rule.selectors
    }
    assert schemes == {":root": "light dark", **{f':root[data-theme="{one}"]': one for one in THEMES}}


def _light(colour: str) -> float:
    parts = [int(colour[at : at + 2], 16) / 255 for at in (1, 3, 5)]
    red, green, blue = (
        part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in parts
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize(
    ("over", "grounds", "least"),
    [
        ("ink soft link", "page card sunk", 4.5),
        ("page", "ink", 4.5),  # the tooltip, the button that goes on
        ("card", "done", 4.5),  # the key of what is delivered
        ("done review progress waiting free deferred edge", "page card sunk", 3),  # lines and drawings
    ],
)
def test_what_is_read_stands_out_from_its_ground(theme: str, over: str, grounds: str, least: float) -> None:
    tokens = _tokens(theme)
    for one in over.split():
        for ground in grounds.split():
            dark, light = sorted(_light(tokens[f"--{name}"]) for name in (one, ground))
            assert (light + 0.05) / (dark + 0.05) >= least, f"{one} on {ground}"


def test_no_text_is_under_13px_and_nothing_is_asked_outside() -> None:
    sizes = [
        rule.body[one] for rule in RULES for one in ("font", "font-size", "--text-label") if one in rule.body
    ]
    assert min(int(size) for one in sizes for size in re.findall(r"(\d+)px(?!/|\s*\))", one)) >= 13
    assert not re.search(r"url\(|@import", CSS)


def test_the_focus_is_always_ringed() -> None:
    """One rule for all; the link of a card gives its ring to the card."""
    ringed = {one: rule.body["outline"] for rule in RULES for one in rule.selectors if "outline" in rule.body}
    assert ringed[":focus-visible"].split()[1:] == ["solid", "var(--link)"]
    assert {one for one, ring in ringed.items() if ring == "none" and "focus" in one} == {
        ".lot .name a:focus-visible"
    }
    assert ringed[".lot:has(a:focus-visible)"] == ringed[":focus-visible"]


def test_what_is_hidden_until_the_script_runs_is_given_no_display() -> None:
    hidden = paths(element for element in ELEMENTS if "hidden" in element.attrs)
    shown = {
        one
        for rule in RULES
        if rule.body.get("display", "none") != "none"
        for one in rule.selectors
        if ":not([hidden])" not in one and one not in WALKED and pattern(one, WRITTEN).search(hidden)
    }
    assert shown == set()


def test_reduced_motion_stops_all_that_moves_by_itself() -> None:
    welcome, still = "prefers-reduced-motion: no-preference", "@media (prefers-reduced-motion: reduce)"
    stopped = [
        rule for rule in RULES if rule.at == still and {"*", "*::before", "*::after"} <= {*rule.selectors}
    ]
    assert [rule.body for rule in stopped] == [{"animation": "none", "transition": "none"}]
    moving = {
        one
        for rule in RULES
        if welcome not in rule.at and rule.at != still
        for one in rule.selectors
        if any(name.startswith(("animation", "transition")) for name in rule.body)
        # The script starts the celebration and the change of theme where motion is welcome.
        if not one.startswith((".celebrate ", "::view-transition"))
    }
    assert moving == {".panel[open]"}
    [panel] = [
        rule.body["animation"] for rule in RULES if rule.at == still and ".panel[open]" in rule.selectors
    ]
    assert re.search(r"@keyframes " + panel.split()[0] + r" \{ from \{ opacity: 0; \} \}", CSS), (
        "it only fades"
    )


def test_paper_holds_no_control_and_cuts_no_block() -> None:
    paper: dict[str, dict[str, str]] = {}
    for rule in RULES:
        for one in rule.selectors if rule.at == "@media print" else ():
            paper[one] = paper.get(one, {}) | rule.body
    gone = {one for one, body in paper.items() if "none" in (body.get("display"), body.get("visibility"))}
    gone |= {one for one, body in paper.items() if body.get("visibility") == "hidden"}
    assert gone >= {
        *("nav", "header > .theme", "header > .tour-button", ".tour", ".tip", ".panel[open]"),
        *(".find", ".choices", ".clear", ".filters:not(.filtered)", ".record-filters:not(.filtered)"),
    }
    whole = {one for one, body in paper.items() if body.get("break-inside") == "avoid"}
    assert whole >= {".row-item", ".lot", ".next", ".lane", ".merges li", ".needs > li", ".flow li", ".record", ".record-row", "tr"}
    unfolded = {one for one, body in paper.items() if body.get("content-visibility") == "visible"}
    assert {one.partition("::")[0] for one in unfolded} >= {".more-needs", ".work-table", ".all-cycles", ".all-records"}
