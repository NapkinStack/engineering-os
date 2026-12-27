# 05 — Workflow

## 1. The reversal

The classic workflow is: *understand → code → test → review*.

With an agent, that workflow collapses for a simple reason: the "code" step no longer
costs anything, so it saturates the steps after it. The project produces, faster, what
nobody has time to verify.

The OS reverses two things:

1. **The oracle before the generation.** The success criterion is executable and red
   before the first line of code.
2. **The review budget at the entrance.** The size of the batch is constrained *before*
   generating, not observed afterwards.

---

## 2. The loop

```mermaid
flowchart TD
    A["Task"] --> B{"Trivial?"}
    B -->|Yes| B1["Do it directly<br/>+ local validations"] --> M

    B -->|No| C["FRAME: intent, scope,<br/>out of scope, risks"]
    C --> C2["SCOPE: identify THE module,<br/>load the bounded context"]
    C2 --> C3["INVENTORY: what exists already,<br/>here and in established tools"]
    C3 --> G{"Batch ≤ review<br/>budget?"}
    G -->|No| G1["Split it<br/>and start again at framing"] --> C
    G -->|Yes| D["ORACLE: write the executable<br/>success criterion — no wait:<br/>the plan goes in the pull request"]
    D --> E{"Oracle<br/>executable?"}
    E -->|No| E1["Do not generate.<br/>Make the criterion verifiable<br/>or send the framing back"] --> D
    E -->|Yes| F["Oracle RED — commit"]

    F --> H["IMPLEMENT the<br/>minimal change"]
    H --> I["VALIDATE: actually<br/>run the checks"]
    I --> J{"Green?"}
    J -->|No| J1{"3rd consecutive<br/>failure?"}
    J1 -->|No| H
    J1 -->|Yes| J2["STOP — report:<br/>assumption or framing is wrong"]
    J -->|Yes| K["SELF-REVIEW the diff:<br/>scope, side effects, regressions"]

    K --> L["DOCUMENT the<br/>sources of truth affected"]
    L --> S["SYNC: bring the branch current<br/>before its pull request"]
    S --> M["SUMMARISE: done / verified /<br/>assumed / not verified / risks"]
    M --> V["VERIFY: a verifier who is not the author<br/>runs the test sheet — when §7 requires one"]
    V --> N["Approval + checks"]
    N --> Z["CLOSE: once merged and each criterion held,<br/>nstack deliver; the branch is gone —<br/>forge, workstation, worktree"]

    style D fill:#1f2937,color:#fff
    style F fill:#1f2937,color:#fff
    style J2 fill:#7c2d12,color:#fff
    style G1 fill:#7c2d12,color:#fff
    style E1 fill:#7c2d12,color:#fff
```

**Legend** — dark grey: the oracle, written and seen red before any code · red: stop and
go back · the verification comes from someone other than the author.

---

## 3. The oracle

> The oracle is a task's **executable** success criterion, written and seen failing
> before the generation.

Depending on the task it can be: a unit or integration test, a contract test, a fitness
function, a migration check, a performance budget, an accessibility test.

### Why watch it fail first

A test that has never been red proves nothing: it may pass because it tests nothing. That
is a particularly frequent failure mode with generated code, where test and
implementation are born together and agree on a shared mistake.

### When the oracle is impossible

This is not a marginal case, and it is not an excuse to skip the step. It is a diagnosis:

| Cause | What to do |
|---|---|
| The acceptance criterion is subjective | Restate it as an observable behaviour |
| The task is exploratory | Requalify it as a *spike*: the deliverable is knowledge, not code. Its criteria name what is recorded and the threshold read against it, and **a refuted result is a delivered one**. A spike that measures a step through an imitation of what that step sends — a request, a file, a prompt — first shows the imitation sends the same, byte for byte, as the step does |
| It waits on someone outside the project | It is a dependency with a date, not a deliverable (`.nstack/playbooks/framing.md`) |
| The area is untestable | Make it testable first — that is a task in its own right |
| The need is vague | Back to framing; it was not *Ready* |

In every case: **do not generate while waiting**.

---

## 4. The review budget

This is the most useful quality gate in the OS, because it applies **before** the
generation instead of observing the damage afterwards.

> The project's real throughput is its verification throughput, not its generation
> throughput.

