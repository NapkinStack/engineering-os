"""Room and reading, in a real browser."""

from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

import page_builders as build
import pytest
from page_serving import item, page

from napkinstack.status_page.model import Need, Page, State
from napkinstack.status_page.render import render

LONG = "A title long enough to take two lines in a row of the plan, and more than two in a column " * 2
BOXES = (
    "els => els.map(e => { const r = e.getBoundingClientRect();"
    " return [r.left, r.top, r.right, r.bottom, r.width, r.height] })"
)


def _page() -> Page:
    states = (State.DONE, State.REVIEW, State.PROGRESS, State.FREE)
    items = tuple(
        build.deliverable(f"D{n}", states[n % 4], "ann", title=LONG, criteria=(LONG * 3,))
        for n in range(1, 9)
    )
    lots = (build.lot("A", tuple(i.id for i in items), name="First"),)
    past = tuple(
        build.past_cycle(
            n,
            name=f"Past {n}",
            file=f"c/{n}.md",
            start=date(2026, 1, 1),
            end=date(2026, 1, 9),
            counts={State.DONE: 3},
        )
        for n in range(1, 12)
    )
    threads = (
        build.thread(
            "D1",
            holders=("ann",),
            first=date(2026, 5, 1),
            last=date(2026, 5, 3),
            state=State.FREE,
        ),
    )
    cycle = build.cycle(
        number=12,
        name="Now",
        file="c/12.md",
        start=date(2026, 5, 1),
        end=date(2026, 5, 28),
        day=20,
        length=28,
    )
    project = build.project(url="https://example.org/a/a", commit="abcdef0", read_at=datetime(2026, 5, 20, 9))
    needs = (Need("D1 \u2014 decider: Set the secret"), Need("D1 \u2014 decider: Name it"))
    return build.page(
        items, lots, project=project, cycle=cycle, needs=needs, past=past, work=build.work((), threads)
    )


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("room") / "page.html"
    file.write_text(render(_page()), encoding="utf-8")
    return file.as_uri()


def _wide(opened: Any, anchor: str = "", width: int = 1440) -> Any:
    return opened(anchor, viewport={"width": width, "height": 900})


def _boxes(tab: Any, selector: str) -> list[list[float]]:
    return tab.eval_on_selector_all(selector, BOXES)


@pytest.mark.parametrize("width", [760, 820, 959, 960, 1024, 1119, 1120, 1440])
@pytest.mark.parametrize("name", ["Acme", "Acme Meeting Assistant for every team of the house"])
def test_the_read_line_stands_at_the_right_before_the_buttons(
    opened: Any, tmp_path: Path, name: str, width: int
) -> None:
    full = _page()
    file = tmp_path / "index.html"
    file.write_text(render(replace(full, project=replace(full.project, name=name))), encoding="utf-8")
    tab = opened(page=file.as_uri(), viewport={"width": width, "height": 900})
    [read], [tour], [theme], [nav] = (
        _boxes(tab, f"header > {one}") for one in (".read-line", ".tour-button", ".theme", "nav")
    )
    assert read[2] <= tour[0] and tour[0] - read[2] <= 17
    assert theme[2] >= width - 34 - 20
    assert abs(tour[1] - theme[1]) < 1 and read[1] < tour[3] and tour[1] < read[3]
    assert read[0] >= nav[2] or read[3] <= nav[1]


@pytest.mark.parametrize("width", [390, 1440])
def test_no_sideways_scrolling(opened: Any, width: int) -> None:
    for anchor in ("", "#plan", "#who", "#history"):
        tab = _wide(opened, anchor, width)
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth"), (anchor, width)


def test_overview_starts_at_the_headline_with_the_cycle_beside_it(opened: Any) -> None:
    tab = _wide(opened)
    places = ("#overview .headline", "#overview .cycle", "#overview")
    [head], [cycle], [main] = (_boxes(tab, one) for one in places)
    assert head[1] - main[1] <= 1 and cycle[1] - main[1] <= 1
    assert _boxes(tab, "#overview-title")[0][4] <= 1


def test_the_key_of_a_group_is_drawn_left_of_its_words(opened: Any) -> None:
    tab = _wide(opened)
    drawn = tab.eval_on_selector_all(
        "#overview .needs > li", "els => els.map(e => getComputedStyle(e, '::before').content)"
    )
    assert drawn[0].startswith('"D1"') and drawn[1] == "none"
    assert tab.inner_text("#overview .needs > li >> nth=1").endswith("Name it")


@pytest.mark.parametrize("width", [1440, 390])
def test_plan_cells_breathe_and_tracks_touch(opened: Any, width: int) -> None:
    tab = _wide(opened, "#plan", width)
    rows = _boxes(tab, "#plan .row")
    titles = _boxes(tab, "#plan .row > .title")
    inner = tab.eval_on_selector_all(
        "#plan .row > .title", "els => els.map(e => parseFloat(getComputedStyle(e).paddingTop))"
    )
    if width == 390:
        assert titles[0][1] - rows[0][1] >= 8
    else:
        assert min(inner) >= 8
        cells = _boxes(tab, "#plan .row > .state > .track i:first-child")
        assert abs(cells[0][3] - cells[1][1]) <= 1


