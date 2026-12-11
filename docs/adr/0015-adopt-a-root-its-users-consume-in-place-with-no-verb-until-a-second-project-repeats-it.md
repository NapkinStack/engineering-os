# ADR-0015 — Adopt a root its users consume in place, with no verb until a second project repeats it

> The framework's words: `.nstack/handbook/glossary.md`.

- **Status**: Proposed (2026-12-11), the how of PDR-0027's amendment of 2026-12-06 (#623)
- **Date**: 2026-12-11
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Scope**: project — the engine (`nstack adopt`), the adoption playbook
- **Reversibility**: easy

---

## Context

PDR-0027, amended 2026-12-06 (#623), adopts a project whose root its users consume — a Copier
template rendered from the root at a tag, an action addressed `owner/repo@ref`, a package
installed from `git+<address>@<ref>` — **in its own repository**: the cut happens on a branch
with `git mv` into `modules/<name>/`, each consumed entry kept at the root and pointing into its
module. ADR-0012's verbs serve the other route: `adopt import` rewrites history into a new
project and writes a lock, `adopt check` compares with it. Condition 3 of #623 left to an ADR
whether nstack supports a module at the root, and how `adopt check` locks it.

Rehearsal 2, 2026-12-11, ran the route on this repository itself, on a branch of a local clone,
by hand: the move, the framework's files rendered by `nstack init` in a scratch folder and laid
beside, the table of the files both have (D369), the module's manifest and the module map (D373),
the three equivalence runs (an update from v0.30.0, a creation, an install by address: identical),
then the context pull request's text (stage 5). Its findings were texts (D369, D373), none a
missing verb: each manual step ran once, and none failed for want of one.

## Problem

Does the in-place route get a verb now — a module at the root, an in-place import, an in-place
lock — or stay a recorded manual route?

## Constraints

- The address users consume, and its tags, are kept: no history rewrite (PDR-0027).
- `Module checks` runs `adopt check` on every module (ADR-0012 decision 5): what it does with no
  lock must not fail a project adopted in place.
- One rehearsal, on one kind of root (a Copier template with its engine), is the only evidence.

---

## Prior art

**Dominant convention of the field:** a tool that can move code into a workspace folder also
adopts in place, with the root kept, and its in-place route is light: one command lays the
setup onto the repository, the rest is left to the user.

| Reference | What it does | Applicable here? |
|---|---|---|
| [Nx `nx init`](https://nx.dev/docs/getting-started/start-with-existing-project) | Adopts in the existing repository, incrementally; `nx import` is the other route, into a folder with history | Yes: two routes, in place the lighter |
| [Spec Kit `specify init --here`](https://github.github.com/spec-kit/how-to/existing-projects.html) | Lays its files into a non-empty folder; nothing moved, nothing locked | Yes: no lock in place |
| [Copier, adopting an existing project](https://diamondlightsource.github.io/python-copier-template/main/tutorials/adopt-existing.html) | `copier copy` into the existing repository, then review the diff and commit | Yes: our engine's own guidance is a reviewed diff, not a verb |
| [GitHub Actions, an action in a subfolder](https://github.community/t/github-action-defined-as-submodule-in-a-repo/139204) | `owner/repo/path@ref` is another address than the root's | Yes: the root entry must stay and delegate |

---

## Options considered

### Option 1 — A module at the root
- Description: the root itself is a module; fitness, `adopt check` and the module map accept it.
- Advantages: nothing moves.
- Drawbacks: every rule that reads a module's folder (boundaries, M9, C8, the review budget)
  would have to treat the whole repository as one module, framework files included; the cut
  into modules, the reason for adopting, is lost.
- Cost of getting out: high — rules taught a special case.

### Option 2 — An in-place verb now (`adopt in-place`)
- Description: a verb that moves the cut's folders, lays the rendered framework files beside them,
  writes the table of files both have, and locks the result.
- Advantages: the steps are not retyped.
- Drawbacks: built from one rehearsal on one kind of root; the table is the decider's call line
  by line (D369), which a verb can only prepare; a lock means nothing where the files are moved
  and the equivalence is behavioural (three runs), not byte for byte.
- Cost of getting out: medium — a verb to deprecate.

### Option 3 — Do nothing more: the route in place stays manual, recorded, and `adopt check` says it has nothing to compare
- Description: the playbook's route (stage 4, *A root its users consume*) is the method; each
  step is recorded in `adoption.md` section 4; `fitness` and the oracle guard the branch;
  `adopt check` with no lock passes, saying so.
- Advantages: as light as the field's in-place routes, but for their one command; no code from
  one data point.
- Drawbacks: steps retyped by the next adopter in place.

---

## Decision

**Option 3.** A module is always a folder: the root holds only the entries users consume,
each pointing into its module (Copier's `_subdirectory`, an `action.yml` that delegates); where
the address is the code itself (a Go module path, a Terraform module at the root), the proposal
says **stop**. `adopt import` and the lock stay the new-project route's; in place, the
equivalence is the three runs with their evidence in section 4, and `adopt check`, finding no
lock, passes — silently for one module, as `Module checks` calls it. The route's steps
are the playbook's.

Why: one rehearsal, every step run once, its findings all texts. The convention's in-place
routes are light, and the one step a verb could not take — the decider's table — is the costly
one. A verb is decided when a **second** project adopted in place repeats a manual step, or
fails one a verb would have taken.

### Deviation from the convention

The field's in-place routes start with one command laying the tool's files onto the repository
(`nx init`, `specify init --here`, `copier copy`); here the pilot renders `nstack init` in a
scratch folder and copies, because each file both have is the decider's call (D369), which such a
command would overwrite or have to ask about file by file.

- **Expected user value**: no verb built on one data point; the costly step stays the decider's.
- **How we will observe it**: the success criterion below.

---

## Success criterion

> We will consider this was the right call if the next project adopted in place reaches its
> context pull request with every step of the route recorded in its `adoption.md` section 4 and
> no step it could not take by hand, before **2027-02-28**.

What we do if it is not: correct — the verb for the steps it repeated, in a new ADR.

---

## Consequences

**Positive:** no code for one data point; `adopt import`'s refusals (history, first push) stay
true for the route they serve.

**Negative and accepted debt:** the route's steps are typed by hand; C8 reads the module map
under `modules/` only, while the engine knows other module folders (rehearsal 2, finding C1) —
changed only if a project in place keeps a module there and repeats it.

**Impacts on other modules or contracts:** none.

**Context files this changes:** none.

**Rule to automate:** none new — `fitness` on the branch (manifests, module map, C7's settled
assumptions, D375) and the repository's own checks guard the route; the equivalence runs are evidence
read by the verifier, not a check.

---

## Rejected alternatives

- **Rewriting history into a new project and re-creating the tags**: the address and every
  recorded `_commit` change; the 2026-12-06 challenge showed an update failing on a missing tag.
- **A lock of the moved files**: `git mv` keeps content, which git already shows as renames;
  what can break is behaviour, which only the three runs prove.
