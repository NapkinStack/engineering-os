"""`who_tab.py`: the loom, one lane per holder, and its table."""

import re
from datetime import date, datetime

import page_builders as build

from napkinstack.status_page.model import State, Unread
from napkinstack.status_page.render import render
from napkinstack.status_page.who_tab import who_tab

CYCLE = build.cycle(
    number=20, name="short", file="docs/x.md", start=date(2026, 1, 5), end=date(2026, 1, 12), day=3, length=7
)


def thread(ident, first=5, last=7, holders=("ada",), state=State.PROGRESS, prs=(), days=None):
    return build.thread(
        ident,
        holders=holders,
        first=date(2026, 1, first) if first else None,
        last=date(2026, 1, last) if last else None,
        pull_requests=prs,
        state=state,
        days_to_merge=days,
    )


def lane(holder, *ids, held=1, delivered=0, opened=0, merged=0, last=7):
    return build.lane(
        holder,
        ids,
        held=held,
        delivered=delivered,
        opened=opened,
        merged=merged,
        last_work=date(2026, 1, last) if last else None,
    )


def page(lanes=(), threads=(), today=7, unread=(), project="Acme"):
    return build.page(
        project=build.project(project, "https://forge.example/acme", read_at=datetime(2026, 1, today, 12)),
        cycle=CYCLE,
        unread=unread,
        work=build.work(lanes, threads),
    )


def rects(html):
    """Each thread's (x, y, width) in the order drawn."""
    return [
        tuple(int(n) for n in found) for found in re.findall(r'<rect x="(\d+)" y="(\d+)" width="(\d+)"', html)
    ]


def test_no_holder_and_no_work_says_so():
    assert who_tab(page()) == '<p class="none">No work recorded.</p>'


def test_no_work_with_a_source_not_read_is_never_said_empty():
    found = who_tab(page(unread=(Unread("merged pull requests", "forge command failed"),)))
    assert "could not be read" in found
    assert "No work recorded" not in found


def test_a_lane_says_its_counts_in_words():
    found = who_tab(page([lane("ada", "D1", held=3, delivered=2, opened=1, merged=2)], [thread("D1")]))
    assert "3 held, 2 delivered. Pull requests: 1 open, 2 merged. Last work 7 Jan." in found


def test_a_count_not_read_is_never_zero():
    one = lane("ada", "D1", held=None, delivered=None, opened=None, merged=None, last=None)
    found = who_tab(page([one], [thread("D1")]))
    assert "Held not read, delivered not read. Pull requests: open not read, merged not read." in found
    assert "Last work not read." in found


def test_lanes_are_in_the_order_of_the_names_shown():
    lanes = [lane("acme-zed[bot]", "D1"), lane("bo", "D1")]
    found = who_tab(page(lanes, [thread("D1", holders=("acme-zed[bot]", "bo"))]))
    assert found.index(">bo</p>") < found.index(">zed</p>")
    assert 'title="acme-zed[bot]"' in found


def test_a_thread_runs_from_first_to_last_day_included_and_one_day_is_one_column():
    found = who_tab(page([lane("ada", "D1", "D2")], [thread("D1", 5, 5), thread("D2", 6, 8)]))
    (x1, _, w1), (x2, _, w2) = rects(found)
    assert (x2 - x1, w2) == (w1, 3 * w1)


def test_overlapping_threads_take_the_first_free_line_by_start_then_id():
    threads = [thread("D9", 5, 9), thread("D2", 5, 6), thread("D3", 12, 12)]
    found = who_tab(page([lane("ada", "D9", "D2", "D3")], threads))
    drawn = rects(found)
    assert drawn[0][1] < drawn[1][1]  # D2 first, by id, then D9 below it
    assert drawn[2][1] == drawn[0][1]  # D3 is free of both: the first line again
    assert found.index(">D2<") < found.index(">D9<")


def test_a_thread_under_48px_has_its_id_beside_it():
    # D3 widens the grid to 30 days, so that one day is narrow.
    threads = [thread("D1", 5, 5), thread("D2", 7, 11), thread("D3", 30, 30)]
    found = who_tab(page([lane("ada", "D1", "D2", "D3")], threads))
    (x1, _, w1), (x2, _, w2), _ = rects(found)
    texts = [int(n) for n in re.findall(r'<text x="(\d+)"', found[found.index('class="lane"') :])]
    assert w1 < 48 <= w2
    assert texts[0] > x1 + w1
    assert x2 < texts[1] < x2 + w2


def test_a_check_ends_a_merged_thread_only():
    one = who_tab(page([lane("ada", "D1")], [thread("D1", state=State.DONE)]))
    two = who_tab(page([lane("ada", "D1")], [thread("D1", state=State.UNKNOWN)]))
    assert 'class="check"' in one
    assert 'class="check"' not in two


def test_a_thread_with_a_date_not_read_is_listed_under_its_lane():
    found = who_tab(page([lane("ada", "D1")], [thread("D1", None, 7)]))
    assert rects(found) == []
    assert "D1, dates not read" in found