def test_criteria_are_at_most_75ch(opened: Any) -> None:
    tab = _wide(opened, "#plan")
    tab.click("#plan summary.row >> nth=0")
    wide, ch = tab.eval_on_selector(
        "#plan .more > ul li",
        "e => { const s = document.createElement('span'); s.textContent = '0'.repeat(75);"
        " s.style.whiteSpace = 'nowrap'; e.append(s); const w = s.offsetWidth; s.remove();"
        " return [e.getBoundingClientRect().width, w] }",
    )
    assert wide <= ch + 1


def test_the_count_line_stands_one_step_above_the_track_names(opened: Any) -> None:
    tab = _wide(opened, "#plan")
    [count], [names] = (_boxes(tab, f"#plan {s}") for s in (".found [role=status]", ".track-head .names"))
    assert names[1] - count[3] <= 24


def test_the_shelf_takes_the_whole_width(opened: Any) -> None:
    tab = _wide(opened, "#history")
    piles = _boxes(tab, ".cycle-pile")
    assert all(40 <= p[4] <= 72 for p in piles) and piles[0][4] == 72
    narrow = _wide(opened, "#history", 390)
    assert min(p[4] for p in _boxes(narrow, ".cycle-pile")) >= 40


def test_request_links_keep_close_lines_and_24px_targets(opened: Any) -> None:
    tab = _wide(opened, "#history")
    tab.evaluate(
        "document.querySelector('#history').insertAdjacentHTML('beforeend', '<div class=flow>"
        "<article><ul><li><span class=why><a href=#history>#1</a> <a href=#history>#2</a>"
        "</span></li></ul></article></div>')"
    )
    for link in _boxes(tab, ".flow .why a"):
        assert 24 <= link[5] <= 28 and link[4] >= 24


def test_the_loom_fills_the_room(opened: Any) -> None:
    tab = _wide(opened, "#who")
    assert _boxes(tab, "#who .axis > svg")[0][4] >= 1100


def test_a_scrolling_loom_opens_on_today(opened: Any) -> None:
    tab = _wide(opened, "#who", 800)
    [loom], [today] = (_boxes(tab, f"#who {s}") for s in (".loom", ".now"))
    assert loom[0] <= today[0] and today[2] <= loom[2]


def test_no_thread_shows_under_a_name(opened: Any, tmp_path: Path) -> None:
    days = (date(2026, 5, 1), date(2026, 5, 25))
    threads = tuple(
        build.thread(f"D{n}", holders=("ann",), first=days[0], last=days[1], state=State.FREE)
        for n in range(1, 9)
    )
    lane = build.lane("ann", tuple(f"D{n}" for n in range(1, 9)), held=8, last_work=date(2026, 5, 20))
    file = tmp_path / "index.html"
    file.write_text(render(replace(_page(), work=build.work((lane,), threads))), encoding="utf-8")
    tab = opened("#who", file.as_uri(), viewport={"width": 800, "height": 900})
    [name], [weave] = (_boxes(tab, f"#who .lane {s}") for s in (".lane-who", "svg.weave"))
    assert name[1] <= weave[1] and name[3] >= weave[3]


def test_the_footer_stands_on_one_line(opened: Any) -> None:
    tab = _wide(opened)
    assert len({round(box[1] + box[5] / 2) for box in _boxes(tab, "footer > p")}) == 1


def test_a_board_title_takes_two_lines_at_most(opened: Any, tmp_path: Any) -> None:
    full = _page()
    file = tmp_path / "board.html"
    file.write_text(
        render(build.page(full.deliverables, project=full.project, cycle=full.cycle, needs=())), "utf-8"
    )
    tab = opened(page=file.as_uri(), viewport={"width": 1440, "height": 900})
    assert max(box[5] for box in _boxes(tab, ".item > .what")) <= 46


def test_a_key_of_three_or_four_characters_stands_on_one_line(opened: Any, tmp_path: Path) -> None:
    items = (item(1), replace(item(123), id="D123"))
    lots = (
        build.lot("L13", ("D1",), name="Checkout and invoices"),
        build.lot("L" * 40, ("D123",), name="Long"),
    )
    needs = (Need("D123 \u2014 decider: Choose the price"),)
    file = tmp_path / "index.html"
    file.write_text(render(replace(page(5), deliverables=items, lots=lots, needs=needs)), encoding="utf-8")
    tab = opened(page=file.as_uri(), viewport={"width": 1440, "height": 900})
    high = tab.locator(".lot .key").first.evaluate("(key) => key.getBoundingClientRect().height")
    assert high <= 30
    over = "(lot) => [lot.scrollWidth, lot.clientWidth]"
    wide, room = tab.locator(".lot").nth(1).evaluate(over)
    assert wide <= room
    key = tab.locator(".needs > li").first.evaluate(
        "(li) => [getComputedStyle(li, '::before').width, getComputedStyle(li).paddingLeft].map(parseFloat)"
    )
    assert key[0] < key[1]