The budget is an explicit ceiling, set for the project: its answers `review_budget_lines` and
`review_budget_files`, 400 lines and 15 files by default, read alike by CI and by `nstack attest`,
as the base branch holds them: a pull request never sets the budget it is measured by. The decider
changes them — `nstack config review_budget_lines 600` lays the change on a branch, for a pull
request a human approves; the pull requests after its merge are measured by it. `MAX_LINES` and
`MAX_FILES` in the environment override them for one run; the scope check says which source it took. The default follows SmartBear's study of 2,500
reviews at Cisco (Cohen, *Best Kept Secrets of Peer Code Review*, 2006): past 200 to 400 lines in one
review, the rate at which a reviewer finds defects drops. A larger budget is the
decider's to choose, knowing that. A *lot* — several deliverables of one module in one pull request, up to
`lot_size` — is one review by one verifier, measured by the same budget: the budget bounds
what one reviewer reads, never how many deliverables it covers (`.nstack/playbooks/coordination.md`, *Group a lot*). Adjusting it per module, by criticality, is not automated: it
is in the automation backlog. It covers:

| Dimension | Ceiling |
|---|---|
| Lines changed (excluding generated and lock files) | `review_budget_lines` |
| Files touched | `review_budget_files` |
| Modules touched | **1** |
| Contracts changed | 1, and a dedicated PR |

`nstack config` shows the project's values: starting points to calibrate, not truths. The principle
matters more than the number: **the batch must be reviewable in one session of attention**, with room
to spare for the files, the sheet and the evidence read beside it. A reviewer with a small context
window may need a lower budget; a larger window is no reason to raise it.

`nstack pr-scope` leaves out lock files and generated names (`*.generated.*`, `generated/`, the
skills), and every path the project's `.gitattributes` marks `linguist-generated` (any value but
`false`), which GitHub also folds in its diffs. A tool's output that no name gives away is declared there, as the licence notices a
dependency tool writes; the line that declares it is in the diff a reviewer reads.

**Going over.** The check reports, it does not block automatically (except for modules
touched, where it does block). A justified overrun — code generation, a mechanical
migration, a mass rename — goes through an explicit label. What matters is that the
overrun is **visible and counted**: the rate of over-budget pull requests is a health
indicator (`10-measurement.md`).

Never produce a huge pull request simply because the agent can generate a lot of code
quickly.

**Bringing a branch current before its pull request.** Fetch the default branch and merge it
into yours as the last thing before opening the pull request — and again when the forge
shows a conflict while it waits. Whoever wrote the change settles its conflict in minutes;
whoever approves it finds it too late and has to guess. What is numbered in sequence — a
decision record, a row in a register — takes its number at that moment, not when the work
started: two branches that each took "the next one" on the same morning meet on the same
line. It narrows the window and does not close it: a pull request merged while yours waits
can still conflict with it, and the branch is brought current again by its author. A file every
pull request writes to — a changelog, a register — is where that window always opens: write
each change's entry as a file of its own, assembled at the release, as towncrier's
`newsfragments/`, changesets and scriv do, and two pull requests never meet on its line.

**Splitting a change into pull requests that sit on one another — a stack.** A deliverable too
large for one review budget is split into parts, each opened on the branch of the part below,
the bottom one on the default branch. nstack needs no stack tool and ships none: GitHub's stacked
pull requests, a CLI such as gh-stack, Graphite or Git Town, and Gerrit's relation chains all
make the same shape, and plain git does too. What holds for each part:

- **its own review.** A part is measured against the part below — the budget, the one module,
  its authors and its sheet — as the forge's run reads it, its base being that branch. Each
  part names the deliverable (`D<n> (1/3) — …`), carries its own sheet when the module asks for
  one, and is signed on its own (T2): its verifier wrote none of its commits, nor the merge that
  brought the part below in — an agent's merge names its session;
- **its own record**, where the checks are attested: a record belongs to a head, and each part
  has one. While the part below is open, attest a part against it — `nstack attest --base
  origin/<the part below> --body-file <its description>` —; against the default branch, which is
  the default, the run measures every part beneath it with it, and its P2 warns of a budget the
  part alone does not exceed. Once the part below has merged, the part's base is the default
  branch again. On GitHub, the run of a part whose base no rule covers reads the default
  branch's rules to know whether the record's status is required, as its landing will
  (`07-governance.md` §7);
- **one turn for the stack**: it takes the default branch in once, when its turn to land comes —
  the bottom part by a merge of the default branch, each part above by a merge of the part below
  (*Up to date before merging*, below) —, and the moved heads are attested from the bottom up.
  The other pull requests wait untouched meanwhile;
- **landed from the bottom**: in one gesture where the forge lands a stack (GitHub's stacked pull
  requests, a Gerrit chain), and only then does the one update hold for the whole stack. Part by
  part, as below, each part that follows is moved onto the default branch after the merge
  beneath it — a `rebase --onto` after a squash —, so it is updated and attested once more.
  Once every part is merged, `nstack deliver D<n>` reads each part's merge (`project.md`).

Three things the forge and the sheet do when a stack lands part by part, to know before the first merge:

- merging the first **and deleting its branch** closes the next one, which was opened on it:
  merge without deleting, point the next at the default branch, then delete;
