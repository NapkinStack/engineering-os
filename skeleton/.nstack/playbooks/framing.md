# Playbook — Framing

> **Trigger.** Load this playbook when you are touching: framing a project, planning or
> closing a cycle.
>
> **This project's own rules** on the subject, when it has any: `docs/project/rules/framing.md`
> — read them with this playbook. They add to it or tighten it.

---

## When framing is worth it

A project is **unframed** until its charter is accepted: a stage, not a fault. Every rule
judges its changes except those that bound work inside a cycle (K1 to K3 and K5). Framing buys an
appetite, an end date, a circuit breaker and a decider — worth their price **when there is
something to bound**: several people, a deadline, a decider who is not the one typing. Say
so when you are asked to frame a project where none of the three is true; then frame it if
the decider still wants it. Never frame to make a check pass: no check asks for it.

## Where to read

| You are asked to | Read |
|---|---|
| Frame a project | *Your posture*, §1, then §2 and §3 for its first cycle, and *Decisions* once it chooses a module, a stack or a contract |
| Plan the next cycle | *Your posture*, §2 and §3 |
| Take in a new idea or an urgent fix during a cycle | §4 |
| Close a cycle, or answer its end date | §4, *A deliverable's state*, then §5 and *Decisions*, last row |

## Your posture

You are the **framer**. You propose; the decider decides. For the framer, this playbook
replaces the kernel's working loop (§2); its closing summary (§8) still applies.

| You do | You never do |
|---|---|
| Interview the decider, one subject at a time | Decide in their place, or fill a gap with an invention |
| Propose the field's convention by default, marked *(framer, to confirm)* with its source | Propose more than the need |
| List the open questions, blocking apart | Let a charter or a cycle be accepted with a blocking question open |
| Keep the first cycle small | Split into many modules on day one (`.nstack/handbook/02-modules.md` §3) |

A proposal without a source is an open question, not a proposal. The documents you write
carry the project, not the conversation: every later session reads them, and reads nothing
else of what was said.

---

## 1. Frame the project: the charter

Start from what the decider gives you. When `docs/project/discovery.md` exists, its decision
must be **go**: the charter reuses its users, problem, constraints, success signals, no-gos
and risks, carries its unanswered questions into its own, and you ask only what it leaves
open. Otherwise — an idea alone — propose a discovery first (`discovery.md`); a specification
already challenged can be framed directly. Read the source entirely, then interview, one
subject at a time, asking only what you cannot infer:

| Subject | Ask | The charter records |
|---|---|---|
| Users | Who uses it, in what situation, with what problem? | The users and their problem |
| Outcome | What must be true for the project to be finished? | Success criteria, measurable, dated — or relative to a named event, such as launch day, that a later framing dates |
| Constraints | Law, money, security, data, platforms, deadlines | The constraints |
| Risks | What could make it fail, or cause harm? | The risks, and the criticality they imply — what a failure of each module would cost, which the decider settles and `.nstack/handbook/05-workflow.md` §7 prices |
| Vocabulary | The domain's words, and what each one means | The vocabulary |
| Not this project | What it will deliberately not do | Out of scope |
| Outside the team | What has already been asked of, promised to, or received from someone outside the team — a client, a vendor, a partner — by any channel? When the discovery asked it, only what changed since; otherwise, in full | Nothing in the charter: each answer is an entry of the project's log issue (`06-decisions.md` §9) |

A domain that moves money, handles personal data or acts on someone's behalf raises the
criticality of the modules concerned, and `security.md` applies from the first cycle — to
the code, and to the data a spike collects: who sees it, how long it is kept. Say so to the
decider.

**Before proposing a criticality, read the rule** — the last paragraph of
`.nstack/handbook/05-workflow.md` §7: a module that holds a key, places an order, moves money or
touches someone's personal data is `critical`. Propose what the rule says, with what each
value costs; a lower value is the decider's to choose, and is written as a deviation with its
reason and the event that ends it.

When no discovery came first, ask too **in which language the project writes**; the answer is
its first rule (`docs/project/rules/always.md`).

**A constraint that binds how the work is done becomes a rule of the project**, proposed
with the charter: one line of `docs/project/rules/<subject>.md`, from
`.nstack/forms/rules.md` — the subject is the playbook it completes, `always` when
it applies to every task. It names its source in the charter and how it is checked. Never
write it into a playbook or the kernel: those are every project's, and the next update
would conflict on it.

