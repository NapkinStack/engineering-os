# PDR-0029 — Many pull requests on one slow module: verify once at the merge head, in order, in batches when it pays

> Claims are labelled **[V]** verified (code `file:line` at v0.38.0, a primary source, or a measurement
> posted on #627), **[M]** model or design reasoning, untested, **[U]** unverified, with what would settle it.

- **Status**: Accepted (2026-12-08, on the decider's word), from #627; the independent analysis is
  posted there, with the pilot's measurements and the trust-model analysis (§0, §2.1, §6). The four
  questions answered, the fourth amended by the decider (§3.3), last section.
  **Amended 2026-12-25 (D426): built up to stage 3; stages 4 to 7 are not built** (*Build stages*)
- **Date**: 2026-12-08
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: `nstack attest` (record fields, kept steps, train), `pr-check` (A2, T4),
  `nstack e2e` (flaky names), manifests (a new rule, M14), a new `nstack land` (order, turns, trains), a new
  `nstack runs` (history), `nstack doctor` (G20 scope, information lines), the workflow handbook (§4, §7),
  the verification and tests playbooks, `08-quality.md`, `07-governance.md` §7, RULES, INSTALL;
  ADR-0006 amended (record fields, kept steps); a new ADR for the order and train refs

> The PDR describes **what the product must do and why**. Commands, answers, record fields and rule
> codes are named here because a user meets them; their internals belong to the ADRs named above.

---

## User problem

A team has several pull requests ready on **one slow module**: its checks run for about twenty
minutes, on one machine, one run at a time (an end-to-end suite that drives a desktop, hardware, a
licence). The forge's merge queue cannot help it:

- G22 merges a branch only once it carries main [V] (`docs/governance/workstreams.md`, D239). Each merge
  puts every other open pull request behind main, and because they touch the same module, its inputs
  digest changes and `_by_inputs` keeps nothing (`src/napkinstack/attest.py:499-521`) [V].
- Where checks are attested, a forge queue cannot pass an entry: nobody posts `nstack / local checks` on
  the commit a queue makes, and D346 makes that a G22 gap [V] (row D346).
- Off GitHub, or with no forge, there is no queue at all [V] (PDR-0018; analysis §2.3 profile d).

Measured on one pilot, 2026-11-30 → 2026-12-08 (posted on #627) [V, one data point]:

| What | Value |
|---|---|
| One attest of the slow module | ≈ 20 min; one at a time on the machine (`tests.md` §1 lock) |
| Throughput with six open pull requests on it | ≈ 1 merge per hour when green ≈ 3 attests per merge |
| Full attests per merged head | ≈ 2.0, the second mostly a **re-read of the sheet after the verifier signs**, not a failure |
| Failure rate, every up-to-date head (development included) | ≈ 14 % (n = 428); all fresh runs ≈ 19 % (n = 102) |
| Failure rate at landing (the head that merged) | defects ≈ 0; flakes ≈ 4 % of runs, 8 % of pull requests (13 of 165 saw a red then a green on the same commit) |
| The verify-at-turn trial (text only) | 25.5 min per verification cycle instead of 34.5; second attest 4 min 30, `Module checks` kept |

Three costs, in order of size: (1) attests a later merge makes useless, because nobody holds an
order; (2) a second attest per head to read the signed sheet; (3) whole-module re-runs for a flaky
scenario ("never re-run until it passes" is written, re-running is what happens). Batching only
attacks a fourth, smaller cost: one full run per merged pull request.

## Goal

On a slow module, each merged pull request costs about one full run of its checks, or less where its
history says batching pays — with what lands always judged as it lands, on any forge or none, and no new
step for a project that does not have the problem.

## Out of scope

- **Proving a workstation run honest.** A record stays evidence, never authentication (PDR-0013; the
  trust-model analysis §6.1).
- **A queue service, a bot, a daemon, a watcher of the forge's queue.** Nothing of nstack runs unless a
  person or an agent runs a command.
- **Speculative parallel builds** (one build per entry, GitHub, GitLab, Zuul). They buy latency with
  parallel compute; a project attesting on one machine has none to spend [V] (analysis §1.2).
- **Merging on GitHub or GitLab.** The merge stays the forge's gesture, by whoever may merge. nstack
  pushes the default branch only where the project says the default branch takes a push (§5).
- **Parallel end-to-end on one machine** (`evidence.sealed`): the project's harness work.
- **CI-only projects with fast checks**: nothing changes for them beyond D346's queue compatibility.

---

## Prior art

| Product / reference | Solution chosen | What we keep from it |
|---|---|---|
| GitHub merge queue ([managing](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)) | One `merge_group` build per entry; "Merge limits do not combine builds"; a failing entry leaves, the groups behind are rebuilt [V] | **Compatibility only** (D346): it saves no run for a project that attests |
| GitLab merge trains ([docs](https://docs.gitlab.com/ci/pipelines/merge_trains/)) | One pipeline per MR on target + those ahead; Premium only [V] | Same; the name "train" is the one users know |
| bors-ng ([README](https://github.com/bors-ng/bors-ng)) | One build per batch on a staging merge; **main fast-forwarded to the tested commit**; bisection; archived 2024 for GitHub's queue [V] | **The fast-forward landing**: main only ever points at a tested tree |
| Mergify batches ([docs](https://docs.mergify.com/merge-queue/batches/)) | `batch_size` or `{min,max}`; split on failure, bounded by `batch_max_failure_resolution_attempts`; `skip_intermediate_results`; "pays off mainly when most pull requests pass" [V] | **A bounded failure resolution**, and the risk the market accepts: the tip vouches for the batch |
| Zuul dependent pipeline ([gating](https://zuul-ci.org/docs/zuul/latest/gating.html)) | Window +1 per success, halved per failure, floor and ceiling [V] | **The adaptive window**, without a model to estimate |
| Trunk merge queue ([batching](https://docs.trunk.io/merge-queue/optimizations/batching), [parallel queues](https://docs.trunk.io/merge-queue/optimizations/parallel-queues)) | Parallel queues by impacted targets; anti-flake protection "essential companion to batching" [V] | **Lanes by module**, and flakes handled before batching |
| Gerrit `copyCondition` ([config-labels](https://gerrit-review.googlesource.com/Documentation/config-labels.html)) | A vote carried to a new patch set with no code change [V] | Already nstack's D93 (same tree) and D223 (same inputs) |
| Gradle test-retry, Playwright `retries` + `--fail-on-flaky-tests`, Bazel `flaky_test_attempts`, pytest-rerunfailures, cargo-nextest `--retries` | One bounded retry of failed tests, the pass reported **flaky**, a switch to refuse it (#627 comment, 2026-12-08) [V for Gradle and Playwright as quoted on #627; U for the others' exact reports] | **Retry once, in the runner, name it, count it**; a strict module refuses it |
| Dorfman, *Ann. Math. Stat.* 14(4), 1943 | Group testing: best group ≈ 1/√p | **The size suggestion**, from the project's own measured p |
| ADR-0007 (holds) | A branch whose empty commits are events; the remote refuses a second writer that does not descend [V] | **The order and the turn**, the same way, on any forge or none |

**The convention the user already knows**: a merge queue — enter, wait for your turn, the queue tests
what will land and merges; a failing entry leaves. On a project that attests, the queue is a list
nstack keeps in git and the person or agent who lands moves it on; the train is the batching queue
(bors, Mergify), not the speculative one.

**Why depart from it**: the forge's queue runs CI per entry, and an attested project has nothing that
answers a queue entry (D346). Off GitHub there is no queue. What nstack adds is only what a
single-machine, attested, forge-neutral project cannot get elsewhere.

---

## Options considered

| Option | What the user experiences | Cost | Chosen? |
|---|---|---|---|
| Do nothing | ≈ 3 attests per merge on a contended module; flakes re-run by hand, unnamed | 0 | No: measured on #627 |
| A. Text only: one merge at a time, update at the last moment (today's §4) | The habit is written; nobody holds the list; two agents update and attest at once | 0 | Kept as the floor, not enough with several agents |
| B. A written list in a file of the repository | Every entry or exit is a pull request to main | A review per queue move | No: heavier than the problem |
| C. The forge's labels, milestones or issue comments as the list | Works on one forge | Forge-specific (P10) | No |
| D. The forge's merge queue with a local attester answering each entry | A daemon or a person on call within the status timeout; one attest per entry anyway | High, GitHub/GitLab-only | **No** (analysis §4 iii; D346) |
| **E. An order kept in git refs (`nstack land`), turns per lane, verify at turn, a cheap sheet re-read, bounded flaky retry, a history** | Enter once, land at your turn; one full run per merge | Medium, forge-neutral | **Yes** |
| **F. On top of E, trains: `nstack land --train` attests k pull requests once, where the history says it pays and the decider turned it on** | Fewer full runs; intermediate trees untested | Medium–high | **Yes, staged and gated on evidence** |
| G. Bisection of a failed train | Fewer runs at k ≥ 6 and p ≤ 5 % only [M] | High | No: k ≤ 4 falls back one by one at equal or lower cost [M] (analysis §2.1) |
| H. An engine-level re-run of a failed `Module checks` | A second 20-minute run per red, "re-run until it passes" at module grain | High | No: the retry is the test runner's, per failed test |

---

## Decision

### 1. The merge order: one list per default branch, lanes by module, one turn per lane

1.1 **The order lives in git**, on a branch of nstack's own, `nstack/land/<default branch>`, whose empty
commits are its events — the hold's mechanism (ADR-0007), on any forge or none. Events:

| Event | Says | Trailers |
|---|---|---|
| `enter` | a pull request (or, with no forge, a branch) is ready to land | `Land-Event`, `Land-Pull: #12` (or `Land-Branch`), `Land-Person`, `Agent-Session` |
| `turn` | its turn is taken: it alone in its lane is updated and attested now | the same, and `Land-Lane: <modules>` |
| `landed` | it merged, as commit `<sha>` | `Land-Merged: <sha>` |
| `leave` | it left the order, and why (refused at review, a red landing attest, withdrawn) | `Land-Why` |
| `train`, `window` | §5 | §5 |

Two writers race as two claims do: the remote takes the first and refuses the second, which fetches
and appends again [V for holds, `hold.py:1-30`; M for this use]. G20 widens to `nstack/land/**` (cannot be
force-pushed nor deleted) where the forge has rulesets. The pre-push identity check reads a push of the order
as it reads a hold's, its ref alone, no file of the project to judge (`fitness-before-push.sh:46,84`, D347).

1.2 **Commands** (each says, in its help, what it is for and when to use it):

```bash
nstack land '#12'            # enter: ready to land; prints its place in its lane
nstack land                  # the order: each lane, its turn, who holds it since when, what waits
nstack land --next           # take the turn of the first entry whose lane is free, update it, print what to do
nstack land --leave '#12' --why "<why>"
```

`--next` takes the turn, merges the default branch into that head (`git merge origin/<default> -m … -m
"Agent-Session: <id>"`, never a rebase — `05-workflow.md` §4), pushes it, and prints the next gesture:
`nstack attest`. Once the merge is seen on the default branch, the next `nstack land` writes `landed`
(the squash's tree equals the attested head's tree, which G22 guarantees [M]; with no forge, the pushed
commit itself).

`--next` pushes onto a branch its author may still hold. Entering says the work is done: from `enter`, the
author's own push to the head sends the entry back to waiting, said by `nstack land` with the commit, and the
next `--next` passes over it until it enters again. A head the lander cannot push — a fork that does not let
maintainers edit — is updated by its author at the turn: `--next` takes the turn and prints that gesture,
for the author.

1.3 **Lanes.** Two entries may hold turns at once when neither's change can move what the other's checks
read. Entries A and B **conflict** when:
- A changes a file under a folder B's `Module checks` reads (`attest.input_scope`: the modules B runs, those
  they consume from or assemble), or B one of A's; or
- either changes a shared path — outside every module folder, `contracts/` and `platform/` included,
  records excluded (`attest.is_record`) — which every module reads (ADR-0006 decision 2).

A turn goes to the first entry in order that conflicts with no earlier entry still waiting or holding a
turn. A shared-path change is a barrier: it waits for the lanes to empty, and they wait for it. This is
Trunk's "parallel queues by impacted targets", computed from what D223 already keys on: an entry in
another lane, updated after a merge it does not read, keeps its `Module checks` [V] (`attest.py:499-521`).

1.4 **The others wait untouched**: no update, no attest, no re-sign until their turn. Their development
attests stay as they are; nothing reads them for the landing.

1.5 **A turn is bounded**: it lapses after `land_turn_minutes` (an answer, default 120; [M] about six times a
20-minute attest) without an event; the next `--next` may take the lane over and says whose turn lapsed.
A person's word is not needed: a lapsed turn holds nothing anyone owns (unlike a hold, which holds work).

1.6 **The order is coordination, not a guardrail.** G22 and the attest stay the barrier (P3): a merge made
outside the order is still judged as it lands. `nstack land` says a merge on the default branch that
skipped the order (no `turn`), as information.

1.7 **Off by default.** Nothing asks for it. The handbook says when it pays: two or more pull requests ready
on one slow module, or more than one person or agent who lands. A project of one person with one open
pull request never meets it.

### 2. Verify at turn: the landing attest is the one the verifier signs on

2.1 **The sequence at a turn** (`05-workflow.md` §4 and §7; `verification.md`, *Run each scenario*):

1. `nstack land --next` — the head is updated (or by hand: merge the default branch in, push).
2. `nstack attest` on the updated head — the **landing attest**: `Module checks` runs in full (the
   update moved its inputs) or is kept (another lane's merge did not). `Test sheet and cycle` fails only
   on the sheet not yet signed for this head; the record says `attested: 4 of 5`.
3. The verifier **re-signs** on that record's evidence. The first full verification was made earlier, at
   any head; at the turn, only:
   - automated rows: Commit cell = the landing head, Evidence = the landing record's run (its
     `.evidence/` audit, or the evidence branch); nothing re-run by the verifier;
   - explored rows: `Confirmed` on the landing head, naming what the update moved, re-explored only when it
     moved what the scenario reads;
   - mutants: only on what moved since the signed commit (`cargo mutants --in-diff`, Stryker
     `--incremental`), none when no file of the change, its tests or what they consume moved (#627, decided);
   - at `critical`: every scenario run again at the head, as today — the turn is where that is cheapest.
4. `nstack attest` again — the **sheet re-read** (§2.2): seconds, not minutes.
5. Where stale approvals are dismissed (G13), the approval comes now, reading only what the update brought;
   then the merge.

2.2 **The re-read costs no second run.** A check, and each step of a check, declares what it reads:

| Check, step | Reads | Kept from the same commit's record when |
|---|---|---|
| Fitness functions | tree | same commit, base commit, engine, person |
| PR scope and review budget | tree, base, labels | the same, and the same labels |
| Hooks and secrets — hooks on every file; secrets in history | tree, history | same commit, engine, person |
| Hooks and secrets — no session link | description, commit messages | never kept: runs again (milliseconds) |
| Test sheet and cycle | description, signed sheet, forge | never kept: runs again (seconds, one read of the pull request) |
| Module checks | inputs (D223) | as today: same commit (D166) or same inputs digest (D223) |

Today only `Module checks` is kept (`attest.py:83`, `kept=True`), so the re-read still ran the hooks and
gitleaks over the whole history: the pilot's 4 min 30 [V]. A step kept carries `kept_from`, as a check
does (ADR-0006 decision 3). `--again` runs everything. The same-person rule stays: whoever made the landing
attest makes the re-read (the identity is part of the key, D223).

2.3 **What pr-check reads, unchanged**: A1/A2 — the latest record of the head, complete, passed, not
voided, nothing kept from a voided run (`pull_request.py:1305-1370`), or the required status where the
ruleset requires `nstack / local checks` (D221); T1 — every description scenario in the latest signed
sheet; T4 — an automated row at the head stands; at another commit it stands on the same inputs digest
(D223); an explored row moved is confirmed; `critical` re-runs everything (`pull_request.py:211-219`).
Verify at turn needs no new rule: every row's commit is the landing head.

2.4 **Expected effect**: ≈ 2.0 full runs per merged head → ≈ 1 + the flake re-runs left after §3 [M, from
the pilot's 2.0 measured with the second "mostly a sheet re-read"]; the trial's 34.5 → 25.5 min per
verification cycle falls further by the re-read's 4.5 min [M].

### 3. Flaky tests: one bounded retry in the runner, named in the record, quarantined on the second time

3.1 **The project's test runner retries only the failed tests, once** (Playwright `retries: 1`, pytest
`--reruns 1`, nextest `--retries 1`, Gradle test-retry `maxRetries = 1`; the module's command chooses —
P1). A pass on retry is green and **named**; two failures stay red. The engine never re-runs a check.

3.2 **The names reach the record.** The module's `e2e` command writes one test name per line to
`$NSTACK_EVIDENCE/flaky.txt` (a plain list: any runner can write it; converting a runner's report is one
line of the module's command). `nstack e2e` reads it into the run's `audit.json` (`flaky: [...]`), prints
`FLAKY [e2e] <module>: <names>`, and the attest's record carries it with the module (§4). A test that fails
once and passes again on a **re-run of attest** on the same commit is also counted, as the module's flake
(§4), never as a test's.

3.3 **Quarantine on the second flake, dated, owned, never silent.** A name flaky in two records within
30 days is said by `nstack attest` and `nstack runs`: `quarantine due: <name> (flaky at <c1>, <c2>)`. A
quarantine is declared in the module's manifest, where the reviewer reads it:

```yaml
evidence:
  quarantined:
    - test: "sign-in › keeps the email typed"
      issue: "#214"
      owner: "@alice"
      until: 2027-01-15
```

A new rule, **M14**, fails an entry without `test`, `issue`, `owner` or `until`, or an `until` more than 30 days after
the commit that sets it. An entry past its `until` (amended by the decider, 2026-12-08) is never
silent and never forgotten: a warning on each of the module's pull requests, of `nstack fitness` and of
`nstack runs`, naming its owner; a line of `nstack plan`'s *Needs you*; and the cycle cannot close
while one is past due — the closure fails until the entry is renewed, with a new `until` within the
30 days, or removed. A delivery pull request is never red by the date alone (the C10 precedent): the
debt stops the cycle's end, not the work. The runner skips a quarantined test;
nstack cannot see that, and says so in `tests.md` §5.

*Amended 2026-12-25 (D426)*: `nstack runs` is not built. `nstack attest` alone says a quarantine due;
one past its `until` is said by `nstack fitness` (M14, a warning), by `nstack plan`'s *Needs you* and by the
cycle's closure (C12, a failure).

3.4 **`critical` refuses the retry**: a new machine row of the §7 matrix, *A test passed only on retry
fails the run*, ✔ at `critical` only. `nstack e2e` fails a `critical` module whose run wrote a name to
`flaky.txt` (Playwright's `--fail-on-flaky-tests`, Gradle's `failOnPassedAfterRetry`).

3.5 **Text**: `tests.md` §5 and `08-quality.md` replace "never re-run until it passes" by this rule; what
they forbid stays forbidden — a retry that is unbounded, or silent.

### 4. Per-module history from the records

4.1 **Record fields**, added to `attested-checks/v1` (readers ignore unknown keys; ADR-0006 "stable field
names"; amended there):

| Field | Where | Says |
|---|---|---|
| `seconds` | each check, each step | its wall time; absent when kept |
| `modules` | `Module checks` | `[{name, criticality, passed, seconds, flaky: [names]}]`, from the `::group::` per module the script already prints (`check-modules.sh`) and the audits |
| `up_to_date` | the record | the base commit was the remote default branch's tip when the run started |
| `turn` | the record | the run was made at a turn of the order (§1), with the lane |
| `train` | a train tip's record | §5.4 |

*Amended 2026-12-25 (D415)*: `modules` is written ahead of the rest of this stage, as `{name, passed, seconds}`. It comes
from a file `check-modules.sh` writes, never from the `::group::` lines, which a module's own output may print. Flaky
names stay in the audits, `evidence` in the record. Stage 4 keeps its gate: only these two facts, a module's result and its
seconds, come before it, relayed as the decider's word on 2026-12-25; their approval of the pull request
that carries D415 confirms it. The other fields and `nstack runs` wait for stage 3's gate
(amended the same day, D426: they are not built).

4.2 **`nstack runs [--module M] [--days 30] [--json]`**, read-only, from the notes (fetched first), forge-free.
Per module, separated:

| Line | Counted on |
|---|---|
| development runs: fresh, failed | records not up to date |
| landing attempts: fresh, failed (defect: the commit then changed; flake: red then green, same commit) | records at a turn, or up to date on a head whose tree later reached the default branch's first-parent line — a forge-neutral "landed" |
| flaky tests, by name, with quarantine state | `modules[].flaky` |
| median and 90th-percentile seconds | `seconds` of fresh runs |
| full runs per merged head; kept runs per merged head | landed heads |
| ready backlog and serial capacity `60 / (T · cost)` merges an hour | the order's waiting entries, T, cost |
| the train suggestion | §4.3 |

Records written before the fields exist are counted where they can be (outcome, `up_to_date` derived as the
pilot did: `base_commit` against the first-parent line at `at`), and said as partial.

4.3 **The suggestion** (Dorfman): with q = landing failure rate (defects + flakes, after retries) over at
least 20 landing attempts, k* = argmin over k ∈ [2, 4] of 1/k + 1 − (1 − q)^k; printed as `train of k* would
spend ≈ x full runs per merged pull request instead of ≈ y`, with the condition of §5.8, and "no train" past
q = 20 % [M]. It never turns anything on.

### 5. Trains: `nstack land --train`

5.1 **What it does.** In one lane, it takes the first k waiting entries, builds the commits that will land,
attests the last one once, and lands the members in order, each costing only its cheap checks.

5.2 **How the steps are built, so that a member's own update gives the same inputs.** On M0, the default
branch's tip:

```
S1 = a commit on M0 whose tree is git merge(M0 into A's head)       — what A's squash will be
S2 = a commit on S1 whose tree is git merge(S1 into B's head)       — what B's update merges
Sk = …                                                              — the tip, attested
```

Each Si is a squash: one parent, the member's title as subject, its `Deliverable:` line, the lander's
`Agent-Session`; its author is the member's head's, its committer the lander — as a forge's squash records
them. The pre-push identity check judges `nstack/train/*` as a branch carrying files: a commit authored by
someone else and committed by the lander must pass it [U: D347 counts what, exactly; settled at stage 6]. The merge base of a member's head with Si−1 is the merge base with M0, as it will be with
the forge's squash of the members before it, so the member's later update merges the same three trees [M;
git's merge is deterministic for the same three trees, strategy and version — U across git versions,
which is why §5.5 compares digests and never assumes them]. A member whose merge conflicts, or whose
changed files overlap another member's, is left out of the train (it waits for its own turn): overlap is
where a later member most easily masks an earlier one's defect [M]. A `critical` module's change is never
a member (§5.9).

The steps are pushed to `nstack/train/<id>` (a branch: holds already travel so [V]), so that a reviewer
or a verifier checks any step out.

5.3 **The tip attest** runs `Fitness functions` and `Module checks` on Sk against M0 — the pull request's
own checks (scope, sheet, hooks over its messages) belong to each member's head and run there. The
module's flaky retry applies (§3). Its evidence goes to `evidence/train-<id>` for the verifier.

5.4 **The tip's record** holds, beside the usual fields: `train: {id, lane, base: M0, window, steps: [{pull,
head, commit: Si, inputs}]}` — `head` the member's head when the train was built, `inputs` the D223 digest
of Si against Si−1. It is bound to the tip commit and to each step's digest; it never names a commit
nobody can fetch.

5.5 **Two landings.**
- **Fast-forward** (bors), where the default branch takes a push from the lander: `forge: none`, or a
  project that answers `land_push: true` (default false; doctor says it is incompatible with a ruleset
  requiring pull requests, G1). `nstack land --train --push` pushes Sk to the default branch as a
  fast-forward; the server refuses it if the default branch moved, and the train is rebuilt on the new tip —
  its tip run kept by `_by_inputs` when the lane's digest did not move (D223) [M]. Main's tip is only ever a
  tested tree. Intermediate commits are untested as history only. Each Si is one commit per change, with its
  title: `deliver`'s reader and K3's form hold (D343) [M, to test].
- **One by one through the forge** (GitHub, GitLab, any forge with rulesets): at each member's turn, the
  member's head is updated as in §1, and `nstack attest` keeps `Module checks` **from the train** when:
  the tip's record passed it, is not voided, and is fresh (7 days, 20 default-branch commits; D223); the
  member is step i; and the head's inputs digest equals step i's. The kept check carries `kept_train: {tip,
  step}`. The cheap checks run. Other lanes may have merged in between: the digest, not the tree, is
  compared, as D223 compares it [M]. The digest hashes who runs the checks and which modules run
  (`attest.py:423-451`) [V]: a member keeps from the train only when its landing attest is made by the identity
  that attested the tip, the step's own base giving the same modules — so the lander of a train lands its
  members. The lookup is new: today's `_by_inputs` reads only the records of the branch's own history
  (`attest.py:505`) [V], and a tip is never in a member's; the member's attest reads the one tip the order's
  `train` event names, never a search across the notes. A member whose digest differs (a conflict resolved otherwise, an
  earlier member not landed yet, a new commit) is attested in full: the relief never applies by default.

5.6 **What pr-check reads** (forge mode):
- **A2** accepts a `kept_train` check only when it can read the tip's record from the notes, passed and not
  voided, listing this pull request at that step with the head's digest; otherwise A2 fails, saying which.
  `--void` of a tip voids every member's check kept from it (`kept_from_voided` widened) [M].
- **T4**: an automated row whose Commit cell is a train tip stands at the head when the head's record keeps
  `Module checks` from that tip at its step, outside `critical`. Explored rows: run at the member's own step
  Si (the tree that lands for it; D93 then holds where the head's tree is Si's) or confirmed at the head.

5.7 **Failure.**
- The module's runner already retried failed tests once (§3). A red tip whose failed tests are each named
  flaky in the last 30 days is run once more (Trunk's anti-flake; f → f²) [M]; any other red tip, or a second
  red, ends the train: the members go back to their places and land **one by one** (k ≤ 4: one by one costs
  no more than bisection [M], analysis §2.1).
- A train stopped midway — member j refused at review, its cheap checks red, withdrawn — leaves the default
  branch on step j−1, a tree never attested alone. `nstack land` and `nstack doctor` (information) say so:
  `train <id> stopped after #a, #b landed; #c left: <why>; <lane>'s tree on main is step 2, never attested
  alone — the next landing attest in this lane tests it`. Members after j wait for their own turns. Where
  CI runs `Module checks` on a push to main, that run covers it too.

5.8 **When it applies.** The decider's answer `trains` (`off` by default; `nstack config trains on` lays it
on a branch for review — a product risk, the decider's), and then automatically, per lane, only when
`nstack runs` shows over the last 30 days: q ≤ 10 % over ≥ 20 landing attempts; a median module run ≥ 5
minutes; at least two entries waiting. Otherwise `--train` lands one, and says why. Size: the window starts
at min(k*, waiting, 4), +1 after a passing tip, halved after a failed one, floor 1, ceiling 4 (Zuul); its
value is a `window` event of the order, so every lander reads the same one.

5.9 **`critical` lands alone**: a new machine row of the §7 matrix, *Lands alone, never in a train*, ✔ at
`critical`, read by `nstack land` from the stricter of the manifests, as `rerun_at_head` is.

5.10 **The verifier signs k sheets on one tip run.** Each pull request keeps its own sheet, signed in its
own comment (PDR-0026). Automated rows cite the tip's run and its evidence; explored rows are run at the
member's step. Each member's re-read attest is made at its turn. Accepted risks: §Risks R1, R2.

5.11 **D239's "no queue of our own", reversed, and #627's "no speculative batching" kept.** D239 rejected a
bot updating every pull request, a workflow re-checking every open pull request on each push, and a queue
of our own. The first two stay rejected. The third is reversed because:
1. the cost is not what D239 solved (two changes red together; G22 settles it) but one slow module whose
   runs are serial on one machine — measured ≈ 3 attests per merge;
2. no forge queue serves an attested project (D346), and a project off GitHub has none;
3. this "queue" is not a service: an append-only list in git, moved by whoever lands, as holds are;
4. a train lowers compute, which no forge queue does for one machine.
Speculation stays out (§Out of scope).

### 6. Forge queues: compatible, never driven

As D346 built it: the three workflows run on `merge_group`; G22 accepts a queue only where they do; a queue
that requires `nstack / local checks` is a G22 gap. nstack never watches a forge queue, never attests its
entries, and never maps a train onto it. A CI project that wants batching uses the forge's queue or a
third-party batching queue: the check names are the job names [V, analysis §2.3 b]. Revisited only with the
trust model's R2/R3 (a verifier workflow accepting a record whose tree equals a one-entry group's), a separate
decision.

### 7. The trust model

A record stays evidence bound to a commit; who may vouch is a separate decision (trust-model analysis
§6.1). A train record is bound to its tip commit and to each step's inputs digest; a member's record keeps a
check from it only through equalities anyone can recompute from git; a void reaches every member. Nothing in
this PDR authenticates a run, and nothing weakens what CI checks where it runs: on GitHub the five CI jobs
stay required (G4).

---

## Expected behaviour

```mermaid
flowchart LR
    E["nstack land '#12'<br/>enter"] --> W["waits untouched"]
    W --> T["nstack land --next<br/>turn: update"]
    T --> A["nstack attest<br/>landing attest, full run"]
    A --> V["verifier re-signs<br/>on that run"]
    V --> R["nstack attest<br/>re-read, seconds"]
    R --> M["approve, merge<br/>landed"]
    A -. red: defect .-> L["leave"]
    A -. "red: flaky, named" .-> A
    classDef run fill:#7c2d12,color:#fff
    classDef cheap fill:#065f46,color:#fff
    class A run
    class R,M,E,W,T,V cheap
```

**Legend** — red: the one full run a merged pull request costs; green: steps measured in seconds or a
person's minutes. Dotted: what a red landing attest leads to.

```mermaid
flowchart LR
    M0["main = M0"] --> S1["S1: A's squash<br/>untested alone"] --> S2["S2: B's squash<br/>untested alone"] --> S3["S3: C's squash<br/>tip, attested once"]
    S3 -. "fast-forward: main = S3" .-> F["main = S3"]
    S3 -. "through the forge: A, B, C land in turn,<br/>each kept from S3 by its step digest" .-> G["main = S3, via S1, S2"]
    classDef tested fill:#065f46,color:#fff
    classDef untested fill:#6b7280,color:#fff
    class S3,F,G tested
    class S1,S2 untested
```

**Legend** — green: a tree an attest proved; grey: a tree no attest proved alone. Dotted: the two landings.

**Nominal journey (a lane, no train)**: three pull requests on module `desktop` enter the order. The first
takes the turn; its landing attest runs 20 minutes and passes 4 of 5; the verifier re-signs on that run's
evidence in a comment; the re-read takes 20 seconds and passes 5 of 5; the approver approves, it merges; the
next takes the turn. A fourth on module `site` takes a turn in parallel: no conflict.

**Edge cases and degraded states**:
- A scenario passes on retry: green, `FLAKY [e2e] desktop: <name>`; the second time in 30 days, `quarantine due`.
- The landing attest is red with a defect: `nstack land --leave '#12' --why "<what failed>"`; the next takes
  the turn; #12 enters again once fixed.
- A turn lapses: the next `--next` takes it and names whose lapsed.
- A shared file (a lockfile) waits for every lane to empty: `nstack land` says it is a barrier.
- A train's tip is red with no known flake: the members land one by one; the window halves.
- A train stops after member 2: `nstack land` and `doctor` say main's lane tree is untested until the next
  landing attest.
- No remote: the order is local and says so (one machine, one person: the order is barely needed).

**Business rules**: the order never gates a merge (G22 and A1/A2 do); a check kept from a train is valid only
through recomputable digest equalities; `critical` changes land alone and refuse a pass on retry; trains are
off until the decider answers `trains: on`, and then run only where the history says they pay.

**Permissions**: anyone who may push a branch may enter, take a turn, leave, or land a train (a train's members are landed by whoever attested its tip, §5.5); `trains` and
`land_push` are the decider's answers, changed by a pull request a human approves (as `checks`).

**Acceptance criteria**: by stage, below.

---

## Detailed functional design

**Order entry states**: `waiting` → `turn` → `landed` | `left`; `turn` → `waiting` when it lapses and is
taken over (the lapsed one keeps its place first in its lane). A `landed` entry whose merge is later reverted
is history; it enters again as a new entry.

**Train states**: `built` (steps pushed) → `tip attested` (passed | failed) → `landing` (members in order) →
`done` | `stopped at j` (said until the lane's next landing attest) | `failed` (members back to `waiting`, one
by one).

**Interactions**: `hold` (a hold is the work; a turn is the landing — independent); `deliver` and K3 (each
member lands as its own squash; on fast-forward, the step's subject is the member's title); D344 *Sheet
signed* (unchanged); `nstack plan` (unchanged; the order is `nstack land`'s view alone).

---

## Build stages

Each stage ships alone, tests seen red first (P5), every user-visible behaviour in the delivered docs in the
same pull request; delivered files never cite this repository's record ids. A stage starts only when the
previous one's gate is met.

*Amended 2026-12-25 (D426)*: **stages 4 to 7 are not built** — `nstack runs`, `nstack land`, the trains; §1's
commands, §4 but its `modules` field (D415), and §5 stay above as the design a reopening would start from. Stages 0 to 3
are shipped and stay, and the merge order holds as text (`05-workflow.md` §4).

The pilot's records were read on 2026-12-25, on its one slow module: 71 pull requests merged before stages 0 to 2
(2026-11-30 to 12-09), 80 after stage 3 (2026-12-12 to 12-25). [M]

| Full runs | Before (71) | After (80) |
|---|---|---|
| per merged pull request, on all its heads | 1.85 | 1.68 (the last 30: 1.40) |
| on the merged head alone | 1.06 | 1.02 |
| due to a re-read of the sheet | 0 | 0 |

- **An order would save little.** After stage 3, 6 of the 134 full runs (4 %) were due to the default branch moving and
  nothing else, 14 (10 %) at most.
- **What costs is the red run.** 37 of the 54 runs beyond a pull request's first follow a red one: neither an order nor a
  train answers it.
- **A train would save little either.** Simulated on the 80 pull requests, as an upper bound: 1 run saved of 134 at the
  red rate observed (28 %), 17 at 5 %.
- **What the market does** — none recommended, none required. GitHub's queue, GitLab's trains and Zuul test each change
  once, so save no run; Mergify, Trunk and [Aviator](https://docs.aviator.co/mergequeue/concepts/batching) test several together, on
  checks that run in CI (read again 2026-12-25). [V]
- **Not claimed**: that the stages shipped lowered the cost. The fall from 1.85 to 1.68 is not significant (95 %
  interval of the fall: -0.18 to 0.53), and the team's practice changed in the same weeks. The "≈ 2.0 per merged head,
  the second mostly a re-read" above probably counted the runs kept, which cost nothing [inferred].
- **Limit**: one pilot, one person or agent landing at a time. A project with no forge and several landers may differ.

**What reopens stages 4 to 7**, one condition, on any project: over 30 consecutive merges on a module whose checks take
5 minutes or more, at least 0.3 green full run per pull request played again with no change of its own. The project
reads it with its own script, on its notes; nstack ships nothing for it.

| # | Stage | Red-first tests | Gate before release (on a clone) | Gate to start the next |
|---|---|---|---|---|
| 0 | `merge_group` compatibility, the queue + `nstack / local checks` gap | done in D346 | a live queue on an organisation clone: entries pass; whether a squash queue lands the tested SHA [U] | shipped (v0.38.0) |
| 1 | **Text**: the order held by whoever lands (by hand), verify at turn, the re-sign rules, mutants in-diff, the bounded-retry rule (§2.1, §3.1, §3.5) | none (text); the oracle's doc checks | a fresh agent session, given the handbook alone, lands three pull requests in order | — |
| 2 | **The cheap re-read**: kept steps (§2.2) | each step kept on same commit/base/engine/person; not kept on another person, another label set, `--again`, a void; the session-link step and pr-check always run | on a clone with a 5-minute fake module: the re-read ≤ 60 s; the record's `kept_from` per step | the pilot measures the re-read time on its slow module |
| 3 | **Flaky names and quarantine** (§3.2–3.4): `flaky.txt` → audit → record; M14; the `critical` row | a pass on retry named, green; a double failure red; `critical` red on a flaky name; M14 each missing field, too far a date; the second flake said; a past-due entry warned on the module's pull request, in *Needs you*, and the cycle's closure red until it is renewed or removed | a module whose runner retries (pytest `--reruns 1`) on a clone: names reach the record and `nstack runs` | names on every pass-on-retry of the pilot for one week |
| 4 | *Not built (D426).* **History** (§4): record fields, `nstack runs`, the suggestion | fields written (`modules` already is, D415), kept runs without `seconds`; development vs landing split; partial old records said; the Dorfman line at given q | `nstack runs` on the pilot's notes reproduces #627's hand figures (≈ 14 % up to date, ≈ 0 landing defects, ≈ 8 % of pull requests with a landing flake) | baseline measured: full runs per merged head |
| 5 | *Not built (D426).* **`nstack land`**: order, lanes, turns, lapse, G20 scope, the pre-push check's scope (§1) | two writers race and one is refused; conflict rule (module, consumed, shared barrier); lapse; an author's push after `enter` sends the entry back; a fork's head: the author's gesture printed; a push of the order read alone; a merge outside the order said; forge none | two agents landing four pull requests on one module and two on another on a clone: no double update, ≤ 1.3 full runs per merge, lanes in parallel | the pilot: full runs per merged head ≤ 1.2 over 30 merges |
| 6 | *Not built (D426).* **Train, fast-forward** (§5.1–5.4, 5.5 first bullet, 5.7–5.9) | step trees equal a member's own update (fork from an older base, a rename, a conflict excluded, overlap excluded); push refused when main moved, rebuilt and kept by digest; a red tip one by one; flaky tip once; window ± ; `critical` refused; `trains: off` lands one | forge `none` clone: 3 members, tip green, main = S3; a defect in B, then a flake, counted against the model; K3/`deliver` read each step | built only when a project's `nstack runs` shows the §5.8 condition on a lane for two weeks |
| 7 | *Not built (D426).* **Train through the forge** (§5.5 second bullet, §5.6) | `kept_train` accepted only with the tip record, step and digest; refused for a voided tip, a stale one, a different digest, `critical`; T4 row citing a tip | GitHub clone with G13, G22 strict, status required: members land in turn, each attest ≤ 3 min; a train stopped after member 1 said by `land` and `doctor` | the same project, 20 trains |

---

## Success criterion

We will consider this was the right call if, before **2027-03-31**, on the project that measured the problem:
over 30 consecutive merged pull requests on its slow module, the full module runs per merged head are ≤ 1.2
(from ≈ 2.0 measured on 2026-12-08), the sheet re-read takes ≤ 60 seconds at the median, every pass on retry
is named in its record, and no default-branch red is traced to two changes landed together.

And, for trains, before **2027-06-30**, on any project that turns them on: over 20 trains on one lane, full
runs per merged pull request ≤ 0.7, with no defect found on the default branch traced to an untested step.

*Amended 2026-12-25 (D426)*: the 1.2 is not relaxed, and it counts **the full runs per merged pull request, on all its
heads**: 1.68 on 2026-12-25, 1.40 on the last 30. On the merged head alone it was met before any stage (1.06), and would
judge nothing. The re-read's 60 seconds is timed by whoever makes one: no record holds its duration. The trains'
criterion falls with their stages.

How it is observed: the project's own script over the period, on its notes, each commit mapped to its pull request;
the default branch's history for reds and reverts.

If the criterion is not met: stages 1 to 3 are adjusted from what the script shows, the red runs first. Stages 4 to 7
reopen on their own condition alone (*Build stages*).

<!-- Read at <cycle>'s closure, <YYYY-MM-DD>: met | missed | superseded -->

## Removal condition

*Amended 2026-12-25 (D426)*: the conditions of `nstack land` and of the trains fall with their stages; nothing of
them exists to remove.

- The kept steps (§2.2) are removed if a record ever stands for a step whose declared reads were wrong (it
  then runs every time).

---

## Risks and mitigations

| # | Risk | Mitigation |
|---|---|---|
| R1 | **Intermediate trees untested** in a train: a later member masks an earlier one's defect; a revert of the last member lands a tree never tested; `git bisect` meets them | Overlapping members never share a train; `critical` lands alone; off by default and gated on q ≤ 10 %; the stop-midway line until the next attest; the market's accepted risk (GitHub "only merge non-failing = No", Mergify `skip_intermediate_results`) |
| R2 | **One run of evidence for k sheets**: B's automated scenario passes on a tree that also holds C | Explored rows at the member's own step; R1's overlap rule; the verifier's remark line for a row they doubt; `critical` excluded |
| R3 | **Wrong p**: development runs advise against trains that would pay; landing-only hides flakiness | `nstack runs` prints both, and flakes apart from defects (the pilot: 14 % vs ≈ 0) |
| R4 | **Flaky names hide a real intermittent defect** | Two flakes → quarantine with an owner and a date; `critical` refuses retries; the history shows the rate per test |
| R5 | **Kept steps read more than declared** (a hook reading the environment) | Same commit, engine and person, as D166 already assumes for `Module checks`; `--again`; the removal condition above |
| R6 | **Lanes too coarse or too fine**: an undeclared input lets two lanes interfere | The same bound as D223 (undeclared inputs: 7 days, 20 commits); G22 still judges each landing; CI's main-line run where it exists |
| R7 | **Turn lapse races** (two landers) | The remote refuses the second event; lapse taken only after `land_turn_minutes` |
| R8 | **Git merge differs across versions**, so a member's update gives other inputs than its step | The relief compares digests and falls back to a full attest — never assumed [U: measure on two git versions at stage 6] |
| R9 | **On GitHub only attests are saved**: each member is still updated, re-approved (G13, G21), and runs its cheap CI | Said in the handbook; the fast-forward landing where the project may push |
| R10 | **Ceremony creep** for small projects | Every part off or idle until used; no question at `init`; the handbook says when each pays |
| R11 | **A lander pushes onto a branch its author still works on** | `enter` means done; an author's push after it sends the entry back (§1.2); a fork's head is updated by its author |

## What is not built

A queue service, bot or daemon; a watcher or attester of GitHub's or GitLab's queue; speculative per-entry
builds; bisection, a part of the trains (once they are reopened, and only if a project measures q ≤ 5 % with a backlog over four times serial
capacity); an engine-level re-run of a failed check; a parser of each runner's report (the plain
`flaky.txt` is the contract); a probabilistic ordering model (Uber); auto-merge on a forge; the digest lookup
across all notes for depth-1 pipelining (analysis §4 iv, optional, only if idle time between merges is
measured as significant); parallel end-to-end on one machine (the project's).

## Impacts

- **Existing users**: nothing changes until they use `nstack land` or answer `trains: on`. Stage 2 makes the
  re-read faster with no gesture; stage 3 adds a manifest key and M14, which fails only a malformed entry; the
  two new matrix rows tighten `critical` only (minor version: a `critical` module with a flaky pass turns red;
  migration: quarantine or fix the test).
- **Modules and contracts**: none.
- **Support and documentation**: `05-workflow.md` §4 (the order, lanes, turns, trains) and §7 (two matrix rows,
  verify at turn); `verification.md` (re-sign at turn, mutants in-diff, signing a train member);
  `tests.md` §1 and §5, `08-quality.md` (retry once, `flaky.txt`, quarantine); `07-governance.md` §7 (kept
  steps, G20's scope, `trains`, `land_push`); RULES (M14, A2, T4, G20); INSTALL; `09-platform.md` if
  `flaky.txt` is listed with the evidence folder. Delivered files cite no record id of this repository.
- **Context files this changes**: the kernel's step 10 *Sync* may name `nstack land --next` where the project
  uses the order (one line, within the 250-line budget) — to decide at stage 5.
- **Data**: records gain durations, module names and test names; test names travel in notes pushed with the
  repository (a public repository publishes them; the path scrubbing of `07-governance.md` §7 applies, and a
  module's test names are already in its tree).

## The decider's answers (2026-12-08)

1. `land_turn_minutes` default (120) and whether a lapsed turn needs a person's word: **120 minutes, no
   word** for a lapsed turn, as proposed.
2. The q ≤ 10 % and ≥ 20 landing attempts thresholds for trains: **yes**, as proposed.
3. Whether `high` modules may ride trains: **yes**; only `critical` is excluded, as proposed.
4. Whether the quarantine past its `until` stays a warning or fails the module's own pull requests:
   **amended** — a warning on the module's pull requests, a line of `nstack plan`'s *Needs you*, and the
   cycle's closure blocked while one is past due (§3.3).