- the next one's head moves when the default branch is merged into it, and a sheet is tied to
  the commit tested. When that merge brings no file the branch did not already carry, the two
  commits hold the same tree and the sheet stands; when it brings one, the automated scenarios
  are run again at the new head — unless it changed nothing their modules read (§7);
- a **squash** merge writes the first one's work as a new commit, and the next branch still
  carries the old ones: it conflicts with what it already holds. Note the merged branch's last
  commit before the branch goes, move the next one onto the default branch, `git rebase --onto
  <default> <that commit>`, and push it with `--force-with-lease`: a forced push dismisses an
  approval it already had — where the plan has no ruleset to dismiss it, `pr-check` says it
  (R1) (`07-governance.md` §7).

**Up to date before merging** (G22). Two pull requests each green on its own base can turn the
default branch red together — one starts reading what the other starts providing —, so the
ruleset merges a branch only once it carries the default branch: what the checks judged is what
lands. Three habits keep that from costing the team:

- **update at the last moment**: only the pull request about to merge — reviewed, green — takes
  the default branch in; the others wait their turn untouched. One update per merge, not one per
  open pull request each time another merges. Where stale approvals are dismissed (G13), the
  approval comes after that update, not before it;
- **update by merging the default branch in, never by a rebase**: a rebase rewrites what was
  approved; a merge adds one commit that brings the default branch, which the approver reads as
  that, and `pr-check`'s R1 counts as covered when it carries nothing of its own. Where stale
  approvals are dismissed (G13), GitHub asks the approval again after an update — measured: a
  merge of the default branch whose tree equalled the approved head's still dismissed it —; the
  approver then reads only what the default branch brought. Where an agent approves, the update is
  the last push, and another identity than its pusher's approves it (G21). The squash keeps the
  default branch's history one commit per pull request;
- **one merge at a time**, then the next pull request's turn: it takes the default branch in, its
  checks run again — where they are attested, `nstack attest` on the updated head, whose status
  the ruleset waits for, and which keeps a module's checks while nothing they read moved (§7) —
  and it merges.

**Many pull requests ready on one slow module.** The habits above assume one merge waits at a
time. Where two or more pull requests are ready on a module whose checks take long, or more than
one person or agent lands, each merge sends every other one back to an update and a full run,
unless somebody holds the order. Hold it then, by hand, where the whole team reads it: a comment
on each pull request, or a line in the team's tracker when there is no forge — never a file on the
default branch, whose every line would move it and send the entry whose turn it is back to an
update. With no forge and no tracker, the lander's own list is the order, and each merge's message
says what it landed.

- **One lander.** The person or agent who lands says so there; nobody else updates a waiting pull
  request. Another takes over by saying so in the same place.
- **First ready, first landed.** A pull request enters the order when it is reviewed — not yet
  approved where stale approvals are dismissed (G13) —, its sheet signed and its checks green —
  the CI's run or its author's `nstack attest` on its head, the run its review read:
  its author writes *ready to land*, or the lander writes it on the author's word, and the date of
  that word is its place; two at once enter in the order their authors gave. From then on the
  author pushes nothing to it: a push sends it back, and it enters again, last, once done.
- **One turn at a time.** The lander writes *turn taken* on the first entry, brings the default
  branch into it, and it alone is attested, re-signed and merged; the others wait untouched — no
  update, no attest, no re-sign. Two entries may hold turns side by side only when neither
  changes what the other's checks read: the modules they run, those they consume from or
  assemble, and every path outside the modules (§7, the inputs).
- **A turn is bounded**: a turn whose *turn taken* is two hours old — by the comment's date, or
  the tracker line's —, with no push, attest or signature on its pull request since, passes to the next entry; the lander writes whose turn
  lapsed. The lapsed entry keeps its place and takes the next free turn. A turn holds no work, so
  no one's word is needed to pass it.
- **A red landing attest leaves the order**: the lander writes why, the author fixes it, and the
  pull request enters again, last. Except when the failure is the default branch's own — the same
  check red on its tip, nothing of the entry's in it —: the entry keeps its turn, the fix lands
  first, alone, by its own pull request, and the turn goes on; leaving the order would send every
  entry after it round the same failure.
- **The order is coordination, not a guardrail**: a merge made outside it is still judged by the
  checks as it lands.

**Verify at the turn, once.** The verifier may make the first full verification at any head. At
the turn, the head the forge will merge is verified, so that its evidence is not spent twice:

1. the default branch is merged in and the head pushed — by its author when the lander cannot
   push to it (a fork that does not let maintainers edit): the lander asks, the turn waits;