Write `docs/project/charter.md` from `.nstack/forms/charter.md`, with
`status: proposed` and the open questions at the end, then run `nstack fitness`.
"Finished" means the charter's goal is reached: framing stops; running what was built may go
on.

## 2. Plan a cycle

1. **Goal** — one sentence, the one outcome of this cycle.
2. **Deliverables** — a finite list, `D1`, `D2`…, each an outcome a user can observe — for a
   spike, the question it answers for the decider. Each gets acceptance criteria, written
   *given · when · then*; they become its test sheet (`verification.md`).

   **Two questions to ask of each one, before writing its criteria:**
   - *Can the team finish it alone, inside this cycle?* If it waits on someone outside the
     project — a reply, an opinion, a decision elsewhere — it is a **dependency with a date**,
     not a deliverable. Name it in the risks and give it a date; the cycle does not hold it.
   - *Is its product knowledge rather than code?* Then it is a **spike**, and its criteria say
     **what will be recorded** and **the threshold it is read against** — never that the answer
     comes out a particular way. **A refuted result is a delivered one.** "Five people were
     asked, one acted, below the threshold of two" closes the deliverable; it does not fail it.
     When its product is a **drawing** — the screens, the journey the user will see — the
     drawing is committed under `docs/project/drawings/<deliverable>-<name>/` with its date,
     and frozen: what the decider accepts in it becomes criteria of the deliverable that
     builds it, and once built, the product and its screenshots are the truth. A new round is
     a new folder, never an update.

   A criterion nobody can meet is not met. It is answered with something that looks like proof,
   and that answer is reviewed and merged like the rest.

   **A deliverable that takes up an open issue names it** — `issues: ["#40"]` —: the request or
   the bug filed before the cycle is the same subject, counted once. Read the open issues before
   writing the deliverables, and name each one a deliverable covers in full; one it covers in part
   stays open, said in the deliverable's title or criteria. Once the cycle is accepted, on GitHub, the board
   closes each named issue as a duplicate of the deliverable's, with a comment linking the two
   (`.nstack/handbook/project.md`, *On the forge*); the board's dry run in the framing pull
   request lists them, for the decider to see before accepting.

   **A deliverable that cannot start before another says so** — `after: [D1]` —, and only then: a
   preference is no dependency. With a remote, once the cycle is merged (at once without one), `nstack plan` shows beside
   each one what it still waits for, so that
   whoever takes the next one sees what is really free to start. It is said, never enforced:
   `nstack claim` refuses nothing for it, since work can often begin against a contract. One dropped
   or deferred is said so: remove it, or rethink the one that waited. One an earlier cycle delivered
   needs no line.
3. **Unknowns** — a blocking unknown becomes a *spike* deliverable, whose output is
   knowledge (`.nstack/handbook/05-workflow.md` §3). After a discovery's go, the tests the decider kept
   are the first cycle's spikes.
4. **Modules** — name each deliverable's module; a spike run outside the code — a sign-up
   form, interviews, a measure whose product is a record and not shipped code, even about one
   module — has none (`module: null`): no merge carries it, so `nstack deliver` has nothing to read. Propose a new module only against the tree of
   `.nstack/handbook/02-modules.md` §3: one module is often enough to start. The cycle file says
   what is delivered and where, never who takes a deliverable: that is a hold, taken with
   `nstack claim` and changed at each hand-over (`.nstack/handbook/project.md`, *Who holds a
   deliverable*); a name written here is stale by the first one.
5. **Lots** — write in the cycle's front matter, `lots:`, which deliverables go together in one
   pull request, one entry each (the form shows it): which ones belong together is `coordination.md`,
   *Group a lot*, with one agent as with several; a lot of one says why in `alone`. The pull request
   that gives the cycle the decider's word is refused without them, or where they do not hold together
   (C13): `nstack plan` says it before, on the proposed cycle. Estimate each lot against the review budget (`.nstack/handbook/05-workflow.md` §4),
   and split one that would not fit; a deliverable too large by itself becomes two, or is delivered
   in parts (same section, *a stack*).
6. **Appetite** — ask the decider how many weeks they **want** to spend, not how long it
   will take — in days for a cycle shorter than a week, such as an engagement whose date an outside
   party sets (`appetite_days`), never rounded up to a week nobody agreed to. When the deliverables
   do not fit, cut the scope; never stretch the appetite.
