# ADR-0012 — Import an existing project with git filter-repo, and lock its equivalence

- **Status**: Accepted (2026-12-05, on the decider's word: *go pour l'ADR-0012*), the how of
  PDR-0027; the command's shape and the oracle's scope chosen by the decider the same day
- **Date**: 2026-12-05
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Scope**: the engine (a new verb, `nstack adopt`, and one new dependency), the skeleton's
  `.nstack/check-modules.sh`, the adoption playbook
- **Reversibility**: easy — the verb and the dependency removed; a project keeps what it imported,
  which is plain git history and files

---

## Context

PDR-0027 decided that an existing project is adopted from a read-only source into a new
project: studied, asked, cut into modules, imported unchanged with its history, and proven
equal before the source is retired. Step 1, the playbook `adoption.md`, does the study, the
interview and the proposal by hand. Step 2 is the minimal verb: the new project, the import,
and the equivalence oracle. The study and the proposal stay the agent's work.

## Problem

Three things are mechanical, error-prone by hand, and have no command today:

- **Recording the source.** The commit it is read at, or, for a folder with no history, the
  date and a hash of its tree. The playbook gives a shell line for the hash; it breaks on a file
  name with a space.
- **Importing with history.** A module's folder must land in `modules/<name>/` with every
  file's log intact (`git log --follow`), and only that folder's history.
- **Proving the import equal, in CI.** CI never sees the source: a local folder is on one
  workstation, and the source is retired afterwards. Whatever CI compares must be committed.

## Constraints

- Nothing is written to the source (PDR-0027). Its own build runs only in a scratch copy.
- No file content changes in the import.
- The check runs in the one required job, `Module checks` (ADR-0005), and in `nstack attest`
  off GitHub (ADR-0006), with no step of a project's own.
- No reinvented wheel where a tool does the work.

## Prior art

- **`nx import`** rewrites the imported repository's paths into a folder of the workspace with
  `git filter-repo` when it is installed, else `git filter-branch`, then merges the unrelated
  history. Its history is kept; nothing proves the result behaves the same.
- **git's own documentation** deprecates `git filter-branch` in favour of `git filter-repo`
  (`git help filter-branch`, *Warning*): slow, and full of traps. `git filter-repo` is a single
  Python module, MIT-licensed, on PyPI.
- **`git subtree add --prefix`** keeps the history without rewriting it: the files' paths in
  the old commits stay unprefixed, and `git log --follow modules/<name>/<file>` stops at the
  merge.
- **Approval or golden-master testing** (ApprovalTests, Jest snapshots) and **reproducible
  builds** (`diffoscope`, `sha256sum -c` over an artefact list) pin today's output, commit it,
  and compare a later run with it, file by file.

**The convention identified:** rewrite the history into the target folder with
`git filter-repo`, then merge it unrelated; pin the behaviour as committed digests and compare
in CI.

## Options considered

| Option | Cost | Chosen? |
|---|---|---|
| `git subtree add` | none: git alone | No: `--follow` breaks, against PDR-0027's criterion |
| `git filter-branch` | none: git alone | No: deprecated by git itself |
| **`git filter-repo`, a pinned dependency** | one dependency | **Yes** |
| Equivalence by the module's test suite only | none | No: most small projects have none |
| **Committed digests: the files, and the build's output when there is a build** | one file per module | **Yes**, on the decider's word |

## Decision

1. **`nstack adopt start <source> <destination>`** creates the project as `nstack init` does,
   with its options, then commits `docs/project/adoption.md` from the form with `source` and
   `read_at` filled: a git source's commit (a path, or a URL read anonymously with
   `git ls-remote`), or a folder's date and tree hash. The hash is the playbook's — `sha256sum`
   of each file, sorted, hashed — computed by the engine, so a name with a space is read right.
   A git source with uncommitted changes is refused: they are not at any commit.
2. **`nstack adopt import <module> --from <folder> --owner … --criticality …`** imports one
   module of the cut on the local `main`, before its first push (clarified 2026-12-05 by the
   decider: a pull request's squash, G15, would flatten the history; the command refuses once the
   project has a remote branch), and only once `adoption.md` records the decider's go, dated, by
   one person's handle (rehearsal, 2026-12-05: the form's placeholder decider went unnoticed):
   - **from git**, a clone in a scratch folder, its `read_at` alone kept as a ref, rewritten
     with `git filter-repo --path <folder>/ --path-rename <folder>/:modules/<module>/`, then
     merged with `--allow-unrelated-histories`;
   - **from a folder**, one commit of the files, its message naming the source, `read_at` and
     the tree's hash;
   - then the module's description, as `nstack new-module` writes it, beside the imported
     files. Where the source already holds a file of that name, the source's is kept and the
     command says so; a `MANIFEST.yaml` already there is refused.
   A folder source whose tree no longer matches `read_at` is refused: the study read another
   tree.