2. `nstack attest` on that head — the **landing attest**: a module's checks run in full when the
   update moved what they read — a module's manifest is one of them —, and are kept when it did
   not, within the bounds of `07-governance.md` §7, and the same person attests: a lander attesting another's head runs them once — its line
   says which, *run in full* or *kept from* an earlier run; the sheet's check fails only because
   the signature names the earlier head;
3. where a sheet is owed, the verifier **re-signs** on the landing attest's record, kept or fresh, running nothing
   again: the rows follow this page's §7 for a new commit, with the landing head as the head, and
   mutants only on what moved since the signed commit (`verification.md`, *Mutants*);
4. where a sheet is owed, `nstack attest` again, to read the signed sheet into the record — a
   re-read: on the same head, base and engine, by the same person, the steps that read only the tree are kept from
   the landing attest (`07-governance.md` §7), and only what reads the description, the sheet or the forge runs: seconds;
5. where stale approvals are dismissed (G13), the approval, which reads only what the update
   brought; then the merge, and the next entry's turn. With no forge, the lander makes the squash
   (`git merge --squash`, then one commit: the title the pull request would have, its author
   kept as `--author`), whose message names the attested head: the record stays in the notes
   under that id once the branch is gone, and nothing else then points to it. The attest's
   `--body-file` is the description the review read, handed over by its author. Where the project
   asks for a human approval, that person's word is the merge's condition — nothing at the forge
   records it, so the merge's message names who gave it, and without a name the entry waits.

```mermaid
flowchart LR
    W["Ready to land,<br/>untouched"] --> T["Turn taken:<br/>default branch merged in"]
    T --> A["Landing attest"]
    A --> S["Re-signed on<br/>its record"]
    S --> R["Attest again:<br/>the sheet read"]
    R --> M["Approval where G13,<br/>merge"]
    M --> N["Next entry's turn"]
    A -.->|red| F["Leaves the order:<br/>the author fixes it"]
    F -.-> W
    P["Author's push"] -.-> W
    style A fill:#065f46,color:#fff
    style F fill:#7c2d12,color:#fff
```

**Legend** — green: the one full run a merge costs · red: a landing attest that failed · dotted:
back to the end of the order.

**Once merged, a branch is gone.** A merged branch is history, not a place to work: left
there, it is one more name to read past, and one day somebody builds on it. The forge
deletes it at the merge when it is set to (`G16`, `07-governance.md` §7) — a guardrail worth
turning on, and not the whole of it. Whoever merges looks: a merge made from a tool, or from
a worktree, may report the merge and leave the branch; a setting nobody could read may be
off. And the forge knows nothing of a workstation: the local branch and the worktree it was
written in go too, and `git fetch --prune` drops the names of branches that no longer exist.
After a squash the local branch is not an ancestor of the default one, and git refuses to
delete it as unmerged: it is deleted once its pull request is seen merged, not before. A
branch whose pull request was closed without a merge, or that never had one, is not
cleaned up in passing: its author says whether anything on it is still wanted.

---

## 5. The 3-failure circuit breaker

An agent looping on a fix is almost always treating a framing problem as a code problem.
Without an explicit stopping point it digs — and it digs fast.

```mermaid
flowchart TD
    A["Checks red"] --> B["Attempt 1:<br/>fix the apparent cause"]
    B --> C{"Green?"}
    C -->|Yes| OK["Carry on"]
    C -->|No| D["Attempt 2:<br/>question the diagnosis"]
    D --> E{"Green?"}
    E -->|Yes| OK
    E -->|No| F["Attempt 3:<br/>question the assumption"]
    F --> G{"Green?"}
    G -->|Yes| OK
    G -->|No| H["STOP"]

    H --> H1["Revert the speculative<br/>fixes that piled up"]
    H1 --> H2["Report: what was tried,<br/>what is ruled out, which<br/>candidate assumptions remain"]

    style H fill:#7c2d12,color:#fff
    style OK fill:#065f46,color:#fff
```

**Legend** — green: the loop exits normally · red: the stopping point, and what it
requires.

The key point is `H1`: **revert the speculative fixes**. Three failed attempts leave
behind code added "to see" that no longer has a justification. Leaving it in place is the
quietest way to accumulate debt.

---

## 6. Definition of Ready

Do not start a significant task without:

- [ ] a **deliverable of the current cycle**, ready (`docs/project/`), and held by you —
      `nstack claim D<n>` — in a framed project; an unframed one has no cycle, and the seven
      lines below are its whole definition of ready
- [ ] a goal understandable without a spoken conversation
- [ ] scope **and out of scope**
- [ ] the target module identified
- [ ] **testable** acceptance criteria
- [ ] known dependencies and contracts
- [ ] important constraints identified
- [ ] an acceptable level of risk

If a piece of information is missing without being blocking: move ahead with an
**explicitly stated assumption**, which will surface in the closing summary. If it is
genuinely blocking: ask for clarification, once, precisely.

