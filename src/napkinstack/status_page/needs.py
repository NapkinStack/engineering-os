"""What waits on the person: one card of needs, three in sight, the rest folded.

nstack writes some needs as "D1, a dash, decider: what to do". The needs of one deliverable that
follow each other stand under its key, drawn by the sheet, so a need's own words never change
with its neighbours. Pure: a model in, HTML out.
"""

from __future__ import annotations

import html
from collections.abc import Collection

from .marks import marks
from .model import Need, Page


def need_prefix(text: str, held: Collection[str]) -> tuple[str, str] | None:
    """The deliverable a need is about and the words that say so; None unless the need starts
    exactly so, for a deliverable of the cycle, with something left to say."""
    ident, dash, rest = text.partition(" \u2014 decider: ")
    if not dash or ident not in held or not rest.strip():
        return None
    return ident, ident + dash


def needs_card(page: Page) -> str:
    """One card holds both lists and the opening, so "N more" opens inside the same card."""
    if page.needs is None:
        return ""
    if not page.needs:
        return '<div class="needs-card none"><p>No action needed.</p></div>'
    held = {item.id for item in page.deliverables}
    shown, hidden = page.needs[:3], page.needs[3:]
    lines = ['<div class="needs-card">', _list(shown, held)]
    if hidden:
        lines += [
            f'<details class="more-needs">\n<summary>{len(hidden)} more</summary>',
            _list(hidden, held),
            "</details>",
        ]
    lines.append("</div>")
    return "\n".join(lines)


def _list(needs: tuple[Need, ...], held: set[str]) -> str:
    items, last = [], None
    for need in needs:
        found = need_prefix(need.text, held)
        ident, prefix = found if found else (None, "")
        attributes = ""
        if ident is not None:
            key = "" if ident == last else f' data-key="{html.escape(ident)}"'
            attributes = f' class="of"{key}'
        items.append(f"<li{attributes}>{_words(need.text, prefix)}</li>")
        last = ident
    return '<ul class="needs">\n' + "\n".join(items) + "\n</ul>"


def _words(text: str, prefix: str) -> str:
    """A need of 200 characters or less reads as one line; a longer one is a `details` whose
    `summary` holds the whole text once, clamped to two lines while closed. The count is made
    on the text nstack gave."""
    said = marks(html.escape(text[len(prefix) :]))
    if prefix:
        said = f'<span class="sr">{html.escape(prefix)}</span>{said}'
    if len(text) <= 200:
        return said
    return f'<details class="need">\n<summary>{said}</summary>\n</details>'
