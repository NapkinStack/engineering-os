"""The page of `--live` as it is read again, in a real browser."""

import re
from dataclasses import replace
from datetime import date, datetime
from typing import Any

import page_builders as build
import page_serving as serving
import pytest

from napkinstack.status_page.model import Need, Reading, State
from napkinstack.status_page.render import render


LINE = ".read-line:visible button"
SAID = "body > [role=status]"
# Every node touched from now on, but in the read line.
WATCH = """() => {
  window.touched = [];
  new MutationObserver((all) => all.forEach((one) => {
    const at = one.target.nodeType === 1 ? one.target : one.target.parentElement;
    if (!at?.closest('.read-line')) touched.push(`${one.type} ${at?.className || at?.nodeName}`);
  })).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true });
}"""


def _ids(tab: Any, selector: str = "#plan .row-item") -> list[str]:
    return tab.evaluate(
        "(rows) => [...document.querySelectorAll(rows)].filter(r => r.offsetHeight)"
        ".map(r => r.querySelector('.id').textContent)",
        selector,
    )


def test_a_reading_that_changes_nothing_touches_the_read_line_alone(served: Any) -> None:
    one = served()
    assert one.tab.text_content(LINE) == "Live, read 09:00. Pause updates"
    one.tab.wait_for_function("() => !document.getAnimations().length")  # those of the first display
    one.tab.evaluate(WATCH)
    one.read(one.page)
    assert one.tab.text_content(LINE) == "Live, read 09:01. Pause updates"
    assert one.tab.evaluate("touched") == []
    assert one.tab.evaluate("document.getAnimations().length") == 0


def test_every_kind_of_change_ends_as_the_page_written_anew(served: Any) -> None:
    """The live page after a reading, and a fresh one of the same project, hold the same."""
    page = serving.page()
    items = page.deliverables
    more = tuple(serving.item(no, State.REVIEW, "cat") for no in (50, 51))
    changes = [
        serving.having(page, D1=State.DONE, D2=State.DROPPED, D7=State.PROGRESS, D9=State.UNKNOWN),
        replace(page, deliverables=(*items[5:20], *more, *items[25:]), lots=page.lots[1:4]),
        replace(page, lots=(replace(page.lots[1], after=("L2",)), page.lots[2], page.lots[0])),
        replace(
            page, needs=(Need("New " + "long " * 50), Need("Approve one"), Need("b"), Need("c"), Need("d"))
        ),
        replace(page, cycle=None, deliverables=(), lots=(), needs=None),
        replace(page, past=page.past[1:]),
        page,
    ]
    content = (
        "[...document.querySelectorAll('header nav, main > section, footer')]"
        ".map(e => e.outerHTML.replaceAll(/ (class|title)=\"\"/g, ''))"
    )
    one = served()
    for minute, change in enumerate(changes, 1):
        one.read(change, minute)
        fresh = served(page=serving.later(change, minute))
        fresh.tab.wait_for_function(serving.STILL)  # its numbers have counted
        assert one.tab.evaluate(content) == fresh.tab.evaluate(content), minute


def test_the_place_the_focus_the_search_and_the_address_stay(served: Any) -> None:
    one = served("#plan")
    tab = one.tab
    tab.fill("#filter-search", "title")
    tab.locator(".row-item", has_text="D21").locator("summary").click()
    tab.locator(".row-item", has_text="D30").locator("summary").focus()
    state = (
        "[document.activeElement.querySelector('.id').textContent, location.href,"
        " document.querySelector('#filter-search').value,"
        " document.querySelectorAll('.row-item [open]').length]"
    )
    top = "document.activeElement.getBoundingClientRect().top"
    before, place = tab.evaluate(state), tab.evaluate(top)
    assert tab.evaluate("scrollY") > 100
    page = serving.having(one.page, D1=State.DONE, D2=State.REVIEW, D30=State.PROGRESS)
    one.read(page)
    assert (tab.evaluate(state), tab.evaluate(top)) == (before, place)
    # Rows that go above: the page moves under the reader, not the row they are on.
    one.read(replace(page, deliverables=page.deliverables[5:], lots=page.lots[1:]), 2)
    assert "D1" not in _ids(tab)
    assert tab.evaluate(state) == before
    assert abs(tab.evaluate(top) - place) < 1


