"""`flow.py`: the History tab's last section, what was paid for twice, on invented values."""

import re
from datetime import date
from html import unescape

import page_builders as build

from napkinstack.status_page.flow import flow
from napkinstack.status_page.model import (
    Budget,
    Cause,
    Flow,
    Over,
    OverBudget,
    Repeat,
    Repeated,
    Scattered,
    Unread,
    Verdict,
)
from napkinstack.status_page.render import render

ACME = build.project(url="https://github.com/example/acme", commit="abc")


def _repeated(pull, answers, *causes):
    return Repeated(pull, answers, tuple(Repeat("a", "b", cause, False) for cause in causes))


def _page(checks=(), scattered=(), budget=(), unread=(), project=ACME, live=False):
    def verdict(rule, threshold, findings):
        return Verdict(rule, threshold, None if findings is None else tuple(findings), unread)

    verdicts = (
        verdict("repeated-checks", 3, checks),
        verdict("scattered-deliverable", 3, scattered),
        verdict("budget-out-of-step", 5, budget),
    )
    seen = Flow("First sale", date(2026, 12, 1), date(2026, 12, 14), live, verdicts)
    return build.page(project=project, flow=seen)


def _text(markup):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", markup)).strip()


def _cards(markup):
    """Each card without the text it offers, which says the same things again."""
    return [_ASK.sub("", card) for card in re.findall(r"<article>.*?</article>", markup, re.S)]


_ASK = re.compile(r'<div class="ask">.*?</div>', re.S)


def _asked(markup):
    """The text each card offers, as it is copied."""
    return [unescape(text) for text in re.findall(r"<pre[^>]*>(.*?)</pre>", markup, re.S)]


def test_no_cycle_to_look_at_shows_no_section():
    assert flow(build.page(project=ACME)) == ""


def test_the_section_names_its_cycle_its_dates_and_that_a_rule_can_be_wrong():
    text = _text(flow(_page()))
    assert "First sale, 1 Dec to 14 Dec" in text
    assert "can be wrong" in text
    assert "in progress" not in text
    assert "in progress" in _text(flow(_page(live=True)))


def test_a_rule_that_found_nothing_says_so_and_suggests_nothing():
    markup = flow(_page())
    assert len(_cards(markup)) == 3
    assert markup.count("Nothing found.") == 3
    assert "Consider" not in markup


def test_a_source_not_read_gives_its_reason_and_never_nothing_found():
    why = (Unread("check records", "no check records in this clone"),)
    markup = flow(_page(checks=None, scattered=None, budget=None, unread=why))
    assert "Nothing found" not in markup
    assert markup.count("Not read: check records, no check records in this clone.") == 3


def test_a_source_partly_read_is_said_beside_what_was_found():
    why = (Unread("check records", "2 records not wholly read"),)
    card, nothing, _ = _cards(flow(_page(checks=[_repeated(7, (False, True), Cause.UNSTABLE)], unread=why)))
    assert "#7" in card
    assert "Nothing found in what was read." in nothing
    assert "Not read: check records, 2 records not wholly read." in card


def test_repeated_checks_show_each_run_in_words_and_the_cause_of_each_repeat():
    found = _repeated(7, (False, True, None, True), Cause.UNSTABLE, Cause.UPDATE_ONLY, Cause.UPDATE_ONLY)
    card = _cards(flow(_page(checks=[found])))[0]
    assert 'href="https://github.com/example/acme/pull/7"' in card
    text = _text(card)
    assert "1 pull request" in text
    assert "4 runs: failed, passed, not read, passed" in text
    assert "Two answers on the same commit; brought up to date after a pass (2)" in text
    assert "3 runs or more" in text
    assert "this page's, not the project's" in text


def test_the_suggestion_follows_the_most_frequent_cause():
    checks = [
        _repeated(7, (False, True), Cause.UNSTABLE),
        _repeated(8, (True, True, True), Cause.NEW_AFTER_GREEN, Cause.NEW_AFTER_GREEN),
    ]
    [said] = re.findall(r"Consider[^<]*", _cards(flow(_page(checks=checks)))[0])
    assert "finishing the work" in said
    [said] = re.findall(r"Consider[^<]*", _cards(flow(_page(checks=checks[:1])))[0])
    assert "same commit" in said


def test_a_cause_not_known_suggests_nothing():
    card = _cards(flow(_page(checks=[_repeated(7, (True,) * 3, Cause.NOT_KNOWN, Cause.NOT_KNOWN)])))[0]
    assert "Consider" not in card
    assert "Cause not known (2)" in _text(card)


def test_the_longest_come_first_and_what_follows_the_fifth_is_folded():
    checks = [_repeated(n, (True,) * (n + 2), *[Cause.UPDATE_ONLY] * (n + 1)) for n in range(1, 8)]
    card = _cards(flow(_page(checks=checks)))[0]
    shown, folded = card.split("<details")
    assert re.findall(r">#(\d)<", shown) == ["7", "6", "5", "4", "3"]
    assert re.findall(r">#(\d)<", folded) == ["2", "1"]
    assert "<summary>2 more</summary>" in card


