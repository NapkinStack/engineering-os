#!/usr/bin/env python3
"""
Fitness function 1 — Manifest validation.

Checks that every module declares what it must declare and that its lifecycle
state is coherent (.nstack/handbook/02-modules.md §6, .nstack/handbook/07-governance.md §3).

Rules:
  M1  every module has a MANIFEST.yaml
  M2  required fields present
  M3  valid lifecycle / criticality values
  M4  responsibility in ONE sentence (no "and" joining two capabilities)
  M5  module deprecated -> removal_date required and not passed
  M6  contract deprecated -> removal_date required and not passed
  M7  standard verbs declared (check / test at least), once the module holds more than
      its description
  M8  runbook required when criticality >= high
  M9  complete file envelope (AGENTS.md, README.md, tests/)
  M10 user_facing declared: true when a user sees the module (.nstack/handbook/05-workflow.md §7)
  M11 assembles names other modules, as a list, and no module waits for itself through it
      (.nstack/handbook/09-platform.md §2, D127)
  M12 evidence declares what the module's end-to-end scenarios provoke: patterns that compile and
      check something, a level, a scenario (ADR-0009)
  M13 on `approval: agent`, the code owners file names a human for every module neither
      `prototype` nor `standard`, and for the project's rules, with no default owner (PDR-0021) —
      in the same pull request that raises a module's criticality
  M14 a quarantined test (evidence.quarantined) names its test, issue, owner and an until at most
      30 days after the commit that sets it; past its until, a warning naming its owner (PDR-0029 §3.3)

Usage :  nstack manifests [--root ROOT]
Output:  0 if everything passes, 1 otherwise. Every failure explains the rule broken.
"""

from __future__ import annotations
import sys
import datetime
import re
import subprocess
from pathlib import Path

import yaml

from napkinstack import assurance

LIFECYCLES = {"proposed", "active", "maintenance", "deprecated", "retired"}
CRITICALITIES = set(assurance.CRITICALITIES)  # one list, ascending, held in assurance
REQUIRED_FIELDS = ["name", "responsibility", "owner", "lifecycle", "criticality"]
REQUIRED_COMMANDS = ["check", "test"]
MODULE_DIRS = ["modules", "services", "apps", "packages", "contracts", "platform"]
MODULE_BASES = ["modules", "services", "apps", "packages"]  # bases where every folder is a module
SECTIONS = {"module": dict, "provides": list, "consumes": list, "data": dict,
            "commands": dict, "docs": dict, "dependencies": list, "evidence": dict}
TYPES = {dict: "mapping", list: "list"}
DESCRIPTION = {"MANIFEST.yaml", "AGENTS.md", "README.md"}
STABILITIES = {"experimental", "stable", "deprecated"}
CONTRACT_FIELDS = {"provides": ("contract", "version", "path"), "consumes": ("contract", "version", "module")}

failures: list[str] = []
warnings: list[str] = []


def fail(module: str, rule: str, message: str, at: str = "") -> None:
    """A refusal: the rule, the module, the place — `file:line` — and, in the message, the action (P6)."""
    failures.append(f"[{rule}] {module}" + (f" — {at}" if at else "") + f"\n      {message}")


def line_of(text: str, *keys: str) -> int:
    """The line of `keys`, each one searched below the one before; the deepest found, or 1."""
    lines, found, start = text.splitlines(), 1, 0
    for key in keys:
        pattern = re.compile(rf"^\s*(?:-\s*)?{re.escape(key)}\s*:")
        hit = next((index for index in range(start, len(lines)) if pattern.match(lines[index])), None)
        if hit is None:
            break
        found, start = hit + 1, hit + 1
    return found


def warn(module: str, rule: str, message: str) -> None:
    warnings.append(f"[{rule}] {module}\n      {message}")


def find_manifests(root: Path) -> list[Path]:
    found = []
    for base in MODULE_DIRS:
        d = root / base
        if not d.is_dir():
            continue
        for manifest in sorted(d.glob("*/MANIFEST.yaml")):
            found.append(manifest)
        direct = d / "MANIFEST.yaml"
        if direct.is_file():
            found.append(direct)
    return found


