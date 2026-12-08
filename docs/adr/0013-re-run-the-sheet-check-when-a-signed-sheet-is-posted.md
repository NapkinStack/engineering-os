# ADR-0013 — Re-run the sheet check when a signed sheet is posted

- **Status**: Accepted (2026-12-06, on the decider's word: *ok D319*; the choice left to the
  maintainers: "reliable, no heavier than needed, agent-agnostic")
- **Date**: 2026-12-06
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Scope**: the skeleton's workflows (one new, `sheet-signed.yml`), the verification playbook,
  the workflow handbook, pr-check's message
- **Reversibility**: easy — the workflow removed; the `verified` label, kept, starts the run again

---

## Context

The verifier signs the test sheet in a comment or a review of their own (D305). The check that
judges it, *Test sheet and cycle*, runs on the pull request's own events only: D218 (#394) took
comments and reviews out of its triggers, since a review's failed run stayed beside the later
green one and blocked the merge. A signature was then read at the next run, which the verifier
started by adding the `verified` label.

## Problem

An agent cannot be relied on to add that label. Downstream (D319, #607), Claude Code's auto mode
refused the label edit twice ("Destructive or Unwanted Actions", then "Undermining Oversight"),
the second time despite an allow rule matching that exact command. Every sheet signed in a
comment then waited for the decider's click to re-run the check. Another agent tool would meet
its own guard, or none: the gesture tied the method's reliability to one tool's classifier.

## Constraints

- No heavier flow: no new gesture, no new required check, no setting of the project's own.
- Agent-agnostic: nothing that depends on an agent tool's permissions.
- D218 holds: no failed run of the sheet check may stay beside a later one.
- A comment is untrusted input: anyone may comment on a public repository.

## Prior art

- GitHub: "events triggered by the GITHUB_TOKEN will not create a new workflow run"; the
  [REST endpoint](https://docs.github.com/en/rest/actions/workflow-runs#re-run-a-workflow)
  "re-runs your workflow run using its id". The documentation is silent on a re-run requested with
  the token. **Probed** (#613, 2026-12-06): a workflow holding `actions: write` re-ran another
  run of the same pull request with `GITHUB_TOKEN`; it completed as attempt 2 of that run, and the
  pull request showed one check, the latest attempt.
- [int128/rerun-workflows-action](https://github.com/int128/rerun-workflows-action) and
  [rerun-actions](https://github.com/marketplace/actions/rerun-actions): a comment (or a label)
  re-runs workflows, with `actions: write` — the established pattern.
- An `issue_comment` workflow runs on the default branch, its file read from there: its own run is
  no check of the pull request's head.

## Options considered

1. **nstack writes an allow rule** for the label edit into the agent's settings: refused anyway
   downstream; one tool's mechanism.
2. **A narrow verb** (`nstack verified <pr>`) and one rule for it: still one tool's classifier.
3. **The agent's procedure says the decider clicks**: the heaviness this removes.
4. **A workflow re-runs the sheet check when a signed sheet is posted.**

Option 4.

## Decision

1. **`.github/workflows/sheet-signed.yml`**, on `issue_comment: created` and
   `pull_request_review: submitted`, runs only on a pull request whose new comment or review holds a
   `Verifier:` line. It holds `actions: write` and `pull-requests: read`, checks nothing out, reads
   no secret, and passes nothing of the comment to a shell.
2. **It re-runs, it does not judge.** It finds the latest run of `pull-request.yml` for the pull
   request's head commit and re-runs it; a run not completed is cancelled first, never waited for,
   since with one self-hosted runner it waits behind this job (clarified for D329, #633). The re-run is an attempt of the
   same run: the check shows its latest attempt, and D218's objection does not arise. Who signed
   stays pr-check's to judge (T2: the verifier named, posted by them, edited by no one). A run a
   pull request event started while the runs were read may be cancelled by the re-run, in the
   concurrency group, and GitHub judges the required check on that newest run: the job reads the runs
   again for 30 seconds and re-runs such a run ended cancelled, then watches it in turn (clarified for
   D344, #668).
3. **The label stays**, as the fallback and for a sheet signed where the workflow cannot run: a
   review from a fork, whose token is read-only.
4. **Not required.** Its run is no check of the pull request's head (a comment's), or a passing
   one beside it (a review's); the required checks are unchanged.

## Rule to automate

None new: T2 already judges the signature the re-run reads. A platform test holds the workflow's
shape — its triggers, its two permissions, no checkout, the comment never in a `run:`.

## Deviation

From D218's "a comment or a review is never a trigger": the comment triggers a re-run of the
check, never a check of its own.

## Consequences

- **The verifier's gesture is the signature alone.** No label, no click; the playbook and the
  handbook say so. An agent that still adds the label starts one more run, harmlessly.
- **Anyone may cost one re-run.** A comment holding `Verifier:` from anyone re-runs the check;
  pr-check counts only the named verifier's. A run is at most a few minutes of CI.
- **A project's settings may forbid it.** An organisation that caps workflow permissions below
  `actions: write` makes the run fail, red and not required; the label still works.
- **A run not completed is cancelled, then re-run** (D329): one that has read the sheet already
  costs a run. One that does not stop within two minutes leaves the job red, saying to add the
  label; so does a cancel the organisation's permissions refuse.

## Rejected alternatives

- **`issue_comment` in `pull-request.yml` itself**: its run would be a check of the default
  branch, not of the pull request's head, and the description's context would be missing.
- **`workflow_dispatch` of the sheet check**: a new run beside the earlier one, not an attempt
  of it.
- **The verifier edits the description to start the run** (the `edited` trigger; seen working
  downstream, 2026-12-06, a "Confirmed <sha>" line added): a second gesture after the signature,
  and a write into the author's description, which D305 took the signature out of because
  nothing serialises the author's and the verifier's writes there. It stays possible; it is not
  the convention.

## Success criterion

> We will consider this was the right call if, before **2027-03-31**, the third project's sheets
> signed in a comment are judged with no label and no click by the decider, and no pull request is
> held by a run this workflow left red.
