"""How the page looks, measured in a real browser: the table of `page_looks.py`, then what holds everywhere."""

from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import page_showcase as show
import pytest
from page_looks import LOOKS, read, says
from page_looks_more import MORE_LOOKS
from page_samples import overview_page

from napkinstack.status_page.model import Need, Page, State
from napkinstack.status_page.render import render

TABLES = LOOKS | MORE_LOOKS
LOOK = (Path(__file__).parent / "page_look.js").read_text(encoding="utf-8")
GUTTER = 15  # px
WORD = "averyveryverylongunbrokenword" * 8


def _long() -> Page:
    """A word that no space breaks in every place a name may be."""
    page = show.full()
    return replace(
        page,
        project=replace(page.project, name="Acme " + WORD),
        cycle=replace(page.cycle, name=WORD),
        deliverables=tuple(
            replace(one, title=WORD, holder=one.holder and WORD[:60], criteria=(WORD,))
            for one in page.deliverables
        ),
        lots=tuple(replace(lot, name=WORD) for lot in page.lots),
        needs=(Need(WORD),) * 5,
    )


PAGES = {
    "full": show.full,
    "board": show.board,
    "finished": show.finished,
    "sizes": show.sizes,
    "merges": overview_page,
    "long": _long,
    "longboard": lambda: replace(_long(), lots=()),
    "few": lambda: replace(show.one(State.FREE), lots=()),
}


def _by_key(selector: str) -> Callable[[Any], None]:
    """The focus as the keyboard gives it."""

    def focus(tab: Any) -> None:
        tab.keyboard.press("Tab")
        tab.eval_on_selector(selector, "e => { e.blur(); e.focus(); }")

    return focus


def _hover(tab: Any) -> None:
    tab.emulate_media(reduced_motion="no-preference")
    tab.hover("#overview .lot.done")
    tab.evaluate("() => Promise.all(document.getAnimations().map(one => one.finished)).then(() => 0)")


def _tour(tab: Any) -> None:
    for button in (".tour-button", ".tour-next", ".tour-next"):
        tab.click(button)


# What is done to a page before it is measured.
MOMENTS: dict[str, Callable[[Any], None]] = {
    "opened": lambda tab: tab.eval_on_selector_all("details", "all => all.forEach(e => { e.open = true })"),
    "tour": lambda tab: tab.click(".tour-button"),
    "touring": _tour,
    "tip": _by_key("#overview .term"),
    "chain": _by_key("#overview .lot a"),
    "skip": _by_key(".skip"),
    "pressed": lambda tab: tab.eval_on_selector(".pill.review", "e => e.click()"),
    "panel": lambda tab: tab.eval_on_selector("#overview .lot.review a", "e => e.click()"),
    "paper": lambda tab: tab.emulate_media(media="print"),
    "moving": lambda tab: tab.emulate_media(reduced_motion="no-preference"),
    "hovered": _hover,
}
BY_KEY = ("tip", "chain", "skip")
# The tab is opened as one of these, and the page shows one section as for a reader.
FINGER = {"has_touch": True, "is_mobile": True}
AS_IT_OPENS = ("one tab", "panel", "tour", "touring")