def test_work_with_no_holder_is_listed_apart():
    found = who_tab(page([], [thread("D4", None, None, holders=())]))
    assert "Holder not read: D4" in found


def test_today_is_drawn_only_inside_the_cycle():
    lanes, threads = [lane("ada", "D1")], [thread("D1")]
    assert 'class="today"' in who_tab(page(lanes, threads, today=11))
    assert 'class="today"' not in who_tab(page(lanes, threads, today=20))


def test_the_grid_widens_to_hold_work_outside_the_cycle():
    found = who_tab(page([lane("ada", "D1")], [thread("D1", 2, 6)]))
    assert rects(found)[0][0] >= 0


def test_names_and_ids_are_escaped():
    name = '<b>"x'
    found = who_tab(page([lane(name, "<D1>")], [thread("<D1>", holders=(name,))]))
    assert "<b>" not in found and "<D1>" not in found
    assert 'title="&lt;b&gt;&quot;x"' in found


def test_the_table_gives_each_deliverable_with_its_dates_and_days():
    one = thread("D1", 5, 8, state=State.DONE, prs=(9,), days=3)
    found = who_tab(page([lane("ada", "D1")], [one]))
    table = found.split("<details", 1)[1]
    assert '<a href="https://forge.example/acme/pull/9">#9</a>' in table
    for cell in ("5 Jan", "8 Jan", "Delivered", "3"):
        assert f"<td>{cell}</td>" in table


def test_the_table_says_what_it_does_not_know():
    found = who_tab(page([lane("ada", "D1")], [thread("D1", None, None, state=State.UNKNOWN)]))
    assert found.count("<td>Not read</td>") >= 3
    assert "<td>Not known</td>" in found


def test_the_caption_and_the_frame():
    found = who_tab(page([lane("ada", "D1")], [thread("D1")]))
    assert "A thread is the time between first and last work, not the effort." in found
    assert 'class="loom" role="region" aria-label="Threads of work" tabindex="0"' in found
    assert "style=" not in found and "<script" not in found
    assert not set("—…→") & set(found)


def test_the_who_section_of_the_page_shows_the_loom():
    html = render(page([lane("ada", "D1")], [thread("D1")]))
    section = html.split('<section id="who"', 1)[1].split("</section>", 1)[0]
    assert 'class="loom"' in section


def test_the_lane_takes_no_class_of_the_lot_cards():
    """Measured on a screenshot: `.who` is the cards' holder, which cut the counts and moved them."""
    found = who_tab(page([lane("ada", "D1")], [thread("D1")]))
    assert not {"who", "name", "holder"} & {
        c for value in re.findall(r'class="([^"]*)"', found) for c in value.split()
    }


def test_the_days_are_dated_above_the_lanes():
    html = who_tab(page([lane("ada", "D1")], [thread("D1")], today=7))
    axis = html[html.index('class="axis"') : html.index('class="lane"')]
    assert ">5 Jan</text>" in axis and ">11 Jan</text>" in axis and ">Today</text>" in axis


def test_today_is_not_named_outside_the_cycle():
    assert ">Today<" not in who_tab(page([lane("ada", "D1")], [thread("D1")], today=20))


def test_today_reads_inside_the_drawing_on_the_last_day():
    html = who_tab(page([lane("ada", "D1")], [thread("D1")], today=11))
    assert re.search(r'<text class="now" x="\d+" y="\d+" text-anchor="end">Today', html)


def test_a_thread_takes_the_tint_of_its_state():
    threads = [thread(f"D{no}", state=state) for no, state in enumerate(State)]
    html = who_tab(page([lane("ada", *[t.deliverable for t in threads])], threads))
    for state in State:
        assert f'<g class="{state.value}"><rect' in html
    assert html.count('class="check"') == 2  # done and accepted


def test_the_table_says_each_state_in_words():
    """The colour of a thread is never the only way to read its state."""
    threads = [thread("D1", state=State.REVIEW), thread("D2", state=State.PROGRESS)]
    found = who_tab(page([lane("ada", "D1", "D2")], threads))
    assert '<th scope="col">State</th>' in found
    assert "<td>In review</td>" in found and "<td>In progress</td>" in found


def test_the_first_day_after_the_cycle_is_not_drawn():
    """`end` is the first day the cycle is over: seven days, the last one the 11th."""
    html = who_tab(page([lane("ada", "D1")], [thread("D1")], today=12))
    assert ">Today" not in html and "11 Jan" in html and "12 Jan" not in html


def test_a_stale_hold_is_said_in_the_table_of_work():
    held = build.page([build.deliverable("D1", State.PROGRESS, "ada", stale=True)], cycle=CYCLE,
                      work=build.work([lane("ada", "D1", "D2")], [thread("D1"), thread("D2")]))
    assert re.findall(r"<td>(ada[^<]*)</td>", who_tab(held)) == ["ada (stale)", "ada"]
