"""
An existing project adopted, not rebuilt (PDR-0027, ADR-0012): `nstack adopt start`, `import`, `check`.

The source is read, never written: its history is cloned, its files copied, and a command of
its own runs only in a scratch copy. `start` creates the project and records the source and the
commit it is read at — or, with no history, the date and its tree's hash. `import` brings one
module of the decided cut into `modules/<name>/` on the local `main`, before its first push — a
pull request's squash (G15) would flatten the history — with its history (git filter-repo) or as
one commit, and commits a lock: every file's digest and, with a command, its output's. `check`
compares the module with its lock, in `Module checks`, until the context pull request deletes it.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

FORM = Path(".nstack") / "forms" / "adoption.md"
ADOPTION = Path("docs") / "project" / "adoption.md"
LOCKS = Path("docs") / "project" / "adoption"
URL = re.compile(r"^(?:[a-z+]+://|[\w.-]+@[\w.-]+:)")
COMMIT = re.compile(r"[0-9a-f]{40}")
TREE = re.compile(r"\d{4}-\d{2}-\d{2} sha256:(?P<hash>[0-9a-f]{64})")
ANONYMOUS = {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "", "SSH_ASKPASS": "", "GIT_OPTIONAL_LOCKS": "0"}  # no index refresh


def _git(where: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-c", "credential.helper=", *args], cwd=where, capture_output=True, text=True,
                          env={**os.environ, **ANONYMOUS, **(env or {})})


def _files(folder: Path) -> list[Path]:
    """The files `find . -type f -not -path './.git/*'` lists, relative: a link is no file."""
    found = []
    for top, dirs, names in os.walk(folder):
        if Path(top) == folder and ".git" in dirs:
            dirs.remove(".git")
        found += [Path(top, name).relative_to(folder) for name in names if not Path(top, name).is_symlink()]
    return sorted(found, key=lambda path: f"./{path.as_posix()}".encode())


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_hash(folder: Path) -> str:
    """The playbook's hash, `sha256sum` of each file sorted, hashed — computed here, so a name
    with a space is read as one name, which `xargs` splits."""
    lines = "".join(f"{_digest(folder / path)}  ./{path.as_posix()}\n" for path in _files(folder))
    return hashlib.sha256(lines.encode()).hexdigest()


def digests(folder: Path) -> dict[str, str]:
    return {path.as_posix(): _digest(folder / path) for path in _files(folder)}


def _agent_session(command: str, session: str | None) -> bool:
    """As `nstack update` (#533): an agent's commit names its session, or pr-check's T2 refuses it."""
    if os.environ.get("NSTACK_AGENT") and not session:
        print(f"FAIL [adopt {command}] an agent's run (NSTACK_AGENT={os.environ['NSTACK_AGENT']}) commits: its commit "
              "must name the session.\n      Action: run it again with --session <this session>.")
        return False
    return True


def _message(subject: str, body: str, session: str | None) -> str:
    return f"{subject}\n\n{body}" + (f"\n\nAgent-Session: {session}" if session else "")


def _read_source(source: str) -> tuple[str, Path | None] | str:
    """(read_at, folder) of a source; a refusal's text otherwise. A URL's folder is None."""
    if source.startswith("file:") or re.match(r"^[a-z+]+://[^/@]*@", source):
        return (f"{source.split('@')[-1]} is a local path or carries a credential, and the address is recorded in the "
                "project.\n      Action: give a folder as a path, or a public repository's address with no credential.")
    if URL.match(source):
        heads = _git(Path.cwd(), "ls-remote", source, "HEAD")
        commit = heads.stdout.split()[0] if heads.returncode == 0 and heads.stdout.split() else ""
        if not COMMIT.fullmatch(commit):
            return (f"{source} answered no HEAD, read anonymously: {heads.stderr.strip() or 'empty'}.\n"
                    "      Action: give a public repository's address, or a clone of it on this workstation.")
        return commit, None
    folder = Path(source).expanduser().resolve()
    if not folder.is_dir():
        return (f"{source} is no folder on this workstation, nor a repository's address.\n      Action: give a folder that exists "
                "here, or a public repository's address.")
    top = _git(folder, "rev-parse", "--show-toplevel")
    if "dubious ownership" in top.stderr:
        return (f"{source} is a repository git refuses to read: {top.stderr.strip().splitlines()[0]}\n"
                "      Action: read it from a clone of your own: its history would otherwise be lost.")
    if top.returncode == 0:
        if Path(top.stdout.strip()).resolve() != folder:
            return (f"{source} is inside the repository {top.stdout.strip()}.\n      Action: give the repository's root; "
                    "nstack adopt import --from picks the folder of each module.")
        if _git(folder, "status", "--porcelain").stdout.strip():
            return (f"{source} has uncommitted changes: they are at no commit, and the import reads one.\n"
                    "      Action: whoever owns the source commits or sets them aside there; nstack never writes it.")
        head = _git(folder, "rev-parse", "HEAD")
        if head.returncode:
            return (f"{source} is a repository with no commit: {head.stderr.strip()}.\n      Action: whoever owns the source "
                    "commits there; nstack never writes it.")
        return head.stdout.strip(), folder
    return f"{datetime.date.today().isoformat()} sha256:{tree_hash(folder)}", folder


def where(folder: Path, project: Path) -> str:
    """Where the project's tracked files say a source folder lies: relative to the project, as a
    sibling is; by its name alone when the path would climb to the root and name a home (H1)."""
    if Path(os.path.commonpath([folder, project])) == Path(folder.anchor):
        return folder.name
    return os.path.relpath(folder, project)


def _set(text: str, key: str, value: str) -> str:
    return re.sub(rf"^{key}:[^#\n]*?(\s+#[^\n]*)?$", lambda m: f"{key}: {json.dumps(value)}{m.group(1) or ''}",
                  text, count=1, flags=re.M)


def start(source: str, destination: Path, answers: dict, template: str, ref: str, session: str | None) -> int:
    from napkinstack import project

    if not _agent_session("start", session):
        return 1
    read = _read_source(source)
    if isinstance(read, str):
        print(f"FAIL [adopt start] {read}")
        return 1
    read_at, folder = read
    destination = destination.expanduser().resolve()
    if folder is not None and destination.is_relative_to(folder):
        print(f"FAIL [adopt start] {destination} is inside the source: the source is never written.\n"
              "      Action: create the project beside it.")
        return 1
    if project.init(destination, answers, template, ref):
        return 1
    recorded = source if folder is None else where(folder, destination)
    if folder is not None and recorded == folder.name:
        print(f"WARNING [adopt start] the source and the project share no folder but the root: the source is "
              f"recorded by its name alone, {recorded} (H1).\n      Action: give where it lies with "
              "nstack adopt import --source.")
    text = (destination / FORM).read_text(encoding="utf-8")
    (destination / ADOPTION).parent.mkdir(parents=True, exist_ok=True)
    (destination / ADOPTION).write_text(_set(_set(text, "source", recorded), "read_at", read_at), encoding="utf-8")
    for args in (("add", str(ADOPTION)),
                 ("commit", "--quiet", "--message", _message(f"Adoption started: {recorded}, read at {read_at}",
                                                             "The source is read, never written (.nstack/playbooks/adoption.md).",
                                                             session))):
        done = _git(destination, *args)
        if done.returncode:
            print(f"FAIL [adopt start] git {args[0]}: {done.stderr.strip()}\n      Action: the project is created, its adoption "
                  f"not committed: fix what git names, then in {destination} git add and commit "
                  f"{ADOPTION.as_posix()}, an agent with its Agent-Session: line; do not start again.")
            return 1
    print(f"\nAdoption started: source {recorded}, read at {read_at}, recorded in {ADOPTION.as_posix()}.\n"
          "Next: your agent runs .nstack/playbooks/adoption.md — study, interview, proposal — then, once the "
          "decider has decided the cut, nstack adopt import for each module, before main's first push.")
    return 0


def _front(root: Path) -> dict:
    text = (root / ADOPTION).read_text(encoding="utf-8")
    parts = text.split("---", 2)
    return (yaml.safe_load(parts[1]) or {}) if len(parts) == 3 else {}


def _pushed(root: Path) -> str | None:
    """Why the import cannot land: once main is on a remote, it lands by a pull request, and its
    squash (G15) flattens the history the import brings."""
    if _git(root, "for-each-ref", "--count=1", "refs/remotes").stdout.strip():
        return ("the project has been pushed or fetched: an import now lands by a pull request, whose squash "
                "(G15) flattens the history it brings.\n      Action: import before main's first push.")
    if _git(root, "status", "--porcelain", "--untracked-files=all").stdout.strip():
        return "the working tree holds changes.\n      Action: commit or set them aside first."
    return None


def _copy(source: Path, target: Path) -> None:
    shutil.copytree(source, target, symlinks=True,
                    ignore=lambda folder, names: [".git"] if Path(folder) == source else [])


def _run_output(tree: Path, inner: Path, command: str, scratch: Path, label: str) -> dict[str, str] | str:
    """The digests of what `command` writes in NSTACK_OUTPUT, run in the module's folder `inner` of
    a scratch copy of its whole `tree`: a build reading a file outside its folder (`../../AGENTS.md`)
    reads the one its side holds, as the release would, and the difference shows in the output."""
    run, out = scratch / f"{label}-run", scratch / f"{label}-output"
    _copy(tree, run)
    out.mkdir()
    done = subprocess.run(command, shell=True, cwd=run / inner, env={**os.environ, "NSTACK_OUTPUT": str(out)},
                          capture_output=True, text=True)
    if done.returncode:
        return f"`{command}` exited {done.returncode} on the {label}:\n{(done.stdout + done.stderr).strip()[-2000:]}"
    return digests(out)


def _project_tree(root: Path, name: str, files: list[str], scratch: Path) -> Path:
    """The project's tree as CI's clean checkout holds it — its tracked files, an untracked one is
    no input — with `modules/<name>` reduced to the locked files: the description is no input."""
    tree, prefix = scratch / "project", f"modules/{name}/"
    listed = _git(root, "ls-files", "-z", "--cached").stdout.split("\0")
    for relative in [r for r in dict.fromkeys(listed) if r and not r.startswith(prefix)] + [prefix + f for f in files]:
        if (root / relative).is_file() or (root / relative).is_symlink():
            (tree / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / relative, tree / relative, follow_symlinks=False)
    tree.mkdir(exist_ok=True)
    return tree


def _undecided(front: dict) -> str | None:
    """Why the cut is not yet the decider's, if it is not: the decision go, by one named person, dated."""
    from napkinstack.fitness.plan import DECIDER, as_date

    decider = str(front.get("decider") or "").strip()
    if str(front.get("decision") or "").strip() != "go":
        return f"the decision is '{front.get('decision') or ''}', not go: nothing is imported before the decider's go."
    if not DECIDER.fullmatch(decider):
        return f"decider '{decider}': expected one person's GitHub handle, for example @alice."
    if as_date(front.get("decided_on")) is None:
        return f"decided_on '{front.get('decided_on') or ''}': the go is dated, YYYY-MM-DD."
    return None


def import_module(root: Path, name: str, from_: str, owner: str, criticality: str, user_facing: bool,
                  output: str | None, source_override: str | None, session: str | None,
                  accept: dict[str, str] | None = None) -> int:
    from napkinstack import modules

    if not _agent_session("import", session):
        return 1
    if accept and not output:
        print("FAIL [adopt import] --accept names a difference of the output: it needs --output.")
        return 1
    if not (root / ADOPTION).is_file():
        print(f"FAIL [adopt import] no {ADOPTION.as_posix()}: the project was not started by nstack adopt start.\n"
              "      Action: run this in the project nstack adopt start created, or start one with it; in a project that "
              "exists and was never pushed, copy .nstack/forms/adoption.md there to docs/project/adoption.md and fill it in "
              "first (.nstack/playbooks/adoption.md).")
        return 1
    from napkinstack.fitness.plan import read_front_matter

    front, why = read_front_matter(root / ADOPTION)
    if front is None:
        print(f"FAIL [adopt import] {ADOPTION.as_posix()}: {why.partition(chr(10) + '      Action:')[0].rstrip('.')}.\n"
              "      Action: correct it there; quote a value opening with @, as \"@alice\".")
        return 1
    recorded, read_at = str(front.get("source") or ""), str(front.get("read_at") or "")
    if why := _undecided(front):
        print(f"FAIL [adopt import] {why}\n      Action: the decider decides the cut at stage 3 of "
              f".nstack/playbooks/adoption.md; record decision, decider and decided_on in {ADOPTION.as_posix()}.")
        return 1
    from napkinstack.fitness.plan import open_assumptions

    if left := open_assumptions((root / ADOPTION).read_text(encoding="utf-8")):
        print(f"FAIL [adopt import] the go leaves {', '.join(left)} unsettled: a go holds no unconfirmed assumption."
              "\n      Action: settle each by an answer of the interview, 'not known' "
              "included, or the intent file cited (Settled by), or the decision is "
              "clarify (.nstack/playbooks/adoption.md, stage 3).")
        return 1
    if not modules.NAME.fullmatch(name):
        print(f"FAIL [adopt import] invalid name '{name}': kebab-case expected, for example billing.")
        return 1
    if (root / "modules" / name).exists():
        print(f"FAIL [adopt import] modules/{name} already exists.\n      Action: if it is this module, already "
              "imported, nothing is left to import: nstack adopt check compares it; otherwise ask the decider for another name.")
        return 1
    if why := _pushed(root):
        print(f"FAIL [adopt import] {why}")
        return 1
    given = source_override or recorded
    remote = bool(URL.match(given))
    source = None if remote else (root / given).resolve() if not Path(given).is_absolute() else Path(given)
    if source is not None and not source.is_dir():
        print(f"FAIL [adopt import] the source {given} is not on this workstation.\n"
              "      Action: give where it lies here with --source.")
        return 1
    inner = Path(from_)
    if inner.is_absolute() or ".." in inner.parts:
        print(f"FAIL [adopt import] --from {from_} is a folder of the source, relative to its root.")
        return 1
    with tempfile.TemporaryDirectory(prefix="nstack-adopt-") as temporary:
        scratch = Path(temporary)
        tree = scratch / "tree"
        if COMMIT.fullmatch(read_at):
            work = scratch / "clone"
            cloned = _git(scratch, "clone", "--quiet", "--no-checkout", *(() if remote else ("--no-local",)),
                          given if remote else str(source), str(work))
            if cloned.returncode or _git(work, "update-ref", "refs/heads/nstack-adopt", read_at).returncode:
                print(f"FAIL [adopt import] {given} could not be read at {read_at}: {cloned.stderr.strip()}\n"
                      "      Action: give the source the study read with --source.")
                return 1
            tree.mkdir()
            checked = _git(work, f"--work-tree={tree}", "checkout", "refs/heads/nstack-adopt", "--", "." if output else from_)
            if checked.returncode or not (tree / inner).is_dir():
                print(f"FAIL [adopt import] {from_} is not in the source at {read_at}"
                      + (f": {checked.stderr.strip()}" if checked.stderr.strip() else ".")
                      + "\n      Action: give --from a folder of the source, relative to its root, as it was when the study read it.")
                return 1
        elif match := TREE.fullmatch(read_at):
            if (now := tree_hash(source)) != match["hash"]:
                print(f"FAIL [adopt import] the source's tree changed since the study read it: sha256:{now}, "
                      f"recorded sha256:{match['hash']}.\n      Action: study it again and record the new read_at, "
                      "or give the folder that was read with --source.")
                return 1
            if not (source / inner).is_dir():
                print(f"FAIL [adopt import] {from_} is no folder of the source.\n      Action: give --from a folder "
                      "of the source, relative to its root.")
                return 1
            _copy(source, tree)
        else:
            print(f"FAIL [adopt import] read_at in {ADOPTION.as_posix()} is neither a commit nor a date and tree hash: "
                  f"'{read_at}'.\n      Action: put back the last valid value, a full commit or a date and sha256:<hash>, from the file's history.")
            return 1
        module_files = tree / inner
        files = digests(module_files)
        if not files:
            print(f"FAIL [adopt import] {from_} holds no file in the source.\n      Action: give --from the folder "
                  "that holds the module's code.")
            return 1
        if "MANIFEST.yaml" in files:
            print(f"FAIL [adopt import] {from_}/MANIFEST.yaml exists in the source: the folder is a module already, and "
                  "the description would overwrite it.\n      Action: ask the decider; adopt it as it is, by hand.")
            return 1
        if nested := sorted(str(p.relative_to(module_files).parent) for p in module_files.rglob(".git")
                            if p.parent != module_files):
            print(f"FAIL [adopt import] {from_} holds a repository of its own: {', '.join(nested)}.\n"
                  "      Action: adopt it as a source of its own, or leave it out of the cut.")
            return 1
        produced = _run_output(tree, inner, output, scratch, "source") if output else None
        if isinstance(produced, str):
            print(f"FAIL [adopt import] {produced}\n      Action: correct the arguments the build is called with, never "
                  "its content; when that is not enough, ask the decider (.nstack/playbooks/adoption.md, stage 4).")
            return 1
        target = f"modules/{name}"
        before = _git(root, "rev-parse", "HEAD").stdout.strip()
        if COMMIT.fullmatch(read_at):
            paths = (["--to-subdirectory-filter", f"{target}/"] if inner == Path(".")
                     else ["--path", f"{inner.as_posix()}/", "--path-rename", f"{inner.as_posix()}/:{target}/"])
            rewritten = subprocess.run([sys.executable, "-m", "git_filter_repo", "--quiet", "--force",
                                        "--refs", "refs/heads/nstack-adopt", *paths],
                                       cwd=work, capture_output=True, text=True)
            fetched = _git(root, "fetch", "--quiet", "--no-tags", str(work), "refs/heads/nstack-adopt")
            if rewritten.returncode or fetched.returncode:
                print(f"FAIL [adopt import] the history could not be rewritten: "
                      f"{(rewritten.stderr + fetched.stderr).strip()}\n      Action: fix what git names, then import "
                      "again: the project is unchanged.")
                return 1
            landed = _git(root, "merge", "--quiet", "--no-verify", "--allow-unrelated-histories", "--no-ff",
                          "--message", _message(f"Import {target} from {recorded} at {read_at[:12]}, with its history",
                                                f"{from_} of the source, unchanged.", session),
                          "FETCH_HEAD")
        else:
            _copy(module_files, root / target)
            # Taken as bytes: a .gitattributes of the project's or the source's would normalise them,
            # and a fresh clone would differ from the source (text=auto on a CRLF file).
            attributes = Path(_git(root, "rev-parse", "--git-path", "info/attributes").stdout.strip())
            attributes = attributes if attributes.is_absolute() else root / attributes
            kept = attributes.read_text(encoding="utf-8") if attributes.is_file() else None
            attributes.parent.mkdir(parents=True, exist_ok=True)
            attributes.write_text(f"/{target}/** -text -filter -ident\n", encoding="utf-8")
            added = _git(root, "add", "--force", target)
            attributes.write_text(kept, encoding="utf-8") if kept is not None else attributes.unlink()
            landed = added if added.returncode else _git(root, "commit", "--quiet", "--no-verify", "--message",
                          _message(f"Import {target} from {recorded}, read {read_at}",
                                   f"{from_} of the source, unchanged, with no history: it had none.",
                                   session))
        if landed.returncode:
            print(f"FAIL [adopt import] the import did not land: {(landed.stdout + landed.stderr).strip()}"
                  "\n      Action: fix what git names, then import again.")
            return _undo(root, before)
    if modules.create(root, name, owner, criticality, user_facing, beside=True):
        return _undo(root, before)
    lock = {"module": name, "source": recorded, "read_at": read_at, "from": inner.as_posix(), "files": files}
    if output:
        lock.update(output_command=output, output=produced)
    if accept:
        lock["output_accepted"] = dict(sorted(accept.items()))
    (root / LOCKS).mkdir(parents=True, exist_ok=True)
    (root / LOCKS / f"{name}.yaml").write_text(
        "# The equivalence lock of an adoption (.nstack/playbooks/adoption.md): nstack adopt check compares the module with it.\n"
        "# Deleted by the context pull request, once the decider retires the source.\n"
        + yaml.safe_dump(lock, sort_keys=False, allow_unicode=True), encoding="utf-8")
    if failed := check(root, name, quiet=True):
        return _undo(root, before)
    _git(root, "add", "--all")
    described = _git(root, "commit", "--quiet", "--no-verify", "--message",
                     _message(f"Module {name}: its description, and the lock of its import",
                              "Written beside the imported code, which is unchanged.", session))
    if described.returncode:
        print(f"FAIL [adopt import] the description did not commit: {(described.stdout + described.stderr).strip()}"
              "\n      Action: fix what git names, then import again.")
        return _undo(root, before)
    print(f"\nImported: {target}, {len(files)} files unchanged" + (", output locked" if output else "")
          + f", lock in {(LOCKS / f'{name}.yaml').as_posix()}; nstack adopt check passes.\n"
          f"Next, before main's first push: in {target}/MANIFEST.yaml, commands.check and commands.test (fitness M7) "
          "and module.responsibility, the proposal's sentence (M2); the other modules of the cut; the module map in "
          "modules/README.md, from the proposal's cut (C8); nstack fitness green. Then the first push — Module "
          "checks runs the check there.")
    return 0


def _undo(root: Path, before: str) -> int:
    """A refused import leaves the project as it was: main, a fresh project's, back at `before`."""
    _git(root, "reset", "--quiet", "--hard", before)
    _git(root, "clean", "--quiet", "-d", "--force")
    print(f"      The project is back at {before[:12]}: nothing of the import was kept.")
    return 1


def check(root: Path, module: str | None = None, quiet: bool = False) -> int:
    folder = root / LOCKS
    locks = sorted(folder.glob("*.yaml")) if folder.is_dir() else []
    if module:  # the module the lock names, as compared below
        locks = [lock for lock in locks if str((yaml.safe_load(lock.read_text(encoding="utf-8")) or {})
                                               .get("module") or lock.stem) == module]
    if not locks:
        if not quiet and not module:
            print("No adoption lock: nothing to compare.")
        return 0
    failed = []
    for path in locks:
        lock = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        name = str(lock.get("module") or path.stem)
        target = root / "modules" / name
        differences = []
        for relative, digest in (lock.get("files") or {}).items():
            file_ = target / relative
            if not file_.is_file() or file_.is_symlink():
                differences.append(f"missing: modules/{name}/{relative}")
            elif _digest(file_) != digest:
                differences.append(f"changed: modules/{name}/{relative}")
        accepted, excused = lock.get("output_accepted") or {}, []
        if lock.get("output_command") and not differences:
            with tempfile.TemporaryDirectory(prefix="nstack-adopt-") as temporary:
                files = list(lock.get("files") or {})
                produced = _run_output(_project_tree(root, name, files, Path(temporary)), Path("modules") / name,
                                       str(lock["output_command"]), Path(temporary), "import")
            if isinstance(produced, str):
                differences.append(produced)
            else:
                locked = lock.get("output") or {}
                for kind, paths in (("missing", set(locked) - set(produced)),
                                    ("changed", {p for p in set(locked) & set(produced) if locked[p] != produced[p]}),
                                    ("added", set(produced) - set(locked))):
                    differences += [f"output {kind}: {p}" for p in sorted(paths - set(accepted))]
                    excused += [(p, f"output {kind}: {p} — accepted: {accepted[p]}") for p in sorted(paths & set(accepted))]
                differences += [f"accepted but not different: {p}" for p in sorted(set(accepted) - {p for p, _ in excused})]
        if differences:
            failed += differences
            print(f"FAIL [adopt check] modules/{name} differs from its source, read at {lock.get('read_at')}:")
            for line in differences:
                print(f"      {line}")
        elif not quiet:
            print(f"modules/{name}: equal to its source" + (", output included" if lock.get("output_command") else "")
                  + (f", {len(excused)} difference(s) of the output accepted by the decider" if excused else "") + ".")
            for _, line in excused:
                print(f"      {line}")
    if failed:
        print("      Action: the import is unchanged by rule (.nstack/playbooks/adoption.md): put the source's content back; a change "
              "is product work: record it as a debt in docs/project/adoption.md, and make it after the context pull "
              "request deletes the lock."
              + (" A difference of the output that the project around the module causes (a file the build reads outside "
                 "its folder) is shown to the decider; accepted, it is named at import with --accept '<path>=<why>'."
                 if any(line.startswith("output ") for line in failed) else "")
              + (" An accepted path names a difference of the output, as written in it, with no ./: remove the one "
                 "that differs no more." if any(line.startswith("accepted but") for line in failed) else "")
              + (" A build that fails on one side reads what that side lacks: adapt only the arguments it is called "
                 "with, never its content; if that is not enough, ask the decider."
                 if any(line.startswith("`") for line in failed) else ""))
        return 1
    return 0
