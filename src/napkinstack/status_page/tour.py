"""The guided tour: its button in the header and its card, one step per tab.

Pure. The words stand here; the script shows one step at a time and rings what
`data-ring` names in that step's tab, or the tab's heading when the tab holds none.
"""

from __future__ import annotations

# One step per tab: what it rings, what it says. Each sentence stays true on an
# empty tab and on one whose sources were not read.
_STEPS = {
    "overview": (
        ".headline",
        "This tab is about what waits on you and, when a cycle is open, how far it has come. "
        "Start with the large line at the top.",
    ),
    "plan": (
        ".row-item",
        "Here the deliverables stand in order, with what each one waits for. "
        "When there are rows, open one to read what is recorded about it.",
    ),
    "who": (
        ".lane-who",
        "This tab is about who works on what and what was delivered. It is a record, not a ranking. "
        "When names are listed, read along one to follow their work.",
    ),
    "history": (
        ".shelf-frame",
        "This tab shows how past cycles went. When piles of sheets are shown, "
        "choose one to read its dates and counts.",
    ),
    "decisions": (
        ".weeks-frame",
        "This tab shows what was decided and whether it still holds. "
        "When decisions stand on the shelf, choose one to read it.",
    ),
    "versions": (
        ".pair",
        "This tab shows which nstack this project and this machine use, and what each version changed. "
        "When the two differ, it says what to do.",
    ),
    "guide": (
        "#the-road > h3",
        "This tab shows how a team works with nstack, step by step, then its commands and its words. "
        "Look here when one is unclear, or when part of the project was not read.",
    ),
}

# A question mark in a circle; the script shows the button.
TOUR_BUTTON = (
    '<button type="button" class="tour-button" aria-label="Take the tour" hidden>'
    '<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" aria-hidden="true">'
    '<circle cx="8" cy="8" r="6.5"/><path d="M6 6.2a2 2 0 1 1 2.6 1.9q-.6.2-.6 1v.3"/>'
    '<path d="M8 11.6v.1"/></svg></button>'
)


def tour_card(labels: dict[str, str]) -> str:
    """The card, hidden until the script opens it; `labels` are the tabs' names, in order."""
    steps = "\n".join(
        _step(at, len(labels), ident, label) for at, (ident, label) in enumerate(labels.items(), 1)
    )
    return "\n".join(
        [
            '<div class="tour" role="dialog" tabindex="-1" hidden>',
            steps,
            '<div class="tour-actions">',
            '<button type="button" class="tour-close">Close</button>',
            '<button type="button" class="tour-back">Back</button>',
            '<button type="button" class="tour-next" data-next="Next" data-last="Done">Next</button>',
            "</div>",
            "</div>",
        ]
    )


def _step(at: int, total: int, ident: str, label: str) -> str:
    ring, text = _STEPS[ident]
    return "\n".join(
        [
            f'<div class="tour-step" data-tab="{ident}" data-ring="{ring}" hidden>',
            f'<p class="tour-count" id="tour-count-{ident}">{at} of {total}</p>',
            f'<h2 id="tour-title-{ident}">{label}</h2>',
            f'<p id="tour-text-{ident}">{text}</p>',
            "</div>",
        ]
    )