def find_orphans(root: Path) -> list[Path]:
    """Module folders without a MANIFEST.yaml (M1)."""
    return [child for base in MODULE_BASES if (root / base).is_dir()
            for child in sorted((root / base).iterdir())
            if child.is_dir() and not child.name.startswith(".") and not (child / "MANIFEST.yaml").is_file()]


def contract_entries(data: dict, section: str) -> list[dict]:
    """The entries of `provides` or `consumes` whose contract fields are text: the others are
    reported by M2 and read by no other check (D40)."""
    value = data.get(section)
    if not isinstance(value, list):
        return []
    return [entry for entry in value if isinstance(entry, dict)
            and all(isinstance(entry.get(field), (str, type(None))) for field in CONTRACT_FIELDS[section])]


UNFILLED = re.compile(r"<[^<>\s][^<>]*>")  # the angle-bracket placeholder of a template
CODE_SPAN = re.compile(r"(?<![`\\])(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)  # CommonMark: a run closes on one as long
TODO = re.compile(r"^TODO\b", re.I)


def unfilled(value) -> bool:
    """Whether a declaration still holds the template's words: empty, carrying a placeholder
    such as <github-handle>, or opening with TODO (D51).

    A *declaration* is unfilled as soon as it carries a placeholder — nobody writes a success
    criterion around one. A *cell* of a test sheet is unfilled only when it is nothing but a
    placeholder, which is the template's example row: that one is `pull_request.PLACEHOLDER`,
    and the two meanings are deliberately different. A placeholder opens on a non-space, so
    "stays < 200 ms" is a comparison, not a placeholder. A template never writes a placeholder
    as code, so a code span is set aside first: `<select>` names an element (D328).
    """
    text = str(value or "").strip()
    return not text or bool(UNFILLED.search(CODE_SPAN.sub("", text))) or bool(TODO.match(text))


def is_description(path: str) -> bool:
    """A module's description — its manifest, AGENTS.md, README.md, docs/ — or an empty
    placeholder, `path` relative to the module's folder. Changing it changes no behaviour
    (D24); a module holding nothing else has nothing to check yet (D33). The one exception is read
    from the manifests' values, not their path: pull_request.touched_modules (D184)."""
    # A page at any depth describes; it runs nothing. A contract's own page —
    # contracts/<name>/v1/README.md — is the case that asked: the module that holds it must
    # stay green until the contract gains a schema or a test (PDR-0012). Once a module consumes
    # the version, or it holds a schema, its page is the contract, and a pull request changing it
    # changes its module (pull_request.relied_on_pages, D133).
    return (path in DESCRIPTION or path.startswith("docs/")
            or path.rsplit("/", 1)[-1] in {".gitkeep", "README.md"})


def _relief(criticality: str | None, row: str, user_facing: bool = False) -> str:
    """assurance.relief as a refusal's closing line (P6): what the value below would change."""
    said = assurance.relief(criticality, row, user_facing)
    return f".\n      {said[0].upper()}{said[1:]}." if said else "."


def module_content(folder: Path) -> list[str]:
    """What a module holds beyond its description, relative to its folder: the files git
    would commit — tracked, or untracked and not ignored — or every file outside a repository."""
    try:
        listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "."],
                                cwd=folder, capture_output=True, text=True)
    except OSError:  # no git on the path: read the folder as outside a repository
        listed = subprocess.CompletedProcess([], 1)
    if listed.returncode == 0:
        files = [path for path in listed.stdout.split("\0") if path]
    else:
        files = [path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()]
    return sorted(path for path in files if not is_description(path))


def changed_files(root: Path, base: str, head: str = "HEAD") -> list[str]:
    """The files a change touches since its fork from `base`: both sides of a move, since git
    reports a rename under its new name only, and every name as written, never quoted (D38)."""
    listed = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", f"{base}...{head}"],
                            cwd=root, capture_output=True, text=True).stdout
    return [path for path in listed.split("\0") if path]


