"""How the tests read the markup: its elements, and what a selector reaches."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser

# The elements of HTML that never close: nothing is inside them.
VOID = frozenset(
    ("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr")
)


@dataclass(eq=False)
class Element:
    """One element of a markup; `parent` is none for a top one, `words` the text inside it."""

    tag: str
    classes: tuple[str, ...]
    parent: Element | None
    attrs: dict[str, str | None] = field(default_factory=dict)
    children: list[Element] = field(default_factory=list)
    words: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join("".join(self.words).split())

    def all(self) -> list[Element]:
        """Every element inside, in the order of the page."""
        return [found for child in self.children for found in (child, *child.all())]

    def find(self, tag: str = "", cls: str = "") -> list[Element]:
        return [n for n in self.all() if (not tag or n.tag == tag) and (not cls or cls in n.classes)]


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Element("", (), None)
        self.open = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        above = self.open[-1]
        named = dict(attrs)
        classes = tuple((named.get("class") or "").split())
        element = Element(tag, classes, None if above is self.root else above, named)
        above.children.append(element)
        if tag not in VOID:
            self.open.append(element)

    def handle_endtag(self, tag: str) -> None:
        for at in range(len(self.open) - 1, 0, -1):
            if self.open[at].tag == tag:
                del self.open[at:]
                return

    def handle_data(self, data: str) -> None:
        for element in self.open:
            element.words.append(data)


def read(markup: str) -> Element:
    """The markup as a tree, under a root of no tag."""
    reader = _Reader()
    reader.feed(markup)
    return reader.root


def elements_of(markup: str) -> list[Element]:
    """Every element of a markup, in the order of the page."""
    return read(markup).all()


def _reaches(name: str, elements: list[Element]) -> bool:
    """Whether one element answers `name` and every name above it. `>` is one
    step up, a plain space any parent."""
    return any(_answers(element, " ".join(name.split())) for element in elements)


def _answers(element: Element, name: str) -> bool:
    """The last name of `name` on `element`, each name above it met on a
    parent: one step up after `>`, any parent after a plain space. A
    pseudo-element belongs to the element before it, cut first."""
    name = re.sub(r"::[a-z-]+", "", name)
    last = _last_of(name)
    if not _carries(element, last):
        return False
    above = name[: -len(last)].strip()
    if not above:
        return True
    if above.endswith(">"):
        parent = element.parent
        return parent is not None and _answers(parent, above[:-1].strip())
    return any(_answers(parent, above) for parent in _parents(element))


def _last_of(name: str) -> str:
    """The last name of a selector, the one the element itself carries. A
    pseudo-element is cut first: `summary::before` belongs to the `summary`."""
    return re.split(r">|\s+", re.sub(r"::[a-z-]+", "", name))[-1]


def _parents(element: Element) -> Iterator[Element]:
    """Every parent of an element, the closest first."""
    parent = element.parent
    while parent is not None:
        yield parent
        parent = parent.parent


def _carries(element: Element, name: str) -> bool:
    """One simple selector: `.plan-lot` and `.plan-lot.review` name classes,
    `h3` and `i` the tag, `:not(.on)` the classes an element must not carry.
    An attribute selector or a pseudo-class names a state the reading cannot
    see (`[open]`, `:hover`, `:focus-visible`): it never blocks, and
    pseudo-elements (`::before`) name the element that carries them."""
    name = re.sub(r"::[a-z-]+", "", name)
    name = re.sub(r"\[[a-z-]+\]", "", name)
    negated = re.findall(r":not\(([^)]*)\)", name)
    name = re.sub(r":not\([^)]*\)", "", name)
    name = re.sub(r":[a-z-]+(\([^)]*\))?", "", name)
    tag, *classes = name.split(".")
    return (
        (not tag or tag == element.tag)
        and all(one in element.classes for one in classes)
        and not any(one in element.classes for group in negated for one in group.split(".") if one)
    )


def plain(markup: str) -> str:
    """The page as it reads: each word or figure mark replaced by its text."""
    return re.sub(r'<span class="term" [^>]*>((?:<span class="count">.*?</span>|.)*?)</span>', r"\1", markup)


def unlined(markup: str) -> str:
    """The headline without the span and the hand-drawn line around its words."""
    return re.sub(r'<span class="said[^"]*">(.*?)<svg class="pen".*?</svg></span>', r"\1", markup)
