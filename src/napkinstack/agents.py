"""
The agent tools a project declares (PDR-0028, ADR-0014): the `agents` answer of
`.copier-answers.yml`, a comma-separated list, empty when the team has not said.

AGENTS.md is the one source. An adapter is written only for a declared tool that does not read it by
default — copier.yml's `_exclude` leaves the others out, and reads the answer as `normalise` does (a
test holds the two the same). Skills go only to the folders the declared tools read. While the answer
is empty, every folder is written and no adapter: the project is as it was before the question.

The table follows the tools: when one starts reading AGENTS.md by default, its adapter goes.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

CLAUDE = Path(".claude") / "skills"
OPEN = Path(".agents") / "skills"  # Codex and the tools that follow the open layout (D245)
FOLDERS = (CLAUDE, OPEN)


@dataclass(frozen=True)
class Tool:
    skills: Path  # the folder it reads skills from
    adapter: str = ""  # the file that points it to AGENTS.md, where it does not read it by default


TOOLS: dict[str, Tool] = {
    "claude-code": Tool(CLAUDE),  # reads AGENTS.md natively from v2.1.281, on every platform
    "codex": Tool(OPEN),
    "cursor": Tool(OPEN),
    "copilot": Tool(OPEN),
    "windsurf": Tool(OPEN),
    "cline": Tool(OPEN),
    "kiro": Tool(OPEN),
    "junie": Tool(OPEN),
    "antigravity": Tool(OPEN),  # replaced Gemini CLI on unpaid tiers (2026-06-18); reads AGENTS.md
    "gemini-cli": Tool(OPEN, ".gemini/settings.json"),  # reads GEMINI.md unless context.fileName says more
    "aider": Tool(OPEN, ".aider.conf.yml"),  # reads no context file unless `read:` names one
}


def normalise(said: str | None) -> list[str]:
    """The names declared: lower case, trimmed, each once, in the order given."""
    names: list[str] = []
    for name in str(said or "").lower().split(","):
        if (name := name.strip()) and name not in names:
            names.append(name)
    return names


def shown(said: str | None) -> str:
    """The answer as it is written in the answers file."""
    return ", ".join(normalise(said))


def declared(answers: dict) -> list[str]:
    return normalise(answers.get("agents") if isinstance(answers.get("agents"), str) else "")


def folders(names: list[str]) -> tuple[Path, ...]:
    """The skills folders the declared tools read; both while none is declared. A tool the table does
    not know reads the open layout."""
    if not names:
        return FOLDERS
    wanted = {TOOLS[name].skills if name in TOOLS else OPEN for name in names}
    return tuple(folder for folder in FOLDERS if folder in wanted)