def test_with_no_focus_what_is_first_in_sight_stays(served: Any) -> None:
    one = served("#plan", viewport={"width": 390, "height": 700}, has_touch=True)
    one.tab.evaluate("scrollTo(0, 1500)")
    seen = "[...document.querySelectorAll('.row-item')].find(r => r.getBoundingClientRect().top > 60)"
    ident = one.tab.evaluate(f"{seen}.querySelector('.id').textContent")
    place = one.tab.evaluate(f"{seen}.getBoundingClientRect().top")
    page = one.page
    one.read(replace(page, deliverables=page.deliverables[5:], lots=page.lots[1:]))
    row = one.tab.locator(".row-item", has=one.tab.get_by_text(ident, exact=True))
    assert abs(row.bounding_box()["y"] - place) < 1


def test_a_focus_whose_link_goes_is_given_to_the_title_of_its_section(served: Any) -> None:
    one = served()
    link = one.tab.locator(".lot a", has_text="Lot 3")
    link.focus()
    page = one.page
    one.read(replace(page, lots=(replace(page.lots[0], after=("L3",)), *page.lots[1:])))
    assert one.tab.evaluate("document.activeElement.textContent") == "Lot 3"
    one.read(replace(page, lots=page.lots[:3]), 2)
    assert one.tab.evaluate("document.activeElement.textContent") == "Overview"


def test_a_row_that_no_longer_matches_stays_until_a_gesture(served: Any) -> None:
    one = served("#plan")
    tab = one.tab
    one.read(serving.having(one.page, D1=State.REVIEW, D2=State.REVIEW))
    tab.click(".pill.review")
    assert _ids(tab) == ["D1", "D2"]
    one.read(serving.having(one.page, D1=State.DROPPED, D2=State.FREE, D3=State.FREE), 2)
    assert _ids(tab) == ["D2", "D1"], "D1 now stands apart, under its lot"
    assert tab.get_attribute(".pill.review", "aria-pressed") == "true", "chosen, though no row bears it"
    assert tab.inner_text(".found [role=status]") == "2 of 40 deliverables shown"
    tab.fill("#filter-search", "t")
    assert _ids(tab) == []
    tab.click(".clear")
    one.read(one.page, 3)
    assert tab.locator(".pill.review").count() == 0
    assert len(_ids(tab)) == 40


def test_a_chosen_option_follows_its_name_and_stays_when_it_is_gone(served: Any) -> None:
    one = served("#plan")
    tab, page = one.tab, one.page
    tab.select_option("#filter-lot", label="Lot 2")
    chosen = "document.querySelector('#filter-lot').selectedOptions[0].textContent"
    one.read(replace(page, lots=page.lots[1:]))
    assert (tab.evaluate(chosen), _ids(tab)) == ("Lot 2", ["D11", "D12", "D13", "D14", "D15"])
    one.read(replace(page, lots=(*page.lots[:2], *page.lots[3:])), 2)
    assert tab.evaluate(chosen) == "Lot 2"
    tab.fill("#filter-search", "title")
    assert _ids(tab) == []
    one.read(page, 3)
    tab.fill("#filter-search", "title 1")
    assert _ids(tab) == ["D11", "D12", "D13", "D14", "D15"]


def test_what_comes_with_a_reading_answers_as_the_rest(served: Any) -> None:
    page = serving.page()
    one = served(page=replace(page, deliverables=(), lots=(), past=(), cycle=None))
    tab = one.tab
    one.read(page)
    tab.click("#tab-plan")
    tab.fill("#filter-search", "D7")
    assert _ids(tab) == ["D7"]
    tab.click(".clear")
    tab.click("#tab-history")
    tab.click(".cycle-pile >> nth=1")
    assert tab.locator(".shelf-label:visible h3").inner_text() == "Name 2"
    tab.click("#tab-overview")
    tab.hover(".lot >> nth=2")
    assert tab.locator(".lot.lit").count() == 1
    tab.click(".lot a >> nth=2")
    assert tab.inner_text("#panel-title").endswith("Lot 2")


def test_the_pile_chosen_stays_and_the_shelf_takes_a_new_one(served: Any) -> None:
    one = served("#history")
    tab, page = one.tab, one.page
    tab.click(".cycle-pile >> nth=1")
    title = ".shelf-label:visible h3"
    new = build.past_cycle(5, name="Now", file="c/5.md", start=date(2026, 12, 15), end=date(2026, 12, 20))
    one.read(replace(page, past=(*page.past[1:], new), cycle=None))
    assert tab.locator(title).inner_text() == "Name 2"
    tab.keyboard.press("End")
    assert tab.locator(title).inner_text() == "Now"


