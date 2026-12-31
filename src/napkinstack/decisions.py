"""The accepted decisions that govern a module (D453): read from the project's records, never kept in a list.

A record is a file `NNNN-<title>.md` of docs/adr/ or docs/pdr/ (.nstack/handbook/06-decisions.md §4). What it
covers is its `Scope` — a PDR's `Modules affected` — : `project`, or one or several modules by name. A record
whose status or scope says neither is listed apart, never guessed and never a failure: its words are its team's.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from napkinstack.fitness.manifests import CODE_SPAN, MODULE_DIRS, find_manifests, unfilled

FOLDERS = ("docs/adr", "docs/pdr")
RECORD = re.compile(r"(?:[ap]dr[-_ ]?)?\d{1,4}[-_. ].+\.md", re.I)
NAMES = r"status|superseded by|replaced by|scope|modules affected"
FIELD = re.compile(rf"\s*(?:[-*+]\s+)?[*_]*(?P<name>{NAMES})[*_]*\s*:[*_]*(?P<value>.*)", re.I)
HEADING = re.compile(rf"#+\s+(?P<name>{NAMES})\s*#*", re.I)
ENDS = re.compile(r"\s*$|\s?(?:[-*+]\s|#|>|---|[*_]*\w[\w ]*[*_]*\s*:)")  # a line that no longer continues a field's value
BULLET = re.compile(r"^\s*[-*+]\s+", re.M)
SPAN = re.compile(r"`([^`]+)`")
COMMENT = re.compile(r"<!--.*?-->", re.S)
PROJECT = re.compile(r"(?:the )?(?:whole |entire )?project(?:-wide)?(?=[\s.,;:(]|$)(?!\s+modules?\b)|(?:all (?:the )?modules|every module)\b(?: (?:of|in) (?:the|this|our) (?:project|repository|repo|codebase)\b)?(?!\s+\w)", re.I)  # "every module that…" bounds it
NOT_IN_FORCE = re.compile(r"(?:proposed|draft|superseded|superceded|replaced|abandoned|rejected|deprecated|withdrawn|revoked|obsolete)\b", re.I)
OVER = re.compile(NOT_IN_FORCE.pattern.replace("proposed|draft|", r"\b(?:retired|reversed|reverted|cancell?ed|suspended|expired|on hold|no longer)\b|\b"), re.I)  # beside "Accepted": of it, or of another?
EXCEPT = re.compile(r"\b(?:not(?! (?:just|only)\b)|except|excluding|excluded|without|but|aside|outside)\b", re.I)
BOUND = re.compile(EXCEPT.pattern + r"|(?<!not )\bonly\b|\b(?:if|when|unless)\b", re.I)  # after "project" or "every module": less than all of it
IN_PART = re.compile(r"\baccepted\b|\b(?:in part|partly|partially)\b(?! because)", re.I)
DATED = re.compile(r"\(accepted (?:on )?[\d/.-]+\)", re.I)  # when an ended decision was taken: no doubt in it
MARKS = re.compile(r"(?:\[x\]|[\s*_`\"'>+•\[✅✔✓☑🟢\ufe0f–—-])+", re.I)  # before a status, and changing nothing in it: ~~, ❌ or [ ] do
DASH = re.compile(r"\s[—–-]\s")
LISTED = re.compile(r"[,;]\s*(`[^`]+`)\s*(?=\0)")  # in a comment, the next module and its own comment
ALONE = re.compile(r"\s*(`[^`]+`)\s*(?:\0|$)")  # the whole of a comment
SHOWN = 5  # the project-wide decisions a claim names one by one; beyond, the command that lists them


@dataclass(frozen=True)
class Decision:
    path: str
    title: str
    names: tuple[str, ...] = ()  # the modules its scope names, by name or by folder, as written
    project: bool = False  # it covers the whole project
    unread: str = ""  # why its status, its scope or a part of it says nothing here; empty when all of it was read

    def line(self) -> str:
        return f"  {self.path} — {self.title}"

    def about(self, folder: str) -> bool:
        """Whether it names the module of this folder, or this module's name when it has no folder yet."""
        return any(_same(name, folder) for name in self.names)


def _same(name: str, folder: str) -> bool:
    name = name.casefold()
    return name == folder.casefold() or ("/" not in name or "/" not in folder) and name.split("/")[-1] == folder.casefold().split("/")[-1]


def _one_line(text: str) -> str:
    return "".join(char for char in " ".join(text.split()) if char.isprintable())


