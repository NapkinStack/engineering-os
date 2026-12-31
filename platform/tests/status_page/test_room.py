"""Room and reading: what Overview no longer draws, the board's columns, the loom's width."""

import re
from datetime import date, datetime, timedelta

import page_builders as build
from page_css import CSS

from napkinstack.status_page.board import state_board
from napkinstack.status_page.model import State
from napkinstack.status_page.render import render
from napkinstack.status_page.who_tab import who_tab

CYCLE = build.cycle(
    number=1, name="The spike", file="c/1.md", start=date(2026, 1, 1), end=date(2026, 1, 29), day=3, length=28
)


def item(no, state=State.FREE, title="A title"):
    return build.deliverable(f"D{no}", state, title=title)


def page(items=(), cycle=CYCLE, work=None):
    project = build.project("Demo", read_at=datetime(2026, 1, 3, 9))
    return build.page(items, project=project, cycle=cycle, needs=(), work=work)


def overview(markup):
    return markup.split('<section id="overview"')[1].split("</section>")[0]


def test_overview_keeps_its_title_and_question_for_a_reader_only():
    found = overview(render(page([item(1)])))
    assert '<h2 id="overview-title" class="sr">Overview</h2>' in found
    assert '<p class="question sr">What needs you? Where is the cycle? What is moving?</p>' in found


def test_the_word_cycle_is_explained_on_the_cycle_s_name_line():
    found = overview(render(page([item(1)])))
    line = re.search(r'<p class="cycle-name">(.*?)</p>', found).group(1)
    assert 'class="term"' in line and ">Cycle</span> 1, The spike" in line


def test_the_other_tabs_keep_title_and_question_in_sight():
    markup = render(page([item(1)]))
    assert '<h2 id="plan-title">Plan</h2>\n<p class="question">' in markup


def test_a_column_shows_five_and_folds_the_rest():
    assert "<details" not in state_board(page([item(n) for n in range(5)]))
    assert "<summary>3 more</summary>" in state_board(page([item(n) for n in range(8)]))


def test_a_board_title_is_whole_in_its_attribute():
    markup = state_board(page([item(1, title='Long "one" <b>')]))
    assert '<span class="what" title="Long &quot;one&quot; &lt;b&gt;">' in markup


def test_a_board_title_takes_two_lines_on_screen_and_all_on_paper():
    assert ".item > .what { display: -webkit-box; -webkit-line-clamp: 2;" in CSS
    assert ".item > .what { display: block; -webkit-line-clamp: none;" in CSS


def test_the_board_key_takes_the_state_s_tint():
    for state in ("done", "review", "progress", "free"):
        assert f".col.{state} .key" in CSS


def widest(days):
    first = date(2026, 1, 1)
    cycle = build.cycle(
        number=1, name="c", file="c.md", start=first, end=first + timedelta(days=days), day=1, length=days
    )
    work = build.work(
        (),
        (build.thread("D1", first=date(2026, 1, 1), last=date(2026, 1, 2), state=State.FREE),),
    )
    found = who_tab(page(cycle=cycle, work=work))
    return int(re.search(r'<svg class="weave" aria-hidden="true" width="(\d+)"', found).group(1))


def test_the_grid_of_days_fills_about_1120px():
    for days in (7, 14, 28, 31):
        assert 1080 <= widest(days) <= 1121, days
