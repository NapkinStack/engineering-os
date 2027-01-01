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
        '<div class="ask"><button type="button" class="copy">Copy for my agent</button>'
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
