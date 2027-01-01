"""The Versions tab: which nstack is used here, and what each version changed.

Pure: a model in, HTML out. The newest versions are written in the page; the rest is one link away,
since the whole CHANGELOG would double the page.
"""

from __future__ import annotations

import re
from html import escape

from napkinstack.provenance import PUBLISHED, install

from .dates import day_label, plural
from .hints import figure
from .marks import marks
from .model import Page, Release, Versions

SHOWN = 6
_PUBLIC = "https://github.com/NapkinStack/napkinstack/blob/main/CHANGELOG.md"
_FENCE = re.compile(r"^```\w*\n(.*?)^```$", re.M | re.S)
_LINK = re.compile(r"\[([^\]]+)\]\([^)\s]*\)")
# A paragraph or an item of a list, whatever its depth, begins.
_BLOCK = re.compile(r"\n\s*\n|\n(?=[ \t]*- )")


def versions_tab(page: Page) -> str:
    """The two versions and what to do about them, then what each version changed."""
    here = page.versions
    if here is None:
        return "<p>The versions could not be read.</p>"
    return f"{_pair(here)}<h3>What changed</h3>{_notes(here)}"


def _key(name: str | None) -> tuple[int, ...] | None:
    """A published version as numbers, to compare; none for anything else."""
    return tuple(map(int, name[1:].split("."))) if name and PUBLISHED.fullmatch(name) else None


def _pair(here: Versions) -> str:
    ours, engine = _key(here.project), _key(here.engine)
    alike = "same" if ours == engine and ours else "apart"
    said, then = _verdict(here)
    source = "" if here.published else " This machine runs nstack from its sources, not from a published version."
    return (
        f'<div class="pair {alike}"><p><span>This project</span><strong>{escape(here.project or "not read")}</strong></p>'
        '<svg viewBox="0 0 96 24" aria-hidden="true"><path d="M4 13C24 9 62 16 92 11"/></svg>'
        f"<p><span>This machine</span><strong>{escape(here.engine)}</strong></p>"
        f'<p class="verdict"><strong>{figure("versions", said)}</strong>{then}{source}</p></div>'
    )


def _verdict(here: Versions) -> tuple[str, str]:
    """What the two versions say together, and what to do about it."""
    ours, engine = _key(here.project), _key(here.engine)
    if here.project is None:
        return "The project's version is not read", "Its <code>.copier-answers.yml</code> names none."
    if ours is None or engine is None:
        return "Not compared", "One of the two is not a published version, so nothing says how far apart they are."
    if ours == engine:
        return "Project and machine agree", (
            "Nothing to do. <code>nstack doctor</code> says when a newer version is published."
        )
    if ours > engine:
        return "This machine is behind the project", (
            "A command the project names may be missing here, and the notes below stop at this machine's version. "
            f"To install the project's: <code>{escape(install(here.project))}</code>."
        )
    count = sum(ours < key <= engine for key in (_key(one.name) for one in here.releases) if key)
    return f"{plural(count, 'version')} to take" if count else "The project is behind this machine", (
        "This machine has a newer nstack than the project. Between two cycles, ask your agent to run "
        "<code>nstack update</code>: it prepares a branch to review, and the project changes only once that is merged."
    )


def _notes(here: Versions) -> str:
    link = f'<p><a href="{_PUBLIC}">Every version since the first</a></p>'
    if not here.releases:
        return f'<p class="unread">What each version changed could not be read.</p>{link}'
    rows = "".join(_release(one, here, first=not at) for at, one in enumerate(here.releases[:SHOWN]))
    return f'<ol class="versions">{rows}</ol>{link}'


def _release(one: Release, here: Versions, first: bool) -> str:
    ours, key = _key(here.project), _key(one.name)
    kind, spoken = ("unsaid", "not compared with this project") if not (ours and key) else (
        ("new", "not taken by this project yet") if key > ours else ("taken", ""))
    where = " ".join(
        f'<span class="here {whose}">{said}</span>'
        for whose, said, name in (("ours", "This project", here.project), ("machine", "This machine", here.engine))
        if name == one.name
    )
    parts = "".join(
        f"<h4>{head}</h4>{_text(text)}"
        for head, text in (
            ("What nstack does now", one.engine),
            ("What changes in your files", one.project),
            ("What you have to do", one.migration),
        )
        if text
    )
    day = f'<span class="on">{day_label(one.day)}</span>' if one.day else ""
    lead = f'<span class="lead">{_marked(one.lead)}</span>' if one.lead else ""
    return (
        f'<li class="{kind}"><details{" open" if first else ""}><summary>'
        f'<span class="no">{escape(one.name)}</span>{day}<span class="where">{where}'
        f'{f' <span class="sr">{spoken}</span>' if spoken else ""}</span>{lead}</summary>'
        f'<div class="changed">{parts or "<p>Nothing more is written.</p>"}</div></details></li>'
    )


def _marked(text: str) -> str:
    """A link's words without its address: most lead to a file of nstack's own repository."""
    return marks(escape(_LINK.sub(r"\1", " ".join(text.split()))))


def _text(text: str) -> str:
    """Paragraphs, lists and blocks of code: what the CHANGELOG is written with."""
    said = ""
    for at, part in enumerate(_FENCE.split(text)):
        if at % 2:
            said += f"<pre><code>{escape(part.rstrip())}</code></pre>"
            continue
        for block in filter(None, (one.strip() for one in _BLOCK.split(part))):
            item = block.startswith("- ")
            said += f"<li>{_marked(block[2:])}</li>" if item else f"<p>{_marked(block)}</p>"
    return re.sub(r"((?:<li>(?:(?!</li>).)*</li>)+)", r"<ul>\1</ul>", said, flags=re.S)
