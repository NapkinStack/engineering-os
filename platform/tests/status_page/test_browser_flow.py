"""The cells of the runs as they are painted, in a real browser."""

from datetime import date, datetime
from typing import Any

import page_builders as build
import pytest

from napkinstack.status_page.model import Flow, Page, Repeated, Verdict
from napkinstack.status_page.render import render

ANSWERS = (True, False, None)


def _page(runs: tuple[Repeated, ...]) -> Page:
    seen = Flow(
        "Now", date(2026, 12, 1), date(2026, 12, 14), True, (Verdict("repeated-checks", 3, runs, ()),)
    )
    acme = build.project(commit="abc", read_at=datetime(2026, 12, 10, 9, 0))
    return build.page(project=acme, flow=seen)


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    runs = tuple(Repeated(number, (answer,) * 3, ()) for number, answer in enumerate(ANSWERS, 1))
    file = tmp_path_factory.mktemp("flow") / "page.html"
    file.write_text(render(_page(runs)), encoding="utf-8")
    return file.as_uri()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_three_answers_are_painted_differently(opened: Any, scheme: str) -> None:
    tab = opened("#history", color_scheme=scheme, reduced_motion="reduce")
    painted = [tab.locator(".runs").nth(at).screenshot() for at in range(len(ANSWERS))]
    assert len(set(painted)) == len(ANSWERS)


def test_many_runs_stay_inside_their_card(opened: Any, tmp_path: Any) -> None:
    runs = (Repeated(1, (True, False) * 15, ()),)
    file = tmp_path / "many.html"
    file.write_text(render(_page(runs)), encoding="utf-8")
    tab = opened("#history", page=file.as_uri(), viewport={"width": 390, "height": 800})
    assert tab.evaluate("document.documentElement.scrollWidth") <= 390
