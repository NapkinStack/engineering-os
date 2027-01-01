"""The letter of a lot, from its card to the panel's title and back, in a real browser."""

from functools import partial
from pathlib import Path
from typing import Any

import page_builders as build
import pytest
from page_moving import ENDED, HOLD, whole

from napkinstack.status_page.model import State
from napkinstack.status_page.render import render

WIDE = {"width": 1440, "height": 900}
CARDS = ".field .lot a"
# What flies: [its letter, how long, its box as it leaves, its box as it lands].
FLIGHT = """(() => {
  const ghost = document.querySelector('.ghost');
  if (!ghost) return null;
  const [move] = ghost.getAnimations(), letter = ghost.querySelector('.letter');
  const at = (ms) => { move.currentTime = ms; const r = letter.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; };
  const long = move.effect.getComputedTiming().duration;
  const said = [letter.textContent, long, at(0), at(long - .001)];
  move.currentTime = 0;
  return said;
})()"""
BOX = "s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }"
AWAITED = "[...document.querySelectorAll('.awaited')].map(e => e.closest('.lot, .panel').classList[0])"
LEAVES = "() => CSS.supports('overlay', 'auto')"
LEFT = "document.querySelectorAll('.ghost, .awaited, .bit').length"


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("flight") / "index.html"
    file.write_text(render(whole()), encoding="utf-8")
    return Path(file).as_uri()


@pytest.fixture
def opened(opened: Any) -> Any:
    def still(**options: Any) -> Any:
        tab = partial(opened, init=HOLD, viewport=WIDE)(**options)
        tab.evaluate(ENDED)
        return tab

    return still


def _near(one: list[float], two: list[float]) -> bool:
    return one == pytest.approx(two, abs=1)


@pytest.mark.parametrize("width", [1440, 390])
def test_the_letter_leaves_its_card_and_lands_as_the_title(opened: Any, width: int) -> None:
    tab = opened(viewport={"width": width, "height": 900})
    card = tab.evaluate(BOX, ".field .lot .key")
    tab.click(f"{CARDS} >> nth=0")
    letter, long, start, end = tab.evaluate(FLIGHT)
    assert (letter, long) == ("L0", 320)
    assert [*start[:2], start[3]] == pytest.approx([*card[:2], card[3]], abs=3)  # the pressed card moves a little
    assert tab.evaluate(AWAITED) == ["panel"]
    hidden = "(e => [getComputedStyle(e).opacity, getComputedStyle(e).visibility])(document.querySelector('.awaited'))"
    assert tab.evaluate(hidden) == ["0", "visible"], "unseen, and still part of the panel's name"
    assert tab.evaluate("document.querySelector('.ghost').matches(':popover-open')")
    assert tab.get_attribute(".ghost", "aria-hidden") == "true"
    tab.evaluate(ENDED)
    assert tab.evaluate("document.querySelectorAll('.ghost, .awaited').length") == 0
    title = tab.evaluate(BOX, ".panel .letter")
    assert _near(end, title) and title[2:] == [48, 48]
    beside = tab.evaluate(BOX, ".panel .plan-lot > .is")
    assert beside[0] == title[0] + 62 and beside[1] < title[1] + 48, "the state stands beside the letter"
    assert tab.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.parametrize("leave", ["button", "veil"])
def test_the_letter_goes_back_to_its_card(opened: Any, leave: str) -> None:
    tab = opened()
    tab.click(f"{CARDS} >> nth=1")
    tab.evaluate(ENDED)
    title = tab.evaluate(BOX, ".panel .letter")
    if leave == "button":
        tab.click(".panel .close")
    else:
        tab.mouse.click(20, 400)
    tab.wait_for_selector(".ghost")
    letter, long, start, end = tab.evaluate(FLIGHT)
    assert (letter, long) == ("L1", 240) and _near(start, title)
    # A browser that takes the panel away at once has emptied it.
    assert tab.evaluate(AWAITED) == (["lot", "panel"] if tab.evaluate(LEAVES) else ["lot"])
    tab.evaluate(ENDED)
    tab.wait_for_function(f"() => !{LEFT}")
    card = tab.locator(".field .lot .key >> nth=1").bounding_box()
    # The card may still be coming down from under the pointer.
    assert [end[0], end[1], end[3]] == pytest.approx([card["x"], card["y"], card["height"]], abs=3)