def parse_date(value) -> datetime.date | None:
    if isinstance(value, datetime.datetime):  # YAML reads `2027-01-15 10:00:00` as a datetime: its day
        return value.date()
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.date.fromisoformat(str(value))
    except ValueError:
        return None


def check_manifest(path: Path, today: datetime.date, root: Path | None = None) -> None:
    rel = path.parent.name
    folder = path.parent.relative_to(root).as_posix() if root else rel
    text = path.read_text(encoding="utf-8")

    def at(*keys: str) -> str:
        return f"{folder}/MANIFEST.yaml:{line_of(text, *keys)}"

    try:
        data = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        fail(rel, "M2", f"MANIFEST.yaml unreadable: {exc}\n      Action: correct the YAML at that line.",
             f"{folder}/MANIFEST.yaml:{mark.line + 1 if mark else 1}")
        return
    if not isinstance(data, dict):
        fail(rel, "M2", "MANIFEST.yaml must be a YAML mapping (sections module, commands, docs...).\n"
                        "      Action: rewrite it as a mapping — nstack new-module writes one to copy.",
             f"{folder}/MANIFEST.yaml:1")
        return
    for section, expected_type in SECTIONS.items():
        if data.get(section) is not None and not isinstance(data[section], expected_type):
            fail(rel, "M2", f"section {section}: expected a {TYPES[expected_type]}, "
                            f"found {type(data[section]).__name__}.\n"
                            f"      Action: write {section} as a {TYPES[expected_type]}.", at(section))
            data[section] = expected_type()

    mod = data.get("module") or {}
    for field in ("name", "code_name"):
        if field in mod and not isinstance(mod[field], str):
            fail(rel, "M2", f"module.{field} {mod[field]!r} must be text.\n      Action: write it quoted.",
                 at("module", field))
    owns = (data.get("data") or {}).get("owns")
    if isinstance(owns, list) and not all(isinstance(table, str) for table in owns):
        fail(rel, "M2", "data.owns: every entry names a table, as text.\n"
                        "      Action: write each table's name, quoted.", at("data", "owns"))

    # M2 - required fields
    for field in REQUIRED_FIELDS:
        if not mod.get(field):
            fail(rel, "M2", f"required field missing: module.{field}\n"
                            f"      Action: add {field}: under module:.", at("module", field))

    # M3 - valid values
    lifecycle = mod.get("lifecycle")
    if lifecycle and lifecycle not in LIFECYCLES:
        fail(rel, "M3", f"invalid lifecycle: '{lifecycle}'. Expected one of: {sorted(LIFECYCLES)}\n"
                        "      Action: write one of them.", at("module", "lifecycle"))
    criticality = mod.get("criticality")
    if criticality and criticality not in CRITICALITIES:
        fail(rel, "M3", f"invalid criticality: '{criticality}'. Expected one of: {sorted(CRITICALITIES)}\n"
                        "      Action: write one of them — what each one costs: .nstack/handbook/05-workflow.md §7.",
             at("module", "criticality"))

    # M4 - responsibility in one sentence
    resp = (mod.get("responsibility") or "").strip()
    if resp:
        if resp.count(".") > 1:
            warn(rel, "M4", "responsibility spans several sentences: does the module do two things?")
        if " and " in resp.lower() and len(resp.split()) > 12:
            warn(rel, "M4", f"responsibility contains 'and': is the capability coherent? -> \"{resp}\"")

    # M5 - module deprecation
    if lifecycle == "deprecated":
        dep = mod.get("deprecation")
        dep = dep if isinstance(dep, dict) else {}
        removal = parse_date(dep.get("removal_date"))
        if not removal:
            fail(rel, "M5", "module deprecated without a valid module.deprecation.removal_date (YYYY-MM-DD)\n"
                            "      Action: add deprecation: with removal_date: YYYY-MM-DD under module:.",
                 at("module", "deprecation", "removal_date"))
        elif removal < today:
            fail(rel, "M5", f"removal date passed ({removal}). Permanent intermediate state.\n"
                            "      Action: remove the module, or supersede the decision that deprecated it.",
                 at("module", "deprecation", "removal_date"))

    # M2 - the contract entries the boundaries and the versions are judged on (D36)
    for section, fields in CONTRACT_FIELDS.items():
        for entry in data.get(section) or []:
            if not isinstance(entry, dict):
                continue  # reported below for provides; ignored by the checks that read them
            for field in fields:
                if field in entry and not isinstance(entry[field], str):
                    fail(rel, "M2", f"{section}: {field} {entry[field]!r} must be text.\n"
                                    f"      Action: write it quoted, for example \"v1\".", at(section, field))
            if section == "provides" and entry.get("stability", "experimental") not in STABILITIES:
                fail(rel, "M2", f"provides: stability {entry.get('stability')!r}, expected one of "
                                f"{sorted(STABILITIES)}: a stable or deprecated version is frozen (V1).\n"
                                "      Action: write one of them.", at("provides", "stability"))

    # M6 - deprecation of provided contracts
    for provided in data.get("provides") or []:
        if not isinstance(provided, dict):
            fail(rel, "M2", "entry of provides: expected a mapping (contract, version, stability).\n"
                            "      Action: write the entry as contract:, version: and stability:.", at("provides"))
            continue
        if provided.get("stability") == "deprecated":
            name = f"{provided.get('contract')}@{provided.get('version')}"
            removal = parse_date(provided.get("removal_date"))
            if not removal:
                fail(rel, "M6", f"deprecated contract {name} without a removal_date\n"
                                "      Action: add removal_date: YYYY-MM-DD to that entry of provides.",
                     at("provides", "stability"))
            elif removal < today:
                fail(rel, "M6", f"contract {name}: removal date passed ({removal}).\n"
                                "      Action: finish the contraction (.nstack/handbook/03-contracts.md §4).",
                     at("provides", "removal_date"))

    commands = data.get("commands") or {}
    content = module_content(path.parent)

    # M2 - the responsibility still the template's, once the module holds more than its
    # description: a module is green as created (D33) and says what it does from its first
    # file of code.
    if content and unfilled(resp):
        fail(rel, "M2", f'module.responsibility is still the template\'s: "{resp}"\n'
                        "      Action: one sentence naming the capability this module covers, "
                        "in MANIFEST.yaml (.nstack/handbook/02-modules.md §5).", at("module", "responsibility"))

    # M7 - standard verbs, once there is something to check (D33)
    for verb in REQUIRED_COMMANDS:
        if content and not commands.get(verb):
            fail(rel, "M7", f"standard verb missing: commands.{verb}, and the module holds more "
                            f"than its description ({content[0]}).\n      Action: declare its stack's "
                            "command in the manifest (.nstack/handbook/09-platform.md §2).", at("commands"))

    # M8 - what the criticality requires, read from the matrix of 05-workflow.md §7 and
    # never from a threshold copied here (D67). Each refusal names the value that produced it and
    # what the value below would change, so that the declaration can be judged (P6, D70).
    if assurance.requires(criticality, "runbook"):
        runbook = (data.get("docs") or {}).get("runbook")
        if not runbook or not (path.parent / runbook).is_file():
            declared = (f"criticality={criticality}" if criticality in assurance.CRITICALITIES
                        else f"criticality {criticality!r} is not a value M3 accepts and is "
                             "read as critical, which")
            fail(rel, "M8", f"{declared} requires an existing runbook "
                            "(.nstack/handbook/05-workflow.md §7; what it holds: .nstack/playbooks/operations.md)"
                            f"{_relief(criticality, 'runbook')}\n      Action: declare docs.runbook "
                            "in MANIFEST.yaml and create that file — nstack new-module writes one.",
                 at("docs", "runbook") if "runbook" in (data.get("docs") or {}) else at("docs"))

    # M9 - file envelope
    for expected in ["AGENTS.md", "README.md"]:
        if not (path.parent / expected).is_file():
            fail(rel, "M9", f"envelope file missing: {expected}\n      Action: create it — "
                            "what it holds: .nstack/handbook/02-modules.md.", f"{folder}/{expected}")
    if not (path.parent / "tests").is_dir() and criticality != "prototype":
        fail(rel, "M9", "tests/ folder missing\n      Action: create it, with the module's first test.",
             f"{folder}/tests/")

    # M10 - a user-visible surface declared: it decides the test sheet (.nstack/handbook/05-workflow.md §7)
    if not isinstance(mod.get("user_facing"), bool):
        fail(rel, "M10", "module.user_facing must be true or false: does a user see this module? "
                         "true requires a test sheet on its pull requests from standard up "
                         "(.nstack/handbook/05-workflow.md §7)\n"
                         "      Action: write user_facing: true or false under module:.",
             at("module", "user_facing"))


