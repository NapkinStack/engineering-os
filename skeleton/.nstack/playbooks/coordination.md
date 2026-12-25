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
    C -- "assigns a held deliverable" --> A1["Author 1"]
    C -- "assigns a held deliverable" --> A2["Author 2"]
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
with one agent has no coordinator; the author does all of this for its own deliverable.

The coordinator adds no rule: every author still holds its deliverable, every change still has a
verifier who is not its author, every merge still lands up to date (G22). The coordinator makes
those rules hold for several agents at once, and keeps the decider's attention for decisions.

---

## Assign: one held deliverable per author

1. Take the deliverables from the accepted cycle (`nstack plan`), or the issues no cycle plans.
2. Name each author its one; the author claims it from its own session before its first change
   (`nstack claim D<n> --session <its session> --person <the person it works for>`). A hold is
   its author's — its identity, its session, renewed by its own agent restarted —, never
   claimed for it and never worked around.
3. Several authors may work on one module, each on its own held deliverable and its own branch:
   the boundary is **one writer per module's files at a time**, not one agent per module
   (`.nstack/handbook/04-ai-context.md` §5). Two deliverables that change the same files are
   given to one author, or ordered one after the other.
4. Give the author the deliverable, its acceptance criteria, its module and its oracle — not your
   own reading of the code. Its context is its own (`.nstack/handbook/04-ai-context.md` §3).

## Group a lot: several deliverables, one review

A **lot** is several deliverables of one module delivered by one pull request — up to the project's
`lot_size`, 4 by default — to pay one slow end-to-end run, one review and one verifier instead of
several. Each deliverable stays the unit of acceptance: its own `Deliverable:` line, its own
criteria and hold (K3 and K5 judge each), its own rows on the one sheet, each opening with its id (`D<n> — Given …`) or naming it in a
`Deliverable` column (T2 checks each has its rows), its own
record after the merge (`nstack deliver D<n> --held '#<pr>'`). The lot is the unit of change: one
review, one squash, one revert — all or nothing. Its diff stays within the review budget, as any
pull request's (P2): the budget bounds what one verifier reads.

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
for it — another author may start one —, or a person (`verification.md`). The coordinator names it on the pull request, never itself for a change it
wrote, and never the author. The verifier's findings go to the author, who fixes them; the
coordinator does not rewrite them.

**Whoever opens a verifier's session never steers it.** The coordinator, the author or another
author can say there what nobody else sees. So nothing you think of the work goes into that session:
no opinion ("it is fine, just check the tests"), no shortcut in method, no urgency. What you want to
flag goes on the pull request — with no forge, in the change's test sheet —, where the author and the
verifier both read it and can contest it.

**A coordinator opens or resumes a verifier's or a reviewer's session only with that peer's fixed
start command**, for any change it coordinates, its own or not:

- `docs/project/rules/coordination.md` names the command: a script of the project that a person
  approved, run as the default branch holds it, never as your working copy does — for example
  `git show origin/main:scripts/open-peer.sh | sh -s -- <peer>`;
- it takes one argument, the peer's name: no prompt, no variable that changes the judgment. The
  peer finds its work by itself: its own note when it has one, then the pull requests that name it.

With no such command, or when it fails because your session may not read the peer's key, ask the
person to open the session; never turn a sandbox off to make it work. This is a discipline before it
is a barrier: `.nstack/handbook/07-governance.md` §7, *Where another agent approves*, says what
separates two agents, and what does not.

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
- Add a channel, a file or a tool to coordinate: the holds, the pull requests, `nstack plan` and
  the forge already say who does what.