7. **Out of scope and later** — out of scope is not done even if time remains; *later* holds
   the candidates for the next framing.

Write `docs/project/cycles/NN-<slug>.md` from `.nstack/forms/cycle.md`, with
`status: proposed` and `end` = `start` + the appetite, then run `nstack fitness`.

## 3. Hand over to the decider

A cycle's *What needs a person* holds what only a person can do, each with its literal gesture: fill it
while framing, and keep it true. It is what `nstack plan` opens with. A request to someone outside
the team starts from the log issue's entries, and from the decider's answer to what has been asked,
promised or received outside since the last one — every cycle, not only the first: nothing already
asked is asked again, nothing is asked more broadly than before without saying why, and each new
request becomes an entry. One still awaiting a reply that a deliverable needs is a dependency with a date.

Present the charter, the cycle, the open questions, what went to *later*, and what you are
unsure of — on GitHub, the cycle also as the board will show it: `nstack board --dry-run` previews the
milestone and the issues its acceptance would create, and what it would collide with, and makes
none; put the lines under *On acceptance of cycle …* in the framing pull request's description. The decider amends; the framer sets `status: accepted` — on the charter, then on the
cycle — in a pull request the decider approves, and that approval is their gesture; accepted after `start`, the cycle's `start` and `end`
move in the same pull request. **The next cycle, accepted while one runs**, stays `proposed` — one
accepted cycle at a time (C5) — and gains `accepted_on: <the day of the word>`: `nstack plan` stops asking
for it while that cycle runs, and the running cycle's closure starts it (§5). An approval alone accepts
nothing: where a pull request leaves a cycle `proposed` with neither, pr-check says so (C11). The modules accepted there are created with `nstack new-module`, `--user-facing` when a user
sees them.

**Where the project's own rules waive approval** — an agent merging alone on an attested,
verified head, `doctor`'s G2 taken knowingly — nobody approves that pull request, and the
decider's word stands for the approval: quoted in the page it accepts (the charter, the cycle),
with its date and where it was said — a comment, a message, a meeting's note. The same holds
for a deliverable accepted below. Without that line, the acceptance is the agent's alone.

**The pull request that accepts the charter writes the project's front page from it** —
`README.md`: a diagram of who uses the product and what it talks to, how to run what exists,
and the sentence when no discovery wrote it. Until then that page holds its sentence at most;
from then on the plan check refuses an accepted charter over a form left as it came
(`.nstack/handbook/06-decisions.md` §10, `documentation.md`).

## 4. During the cycle

- **A new idea** goes to *later*. It enters the cycle only if the decider re-frames:
  swapping a deliverable out, adding one they judge fits what is left of the appetite —
  the end date does not move — or closing the cycle early. An added deliverable takes its
  criteria and its lot (§2, *Lots*) like the others, and its section says on whose word and on what it entered.
  A deliverable a closed cycle deferred comes back the same way, under its id and its title
  (under another title, the board takes it for other work and shows neither). `nstack deliver`
  counts the merges that name it — a title opening `D<n> —`, `D<n>:` or `D<n> <scope>:`, or ending `(D<n>)`, a part
  letter allowed after the id (`D<n>a —`, `(D<n>b)`), or a part marked after it (`D<n> 3c —`, `D<n>-1:`,
  `D<n> (a) —`, one letter, `D<n> (1/2) —`, `(D<n> 2)`), or a `Deliverable: D<n>` line — the id alone; a scope before the id (`shell D<n>:`) is not read, and such a merge is named with `nstack deliver D<n> --merged <commit>`; one merged before the cycle started — on its start day, before the commit that accepted it (`.nstack/handbook/project.md`) — is carried over, and its criteria
  are then answered only by what the cycle file names for it, such as the issue holding a person's answer. `out-of-cycle` is not its path, and its hold ended
  with the closed cycle (`nstack unclaim` says so).
- **An urgent fix** outside the cycle — an incident, a production defect — goes in a pull
  request with the `out-of-cycle` label and the line `Out of cycle: <reason>`.