def comparator_owed(root: Path, manifests: list[Path]) -> None:
    """V1, said when it can still be met: once a contract is consumed, a change to it is
    refused unless the contracts module's merged comparator proves it compatible — a
    corrected example as much as a renamed field."""
    folder = root / "contracts" / "MANIFEST.yaml"
    if not folder.is_file():
        return
    try:
        commands = (yaml.safe_load(folder.read_text(encoding="utf-8")) or {}).get("commands") or {}
    except yaml.YAMLError:
        return
    if not isinstance(commands, dict) or commands.get("compat"):
        return
    consumers = []
    for manifest in manifests:
        try:
            data = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        if contract_entries(data, "consumes"):
            consumers.append(manifest.parent.relative_to(root).as_posix())
    if consumers:
        warn("contracts", "V1", f"contracts are consumed ({', '.join(sorted(consumers))}) and "
                                "contracts/MANIFEST.yaml declares no commands.compat: from now on a change "
                                "to a consumed version — a corrected example as much as a renamed field — "
                                "is refused. Declare the comparator first, in a pull request of its own "
                                "(.nstack/handbook/03-contracts.md §3).")


EVIDENCE_LEVELS = ("warning", "error")
DECLARED_KEYS = {"pattern", "level", "scenario"}


def declared_evidence(manifests: list[Path], root: Path) -> None:
    """M12: what a module's end-to-end scenarios provoke is declared so that it checks something —
    a pattern that compiles and does not accept every line, a level, the scenario."""
    for manifest in manifests:
        text = manifest.read_text(encoding="utf-8")
        try:
            data = yaml.safe_load(text) or {}
        except yaml.YAMLError:
            continue  # M2 says it
        section = data.get("evidence") if isinstance(data, dict) else None
        if not isinstance(section, dict):
            continue  # absent, or not a mapping: M2 says it
        name, at = manifest.parent.name, f"{manifest.relative_to(root).as_posix()}:{line_of(text, 'evidence')}"
        action = "      Action: evidence.provoked — a list of {pattern, level: warning|error, scenario} (.nstack/playbooks/tests.md)."
        for key in sorted(set(section) - {"provoked", "levels", "sealed", "quarantined"}):
            fail(name, "M12", f"evidence has an unknown key '{key}': it declares nothing.\n{action}", at)
        provoked = section.get("provoked", [])
        if not isinstance(provoked, list):
            fail(name, "M12", f"evidence.provoked must be a list.\n{action}", at)
            provoked = []
        for item in provoked:
            if not isinstance(item, dict) or set(item) != DECLARED_KEYS:
                fail(name, "M12", f"each declaration holds exactly pattern, level and scenario: {item!r}.\n{action}", at)
                continue
            if not isinstance(item["pattern"], str):
                fail(name, "M12", f"pattern {item['pattern']!r} must be text, a regular expression.\n{action}", at)
                continue
            try:
                compiled = re.compile(item["pattern"])
            except re.error as error:
                fail(name, "M12", f"pattern {item['pattern']!r} does not compile ({error}).\n{action}", at)
                continue
            if compiled.search(""):
                fail(name, "M12", f"pattern {item['pattern']!r} matches an empty line: it would accept every line, "
                                  f"and check nothing.\n{action}", at)
            if item["level"] not in EVIDENCE_LEVELS:
                fail(name, "M12", f"level {item['level']!r}: warning or error.\n{action}", at)
            if not isinstance(item["scenario"], str) or not item["scenario"].strip():
                fail(name, "M12", f"the declaration of {item['pattern']!r} names no scenario: say which provokes it.\n{action}", at)
        if "sealed" in section and not isinstance(section["sealed"], bool):
            fail(name, "M12", "evidence.sealed must be true or false: true when the module's end-to-end run shares "
                              "nothing with another run — session, devices, ports, files it writes, processes —, stays under the "
                              "user's kernel limits and passes whatever the machine's load.\n      Action: evidence.sealed: true or false, or no key: the run then waits "
                              "its turn (.nstack/playbooks/tests.md).", at)
        if "levels" in section and not isinstance(section["levels"], str):
            fail(name, "M12", "evidence.levels must be text, a regular expression.\n"
                              "      Action: an expression whose group named level captures the line's level word.", at)
        elif "levels" in section:
            try:
                levels = re.compile(section["levels"])
                if "level" not in levels.groupindex:
                    fail(name, "M12", "evidence.levels needs a group named level: (?P<level>…).\n"
                                      "      Action: an expression whose group named level captures the line's level word.", at)
            except re.error as error:
                fail(name, "M12", f"evidence.levels does not compile ({error}).\n"
                                  "      Action: a Python regular expression with a group named level.", at)


