# PDR-0027 — An existing project is adopted, not rebuilt

- **Status**: Accepted (2026-12-05, on the decider's word), from #601; proposed in #602;
  clarified 2026-12-05 by the decider (ADR-0012): the import lands before the first push, not in a
  pull request, whose squash (G15) would flatten its history; amended 2026-12-06 by the decider
  (#623): a project whose root its users consume is cut into modules in its own repository;
  clarified 2026-12-11 by the decider (D368): such a project's code that moving would change for
  its users stays where it is, and the success criterion's "no source file changed" is the two
  named projects', the in-place route being observed on the framework adopting itself; the
  framework's labels are created by the decider's `nstack settings --apply` (an acceptance
  criterion says so), and the verb is `nstack adopt start`
- **Date**: 2026-12-05
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: `nstack init` and a new verb, the framing and discovery playbooks, the
  project skeleton (labels, handbook); extends PDR-0002, whose out-of-scope line
  on adoption it replaces

> The PDR describes **what the product must do and why**, never its implementation.
> The how belongs to an ADR.

---

## User problem

A decider has a project that already works. It may be a folder on one workstation or a
repository with years of history. They want to continue it under nstack, professionally, and
they do not want the project to turn into "adopting nstack".

Today `nstack init` only creates a project: it refuses a folder that is not empty. A trial on
2026-12-05 (nstack 0.35.5, #601) adopted a small static website anyway, through a route written
nowhere. The cost:

- **Six manual steps**: `init` in an empty folder, `new-module`, copying the code in, declaring
  the verbs, drawing the module map, and merging the README. On a repository with history, the
  history is lost.
- **The first pull request was all adoption.** The existing code entered the diff (3,515
  lines, over budget), and a verifier signed a test sheet for code that had only moved. The ADR,
  the module's documents and the README were written from scratch.
- **The forge was left half set up.** `init` created none of the framework's labels. `doctor`
  read no forge setting, because it takes a separate token with Administration: read, which the
  agent's App does not hold. With that token, `doctor` already says what a free organisation's
  private repository cannot enforce ("out of reach on this plan"); without it, everything is
  "not verified".
- **The project's own defects surfaced only by chance.** Its build would have published the
  repository's `AGENTS.md` on the public site, and its deploy workflow failed the workflow audit.

Whatever the code cannot say — intent, users, invariants, criticality — was guessed by the
agent or asked ad hoc.

## Goal

A decider adopts an existing project in one command, a proven first push and one pull request. Its context is
derived from the code and confirmed by them in a bounded interview, its behaviour is proven
unchanged, and the next pull request is product work.

## Out of scope

- **Rewriting or refactoring during adoption.** The code moves as it is. What adoption finds
  wrong becomes `debt` issues, fixed later as product work.
- **Running two systems.** Once equivalence is proven, the source is retired; no strangler
  period is managed for a project that fits one wave.
- **Translating a stack** (a language, a framework, a cloud). Those are migrations: tools such as
  OpenRewrite or AWS Transform do them, and nstack does not.
- **Writing to the source.** It is read, never changed — but for a root its users consume,
  where the source is the project (*Business rules*).

## Prior art

| Product / reference | Solution chosen | What we keep from it |
|---|---|---|
| [`nx import`](https://nx.dev/blog/nx-import) | Imports another repository into an empty folder of the workspace, merging its git history | **An empty destination and an imported history**: nothing is lost and nothing is overwritten |
| [Spec Kit](https://github.github.com/spec-kit/how-to/existing-projects.html) | `specify init --here --force` in place; generic templates, completed by community extensions that derive the constitution from the code | One command. Rejected: generic documents nobody checks (the weakness #1 of `PRODUCT.md`'s market) |
| [AWS Transform](https://docs.aws.amazon.com/prescriptive-guidance/latest/mainframe-decomposition-aws-transform/introduction.html) | Agents extract the business rules, decompose the code into domains from its dependencies, and plan waves; experts validate | **A decomposition proposed from the dependency graph, validated by a person**. Rejected: bound to mainframes and one cloud |
| [Reversa](https://www.alphaxiv.org/abs/2605.18684), [Thoughtworks / Fowler](https://martinfowler.com/articles/black-box-to-blueprint.html) | Specifications reconstructed by AI with explicit confidence, gaps left open for people, validated with users | **Every derived claim traced, every gap a question to a person** |
| [Kiro steering](https://kiro.dev/docs/steering/), [BMAD](https://docs.bmad-method.org/how-to/established-projects/) | Context files generated from the code; BMAD deprecated its generated documentation for a verified block in `AGENTS.md` | **Generate little, verify it**. Prose nobody checks goes stale |
| Characterization tests (M. Feathers), [strangler fig](https://learn.microsoft.com/azure/architecture/patterns/strangler-fig) | Pin today's behaviour before changing structure; migrate in slices, with the old system as a fallback | **Behaviour pinned, then proven equal**; waves only when the project is too large for one |

**The convention the user already knows:** a tool is added to an existing project, with the
history kept and nothing overwritten (Nx, Spec Kit, Copier).

**Why depart from it:** we keep the convention and add two things nobody combines. The
derived context is **checked**, and an accepted charter may hold no unconfirmed assumption.
The behaviour is **proven equal** in CI before the source is retired. Adoption elsewhere
documents the existing project; here, it is verified.

## Options considered

| Option | What the user experiences | Cost | Chosen? |
|---|---|---|---|
| Do nothing | Six undocumented manual steps; history lost; an all-adoption first pull request | 0 | No |
| Document today's route | The same steps, written down; history still lost | Low | No: it describes the cost without removing it |
| Install in place (`init --here`) | History kept; but the existing layout is imposed on the modules, and the study happens inside the project being changed | Medium | No: it is the degenerate case of the option below |
| **Adopt from a read-only source into a new project** | One command; the agent studies, interviews, proposes the modules; the code is imported with its history and proven equal | High | **Yes** |

## Decision

`nstack adopt start <source> <folder>` creates a new project (then `adopt import` per module and
`adopt check` for the equivalence). It records the source as read-only: a path or a
URL, and the commit it is read at. A piloting agent then runs five stages. The human answers
questions and decides; everything else is the agents' work.

1. **Study.** The pilot, with light-tier explorers (the term is PDR-0024's, since rejected), inventories the stack, the
   build, run and test commands, the dependency graph and the behaviour's surface into
   `docs/project/adoption.md`. Every claim cites `file:line`; what the code cannot show is
   written as an assumption.
2. **Interview.** The pilot asks one question at a time, and only what the code cannot tell:
   intent, users, invariants, criticality, dead code. Each answer is recorded beside the claim
   it settles.
3. **Proposal.** It proposes the module cut, each module's criticality, the charter as the
   product stands, the characterization scenarios and the debt list. From criticality `high`, a
   challenger in another session reviews it, as in discovery. The decider decides.
4. **Import.** The code is imported mechanically, module by module, with its history, and its
   content is unchanged, before the new project's first push: a pull request's squash (G15)
   would flatten that history. The characterization oracle runs the source and the import and
   finds them equal; CI requires it from the first push.
5. **Context.** One pull request holds each module's manifest, `AGENTS.md`, README, the
   charter and the scenarios. The decider approves it, and the source is retired.

Depth follows criticality and size: a small site is minutes of questions, a critical system
more, and a large project is imported in waves in the order of its dependency graph. The
framework's labels are created at adoption — by the decider's `nstack settings --apply`, on the
repository that will hold the project —, and the adoption says which token lets `doctor` read the
forge.

**A project whose root its users consume** — a template rendered from the repository at a tag,
an action referenced as `owner/repo@ref`, a package installed from `git+<address>@<ref>` — keeps
the address and the refs its users recorded. A new project would lose both: the import rewrites
history and brings no tag, so a user's next update finds neither its source nor its version. For
it, stages 1 to 3 run as above, and the cut is carried out **in its own repository**, on a branch
the decider merges: the code moves into `modules/<name>/` with its history — or stays, when it
is already laid out in the engine's module folders, or when moving it would change what its users
receive or break what reads its path (a hook, the forge's dependency updates, a test fixture): the
proposal names each folder that stays and why —, its tags stay on
their commits, and the root keeps only the entries users consume, each pointing into its module,
and the folders the proposal keeps.
Where the address is the code itself (a Go module path, a Terraform module sourced at the root),
nothing can move: the proposal says so and adoption stops.

**Trade-off owned:** adoption takes longer at the start than copying files, and it starts with
no unconfirmed context and no hidden regression.

---

## Expected behaviour

```mermaid
flowchart LR
  S[(source, read-only)] --> A1[1 study] --> A2[2 interview] --> A3[3 proposal]
  H((decider)) -. answers .-> A2
  H -. decides .-> A3
  A3 --> A4[4 import + equivalence] --> A5[5 context PR] --> P[product work]
```

Legend: cylinder = the existing project, never written; box = a stage run by agents; circle =
the person; dotted arrow = the person's part.

**Nominal journey:** a decider runs `nstack adopt start ../site site`, answers a handful of questions,
accepts the proposed cut, sees the import pushed with its equivalence proof green, and approves
one pull request, the context. Their next pull request changes the product.

**Edge cases and degraded states:**
- A root its users consume: the study names each consumed entry, the address and the tag scheme
  before any interview, and the proposal takes the route above or stops.
- A source with no git history: the import is a first commit that says where the code came
  from.
- A source with no runnable test or build: the oracle falls back to what can be compared (the
  built output, file by file), and adoption says what stays unproven.
- The source changes during the study: the import is read at the recorded commit, and a later
  commit is imported again before retirement.
- The decider cannot answer a question: it stays open in `adoption.md` and blocks only the
  claims it settles.

**Business rules:**
- Nothing is written to the source, but for a root its users consume: then the source is the
  project, and it changes only through the branch the decider merges.
- No file content changes in the import; a defect found becomes a `debt` issue.
- An accepted charter holds no unconfirmed assumption.
- The source is retired only once the equivalence oracle is green.

**Permissions:** the decider settles the module cut, each criticality and the charter, and
approves the context pull request. Agents study, propose, import and write.

**Acceptance criteria:**

- [ ] Given a folder with no git history, when `nstack adopt start` and `adopt import` run, then a new project holds its
      code unchanged, the source is untouched, and the equivalence oracle is green.
- [ ] Given a repository with history, when it is adopted, then every imported file keeps its
      history (`git log --follow`).
- [ ] Given a claim the code cannot show, when the proposal is written, then it is marked as an
      assumption and a question asks it; a charter accepted with one open fails a check.
- [ ] Given an import whose output differs from the source's, when CI runs, then the equivalence
      check fails and names the difference.
- [ ] Given a repository whose root its users consume, when it is adopted, then a user's project
      at the oldest supported version updates across the adoption, a project created after it
      equals the updated one, and what users install from the address still installs.
- [ ] Given a new project on GitHub, when it is created or adopted and the decider has run
      `nstack settings --apply`, then the framework's labels exist.

---

## Success criterion

> We will consider this was the right call if **two projects — a folder with no history, and a
> public repository with history read anonymously — are adopted in one command, a proven first push
> and one pull request each, with under 30 minutes of the decider's time for the small one, no source file
> changed, and their next pull request being product work** before **2027-02-28**.

"No source file changed" is the two named projects': neither is a root its users consume. That
route changes its source by the branch the decider merges, and is observed on the framework
adopting itself (rehearsal 2), against the acceptance criterion it has above.

How it is observed: the two adoptions' first pushes and pull requests, their `adoption.md`, and the decider's
time as they report it.

If the criterion is not met: adjust (what the rehearsal showed), or supersede with in-place
installation.

---

## Removal condition

> This feature will be removed if **no project adopts nstack through it in the six months after
> it is published**.

---

## Impacts

- **Existing users**: none: `init` is unchanged. A project created by `init` gains the labels at
  its next `nstack update`.
- **Modules and contracts**: a new verb; the framing and discovery playbooks gain the
  adoption's study and interview.
- **Support and documentation**: `INSTALL.md` gains the adoption route; PDR-0002's out-of-scope
  line points here.
- **Data**: the source is read where it lies; nothing of it leaves the workstation but what is
  imported into the new repository.
- **Building order** (`PRODUCT.md` §7, nothing built before it served once): the study,
  interview and proposal as a playbook first; then the minimal verb (new project, import with
  history, equivalence oracle); then the rehearsal on the two projects; only what repeats is
  automated.
