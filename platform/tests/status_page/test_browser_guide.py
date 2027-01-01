"""The Guide, walked and searched in a real browser."""

from pathlib import Path
from typing import Any

import page_serving as serving
import page_showcase as show
import pytest
from page_moving import ENDED, HOLD, MOVING

from napkinstack.status_page.render import render

NAMES = ["Idea", "Frame", "Plan", "Take", "Build", "Check", "Deliver", "Close"]
SHOWN = "[...document.querySelectorAll('.step')].filter(e => e.checkVisibility()).map(e => e.querySelector('.step-name').textContent)"
# Where the example stands on the line: the step its middle is over, from 0 to 7.
AT = """() => {
  const [line, piece] = ['.road-line', '.piece'].map(s => document.querySelector(s).getBoundingClientRect());
  return Math.round((piece.x - line.x) / (line.width / 8) * 100) / 100;
}"""
PIECE = "[document.querySelector('.piece').className, document.querySelector('.piece').textContent]"
PAST = "[...document.querySelectorAll('.dot.past')].map(e => e.textContent)"
# How much of the line between the first and the last step is green, from 0 to 7.
GREEN = """() => {
  const [line, gone] = ['.road-line', '.gone'].map(s => document.querySelector(s).getBoundingClientRect());
  return Math.round(gone.width / (line.width / 8) * 100) / 100;
}"""
CURRENT = "[...document.querySelectorAll('.dot[aria-current]')].map(e => e.textContent)"
# The bar under "Pause" comes to its end, as it does by itself after some seconds.
FULL = """() => new Promise(done => {
  const play = document.querySelector('.play');
  play.addEventListener('animationiteration', () => requestAnimationFrame(() => done(null)), { once: true });
  play.getAnimations({ subtree: true })[0].currentTime = 5999;
})"""
# The bar is drawn: a click is told before the frame that starts it.
HALTED = "() => !document.querySelector('.playing')"
PLAYING = "() => document.querySelector('.play').getAnimations({ subtree: true })[0]?.currentTime > 0"
ENTRIES = "[...document.querySelectorAll('#commands-and-words .entry')].filter(e => e.checkVisibility()).map(e => e.querySelector('code, dt').textContent)"


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("guide") / "index.html"
    file.write_text(render(show.full()), encoding="utf-8")
    return Path(file).as_uri()


def _press(tab: Any, name: str) -> None:
    tab.get_by_role("button", name=name, exact=True).click()


def _stands(tab: Any, no: int) -> None:
    assert tab.evaluate(SHOWN) == tab.evaluate(CURRENT) == [NAMES[no]]
    assert tab.evaluate(AT) == tab.evaluate(GREEN) == no
    assert tab.evaluate(PAST) == NAMES[:no]
    for name, end in (("Back", 0), ("Next", 7)):
        button = tab.get_by_role("button", name=name, exact=True)
        assert button.get_attribute("aria-disabled") == str(no == end).lower()


def test_the_road_is_walked_by_its_names_and_by_back_and_next(opened: Any) -> None:
    tab = opened("#guide", reduced_motion="reduce")
    _stands(tab, 0)
    assert tab.evaluate(PIECE) == ["piece ", "Idea"]
    assert tab.get_attribute(".piece", "aria-hidden") == "true", "the card says it in words"
    tab.click(".moves > button:nth-child(2)", force=True)  # said disabled, and still takes the focus
    _stands(tab, 0)
    _press(tab, "Next")
    _stands(tab, 1)
    _press(tab, "Check")
    _stands(tab, 5)
    assert tab.evaluate(PIECE) == ["piece review", "D7"]
    _press(tab, "Close")
    tab.click(".moves > button:nth-child(3)", force=True)
    _stands(tab, 7)