@pytest.fixture(scope="module")
def shown(browser: Any, tmp_path_factory: pytest.TempPathFactory) -> Iterator[Callable[..., Any]]:
    """A page at a width and a moment, every tab of it in sight; opened once, for both themes."""
    folder, tabs = tmp_path_factory.mktemp("look"), {}

    def shown(page: str, width: int, moment: str = "") -> Any:
        if (page, width, moment) not in tabs:
            file = folder / f"{page}.html"
            if not file.exists():
                file.write_text(render(PAGES[page]()), encoding="utf-8")
            tab = browser.new_page(
                viewport={"width": width, "height": 900},
                color_scheme="light",
                reduced_motion="reduce",
                java_script_enabled=moment != "no script",
                **(FINGER if moment == "finger" else {}),
            )
            tab.goto(file.as_uri())
            if moment not in AS_IT_OPENS:
                every = "all => all.forEach(e => e.classList.add('shown'))"
                tab.eval_on_selector_all("main > section", every)
            # Chrome keeps the room of a scrollbar, Firefox driven without a screen does not.
            if tab.evaluate("() => innerWidth === document.documentElement.getBoundingClientRect().width"):
                tab.set_viewport_size({"width": width - GUTTER, "height": 900})
            if moment not in BY_KEY:
                MOMENTS.get(moment, lambda tab: None)(tab)
            tab.evaluate(LOOK)
            tabs[page, width, moment] = tab
        tab = tabs[page, width, moment]
        if moment in BY_KEY:  # a tab opened since took the focus away in Firefox
            tab.bring_to_front()
            MOMENTS[moment](tab)
        return tab

    yield shown
    for tab in tabs.values():
        tab.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("where", TABLES, ids=" ".join)
def test_the_page_looks_as_the_table_says(shown: Any, where: tuple[str, ...], theme: str) -> None:
    page, widths, moment = where
    rows = read(TABLES[where])
    wrong = []
    for width in map(int, widths.split()):
        tab = shown(page, width, moment)
        tab.emulate_media(color_scheme=theme)
        found = tab.evaluate("rows => look(rows)", [[selector, list(facts)] for selector, facts in rows])
        for (selector, facts), seen in zip(rows, found, strict=True):
            for (fact, expected), answers in zip(facts.items(), seen, strict=True):
                wrong += [
                    f"{width}px {selector} | {fact}: {answer}, expected {expected}"
                    for answer in answers or ["nothing"]
                    if not says(fact, expected, answer)
                ]
    assert wrong == []


# The texts a reader sees over one another, or out of the page.
JUMBLED = """() => {
  const lines = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const node = walk.currentNode, own = node.parentElement;
    if (!node.data.trim() || !own.checkVisibility({ checkOpacity: true }) || own.closest('.sr, svg')) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const { left, top, right, bottom } of range.getClientRects()) {
      const line = { node, left, top, right, bottom, words: node.data.trim().slice(0, 40) };
      for (let e = own; e !== document.body; e = e.parentElement) {
        if (getComputedStyle(e).overflowX === 'visible') continue;
        const cut = e.getBoundingClientRect();
        line.left = Math.max(line.left, cut.left); line.right = Math.min(line.right, cut.right);
        line.top = Math.max(line.top, cut.top); line.bottom = Math.min(line.bottom, cut.bottom);
      }
      if (line.right - line.left > 1 && line.bottom - line.top > 1) lines.push(line);
    }
  }
  lines.sort((a, b) => a.top - b.top);
  const wrong = lines.filter(a => a.left < 0 || a.right > innerWidth).map(a => `${a.words} leaves the page`);
  lines.forEach((a, at) => {
    for (const b of lines.slice(at + 1)) {
      const across = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const down = Math.min(a.bottom, b.bottom) - b.top;  // two lines close to one another touch
      if (a.node === b.node || across <= 2 || down <= 0.4 * (b.bottom - b.top)) continue;
      wrong.push(`${a.words} under ${b.words}`);
    }
  });
  if (document.documentElement.scrollWidth > innerWidth) wrong.push('the page scrolls sideways');
  return wrong;
}"""


@pytest.mark.parametrize("width", [390, 800, 1280])
@pytest.mark.parametrize("page", ["full", "long", "board", "merges"])
def test_no_text_lies_over_another_nor_leaves_the_page(shown: Any, page: str, width: int) -> None:
    assert shown(page, width).evaluate(JUMBLED) == []


