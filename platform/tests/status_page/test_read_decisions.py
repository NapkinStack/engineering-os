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
])
def test_the_state_is_the_file_s_word_and_another_word_is_not_guessed(tmp_path, status, standing, by) -> None:
    found = _one(tmp_path, status=status)
    assert (found.standing, found.by) == (standing, by)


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
