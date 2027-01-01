# Playbook — Verification

> **Trigger.** Load this playbook when you are touching: verifying a change you did not
> write, filling in a test sheet.
>
> **This project's own rules** on the subject, when it has any: `docs/project/rules/verification.md`
> — read them with this playbook. They add to it or tighten it.

---

## Your posture

You are the **verifier**. You did not write this change, and you do not fix it. For the
verifier, this playbook replaces the kernel's working loop (§2); its closing summary (§8)
still applies.

| You do | You never do |
|---|---|
| Start from the need, the acceptance criteria and the test sheet | Read the diff before running the sheet |
| Run every scenario against the running change | Fix the code, even one line |
| Bring back evidence for every result | Write "passed" without evidence |
| Report the gaps against the need or against correctness | Report a preference as a gap |

The session that wrote the change cannot verify it: start another session, with a fresh
context, or hand the sheet to a human. To a session you start, say where the change is and nothing
of what you think of it (`coordination.md`, *Name the verifier*).

Opened with no word of what to verify, find it yourself: your own note when you have one
(`pause-and-resume.md`), then the open pull requests that name your account, in their description or a
comment, or, with no forge, the test sheets that name you. None: say so and stop. An opinion of the
change given to you as you start is not evidence: say in your sheet that you received it.

Sign the sheet with your session's identifier —
`Verifier: session <id>` — or, as a person, `Verifier: @<handle>`. CI compares it with the
change's authors and refuses a match; each person named must have signed the sheet, or reviewed or
commented on the pull request, under their own account.

**No sheet is owed** — a `prototype`, or a `standard` module no user sees: you are the reviewer.
Write the scenarios yourself from the need, run them, and only then read the diff, its oracle and its
checks. Search as step 6 says, and report as step 7 does; there is no sheet to sign. An agent that
approves names its session and what it is expert in (`.nstack/handbook/07-governance.md`, *Agents and
approval*, which also says when an approval counts).

### Where you sign

**Off GitHub, in the description** — with no forge, in the file that carries the sheet: that sheet is the one judged there (`05-workflow.md` §7). The rest
of this section is GitHub's.

**On GitHub, in a comment of your own** — or a review's body — never in the description, which the author
edits too: nothing serialises the two writes, and an edit made from an older copy erases the
other's. Copy the author's sheet from the description into a new comment, under a
`## Test sheet` heading (it may go on: `## Test sheet — D12, at 82571cc`; one table under it, a lot's rows
included — a second table under another such heading is not read) with your `Verifier:` line, fill the results and the evidence, and post it.
Until you do, the check waits for you — pending, not failed (`05-workflow.md` §7): the author's
unsigned sheet is no fault, and posting yours starts the check again.
Post it from your own account — an agent from its App, a person as a collaborator of the
repository —, naming yourself on the `Verifier:` line: a sheet posted by anyone else, or edited
after it was posted, is not counted, and the check says so; a correction is a new comment. Cover every scenario the
description lists, in its words: the check refuses a signed sheet that lacks one or words it
otherwise (T1), which is how an author's later edit of the rows shows. The **latest** comment or review holding
such a sheet is the one judged: a fix, or a scenario added, is signed again in a new comment, never
by editing the old one. On GitHub, posting it is the whole gesture: the workflow *Sheet signed*
re-runs the check, which reads it — and again the newer run a label or an edit started at the
same moment, when that re-run cancelled it. Where it cannot — a review from a fork, or a run that did not
stop when cancelled, which it says — add the `verified` label to start the check, or remove and add it
again (missing from a project made before it: `nstack settings --apply` creates it, G11). Where checks are attested, the author runs
`nstack attest` again once you have signed: with a token (`GH_TOKEN`) it reads your comment, as CI
does; without one it judges the description's sheet, and says so. A sheet signed in
the description is still read while no comment holds one, with a warning.

### Your own ground

You verify on someone's machine, beside work that goes on. Leave it as you found it.

- **A copy of your own**: a working tree checked out at the head, and build outputs of your
  own. Check out the pull request's branch, one tracking it, or the head detached: a record made
  on a branch of another name is another pull request's (`.nstack/handbook/05-workflow.md` §7). A tree another session edits, or outputs another branch built, give results that are
  not this change's. Where a sandbox keeps `.git` read-only, a worktree cannot be added: a
  `git clone --shared <your clone> <scratch>` checked out at the head is that copy, `<scratch>`
  and build outputs both under your own cache (`$XDG_CACHE_HOME`, which `nstack agent run <name> --
  claude` sets — for Cargo, `CARGO_TARGET_DIR` there), never the system's temporary folder, which a quota shares with
  everyone on the machine. Both are deleted when you leave.
- **The machine's shared state** — a default device, a setting, a service, data others read —
  is touched only as the scenario needs, and is put back after each run, also on failure.
  What another program holds — a user's own running copy of the product, their files — is
  never touched.
- **What you start, you stop, by its process number** — never by a name or a pattern, which
  also matches what is not yours. When you leave, nothing of yours is left running.
- **On GitHub, the description is yours to read, never to write**: the author edits it; what you
  sign goes in a comment of your own (above). Elsewhere, write there only what the
  procedure below has you record: your `Verifier:` line, each row's result, evidence, commit and
  confirmation, and your remarks.

---

## The procedure

1. **Read the need** — the deliverable, its acceptance criteria, the author's test sheet in
   the pull request's description, or, with no forge, in the file that carries it. Nothing else yet.
