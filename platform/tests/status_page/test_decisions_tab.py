"""The Decisions tab as it is written: what it counts, shelves, shows and lists."""

from datetime import date, timedelta

import page_builders as build
import page_showcase as show
from page_html import Element, read

from napkinstack.status_page.decisions_tab import decisions_tab
from napkinstack.status_page.model import Decision, Standing, Unread
from napkinstack.status_page.render import render

URL = f"{show.ACME.url}/blob/{show.ACME.commit}/docs/adr/0001-choice.md"


def _tab(*decisions: Decision, **fields) -> Element:
    return read(decisions_tab(build.page(**{"project": show.ACME, "decisions": decisions, **fields})))


def _texts(found: list[Element]) -> list[str]:
    return [" ".join(one.text.split()) for one in found]


def test_every_standing_has_its_tile_its_pill_and_its_row() -> None:
    tab = _tab(*show.decisions())
    assert _texts(tab.find(cls="in-force")) == ["4 decisions in force, 1 past its check date"]
    assert _texts(tab.find("button", "pill")) == [
        "In force 4", "Check date passed 1", "Proposed 1", "Replaced 1", "Abandoned 1", "State not read 1",
    ]
    (shelf,) = tab.find("ol", "weeks")
    assert _texts(shelf.find(cls="rid")) == [
        "ADR 1", "PDR 2", "PDR 3", "ADR 4", "ADR 5", "ADR 6", "ADR 7",
    ]
    (whole,) = tab.find("details", "all-records")
    assert _texts(whole.find(cls="rid")) == [
        "ADR-0007", "ADR-0006", "ADR-0005", "ADR-0004", "PDR-0003", "PDR-0002", "ADR-0001", "ADR-0008",
    ]
    assert "Replaced by ADR-0007" in whole.text
    assert "1 decision without a date that could be read: in the list below." in tab.text


def test_the_newest_sheet_alone_is_shown_before_the_script() -> None:
    sheets = _tab(*show.decisions()).find("article")
    assert len(sheets) == 7
    assert [one.find(cls="rid")[0].text for one in sheets if "hidden" not in one.attrs] == ["ADR-0007"]


def test_a_sheet_says_the_dates_the_criterion_and_links_the_file() -> None:
    late = build.decision(1, on=date(2026, 12, 1), standing=Standing.LATE, due=date(2026, 12, 11),
                          criterion=("By **2026-12-11**, <b> `x`:", "one"))
    (sheet,) = _tab(late).find("article")
    assert "Decided 1 Dec 2026" in sheet.text and "Was to be checked 11 Dec 2026" in sheet.text
    assert [one.text for one in sheet.find("strong")] == ["2026-12-11"]
    assert "<b> x:" in sheet.text and _texts(sheet.find("li")) == ["one"]
    assert [one.attrs["href"] for one in sheet.find("a")] == [URL]
    assert [one.attrs["width"] for one in sheet.find("rect")] == ["100", "100"]


def test_the_line_between_two_dates_is_filled_up_to_today() -> None:
    today = show.ACME.read_at.date()
    held = build.decision(on=today - timedelta(days=10), due=today + timedelta(days=30))
    assert [one.attrs["width"] for one in _tab(held).find("rect")] == ["100", "25"]
    ahead = build.decision(on=today + timedelta(days=1), due=today + timedelta(days=1))
    assert [one.attrs["width"] for one in _tab(ahead).find("rect")] == ["100", "0"]


def test_what_was_not_read_is_said_and_proposed_never_waits_for_you() -> None:
    tab = _tab(build.decision(1), build.decision(2, checked=date(2026, 12, 5), outcome="met"),
               build.decision(3, standing=Standing.PROPOSED))
    assert "No check date read" in tab.text and "Checked 5 Dec 2026: met" in tab.text
    assert "Proposed for 19 days" in tab.text and "wait" not in tab.text


def test_a_criterion_read_as_missed_is_said_and_worth_a_look() -> None:
    read_on = date(2026, 12, 5)
    for due in (None, date(2027, 1, 31)):
        tab = _tab(build.decision(checked=read_on, outcome="missed", due=due), build.decision(2))
        (worth,) = tab.find(cls="worth")
        assert _texts(worth.find(cls="rid")) == ["ADR-0001"] and "Checked 5 Dec 2026: missed" in worth.text
        assert "Checked 5 Dec 2026: missed." in tab.find("article")[0].text