QUARANTINE_KEYS = ("test", "issue", "owner", "until")
QUARANTINE_DAYS = 30  # PDR-0029 §3.3: an entry's until at most this many days after the commit that sets it


def _set_on(root: Path, manifest: Path, line: int, today: datetime.date) -> datetime.date | None:
    """The day the commit that last wrote `line` of the manifest was made — its committer's date —,
    today when no commit wrote it yet (the tree's change), None when git cannot say: no repository
    (an archive), or a shallow clone whose cut commit stands for the history it does not hold."""
    inside = subprocess.run(["git", "rev-parse", "--git-path", "shallow"], cwd=root, capture_output=True, text=True)
    if inside.returncode != 0:
        return None
    blamed = subprocess.run(["git", "blame", "--porcelain", "-L", f"{line},{line}", "--",
                             manifest.relative_to(root).as_posix()], cwd=root, capture_output=True, text=True)
    if blamed.returncode != 0 or blamed.stdout.startswith("0" * 40):
        return today  # not tracked, or changed and not committed
    commit = blamed.stdout.split(maxsplit=1)[0]
    shallow = root / inside.stdout.strip()
    if shallow.is_file() and commit in shallow.read_text(encoding="utf-8").split():
        return None
    stamp = next((row.split()[1] for row in blamed.stdout.splitlines() if row.startswith("committer-time ")), None)
    return datetime.datetime.fromtimestamp(int(stamp), datetime.timezone.utc).date() if stamp else None