def test_the_road_is_walked_by_the_keyboard(opened: Any) -> None:
    tab = opened("#guide", reduced_motion="reduce")
    tab.focus(".dot:nth-of-type(4)")
    tab.keyboard.press("Enter")
    _stands(tab, 3)
    tab.get_by_role("button", name="Next", exact=True).focus()
    for no in (4, 5, 6, 7, 7):
        tab.keyboard.press("Space")
        _stands(tab, no)
    assert tab.evaluate("document.activeElement.textContent") == "Next", "the focus stays at the end"


def test_the_road_moves_by_hand_and_is_there_at_once_by_the_keyboard(opened: Any) -> None:
    tab = opened("#guide", reduced_motion="no-preference", init=HOLD)
    tab.evaluate(ENDED)
    tab.click(".dot:nth-of-type(3)")
    moving = sorted((who.split()[0], how) for who, _, how, _ in tab.evaluate(MOVING))
    assert moving == [("gone", "transform"), ("piece", "transform"), ("step", "opacity,transform")]
    tab.evaluate(ENDED)
    tab.keyboard.press("Tab")
    tab.keyboard.press("Enter")
    assert tab.evaluate(SHOWN) == ["Take"] and tab.evaluate(MOVING) == []


def test_play_goes_from_step_to_step_and_ends_with_the_road(opened: Any) -> None:
    tab = opened("#guide", reduced_motion="no-preference")
    _press(tab, "Deliver")
    _press(tab, "Back")
    _press(tab, "Back")
    _press(tab, "Play")
    assert tab.evaluate(SHOWN) == ["Check"] and tab.inner_text(".play") == "Pause"
    tab.evaluate(FULL)
    assert tab.evaluate(SHOWN) == ["Deliver"] and tab.inner_text(".play") == "Pause"
    tab.evaluate(FULL)
    assert tab.evaluate(SHOWN) == ["Close"] and tab.inner_text(".play") == "Play"
    _press(tab, "Play")
    assert tab.evaluate(SHOWN) == ["Idea"], "from its start again"
    _press(tab, "Deliver")
    _press(tab, "Play")
    assert tab.evaluate(SHOWN) == ["Close"] and tab.inner_text(".play") == "Play", "nothing left to play"
    assert tab.locator(".playing").count() == 0


def test_play_leaves_the_time_to_read_a_step(opened: Any) -> None:
    tab = opened("#guide", reduced_motion="no-preference")
    _press(tab, "Play")
    tab.wait_for_function(PLAYING)
    bar = "document.querySelector('.play').getAnimations({ subtree: true })[0].effect.getTiming().duration"
    assert tab.evaluate(bar) == 6000


@pytest.mark.parametrize("how", ["Pause", "Next", "Plan", "another tab", "a press", "the card", "a key", "a scroll"])
def test_play_stops_when_the_reader_acts_or_leaves(opened: Any, how: str) -> None:
    tab = opened("#guide", reduced_motion="no-preference")
    _press(tab, "Play")
    tab.wait_for_function(PLAYING)
    if how == "another tab":
        tab.click("#tab-plan")
        tab.wait_for_function("() => !document.querySelector('.playing')")
        tab.click("#tab-guide")
    elif how == "a press":
        tab.click("#who-decides-title")
    elif how == "the card":
        tab.click(".step.now .what")
    elif how == "a key":
        tab.evaluate("document.querySelector('#guide-search').focus({ preventScroll: true })")
        assert tab.locator(".playing").count() == 1
        tab.evaluate("document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'a', bubbles: true }))")
    elif how == "a scroll":
        tab.evaluate("document.querySelector('#words-used-here').scrollIntoView({ behavior: 'instant', block: 'end' })")
    else:
        _press(tab, how) if how != "Plan" else tab.click(".dot:nth-of-type(3)")
    tab.wait_for_function(HALTED)
    assert tab.inner_text(".play") == "Play"
    assert tab.evaluate(SHOWN) == ["Plan" if how in ("Next", "Plan") else "Frame"], "where it was stopped"
    assert tab.evaluate("document.querySelector('.play').getAnimations({ subtree: true }).length") == 0


