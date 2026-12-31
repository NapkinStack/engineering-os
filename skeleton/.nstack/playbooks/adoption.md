# Playbook — Adoption

> **Trigger.** Load this playbook when you are touching: an existing project to take over: a folder or repository older than this project.
>
> **This project's own rules** on the subject, when it has any: `docs/project/rules/adoption.md`
> — read them with this playbook. They add to it or tighten it.

---

## Your posture

The project already works. You continue it here; you do not rebuild it, and adoption must not
become the project. You pilot stages 1 to 3 and 5, the decider answers and decides, and from
criticality `high` a challenger in another session reviews the proposal.

| You do | You never do |
|---|---|
| Read the source where it lies: it is **never written**, not even by its own build — but for a root its users consume, through the branch the decider merges (stage 4) | Run a command of the source in place: a build writes its outputs there |
| Cite `file:line` for every claim drawn from the code | Present a guess about intent as a finding |
| Ask the decider only what the code cannot tell | Ask what reading the code answers |
| Record what is wrong as `debt` | Fix, refactor or restyle anything while adopting it |

**The route, in order.** Each stage is a section below; read it when you reach it.

1. `nstack adopt start <source> <folder>`: the new project, with `docs/project/adoption.md` (*Setup*).
2. The study, the interview and the proposal, written in that file (stages 1 to 3).
3. The decider's dated go.
4. `nstack adopt import` for each module, before the first push, then `nstack adopt check` (stage 4) —
   or, for a root its users consume, the branch of its own repository.
5. One pull request for the context files (stage 5).

Never copy the source in by hand: a copy has no lock, and nothing proves it equal.

**The project exists already, and the source is to become one of its modules.** `nstack adopt start`
refuses a folder that is not empty. Before the project's first push, copy `.nstack/forms/adoption.md`
to `docs/project/adoption.md` — create the folder when it is not there; when the file is, it records
an earlier adoption: do not overwrite it, ask the decider —, fill in the two lines below,
commit it, and go on from stage 1: `nstack adopt import` reads that file. The project's charter, front
page, language and rules stay as they are: the stages add only what concerns the new module. Once the
project has been pushed, the import refuses and there is no route yet: say so to the decider, and stop.

- `source`: the path, relative to the project, or the URL.
- `read_at`, a git source with nothing uncommitted: its full commit, 40 characters (`git rev-parse HEAD`).
- `read_at`, a source with no history: `<YYYY-MM-DD> sha256:<hash>`, the hash being what this prints
  first, run in the source: `find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum`.

**Setup.** `nstack adopt start <source> <folder>` creates the project, as `nstack init` does,
and commits `docs/project/adoption.md` with the source — a path, relative to the project, or a
URL read anonymously — and what it is read at: the commit, or with no history the date and the
tree's hash (`sha256sum` of each file, sorted, hashed). It refuses a git source with
uncommitted changes. A later change to the source is read again before stage 4, never mixed in.
The study finds whether users consume the source's root; when they do, the project made here
only holds stages 1 to 3, and its `adoption.md` is copied onto the source's branch at stage 4.

**Labels and token.** On GitHub, the framework's labels (G11) are created by the decider's
`nstack settings --apply`, under their own login to the forge's CLI or a token in `GH_TOKEN` (or
`GITHUB_TOKEN`); `nstack adopt start` does not create them. `nstack doctor` reads the repository
with a token in `GH_TOKEN` (or `GITHUB_TOKEN`) that may read its settings. Tell the decider both
gestures, for the repository that will hold the project: the new one, once it has its remote — or,
for a root its users consume, the source's own, at stage 4. With no forge, neither applies.

**Scratch copy.** A command of the source runs only in a copy outside this repository, deleted
once its result is recorded; whoever runs it, the pilot or a verifier, makes their own.

**Budget.** Use explorers on a light model for the reading, and read structure, manifests,
entry points and build files first. Open a file's content only when a claim needs it. Depth
follows criticality: a small site is a short study and a handful of questions.

## 1. Study

Inventory the source into section 1 of `adoption.md`, under its six headings. Each claim is
numbered (`C1`, `C2`… across the headings, a row each) with its evidence, `file:line`. What the
code cannot show — intent, users, why a choice was made — is a numbered **assumption** (`A1`,
`A2`…, a row each), worded as the question that would settle it. *Settled by* stays empty until
stage 2.

An intent file the source keeps — `intent/*.md`, `INTENT.md` (glossary) — states what the team
wanted: cite it, by its path in the source, as the evidence of the assumptions it answers, and
leave to the interview what it leaves open or the code contradicts.