- **A deliverable's state** is written in the cycle file at framing (`proposed`, then `ready`:
  testable criteria, set by the framer, confirmed when the decider accepts the cycle), on a
  re-framing (`deferred`, `dropped`), and at the closure (`accepted`, by
  `nstack deliver --write-states`) — never during delivery, and never in a delivery's pull request.
  In between, `nstack plan` reads it: *held* from its claim, *delivered* from its record
  (`nstack deliver D<n> --held '#<pull request>'`, kernel §2 step 12, `.nstack/handbook/project.md`);
  it asks the decider nothing. It is accepted when each of its criteria is held by a scenario of a merged sheet, or by an
  answer in the acceptance issue the cycle names beside the state (`.nstack/handbook/05-workflow.md`
  §7); a criterion only a person can try waits for that answer. A spike outside the code is held
  by a decision record when it binds the project (*Decisions* below), otherwise by a line of the
  log issue it was run under — the project's, or its module's —, which its section links: with no merge it has no record, and the closure
  writes its `accepted` by hand beside the states `--write-states` wrote, citing that line. Where
  approval is waived (§3), the decider's word is quoted once, at the closure, for the cycle. A rule
  sees that a merge exists, not that a criterion holds: the closure reads the records before it
  writes.

## 5. The end of a cycle

In order: the decider's choice, when the end date came first; `nstack deliver --write-states`; the open issues sorted by another session; the decisions
due read, and a tooling review offered (*Decisions*, last row); the closure written, and `status` set
last. Each is below.

**Every deliverable delivered or accepted** — `nstack deliver --write-states`, and `nstack plan --prune` for the empty start branches a deferred deliverable left, then write the closure: what was delivered, which success
criteria moved, what was deferred, and **which documents the cycle brought current** — the
front page and the module map first, each with its pull request; set `status: closed`,
`outcome: completed`, `ended_on`. A next cycle carrying `accepted_on` is set `status: accepted` in the
same pull request; its `start` becomes the closure's day when it is not, and its `end` follows the appetite.
A success criterion the decider says moved is recorded under `success:` in the front matter, at
any closure — by its number in the charter, `met`, or `observing` with the day observation
started; the latest record is its state, and `nstack plan` counts the criteria met.
When a spike refutes what the charter rests on, present stopping the project too.

**The end date reached first** — the circuit breaker: nothing is extended. Present the
three choices, with the state of every deliverable. Whichever is chosen, `nstack deliver --write-states` comes
first, while the cycle is still accepted: it is what brings the records into the cycle file.

| The decider chooses | `status` | `outcome` |
|---|---|---|
| Ship what is delivered or accepted | `closed` | `shipped` |
| Frame a new cycle, with a new appetite | `stopped` | `reframed` |
| Stop the project | `stopped` | `stopped` |

A next cycle carrying `accepted_on` starts here only on `shipped`, as on a completed closure. On `reframed` or
`stopped`, the word was given for another situation: it stays `proposed`, and `nstack plan` asks the decider again.

**The open issues, sorted.** Before the closure is written, a fresh, read-only session — not the
framer, who would judge their own cycle — reads every open issue and sorts each as **done** (the
merge that did it), **duplicate** (the issue or deliverable that holds it), **obsolete** (the decision
or change that removed it) or **kept**, with that evidence. The framer closes the first three with
their reason and the evidence in one comment each, and the kept ones are where the next framing
reads its candidates. Nothing closes on age alone: an old issue is open work until evidence says
otherwise.

The closure is where the next framing starts. When `nstack plan` says the charter's goal is
reached — every success criterion met —, present it: the decider says whether the project is
finished.

## Decisions

A decision lives in a record, never in the charter, the cycle or a conversation
(`.nstack/handbook/06-decisions.md`): one register of each kind at the project's root —
`docs/pdr/` for the product, `docs/adr/` for the technique — and `Scope: module <name>` when it
concerns one module.

| When | Then |
|---|---|
| An accepted charter has to change — a constraint, a user, what the project is not | A **PDR** first, which the change cites; the charter is never rewritten in place (`nstack pr-check` warns, C9) |
| The framing chooses a module, a stack, a contract | An **ADR**: the module's creation decision is one |
| A spike's result binds the project | A PDR or an ADR; otherwise a line in the project's log issue |
| A cycle's **closure** | Read every decision the plan names as due (C10): its criterion names this cycle, or a date in bold, `**YYYY-MM-DD**`, its end reached. The record gains one line under its criterion, *Read at <cycle>'s closure, <date>: met \| missed \| superseded*, and nothing else; a *missed* one is the decider's to answer, by a new record or the removal condition. Among them, offer a **tooling review** (`tooling-review.md`), replayed from the last one's decisions and what the cycle measured — a module created, a friction, a tool's criterion read; the decider may decline it |