Out of scope is often neglected although it is the most useful part: it is what prevents
gradual drift and opportunistic refactoring.

---

## 7. Definition of Done

A task is finished when the **applicable** validations have actually passed. Which ones apply
depends on the module's declared `criticality`. **This table is the only place that says
which** — nothing else in the framework holds a second version of it, and a check that
refuses a change reads it here.

Each row says who judges it:

- **machine** — a check, in CI or in `nstack attest`, fails when it is missing. You cannot forget it, and you cannot
  talk your way past it.
- **owed** — no check reads it. It is owed to a human, by name, and a row marked *owed* that
  nobody does is a decision the project took in silence.

The distinction is deliberate. A framework that claims CI verifies a UAT teaches its readers
to stop believing the rest of the table. **E2E is the honest case to look at**: a check can
read that a module declares an end-to-end command; it cannot read that the command runs
end-to-end scenarios rather than the unit suite under another name. A rule a one-line alias
satisfies teaches the alias, so that row is owed to a human.

| Validation | Judged by | prototype | standard | high | critical |
|---|---|---|---|---|---|
| Oracle green | machine | ✔ | ✔ | ✔ | ✔ |
| Lint, format, types | machine | ✔ | ✔ | ✔ | ✔ |
| Unit tests | machine | ✔ | ✔ | ✔ | ✔ |
| Fitness functions | machine | ✔ | ✔ | ✔ | ✔ |
| A frozen contract version proved compatible (V1) | machine | if there is one | if there is one | if there is one | if there is one |
| Contract tests | owed | if there is a contract | if there is a contract | ✔ | ✔ |
| Test sheet run by a verifier, with evidence | machine | — | if user-facing | ✔ | ✔ |
| Runbook present | machine | — | — | ✔ | ✔ |
| Every scenario re-run at the head commit | machine | — | — | — | ✔ |
| A test passed only on retry fails the run | machine | — | — | — | ✔ |
| A dependency bot's update carries the test sheet | machine | — | — | — | ✔ |
| Build | owed | ✔ | ✔ | ✔ | ✔ |
| Integration tests | owed | — | per risk | ✔ | ✔ |
| Security analysis | owed | — | ✔ | ✔ | ✔ |
| Affected documentation up to date | owed | — | ✔ | ✔ | ✔ |
| Accessibility | owed | — | if UI | if UI | ✔ |
| E2E on critical journeys | owed | — | — | ✔ | ✔ |
| Observability added | owed | — | — | ✔ | ✔ |
| Rollback verified | owed | — | — | per risk | ✔ |
| UAT | owed | — | — | as needed | ✔ |
| Post-deployment verification | owed | — | — | per risk | ✔ |

**Human review is not in this table.** Who must approve a change is not a property of the
code's blast radius but of the project's exposure — how many people depend on it, and what
the forge is able to require, and of what the project answers. It lives in `07-governance.md`
§7: a human code owner — or, where the project answers `approval: agent`, another contributor's
agent for a `prototype` or `standard` module.

**One round.** The framework asks for **one** sheet, run by **one** verifier who is not an
author. It never asks for a second adversarial round, and no check counts them. A project may
decide to spend more — on a module where it is worth it, recorded in its own ADR — and that is
the project's decision, never a requirement read out of this table. Rounds without a ceiling
are not free: **a late round introduces defects of its own**, in changes nobody had asked for.

**What separates `high` from `critical`.** At `high` the sheet is required and the verifier is
independent. `critical` adds three machine rows. The one that costs: **every scenario re-run at
the head commit** after the last fix — no confirmation stands in for a run. And no test may pass
only on its retry: `nstack e2e` fails a run whose command named one in `flaky.txt`. A dependency
bot's update carries the sheet. And the owed rows
that `high` leaves to judgement — rollback, UAT, post-deployment verification, accessibility —
become due. A module that holds a key, places an order, moves money or touches someone's
personal data is `critical`; one whose failure costs a day is `high`.

> **Never write "tests passing" if the tests were not actually run.** It is the gravest
> violation in the system, because it corrupts the one thing everything else rests on.

### The test sheet

Reading a diff tells nobody whether the product behaves as needed; an agent reads code as
well as a human. So a pull request that changes a module the table above asks a sheet of —
one a user sees, from `standard` up, and any module of criticality `high` or `critical` —
carries a **test sheet**: its scenarios in the description, written by the author, and the sheet *signed*
by the verifier, in an object of their own (*Signed by the verifier*, below). Editing
only a module's description — its manifest, `AGENTS.md`, `README.md`, `docs/` — changes no
behaviour and needs no sheet, a framework update included; a manifest that moves the module's
criticality or its user-visible surface does change the module. Both are read before and after
the change, and the stricter applies.

