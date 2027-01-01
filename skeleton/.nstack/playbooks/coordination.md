# Playbook — Coordination

> **Trigger.** Load this playbook when you are touching: piloting other agents: assigning
> deliverables, naming verifiers, ordering merges.
>
> **This project's own rules** on the subject, when it has any: `docs/project/rules/coordination.md`
> — read them with this playbook. They add to it or tighten it.

---

## The posture: one coordinator, several authors, one voice

```mermaid
flowchart LR
    D["Decider"] <-- "one voice" --> C["Coordinator"]
    C -- "assigns a deliverable, or a lot" --> A1["Author 1"]
    C -- "assigns a deliverable, or a lot" --> A2["Author 2"]
    A1 -- "pull request" --> V["Verifier<br/>never its author"]
    A2 -- "pull request" --> V
    V -- "signed sheet" --> Q["Merge order<br/>one at a time"]
    C -. "keeps the order" .-> Q
    classDef person fill:#1f2937,color:#fff
    class D person
```

*Legend: solid arrows are what moves between postures; the dotted one is the order the coordinator
keeps; the dark box is the human.*

With several agents on one project, one of them — the **coordinator** — assigns the work, names
who verifies each change, orders the merges and is the only one who addresses the decider. It is
a posture, not a tool: any agent, in any client, on any forge or none, can hold it. A project
with one agent has no coordinator; the author does all of this for its own work, and groups its
lots by the same rules (*Group a lot*).

The coordinator adds no rule: every author still holds each deliverable it works on, every change still has a
verifier who is not its author, every merge still lands up to date (G22). The coordinator makes
those rules hold for several agents at once, and keeps the decider's attention for decisions.

---

## Assign: one deliverable, or one whole lot, per author

1. Take the deliverables from the accepted cycle (`nstack plan`), or the issues no cycle plans.
2. Name each author its deliverable, or every deliverable of its lot (*Group a lot*, below): a lot
   split between authors comes apart. For each, the author claims it from its own session before its first change
   (`nstack claim D<n> --session <its session> --person <the person it works for>`). A hold is
   its author's — its identity, its session, renewed by its own agent restarted —, never
   claimed for it and never worked around.
3. Several authors may work on one module, each on what it holds and its own branch:
   the boundary is **one writer per module's files at a time**, not one agent per module
   (`.nstack/handbook/04-ai-context.md` §5). Two deliverables that change the same files are
   given to one author, or ordered one after the other.
4. Give the author the deliverable or the lot, its acceptance criteria, its module and its oracle — not your
   own reading of the code. Its context is its own (`.nstack/handbook/04-ai-context.md` §3).

## Group a lot: several deliverables, one review

A **lot** is several deliverables of one module delivered by one pull request — up to the project's
`lot_size` — to pay one slow end-to-end run, one review and one verifier instead of
several. Each deliverable stays the unit of acceptance: its own `Deliverable:` line, its own
criteria and hold (K3 and K5 judge each), its own rows on the one sheet, each opening with its id (`D<n> — Given …`) or naming it in a
`Deliverable` column (T2 checks each has its rows), its own
record after the merge (`nstack deliver D<n> --held '#<pr>'`). The lot is the unit of change: one
review, one squash, one revert — all or nothing. Its diff stays within the review budget, as any
pull request's (P2; `.nstack/handbook/05-workflow.md` §4).

The lots are planned at framing, in the cycle's front matter (`framing.md` §2, *Lots*), and accepted with
the cycle; `nstack plan` and `nstack claim` say each deliverable's. A regrouping during the cycle changes them in a
pull request: a deliverable that turned red leaves its lot for one of its own; each lot left with a single deliverable says why in `alone`.

Group intelligently:

- **One module** — K3 refuses a lot across two; a deliverable of no module (a spike, a record) goes on its own.
- **One coherent subject** — the deliverables share a surface or code, so the one verifier reads
  one story, not several stitched together. Unrelated deliverables of the same module are not a lot.
- **Dependent risks together, independent ones apart** — deliverables that fail together belong
  together; one that could fail alone is delivered alone, so its failure blocks nothing else.
- **A red deliverable leaves the lot** — when one breaks the run or draws a blocking finding, it
  is taken out (its commits reverted on the branch, its `Deliverable:` line and its title id
  removed, its sheet rows dropped) and delivered later on its own; the rest lands. Never bisect a
  lot.
