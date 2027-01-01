"""What a figure or a word means, written once: the Guide prints it, the tooltip says it.

Pure. A word or a figure is a `span.term`, plain text whose meaning the Guide holds; the
script makes it a button and gives it its tooltip.
"""

from __future__ import annotations

from html import escape

from .model import State

# The words of the guide, one ordered dict: the word and its definition.
GUIDE_WORDS = {
    "cycle": "A bounded stretch of work with a list of deliverables. Its end date is a limit, not a target.",
    "deliverable": (
        "One result promised for the cycle, numbered D and a number, with the criteria that prove it."
    ),
    "lot": "Deliverables of one module, made and checked together in one pull request.",
    "PR": "Pull request: a proposed change, open for checks and approval before it joins the product.",
    "main": "The reference version of the product, where every approved change is merged.",
    "test sheet": ("The trials a change must pass when the project asks for them, written before the code."),
    "verifier": "Someone who did not write the change and who runs its test sheet.",
    "attest": "A run of every check on one exact version of a change, recorded as proof.",
    "ADR": "Architecture decision record: one technical choice written down, with its reasons.",
    "PDR": "Product decision record: one choice about what the product does, written down with its reasons.",
    "check date": "When a decision's file says to look back and see whether it was right.",
    "reading": "A dated line in a decision's file: whether what it was to achieve was met.",
    "session": "One conversation with an agent, named in its commits and its holds.",
    "holder": "Who has taken the work, so that nobody else does it at the same time.",
}

# The five main states: each has a sentence of what makes it true and one of who acts next.
LIFE = (
    (State.FREE, "Nobody holds it.", "Someone can take it once the plan says it is ready."),
    (
        State.PROGRESS,
        "Someone holds it, and no pull request is ready for review yet.",
        "Its holder works on it.",
    ),
    (State.REVIEW, "A pull request is ready for review.", "A reviewer checks it before it is merged."),
    (
        State.DONE,
        "Its change is merged and recorded as delivered.",
        "The decider accepts it, or says what is missing.",
    ),
    (State.ACCEPTED, "The cycle's file records that it was accepted.", "Nobody: it is finished."),
)
STATE_MEANINGS: dict[str, str] = {state: true for state, true, _ in LIFE}

# Where each figure of the overview comes from, as `render` computes it.
FIGURE_SOURCES = {
    "delivered": (
        "Delivered counts the deliverables the cycle's file marks accepted and those nstack records "
        "as delivered. The total leaves out the deferred and dropped ones."
    ),
    "versions": (
        "The project's version is the one its .copier-answers.yml records; this machine's is the nstack "
        "that wrote this page. What each one changed comes from nstack's own CHANGELOG."
    ),
    "needs": "The number waiting on you counts each thing nstack's plan lists as waiting for a person.",
}

_MEANINGS: dict[str, str] = {**GUIDE_WORDS, **STATE_MEANINGS}


def term(word: str, shown: str) -> str:
    """`shown`, marked with what `word` means: a word of the Guide or a state."""
    return f'<span class="term" data-tip="{escape(_MEANINGS[word])}">{shown}</span>'


def figure(name: str, shown: str) -> str:
    """`shown`, described by the source of the figure `name`, printed in the Guide."""
    return f'<span class="term" data-figure aria-describedby="figure-{name}">{shown}</span>'
