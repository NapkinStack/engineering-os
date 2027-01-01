"""Read the default branch's latest commit, as the engine last fetched it, and its remote's web URL."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from pathlib import Path
from urllib.parse import urlsplit

from napkinstack import hold

from ..model import Unread

_HOST = re.compile(r"[A-Za-z0-9.-]+")
_PATH = re.compile(r"(/[A-Za-z0-9._~+-]+)+")
# In the whole message, where git reads the last paragraph alone: a squash keeps it above its co-authors.
_SESSION = re.compile(r"^Agent-Session:[ \t]*(\S.*)$", re.M | re.I)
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
    name = hold.remote(root)
    if name is None:
        return None
    result = _run(root, "remote", "get-url", name)
    if result.returncode != 0:
        return None
    raw = result.stdout.strip()
    return web_url(raw) if raw else None


def _resolve_branch(root: Path) -> str | None:
    """The commit the holds and the merges are read on; before any fetch, the clone's own."""
    name = hold.remote(root)
    known = (f"{hold.MIRROR}/base", f"refs/remotes/{name}/HEAD") if name else ("refs/heads/main",)
    for candidate in (*known, "HEAD"):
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


def read_trailers(root: Path, first: date, last: date | None, zone: tzinfo | None) -> tuple[set[str], Unread | None]:
    """The sessions the default branch's commits name from `first` to `last`, both included;
    and why some may be missing."""
    named: set[str] = set()
    try:
        commit = _resolve_branch(root)
        if commit is None:
            return named, None
        shallow = _run(root, "rev-parse", "--is-shallow-repository").stdout.strip() == "true"
        log = _run(root, "log", "-z", "--no-show-signature", "--format=%ct%n%B", commit, "--")
        if log.returncode != 0:
            raise ValueError("git log failed")
        for entry in filter(None, log.stdout.split("\0")):
            when, _, message = entry.partition("\n")
            day = datetime.fromtimestamp(int(when), zone).date()
            if first <= day and (last is None or day <= last):
                named.update(one.strip() for one in _SESSION.findall(message))
    except (subprocess.TimeoutExpired, OSError, ValueError, OverflowError):
        return set(), Unread(what="git", reason="commit trailers not read")
    return named, Unread(what="git", reason="a shallow clone, without its older commits") if shallow else None