def _until_lines(text: str) -> dict[int, int]:
    """The line of each quarantine entry's `until` value, by the entry's position."""
    try:
        node = yaml.compose(text)
    except yaml.YAMLError:
        return {}
    lines: dict[int, int] = {}

    def value(mapping, key):
        if isinstance(mapping, yaml.MappingNode):
            return next((v for k, v in mapping.value if isinstance(k, yaml.ScalarNode) and k.value == key), None)
        return None

    entries = value(value(node, "evidence"), "quarantined")
    for index, entry in enumerate(entries.value if isinstance(entries, yaml.SequenceNode) else []):
        until = value(entry, "until")
        if until is not None:
            lines[index] = until.start_mark.line + 1
    return lines


def quarantined(root: Path, manifests: list[Path] | None = None) -> list[dict]:
    """The quarantine entries M14 reads, well formed or not as far as their fields are readable:
    {module, test, issue, owner, until (a date or None)}. The plan and attest read them; M14 judges them."""
    found = []
    for manifest in find_manifests(root) if manifests is None else manifests:
        text = manifest.read_text(encoding="utf-8")
        try:
            data = yaml.safe_load(text) or {}
        except yaml.YAMLError:
            continue
        section = data.get("evidence") if isinstance(data, dict) else None
        entries = section.get("quarantined") if isinstance(section, dict) else None
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict):
                found.append({"module": manifest.parent.name, **{key: entry.get(key) for key in QUARANTINE_KEYS},
                              "until": parse_date(entry.get("until"))})
    return found


