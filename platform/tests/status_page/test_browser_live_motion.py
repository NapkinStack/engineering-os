"""What moves in the page of `--live` when a reading changes it."""

from dataclasses import replace
from datetime import date
from typing import Any

import page_builders as build
import page_serving as serving
import pytest

from napkinstack.status_page.model import Need, Page, State


# Every animation is written down as it starts, then held if asked: [what, property, delay, duration].
NOTE = """(held) => {
  window.moved = [];
  const animate = Element.prototype.animate;
  Element.prototype.animate = function (frames, options) {
    const one = animate.call(this, frames, options);
    const { delay, duration } = one.effect.getComputedTiming();
    moved.push([this.getAttribute('class') ?? this.nodeName, Object.keys(frames)[0], delay, duration]);
    if (held) one.pause();
    return one;
  };
}"""
CONTENT = (
    "[...document.querySelectorAll('header nav, main > section, footer')]"
    ".map(e => e.outerHTML.replaceAll(/ (class|title)=\"\"/g, ''))"
)


def _start(
    served: Any, anchor: str = "", held: bool = False, page: Page | None = None, **options: Any
) -> Any:
    one = served(anchor, page, **options)
    one.tab.wait_for_function(serving.STILL)  # the first display is over
    one.tab.evaluate(NOTE, held)
    one.held = held
    return one


def _moved(one: Any) -> list[tuple[str, str]]:
    return [(what, how) for what, how, _, _ in one.tab.evaluate("moved")]


def _all_but(page: Page, *left: str) -> Page:
    return serving.having(page, **{item.id: State.DONE for item in page.deliverables if item.id not in left})


def test_a_change_of_state_plays_on_its_card_in_the_overview(served: Any) -> None:
    one = _start(served)
    one.read(serving.having(one.page, D2=State.REVIEW))
    moved = one.tab.evaluate("moved")
    assert ["review", "transform", 0, 300] in moved, "the new segment of the strip"
    assert ["lot progress", "outline", 0, 900] in moved, "the ring of the card"
    assert [what for what, *_ in moved].count("is") == 2, "the sentence of before goes, the new one comes"
    assert ["free", "transform", 0, 300] in moved, "the segment of before gives way"
    assert len(moved) == 5


def test_a_large_lot_and_an_unchanged_state_of_its_card_carry_the_ring_alone(served: Any) -> None:
    page = serving.page()
    items = tuple(item.id for item in page.deliverables)
    page = replace(page, lots=(replace(page.lots[0], deliverables=items),))
    one = _start(served, page=serving.having(page, D1=State.PROGRESS))
    one.read(serving.having(one.page, D2=State.PROGRESS))
    assert _moved(one) == [("lot progress", "outline")]


def test_in_plan_the_state_cross_fades_and_the_row_carries_the_ring(served: Any) -> None:
    one = _start(served, "#plan", held=True)
    one.read(serving.having(one.page, D2=State.REVIEW))
    assert _moved(one) == [("row-item lifted", "outline"), ("row free", "opacity"), ("state", "opacity")]
    ghost = one.tab.locator("#plan .row-item > .row")
    assert ghost.get_attribute("aria-hidden") == "true"
    place = "e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height] }"
    row = one.tab.locator(".row-item", has_text="Title 2").first
    assert ghost.locator(".state").evaluate(place) == row.locator("summary .state").evaluate(place)


def test_nothing_plays_out_of_sight_nor_on_another_tab_nor_later(served: Any) -> None:
    one = _start(served, "#guide")
    one.read(serving.having(one.page, D1=State.DONE))
    assert _moved(one) == []
    one.tab.click("#tab-plan")
    one.tab.wait_for_function(serving.STILL)
    one.tab.evaluate("moved.length = 0")
    one.read(serving.having(one.page, D40=State.REVIEW), 2)
    assert not one.tab.locator(".row-item", has_text="D40").evaluate(
        "r => r.getBoundingClientRect().top < innerHeight"
    )
    assert _moved(one) == []


def test_a_lot_delivered_turns_its_links_solid_after_its_card(served: Any) -> None:
    page = serving.page(10)
    page = replace(page, lots=(page.lots[0], replace(page.lots[1], after=("L0",))))
    one = _start(served, page=_all_but(page, "D1", "D6", "D7", "D8", "D9", "D10"))
    one.read(serving.having(one.page, D1=State.DONE))
    moved = one.tab.evaluate("moved")
    assert ["open", "opacity", 300, 300] in moved and ["met", "opacity", 300, 300] in moved
    one.tab.wait_for_function(serving.STILL)
    assert one.tab.locator(".links path").count() == 1


def test_a_sheet_comes_down_with_what_stands_on_it(served: Any) -> None:
    one = _start(served, page=serving.having(serving.page(10), D1=State.DONE))
    one.read(serving.having(one.page, D2=State.DONE))
    assert [m for m in _moved(one) if m[0] in ("sheet", "free")][-2:] == [
        ("sheet", "transform"),
        ("free", "transform"),
    ]


