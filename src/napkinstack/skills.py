"""
Generates the agents' skills from the playbooks: one SKILL.md per playbook (the Agent Skills
format), in every folder an agent tool reads — `.claude/skills/` for Claude Code,
`.agents/skills/` for Codex and the other tools that follow the open layout (D245) —, only those
the project's declared tools read (the `agents` answer, ADR-0014): both while it is empty.

The playbooks are the SOURCE OF TRUTH (.nstack/handbook/06-decisions.md §9). Skills are derived
from them: generated files, never edited by hand — and committed (D252), as a lockfile is, so that
an agent starting from a fresh clone (a cloud agent, a new contributor) has them; S3, run in CI on
the committed files, says one that drifted from its playbook.

Why generate rather than write skills directly:
  - portability — the OS must stay usable by an agent that knows nothing about
    skills. A tool is an adapter, never a foundation
    (.nstack/tooling-profile.md).
  - single source — two copies of the same rule always diverge.

Rules (--check mode, run in CI):
  S1  every playbook has an entry in .nstack/skills.yaml
  S2  every entry points at an existing playbook
  S3  generated skills match the current playbooks
  S4  name and description follow the Agent Skills specification

S3 reads each of those folders that holds a skill nstack generates — named after a playbook, or
with its banner —, and only those: a folder of a person's own skills, tracked, is not asked for
every playbook (D248). A project that never generated has none, and S3 does not apply there.

A root with neither .nstack/playbooks/ nor .nstack/skills.yaml, such as the NapkinStack
repository itself, is out of scope.

Usage:
    nstack skills [--root ROOT]            # generates them where the declared tools read them
    nstack skills --check [--root ROOT]    # checks without writing
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import yaml

from napkinstack import agents

SKILL_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
BANNER = (
    "<!-- GENERATED from {source} by nstack skills - DO NOT EDIT.\n"
    "     Edit the playbook, then run `nstack skills` again. -->"
)
MAPPING = Path(".nstack") / "skills.yaml"
MARK = "by nstack skills - DO NOT EDIT"  # in every generated skill's banner, never in a person's
# Where each agent tool looks for skills: Claude Code, then Codex and the open layout (D245). Only
# those the project's declared tools read are written (ADR-0014): agents.folders says which.
FOLDERS = agents.FOLDERS


def normalise(text: str) -> str:
    """Description on a single line, for a clean YAML frontmatter."""
    return " ".join(text.split())


def trigger(playbook: str) -> str:
    """A playbook's trigger, as its header says it — the kernel's words (§4), on one line."""
    match = re.search(r"^> \*\*Trigger\.\*\* (.+?)(?=\n>\s*\n|\n\n|\Z)", playbook, re.S | re.M)
    return normalise(match.group(1).replace("\n> ", " ")) if match else ""


def described(entry: dict, playbook: str) -> str:
    """What the skill holds, from the mapping, and when it loads, from its playbook: one list of
    triggers, the kernel's, which the playbook's header says again word for word."""
    when = trigger(playbook)
    return normalise(entry["description"]) + (f" {when}" if when else "")


def build(root: Path, name: str, entry: dict, folder: Path = FOLDERS[0]) -> tuple[Path, str]:
    body = (root / entry["source"]).read_text(encoding="utf-8")
    # Serialised, never concatenated: a ":" or "#" in a description would break the YAML.
    frontmatter = yaml.safe_dump(
        {"name": name, "description": described(entry, body)},
        allow_unicode=True, sort_keys=False, width=float("inf"),
    )
    content = "---\n" + frontmatter + "---\n\n" + BANNER.format(source=entry["source"]) + "\n\n" + body
    return root / folder / name / "SKILL.md", content


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def run(root: Path, check_only: bool = False) -> int:
    map_file = root / MAPPING
    playbook_dir = root / ".nstack" / "playbooks"

    if not map_file.is_file():
        if not playbook_dir.is_dir():
            print(f"Skills: not applicable, neither .nstack/playbooks/ nor {MAPPING} in {root}.")
            return 0
        print(f"  FAIL [S1] {MAPPING} not found in {root}: no playbook has an entry.\n"
              f"      Create {MAPPING}, one entry per playbook (source, description).")
        return 1

    try:
        raw = yaml.safe_load(map_file.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        print(f"  FAIL [S2] {MAPPING} unreadable: {exc}\n      Action: correct the YAML at the text quoted above.")
        return 1
    mapping = raw.get("skills") if isinstance(raw, dict) else None
    if not isinstance(mapping, dict):
        print(f"  FAIL [S2] {MAPPING}: expected a skills section, a mapping of name to source and "
              "description.")
        return 1
    failures: list[str] = [f"[S2] skill '{name}': invalid entry, source and description expected"
                           for name, entry in mapping.items() if not isinstance(entry, dict)]
    mapping = {name: entry for name, entry in mapping.items() if isinstance(entry, dict)}

    # S1 - every playbook must have an entry
    declared = {Path(e["source"]).name for e in mapping.values() if e.get("source")}
    for playbook in sorted(playbook_dir.glob("*.md")):
        if playbook.name not in declared:
            failures.append(
                f"[S1] {playbook.relative_to(root)} has no entry in "
                f"{MAPPING}.\n      Add a description, or remove the "
                f"playbook if it is no longer used (.nstack/handbook/10-measurement.md §6)."
            )

    # S2 - every entry must point at an existing playbook
    for name, entry in mapping.items():
        if not (root / entry.get("source", "")).is_file():
            failures.append(f"[S2] skill '{name}': source not found ({entry.get('source')})\n      Action: "
                            "correct its source, or remove the entry when its playbook is gone.")
        if not normalise(entry.get("description", "")):
            failures.append(f"[S2] skill '{name}': empty description\n      Action: say in it when to open the "
                            "playbook: an agent chooses it by that line alone.")

    # S4 - Agent Skills specification (https://agentskills.io/specification)
    for name, entry in mapping.items():
        if len(name) > 64 or not SKILL_NAME.fullmatch(name):
            failures.append(
                f"[S4] skill '{name}': invalid name. 1 to 64 characters, a-z, 0-9 and "
                "single hyphens, with no leading or trailing hyphen."
            )
        if len(normalise(entry.get("description", ""))) > 1024:
            failures.append(f"[S4] skill '{name}': description longer than 1024 characters\n      Action: "
                            "shorten it: keep when to open the playbook, leave the rest to its text.")

    if failures:
        for failure in failures:
            print(f"  FAIL {failure}")
        return 1

    # S3 - generation or comparison, in each folder a declared agent tool reads (ADR-0014)
    names = _declared(root)
    wanted = agents.folders(names)
    # In an agent's sparse clone a folder's skills are committed but out of the working tree (D261, #734):
    # generation reads them from the index too; the check reads the tree it is given.
    generated = [folder for folder in FOLDERS
                 if _generated(root / folder, set(mapping)) or (not check_only and _hidden(root, folder))]
    unwanted = [folder for folder in generated if folder not in wanted]
    # Once a folder holds generated skills, every folder a declared tool reads is asked for them; with
    # no answer, only those generated (a project from before D245 has .claude/skills/ alone).
    present = [folder for folder in wanted if generated and (names or folder in generated)]
    if check_only and not generated:
        print("Skills: S1, S2 and S4 compliant. S3 not applicable: "
              f"no skill generated here, in {' or '.join(f'{folder.as_posix()}/' for folder in FOLDERS)}.")
        return 0

    if check_only:
        stale: list[str] = [f"[S3] skill '{made.parent.name}' in {folder.as_posix()}/, which no declared tool reads "
                            f"(agents: {', '.join(names)})"
                            for folder in unwanted for made in sorted((root / folder).glob("*/SKILL.md"))
                            if MARK in made.read_text(encoding="utf-8", errors="replace")]
        for folder in present:
            for name, entry in sorted(mapping.items()):
                path, content = build(root, name, entry, folder)
                if not path.is_file():
                    stale.append(f"[S3] skill '{name}' missing from {folder.as_posix()}/")
                elif digest(path.read_text(encoding="utf-8")) != digest(content):
                    stale.append(f"[S3] skill '{name}' out of sync with {entry['source']}, in {folder.as_posix()}/")
        if stale:
            for item in stale:
                print(f"  FAIL {item}")
            print("\nRun `nstack skills` to regenerate.")
            return 1
        print(f"Skills: {len(mapping)} in sync with the playbooks"
              + (f", in {' and '.join(f'{folder.as_posix()}/' for folder in present)}." if present else "."))
        return 0

    removed: set[str] = set()
    hidden_removed = False
    refused: list[str] = []
    withdrawn = []
    for folder in unwanted:
        try:
            hidden = _unstage_hidden(root, folder, set())
            hidden_removed |= bool(hidden)
            if _withdraw(root / folder) | bool(hidden):
                withdrawn.append(folder)
        except OSError as exc:  # the sandbox protects .claude/skills/ alone (D261)
            if folder != FOLDERS[0]:
                raise
            refused.append(f"{folder.as_posix()}/ could not be written ({exc.strerror or exc}): the skills generated "
                           "there, which no declared tool reads, are still there")
    for folder in wanted:
        try:
            for name, entry in sorted(mapping.items()):
                path, content = build(root, name, entry, folder)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
        except OSError as exc:  # an agent's sandbox write-protects .claude/skills/ alone (D261)
            if folder != FOLDERS[0]:
                raise
            refused.append(f"{folder.as_posix()}/ could not be written ({exc.strerror or exc})")
            continue
        # A playbook gone leaves its skill behind, still loaded by the agent: removed when generated
        # here, never a skill a person wrote (no banner).
        for made_dir in sorted((root / folder).glob("*/")):
            made = made_dir / "SKILL.md"
            if made_dir.name not in mapping and made.is_file() and MARK in made.read_text(encoding="utf-8", errors="replace"):
                made.unlink()
                if not any(made_dir.iterdir()):
                    made_dir.rmdir()
                removed.add(made_dir.name)
        hidden = _unstage_hidden(root, folder, set(mapping))
        hidden_removed |= bool(hidden)
        removed.update(hidden)
    written = [folder.as_posix() for folder in wanted if not any(said.startswith(f"{folder.as_posix()}/") for said in refused)]
    print(f"Skills generated in {' and '.join(f'{folder}/' for folder in written) or 'no folder'}: {len(mapping)}"
          + (f"; removed, their playbook gone: {', '.join(sorted(removed))}" if removed else ""))
    for name in sorted(mapping):
        print(f"  - {name}")
    for folder in withdrawn:
        print(f"Removed from {folder.as_posix()}/: the skills generated there, which no declared tool reads "
              f"(agents: {', '.join(names)}); a person's own skills are kept.")
    for said in refused:
        print(f"WARNING: {said}. Inside an agent's sandbox, that folder is protected: an agent never rewrites its "
              "own instructions.\n"
              "      Action: a person runs nstack skills outside any sandbox and commits it — S3 says it until then.")
    if (written or removed or withdrawn) and _sparse(root):
        staged = " A removal among them is already staged." if hidden_removed else ""
        print("This clone is a sparse checkout: `git add --all` skips the skills it leaves out of the working tree."
              f"{staged}\n"
              "      Action: commit what changed with git add --all --sparse && git commit (git 2.37 or later); "
              "then, committed or not, git update-index -q --refresh && git sparse-checkout reapply leaves the "
              "skills out again (a skill rewritten identical stays until the index is refreshed) — nstack update, "
              "update --forge and config do both themselves.")
    for folder in _ignored(root, wanted):
        print(f"WARNING: {folder}/ is ignored by git: an agent starting from a fresh clone would not have the "
              "skills.\n"
              f"      Action: remove the {folder}/ line from .gitignore, then commit the folder — an update removes "
              "only the line the framework wrote, never one of the project's own.")
    print("\nThey trigger on their own from their description; an agent can also")
    print("invoke them by name. The kernel stays in AGENTS.md.")
    return 0


def _generated(folder: Path, names: set[str]) -> bool:
    """A folder holding a skill nstack generates — named after a playbook, or carrying its banner —
    rather than a person's own skills alone."""
    return folder.is_dir() and any(
        made.parent.name in names or MARK in made.read_text(encoding="utf-8", errors="replace")
        for made in folder.glob("*/SKILL.md"))


