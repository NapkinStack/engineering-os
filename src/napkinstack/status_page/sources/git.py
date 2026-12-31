"""Read the default branch's latest commit and turn the origin address into a web URL."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from pathlib import Path
from urllib.parse import urlsplit

from ..model import Unread
from .deliverable_lines import named_deliverables

_HOST = re.compile(r"[A-Za-z0-9.-]+")
_PATH = re.compile(r"(/[A-Za-z0-9._~+-]+)+")
_SCP_LIKE = re.compile(r"(?P<user>[^@/:]+)@(?P<host>[^@/:]+):(?P<path>.+)")


@dataclass(frozen=True)
class Git:
    commit: str | None
    url: str | None
    unread: tuple[Unread, ...]


def _finish(scheme: str, host: str, path: str, port: int | None = None) -> str | None:
    if not _HOST.fullmatch(host):
        return None
    if path.endswith("/"):
        path = path[:-1]
    if path.endswith(".git"):
        path = path[:-4]
    if any(segment in (".", "..") for segment in path.split("/")):
        return None
    if not _PATH.fullmatch(path):
        return None
    authority = f"{host}:{port}" if port is not None else host
    return f"{scheme}://{authority}{path}"


def web_url(remote: str) -> str | None:
    if not re.fullmatch(r"[!-~]+", remote) or "?" in remote or "#" in remote:
        return None
    try:
        if "://" in remote:
            parts = urlsplit(remote)
            scheme = parts.scheme.lower()
            if scheme not in ("http", "https", "ssh") or not parts.netloc:
                return None
            host = parts.hostname
            if host is None:
                return None
            port = parts.port
            if scheme == "ssh":
                return _finish("https", host, parts.path)
            return _finish(scheme, host, parts.path, port)
        match = _SCP_LIKE.fullmatch(remote)
        if match is None:
            return None
        path = match.group("path")
        if not path.startswith("/"):
            path = "/" + path
        return _finish("https", match.group("host"), path)
    except ValueError:
        return None


def _run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )


def _remote_url(root: Path) -> str | None:
    result = _run(root, "remote", "get-url", "origin")
    if result.returncode != 0:
        return None
    raw = result.stdout.strip()
    return web_url(raw) if raw else None


def _resolve_branch(root: Path) -> str | None:
    for candidate in ("refs/remotes/origin/HEAD", "HEAD"):
        result = _run(root, "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}")
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()[:40]
    return None


def _failed(reason: str, commit: str | None = None, url: str | None = None) -> Git:
    return Git(commit=commit, url=url, unread=(Unread(what="git", reason=reason),))


def _no_commit(root: Path) -> Git:
    if _run(root, "rev-parse", "--git-dir").returncode != 0:
        return _failed("not a git repository")
    url = _remote_url(root)
    if _run(root, "symbolic-ref", "--quiet", "HEAD").returncode != 0:
        return _failed("unreadable repository", url=url)
    refs = _run(root, "for-each-ref", "--count=1")
    if refs.returncode == 0 and not refs.stdout and not refs.stderr:
        return Git(commit=None, url=url, unread=())
    return _failed("unreadable repository", url=url)


def read_git(root: Path) -> Git:
    try:
        commit = _resolve_branch(root)
        if commit is None:
            return _no_commit(root)
        return Git(commit=commit, url=_remote_url(root), unread=())
    except subprocess.TimeoutExpired:
        return _failed("git timed out")
    except (OSError, ValueError):
        return _failed("git unavailable")


# Commit time, the Agent-Session trailers as git parses them, the whole message.
_TRAILERS = "--format=%ct%x00%(trailers:key=Agent-Session,valueonly,separator=%x1f)%x00%B"


def read_trailers(root: Path, start: date, zone: tzinfo | None) -> tuple[dict[str, set[str]], Unread | None]:
    """The sessions named on the default branch, by deliverable, from the commits since the cycle's start.
    Its planned end is no limit: a cycle still open works past it."""
    failed = Unread(what="git", reason="commit trailers not read")
    named: dict[str, set[str]] = {}
    try:
        commit = _resolve_branch(root)
        if commit is None:
            return named, None
        shallow = None
        if _run(root, "rev-parse", "--is-shallow-repository").stdout.strip() == "true":
            shallow = Unread(what="git", reason="shallow clone, the older commits are not here")
        result = _run(root, "log", "-z", "-i", "--grep=^Deliverable:", _TRAILERS, commit, "--")
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return named, failed
    if result.returncode != 0:
        return named, failed
    fields = result.stdout.split("\0")
    for when, trailers, message in zip(fields[::3], fields[1::3], fields[2::3], strict=False):
        if datetime.fromtimestamp(int(when), zone).date() < start:
            continue
        sessions = {value.strip() for value in trailers.split("\x1f")} - {""}
        for ident in named_deliverables(message):
            named.setdefault(ident, set()).update(sessions)
    return named, shallow