def test_no_letter_goes_back_once_the_panel_shows_another_lot(opened: Any) -> None:
    tab = opened()
    tab.click(f"{CARDS} >> nth=1")
    tab.evaluate(ENDED)
    tab.click("#panel a[href='#lot-L0'] >> nth=0")
    tab.click(".panel .close")
    tab.wait_for_function("() => !document.querySelector('.lot.opened')")
    assert tab.evaluate(LEFT) == 0


def test_no_letter_goes_back_to_a_card_out_of_sight(opened: Any) -> None:
    tab = opened(viewport={"width": 1440, "height": 500})
    tab.click(f"{CARDS} >> nth=0")
    tab.evaluate(ENDED)
    tab.evaluate("document.querySelector('.map').style.marginTop = '2000px'")
    tab.click(".panel .close")
    tab.wait_for_function("() => !document.querySelector('.lot.opened')")
    assert tab.evaluate(LEFT) == 0


@pytest.mark.parametrize("how", ["keyboard", "reduced", "without"])
def test_no_letter_flies(opened: Any, how: str) -> None:
    tab = opened(**({"reduced_motion": "reduce"} if how == "reduced" else {}))
    if how == "without":  # a browser with no popover
        tab.evaluate("delete HTMLElement.prototype.showPopover")
    if how == "keyboard":
        tab.focus(f"{CARDS} >> nth=0")
        tab.keyboard.press("Enter")
    else:
        tab.click(f"{CARDS} >> nth=0")
    assert tab.is_visible("#panel[open]")
    assert tab.evaluate(LEFT) == 0
    tab.evaluate(ENDED)
    if how == "keyboard":
        tab.keyboard.press("Escape")
    else:
        tab.click(".panel .close")
    tab.wait_for_function("() => !document.querySelector('.lot.opened')")
    assert tab.evaluate(LEFT) == 0


def test_escape_takes_no_letter_back(opened: Any) -> None:
    tab = opened()
    tab.click(f"{CARDS} >> nth=0")
    tab.evaluate(ENDED)
    tab.keyboard.press("Escape")
    tab.wait_for_function("() => !document.querySelector('.lot.opened')")
    assert tab.evaluate("document.querySelectorAll('.ghost, .awaited').length") == 0


def test_quick_clicks_leave_nothing_behind(opened: Any) -> None:
    tab = opened()
    for _ in range(3):
        tab.click(f"{CARDS} >> nth=0", force=True)
        assert tab.evaluate("document.querySelectorAll('.ghost').length") == 1
        tab.evaluate("document.querySelector('#panel').getAnimations().forEach(a => a.finish())")
        tab.click(".panel .close", force=True)  # the letter is still on its way
        tab.wait_for_function("() => !document.querySelector('#panel').open")
    for _ in range(3):  # what ends may start the squares
        tab.evaluate(ENDED)
    tab.wait_for_function(f"() => !{LEFT}")
    assert tab.locator(".field .lot .key").first.is_visible()


def test_paper_ends_the_flight(opened: Any) -> None:
    tab = opened()
    tab.click(f"{CARDS} >> nth=0")
    tab.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert tab.evaluate("document.querySelectorAll('.ghost, .awaited').length") == 0


def test_a_finished_lot_is_cheered_once_and_an_open_one_never(opened: Any, tmp_path: Path) -> None:
    items = (build.deliverable("D1", State.DONE), build.deliverable("D2", State.REVIEW))
    lots = (build.lot("A", ("D1",), name="One"), build.lot("B", ("D2",), name="Two"))
    file = tmp_path / "lots.html"
    file.write_text(render(build.page(items, lots)), encoding="utf-8")
    tab = opened(page=file.as_uri())
    bits = "document.querySelectorAll('.bit').length"
    for name, seen in (("A", 12), ("A", 0), ("B", 0)):
        tab.click(f"{CARDS}[href='#lot-{name}']")
        tab.evaluate("document.querySelector('.ghost').getAnimations()[0].finish()")
        tab.wait_for_function("() => !document.querySelector('.ghost')")
        assert tab.evaluate(bits) == seen, name
        if seen:
            timing = "document.querySelector('.bit').getAnimations()[0].effect.getComputedTiming()"
            assert tab.evaluate(f"{timing}.endTime") == 480
        tab.evaluate(ENDED)
        tab.wait_for_function(f"() => !{bits}")
        tab.keyboard.press("Escape")
        tab.wait_for_function("() => !document.querySelector('.lot.opened')")
        tab.evaluate(ENDED)


