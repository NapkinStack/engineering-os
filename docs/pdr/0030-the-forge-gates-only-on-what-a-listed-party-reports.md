# PDR-0030 — The forge gates only on what a party the project lists reports; a record is evidence, never authentication

- **Status**: Accepted (2026-12-08, on the decider's word), from an independent trust-model analysis
  made on #670 and #627's frictions; the four questions answered as proposed, last section
- **Date**: 2026-12-08
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: the project's answers (`attesters`), `nstack attest`, `nstack settings`,
  `nstack doctor` (G4, information lines), a new verifier workflow in the skeleton, `07-governance.md`
  §7, RULES, INSTALL; ADR-0006 amended (the status bound to a record line); a new ADR for the verifier

> The PDR describes **what the product must do and why**. Answers, commands and rule codes are named
> because a user meets them; their internals belong to the ADRs named above. Claims are labelled
> **[V]** verified (code `file:line` at v0.38.0, or a primary source), **[M]** reasoning, untested,
> **[U]** unverified, with what would settle it.

---

## User problem

Two kinds of project use nstack, and they need opposite things from the same mechanisms:

- **An open repository** takes code from people it does not know. Its CI must judge every change; a
  maintainer's workstation record can add to that, never replace it (OSPS Baseline QA-06.01 at L2:
  CI runs a test suite before a commit is accepted [V]).
- **An internal team** runs its heavy checks on workstations — a desktop, hardware, a licence — and
  attests them (PDR-0013). Several people and agent Apps attest. They trust one another, but the forge
  must still know *who* vouched.

Today the forge gates on authenticated facts and the record on unauthenticated ones [V]:

| Mechanism | Who authenticates it |
|---|---|
| The five CI checks | GitHub: each pinned to the GitHub Actions App since D345 (`settings.py`, G4) |
| `nstack / local checks` | GitHub records the poster; a required status names **one** expected source, so with several attesting identities it is required from any source, and doctor says it is "no stronger than the record" (`doctor.py:873-890`) |
| The record (`refs/notes/nstack/checks`) | Nobody: `by` is self-declared; any writer can append, rewrite or delete notes, which rulesets cannot protect (ADR-0006) |

So a team with several agent Apps — each holding Commit statuses: write to post the status (D221,
`agent.py:47`) — has no authenticated answer to "who attested this head". And a maintainer who attests a
fork's pull request runs a stranger's code on a workstation that holds credentials, with nothing asking
them to read it first [V: `attest.py` has no fork handling].

## Goal

Every status the forge gates on comes from a party the project has named, authenticated by the forge;
the record stays the evidence that status points to; an open repository's CI is never replaced. No new
switch: what differs between the two kinds of project follows from facts nstack already reads.

## Out of scope

- **Proving a workstation run honest.** Nobody in the market claims it; SLSA classes it L0 [V]. A record
  is never called provenance.
- **Keyless signing (Sigstore, gitsign)**: its log is public (internal identities leak) and it needs the
  network to verify (P11).
- **A service, a bot, a runner of nstack's own.** The verifier is a workflow on the forge's runner.
- **A status name per attester, a check-run App per agent**: a required context has one source either way.
- **Merge trains, batched attests**: PDR-0029, not built (D426).

---

## Prior art