- **Within the budget** — if the lot's diff goes past it, split the lot rather than raise the budget.

The title names each, as `deliver` reads a squash: `<what it does> (D<n>, D<m>)` — and none
without its `Deliverable:` line, since `deliver` would record it. Each
deliverable's hold stays its author's; an author working a lot works on one branch, and the other
deliverables' branches stay empty: once the lot lands, `nstack plan` names them for `--prune`, and
`nstack deliver D<n>` removes each.

## Name the verifier of each change

Each change that owes a test sheet gets a verifier who did not write it: a session started fresh
for it — another author may start one —, or a person (`verification.md`). The coordinator names it on
the pull request — its account: an agent's App, a person's handle — or, with no forge, in the file
that carries the test sheet; never itself for a change it wrote, and never the author. The
verifier's findings go to the author, who fixes them; the coordinator does not rewrite them.

**Whoever opens a verifier's session never steers it** — coordinator or author: what is said there,
nobody else sees. No opinion ("it is fine, just check the tests"), no shortcut in method, no urgency.
What you want to flag goes where the author and the verifier both read it and can contest it: the
pull request, or, with no forge, the file that carries the test sheet.

**A coordinator opens or resumes a verifier's or a reviewer's session only with that peer's fixed
start command**, for any change it coordinates, its own or not. Otherwise it asks the person to open
it. That command:

- is named in `docs/project/rules/coordination.md`, on a line that says *start command*, and kept where
  only a person approves a change, `approval: agent` included: under `docs/`, for one. Where a person
  opens these sessions, a line says that the project has no start command. `nstack doctor` says when
  neither is written and several agents' Apps commit here, or agents approve;
- takes one argument, the peer's name: no prompt, no note of yours, no variable. The peer's model and
  effort are the person's choice, in the command or in the agent's own settings: a lesser one is a
  shortcut in method. The peer finds its work by itself (`verification.md`, *Your posture*);
- runs as the default branch holds it, never as your working copy does, and from a file: piped into a
  shell, it would leave the peer's tool with no terminal and the rest of the script for a prompt.
  For example:

  ```bash
  git fetch origin && S=$(mktemp) && git show origin/main:docs/project/open-peer.sh > "$S" && sh "$S" <peer>
  ```

When it fails because your session may not read the peer's key, ask the person; never turn a sandbox
off to make it work. What separates two agents, and what does not: `.nstack/handbook/07-governance.md`
§7, *Where another agent approves*.

## Order the merges

- The coordinator is the **lander**, or names one, and keeps the order exactly as
  `.nstack/handbook/05-workflow.md` §4, *Many pull requests ready on one slow module*, says: where
  the whole team reads it, first ready first landed, one turn at a time, verified once at the turn.
  A forge's merge queue stands for it only where the required checks run in CI
  (`.nstack/handbook/07-governance.md` §7).
- **One merge at a time**: each pull request is brought up to date at the last moment, and its
  checks pass on that update before it lands (G22).
- Merge only where the project lets an agent merge, on an approval its rules accept
  (`.nstack/handbook/07-governance.md` §7); otherwise give whoever merges the list and the next
  one.

## Speak to the decider, once per milestone

- The coordinator is the only agent that addresses the decider. Authors bring their questions to
  it; it answers what the record already answers and takes the rest to the decider, together.
- One message per milestone — a deliverable merged, a decision needed, a stop — never an
  acknowledgement, never a running commentary.
- A question the decider must settle names its options and a recommendation; what is the
  decider's stays the decider's (`.nstack/handbook/06-decisions.md`).

---

## Never

- Author a change you also verify, or approve your own work.
- Open a verifier's or a reviewer's session otherwise than through its fixed start command, or put
  anything of your own into it (*Name the verifier*). Never mint its token (`nstack agent token`) or
  act under its identity: its approval would be yours.
- Claim a deliverable for another agent, or move another agent's hold.
- Push to another author's branch, or fix its code yourself: send the finding back.
- Decide for the decider: a scope, an appetite, a stop.
- Add a channel, a file or a tool to coordinate, the start command above apart: the holds, the pull requests, `nstack plan` and
  the forge already say who does what.