def _fields(text: str) -> dict[str, str]:
    """The record's own fields: a line of its header, whatever its markup, or a section of that name."""
    lines, found = text.splitlines(), {}
    header = next((at for at, line in enumerate(lines) if line.startswith("## ")), len(lines))
    for at, line in enumerate(lines):
        if at < header and (field := FIELD.fullmatch(line)):
            value = [field["value"]]
            for more in lines[at + 1:header]:  # wrapped, or a list under the field
                if ENDS.match(more):
                    break
                value.append(more)
        elif field := HEADING.fullmatch(line.rstrip()):
            if field["name"].casefold() != "status" and {"scope", "modules affected"} & set(found):
                continue  # the header said it: this section is the record's prose
            end = next((n for n in range(at + 1, len(lines)) if lines[n].startswith("#")), len(lines))
            value = lines[at + 1:end]
        else:
            continue
        found.setdefault(field["name"].casefold(), "\n".join(value))  # the first of a name is the record's
    return found


def _named(text: str, known: list[str]) -> list[str]:
    """The project's modules a comment names."""
    words = re.findall(r"[\w/.-]*\w", text)
    return list(dict.fromkeys(word for word in words if any(_same(word, folder) for folder in known)))


def _scope(value: str, known: list[str]) -> tuple[tuple[str, ...], bool, str]:
    said = _one_line(BULLET.sub(", ", value)).strip(" ,")
    if not said or "|" in said or (unfilled(said) and not SPAN.search(said)):
        return (), False, "it names no scope"
    bare = re.sub(r"[*`]", "", said)
    found = PROJECT.match(bare)
    whole = found is not None and not any(_same("project", folder) for folder in known)
    if whole and BOUND.search(bare[found.end():]):
        return (), False, "its scope may name an exception or a bound"
    if whole and not re.match(r"\s*(?:,|and\b)", rest := bare[found.end():]):
        named = _named(rest, known)  # what follows is its team's comment, unless it bounds the project by a module
        return (), not named, f"what follows names {', '.join(named)}: an exception, or a bound?" if named else ""
    if EXCEPT.search(said) or not found and re.match(r"(?:all (?:the )?modules|every module)\b", bare, re.I):
        return (), False, "its scope may name an exception or a bound"
    heads, comment = [], ""
    for line in BULLET.split(value):  # a comment runs to the end of its line of the list, or to the next module that has its own
        head, _, rest = DASH.sub("\0", _one_line(line)).partition("\0")
        alone = ALONE.match(rest)
        heads += [head, *([alone[1]] if alone and _named(alone[1], known) else []), *LISTED.findall(rest)]
        comment += f" {rest}"
    said = ", ".join(heads)
    names, spans = [], bool(SPAN.search(said))
    plain = re.sub(r"\[([^\]]*)\](?:\([^)]*\))?|\([^()`]*\)", r"\1", said)  # a link's text; a comment in brackets
    for part in re.split(r"[,;&]|\band\b|\bor\b", plain):
        name = re.sub(r"^(?:the )?modules?\b:?\s*|\s+modules?$", "", part.strip(" .*\"'"), flags=re.I).split(":")[0].strip(" /")
        if SPAN.search(part):
            names += SPAN.findall(part)
        elif not spans or " " not in name:
            names.append(name)  # beside names written as code, a phrase is a comment
    names = [name.strip("/ ") for name in names]
    names = [name for name in dict.fromkeys(names) if name and not (whole and PROJECT.fullmatch(name))]
    strange = [name for name in names if not any(_same(name, folder) for folder in known)]
    if whole:
        return tuple(names), True, ""
    if beside := [name for name in _named(comment, known) if not any(_same(name, one) for one in names)]:
        return tuple(names), False, f"its comment names {', '.join(beside)} too"
    if len(strange) == len(names):
        return tuple(names), False, "its scope names no module of the project"
    return tuple(names), False, f"no module of the project is named {', '.join(strange)}" if strange else ""


def _still(ended: str) -> bool:
    """Whether a status that starts as not in force says that some of it is, or was accepted since."""
    if re.match(r"proposed|draft", ended, re.I):
        return IN_PART.search(ended) is not None
    return re.search(r"\bstill\b", ended, re.I) is not None or IN_PART.search(DATED.sub("", ended)) is not None


def _read(path: str, text: str | None, known: list[str]) -> Decision | None:
    """The record when it is accepted, or when its words leave a doubt; None when it is not in force."""
    if text is None:
        return Decision(path, Path(path).stem, unread="it cannot be read")
    text = COMMENT.sub("", text.removeprefix("\ufeff"))
    title = re.search(r"^# +(.+)$", text, re.M)
    title = _one_line(title[1]) if title else Path(path).stem
    fields = _fields(text)
    written = _one_line(fields.get("status", "")).strip(" *_`\"'")
    status, ended = MARKS.sub("", written, count=1) if MARKS.match(written) else written, re.sub(r"^\W+", "", written)
    is_accepted = re.match(r"accepted\b", status, re.I)
    if NOT_IN_FORCE.match(ended) and ("|" in ended or "~~" not in written and not _still(ended)):
        return None  # the form's own line lists every status
    by = [_one_line(fields.get(name, "")).strip(" *_`.-—").casefold() for name in ("superseded by", "replaced by")]
    if is_accepted and (OVER.search(status) or any(one not in ("", "none", "n/a") and not unfilled(one) for one in by)):
        return Decision(path, title, unread="its status may say it is no longer in force")
    if not is_accepted or "|" in status:
        return Decision(path, title, unread="its status is not plain" if status else "it says no status")
    return Decision(path, title, *_scope(fields.get("scope") or fields.get("modules affected", ""), known))