def test_a_longer_name_of_a_lot_keeps_its_own_room(opened: Any, tmp_path: Path) -> None:
    lots = (build.lot("Payments", ("D1",), name="The name of the lot, on several lines of the panel"),)
    file = tmp_path / "long.html"
    file.write_text(render(build.page((build.deliverable("D1", State.FREE),), lots)), encoding="utf-8")
    tab = opened(page=file.as_uri(), viewport={"width": 390, "height": 800}, reduced_motion="reduce")
    tab.click(CARDS)
    tab.evaluate(ENDED)
    words = "(() => { const r = document.createRange(), h = document.querySelector('.panel h3'); r.selectNodeContents(h.lastChild); return r.getBoundingClientRect().left; })()"
    box = tab.evaluate(BOX, ".panel .letter")
    assert tab.evaluate(words) >= box[0] + box[2]
    assert tab.evaluate(BOX, ".panel .plan-lot > .is")[1] >= box[1] + box[3]


LOOK = (
    "s => { const c = getComputedStyle(document.querySelector(s));"
    " return [c.backgroundColor, c.borderTopColor, c.borderTopStyle, c.borderTopWidth, c.color, c.fontFamily, c.fontSize]; }"
)


@pytest.mark.parametrize("state", list(State))
def test_the_letter_in_flight_has_the_colours_of_the_title(opened: Any, tmp_path: Path, state: State) -> None:
    file = tmp_path / "state.html"
    file.write_text(
        render(build.page((build.deliverable("D1", state),), (build.lot("A", ("D1",), name="One"),))), encoding="utf-8"
    )
    tab = opened(page=file.as_uri())
    tab.click(CARDS)
    assert tab.evaluate(LOOK, ".ghost .letter") == tab.evaluate(LOOK, ".panel .letter")


def test_a_longer_name_does_not_fly(opened: Any, tmp_path: Path) -> None:
    file = tmp_path / "long.html"
    lots = (build.lot("Payments-and-refunds", ("D1",), name="One"),)
    file.write_text(render(build.page((build.deliverable("D1", State.DONE),), lots)), encoding="utf-8")
    tab = opened(page=file.as_uri())
    tab.click(CARDS)
    assert tab.is_visible("#panel[open]") and tab.evaluate(LEFT) == 0


def test_another_tab_ends_the_flight(opened: Any) -> None:
    tab = opened()
    tab.click(f"{CARDS} >> nth=1")
    tab.evaluate(ENDED)
    tab.click(".panel .close")
    tab.wait_for_selector(".ghost")
    tab.click("#tab-plan")
    assert tab.evaluate("document.querySelectorAll('.ghost, .awaited').length") == 0


def test_a_letter_scrolled_out_of_the_panel_does_not_go_back(opened: Any) -> None:
    tab = opened(viewport={"width": 1440, "height": 300})
    tab.evaluate("document.querySelector('.field .lot').scrollIntoView()")
    tab.click(f"{CARDS} >> nth=0")
    tab.evaluate(ENDED)
    tab.evaluate("document.querySelector('.panel-slot').scrollTop = 200")
    tab.click(".panel .close")
    tab.wait_for_function("() => !document.querySelector('.lot.opened')")
    assert tab.evaluate("document.querySelectorAll('.ghost, .awaited').length") == 0


def test_the_keyboard_after_the_pointer_makes_no_letter_fly(opened: Any) -> None:
    tab = opened()
    tab.click("#tab-plan")
    tab.click("#tab-overview")
    tab.evaluate(ENDED)
    tab.focus(f"{CARDS} >> nth=0")
    tab.keyboard.press("Enter")
    assert tab.is_visible("#panel[open]") and tab.evaluate(LEFT) == 0
    tab.evaluate(ENDED)
    tab.mouse.click(1200, 700)  # in the panel, then closed by the key
    tab.focus(".panel .close")
    tab.keyboard.press("Enter")
    tab.wait_for_function("() => !document.querySelector('.lot.opened')")
    assert tab.evaluate(LEFT) == 0