def test_a_scattered_deliverable_links_each_of_its_pull_requests():
    card = _cards(flow(_page(scattered=[Scattered("D1", (3, 4, 5)), Scattered("D2", (6, 7, 8, 9))])))[1]
    assert re.findall(r"pull/(\d)", card) == ["6", "7", "8", "9", "3", "4", "5"]
    assert "D2 in 4 pull requests" in _text(card)
    assert "Consider" in card


def test_the_budget_says_what_is_over_and_out_of_how_many():
    over = (
        Over(11, "c", Budget(612, 400, 3, 15)),
        Over(12, "c", Budget(10, 400, 16, 15)),
        Over(13, "c", Budget(500, 400, 20, 15)),
    )
    card = _cards(flow(_page(budget=[OverBudget(over, 20)])))[2]
    text = _text(card)
    assert "3 of the last 20 checked pull requests" in text
    assert "612 lines (400 allowed)" in text
    assert "16 files (15 allowed)" in text
    assert "500 lines (400 allowed), 20 files (15 allowed)" in text
    assert "10 lines" not in text


def test_only_a_rule_that_found_something_offers_a_text_for_the_agent():
    assert "Copy for my agent" not in flow(_page())
    assert "Copy for my agent" not in flow(_page(checks=None, unread=(Unread("records", "none"),)))
    markup = flow(_page(checks=[_repeated(7, (True,) * 3)]))
    assert markup.count("Copy for my agent") == len(_asked(markup)) == 1


def test_the_text_says_the_fact_its_links_the_rule_and_one_question():
    found = _repeated(7, (False, True, None), Cause.UNSTABLE, Cause.UPDATE_ONLY)
    why = (Unread("check records", "2 records not wholly read"),)
    [text] = _asked(flow(_page(checks=[found], unread=why)))
    assert "First sale, 1 Dec 2026 to 14 Dec 2026" in text
    assert "1 pull request" in text
    assert (
        "- https://github.com/example/acme/pull/7: 3 runs: failed, passed, not read. "
        "Two answers on the same commit; brought up to date after a pass." in text
    )
    assert "Not read: check records, 2 records not wholly read." in text
    assert "3 runs or more for one pull request" in text
    assert "not the project's" in text and "can be wrong" in text
    assert text.count("?") == 1


def test_the_text_asks_for_an_answer_and_orders_no_change():
    checks, over = [_repeated(7, (True,) * 3)], (Over(11, "c", Budget(612, 400, 3, 15)),)
    page = _page(checks=checks, scattered=[Scattered("D1", (3, 4, 5))], budget=[OverBudget(over, 20)])
    texts = _asked(flow(page))
    assert len(texts) == 3
    for text in texts:
        assert "Change nothing" in text
        assert "Consider" not in text  # the page's suggestion would bias the answer
        assert text.count("?") == 1


def test_the_text_holds_what_the_card_folds():
    checks = [_repeated(n, (True,) * 3) for n in range(1, 8)]
    [text] = _asked(flow(_page(checks=checks)))
    assert re.findall(r"pull/(\d)", text) == list("1234567")


def test_the_text_of_the_other_two_rules_names_what_was_found():
    over = (Over(11, "c", Budget(612, 400, 3, 15)),)
    pieces, budget = _asked(flow(_page(scattered=[Scattered("D1", (3, 4))], budget=[OverBudget(over, 20)])))
    acme = "https://github.com/example/acme/pull"
    assert f"- D1 in 2 pull requests: {acme}/3 {acme}/4" in pieces
    assert f"- {acme}/11: 612 lines (400 allowed)" in budget
    assert "1 of the last 20 checked pull requests" in budget
    # That rule looks back past the first day of the cycle.
    assert "Cycle looked at" in pieces and "Cycle looked at" not in budget
    assert "may be older than the cycle First sale, 1 Dec 2026 to 14 Dec 2026" in budget


def test_without_a_forge_the_text_names_the_pull_request_by_its_number():
    project = build.project(read_at=ACME.read_at)
    [text] = _asked(flow(_page(checks=[_repeated(7, (True,) * 3)], project=project)))
    assert "- #7: 3 runs" in text


def test_without_a_forge_there_is_no_link():
    project = build.project(read_at=ACME.read_at)
    assert "<a " not in flow(_page(checks=[_repeated(7, (True,) * 3)], project=project))


def test_what_is_read_is_escaped():
    markup = flow(_page(checks=None, unread=(Unread("<b>", "<i>"),)))
    assert "<b>" not in markup and "<i>" not in markup
    assert "&lt;b&gt;" in markup
    markup = flow(_page(checks=[_repeated(7, (True,) * 3)], unread=(Unread("</pre><b>", "<i>"),)))
    assert "<b>" not in markup and markup.count("</pre>") == 1


def test_each_cell_is_drawn_once_and_every_run_uses_one():
    checks = [_repeated(7, (False, True, None)), _repeated(8, (True, True, True))]
    markup = flow(_page(checks=checks))
    assert re.findall(r'<symbol id="run-(\w+)"', markup) == ["passed", "failed", "unread"]
    assert re.findall(r'<use href="#run-(\w+)" x="(\d+)"/>', markup)[:3] == [
        ("failed", "0"),
        ("passed", "17"),
        ("unread", "34"),
    ]


def test_the_page_carries_no_comment_of_its_style():
    style = render(_page()).split("<style>")[1].split("</style>")[0]
    assert "/*" not in style
    assert ".flow" in style