3. **The lock, `docs/project/adoption/<module>.yaml`**, committed with the import: the source,
   `read_at`, and the SHA-256 of every imported file. With `--output '<command>'`, the command
   also runs in the module's folder of a scratch copy of the source's whole tree, with
   `NSTACK_OUTPUT` naming an empty folder, and the digest of every file it writes there is
   locked too, with the command. A build reads files outside its folder (`../../AGENTS.md`), so
   each side builds in its own whole tree. A difference that the project around the module
   causes, not the module, is shown to the decider; accepted, it is named at import with
   `--accept '<path>=<why>'` and locked with its reason in `output_accepted`; a path accepted
   that differs in nothing is refused, as it would excuse a later difference.
4. **`nstack adopt check [module]`** compares the module with its lock: a file missing or
   changed fails, named. With an output locked, the same command runs in the module's folder of
   a scratch copy of the project's tracked files, as CI's clean checkout holds them, with the
   module reduced to its locked files, and a file
   missing, changed or added in the output fails, named, unless the lock accepts that path; an
   accepted difference is printed with its reason. A file the import
   added beside the source's — the module's description — is no change. Without a lock, it
   says there is nothing to check and passes.
5. **In the one job.** `.nstack/check-modules.sh` runs `nstack adopt check <module>` after the
   module's `test`, so CI and `nstack attest` run it with no setting of a project's own.
6. **Retired with the source.** The context pull request (stage 5) deletes the locks once the
   decider retires the source: from there the module changes as product work.
7. **`git-filter-repo` is a pinned dependency** of the engine, run as `python -m
   git_filter_repo` from the engine's own interpreter: an engine installed with `uv tool` does
   not put its dependencies' scripts on the `PATH`.

## Rule to automate

`nstack adopt check`, in `Module checks`: an imported module whose files or output differ from
its lock fails, naming each difference.

## Deviation

None from the convention for the import. The lock departs from snapshot testing in one way: it
is taken from another tree, the source, not from a first run of the code under test.

## Consequences

- **The source's authors enter the new repository.** An import from git carries every
  commit's author name and address. That is the history PDR-0027 keeps; a source whose authors
  must not be published is imported from a folder, with no history.
- **A build that is not reproducible cannot be locked byte for byte.** A timestamp or a random
  identifier in the output fails the check on the first run. Its equivalence is then a scenario
  of the test sheet, run by the verifier on both sides, and the output is left out of the lock.
- **History before a move into the folder is not kept.** `--path` keeps a file's commits while
  it was inside the folder; a file moved in from elsewhere starts at the move. `git filter-repo`
  documents it.
- **The output's command runs twice**, once on the source at import and once per run of the
  check, each in a scratch copy: a build of minutes costs minutes, in the job that already runs
  the module's `test`.
- **The lock compares content, not modes or links.** A file's executable bit and a symbolic
  link are carried by both imports but not compared, and git commits no empty folder; a build
  needing one fails in CI, which the output's lock then names. A folder's files are committed as
  bytes, whatever a `.gitattributes` says, and a repository nested in it is refused.
- **A folder source is built with everything it holds**, ignored files included (a local
  `.env`, `node_modules`), while the project side holds only tracked files: a build relying on
  an ignored file passes at import and fails at check, which names it.
- **A wave after the first push is not covered.** PDR-0027 imports a large project in waves;
  every module of the cut is imported before the first push, and a wave once the project is on
  the forge would need a merge commit, which G15 forbids. It is decided when a project needs it.
- **Labels are not created here**: PDR-0027's criterion on the forge's labels concerns `init`
  and `update` too, and is a deliverable of its own.

## Rejected alternatives

- **Comparing in CI against the source itself**: CI does not hold a local folder, and the
  source is retired.
- **A lock in `sha256sum` format**, checked by `sha256sum -c`: it cannot carry the command, the
  source and `read_at` beside the digests, and the engine has to name additions anyway.
- **Requiring `git filter-repo` on the `PATH`**: one more manual step, which PDR-0027's single
  command removes.

## Success criterion

> We will consider this was the right call if the two rehearsals of PDR-0027 — a folder with no
> history and a public repository with history — are imported with `nstack adopt` with no git
> command typed by hand, every imported file keeping its log, and their locks green in CI,
> before **2027-02-28**.