The rows below are an example, from a sign-in module. A sheet's own scenarios come from the
acceptance criteria of its deliverable; a lot's sheet holds each deliverable's, each row opening with
its id (`D<n> — Given …`) or saying it in a `Deliverable` column, signed by its one verifier. The id reads as
`nstack deliver` reads a title opening with one (`D<n> —`, `D<n> 3c —`, `D<n>:`); a `Deliverable` cell left empty
falls back to it. T2 refuses a lot's row that names none of its deliverables or another, and a deliverable of
the lot with no row — every deliverable of a lot, whichever of its files asks the sheet.

| # | Given · when · then | Kind | Result | Evidence | Commit | Confirmed |
|---|---|---|---|---|---|---|
| S2 | Given an account, when the password is wrong, then a message says what to do and the email stays typed | automated | passed | the CI run's trace | `e4f5a6b` | — |
| S5 | Given a 375-pixel-wide phone, when the keyboard opens, then the button stays reachable | explored | passed | emulator screenshot | `a1b2c3d` | `e4f5a6b` — three fixes under src/, none on this path |
| S8 | Given a real mailbox, when a reset is asked, then the email arrives | human only — no test mailbox | not verified | — | — | — |

- **Written before the code**, from the acceptance criteria: it is part of the oracle.
- **Waiting, not failing, until it is signed**: a sheet written and not yet run — every row's result
  empty (blank, a dash or the template's placeholder), and no signed sheet read — waits for its
  verifier. `nstack pr-check` says
  `WAITING [T2]`, `nstack attest` `WAITING [attest]`, both exit 3, the record holds that check waiting,
  and on GitHub `Test sheet and cycle` shows **pending**, never failed — a fault beside it shows failure. Any other finding of the run, or a row that does not read well (no
  scenario, an unknown kind, one result filled), fails as ever; a signed sheet with an empty result is
  the verifier's to fill, a fault. From a fork, whose run may not write a status, a wait shows as a failure.
  A sheet carried where none is owed waits the same way, until signed or removed. Where the checks are
  attested, a record whose sheet only waits is no fault of the record (A2): the run's own T2 judges
  the sheet. Where the status `nstack / local checks` is required, it stays pending until
  `nstack attest` runs again after the signature.
- **Signed by the verifier in an object of their own**: the description is edited
  by the author and the verifier alike, and nothing serialises the two writes — an edit made from
  an older copy erased a verifier's filled sheet. The verifier posts the sheet, with their
  `Verifier:` line and the results, as a **comment** of the pull request, or the body of a
  **review**. It counts as signed only posted by a verifier it names — a person from their own
  account, a collaborator of the repository; an agent session from its App — and never edited
  since: anyone may comment, and a collaborator may edit another's comment. A dismissed review
  signs nothing; the verifier's earlier signatures are the sheet's history (T4). The check judges the **latest** such comment or review, a review dated from its
  submission, in place of the description's sheet, and says each sheet it did not count; every
  scenario the description lists must be in it, in the same words (T1) — an author's later edit
  of the rows shows as a scenario the signed sheet lacks or words otherwise, and the verifier
  signs again, in a new comment. On GitHub,
  posting the signed sheet re-runs the check (the workflow *Sheet signed*); the `verified` label
  starts it where that workflow cannot, and is removed and added again for a later signature. A sheet signed in the description is read while no
  comment holds one, with a warning. Read where the forge is GitHub and the run reads the pull
  request — CI's run, and `nstack attest` with a token, whose record then holds the signed sheet's
  rows: once the verifier has signed, attest the head again. Off GitHub, the description's sheet
  is the one judged.
- **Run by a verifier who is not the author**: another agent session with a fresh
  context, or a human (`.nstack/playbooks/verification.md`). The session that wrote the code
  shares its misunderstandings. CI compares the verifier's name with the change's authors —
  the pull request's, the commits' GitHub accounts (read from their noreply addresses; off GitHub
  no other address names a person), and
  the sessions their `Agent-Session` trailers name — and refuses a match: a declaration
  checked against the history, not a proof of identity. Each person named must have a hand on
  the pull request — a comment or a review of their own, an edit of its description —: a name written over
  the author's own results is refused. The trailers are read on the pull request's own commits —
  an agent's merge for its session alone, never the forge's own "Update branch" merge:
  a squash merge writes the default branch's commit itself, and GitHub puts its co-authors in a
  paragraph after them — the session stays in the message, no longer as git reads a trailer.
  `git log -E --grep '^Agent-Session: <id>$'` finds a session's changes there.
  A bot's commit with no trailer is refused as an agent's that names no session, except for
  automation that runs no session: Dependabot, Renovate and pre-commit.ci (`dependabot[bot]`,
  `renovate[bot]`, `pre-commit-ci[bot]`). Their accounts still count as authors of the change.
  `github-actions[bot]` is not among them: an agent run in a workflow commits as it.
- **A dependency bot's update** — a pull request opened by one of these bots (when the forge says who opened
  it), whose every commit is by that same bot, committed by it or by the forge, co-authored by no one else — owes **no deliverable**
  and **no hand-run sheet**: the module's automated checks are its evidence, the approval the
  project asks for stays (`07-governance.md` §7). The matrix's row *A dependency bot's update carries the test sheet*
  keeps the sheet owed at `critical`. `pr-check` says the exemption in one line, never silently, and runs
  no cycle or hold rule (K1 to K5). A commit of a person, an agent or a second bot, another co-author, or a
  merge other than the forge's own *Update branch* (one that writes nothing of its own) ends it — read
  from the commits and the forge's opener, never the title: a bot's address written in a fork's commits
  is not the bot. Where the checks are attested, the bot runs no `nstack attest`: a person still attests
  its head, as for any pull request.
