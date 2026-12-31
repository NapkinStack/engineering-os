"""The sheet as the tests read it: its rules, its tokens and what a selector reaches in the markup."""

import re
from collections.abc import Iterable, Iterator
from typing import NamedTuple

from page_html import Element

from napkinstack.status_page.assets import SCRIPT_FILE, STYLE_FILES

CSS = "".join(file.read_text(encoding="utf-8") for file in STYLE_FILES)
SCRIPT = SCRIPT_FILE.read_text(encoding="utf-8")


class Rule(NamedTuple):
    at: str  # the at-rules around it, the outermost first
    selectors: tuple[str, ...]
    body: dict[str, str]


def _parts(text: str, comma: str = ",") -> list[str]:
    """`text` cut at the commas that stand in no bracket."""
    return [part.strip() for part in re.split(comma + r"(?![^(]*\))", text) if part.strip()]


def rules(css: str = CSS, at: str = "") -> Iterator[Rule]:
    """Every rule of a sheet, in order; the steps of a drawn movement are none."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    while (start := css.find("{")) >= 0:
        depth, end = 1, start
        while depth:
            end += 1
            depth += {"{": 1, "}": -1}.get(css[end], 0)
        name, body, css = css[:start].rpartition(";")[2].strip(), css[start + 1 : end], css[end + 1 :]
        if name.startswith("@keyframes"):
            continue
        if name.startswith("@"):
            yield from rules(body, f"{at} {name}".strip())
        else:
            lines = (line.partition(":") for line in body.split(";") if ":" in line)
            yield Rule(at, tuple(_parts(name)), {one.strip(): value.strip() for one, _, value in lines})


def _steps(element: Element) -> str:
    """An element and all around it, as `<main#content ><section#plan .shown >`."""
    above = _steps(element.parent) if element.parent else ""
    ident = f"#{element.attrs['id']}" if element.attrs.get("id") else ""
    return f"{above}<{element.tag}{ident} {''.join(f'.{one} ' for one in element.classes)}>"


def paths(elements: Iterable[Element]) -> str:
    """One line per place of a page, for `reaches`."""
    return "\n".join(sorted({_steps(element) for element in elements}))


def _step(compound: str, known: set[str]) -> str:
    """The pattern of one step. A class that is not `known`, an attribute or `:hover` is not asked."""
    barred = "".join(
        rf"(?![^>]* \{one} )" for no in re.findall(r":not\(([^)]*)\)", compound) for one in _parts(no)
    )
    compound = re.sub(r"\[[^]]*\]|::?[a-z-]+(\([^)]*\))?", "", compound)
    tag, ident, classes = re.fullmatch(r"([a-z0-9]*|\*)(#[\w-]+)?((?:\.[\w-]+)*)", compound).groups()
    asked = "".join(rf"(?=[^>]* \.{one} )" for one in classes.split(".")[1:] if one in known)
    return rf"<{barred}{asked}{tag if tag and tag != '*' else '[a-z0-9]+'}{ident or '(?:#[^ ]*)?'} [^>]*>"


def plain(selector: str) -> str:
    """A selector without what it asks of its children or of its rank."""
    return re.sub(r":(?:has|nth-child)\((?:[^()]|\([^)]*\))*\)", "", selector)


def pattern(selector: str, known: set[str]) -> re.Pattern[str]:
    """What finds, among `paths`, the elements a selector names; `:is` gives each of its choices."""
    selector = plain(selector)
    if chosen := re.search(r":(?:is|where)\(([^)]*)\)", selector):
        every = (selector.replace(chosen[0], one, 1) for one in _parts(chosen[1]))
        return re.compile("|".join(pattern(one, known).pattern for one in every), re.MULTILINE)
    selector = re.sub(r"[^\s>+~]+\s*[+~]\s*", "", selector)  # what stands before is in the same parent
    steps = [_step(one, known) for one in re.split(r"\s*>\s*|\s+(?![^(]*\))", selector)]
    gaps = ["" if ">" in gap else "(?:<[^>]*>)*" for gap in re.findall(r"\s*>\s*|\s+(?![^(]*\))", selector)]
    asked = "".join(step + gap for step, gap in zip(steps, [*gaps, "$"], strict=True))
    return re.compile(asked, re.MULTILINE)