def _git(root: Path, *args: str) -> str:
    got = subprocess.run(["git", *args], cwd=root, capture_output=True)
    return got.stdout.decode("utf-8", "replace") if got.returncode == 0 else ""


def accepted(root: Path, ref: str | None = None) -> list[Decision]:
    """Every accepted record, in the order of its folder and number, from the working tree or, with
    `ref`, from a commit: a checkout may be behind the branch the work starts from."""
    if ref:
        files = [path for path in _git(root, "ls-tree", "-r", "-z", "--name-only", ref, "--", *FOLDERS, *MODULE_DIRS).split("\0") if path]
        known = [path.rpartition("/")[0] for path in files if path.endswith("/MANIFEST.yaml") and path.count("/") <= 2]
    else:
        files = [path.relative_to(root).as_posix() for folder in FOLDERS for path in sorted((root / folder).glob("*.md"))]
        known = [manifest.parent.relative_to(root).as_posix() for manifest in find_manifests(root)]
    found = []
    for path in files:
        folder, _, name = path.rpartition("/")
        if folder not in FOLDERS or not RECORD.fullmatch(name) or not ref and (root / path).is_dir():
            continue
        try:
            text = _git(root, "show", f"{ref}:{path}") if ref else (root / path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = None
        if one := _read(path, text, known):
            found.append(one)
    return found


def governing(root: Path, module: str, ref: str | None = None) -> list[str]:
    """What an agent about to change `module` is told: its decisions, the project's, and where the
    rest is; nothing when no decision is recorded."""
    every = accepted(root, ref)
    own = [one for one in every if one.about(module)]
    whole = [one for one in every if one.project and one not in own]
    unread = [one for one in every if one.unread and one not in own]
    lines = []
    if own:
        lines += [f"Accepted decisions about {module}, which govern a change to it:", *(one.line() for one in own)]
    if whole and len(whole) <= SHOWN:
        lines += ["Accepted decisions that cover the whole project:", *(one.line() for one in whole)]
    left = ([f"{len(whole)} accepted decisions cover the whole project"] if len(whole) > SHOWN else []) + (
        [f"{len(unread)} decision{'s' if len(unread) > 1 else ''} {'have' if len(unread) > 1 else 'has'} an unclear status or scope"] if unread else [])
    if left:  # with no name: the module may not be created yet
        lines.append(f"{' and '.join(left)}: nstack modules --docs lists them.")
    return lines


def _instructions(folder: Path) -> str:
    """Whether the module's AGENTS.md says anything of its own."""
    path = folder / "AGENTS.md"
    if not path.is_file():
        return "no AGENTS.md"
    try:
        text = CODE_SPAN.sub("", path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return "AGENTS.md, which cannot be read"
    left = len(re.findall(r"^<[^>]+>\s*$", text, re.M))
    return f"AGENTS.md, {left} of its sections still the template's" if left else "AGENTS.md"


def show(root: Path, module: str | None = None) -> int:
    """`nstack modules --docs [<module>]`: each module, its instructions and the decisions about it."""
    folders = sorted((manifest.parent.relative_to(root).as_posix() for manifest in find_manifests(root)),
                     key=lambda folder: (folder.split("/")[-1], folder))
    chosen = [folder for folder in folders if module is None or _same(module.strip("/"), folder)]
    if module is not None and not chosen:
        print(f"FAIL [modules] no module is named {module}.\n      Action: name one of "
              f"{', '.join(dict.fromkeys(folder.split('/')[-1] for folder in folders)) or 'the modules nstack new-module creates'}.")
        return 1
    every = accepted(root)
    for folder in chosen:
        print(f"{folder.split('/')[-1]}  {folder}  ({_instructions(root / folder)})")
        own = [one for one in every if one.about(folder)]
        print("\n".join(one.line() for one in own) if own else "  no accepted decision about it alone")
    for heading, some in (("Whole project", [one.line() for one in every if one.project]),
                          ("Status or scope unclear, to read yourself", [f"{one.line()}: {one.unread}" for one in every if one.unread])):
        if some:
            print(f"\n{heading}:\n" + "\n".join(some))
    if any(one.unread for one in every):
        print("  Read as a status: Accepted; as a scope: project, or modules by name, as Scope: module `billing`, `orders` "
              "(.nstack/handbook/06-decisions.md §4).")
    return 0