| Product / reference | Solution chosen | What we keep from it |
|---|---|---|
| GitHub required checks, expected source ([rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)) | A check pinned to one App; a status from anyone else blocks the merge [V] | Authentication is the poster's, and one per context: route every attester through one trusted poster |
| GitLab external status checks ([docs](https://docs.gitlab.com/user/project/merge_requests/status_checks/)) | A service posts a verdict through the API, authenticated by a shared secret [V] | The forge authenticates the service, never the claims it carries |
| Gerrit `Verified` label ([config-labels](https://gerrit-review.googlesource.com/Documentation/config-labels.html)) | Who may vote is a group in the project's config; a vote carries across a same-tree patch set [V] | **An allow-list of voters kept in the repository**; the tree rule nstack already has (D93) |
| basecamp/gh-signoff ([README](https://github.com/basecamp/gh-signoff)) | "You're the CI now": a local run posts a `signoff` status a ruleset requires; trust is the team's [V] | What nstack does today (D221), without its weakness: one account per signer, unauthenticated past one |
| Bazel remote cache ([remote caching](https://bazel.build/remote/caching)) | "Only your CI system" writes results others read [V] | Reading a record and vouching for it are separate rights |
| git SSH signing (`gpg.ssh.allowedSignersFile`, `ssh-keygen -Y`) | Principals to keys in a file, no network, no CA [V] | The tool if records are ever signed off GitHub (question 4) |

**The convention the user already knows**: a required check from a named source (GitHub), a voter group
(Gerrit). **Why depart from it**: nothing; nstack adds only the poster that turns several workstation
identities into one source the forge already authenticates.

---

## Options considered

| Option | What the user experiences | Cost | Chosen? |
|---|---|---|---|
| Do nothing | Several attesters: the status required from any source, any App may post it | 0 | No: the hole #670 named |
| A `trust: open \| internal` answer | One more question at `init`; it can contradict `checks` and the repository's visibility | Low, and a second switch | No: derivable |
| A status name per attester | One required check per identity; a team change edits the ruleset | Forge-specific, brittle | No |
| Signed records (SSH) everywhere | Keys to issue, rotate, revoke for every agent | High | No, except off GitHub when asked (question 4) |
| **A verifier workflow that reads the record and posts the status as GitHub Actions, for listed attesters** | Nothing new to do: attest as today; the merge waits a few seconds more | One hosted job per attest | **Yes**, after the measurement of stage 0 |

---

## Decision

### 1. The principle

> **The forge gates only on facts an authenticated party the project lists has reported. A record is
> evidence, bound to a commit and its inputs; it is never authentication. Who may vouch is the decider's
> list, kept in the repository.**

Three facts nstack already reads or holds answer the three questions, so no `trust:` answer is added:
`checks` says **where checks run**; `attesters` (§3) says **who may vouch for a run made elsewhere**; the
repository's visibility says **whether outsiders contribute code**.

### 2. A public repository's CI is never replaced

On a public repository the five CI jobs stay required whatever `checks` says (G4, unchanged); a record
adds to them. This is fixed by rule, not by an answer (QA-06.01 L2, Scorecard CI-Tests). PDR-0013's
"where the forge's CI runs, it stays the judge" is read so on every forge.

### 3. `attesters`: who may vouch, the decider's answer

A project answer, as `checks` is: a list of forge logins and App slugs (`alice, kitchen-agent[bot]`),
changed by a pull request a human code owner approves. Empty by default; it is read where it matters:

- by the verifier (§4): a status from anyone not listed is no vouching;
- by `nstack attest` (§5): an author outside the list makes a head foreign;
- by doctor: `checks: attested` on GitHub with several attesting identities and no list is a gap once
  the verifier ships; an App holding Commit statuses: write and not listed is said (information, least
  privilege: INSTALL already says an App that never attests needs none).

### 4. The verifier: one poster the forge already trusts

```mermaid
sequenceDiagram
    participant W as Workstation (person or agent App)
    participant G as Git remote (notes)
    participant F as Forge (GitHub)
    participant V as Verifier workflow (main's code, GitHub Actions)
    W->>G: push the record (line L, its sha256 h)
    W->>F: status "nstack / attest" = success, naming h
    F-->>V: status event (the default branch's workflow)
    V->>F: is the poster listed in attesters (read from main)?
    V->>G: fetch notes: line h, on this commit, complete, passed, not voided?
    V->>F: status "nstack / local checks" (source GitHub Actions) = success or failure, naming who
    Note over F: the ruleset requires "nstack / local checks" pinned to GitHub Actions
```

**Legend** — solid: an action; dashed: a forge event. Only V's status gates; W's is information.

- `nstack attest` posts its own status under a name no ruleset requires, naming the record line's hash.
- The verifier runs from the default branch's workflow file (a `status` event runs only that one, and a
  status posted with the workflow's own token starts no run — no loop) [V, GitHub's events page]; on a
  hosted runner, never on `NSTACK_RUNS_ON`.
- It posts `nstack / local checks` as GitHub Actions; `nstack settings` pins it like the five jobs (D345),
  and doctor's "any source" line disappears: six required checks, one source.
- A writer who rewrites the notes cannot swap a line: the status names the hash the authenticated poster
  gave. A later deletion loses evidence, not the gate.
- `pr-check` A1/A2 keep reading the record where no status is required (off GitHub, or no verifier).

**Critical assumption [U]**: a commit status posted with the workflow's token satisfies a required check
whose expected source is the GitHub Actions App. Stage 0 measures it before anything is built; if it does
not, the verifier is not built and the single-App pin stays the answer (profile 3a below).

### 5. A foreign head is read before it is attested

`nstack attest` refuses a head that is foreign — its pull request comes from a fork, or, where
`attesters` is set, it carries a commit by an author neither listed nor the attester — unless it is given
`--reviewed "<what was read>"`: a person's gesture, kept in the record (P8: a judgement that changes
something — running a stranger's code on a machine with credentials, the `pull_request_target` lesson).
An agent never gives it on its own judgement. The dependency-bot route of `07-governance.md` §7 keeps
working with the flag.

### 6. Off GitHub

A record per head stays the gate (`checks: attested`, PDR-0013); a forge without authenticated posters
is said unguarded, as today. Signed records come only when a project off GitHub asks (question 4).

### 7. The profiles this gives

| Profile | Required | Said | Refused |
|---|---|---|---|
| Public, CI | Five CI checks from Actions; code owners on `.github/`; fork-run approval (G9) | A record, where one exists | A record replacing CI; attesting a fork's head without `--reviewed` |
| Public, maintainers attest | The above, and `nstack / local checks` from the verifier for listed attesters | Records are public | A queue with the local-checks status required (G22, D346) |
| Internal, one attesting identity | The status pinned to that App (today), or the verifier | That one App is the whole authentication | The same queue |
| Internal, several identities | The verifier and `attesters` | The record's `by` beside the authenticated poster, where they differ | A status from anyone unlisted |
| Off GitHub | A record per head | "Unguarded" | — |

---

## Already built from the same analysis

- **D346** (v0.38.0): a merge queue with `nstack / local checks` required is a G22 gap.
- **D347** (v0.38.0): the pre-push identity check reads what a push can carry.
- **G9** requires fork pull requests' runs to wait for approval for all external contributors (before
  this analysis; the analysis had missed it).

## Build stages

Each ships alone, tests seen red first (P5), every user-visible behaviour in the delivered docs in the same
pull request.

| # | Stage | Gate to start |
|---|---|---|
| 0 | **Measure** on an organisation clone: a status posted by a workflow's token satisfies a check pinned to GitHub Actions; a `status` event from an App's status starts the default branch's workflow | — |
| 1 | **Text**: the principle and the profiles in `07-governance.md` §7; public repositories never replaced (§2) | The decider's answers |
| 2 | **`attesters`**, the foreign-head refusal (§5), doctor's unlisted-App line | Stage 1 |
| 3 | **The verifier** (§4): the workflow, `attest`'s own status, `settings` pinning `nstack / local checks`, doctor's gap | Stage 0 measured true |
| 4 | **A queue of one**: the verifier also runs on `merge_group` and accepts a record whose tree equals the group's (D93's rule) — only if a project asks for a queue; PDR-0029 §6 | Stage 3 shipped |

## Success criterion

We will consider this was the right call if, before **2027-03-31**, on a project where at least two
identities attest: `nstack doctor` shows every required check pinned to one source, with no "any source"
line; over 30 merged pull requests, every `nstack / local checks` names a listed attester; and no fork head
is attested without a `--reviewed` line in its record.

How it is observed: `nstack doctor`; the statuses on the merged heads; the records in the notes.

If the criterion is not met: the verifier is removed and the single-App pin stays the documented answer.

<!-- Read at <cycle>'s closure, <YYYY-MM-DD>: met | missed | superseded -->

## Removal condition

- The verifier is removed if GitHub lets a required check name several expected sources, or if its hosted
  minutes block merges on a project more than once a month.
- `--reviewed` is removed if forges stop running a fork's code without approval and nstack stops running
  it on workstations.

## Risks and mitigations

| # | Risk | Mitigation |
|---|---|---|
| R1 | Stage 0 fails: a token-posted status does not match the Actions source | Nothing built; single-App pin stays |
| R2 | Hosted minutes spent, or an outage, block the verifier — the very case attesting exists for | Said in INSTALL; the record is still made; the decider may unrequire the status for a time |
| R3 | `attesters` goes stale (a departed agent still listed) | Doctor says listed attesters that posted nothing in 90 days |
| R4 | Other tools' statuses (coverage) also fire `status` | The verifier filters on its context |
| R5 | `--reviewed` becomes a reflex typed without reading | It names what was read and stays in the record; an agent never gives it |

## Impacts

- **Existing users**: nothing until they answer `attesters` and update; a project with several attesters
  sees a doctor gap once the verifier ships (minor version, migration: list the attesters, `nstack update`,
  `nstack settings --apply`).
- **Data**: the verifier's status names the attester; records unchanged but for `reviewed`.
- **Context files this changes**: none.

## The decider's answers (2026-12-08)

The four questions, each answered as proposed by the decider on 2026-12-08:

1. **On a private GitHub repository, may the record replace CI's `Module checks` alone** — the one job
   that needs a desktop or hardware — when the decider says so, the other four staying CI's? **Yes**, by a
   decider's answer, never on a public repository.
2. **`attesters`'s form and owner**: forge logins and App slugs, changed by a pull request a human code
   owner approves? **Yes**; keys later, with question 4.
3. **Public repositories never replaced by a record, fixed by rule** rather than by an answer? **Yes.**
4. **Signed records off GitHub** (SSH, an allowed-signers file read from the default branch): built only
   when a project off GitHub asks? **Yes.**

Next: stage 0, the measurement on an organisation clone; stage 1 may start now.
