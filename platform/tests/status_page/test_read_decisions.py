"""The decision records as the page reads them: with C10's own rules, and what is not read said."""

import os
from datetime import date
from pathlib import Path

import pytest

from napkinstack.status_page.model import Decision, Standing
from napkinstack.status_page.sources.decisions import read_decisions

TODAY = date(2026, 12, 20)


def _write(root: Path, name: str = "adr/0001-adopt-x.md", status: str = "Accepted", day: str = "2026-10-01",
           criterion: str = "", title: str = "# ADR-0001 — Adopt X") -> None:
    file = root / "docs" / name
    file.parent.mkdir(parents=True, exist_ok=True)
    section = f"\n## Success criterion\n\n{criterion}\n" if criterion else ""
    file.write_text(f"{title}\n\n- **Status**: {status}\n- **Date**: {day}\n\n## Context\n\nA word.\n{section}",
                    encoding="utf-8")


def _one(root: Path, **written: str) -> Decision:
    _write(root, **written)
    ((found,), unread) = read_decisions(root, TODAY)
    assert unread == ()
    return found


def test_a_record_gives_its_name_its_title_its_state_and_its_day(tmp_path: Path) -> None:
    found = _one(tmp_path, status="Accepted (2026-10-01, by the decider); clarified")
    assert (found.id, found.title, found.file) == ("ADR-0001", "Adopt X", "docs/adr/0001-adopt-x.md")
    assert (found.standing, found.on, found.due, found.criterion) == (Standing.HOLDS, date(2026, 10, 1), None, ())


@pytest.mark.parametrize(("status", "standing", "by"), [
    ("Proposed (2026-10-01)", Standing.PROPOSED, None),
    ("Superseded by ADR-0004", Standing.REPLACED, "ADR-0004"),
    ("superseded by [PDR-0004](../pdr/0004-y.md), 2026-11-01", Standing.REPLACED, "PDR-0004"),
    ("Superseded", Standing.REPLACED, None),
    ("Abandoned", Standing.ABANDONED, None),
    ("Accept\u00e9", Standing.UNKNOWN, None),
    ("Superseded in part by ADR-0004", Standing.UNKNOWN, None),
])
def test_the_state_is_the_file_s_word_and_another_word_is_not_guessed(tmp_path, status, standing, by) -> None:
    found = _one(tmp_path, status=status)
    assert (found.standing, found.by) == (standing, by)


def test_the_status_is_read_above_the_sections_alone(tmp_path: Path) -> None:
    found = _one(tmp_path, status="Superseded", criterion="- **Status**: superseded by ADR-0009")
    assert found.by is None


@pytest.mark.parametrize(("name", "ident", "title"), [
    ("ADR-0001-adopt-x.md", "ADR-0001", "adopt x"),
    ("adr_12.md", "ADR-12", "adr_12"),
    ("2026-10-01-adopt.md", "ADR", "2026 10 01 adopt"),
])
def test_a_number_is_read_where_files_hold_one_and_a_day_is_none(tmp_path, name, ident, title) -> None:
    found = _one(tmp_path, name=f"adr/{name}", title="# ADR-0001")  # a heading with no title of its own
    assert (found.id, found.title) == (ident, title)


@pytest.mark.parametrize("before", ["\ufeff", "---\n# by a tool\nid: 1\n---\n", "<!--\n# How to fill\n-->\n"])
def test_the_title_is_the_first_heading_past_what_stands_before(tmp_path, before) -> None:
    assert _one(tmp_path, title=f"{before}# ADR 1: Adopt [X](x.md)").title == "Adopt X"


def test_a_passed_check_date_with_nothing_written_is_late_and_a_later_one_is_not(tmp_path: Path) -> None:
    found = _one(tmp_path, criterion="Before it, a word.\n\nBy **2026-12-01**, [half](x.md) of `them`\nuse it.")
    assert (found.standing, found.due) == (Standing.LATE, date(2026, 12, 1))
    assert found.criterion == ("By **2026-12-01**, half of `them` use it.",)
    found = _one(tmp_path, criterion="- one\n- By **2026-12-20**, two\n- three")
    assert (found.standing, found.due, found.criterion) == (Standing.HOLDS, TODAY, ("By **2026-12-20**, two",))


def test_a_sentence_that_announces_a_list_keeps_it(tmp_path: Path) -> None:
    found = _one(tmp_path, criterion="By **2027-01-31**:\n\n1. one\n   and a half\n2. two\n\nAnother word.")
    assert found.criterion == ("By **2027-01-31**:", "one and a half", "two")


def test_a_reading_answers_its_date_and_the_next_one_is_waited_for(tmp_path: Path) -> None:
    said = "By **2026-11-01** one, by **2027-02-01** all.\n\nRead at 03-x's closure, 2026-11-02: met\n"
    found = _one(tmp_path, criterion=said)
    assert (found.standing, found.due, found.checked) == (Standing.HOLDS, date(2027, 2, 1), date(2026, 11, 2))
    found = _one(tmp_path, criterion=said.replace(", by **2027-02-01** all", ""))
    assert (found.standing, found.due, found.checked) == (Standing.HOLDS, None, date(2026, 11, 2))
    assert found.criterion == ("By **2026-11-01** one.",)


