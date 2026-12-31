"""`needs.py`: what waits on the person, the needs of one deliverable under its key."""

import html
import re
from datetime import datetime

import page_builders as build
import pytest

from napkinstack.status_page.model import Need
from napkinstack.status_page.needs import need_prefix, needs_card
from napkinstack.status_page.render import render

DASH = "\u2014"
HELD = {"D1", "D2"}


def said(ident="D1", what="Set the secret", role="decider"):
    return f"{ident} {DASH} {role}: {what}"


def page(*texts, ids=("D1", "D2")):
    items = tuple(build.deliverable(i, title=i) for i in ids)
    project = build.project("Demo", read_at=datetime(2026, 1, 1, 9))
    return build.page(items, project=project, needs=tuple(Need(t) for t in texts))


def test_the_exact_prefix_of_a_held_deliverable_is_read():
    assert need_prefix(said(), HELD) == ("D1", f"D1 {DASH} decider: ")


@pytest.mark.parametrize(
    "text",
    [
        "D1 decider: Set the secret",
        "D1 - decider: Set the secret",
        f"D1 {DASH} verifier: Read it",
        f"D1 {DASH} Decider: Read it",
        f"D1{DASH}decider: Read it",
        f"D9 {DASH} decider: not in this cycle",
        f"See D1 {DASH} decider: later",
        f"D1 {DASH} decider:Set",
        f"D1 {DASH} decider: ",
        f"<b>D1</b> {DASH} decider: x",
        f"D1\n{DASH} decider: x",
        "",
    ],
)
def test_anything_else_is_no_prefix(text):
    assert need_prefix(text, HELD) is None


def test_hostile_words_after_the_prefix_stay_text():
    markup = needs_card(page(said(what='<img src=x onerror="a">')))
    assert "<img" not in markup and "&lt;img src=x onerror=&quot;a&quot;&gt;" in markup


def test_a_hostile_id_of_the_cycle_never_leaves_its_attribute():
    markup = needs_card(page(said('a"><i>'), ids=('a"><i>',)))
    assert "<i>" not in markup and 'data-key="a&quot;&gt;&lt;i&gt;"' in markup


def plain(markup):
    return html.unescape(re.sub(r"<[^>]+>", "", markup))


def test_the_words_stay_whole_and_the_prefix_leaves_the_sight():
    markup = needs_card(page(said()))
    assert f'<span class="sr">D1 {DASH} decider: </span>Set the secret' in markup
    assert said() in plain(markup)


def items(markup):
    return re.findall(r"<li([^>]*)>(.*?)</li>", markup, re.S)


def test_consecutive_needs_of_one_deliverable_draw_their_key_once():
    markup = needs_card(page(said(), said(what="Name it"), said("D2"), "Approve the plan"))
    attributes = [a for a, _ in items(markup)]
    assert attributes == [' class="of" data-key="D1"', ' class="of"', ' class="of" data-key="D2"', ""]


def test_the_key_is_drawn_again_when_the_group_is_cut_or_broken():
    markup = needs_card(page("a", said(), said(), said(), "b", said()))
    assert markup.count('data-key="D1"') == 3  # in sight, folded, after another need
    assert "<summary>3 more</summary>" in markup


def test_the_headline_counts_every_need_and_three_stay_in_sight():
    markup = render(page(*[said(what=f"n{no}") for no in range(13)]))
    assert 'aria-describedby="figure-needs">13<' in markup
    assert markup.split("<summary>10 more</summary>")[0].count('<li class="of"') == 3


def test_a_long_need_is_still_cut_and_keeps_its_prefix_for_a_reader():
    markup = needs_card(page(said(what="x " * 120)))
    assert f'<summary><span class="sr">D1 {DASH} decider: </span>x x' in markup


def test_marks_are_still_read_after_the_prefix():
    assert "<code>K</code>" in needs_card(page(said(what="set `K`")))