- **No result without evidence**, tied to the commit tested. A new commit does not send the
  whole sheet back:
  - a commit whose files are exactly the head's **is** the head: a hash changed by a merge
    that brought nothing sends no scenario back;
  - an **automated** scenario is **run again** at the head — CI replays it when the module
    declares `e2e`, so it costs nothing; its Commit cell takes the head commit. Where checks are
    attested, it stands when nothing its modules read moved since its run: the records of its
    commit and of the head hold the same `inputs` digest — the modules run, those they consume
    from or assemble, the files outside the modules, `contracts/` and `platform/` included, the
    project's records (`docs/project/`, `docs/adr/`, `docs/pdr/`) and the Markdown files at the
    repository's root (`README.md`, `CHANGELOG.md`…) left out, the engine and the
    person — and the run is at most 7 days old, the default branch moved by 20 commits at most. A
    module that reads something it does not declare is the risk: declare it in `consumes` — a
    record cannot be declared: a check never reads one —, and the default branch's own `Module
    checks` run catches what was missed once it runs that module. A commit with no record at all stands
    when git gives the same inputs digest at that commit and at the head, the commit is in the head's
    history, and it is as fresh as a record would have to be (the bounds above); otherwise T4 says what
    changed. A commit whose record exists and passed nothing, or that cannot be read from git, is the case
    to know: `pr-check`'s T4 says so — `nstack attest` with that commit checked out, and
    its rows stand without running them again —, as it says a digest that differs, with what
    changed — a module consumed, a shared file; or, when no file did, the modules run or the
    engine —, or a run past its bound. The forge's run, made at the push, comes before the head's record: where the
    ruleset requires `nstack / local checks`, it leaves a row that waits only for the head's record to that status, and says so;
  - one **explored** by hand keeps the commit its evidence was produced on, and the verifier
    adds a **`Confirmed`** column on the head commit saying **what moved since and why it leaves
    the result standing**. Reading three fixes is not the same work as driving six scenarios
    again, and the sheet should not charge the second for the first.
  - at criticality **`critical`**, nothing stands in for a run: every scenario goes again.

  A confirmation is not a round. A project that wants another adversarial round decides so
  itself; the sheet never demands one because a fix landed.
- **Kinds**: *automated* — replayable, run by CI through the module's `e2e` command, or
  through `test` for a module that declares no `e2e`;
  *explored* — judged by driving the interface; *human only* — what no agent can run, with
  the reason, listed apart for the approver.
- **A scenario that waits on a person** — a device, a real call, a colleague's machine — is
  not asked in a conversation, which nobody finds again, nor left in a pull request held open
  for days. It is asked in an **acceptance issue** (on GitHub, its form in `.github/ISSUE_TEMPLATE/`;
  elsewhere an issue of the forge, or the team's tracker), assigned to
  whoever runs it; their answer is a comment, and the sheet's Evidence cell links it. The same
  issue serves a deliverable several pull requests deliver: it says which criterion each
  sheet holds, and which nobody holds yet. It copies no criterion and sets no state — both
  stay in the cycle (`06-decisions.md` §9).

  **One issue is one trial, and it is closed when answered.** A person, a system, a set of
  steps: when each step has its answer, met or not, the issue is closed — by whoever ran it,
  or by the pull request that records the last answer (`Closes #`). An issue left open
  "until the deliverable is accepted" tracks nothing: a deliverable tried on three systems,
  or delivered by two modules, has as many trials, each opened when there is something to
  run. What a trial did not meet is fixed and tried again in another issue, or said in the
  cycle; the deliverable's state is never read from an issue being open or closed.

