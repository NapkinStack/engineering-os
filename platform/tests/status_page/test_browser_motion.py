"""The first display of the bars and the finished cycle, in a real browser."""

from datetime import date, datetime
from functools import partial
from pathlib import Path
from typing import Any

import page_builders as build
import pytest

from napkinstack.status_page.model import Ledger, Page, State, Tokens
from napkinstack.status_page.render import render

# What moves just now: the element, its pseudo-element, and when it ends.
MOVING = (
    "document.getAnimations().filter(a => !(a instanceof CSSTransition)).map(a => {"
    " const t = a.effect.getComputedTiming(), e = a.effect.target;"
    " return [e.closest('section')?.id, e.getAttribute('class') || e.tagName,"
    " a.effect.pseudoElement, t.delay + t.duration] })"
)
ENDED = (
    "Promise.all(document.getAnimations().map(a => (a.play(), a.finished)))"
    ".then(() => new Promise(requestAnimationFrame)).then(() => null)"
)
# Every animation is held at its start as soon as the script made it: a slow machine misses none.
HOLD = (
    "const hold = () => document.getAnimations().forEach(a => a.pause());"
    "addEventListener('DOMContentLoaded', hold); addEventListener('click', hold)"
)
SEEN = (
    "delete document.hidden; document.dispatchEvent(new Event('visibilitychange'));"
    "document.getAnimations().forEach(a => a.pause())"
)
# The boxes that follow the bars, as a reader sees them, and the width of the page; cards rise by themselves.
PLACES = (
    "[document.documentElement.scrollWidth, ...[...document.querySelectorAll("
    "'main section.shown :is(h2, h3, p:not(.strip, .lot *), .row, .states, .dates), footer')]"
    ".map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height] })]"
)
HIDE = (
    "Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});"
    "document.dispatchEvent(new Event('visibilitychange'))"
)
# The final frame: the transform of each filled track's cover (none drawn) or of the underline.
COVERS = (
    "[...document.querySelectorAll('#plan .track:has(.on)')]"
    ".map(t => getComputedStyle(t, '::before').transform)"
)
LINE = "getComputedStyle(document.querySelector('.cycle .pen')).transform"
GONE = "matrix(0, 0, 0, 1, 0, 0)"


def _page(*states: State) -> Page:
    items = tuple(build.deliverable(f"D{n}", s, title="Title") for n, s in enumerate(states))
    lots = (build.lot("A", tuple(item.id for item in items), name="Lot"),)
    cycle = build.cycle(
        name="Now", file="cycles/now.md", start=date(2026, 12, 15), end=date(2026, 12, 28), length=13
    )
    project = build.project(read_at=datetime(2026, 12, 20, 9, 0))
    ledger = Ledger("Now", cycle.start, cycle.last, True, 1, 1, 0, (Tokens("model", 4, 3, 2, 1),), ())
    return build.page(items, lots, project=project, cycle=cycle, needs=(), ledger=ledger)


def _write(folder: Path, name: str, page: Page) -> str:
    file = folder / f"{name}.html"
    file.write_text(render(page), encoding="utf-8")
    return file.as_uri()


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("motion")


@pytest.fixture
def opened(opened: Any) -> Any:
    return partial(opened, init=HOLD)


@pytest.fixture(scope="module")
def address(folder: Path) -> str:
    return _write(folder, "finished", _page(State.DONE, State.ACCEPTED, State.DONE))


@pytest.fixture(scope="module")
def unfinished(folder: Path) -> str:
    return _write(folder, "unfinished", _page(State.DONE, State.REVIEW, State.FREE))


def test_overview_grows_its_bars_and_underlines_within_the_times(opened: Any) -> None:
    tab = opened()
    moving = tab.evaluate(MOVING)
    wave = {"band b0", "band b1", "band b2", "top", "mark", "check"}
    assert {name for _, name, _, _ in moving} == {"days", "strip", "pen", "lot done", "counting"} | wave
    assert {section for section, _, _, _ in moving} == {"overview"}
    assert max(end for _, name, _, end in moving if name in ("days", "strip")) == 600
    assert max(end for _, name, _, end in moving if name.startswith("band")) <= 450
    assert [end for _, name, _, end in moving if name == "top"] == [600]
    assert sorted(end for _, name, _, end in moving if name == "pen") == [300, 800]  # the headline's first


def test_the_end_of_the_wave_leaves_the_underline_to_be_drawn(opened: Any) -> None:
    tab = opened()
    tab.evaluate(
        "document.getAnimations().filter(a => a.animationName === 'wave').forEach(a => a.finish());"
        "new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(null))))"
    )
    assert "pen" in [name for _, name, _, _ in tab.evaluate(MOVING)]


def test_the_frames_of_the_celebration(opened: Any) -> None:
    tab = opened()
    waves = "document.getAnimations().filter(a => a.animationName === 'wave')"
    delays = tab.evaluate(f"{waves}.map(a => a.effect.getTiming().delay)")
    assert delays == [0, 30, 60]
    at = (
        "ms => { document.getAnimations().forEach(a => { a.currentTime = ms });"
        " const look = s => getComputedStyle(document.querySelector('#overview ' + s));"
        " return [look('.days').transform, look('.strip').transform,"
        " look('.top .mark').opacity, look('.top .check').opacity] }"
    )
    assert tab.evaluate(at, 0) == [GONE, GONE, "1", "0"]
    assert tab.evaluate(at, 500)[2:] == ["1", "0"]
    tab.evaluate("document.getAnimations().forEach(a => a.finish())")
    look = "s => getComputedStyle(document.querySelector('.cycle .top ' + s)).opacity"
    assert [tab.evaluate(look, part) for part in (".mark", ".check")] == ["0", "1"]