def test_the_last_reading_counts_and_its_day_answers_a_date_of_that_day(tmp_path: Path) -> None:
    found = _one(tmp_path, criterion="By **2026-11-02**.\n\nRead at 04-y's closure, 2026-11-02: Missed\n"
                                     "Read at 03-x's closure, 2026-10-20: met\n")
    assert (found.due, found.checked, found.outcome) == (None, date(2026, 11, 2), "missed")


def test_of_two_dates_not_read_the_first_is_due(tmp_path: Path) -> None:
    found = _one(tmp_path, criterion="By **2027-02-01** all, by **2026-12-01** one.")
    assert (found.standing, found.due) == (Standing.LATE, date(2026, 12, 1))


def test_a_criterion_that_names_a_cycle_says_which(tmp_path: Path) -> None:
    assert _one(tmp_path, criterion="Read at cycle 03's closure.").cycle == "cycle 3"
    cycle = tmp_path / "docs/project/cycles/03-the-window.md"
    cycle.parent.mkdir(parents=True)
    cycle.write_text("", encoding="utf-8")
    for said in ("Read at cycle 3's closure.", "At `03-the-window`'s closure."):
        found = _one(tmp_path, criterion=said)
        assert (found.cycle, found.standing) == ("03-the-window", Standing.HOLDS)
    assert _one(tmp_path, criterion="By **2027-01-31**, in cycle 3.").cycle is None


def test_a_table_is_not_quoted_and_an_item_keeps_only_its_own_list(tmp_path: Path) -> None:
    assert _one(tmp_path, criterion="| What | By |\n|---|---|\n| half | **2027-01-31** |").criterion == ()
    found = _one(tmp_path, criterion="- By **2027-01-31**:\n  - one\n  - two\n- another")
    assert found.criterion == ("By **2027-01-31**:", "one", "two")


def test_what_c10_leaves_out_is_no_check_date(tmp_path: Path) -> None:
    found = _one(tmp_path, criterion="Plain 2026-12-01. <!-- **2026-12-01** -->\n\n"
                                     "What we do if it is not: on **2026-12-02**, remove it.")
    assert (found.standing, found.due) == (Standing.HOLDS, None)


def test_only_an_accepted_decision_is_late(tmp_path: Path) -> None:
    assert _one(tmp_path, status="Proposed", criterion="By **2026-12-01**.").standing is Standing.PROPOSED


def test_the_index_and_the_drafts_are_no_records_and_a_file_without_a_number_is_one(tmp_path: Path) -> None:
    for name in ("adr/README.md", "adr/_draft.md", "pdr/0002-y.md", "adr/0010-z.md", "adr/old/0001-no.md"):
        _write(tmp_path, name, title="# A title")
    _write(tmp_path, "pdr/our-way.md", title="no heading", day="soon")
    found, _ = read_decisions(tmp_path, TODAY)
    assert [(one.id, one.title, one.on) for one in found] == [
        ("PDR-0002", "A title", date(2026, 10, 1)),
        ("PDR", "our way", None),
        ("ADR-0010", "A title", date(2026, 10, 1)),
    ]


def test_a_project_without_records_has_none(tmp_path: Path) -> None:
    assert read_decisions(tmp_path, TODAY) == ((), ())


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads everything")
@pytest.mark.parametrize(("closed", "mode", "said"), [
    ("docs", 0, ["docs/pdr", "docs/adr"]), ("docs/adr", 0o444, ["docs/adr"]), ("docs/adr", 0o111, ["docs/adr"]),
])
def test_a_folder_half_closed_is_said_too(tmp_path: Path, closed: str, mode: int, said: list[str]) -> None:
    _write(tmp_path)
    (tmp_path / closed).chmod(mode)
    try:
        found, unread = read_decisions(tmp_path, TODAY)
    finally:
        (tmp_path / closed).chmod(0o755)
    assert found == () and [one.what for one in unread] == said


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads everything")
def test_what_cannot_be_opened_is_said(tmp_path: Path) -> None:
    _write(tmp_path)
    _write(tmp_path, "pdr/0002-y.md")
    file, folder = tmp_path / "docs/adr/0001-adopt-x.md", tmp_path / "docs/pdr"
    file.chmod(0)
    folder.chmod(0)
    try:
        (found,), (unread,) = read_decisions(tmp_path, TODAY)
    finally:
        folder.chmod(0o755)
    assert (found.id, found.title, found.standing, found.on) == ("ADR-0001", "adopt x", Standing.UNKNOWN, None)
    assert (unread.what, unread.reason) == ("docs/pdr", "Permission denied")
