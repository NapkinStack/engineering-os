"""The last section of the History tab: what the rules of `advice.py` say was paid for twice.

Pure: a model in, HTML out. Every text read is escaped.
A fact, its rule, its links, one suggestion, and a text to copy to one's agent.
No name, no score, and what was not read is said.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from html import escape

from .ask import address, ask
from .dates import day_label, plural
from .model import Budget, Cause, Flow, Over, OverBudget, Page, Project, Repeated, Scattered, Verdict
from .plan_tab import forge_link

_SHOWN = 5  # the rest is folded
_CELL = 14  # one run
_STEP = _CELL + 3

_SAID = {
    Cause.UNSTABLE: "two answers on the same commit",
    Cause.SAME_ANSWER: "the same answer on the same commit",
    Cause.UPDATE_ONLY: "brought up to date after a pass",
    Cause.UPDATE_AFTER_RED: "brought up to date after a failure",
    Cause.NEW_AFTER_RED: "new work after a failure",
    Cause.NEW_AFTER_GREEN: "new work after a pass",
    Cause.NOT_KNOWN: "cause not known",
}
# No suggestion for a cause not known. The order settles a tie.
_CONSIDER = {
    Cause.UNSTABLE: "looking for a test that answers differently on the same commit.",
    Cause.UPDATE_ONLY: "running the checks once, when the turn to merge comes.",
    Cause.NEW_AFTER_GREEN: "finishing the work before running every check.",
    Cause.NEW_AFTER_RED: "running alone the part that failed before running every check again.",
    Cause.UPDATE_AFTER_RED: "reading the failure before bringing the change up to date.",
    Cause.SAME_ANSWER: "keeping the first answer: nothing had changed.",
}
_ANSWERS = {True: "passed", False: "failed", None: "unread"}
_WORDS = {"unread": "not read"}
# Each answer's cell, drawn once in the page and used by every run. The classes stand on the
# shapes: a rule that names what holds them does not reach a used copy.
_CELLS = "".join(
    f'<symbol id="run-{name}"><rect class="run-cell {name}" x="0.5" y="0.5" width="13" height="13" rx="3"/>'
    f"{drawing}</symbol>"
    for name, drawing in (
        ("passed", '<path class="run-mark" d="M3.5 7.5l2.5 2.5 4.5-5.5"/>'),
        ("failed", '<path class="run-mark failed" d="M4 4l6 6M10 4l-6 6"/>'),
        ("unread", ""),
    )
)


def flow(page: Page) -> str:
    """The section; nothing when the project has no cycle, open or ended."""
    seen = page.flow
    if seen is None:
        return ""
    dates = f"{day_label(seen.first, year=False)} to {day_label(seen.last, year=False)}"
    live = ", in progress" if seen.live else ""
    cards = "".join(_CARDS[verdict.rule](page.project, seen, verdict) for verdict in seen.verdicts)
    return (
        '<section id="flow" aria-labelledby="flow-title">'
        '<h3 id="flow-title">What may have been done twice</h3>'
        f"<p>{escape(seen.name)}, {dates}{live}. Three rules look for it. A rule can be wrong: "
        "open the links before you change anything.</p>"
        f'<svg class="run-cells" aria-hidden="true" width="0" height="0">{_CELLS}</svg>'
        f'<div class="flow">{cards}</div></section>'
    )


def _card(title: str, rule: str, verdict: Verdict, found: str, consider: str | None, asked: str) -> str:
    """One rule: its title, what it found, one suggestion, the text to copy, then the rule itself."""
    if not verdict.findings:
        said = "Nothing found in what was read." if verdict.unread else "Nothing found."
        found = "" if verdict.findings is None else f"<p>{said}</p>"
    advice = f'<p class="consider">Consider {consider}</p>' if consider else ""
    unread = "".join(
        f'<p class="unread">Not read: {escape(item.what)}, {escape(item.reason)}.</p>'
        for item in verdict.unread
    )
    return (
        f"<article><h4>{title}</h4>{found}{advice}{unread}{asked}"
        f"<p class=\"rule\">Rule: {rule}. The number is this page's, not the project's.</p></article>"
    )


def _found(fact: str, rows: Sequence[str], legend: str = "") -> str:
    """The figure, the legend of its drawings, then its rows, folded past the first ones."""

    def items(some: Sequence[str]) -> str:
        return f"<ul>{''.join(f'<li>{row}</li>' for row in some)}</ul>"

    folded = rows[_SHOWN:]
    more = f"<details><summary>{len(folded)} more</summary>{items(folded)}</details>" if folded else ""
    return f'<p class="fact">{fact}</p>{legend}{items(rows[:_SHOWN])}{more}'


def _pull(project: Project, number: int) -> str:
    return forge_link(project, f"pull/{number}", f"#{number}")


def _checks(project: Project, seen: Flow, verdict: Verdict) -> str:
    found = [item for item in verdict.findings or () if isinstance(item, Repeated)]
    found.sort(key=lambda item: (-len(item.answers), item.pull))
    causes = Counter(repeat.cause for item in found for repeat in item.repeats)
    most = max(_CONSIDER, key=lambda cause: causes[cause])  # the first of the equal ones
    rule = f"{verdict.threshold} runs or more for one pull request, or two answers on the same commit"
    fact = plural(len(found), "pull request")
    lines = []
    for item in found:
        said, why = _in_words(item)
        lines.append(f"{address(project, item.pull)}: {said}.{f' {why}.' if why else ''}")
    return _card(
        "Checks run again",
        rule,
        verdict,
        _found(fact, [_runs(project, item) for item in found], _legend(found)),
        _CONSIDER[most] if causes[most] else None,
        ask(seen, verdict, rule, fact, lines, "were these runs needed, or was the same check paid for twice?")
        if found
        else "",
    )


def _in_words(item: Repeated) -> tuple[str, str]:
    """Each run's answer, then the cause of each repeat."""
    answers = [_ANSWERS[answer] for answer in item.answers]
    said = ", ".join(_WORDS.get(answer, answer) for answer in answers)
    counted = Counter(repeat.cause for repeat in item.repeats)
    causes = "; ".join(_SAID[cause] + (f" ({n})" if n > 1 else "") for cause, n in counted.items())
    return f"{plural(len(answers), 'run')}: {said}", f"{causes[:1].upper()}{causes[1:]}"


