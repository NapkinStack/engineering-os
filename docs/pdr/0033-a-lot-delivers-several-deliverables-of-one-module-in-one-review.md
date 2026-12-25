# PDR-0033 — A lot delivers several deliverables of one module in one review

- **Status**: Accepted (2026-12-12, by the decider): option A as a trial, option B dropped, the
  success criterion dated 2027-02-28 with its thresholds as proposed. Proposed the same day, D390,
  from #755 and #751: the decider's direction (several deliverables of one module in one pull
  request), then, after an audit of a project's last 80 merged pull requests, option A alone. Decision 2
  amended D393: a deliverable already on record is warned of, as built, and one of no module goes
  on its own
- **Date**: 2026-12-12
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: `nstack pr-check` (K3, K5), a setting `lot_size`, `nstack deliver` and
  `nstack plan` (#753), the test sheet (#754), the coordination playbook, the Author posture

> The PDR describes **what the product must do and why**, never its implementation.
> The how belongs to an ADR.

---

## User problem

A module whose end-to-end run is slow pays it once per pull request, and a verifier once per
pull request. An author with two or three small deliverables of the same module, touching the same
surface, pays it two or three times, and the merges wait in line (PDR-0029). Nothing stopped a
pull request from naming a second deliverable, but `nstack pr-check` judged only the first
`Deliverable:` line: the second's place in the cycle, its state and its hold went unchecked, while
`nstack deliver` would later record it from that same merge (#751).

## Goal

An author may deliver a few deliverables of one module in one pull request — a **lot** — reviewed
once, by one verifier, within the project's review budget, with each deliverable still judged,
held and recorded on its own.

## Out of scope

- A new planning unit: the deliverable stays the unit of acceptance — its criteria, its hold, the
  decider's acceptance.
- A lot across modules: one module per pull request stays (P1).
- Trains (PDR-0029 §5, stage 6, not built since D426): a train pools the run and keeps one review per deliverable,
  isolating a red member; a lot pools both and gives that isolation up. Stage 6
  reopens on PDR-0029's own condition.
- One deliverable over several pull requests: unchanged — each merge names it, and `deliver`
  records it once every criterion is held.

## Prior art

Surveyed on #755 (2026-12-12), each with its source:
- **Several units per change, each named**: GitHub's closing keywords (`Resolves #10, resolves
  #123`, at most 10 per pull request), GitLab's `Closes #4, #6`, Linear's `Fixes ENG-123, DES-5`,
  Jira Smart Commits. None of them runs checks per named unit.
- **Batching the run is not batching the review**: GitHub's merge queue, GitLab's merge trains,
  bors-ng and Uber's SubmitQueue (EuroSys 2019) keep one review per change and pool only the
  integration run; a bundle pools both, and fails and reverts as one.
- **Review size is measured per review**: SmartBear's study of 2,500 reviews at Cisco (Cohen,
  *Best Kept Secrets of Peer Code Review*, 2006) — past 200 to 400 lines in one review, the rate
  at which a reviewer finds defects drops; Google's small-CL guide — about 100 lines is reasonable,
  1,000 usually too large. The budget bounds what one reviewer reads, whatever the number of
  tickets the change closes.

## Options considered

| Option | Verdict |
|---|---|
| **A** — a lot of up to `lot_size` deliverables, one module, the review budget for the whole lot, one verifier, the sheet's rows per deliverable | **Taken, as a trial** |
| **B** — a budget of n × `review_budget_lines` for a lot of n, one verifier per deliverable, each commit tied to its deliverable by a trailer | Dropped after the audit: of the project's last 80 merged pull requests, median 95 lines, 90th percentile 436, 4 above 800 — 3 of them generated framework updates. The premise, that the budget is often exceeded, did not hold; B would multiply verifiers and trailers for lots that already fit one review |
| One deliverable per pull request, always | Rejected: the slow run and the review paid once per deliverable, the cost the decider asked to cut |
| A second `Deliverable:` line refused | Rejected: it hides the need instead of judging it |

## Decision

1. **A lot** is up to `lot_size` deliverables (4 by default; the decider's setting, read at the
   base so that a pull request never raises its own ceiling) of **one module**, in one pull request.
2. **Each deliverable is judged**: one `Deliverable:` line each; K3 judges every line (in the
   cycle, ready or in progress — one already on record warned of, not refused —, named by the
   title as `deliver` reads a squash: `<what it does> (D<n>, D<m>)`), and refuses a lot over
   `lot_size` or across modules — a deliverable of no module goes on its own; K5 judges each hold.
3. **One review**: the lot's diff stays within `review_budget_lines` and `review_budget_files`
   (P2, unchanged); one verifier signs one sheet, whose rows name their deliverable
   (`D<n> — Given …`, #754).
4. **All or nothing**: one squash, one revert. A deliverable that turns red is taken out of the lot,
   never bisected; the rest lands.
5. **Each is recorded**: `nstack deliver D<n> --held '#<pr>'` for each, from the one merge (#753).
6. **Grouping is the coordinator's judgment**, written in the coordination playbook: one module;
   one coherent subject (a shared surface or code); dependent risks together, independent ones
   apart; within the budget.

## Success criterion

On the project that trials it, by **2027-02-28**, over at least 10 lots compared with the single
pull requests of the same modules in the same period:
- **time to delivery per deliverable** (from its hold to its record) falls by at least 20%;
- **lock minutes per deliverable** (the time a pull request holds the merge turn, PDR-0029) fall;
- **verifier findings per 100 changed lines** stay within 20% of the single pull requests' — a
  lower rate would say the review was diluted;
- **defects after merge** per deliverable (an issue or a revert tracing to it within 30 days) are
  no higher.

How it is observed: from the forge's pull requests and the holds' history, counted by a script the
project keeps, not from lines written by hand.

## Removal condition

If the lots miss the criterion — no faster, or reviews diluted, or more defects — `lot_size`
defaults to 1 and the playbook section goes; K3 and K5 keep judging every line.

## Risks and mitigations

- **A diluted review**: the budget is unchanged, and the findings rate is measured.
- **One red deliverable blocking others**: it leaves the lot; dependent risks are grouped, independent
  ones kept apart.
- **A ceiling raised to escape review**: `lot_size` is read at the base, changed only by a pull
  request a human approves.