def past_due(root: Path, today: datetime.date) -> list[dict]:
    """The quarantine entries whose `until` is behind today: never silent (PDR-0029 §3.3)."""
    return [entry for entry in quarantined(root) if entry["until"] is not None and entry["until"] < today]


def quarantine(manifests: list[Path], root: Path, today: datetime.date) -> None:
    """M14: a quarantined test names itself, its issue, its owner and a date within 30 days of the
    commit that sets it; past that date it is said, with its owner, on every run (PDR-0029 §3.3)."""
    action = ("      Action: evidence.quarantined — a list of {test, issue, owner, until}, until at most "
              f"{QUARANTINE_DAYS} days after the commit that sets it (.nstack/playbooks/tests.md §5).")
    for manifest in manifests:
        text = manifest.read_text(encoding="utf-8")
        try:
            data = yaml.safe_load(text) or {}
        except yaml.YAMLError:
            continue  # M2 says it
        section = data.get("evidence") if isinstance(data, dict) else None
        if not isinstance(section, dict) or "quarantined" not in section:
            continue
        name, rel = manifest.parent.name, manifest.relative_to(root).as_posix()
        entries = section["quarantined"]
        if not isinstance(entries, list):
            fail(name, "M14", f"evidence.quarantined must be a list.\n{action}", f"{rel}:{line_of(text, 'evidence', 'quarantined')}")
            continue
        lines = _until_lines(text)
        for index, entry in enumerate(entries):
            at = f"{rel}:{lines.get(index, line_of(text, 'evidence', 'quarantined'))}"
            if not isinstance(entry, dict):
                fail(name, "M14", f"a quarantine entry is a mapping of test, issue, owner and until: {entry!r}.\n{action}", at)
                continue
            for key in sorted(set(entry) - set(QUARANTINE_KEYS), key=str):
                fail(name, "M14", f"a quarantine entry has an unknown key '{key}'.\n{action}", at)
            missing = [key for key in QUARANTINE_KEYS[:3] if not isinstance(entry.get(key), str) or not entry[key].strip()]
            shown = entry.get("test") if isinstance(entry.get("test"), str) and entry["test"].strip() else f"entry {index + 1}"
            if missing:
                fail(name, "M14", f"the quarantine of {shown!s} names no {', no '.join(missing)}: a quarantined test is "
                                  "owned, tracked and dated, or it never comes back.\n" + action, at)
            until = parse_date(entry.get("until"))
            if until is None:
                fail(name, "M14", f"the quarantine of {shown!s} has no until, a date YYYY-MM-DD.\n{action}", at)
                continue
            set_on = _set_on(root, manifest, lines.get(index, 0), today) if index in lines else today
            # Unknown, the day it was set is at the latest today: beyond a month from today is beyond a month from it.
            if until > (set_on or today) + datetime.timedelta(days=QUARANTINE_DAYS):
                fail(name, "M14", f"the quarantine of {shown!s} runs until {until}, more than {QUARANTINE_DAYS} days after "
                                  f"{set_on or today}, {'the day it was set' if set_on else 'today'}: a quarantine is "
                                  f"renewed, never left open.\n{action}", at)
            elif set_on is not None and until < set_on:
                fail(name, "M14", f"the quarantine of {shown!s} ended on {until}, before {set_on}, the day it was set.\n{action}", at)
            elif until < today:
                owner = entry.get("owner") if isinstance(entry.get("owner"), str) else "no owner"
                warn(name, "M14", f"the quarantine of {shown!s} is past due since {until} — {owner}, "
                                  f"{entry.get('issue') or 'no issue'}: the test is skipped and nobody runs it. "
                                  f"The cycle cannot close while it is (C12).\n      Action: fix the test and remove "
                                  f"the entry, or renew it: a new until within {QUARANTINE_DAYS} days ({at}).")