def test_the_panel_follows_its_lot_then_says_it_is_gone(served: Any) -> None:
    one = served()
    tab, page = one.tab, one.page
    tab.click(".lot a >> nth=2")
    tab.click("#panel .row-item >> nth=1")
    row = "#panel .row-item >> nth=1 >> .state"
    assert "Free" in tab.inner_text(row)
    one.read(serving.having(page, D12=State.REVIEW))
    assert tab.locator(row).text_content() == "In review"
    assert tab.locator("#panel .row-item [open]").count() == 1
    assert tab.evaluate("document.activeElement.closest('#panel') !== null")
    one.read(replace(page, lots=page.lots[:2]), 2)
    assert tab.inner_text("#panel .gone") == "This lot is no longer in the plan."
    assert tab.locator("#panel .row-item").count() == 5
    one.read(serving.having(page, D11=State.DONE), 3)
    assert tab.locator("#panel .gone").count() == 0, "a lot that comes back is followed again"
    assert tab.locator("#panel .row-item .state").first.text_content() == "Delivered"
    one.read(replace(page, lots=page.lots[:2]), 4)
    assert tab.locator("#panel .gone").count() == 1
    tab.click("#panel .close")
    tab.wait_for_function("() => document.activeElement.id === 'overview'")


def test_a_chain_followed_the_tour_and_a_selection_stay(served: Any) -> None:
    one = served()
    tab, page = one.tab, one.page
    tab.click(".tour-button")
    tab.click(".tour-next")
    tab.evaluate("getSelection().selectAllChildren(document.querySelector('#plan .title'))")
    one.read(serving.having(page, D1=State.DONE, D2=State.DONE))
    assert tab.inner_text(".tour-count:visible") == "2 of 6"
    assert tab.locator("#plan .ringed").count() == 1
    assert tab.evaluate("getSelection().toString()") == "Title 1"
    tab.click(".tour-close")
    tab.click("#tab-overview")
    tab.hover(".lot >> nth=1")
    said = tab.inner_text(".map > h3 + p")
    one.read(serving.having(page, D1=State.DONE, D3=State.DONE), 2)
    assert (tab.locator(".lot.lit").count(), tab.inner_text(".map > h3 + p")) == (1, said)
    tab.hover("h1")
    assert tab.inner_text(".map > h3 + p") == "Point at a lot to follow its chain."


def test_pause_asks_nothing_and_resume_asks_at_once(served: Any) -> None:
    one = served()
    one.tab.click(LINE)
    assert one.tab.text_content(LINE) == "Paused, read 09:00. Resume updates"
    asked = one.asked
    one.wait(60)
    assert one.asked == asked
    one.page = serving.later(one.page)
    one.tab.click(LINE)
    one.tab.get_by_text("Live, read 09:01").first.wait_for()
    assert one.asked == asked + 1


def test_a_hidden_tab_asks_nothing_and_asks_on_return(served: Any) -> None:
    one = served()
    hide = (
        "(on) => { Object.defineProperty(document, 'hidden', { value: on, configurable: true });"
        " document.dispatchEvent(new Event('visibilitychange')); }"
    )
    one.tab.evaluate(hide, True)
    asked = one.asked
    one.wait(60)
    assert one.asked == asked
    one.tab.evaluate(hide, False)
    one.wait(0)
    assert one.asked == asked + 1


@pytest.mark.parametrize("width", [1440, 390])
def test_a_command_that_stops_is_said_and_the_page_stays_whole(served: Any, width: int) -> None:
    one = served(viewport={"width": width, "height": 700})
    tab = one.tab
    one.gone = True
    one.wait()
    assert tab.inner_text(LINE).startswith("Live"), "one failure is not a stop"
    one.wait()
    assert tab.inner_text(LINE).startswith("Stopped, read 09:00")
    line = "The command has stopped. Run it again to go on."
    assert tab.inner_text(".needs-card + .unread-line") == tab.inner_text(SAID) == line
    tab.evaluate("scrollTo(0, 600)")
    assert (tab.locator(LINE).bounding_box()["y"] >= 0) == (width == 390)
    tab.click("#tab-plan")
    tab.fill("#filter-search", "D7")
    assert _ids(tab) == ["D7"]
    asked = one.asked
    one.wait(29)
    assert one.asked == asked
    one.gone = False
    one.wait(1)
    assert tab.inner_text(LINE).startswith("Live")
    assert tab.get_by_text(line).count() == 0
    assert tab.inner_text(SAID) == "The page is live again."