def _legend(found: Sequence[Repeated]) -> str:
    """What each cell drawn below means, on one line."""
    seen = {_ANSWERS[answer] for item in found for answer in item.answers}
    keys = "".join(
        f'<span><svg width="{_CELL}" height="{_CELL}" aria-hidden="true"><use href="#run-{answer}"/></svg>'
        f"{_WORDS.get(answer, answer)}</span>"
        for answer in _ANSWERS.values()
        if answer in seen
    )
    return f'<p class="run-legend">{keys}</p>'


def _runs(project: Project, item: Repeated) -> str:
    """The link, one drawn cell per run, then the same in words with the cause of each repeat."""
    answers = [_ANSWERS[answer] for answer in item.answers]
    said, causes = _in_words(item)
    width = len(answers) * _STEP - 3
    cells = "".join(f'<use href="#run-{answer}" x="{at * _STEP}"/>' for at, answer in enumerate(answers))
    return (
        f"{_pull(project, item.pull)} "
        f'<svg class="runs" width="{width}" height="{_CELL}" viewBox="0 0 {width} {_CELL}" '
        f'aria-hidden="true">{cells}</svg>'
        f'<span class="sr">{said}</span>'
        f'<span class="why">{causes}</span>'
    )


def _scattered(project: Project, seen: Flow, verdict: Verdict) -> str:
    found = [item for item in verdict.findings or () if isinstance(item, Scattered)]
    found.sort(key=lambda item: -len(item.pulls))  # already by id
    rows = [
        f"<strong>{escape(item.deliverable)}</strong> in {len(item.pulls)} pull requests"
        f'<span class="why">{" ".join(_pull(project, number) for number in item.pulls)}</span>'
        for item in found
    ]
    rule = f"one deliverable in {verdict.threshold} merged pull requests or more"
    fact = plural(len(found), "deliverable")
    lines = [
        f"{item.deliverable} in {len(item.pulls)} pull requests: "
        + " ".join(address(project, number) for number in item.pulls)
        for item in found
    ]
    question = "did these pieces have to be apart, or was it one piece of work sent several times?"
    return _card(
        "Deliverables in many pieces",
        rule,
        verdict,
        _found(fact, rows),
        "smaller deliverables in the next plan, or sending the pieces together." if found else None,
        ask(seen, verdict, rule, fact, lines, question) if found else "",
    )


def _budget(project: Project, seen: Flow, verdict: Verdict) -> str:
    rule = (
        f"{verdict.threshold} or more of the last 20 checked pull requests over the budget of their day"
    )
    said, consider, asked = "", None, ""
    for item in verdict.findings or ():
        if isinstance(item, OverBudget):
            fact = f"{len(item.over)} of the last {item.checked} checked pull requests"
            said = _found(fact, [_over(project, over) for over in item.over])
            lines = [f"{address(project, over.pull)}: {_excess(over.budget)}" for over in item.over]
            question = "were these changes too large, or does the budget no longer fit the work?"
            asked = ask(seen, verdict, rule, f"{fact} over their budget", lines, question, older=True)
            consider = "smaller changes, or a budget that fits the work."
    return _card(
        "Changes over the review budget",
        rule,
        verdict,
        said,
        consider,
        asked,
    )


def _over(project: Project, item: Over) -> str:
    return f'{_pull(project, item.pull)}<span class="why">{_excess(item.budget)}</span>'


def _excess(budget: Budget) -> str:
    """What is over, and what was allowed."""
    said = []
    if budget.lines > budget.max_lines:
        said.append(f"{budget.lines} lines ({budget.max_lines} allowed)")
    if budget.files > budget.max_files:
        said.append(f"{budget.files} files ({budget.max_files} allowed)")
    return ", ".join(said)


_CARDS = {
    "repeated-checks": _checks,
    "scattered-deliverable": _scattered,
    "budget-out-of-step": _budget,
}