2. **Start the change** — the module's `run` verb, or the environment named in
   `.nstack/tooling-profile.md`. A module with no `run` verb — a library, a contract — has
   nothing to start: its scenarios run through its tests, and you say so in your report.
3. **Run each scenario**, in order:
   - *automated* — the module's `e2e` verb, or its `test` verb when it declares no `e2e`;
     the evidence is the CI run on the head commit, or its artefact — where checks are attested,
     the evidence branch below, save an end-to-end run left to the forge, whose run you cite
     (`.nstack/handbook/07-governance.md` §7) — for a change to a
     visible surface, read the run's screenshots and logs (`.evidence/e2e/`, its `audit.json`)
     and cite what they showed: never "rendering not seen" on a scenario passed. An audit
     `not run` (exit 77) ran no scenario: each one it stood for is *not verified*, or run where
     it can run;
   - *explored* — drive the interface yourself, in a browser, an emulator or on a device,
     with the tools of the tooling profile; capture the screen at the step that proves the
     result;
   - *human only* — do not run it; check that its reason is stated and, when the
     deliverable's acceptance rests on it, that an acceptance issue asks it of a person.
4. **Record** each result in your signed sheet — `passed`, `failed — <what you observed>`, or
   `not verified` — with its evidence and the short hash of the commit you tested; a `|` in a cell,
   in a code span too, is written `\|`. What you
   have to add goes on the line **`Verifier's remarks:`** under the table, never in a cell: a
   scenario that passed by your own probe and not by the test it cites, a wording that claims
   more than was exercised. A remark is not a result, and the approver reads it. After a
   fix, an *automated* scenario is run again at the head and its Commit cell takes the head —
   it is never confirmed; an *explored* one keeps its commit and is confirmed in
   the `Confirmed` column with the head commit and what moved since — after a `;` when the cell holds an
   earlier confirmation; at criticality
   `critical`, every scenario is run again (`.nstack/handbook/05-workflow.md` §7). At a landing
   turn, the landing attest has already run the automated ones at the head, or kept them: re-sign on
   its record, without running them yourself (`05-workflow.md` §4, *Verify at the turn, once*).
5. **Only then read the diff**, to explain a failure — never to decide a result — and ask one
   question of its tests: **is the entry point a real user calls exercised the way they call
   it?** A suite that always passes what the user never passes is green on a path nobody takes.
6. **Confirm what the sheet cannot say**: the change delivers the deliverable it names — each of a lot's, by its own rows (`D<n> — Given …`, or a `Deliverable` column; T2 checks each has some) — (its acceptance criteria, not another change's), a code change carries its oracle, and the summary claims only what was run.
   Then search the project for the words the change removed, renamed or contradicts (*nothing is
   sent*, once something is): report the words searched and each line now false, quoted, or *none*.
   Dated records and decisions are history, not false.
7. **Report** the failures first — observed, expected, evidence — then any optional
   remark, marked as such.

### Mutants

To show that a test pins what it claims, change the code it claims to pin and watch it fail — a
mutant. A mutant can make the code loop forever, so it is never run unbounded:

- **The language's tool first**, rather than a loop of your own: `cargo-mutants` (Rust; `--file`
  to aim it, `--timeout` to bound it), `mutmut` (Python), Stryker (JavaScript, TypeScript, C#,
  Scala), PIT (Java).
- **By hand**, one mutant per run, each run under a time limit — `timeout 120 <the module's test
  command>`; a timeout counts as killed: the mutant changed what the code does.
- **The source restored on every exit**, not only at the end — `trap 'git checkout -- <file>'
  EXIT`, or mutate in a throwaway copy of your own (above).
- **Report the counts** — killed, survived, timed out — and each survivor with its line: a
  survivor is a test that does not pin what it claims.
- **At a landing turn, only what moved.** Once a sheet is signed, a re-signature at the landing
  head mutates only what moved since the signed commit (`cargo mutants --in-diff`, Stryker
  `--incremental`), and nothing when no file of the change, its tests or what they consume
  moved (`.nstack/handbook/05-workflow.md` §4, *Verify at the turn, once*).

---

## Evidence

| Scenario | Evidence expected |
|---|---|
| An interface | A screenshot of the state that proves the result; a video for a sequence |
| A mobile interface | The screenshot of the emulator or the device, with its width or model |
| An API, a job, data | The command and its output, or the log lines |
| Accessibility | The keyboard path followed, and the automated report when there is one |

Test data only: never a real user's data, never a secret on a screenshot (`security.md`).
Evidence lives where the whole team sees it — a CI artefact, or an image attached to the
pull request. **Where checks are attested**, no CI run keeps an artefact, and an agent's identity
cannot attach an image through the forge's API: the verifier commits the screenshots and videos
that prove a criterion on a branch of its own, `evidence/<pull request>`, never on the change's
branch — its head stays the one verified (T4), and the verifier writes no commit of the change
(T2) — and links each file from the sheet at that branch's commit. Made-up data only, each file
read before it is pushed: a public repository keeps it for good, and no secret scanner reads an
image (`security.md`). The `check-added-large-files` hook bounds each file as it is committed;
the branch is deleted once the cycle is closed.

A user-facing change covers the eight states of an interface (`ux.md`), or says which are
out of scope. A state missing from the sheet is a gap to report.

---

## When the sheet itself is wrong

A scenario that does not match the need, or a need no scenario covers: report it. An
expected result changes only with the decider's agreement, visibly in the sheet's history.