def test_the_last_delivery_is_celebrated_once(served: Any) -> None:
    page = serving.page(10)
    one = _start(served, page=_all_but(page, "D1"))
    count = """() => { window.waves = 0; addEventListener('animationstart', (e) => {
      if (e.animationName === 'draw') waves += 1; }); }"""
    one.tab.evaluate(count)
    one.read(_all_but(page))
    one.tab.wait_for_function("() => waves === 1")
    one.tab.wait_for_function("() => !document.querySelector('.celebrate')")
    one.read(_all_but(page, "D1"), 2)
    one.tab.wait_for_function(serving.STILL)
    one.read(_all_but(page), 3)
    one.tab.wait_for_function(serving.STILL)
    assert one.tab.evaluate("waves") == 1


def test_a_cycle_finished_on_another_tab_is_not_celebrated_by_a_later_reading(served: Any) -> None:
    page = serving.page(10)
    one = _start(served, "#guide", page=_all_but(page, "D1"))
    one.read(_all_but(page))
    one.tab.click("#tab-overview")
    assert one.tab.locator(".cycle .all").count() == 1
    assert one.tab.locator(".celebrate").count() == 0
    one.read(_all_but(page, "D1"), 2)
    one.tab.evaluate("""() => { window.waves = 0; addEventListener('animationstart', (e) => {
      if (e.animationName === 'draw') waves += 1; }); }""")
    one.read(_all_but(page), 3)
    assert one.tab.locator(".cycle .all").count() == 1
    assert one.tab.evaluate("waves") == 0


def test_a_new_need_carries_the_ring(served: Any) -> None:
    one = _start(served)
    one.read(replace(one.page, needs=(*one.page.needs, Need("Approve two"))))
    assert _moved(one) == [("lifted", "outline")]


def test_a_cycle_that_opens_moves_nothing(served: Any) -> None:
    one = _start(served)
    cycle = replace(one.page.cycle, number=6, name="Next")
    one.read(replace(_all_but(one.page), cycle=cycle, needs=(Need("Something else"),)))
    assert _moved(one) == []
    assert one.tab.locator(".celebrate").count() == 0


def _at_work(page: Page, at_work: bool) -> Page:
    day = date(2026, 12, 20)
    thread = build.thread("D1", holders=("ann",), first=day, last=day)
    return replace(
        page,
        work=build.work((build.lane("ann", ("D1",), held=1, last_work=day, at_work=at_work),), (thread,)),
    )


def test_someone_who_comes_to_work_has_a_dot_that_breathes_once(served: Any) -> None:
    one = _start(served, "#who", page=_at_work(serving.page(), False))
    one.read(_at_work(one.page, True))
    assert one.tab.evaluate("moved") == [["at-work", "opacity", 0, 1200]]
    assert one.tab.get_by_role("img", name="At work").count() == 1
    one.read(_at_work(one.page, True), 2)
    assert len(one.tab.evaluate("moved")) == 1
    one.read(_at_work(one.page, False), 3)
    assert one.tab.locator(".at-work").count() == 0


def test_a_reading_waits_for_the_motion_and_only_the_latest_is_put(served: Any) -> None:
    one = _start(served, "#plan", held=True)
    one.read(serving.having(one.page, D2=State.REVIEW))
    one.page = serving.later(serving.having(one.page, D2=State.DONE), 2)
    one.wait(6)
    word = "#plan .row.review .state .sr, #plan .row.done .state .sr"
    assert one.tab.locator(word).last.text_content() == "In review"
    asked = one.asked
    one.wait(30)
    assert one.asked == asked, "nothing more is asked meanwhile"
    one.tab.evaluate("document.getAnimations().forEach(a => a.finish())")
    one.tab.wait_for_function("() => document.querySelector('#plan .row.done')")
    assert one.tab.locator("#plan summary.review").count() == 0


def test_reduced_motion_shows_the_ring_still_and_moves_nothing(served: Any) -> None:
    one = _start(served, held=True, reduced_motion="reduce")
    one.read(_all_but(one.page, "D1"))
    moved = _moved(one)
    assert moved and {how for _, how in moved} == {"outline"}
    frames = one.tab.evaluate("document.getAnimations()[0].effect.getKeyframes().map(f => f.outlineColor)")
    assert frames[0] == frames[1]
    assert one.tab.locator(".celebrate").count() == 0


@pytest.mark.parametrize("tab", ["#overview", "#plan", "#who"])
def test_once_it_has_played_the_page_is_the_page_written_anew(served: Any, tab: str) -> None:
    page = _at_work(serving.page(10), True)
    one = _start(served, tab, page=_at_work(serving.page(10), False))
    for minute, change in enumerate(
        (serving.having(page, D1=State.DONE, D7=State.REVIEW), _all_but(page)), 1
    ):
        one.read(change, minute)
        one.tab.wait_for_function(
            "() => !document.getAnimations().length && !document.querySelector('.celebrate')"
        )
        fresh = served(tab, serving.later(change, minute))
        fresh.tab.wait_for_function(
            "() => !document.getAnimations().length && !document.querySelector('.celebrate')"
        )
        assert one.tab.evaluate(CONTENT) == fresh.tab.evaluate(CONTENT), minute


def test_paper_shows_the_final_frame(served: Any) -> None:
    one = _start(served, "#plan")
    one.read(serving.having(one.page, D2=State.REVIEW))
    one.tab.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert one.tab.evaluate("document.getAnimations().length") == 0
    assert one.tab.locator("#plan .row-item > .row").count() == 0