def test_a_cycle_named_in_place_of_a_date_is_said() -> None:
    assert "To check at the closure of 03-the-window" in _tab(build.decision(cycle="03-the-window")).text


def test_a_state_not_read_is_not_called_decided() -> None:
    (sheet,) = _tab(build.decision(standing=Standing.UNKNOWN)).find("article")
    assert "Dated 1 Dec 2026." in sheet.text and "Decided" not in sheet.text


def test_every_text_of_a_record_is_escaped() -> None:
    bad = "<img src=x>"
    one = build.decision(title=bad, file=f"docs/adr/{bad}.md", id=f"ADR-1{bad}"[:5], criterion=(bad, bad), by=bad,
                         due=date(2026, 12, 30), standing=Standing.HOLDS)
    for decision in (one, build.decision(standing=Standing.REPLACED, by=bad), build.decision(cycle=bad)):
        for project in (build.project(), show.ACME):
            assert _tab(decision, project=project, decisions_unread=(Unread(bad, bad),)).find("img") == []


def test_worth_a_look_holds_the_late_then_the_proposed_else_nothing() -> None:
    (worth,) = _tab(*show.decisions()).find(cls="worth")
    assert _texts(worth.find(cls="rid")) == ["PDR-0002", "PDR-0003"]
    assert _tab(build.decision()).find(cls="worth") == []


def test_a_week_has_its_column_and_a_long_silence_one_for_all() -> None:
    first = date(2026, 11, 30)
    for weeks, columns in ((1, 2), (5, 6), (6, 3), (4000, 3)):
        (shelf,) = _tab(build.decision(1, on=first - timedelta(weeks=weeks)), build.decision(2, on=first)).find("ol")
        assert len(shelf.find("li")) == columns, weeks
    assert "3999 empty weeks" in shelf.text
    (shelf,) = _tab(build.decision(1, on=date(2026, 12, 28)), build.decision(2, on=date(2027, 1, 4))).find("ol")
    assert _texts(shelf.find(cls="week")) == ["Dec", "Jan 2027"]


def test_a_column_is_named_by_its_decision_and_another_year_is_said() -> None:
    def names(*days: date) -> list[str]:
        return _texts(_tab(*(build.decision(no, on=day) for no, day in enumerate(days))).find(cls="week"))

    assert names(date(2026, 9, 4)) == ["Sep"]  # its Monday is the 31st of August
    assert names(date(2025, 9, 4), date(2025, 9, 9)) == ["Sep 2025", ""]


def test_a_busy_week_takes_more_columns_and_is_named_once() -> None:
    (shelf,) = _tab(*(build.decision(no) for no in range(1, 18))).find("ol")
    assert [len(one.find(cls="tile")) for one in shelf.find("li")] == [8, 8, 1]
    assert _texts(shelf.find(cls="week")) == ["Dec", "", ""]


def test_without_a_web_address_the_path_is_said_and_nothing_is_a_link() -> None:
    tab = _tab(build.decision(), project=build.project())
    assert tab.find("a") == [] and tab.text.count("docs/adr/0001-choice.md") == 2


def test_no_record_and_a_folder_not_read_are_not_the_same() -> None:
    assert _tab().text == "No decision is recorded in docs/adr or docs/pdr."
    closed = (Unread("docs/pdr", "Permission denied"),)
    assert _tab(decisions_unread=closed).text == "docs/pdr could not be read: Permission denied."
    assert "docs/pdr could not be read" in _tab(build.decision(), decisions_unread=closed).text


def test_only_undated_decisions_have_no_shelf_and_a_list() -> None:
    tab = _tab(build.decision(on=None))
    assert tab.find(cls="weeks") == [] and tab.find("article") == []
    assert len(tab.find(cls="record-row")) == 1


def test_a_name_no_address_can_hold_is_written_safe() -> None:
    (sheet,) = _tab(build.decision(file='docs/adr/1 "a"<b>.md')).find("article")
    assert " " not in sheet.attrs["id"] and "<" not in sheet.attrs["id"]


def test_the_guide_never_says_all_was_read_when_a_folder_was_not() -> None:
    html = render(build.page(decisions_unread=(Unread("docs/adr", "no right to read"),)))
    assert "docs/adr: no right to read" in html and "Every source was read." not in html


def test_the_words_of_a_check_are_explained() -> None:
    worth = decisions_tab(build.page(project=show.ACME, decisions=show.decisions())).split('class="worth"')[1]
    assert all(f">{word}</span>" in worth for word in ("check date", "reading"))
