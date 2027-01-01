"""Count the tokens of the sessions named, from the transcripts Claude Code keeps on this machine.

An addition for those who use that tool: nothing else is taken from a transcript, and a project, or a
machine, without one loses nothing. Its files are no public format: a shape not known is unreadable."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..model import Tokens

_ID = re.compile(r"[A-Za-z0-9_-]+")  # a file's name, never a path
_SYNTHETIC = "<synthetic>"  # a message the tool wrote itself
_FIELDS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")

Messages = dict[str, Tokens]  # by message id: one is written again as it grows, and copied on a resume
# What each file held when it was last read; none when it could not be. The live page keeps it.
Kept = dict[Path, tuple[tuple[int, int], Messages | None]]


@dataclass(frozen=True)
class Sessions:
    found: int
    unreadable: int  # among those found
    tokens: tuple[Tokens, ...]  # by model, alphabetical


class _Bad(Exception):
    """A line that should count does not have the shape known here."""


def read_sessions(ids: Collection[str], kept: Kept | None = None) -> Sessions:
    """Each session counted whole, with the agents it started; each message once, in its fullest copy."""
    files = _find({ident for ident in ids if _ID.fullmatch(ident)})
    messages: Messages = {}
    unreadable = 0
    for paths in files.values():
        read = [_kept(path, {} if kept is None else kept) for path in paths]
        if any(one is None for one in read):
            unreadable += 1
            continue
        for one in read:
            _add(messages, one or {})
    return Sessions(len(files), unreadable, _by_model(messages))


def _find(ids: set[str]) -> dict[str, list[Path]]:
    """The files of each session found: one folder for each place the tool was started in."""
    try:
        base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    except RuntimeError:  # no home folder
        return {}
    files: dict[str, list[Path]] = {}
    for path in sorted(base.glob("projects/*/*.jsonl")) if ids else ():
        if path.stem in ids:
            agents = sorted((path.with_suffix("") / "subagents").rglob("*.jsonl"))
            files.setdefault(path.stem, []).extend((path, *agents))
    return files


def _kept(path: Path, kept: Kept) -> Messages | None:
    try:
        now = path.stat()
        stamp = (now.st_size, now.st_mtime_ns)
        if path not in kept or kept[path][0] != stamp:
            kept[path] = stamp, _read_file(path)
        return kept[path][1]
    except OSError:
        return None


def _read_file(path: Path) -> Messages | None:
    messages: Messages = {}
    with path.open("rb") as file:
        for raw in file:
            if b'"assistant"' not in raw:  # most of the weight is elsewhere
                continue
            try:
                line = json.loads(raw)
            except (ValueError, RecursionError):  # cut: still being written
                continue
            if not isinstance(line, dict) or line.get("type") != "assistant":
                continue
            try:
                _add(messages, _message(line.get("message")))
            except _Bad:
                return None
    return messages


def _message(said: Any) -> Messages:
    if not isinstance(said, dict):
        raise _Bad
    model, ident, usage = said.get("model"), said.get("id"), said.get("usage")
    if model == _SYNTHETIC:
        return {}
    if not (isinstance(model, str) and model and model.isprintable() and isinstance(ident, str) and ident and isinstance(usage, dict)):
        raise _Bad
    counts = [usage.get(field, 0 if field.startswith("cache") else None) for field in _FIELDS]
    if any(type(count) is not int or count < 0 for count in counts):
        raise _Bad
    return {ident: Tokens(model, *counts)}


def _add(messages: Messages, more: Messages) -> None:
    for ident, tokens in more.items():
        if ident not in messages or tokens.output >= messages[ident].output:
            messages[ident] = tokens


def _by_model(messages: Messages) -> tuple[Tokens, ...]:
    rows: dict[str, list[int]] = {}
    for one in messages.values():
        row = rows.setdefault(one.model, [0, 0, 0, 0])
        for no, count in enumerate((one.input, one.output, one.cache_read, one.cache_written)):
            row[no] += count
    return tuple(Tokens(model, *row) for model, row in sorted(rows.items()))