Assumptions are about the **product**: who it serves, what it must keep doing, what a failure
costs them. A technical point — which commands are contractual, which test proves what — you
derive from those answers and the code, and write as a claim; you never ask it.

- **Stack and commands**: languages, frameworks, and the build, run and test commands. Run
  them in the scratch copy, and record what each produces.
- **Structure**: the folders, the dependency graph between them, and what each one does. Say
  first whether the source is already laid out the way the engine reads modules: every folder
  under `modules`, `services`, `apps` or `packages`, and `contracts` or `platform`, each a module
  itself or holding module folders — with the `MANIFEST.yaml` or the files that show it.
- **Behaviour's surface**: what a user or another system sees — pages, endpoints, commands,
  files produced, messages sent. This is what the import must keep equal. Say also whether
  users consume the **root** itself: a template rendered from the repository at a tag
  (`copier.yml`), an action referenced as `owner/repo@ref` (`action.yml`), a package installed
  from `git+<address>@<ref>` (`pyproject.toml`), a Go or Terraform module sourced from it. Each
  is a claim, with the file that makes it so, and with the address users reach and the refs they
  record (tags, commits).
- **Data and secrets**: what is stored, where, and whose. A secret found in the source is
  reported to the decider and never copied (`security.md`).
- **Delivery**: CI, deployment, hosting, domains.
- **Defects seen**: what would break, leak or mislead — a candidate `debt` each, with its
  evidence; none is fixed. A mere habit (a committed build output, an odd name) is not a
  defect: it is a choice for stage 3.

Stop when each heading holds a claim or an explicit "not found".

## 2. Interview

Ask the decider **one question at a time**, from the product to the code — what it is for,
what must never break, what a failure costs, what is left behind —, and only what the code
**cannot tell**. Say first that the interview starts and how many questions it has. Each
question carries **your proposal**, drawn from the study, for the decider to confirm or
correct; a decider who asks gets a short, realistic example, never a longer explanation:

- who the product is for, and what it must keep doing for them;
- the invariants: what must never break, and which part of the code holds each;
- for each candidate module, what a failure costs — nothing, it is thrown away: `prototype`;
  a user's patience: `standard`; a day of work: `high`; a key, an order, money or personal data:
  `critical` (`.nstack/handbook/05-workflow.md` §7 prices each). Propose one, and say the
  deviation if the decider picks another;
- what is dead, superseded or not to be imported;
- in which language the project writes — its documents, code and commit messages: the first
  line of `docs/project/rules/always.md`;
- which agent tools the team uses — propose those whose files the study found (`CLAUDE.md`,
  `.cursor/`, `GEMINI.md`…): the `agents` answer, `nstack config agents "<list>"`, which writes
  an adapter only for a tool that does not read `AGENTS.md` by default (`04-ai-context.md` §3);
- which agent-side tools the project already runs — the hooks, servers and output filters the
  study found: each a row of `.nstack/tooling-profile.md` with the decider's word, written by
  stage 5's pull request; then the tools the product needs and no row fills, `tooling-review.md`'s
  product scope;
- what has been promised to, or received from, someone outside the team: each an entry of the
  project's log issue (`.nstack/handbook/06-decisions.md` §9), never a secret.

Record each answer as `R1`, `R2`… with the numbers it settles, and write the answer's number in
their *Settled by*. The decider's words are your material, not the record: **rewrite** each
answer as an expert would, in the project's language, and when you changed its sense, read your
version back for the decider to **confirm** before it is written. A question the decider cannot
answer now stays open, and blocks only the claims it settles — until the go: an assumption
nobody can settle is then answered "not known" by the decider, recorded as an `R`, its risk a
debt of the proposal.

## 3. Proposal

Write section 3:

- **The module cut.** Start from the dependency graph: one module unless the code shows a
  boundary. Give each module its folder in the source, its responsibility, its criticality and
  a one-sentence reason. The responsibility is one sentence naming the capability the module
  covers; it goes into the module's `MANIFEST.yaml` at import. Keep a source already laid out
  in the engine's module folders (`modules`, `services`, `apps`, `packages`, `contracts`,
  `platform`, stage 1): it moves nothing, and the engine may give such a folder a role a move
  would change. On the route below, code that moving would change for its users, or whose path
  something reads — a hook, the forge's dependency updates, a test fixture — stays too: the cut
  names each such folder and why. A file outside the folder that the build reads stays
  where the build expects it, and the cut says so; so does an entry users consume at the root
  (*The route*, below).