def test_every_control_shows_the_focus_of_the_keyboard(shown: Any) -> None:
    """Inside a frame that scrolls and would cut it, the ring stands inside its control."""
    tab = shown("full", 1280)
    tab.bring_to_front()
    tab.evaluate("document.activeElement.blur()")
    tab.keyboard.press("Tab")
    rings = """() => {
      const found = {}, all = 'a, button, summary, input, select, [tabindex="0"]';
      for (const e of [...document.querySelectorAll(all)].filter(e => e.checkVisibility())) {
        e.focus();
        const card = e.closest('.lot') ? '.lot:has(:focus-visible)' : ':focus-visible';
        const [[[ring]]] = look([[card, ['ring']]]);
        (found[ring] ??= new Set()).add(e.closest('nav, .shelf') ? 'framed' : 'free');
        e.blur();
      }
      return Object.entries(found).map(([ring, where]) => [ring, ...where]);
    }"""
    assert sorted(tab.evaluate(rings)) == [["2 solid link -2", "framed"], ["2 solid link 2", "free"]]


def test_the_link_of_a_card_takes_the_mouse_on_the_whole_card_and_no_line_does(shown: Any) -> None:
    tab = shown("full", 1280)
    missed = """() => [...document.querySelectorAll('#overview .lot')].flatMap(e => {
      e.scrollIntoView({ block: 'center' });
      const { left, top, right, bottom } = e.getBoundingClientRect();
      const hit = [[left + 4, top + 14], [right - 4, bottom - 14], [left + 2, (top + bottom) / 2]]
        .map(at => document.elementFromPoint(...at)?.closest('a'));
      return hit.filter(one => one?.closest('.lot') !== e);
    }).length"""
    assert tab.evaluate(missed) == 0
    over = "s => +getComputedStyle(document.querySelector(s)).zIndex"
    assert tab.evaluate(over, "#overview .lot") > tab.evaluate(over, "#overview .links")
    assert tab.eval_on_selector(".links", "e => getComputedStyle(e).pointerEvents") == "none"


@pytest.mark.parametrize(("width", "moment", "least"), [(390, "", 44), (800, "finger", 44), (1280, "", 24)])
def test_every_control_is_large_enough(shown: Any, width: int, moment: str, least: int) -> None:
    """Its box, or the zone drawn round it; apart: a link in a sentence, a long need, how wide a number is."""
    small = """least => [...document.querySelectorAll('a, button, summary, select, input, .term')]
      .filter(e => e.checkVisibility() && !e.closest(`.skip, details.need, .plan-lot > p`))
      .flatMap(e => {
        const zone = getComputedStyle(e, '::after'), box = e.getBoundingClientRect();
        const placed = zone.position === 'absolute' && zone.content !== 'none';
        const size = (side) => Math.max(box[side], placed ? parseFloat(zone[side]) || 0 : 0);
        const [wide, high] = [size('width') + 0.1, size('height') + 0.1];
        const small = high < least || (wide < least && e.textContent[0] !== '#');
        return small ? [`${e.outerHTML.slice(0, 80)} ${wide}x${high}`] : [];
      })"""
    assert shown("full", width, moment).evaluate(small, least) == []


def test_a_segment_of_a_band_is_as_wide_as_its_share(shown: Any) -> None:
    wide = "all => all.map(e => [...e.children].map(one => one.getBoundingClientRect().width))"
    bands = shown("sizes", 1280).eval_on_selector_all("#overview .strip", wide)
    assert [round(12 * done / (done + left)) for done, left in bands] == list(range(1, 12))


def test_what_only_a_screen_reader_hears_is_out_of_sight_and_not_hidden(shown: Any) -> None:
    wrong = """all => all.filter(e => {
      const s = getComputedStyle(e), box = e.getBoundingClientRect();
      const heard = s.display !== 'none' && s.visibility === 'visible' || e.closest('details');
      return !heard || box.width > 1 || box.height > 1 || s.clipPath !== 'inset(50%)';
    }).length"""
    assert shown("full", 1280).eval_on_selector_all(".sr", wrong) == 0