def test_an_unfinished_cycle_plays_no_celebration(opened: Any, unfinished: str) -> None:
    tab = opened(page=unfinished)
    assert {name for _, name, _, _ in tab.evaluate(MOVING)} == {
        "days",
        "strip",
        "pen",
        "sheet",
        "lot progress",
        "counting",
        "count counting",
    }


def test_a_tab_grows_its_bars_once_by_the_mouse_and_no_icon_is_scaled(opened: Any) -> None:
    tab = opened()
    tab.click("#tab-plan")
    moving = [m for m in tab.evaluate(MOVING) if m[0] == "plan" and m[1] != "shown fade"]
    assert [(name, pseudo) for _, name, pseudo, _ in moving] == [("track", "::before")] * 3
    assert max(end for _, _, _, end in moving) == 600
    tab.evaluate(ENDED)
    tab.click("#tab-overview")
    tab.click("#tab-plan")
    assert [m for m in tab.evaluate(MOVING) if m[1] not in ("shown fade", "A")] == []  # "A": the tab's line


def test_the_token_bars_grow(opened: Any) -> None:
    tab = opened()
    tab.click("#tab-who")
    assert [name for section, name, _, _ in tab.evaluate(MOVING) if section == "who" and name == "rect"] == ["rect"] * 4


def test_the_keyboard_moves_nothing_then_or_later(opened: Any) -> None:
    tab = opened()
    tab.focus("#tab-overview")
    tab.keyboard.press("ArrowRight")
    assert tab.evaluate(MOVING) == []
    tab.click("#tab-overview")
    tab.click("#tab-plan")
    assert [m for m in tab.evaluate(MOVING) if m[1] not in ("shown fade", "A")] == []  # "A": the tab's line


def test_the_celebration_waits_until_overview_is_seen(opened: Any) -> None:
    tab = opened("#plan")
    assert {section for section, _, _, _ in tab.evaluate(MOVING)} == {"plan"}
    tab.click("#tab-overview")
    assert [end for _, name, _, end in sorted(tab.evaluate(MOVING), key=lambda m: m[3]) if name == "pen"] == [
        300,
        800,
    ]
    tab.evaluate(ENDED)
    tab.click("#tab-plan")
    tab.click("#tab-overview")
    assert "pen" not in [name for _, name, _, _ in tab.evaluate(MOVING)]


def test_reduced_motion_shows_the_final_frame_at_once(opened: Any) -> None:
    tab = opened(reduced_motion="reduce")
    assert tab.evaluate(MOVING) == []
    for name in ("plan", "who", "overview"):
        tab.click(f"#tab-{name}")
        assert tab.evaluate(MOVING) == []
    assert tab.evaluate(LINE) == "none"
    tab.click("#tab-plan")
    assert tab.evaluate(COVERS) == [GONE] * 3


@pytest.mark.parametrize("leave", [HIDE, "dispatchEvent(new Event('beforeprint'))"])
def test_paper_and_a_tab_left_behind_hold_the_final_frame(opened: Any, leave: str) -> None:
    tab = opened()
    assert tab.evaluate(MOVING)
    tab.evaluate(leave)
    assert tab.evaluate(MOVING) == []
    assert tab.evaluate(LINE) == "none"


@pytest.mark.parametrize("leave", [HIDE, "dispatchEvent(new Event('beforeprint'))"])
def test_leaving_while_the_tracks_grow_ends_them(opened: Any, leave: str) -> None:
    tab = opened()
    tab.click("#tab-plan")
    tab.evaluate(leave)
    assert [m for m in tab.evaluate(MOVING) if m[1] not in ("shown fade", "A")] == []  # "A": the tab's line
    assert tab.evaluate(COVERS) == [GONE] * 3


def test_a_page_loaded_in_the_background_moves_when_it_is_seen(opened: Any, address: str) -> None:
    tab = opened()
    tab.add_init_script("Object.defineProperty(document, 'hidden', {configurable: true, get: () => true})")
    tab.reload()
    assert tab.evaluate(MOVING) == []
    tab.evaluate(SEEN)
    assert [end for _, name, _, end in sorted(tab.evaluate(MOVING), key=lambda m: m[3]) if name == "pen"] == [
        300,
        800,
    ]


@pytest.mark.parametrize("width", [1440, 390])
def test_nothing_moves_in_the_layout(opened: Any, width: int) -> None:
    tab = opened(viewport={"width": width, "height": 900})
    during = tab.evaluate(PLACES)
    tab.evaluate(ENDED)
    assert tab.evaluate(PLACES) == during


def test_without_the_script_the_final_frame_is_there(opened: Any) -> None:
    tab = opened(java_script_enabled=False)
    assert tab.locator(".cycle .pen").is_visible()
    assert tab.evaluate(LINE) == "none"
    assert tab.evaluate(COVERS) == [GONE] * 3
