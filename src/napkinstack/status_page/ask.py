"""The text a signal offers, to copy to one's agent: what was found, its rule, and one question.

Pure. It never says what to do: a rule can be wrong, and the person who decides answers.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from .dates import day_label
from .model import Flow, Project, Verdict


def address(project: Project, number: int) -> str:
    """A pull request's address, or its number alone when the project has no web address."""
    if not (project.url or "").startswith(("https://", "http://")):
        return f"#{number}"
    return f"{project.url}/pull/{number}"


_ICON = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="{}"/></svg>'
_SHEETS = _ICON.format("M7.5 5.5h4a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2zM3.5 10.5a1 1 0 0 1-1-1v-5a2 2 0 0 1 2-2h5a1 1 0 0 1 1 1")
_CHECK = _ICON.format("M3.5 8.5l3 3 6-7")
# Each face holds what it says before and after: the button keeps one width.
_BUTTON = (
    '<button type="button" class="copy">'
    f'<span class="face"><span>{_SHEETS}</span><span class="after">{_CHECK}</span></span>'
    '<span class="face"><span>Copy for my agent</span><span class="after" aria-hidden="true">Copied</span></span>'
    "</button>"
)


def ask(
    seen: Flow,
    verdict: Verdict,
    rule: str,
    fact: str,
    lines: Sequence[str],
    question: str,
    *,
    older: bool = False,
) -> str:
    """The button, and its text to read before it is copied; `older`, when the rule looks back past
    the first day of the cycle."""
    cycle = f"{seen.name}, {day_label(seen.first)} to {day_label(seen.last)}{', in progress' if seen.live else ''}"
    where = f"Some of these may be older than the cycle {cycle}." if older else f"Cycle looked at: {cycle}."
    text = _text(where, verdict, rule, fact, lines, question)
    return (
        '<div class="ask"><p class="hand">Not sure? Copy this text for your agent. '
        f"It checks, answers, and changes nothing.</p>{_BUTTON}"
        '<span class="copied" role="status"></span>'
        f'<details><summary>See the text</summary><pre tabindex="0">{escape(text)}</pre></details></div>'
    )


def _text(where: str, verdict: Verdict, rule: str, fact: str, lines: Sequence[str], question: str) -> str:
    unread = [f"Not read: {item.what}, {item.reason}." for item in verdict.unread]
    return "\n".join(
        [
            "The project's dashboard (nstack dashboard) found work that may have been done twice. "
            "Check whether it is true, then tell me. Change nothing before I answer.",
            "",
            where,
            f"Found: {fact}.",
            *(f"- {line}" for line in lines),
            *unread,
            "",
            f"Rule: {rule}. The number is the dashboard's, not the project's, and the rule can be wrong.",
            "",
            f"Question: {question}",
            "",
            "Read each pull request first. Answer in a few lines: what happened, whether it was waste or "
            "justified, and at most one change you would propose.",
        ]
    )