def _declared(root: Path) -> list[str]:
    """The agent tools the project declares: none when its answers file is absent or unreadable."""
    try:
        answers = yaml.safe_load((root / ".copier-answers.yml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return []
    return agents.declared(answers) if isinstance(answers, dict) else []


def _withdraw(folder: Path) -> bool:
    """The skills nstack generated in a folder no declared tool reads, removed — never a person's own
    (no banner). Whether one was."""
    done = False
    for made in sorted(folder.glob("*/SKILL.md")):
        if MARK in made.read_text(encoding="utf-8", errors="replace"):
            made.unlink()
            if not any(made.parent.iterdir()):
                made.parent.rmdir()
            done = True
    for empty in (folder, folder.parent):
        if empty.is_dir() and not any(empty.iterdir()):
            empty.rmdir()
    return done


def _hidden(root: Path, folder: Path) -> dict[str, str]:
    """The skills nstack generated in `folder` that a sparse checkout keeps out of the working tree,
    committed all the same (D261): name -> path from `root`. None outside a repository."""
    try:
        listed = subprocess.run(["git", "-C", str(root), "ls-files", "-v", "-z", "--", f"{folder.as_posix()}/*/SKILL.md"],
                                capture_output=True, text=True, check=False)
    except OSError:
        return {}
    if listed.returncode:  # not a repository
        return {}
    found = {}
    for entry in listed.stdout.split("\0"):
        tag, _, path = entry.partition(" ")
        if tag.upper() != "S" or (root / path).exists():  # s: skip-worktree and assume-unchanged
            continue
        if len(Path(path).relative_to(folder).parts) != 2:  # git's * crosses /: a file nested in a skill
            continue
        shown = subprocess.run(["git", "-C", str(root), "show", f":./{path}"], capture_output=True, text=True,
                               check=False)  # ./: the path from root, a project in a repository's subfolder
        if MARK in shown.stdout:
            found[Path(path).parent.name] = path
    return found


def _unstage_hidden(root: Path, folder: Path, keep: set[str]) -> set[str]:
    """A hidden generated skill whose playbook is gone — none kept, for a folder no declared tool reads —
    escapes the globs above: its removal is staged, for the commit that follows (#734). The names."""
    removed = set()
    for name, path in _hidden(root, folder).items():
        if name in keep:
            continue
        done = subprocess.run(["git", "-C", str(root), "rm", "--quiet", "--cached", "--sparse", "--", path],
                              capture_output=True, text=True, check=False)
        if done.returncode:
            print(f"WARNING: {path}, generated and its playbook gone, stays committed: git rm failed: "
                  f"{(done.stdout + done.stderr).strip()}\n"
                  f"      Action: git rm --cached --sparse -- {path} (git 2.37 or later), then commit.")
        else:
            removed.add(name)
    return removed


def _sparse(root: Path) -> bool:
    """An agent's clone: a sparse checkout that leaves the skills out of the working tree (D261)."""
    try:
        said = subprocess.run(["git", "-C", str(root), "config", "--bool", "core.sparseCheckout"],
                              capture_output=True, text=True, check=False)
    except OSError:
        return False
    return said.stdout.strip() == "true"


def _ignored(root: Path, folders: tuple[Path, ...] = FOLDERS) -> list[str]:
    """The skill folders git ignores here, which a commit would leave out: none outside a repository."""
    found = []
    for folder in folders:
        try:
            done = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", f"{folder.as_posix()}/x/SKILL.md"],
                                  capture_output=True, check=False)
        except OSError:
            return []
        if done.returncode == 128:  # not a repository
            return []
        if done.returncode == 0:
            found.append(folder.as_posix())
    return found
