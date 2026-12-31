"""Shared validation for sources: one function per kind of check, all raising `ReadError`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

Source = str | Path


class ReadError(Exception):
    """A source could not be read; the message names the source and the reason."""


def fail(source: Source, reason: str) -> ReadError:
    return ReadError(f"{source}: {reason}")


def required(data: dict[str, Any], key: str, source: Source, owner: str = "") -> Any:
    if key not in data:
        name = f"{owner} {key}" if owner else key
        raise fail(source, f"missing required field: {name}")
    return data[key]


def string(value: Any, field: str, source: Source) -> str:
    if not isinstance(value, str):
        raise fail(source, f"field {field} is not a string")
    return value


def optional_string(value: Any, field: str, source: Source) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise fail(source, f"field {field} is not a string or null")
    return value


def strings(value: Any, field: str, source: Source) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise fail(source, f"field {field} is not a list of strings")
    return tuple(value)


def mapping(value: Any, field: str, source: Source) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise fail(source, f"{field} is not an object")
    return value
