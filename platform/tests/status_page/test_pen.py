"""The hand-drawn line, the headline it underlines, the empty card and the unread sources."""

from datetime import datetime

import page_builders as build
import pytest
from page_html import plain

from napkinstack.status_page.model import Need, Page, Unread
from napkinstack.status_page.pen import underline
from napkinstack.status_page.render import render


def _page(
    needs: tuple[Need, ...] | None = (), unread: tuple[Unread, ...] = (), stage: str | None = None
) -> Page:
    cycle = build.cycle()
    project = build.project(read_at=datetime(2026, 12, 6, 9, 0))
    return build.page(project=project, cycle=cycle, needs=needs, unread=unread, stage=stage)


def _overview(page: Page) -> str:
    return plain(render(page)).split('<section id="overview"')[1].split("</section>")[0]


def test_the_line_is_one_decorative_path() -> None:
    drawn = underline()
    assert drawn.startswith('<svg class="pen"') and 'aria-hidden="true"' in drawn
    assert drawn.count("<path") == 1
    assert drawn == underline()


@pytest.mark.parametrize(
    ("needs", "klass", "words"),
    [
        ((Need("Approve"),), "said", "One thing waits on you"),
        ((), "said calm", "Nothing waits on you"),
    ],
)
def test_the_headline_is_underlined_by_hand(needs: tuple[Need, ...], klass: str, words: str) -> None:
    expected = f'<p class="headline"><span class="{klass}">{words}{underline()}</span></p>'
    assert expected in _overview(_page(needs))


@pytest.mark.parametrize("page", [_page(None), _page(None, stage="unframed")])
def test_an_answer_not_read_has_no_line(page: Page) -> None:
    headline = _overview(page).split('<p class="headline">')[1].split("</p>")[0]
    assert "<svg" not in headline


def test_nothing_waiting_is_said_in_a_card() -> None:
    assert '<div class="needs-card none"><p>No action needed.</p></div>' in _overview(_page())
    assert "No action needed" not in _overview(_page(None))


@pytest.mark.parametrize(("count", "words"), [(1, "1 source"), (2, "2 sources")])
def test_other_unread_sources_are_counted_under_the_card(count: int, words: str) -> None:
    unread = tuple(Unread(f"source {n}", "reason") for n in range(count))
    markup = _overview(_page(unread=(Unread("needs", "reason"), *unread)))
    line = f'<p class="unread-line"><a href="#sources">{words} could not be read</a></p>'
    assert line in markup
    assert markup.index("needs-card") < markup.index(line)
    assert '<section id="sources"' in render(_page())


def test_no_line_when_only_the_needs_are_unread() -> None:
    assert "unread-line" not in _overview(_page(None, (Unread("needs", "reason"),)))
    assert "unread-line" not in _overview(_page())