def test_the_changes_are_said_in_words_and_only_them(served: Any) -> None:
    one = served()
    tab, page = one.tab, one.page
    assert tab.locator(SAID).text_content() == ""
    page = serving.having(page, D1=State.DONE, D2=State.REVIEW)
    one.read(replace(page, needs=(*page.needs, Need("Approve two"))))
    first = "D1 is delivered. D2 is in review. One new thing waits on you."
    assert tab.locator(SAID).text_content() == first
    one.read(
        replace(page, deliverables=(replace(page.deliverables[0], holder="eve"), *page.deliverables[1:])), 2
    )
    assert tab.locator(SAID).text_content() == first, "a holder is not said"
    page = serving.having(page, D3=State.DONE, D4=State.DONE, D5=State.DONE, D6=State.REVIEW)
    one.read(page, 3)
    assert tab.locator(SAID).text_content() == "4 deliverables changed: 3 delivered, 1 in review."
    late = replace(page, reads=(Reading("open pull requests", serving.READ, "no answer"),))
    one.read(late, 4)
    assert tab.locator(SAID).text_content() == "Open pull requests were last read at 09:00."
    one.read(page, 5)
    assert tab.locator(SAID).text_content() == "Every source is read again."
    one.read(replace(page, cycle=None), 6)
    assert tab.locator(SAID).text_content() == "No cycle is open."
    one.read(page, 7)
    assert re.fullmatch(r"Cycle 5, Now is open\.", tab.locator(SAID).text_content())


def test_an_answer_of_another_program_is_a_failure_and_asking_goes_on(served: Any) -> None:
    one = served()
    answer = one.answer
    one.tab.unroute("**/*")
    one.tab.route("**/*", lambda route: route.fulfill(body="<p>Another one</p>", content_type="text/html"))
    for _ in range(2):
        one.tab.clock.run_for(5000)
        one.tab.wait_for_timeout(120)
    assert one.tab.inner_text(LINE).startswith("Stopped, read 09:00")
    one.tab.unroute("**/*")
    one.tab.route("**/*", answer)
    one.wait(30)
    assert one.tab.inner_text(LINE).startswith("Live")


def test_a_filter_chosen_stays_one_when_the_lots_go(served: Any) -> None:
    one = served("#plan")
    one.tab.select_option("#filter-holder", label="ann")
    one.read(replace(one.page, lots=()))
    assert one.tab.locator("#plan select").evaluate_all("all => all.map(s => s.id)") == ["filter-holder"]
    assert one.tab.eval_on_selector("#filter-holder", "s => s.selectedOptions[0].textContent") == "ann"


def test_the_footer_follows_the_commit_and_keeps_its_sentence(served: Any) -> None:
    one = served()
    paragraphs = "all => all.map(p => p.textContent)"
    kept = "This page updates itself while the command runs."
    for minute, commit in enumerate((None, "1234567", "89abcde"), 1):
        one.read(replace(one.page, project=replace(one.page.project, commit=commit)), minute)
        said = one.tab.locator("footer p").evaluate_all(paragraphs)
        assert said == ["NapkinStack", *([commit] if commit else []), kept]


def test_a_row_that_goes_to_another_list_stays_open_with_the_focus(served: Any) -> None:
    one = served("#plan")
    tab, page = one.tab, one.page
    tab.locator(".row-item", has_text="Title 3").first.locator("summary").click()
    state = (
        "[document.activeElement.querySelector('.id')?.textContent,"
        " [...document.querySelectorAll('.row-item > [open]')].map(d => d.querySelector('.id').textContent)]"
    )
    one.read(serving.having(page, D3=State.DROPPED))
    assert tab.locator(".rows.apart .row-item").count() == 1
    assert tab.evaluate(state) == ["D3", ["D3"]]
    lots = (replace(page.lots[0], deliverables=("D1", "D2")), *page.lots[1:])
    lots = (*lots[:1], replace(lots[1], deliverables=(*lots[1].deliverables, "D3")), *lots[2:])
    one.read(replace(page, lots=lots), 2)
    assert tab.evaluate(state) == ["D3", ["D3"]]


def test_a_reading_of_another_day_carries_its_date(served: Any) -> None:
    one = served()
    page = replace(one.page, project=replace(one.page.project, read_at=datetime(2026, 12, 19, 23, 58)))
    one.page = page
    one.wait()
    assert re.match(r"Live, read .*19.*2026, 23:58", one.tab.inner_text(LINE))