**`Confirmed` is optional**: a sheet no fix has disturbed never carries it. A later confirmation
joins an earlier one in the same cell, after a `;`, each clause starting with its commit:
`651e249 — <what moved>; deb508f — <what moved>` — a colon or a comma after the commit reads the
same; a refusal quotes the cell it read. The engine's pull
request check reads the sheet in CI: missing, unfilled, without evidence, verified before the
head and not confirmed on it, failed. Where checks are attested, each record also keeps the sheet's
rows as it read them, and the check compares the description with them: an **explored** row whose
Commit cell moved and whose evidence did not was never explored again, and fails — evidence names
its run (a link to that screenshot, video or trace), so a new run brings a new one. The commit it
moved from is the one the first record holding that evidence names: putting it back and confirming
the head passes, even after a record held the moved cell — and so does any ancestor of that
commit, where the row was explored before a record held it; a move to a commit that is not its
ancestor is said. A row a record
held and the sheet no longer shows is said, unless a line under the sheet says why it left —
`Removed: S3, S4 — <why>` —: whoever edits the sheet writes it, and the approver judges it. A scenario the
verifier removes in a signed sheet stays the description's until its author drops it there, with the
same line: until then T1 fails and names that move. A rebase or a squash drops the records of the commits
it rewrites, and what they read with them. Only this pull request's records are read: each names
the pull request it was made for — its number where the forge gives it, and its branch, the one
the checkout tracks — so a branch started on another's never reads that one's sheet. Attest on the
pull request's branch, one tracking it, or detached; a branch of another name is another's. The approver decides on the sheet; where the project answers
`approval: agent`, the approver of a `prototype` or `standard` module may be the verifier itself,
an agent under another identity than the author's (`07-governance.md` §7).

---

## 8. The closing summary

An imposed format, always in this order:

```
DONE           what was changed, one sentence per change
VERIFIED       the checks actually run, with their result
ASSUMED        the assumptions taken for lack of information
NOT VERIFIED   what was not tested, and why
RISKS          possible side effects, debt introduced, follow-ups needed
```

The last three sections are the most important and the most often skated over. A summary
with nothing to put under `ASSUMED` and `NOT VERIFIED` is almost always an incomplete
summary, not a perfect task.

---

## 9. Rules for changing code

**Before.** Understand the problem, look for what already exists, identify the local
conventions, the dependencies, the tests and the contracts concerned, assess the risks.

**During.** Stay inside the scope. The minimal change. **No opportunistic refactoring.**
Keep the module's existing conventions, even where you would have written them
differently. Do not introduce unnecessary complexity.

**After.** Inspect the diff line by line. Run the validations. Actively look for side
effects. Update the documents affected.

### On refactoring

Never refactor because the code "could be cleaner". A refactor must have a named reason:
removing coupling, reducing a measured complexity, enabling an identified evolution,
fixing an architectural violation, improving a measured performance, improving
testability, paying down documented debt.

A significant refactor is **isolated from the functional change**, in its own pull
request. Mixing the two makes review impossible: the reviewer can no longer tell what
changes the behaviour from what preserves it.

---

## 10. Postures

One person or one agent can hold several postures in a small team — except that the author
never verifies its own work, and never approves it.

| Posture | Held by | Mission | Never | Produces |
|---|---|---|---|---|
| **Framer** | An agent | Interview the decider; propose the charter, the cycle, the deliverables and their criteria, the modules | Decide; propose more than the need; split on day one without a reason | Proposals (`.nstack/playbooks/framing.md`) |
| **Author** | An agent | Deliver one deliverable — or a lot, up to `lot_size` of one module in one pull request —, within its criteria | Widen the scope; verify or approve its own work | The pull request and its oracle |
| **Challenger** | An agent session other than the framer's, or a human | Attack a discovery: pre-mortem, the four risks, counter-evidence | Rewrite the document; soften an objection | Objections with their evidence (`.nstack/playbooks/discovery.md`) |
| **Coordinator** | One agent, where several work on a project | Name each author its deliverable or lot, which the author holds; name each change's verifier, order the merges, address the decider alone | Verify or approve a change it wrote; work around a hold; decide for the decider | The merge order, one message per milestone (`.nstack/playbooks/coordination.md`) |
| **Verifier** | An agent session other than the author's, or a human | Run the test sheet against the change, before reading the diff | Fix the code; report a preference as a gap | Results and evidence (`.nstack/playbooks/verification.md`) |
| **Approver** | A human code owner — or, on `approval: agent`, another agent for a `prototype` or `standard` module | Decide the merge on the evidence | Approve without the sheet where one is required; approve what it pushed | The approval |
| **Decider** | The human who owns the project | Validate the charter, the cycle and its appetite; accept a change of scope; choose at the circuit breaker | Extend a cycle silently | Decisions recorded in `docs/project/` |
| **Owners** | The foundation team, a module's owner | Own the project's rules, or one module | Write a project rule into a framework file | The project's and the module's documents |
