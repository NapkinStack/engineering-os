"""What each tab plays the first time it is seen, and what comes from the side chosen on a shelf."""

from functools import partial
from pathlib import Path
from typing import Any

import page_samples as samples
import page_serving as serving
import page_showcase as show
import pytest
from page_moving import AT_ONCE, ENDED, HOLD, MOVING, whole

from napkinstack.status_page.render import render

WIDE = {"width": 1440, "height": 900}
LOW = {"width": 390, "height": 600}
SEEN = "[...document.querySelectorAll('#overview .states dd')].map(e => getComputedStyle(e, '::after').content)"
NUMBERS = "[...document.querySelectorAll('#overview .states dd, .figure .count')].map(e => e.textContent)"
# A reading frame, twice: what is reached is told after the page is drawn.
FRAMES = "new Promise(done => setTimeout(done, 150)).then(() => 0)"


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("arrivals") / "index.html"
    file.write_text(render(show.full()), encoding="utf-8")
    return Path(file).as_uri()


@pytest.fixture(scope="module")
def merging(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("merging") / "index.html"
    file.write_text(render(samples.overview_page()), encoding="utf-8")
    return Path(file).as_uri()


@pytest.fixture(scope="module")
def agreeing(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("agreeing") / "index.html"
    file.write_text(render(show.finished()), encoding="utf-8")
    return Path(file).as_uri()


@pytest.fixture
def opened(opened: Any) -> Any:
    return partial(opened, viewport=WIDE)


def _of(tab: Any, *names: str) -> list[list[Any]]:
    return [one for one in tab.evaluate(MOVING) if one[0].split()[0] in names]


def test_the_numbers_count_over_numbers_that_never_change(opened: Any) -> None:
    final = opened(reduced_motion="reduce").evaluate(NUMBERS)
    tab = opened(init=AT_ONCE)
    assert tab.evaluate(NUMBERS) == final and any(int(one) for one in final)
    counting = [one for one in tab.evaluate(MOVING) if "--count" in one[2]]
    assert len(counting) == sum(int(one) > 0 for one in final)
    assert {end for *_, end in counting} == {420}
    spoken = tab.evaluate(SEEN)
    assert all(one == "none" or one.endswith('/ ""') for one in spoken), "the drawing is not read aloud"
    tab.evaluate(ENDED)
    tab.wait_for_function("() => !document.querySelector('.counting')")
    assert set(tab.evaluate(SEEN)) == {"none"}


def test_the_drawing_counts_up_to_the_number(opened: Any) -> None:
    tab = opened(init=AT_ONCE)
    at = (
        "ms => { const one = document.querySelector('#overview .states dd.counting');"
        " one.getAnimations()[0].currentTime = ms;"
        " return [+getComputedStyle(one).getPropertyValue('--count'), +one.textContent]; }"
    )
    assert tab.evaluate(at, 0)[0] == 0
    drawn, number = tab.evaluate(at, 419.9)
    assert drawn == number > 0


def test_no_number_counts_in_forced_colours(opened: Any) -> None:
    tab = opened(init=AT_ONCE, forced_colors="active")
    assert [one for one in tab.evaluate(MOVING) if "--count" in one[2]] == []


def test_paper_shows_the_numbers_themselves(opened: Any) -> None:
    tab = opened(init=AT_ONCE)
    tab.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert tab.locator(".counting").count() == 0


def test_the_links_are_drawn_after_the_cards(opened: Any) -> None:
    tab = opened(init=AT_ONCE)
    assert [(how, end) for _, _, how, end in _of(tab, "links")] == [("clipPath", 600)]


def test_history_grows_its_piles_and_raises_its_cards(opened: Any) -> None:
    tab = opened("#history", init=AT_ONCE)
    piles = _of(tab, "sheets")
    assert len(piles) == tab.locator(".cycle-pile .sheets").count()
    assert {how for _, _, how, _ in piles} == {"transform"} and max(end for *_, end in piles) <= 600


def test_decisions_lands_its_tiles_and_grows_its_bar(opened: Any) -> None:
    tab = opened("#decisions", init=AT_ONCE)
    tiles = _of(tab, "tile")
    assert len(tiles) == tab.locator(".weeks .tile").count()
    assert max(end for *_, end in tiles) <= 600
    tab.evaluate(ENDED)
    tab.click("#tab-plan")
    tab.evaluate(ENDED)
    tab.click("#tab-decisions")
    assert _of(tab, "tile") == [], "once"


def test_versions_joins_the_two_that_agree_once_and_leaves_apart_the_others(opened: Any, agreeing: str) -> None:
    tab = opened("#versions", page=agreeing, init=AT_ONCE)
    assert [(how, end) for *_, how, end in tab.evaluate(MOVING)] == [("clipPath", 420)]
    tab.evaluate(ENDED)
    tab.click("#tab-plan")
    tab.evaluate(ENDED)
    tab.click("#tab-versions")
    assert "clipPath" not in [how for *_, how, _ in tab.evaluate(MOVING)], "once"
    assert opened("#versions", init=AT_ONCE).evaluate(MOVING) == []


@pytest.mark.parametrize("name", ["history", "decisions", "versions"])
@pytest.mark.parametrize("how", ["keyboard", "reduced"])
def test_a_tab_plays_nothing_by_the_keyboard_or_reduced(opened: Any, agreeing: str, name: str, how: str) -> None:
    page = {"page": agreeing} if name == "versions" else {}
    tab = opened("#plan", **page, init=HOLD, **({"reduced_motion": "reduce"} if how == "reduced" else {}))
    tab.evaluate(ENDED)
    if how == "reduced":
        tab.click(f"#tab-{name}")
    else:
        tab.focus("#tab-plan")
        for _ in range({"history": 2, "decisions": 3, "versions": 4}[name]):
            tab.keyboard.press("ArrowRight")
    assert tab.locator(f"#{name}").is_visible()
    tab.evaluate(FRAMES)
    assert tab.evaluate(MOVING) == []


NEXT = ".merges .next, .merges > ol > li"
OPACITY = f"[...document.querySelectorAll('{NEXT}')].map(e => +getComputedStyle(e).opacity)"


def _low(opened: Any, merging: str) -> Any:
    tab = opened(page=merging, viewport=LOW)
    tab.wait_for_function(serving.STILL)
    tab.evaluate("""() => {
      window.risen = [];
      const animate = Element.prototype.animate;
      Element.prototype.animate = function (...all) {
        if (this.closest('.merges')) risen.push(all[0][0].opacity);
        return animate.apply(this, all);
      };
    }""")
    assert tab.evaluate(f"document.querySelector('{NEXT}').getBoundingClientRect().top > innerHeight")
    return tab


def test_what_lies_lower_rises_once_as_it_is_reached(opened: Any, merging: str) -> None:
    tab = _low(opened, merging)
    assert set(tab.evaluate(OPACITY)) == {1}, "readable before it is reached"
    tab.evaluate("scrollTo(0, document.body.scrollHeight)")
    tab.wait_for_function("() => risen.length")
    tab.wait_for_function(serving.STILL)
    risen = tab.evaluate("risen")
    assert set(risen) == {0.6}
    tab.evaluate("scrollTo(0, 0)")
    tab.evaluate(FRAMES)
    tab.evaluate("scrollTo(0, document.body.scrollHeight)")
    tab.evaluate(FRAMES)
    assert len(tab.evaluate("risen")) == len(risen) <= tab.locator(NEXT).count()


@pytest.mark.parametrize("how", ["key", "tab"])
def test_what_the_keyboard_reaches_does_not_rise(opened: Any, merging: str, how: str) -> None:
    tab = _low(opened, merging)
    if how == "key":
        tab.keyboard.press("End")
    else:  # left and found again, its first view is over
        tab.click("#tab-plan")
        tab.click("#tab-overview")
    tab.evaluate("scrollTo(0, document.body.scrollHeight)")
    tab.evaluate(FRAMES)
    assert tab.evaluate("risen") == []


def _from(tab: Any, part: str) -> float:
    first = f"document.querySelector('{part}').getAnimations()[0].effect.getKeyframes()[0].transform"
    return float(tab.evaluate(first).split("(")[1].split("px")[0])


def test_a_decision_comes_from_the_side_chosen_and_its_bar_grows(opened: Any) -> None:
    tab = opened("#decisions", init=HOLD)
    tab.evaluate(ENDED)
    tab.click(".weeks .tile >> nth=1")
    shown = ".record:not([hidden])"
    assert _from(tab, f"{shown} > *") == -14
    assert [(what, how, end) for what, _, how, end in tab.evaluate(MOVING) if what == "rect"] == [
        ("rect", "transform", 540)
    ]
    tab.evaluate(ENDED)
    tab.click(".weeks .tile >> nth=2")
    assert _from(tab, f"{shown} > *") == 14
    tab.evaluate(ENDED)
    tab.keyboard.press("ArrowLeft")
    assert [one for one in tab.evaluate(MOVING) if one[2] != "transform" or one[3] != 150] == []


def test_the_box_glides_to_the_pile_chosen(opened: Any) -> None:
    tab = opened("#history", init=HOLD)
    tab.evaluate(ENDED)
    piles = tab.locator(".cycle-pile")
    last, first = tab.locator(".cycle-pile[aria-selected=true]").bounding_box()["x"], piles.first.bounding_box()["x"]
    piles.first.click()
    box = "document.getAnimations().find(a => a.effect.pseudoElement === '::before').effect"
    start = tab.evaluate(f"{box}.getKeyframes()[0].transform")
    assert float(start.split("(")[1].split("px")[0]) == pytest.approx(last - first, abs=1)
    assert tab.evaluate(f"{box}.getComputedTiming().duration") == 240
    assert _from(tab, ".shelf-label:not([hidden]) > *") == -14
    tab.evaluate(ENDED)
    tab.keyboard.press("ArrowRight")
    assert tab.evaluate(MOVING) == []


def test_the_tour_fades_in_by_the_pointer_alone(opened: Any) -> None:
    tab = opened(init=HOLD)
    tab.evaluate(ENDED)
    tab.click(".tour-button")
    assert [(how, end) for _, _, how, end in _of(tab, "tour")] == [("opacity,transform", 200)]
    tab.evaluate(ENDED)
    tab.click(".tour-close")
    tab.focus(".tour-button")
    tab.keyboard.press("Enter")
    assert tab.is_visible(".tour") and _of(tab, "tour") == []


def test_a_reading_plays_no_arrival_again(served: Any) -> None:
    one = served("", whole(), viewport=WIDE)
    one.tab.wait_for_function(serving.STILL)
    one.tab.evaluate("""() => { window.again = []; const animate = Element.prototype.animate;
      Element.prototype.animate = function (...all) { again.push(this.className); return animate.apply(this, all); }; }""")
    one.read(whole())
    one.read(serving.having(whole(), D5=serving.State.REVIEW), 2)
    assert one.tab.locator(".counting").count() == 0
    numbers = one.tab.evaluate(NUMBERS)
    assert numbers == served("", serving.having(whole(), D5=serving.State.REVIEW)).tab.evaluate(NUMBERS)