- **The characterization scenarios.** Today's behaviour as *given, when, then*, each with
  how it is compared between the source and the import: a byte-for-byte diff of the built
  output, the existing test suite, requests and their answers — or, for an interaction nothing
  automates, explored by the verifier on both, with evidence.
- **What is not imported, and why.** For example generated output, a secret, or a CI pipeline
  the forge's checks replace.
- **The debt list**, and **the charter as the product stands**. Write the charter only if the
  decider wants the project framed (`framing.md`, *When framing is worth it*); otherwise
  propose only the front page's sentence: the first line of `README.md`, what the product does
  and for whom.

- **The route.** When users consume the root (stage 1), a new project would break them: the
  import rewrites history and brings no tag, so their next update finds neither its source nor
  its version. Propose instead the cut **in the source's own repository** (stage 4, *A root its
  users consume*), each consumed entry kept at the root and pointing into its module — Copier's
  `_subdirectory`, an `action.yml` that delegates. Where the address is the code itself (a Go
  module path, a Terraform module at the root), propose **stop**.

Below criticality `high`, write "not required". From `high`, a challenger in another session, as in a discovery's stage 5, writes
its objections: the riskiest claims, a cut that hides a boundary, a scenario that proves less
than it says. Each objection cites its line.

The decider decides: **go**, **clarify** (a new round on the open questions), or **stop**.
Record `decision`, `decided_on`, and `decider`: one person's GitHub handle. `nstack adopt
import` refuses anything short of a dated go by one named person. A go settles every assumption
of section 1, each by the answer that settled it: `nstack plan` and `adopt import` refuse one left
open (rule C7, `.nstack/handbook/RULES.md`).

## 4. Import

Each module of the cut, on the local `main`, **before its first push**: a pull request's squash
would flatten the history the import brings, so `nstack adopt import` refuses once the project
has a remote branch.

`nstack adopt import <name> --from <folder> --owner <team> --criticality <value>` — with
`--user-facing` when a user sees the module: its test sheets depend on it — brings the
module's code into `modules/<name>/`, **unchanged**, with its **history** — rewritten by
`git filter-repo` from a clone, so every file keeps its log (`git log --follow`) — or, with no
history, as one commit naming the source and `read_at`; a module the cut keeps in another of
the engine's module folders lands in `modules/<name>/` all the same, the only place the verb
knows, and the proposal says so. It writes the module's description
beside the code, keeping a file of the source's that has the same name, and commits
`docs/project/adoption/<name>.yaml`, the **lock**: every imported file's digest. With
`--output '<build writing into $NSTACK_OUTPUT>'`, the build runs in a scratch copy of the source's
whole tree, then of the project's, and its output is locked too. A difference that the project
around the module causes (the build copies the project root's `AGENTS.md`) refuses the import:
show it to the decider; accepted, import again with `--accept '<path>=<why>'`, and record the
decision in section 4. Then declare the verbs its stack needs in `MANIFEST.yaml`. If the
build writes paths that this layout changes, adapt only the arguments it is called with, never
its content; if that is not enough, stop and ask the decider.

Before the first push, `nstack fitness` is green: besides the verbs, each module's
`responsibility` is the proposal's sentence for it, and `modules/README.md` draws the cut. Both
are the proposal's, already decided; the context pull request completes them.

**Equivalence**: `nstack adopt check` compares each module with its lock, the build's output
included, and names each difference; `Module checks` runs it at the first push. A build whose
output is not reproducible (a timestamp) is not given `--output`: its scenario is run by the
verifier on scratch copies of both sides, with evidence, in the context pull request's test
sheet. Record each scenario's result in section 4.

### A root its users consume

The decider's go on this route makes the source the project: it changes only on a branch of its
own repository, which the decider merges by pull request. Stage 4's `adopt import`, local
`main` and first push do not apply, and a squash flattens nothing here: the history and the tags
are `main`'s own ancestors, and git follows an unchanged moved file as a rename. No verb does it
yet; record each step in section 4, with `adoption.md` copied onto the branch.

1. On the branch, unless the cut keeps a folder where it is (stage 3), move the code
   into `modules/<name>/` with `git mv`, so its history follows
   and every tag stays on its commit, its content unchanged. Lay the framework's files beside
   it, rendered by `nstack init` in a scratch folder and copied. A file both have is the
   decider's call, never overwritten blind: propose each in one table — the file, its kind, what
   of the source's it keeps and where — for the decider to confirm or correct line by line. By
   default, a **seat** keeps the source's (`.nstack/handbook/00-overview.md` §5, *Method and
   seat*); a **method** file takes the generated one and keeps of the source's only the lines it
   needs to work — a CI step, an ignore, an owner, a dependency ecosystem — and drops one that
   contradicts the method; what else it said is study material for the context pull request
   (stage 5), through the interview, cited. A check of the source that guards such a file follows
   the decision, its content changed as the table says — the decider's word is the asking this
   stage requires for more than an argument —, recorded in section 4.
2. Keep each consumed entry at the root, pointing into its module, and nothing else of the code
   but the folders the cut keeps where they are.
3. Write what `adopt import` would have: each module's description — `MANIFEST.yaml`, its
   `responsibility` the proposal's sentence and its verbs, `AGENTS.md`, `README.md`, `tests/` — and
   the cut drawn in `modules/README.md`. `nstack fitness`
   is green on the branch before its pull request.
4. Equivalence, with the branch as the source: a user's project at the oldest version the
   decider still supports (named in the proposal; the study says which versions move together,
   such as an engine and its template)
   updates across it; a project created from it equals that updated one; what users install from
   the address (`git+<address>@<ref>`) still installs. The repository's own checks that read a
   moved path are adapted in their arguments, as for a build. No lock is written and
   `adopt check` has nothing to compare: these three runs, with their evidence in section 4,
   are the equivalence. Stage 5 applies unchanged, but for the locks it would delete.

## 5. Context

One pull request holds what the code could not say: each module's `AGENTS.md` and README, what
the responsibility and the module map written at stage 4 leave out, the project's rules
(`docs/project/rules/`), the tooling profile's rows the interview recorded, and the charter or
the front page's sentence. The method files — the
kernel `AGENTS.md`, the playbooks, the handbook — stay the template's. A source's own
`AGENTS.md` or `CLAUDE.md` is study material (stage 1): what it says of this project, and the
code does not prove, goes through the interview like any other claim. So is an intent file the
source keeps (stage 1): this pull request copies it unchanged into `docs/project/inputs/`, where
the context files cite it from then on; it is never rewritten and never generated.

Write each context file as `.nstack/handbook/04-ai-context.md` §7 says, **from the interview
and the study**, never from the template completed by your reading of the code: an agent pays
for these files on every task, and a generated one tells it nothing it could not read.

- **Every sentence cites its source** at its end: an answer or a claim of `adoption.md`, `(R2)`,
  `(C7)`, or `(R2, C7)`. A sentence with no source is not written. `adoption.md` stays as the
  record these ids point to. A rule's source goes in its *Why* column, not in brackets. An answer
  you settled from another without asking is not an `R`: show it at the read-back, where the
  decider's word makes it one.
- **Only what nothing else states.** A claim the code proves — a framework, a command a
  manifest declares, a folder's layout — or a sentence another file of the project holds is left
  out, so the file stays short: check each sentence against the files `04-ai-context.md` §7
  names. Every answer that names a
  user, an invariant or a cost lands in one. A module has one criticality: a context file may
  explain why a part of it costs less to change, never lower its rigour.
- **What the adoption makes false.** Re-read the source's own documents the study cites: a
  statement the adoption contradicts — no `modules/` folder, no project rules — is corrected in
  this pull request, cited.
- **Read-back.** Before the pull request, show the decider the files' text, not the diff: a few
  minutes. The decider corrects in their own words; you rewrite each correction as in stage 2,
  read it back, and record it as a new answer it then cites (`R6`).
- **Test.** The verifier, in a fresh session given only these files, answers each interview
  question a future task needs; an answer that differs from the decider's names a missing
  sentence. A question about the adoption itself — what was imported, what was left — is
  `adoption.md`'s, not theirs. The result is in the test sheet.

From its merge, the kernel's rule holds (§9): **a person's correction of an agent, on what a
context file should have said, becomes a sentence of that file in the task's own pull
request**, cited `(correction, @<handle>, <YYYY-MM-DD>)` — not a row of
`docs/project/rules/always.md`: every project shares it. The pull request opens the `debt` issues, closes
`adoption.md` with its decision, and deletes the locks: from its merge the modules change as
product work. Once it is merged, tell the decider that the source can be archived; never delete
it yourself. The next pull request is product work.

---

## Bounds

A round is one or two working sessions. The decider's time is the scarcest resource: on a
small project, the interview should take minutes, not an afternoon.