def test_without_the_script_the_page_says_it_does_not_update(browser: Any) -> None:
    context = browser.new_context(java_script_enabled=False)
    tab = context.new_page()
    tab.set_content(render(serving.page(), live=True))
    assert tab.locator(".read-line button").count() == 0
    assert "This page does not update itself." in tab.inner_text("footer")
    context.close()


def test_a_part_made_anew_lets_go_of_what_the_one_before_listened_to(served: Any) -> None:
    one = served("#plan")
    if one.tab.context.browser.browser_type.name != "chromium":
        pytest.skip("only Chrome counts its listeners")
    chrome = one.tab.context.new_cdp_session(one.tab)
    chrome.send("Performance.enable")
    counts = []
    open_page, closed = one.page, replace(one.page, cycle=None, deliverables=(), lots=())
    for minute in range(1, 13):
        one.read(closed if minute % 2 else open_page, minute)
        if minute % 4 == 0:
            chrome.send("HeapProfiler.collectGarbage")
            found = chrome.send("Performance.getMetrics")["metrics"]
            counts.append(next(item["value"] for item in found if item["name"] == "JSEventListeners"))
    assert counts[0] == counts[-1]
    one.tab.keyboard.press("/")
    assert one.tab.evaluate("document.activeElement.type") == "search"


def test_a_shelf_that_comes_later_has_cards_the_keyboard_reaches(served: Any) -> None:
    whole = serving.page()
    one = served("#history", page=replace(whole, past=(), cycle=None))
    assert one.tab.locator(".shelf-frame").count() == 0
    one.read(whole)
    assert one.tab.locator(".shelf-label:visible").get_attribute("tabindex") == "0"


def test_a_command_that_runs_and_breaks_is_not_said_stopped(served: Any) -> None:
    one = served()
    one.tab.unroute("**/*")
    one.tab.route("**/*", lambda route: route.fulfill(status=500, body="broken"))
    one.wait()
    one.wait()
    said = "The page could not be made. The command's terminal says why."
    one.tab.locator(".needs-card + .unread-line", has_text=said).wait_for()
    assert one.tab.inner_text(".needs-card + .unread-line") == one.tab.inner_text(SAID) == said
    # Then it stops: the remedy is no longer in its terminal.
    one.tab.unroute("**/*")
    one.tab.route("**/*", lambda route: route.abort())
    one.wait(60)
    said = "The command has stopped. Run it again to go on."
    one.tab.locator(".needs-card + .unread-line", has_text=said).wait_for()
    assert one.tab.inner_text(".needs-card + .unread-line") == one.tab.inner_text(SAID) == said


def test_a_selection_in_a_row_that_moves_in_its_lot_stays(served: Any) -> None:
    one = served("#plan")
    lots = one.page.lots
    ident = lots[0].deliverables[2]
    row = one.tab.locator("#plan .row-item", has=one.tab.get_by_text(ident, exact=True))
    row.locator(".title").evaluate("(title) => getSelection().selectAllChildren(title)")
    text = "getSelection().toString()"
    before = one.tab.evaluate(text)
    first = (ident, *(other for other in lots[0].deliverables if other != ident))
    one.read(replace(one.page, lots=(replace(lots[0], deliverables=first), *lots[1:])))
    assert _ids(one.tab)[_ids(one.tab).index(ident) + 1] == first[1], "the row went first"
    assert before and one.tab.evaluate(text) == before


def test_the_title_of_the_tab_follows_the_page(served: Any) -> None:
    one = served()
    before = one.tab.title()
    one.read(replace(one.page, project=replace(one.page.project, name="renamed")))
    assert one.tab.title() != before and "renamed" in one.tab.title()


def test_an_answer_that_comes_once_paused_changes_nothing(served: Any) -> None:
    one, kept = served("#plan"), []
    one.tab.wait_for_function(serving.STILL)  # an answer waits for what moves: nothing else holds this one
    one.tab.unroute("**/*")
    one.tab.route("**/*", kept.append)
    with one.tab.expect_request("**/*"):
        one.wait()
    one.tab.click(LINE)
    one.page = serving.later(serving.having(one.page, D1=State.DONE))
    ((route),) = kept
    one.answer(route)
    one.tab.wait_for_timeout(300)
    assert one.tab.text_content(LINE) == "Paused, read 09:00. Resume updates"
