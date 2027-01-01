"""The marks nstack's texts carry: `code`, *emphasis*, **bold** and an <address>.

Shared by the overview's needs and the plan's criteria, so the two read the
same marks the same way. Pure: an escaped text in, a text out.
"""

from __future__ import annotations

import re

_CODE = re.compile(r"`([^`]+)`")
_BOLD = re.compile(r"(?<!\*)\*\*(?!\s)((?:[^*\s]|\s+[^*\s])+?)\*\*(?!\*)")
_EMPHASIS = re.compile(r"(?<!\*)\*(?!\s)((?:[^*\s]|\s+[^*\s])+?)\*(?!\*)")
_ADDRESS = re.compile(r"&lt;(https?://(?:(?!&lt;)\S)+?)&gt;")


def marks(text: str) -> str:
    """The marks nstack's texts carry: `code`, *emphasis*, **bold** and an <address>.

    A mark without its pair stays as it is; nothing else of Markdown is read.
    Nothing inside a code span is read: `a*b` stays code, and the *c* after it marks;
    a span may stand inside another mark: **`a` and b**.
    A pair is read anywhere in a sentence, space included inside it: `the *a b* the`
    marks. A star with a space just inside it is not a mark: `2 * 3 * 4`, `* a*`,
    `*a *` all stay; `** a**` stays too. A run of stars opens no mark and closes
    none: `a **b** c` marks bold, `**b*` and `***b*` stay: the lookbehind stops a
    star stuck to another.
    An address loses its angle brackets and is no link: a need is read in a `summary`,
    where a click opens it.
    Each step reads either a non-star character or one run of spaces, so a long run
    of spaces costs one path, never an exponential one.
    """
    # Each code span stands as one character while the rest is read: bold may hold one.
    parts = _CODE.split(text.replace("\0", ""))
    rest = _ADDRESS.sub(r"\1", "\0".join(parts[::2]))
    rest = _BOLD.sub(r"<strong>\1</strong>", _EMPHASIS.sub(r"<em>\1</em>", rest))
    codes = iter(parts[1::2])
    return re.sub("\0", lambda _: f"<code>{next(codes)}</code>", rest)
