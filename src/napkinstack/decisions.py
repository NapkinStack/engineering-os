"""The accepted decisions that govern a module (D453): read from the project's records, never kept in a list.

A record is a file `NNNN-<title>.md` of docs/adr/ or docs/pdr/ (.nstack/handbook/06-decisions.md §4). What it
covers is its `Scope` — a PDR's `Modules affected` — : `project`, or one or several modules by name. A record
whose field names neither is said apart, never guessed and never a failure: its words are its team's.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from napkinstack.fitness.manifests import CODE_SPAN, find_manifests, unfilled

FOLDERS = ("docs/adr", "docs/pdr")
RECORD = re.compile(r"\d{4}-.+\.md")
FIELD = re.compile(r"^-\s+\*\*(?P<name>[^*]+)\*\*\s*:[ \t]*(?P<value>.*(?:\n[ \t]+\S.*)*)", re.M)
SPAN = re.compile(r"`([^`]+)`")
COMMENT = re.compile(r"<!--.*?-->", re.S)
SHOWN = 5  # the project-wide decisions a claim names one by one; beyond, the command that lists them


@dataclass(frozen=True)
class Decision:
    path: str
    title: str
    modules: tuple[str, ...]  # those of the project it names
    project: bool  # it covers the whole project
    unread: str  # why its scope, or a part of it, says nothing here; empty when all of it was read

    def line(self) -> str:
        return f"  {self.path} — {self.title}"


def _one_line(text: str) -> str:
    return "".join(char for char in " ".join(text.split()) if char.isprintable())


def _scope(value: str, known: set[str]) -> tuple[tuple[str, ...], bool, str]:
    said = _one_line(value)
    if not said or (unfilled(said) and not SPAN.search(said)):
        return (), False, "it names no scope"
    if re.match(r"(?:the )?(?:whole )?project\b", said, re.I) and "|" not in said:
        return (), True, ""
    names = SPAN.findall(said) or [part.strip(" .") for part in
                                   re.split(r",|\band\b", re.sub(r"^modules?\b:?", "", said, flags=re.I))]
    names = [name.removeprefix("modules/").strip("/ ") for name in names if name.strip()]
    found = tuple(dict.fromkeys(name for name in names if name in known))
    strange = [name for name in names if name not in known]
    if not found:
        return (), False, "its scope names no module of the project"
    return found, False, f"no module of the project is named {', '.join(strange)}" if strange else ""


def accepted(root: Path) -> list[Decision]:
    """Every accepted record, in the order of its folder and number."""
    known = {manifest.parent.name for manifest in find_manifests(root)}
    found = []
    for folder in FOLDERS:
        for path in sorted((root / folder).glob("*.md")):
            if not RECORD.fullmatch(path.name) or not path.is_file():
                continue
            text = COMMENT.sub("", path.read_text(encoding="utf-8", errors="replace"))
            fields: dict[str, str] = {}
            for match in FIELD.finditer(text.split("\n## ", 1)[0]):  # the first of a name is the record's
                fields.setdefault(match["name"].strip().casefold(), match["value"])
            status = fields.get("status", "").strip(" *`")
            if not re.match(r"accepted\b", status, re.I) or "|" in status:  # the form's own line lists every status
                continue
            title = re.search(r"^# +(.+)$", text, re.M)
            modules, project, unread = _scope(fields.get("scope") or fields.get("modules affected", ""), known)
            found.append(Decision(path.relative_to(root).as_posix(), _one_line(title[1]) if title else path.stem,
                                  modules, project, unread))
    return found


def governing(root: Path, module: str) -> list[str]:
    """What an agent about to change `module` is told: its decisions, the project's, and where the
    rest is; nothing when no decision is recorded."""
    every = accepted(root)
    own = [one for one in every if module in one.modules]
    whole = [one for one in every if one.project]
    unread = [one for one in every if one.unread]
    lines = []
    if own:
        lines += [f"Accepted decisions about {module}, which govern a change to it:", *(one.line() for one in own)]
    if whole and len(whole) <= SHOWN:
        lines += ["Accepted decisions that cover the whole project:", *(one.line() for one in whole)]
    left = ([f"{len(whole)} accepted decisions cover the whole project"] if len(whole) > SHOWN else []) + (
        [f"{len(unread)} accepted decision{'s' if len(unread) > 1 else ''} cannot be tied to a module"] if unread else [])
    if left:
        lines.append(f"{' and '.join(left)}: nstack modules --docs {module} lists them.")
    return lines


def _instructions(folder: Path) -> str:
    """Whether the module's AGENTS.md says anything of its own."""
    path = folder / "AGENTS.md"
    if not path.is_file():
        return "no AGENTS.md"
    text = CODE_SPAN.sub("", path.read_text(encoding="utf-8", errors="replace"))
    left = len(re.findall(r"^<[^>]+>\s*$", text, re.M))
    return f"AGENTS.md, {left} of its sections still the template's" if left else "AGENTS.md"


def show(root: Path, module: str | None = None) -> int:
    """`nstack modules --docs [<module>]`: each module, its instructions and the decisions about it."""
    folders = {manifest.parent.name: manifest.parent for manifest in find_manifests(root)}
    if module is not None and module not in folders:
        print(f"FAIL [modules] no module is named {module}.\n      Action: name one of "
              f"{', '.join(sorted(folders)) or 'the modules nstack new-module creates'}.")
        return 1
    every = accepted(root)
    for name in [module] if module else sorted(folders):
        folder = folders[name]
        print(f"{name}  {folder.relative_to(root).as_posix()}  ({_instructions(folder)})")
        own = [one for one in every if name in one.modules]
        print("\n".join(one.line() for one in own) if own else "  no accepted decision about it alone")
    for heading, some in (("Whole project", [one.line() for one in every if one.project]),
                          ("Not tied to a module, or in part only", [f"{one.line()}: {one.unread}" for one in every if one.unread])):
        if some:
            print(f"\n{heading}:\n" + "\n".join(some))
    if any(one.unread for one in every):
        print("  Read as a scope: project, or modules by name, as Scope: module `billing`, `orders` "
              "(.nstack/handbook/06-decisions.md §4).")
    return 0
