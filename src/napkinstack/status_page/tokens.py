"""The tokens under "Who did what": how many sessions were found, then one row per model; and the
line of Overview that leads there.

Pure. Each column has its own scale; no total, no money, and no session is named.
"""

from __future__ import annotations

from html import escape

from .dates import day_label
from .hints import term
from .model import Ledger, Page, Tokens

_KINDS = (
    ("Input", "input"),
    ("Output", "output"),
    ("Cache read", "cache_read"),
    ("Cache written", "cache_written"),
)


def shown(page: Page) -> Ledger | None:
    """What the block shows, or nothing: the counts come from one tool's files, which a project
    need not have, and what nobody can find is not a gap to show."""
    ledger = page.ledger
    return ledger if ledger and (ledger.tokens or ledger.unreadable) else None


def tokens(page: Page) -> str:
    """The whole block, or nothing."""
    ledger = shown(page)
    if ledger is None:
        return ""
    unread = "".join(
        f'<p class="unread">Not read: {escape(item.what)}, {escape(item.reason)}.</p>' for item in ledger.unread
    )
    table = _table(ledger.tokens) if ledger.tokens else ""
    return f'<div class="tokens" id="tokens"><h3>Tokens</h3><p>{_coverage(ledger)}</p>{unread}{table}</div>'


def tokens_line(page: Page) -> str:
    """What was found, in one line that leads to the table, or nothing."""
    ledger = shown(page)
    if ledger is None:
        return ""
    said = "not read"
    if ledger.tokens:
        read = ledger.found - ledger.unreadable
        part = "" if read == ledger.wanted else f"{read} of "
        said = f"{_many(len(ledger.tokens), 'model')}, {part}{_many(ledger.wanted, 'session')}"
    of = "" if ledger.live else f" of the last cycle, {escape(ledger.name)}"
    return f'<p class="tokens-line"><a href="#tokens">Tokens{of}: {said}</a></p>'


def _many(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def _coverage(ledger: Ledger) -> str:
    dates = f"{day_label(ledger.first, year=False)} to {day_label(ledger.last, year=False)}"
    when, sources = (", in progress", "commits and holds") if ledger.live else ("", "commits")
    lost = f" {ledger.unreadable} of them could not be read." if ledger.unreadable else ""
    sessions = f"{ledger.wanted} {term('session', 'session' if ledger.wanted == 1 else 'sessions')}"
    return (
        f"{escape(ledger.name)}, {dates}{when}. Its {sources} name {sessions}; "
        f"Claude Code's files on this machine hold {ledger.found} of them.{lost}"
    )


def _table(rows: tuple[Tokens, ...]) -> str:
    most = {field: max(getattr(row, field) for row in rows) for _, field in _KINDS}
    heads = "".join(f'<th scope="col">{head}</th>' for head in ("Model", *(name for name, _ in _KINDS)))
    body = ""
    for row in rows:
        cells = "".join(_cell(getattr(row, field), most[field]) for _, field in _KINDS)
        body += f'<tr><th scope="row">{escape(row.model)}</th>{cells}</tr>'
    return (
        '<p class="note">Each session is counted whole, any other work it did included. '
        "The cache holds what a model keeps of a session, to read it again. "
        "Bars compare models within one column, never two columns.</p>"
        '<div class="scroll" role="region" aria-label="Tokens by model" tabindex="0">'
        f"<table><thead><tr>{heads}</tr></thead><tbody>{body}</tbody></table></div>"
    )


def _cell(count: int, most: int) -> str:
    share = round(100 * count / most, 2) if most else 0
    return (
        f'<td><span class="figure">{count:,}</span><svg class="token-bar" aria-hidden="true" width="100%" height="6">'
        f'<rect width="{share:g}%" height="6"/></svg></td>'
    )