def test_with_less_motion_nothing_plays_by_itself(opened: Any) -> None:
    tab = opened("#guide", reduced_motion="reduce")
    assert tab.locator(".play").is_hidden() and tab.get_by_role("button", name="Next", exact=True).is_visible()
    tab.emulate_media(reduced_motion="no-preference")
    _press(tab, "Play")
    tab.wait_for_function(PLAYING)
    tab.emulate_media(reduced_motion="reduce")
    tab.wait_for_function(HALTED)


def test_the_search_finds_commands_and_words_and_says_how_many(opened: Any) -> None:
    tab = opened("#guide")
    said, search = "#commands-and-words [role=status]", "#guide-search"
    assert tab.locator(said).count() == 1, "how many are found is read out"
    every = tab.evaluate(ENTRIES)
    assert "nstack claim" in every and "Verifier" in every and tab.inner_text(said) == ""
    tab.fill(search, "  VERIFIER ")
    found = tab.evaluate(ENTRIES)
    assert "Verifier" in found and 0 < len(found) < len(every) and tab.inner_text(said) == f"{len(found)} found"
    tab.fill(search, "nstack claim")
    assert tab.evaluate(ENTRIES)[0] == "nstack claim"
    assert all(one.locator(".entry:not([hidden])").count() for one in tab.locator("#commands-and-words .group:visible").all())
    tab.fill(search, "  taker   CLAIM")
    assert "nstack claim" in tab.evaluate(ENTRIES), "each word counts, in any order"
    tab.fill(search, "claim zzz")
    assert tab.evaluate(ENTRIES) == [] and tab.inner_text(said) == "Nothing found"
    tab.fill(search, "")
    assert tab.evaluate(ENTRIES) == every and tab.inner_text(said) == ""


@pytest.mark.parametrize("how", ["no script", "paper"])
def test_the_guide_reads_whole_without_the_script_and_on_paper(opened: Any, how: str) -> None:
    tab = opened("#guide", java_script_enabled=how != "no script")
    if how == "paper":
        tab.emulate_media(media="print")
    assert tab.locator(".step:visible").count() == 8
    assert tab.locator("#commands-and-words .entry:visible").count() == tab.locator("#commands-and-words .entry").count()
    for control in (".guide-search", ".road-line", ".moves"):
        assert tab.locator(f"{control}:visible").count() == 0, control


@pytest.mark.parametrize("width", [320, 390, 760, 1040])
def test_nothing_of_the_guide_is_wider_than_the_page(opened: Any, width: int) -> None:
    tab = opened("#guide", viewport={"width": width, "height": 800})
    assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
    _press(tab, "Next")
    assert tab.evaluate(AT) is not None and tab.locator(".step:visible").count() == 1


def test_a_renewal_of_the_page_leaves_the_road_and_the_search_as_they_are(browser: Any) -> None:
    tab = browser.new_page(reduced_motion="reduce")
    tab.clock.install(time=serving.READ)
    served = serving.Served(tab, serving.page())
    tab.route(serving.ADDRESS, served.answer)
    tab.goto(serving.ADDRESS + "#guide")
    _press(tab, "Build")
    tab.fill("#guide-search", "claim")
    found = tab.evaluate(ENTRIES)
    served.read(serving.having(serving.page(), D1=serving.State.DONE))
    _stands(tab, 4)
    assert tab.evaluate(ENTRIES) == found and tab.input_value("#guide-search") == "claim"
    _press(tab, "Next")
    _stands(tab, 5)
    tab.close()


def test_a_new_answer_does_not_wait_for_play_to_end(served: Any) -> None:
    one = served("#guide", reduced_motion="no-preference")
    _press(one.tab, "Play")
    one.tab.wait_for_function(PLAYING)
    one.held = True  # the bar has no end to wait for
    one.read(one.page)
    assert one.tab.evaluate(PLAYING) and one.tab.evaluate(SHOWN) == ["Frame"]