def assembled(manifests: list[Path], root: Path) -> None:
    """M11: what a module's release assembles — other modules' artefacts — names them, and never
    leads back to the module itself: `nstack release` runs each after what it assembles."""
    wants: dict[str, list[str]] = {}
    places: dict[str, str] = {}
    for manifest in manifests:
        text = manifest.read_text(encoding="utf-8")
        places[manifest.parent.name] = f"{manifest.relative_to(root).as_posix()}:{line_of(text, 'assembles')}"
        try:
            data = yaml.safe_load(text) or {}
        except yaml.YAMLError:
            continue  # M2 says it
        listed = data.get("assembles") if isinstance(data, dict) else None
        if listed is None:
            continue
        name = manifest.parent.name
        if not isinstance(listed, list) or not all(isinstance(other, str) for other in listed):
            fail(name, "M11", "assembles must be a list of module names.\n"
                              "      Action: assembles: [<module>, …] — the modules whose release artefacts this one's release reads.",
                 places[name])
            continue
        wants[name] = listed
    known = {manifest.parent.name for manifest in manifests}
    for name, listed in wants.items():
        for other in listed:
            if other == name or other not in known:
                fail(name, "M11", f"assembles '{other}', " + ("itself" if other == name else "a module that does not exist") + ".\n"
                                  "      Action: name another module of this project, or remove the entry (.nstack/handbook/09-platform.md §2).",
                     places[name])

    def back(name: str, path: list[str]) -> list[str] | None:
        for other in wants.get(name, []):
            if other == path[0]:
                return path + [other]
            if other not in path and (found := back(other, path + [other])):
                return found
        return None

    seen: set[frozenset[str]] = set()
    for name in sorted(wants):
        loop = back(name, [name])
        if loop and frozenset(loop) not in seen:
            seen.add(frozenset(loop))
            fail(name, "M11", f"releases that wait for each other: {' → '.join(loop)}.\n"
                              "      Action: one of them stops assembling the other.", places[name])


def kept_for_a_human(root: Path) -> None:
    """M13: where another agent approves, what a human must approve is named in the
    code owners file. The forge reads that file from the base branch, so a pull request raising a
    module's criticality without its line would be approved by an agent: refused here, in CI."""
    from napkinstack import owners
    from napkinstack.project import answer, ownership

    if answer(root, "approval") != "agent":
        return
    path = ownership(root)
    shown = path.relative_to(root).as_posix()
    action = ("Action: end each on a line `/<path>  @<owner>`, the owner a team of people, in this pull request "
              "(.nstack/handbook/07-governance.md §7).")
    if not path.is_file():
        fail("code owners", "M13", f"{shown} missing: on approval agent, nothing keeps a change for a human.\n      {action}")
        return
    default, missing = owners.unowned(root, path.read_text(encoding="utf-8"))
    if default:
        fail("code owners", "M13", f"{shown} names a default owner: on approval agent, no change is left "
                                   "for another agent.\n      Action: remove the `*` rule.")
    for kept in missing:
        fail("code owners", "M13", f"{shown} ends `{kept}` on no owner: on approval agent, a human "
                                   f"approves it.\n      {action}")


def run(root: Path) -> int:
    failures.clear()
    warnings.clear()
    today = datetime.date.today()
    manifests = find_manifests(root)
    orphans = find_orphans(root)
    kept_for_a_human(root)
    if not manifests and not orphans and not failures:
        print("No MANIFEST.yaml found. Nothing to validate.")
        return 0
    for orphan in orphans:
        fail(orphan.name, "M1", f"{orphan.relative_to(root)}/ has no MANIFEST.yaml. "
                                "Action: create it, or create the module with nstack new-module.")

    for manifest in manifests:
        check_manifest(manifest, today, root)
    assembled(manifests, root)
    declared_evidence(manifests, root)
    quarantine(manifests, root, today)
    comparator_owed(root, manifests)

    print(f"Manifests checked: {len(manifests)}")
    for w in warnings:
        print(f"  WARNING {w}")
    for f in failures:
        print(f"  FAIL {f}")

    if failures:
        print(f"\n{len(failures)} violation(s). See .nstack/handbook/02-modules.md and .nstack/handbook/07-governance.md.")
        return 1
    print("Manifests: compliant.")
    return 0


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()))
