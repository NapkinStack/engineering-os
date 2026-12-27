# PDR-0033 — A lot delivers several deliverables of one module in one review

- **Status**: Accepted (2026-12-12, by the decider): option A as a trial, option B dropped, the
  success criterion dated 2027-02-28 with its thresholds as proposed. Proposed the same day, D390,
  from #755 and #751: the decider's direction (several deliverables of one module in one pull
  request), then, after an audit of a project's last 80 merged pull requests, option A alone. Decision 2
  amended D393: a deliverable already on record is warned of, as built, and one of no module goes
  on its own. Amended 2026-12-25 (D429, #759), by the decider: the trial ends before its date, lots
  are kept and `lot_size` stays 4 by default, on a first reading that settles one measure of the four
  (*First reading*). Amended 2026-12-27 (D437, #823), on the decider's word: the lots are written in
  the cycle and read when it is accepted (Decision 7), which comes back on #792
- **Date**: 2026-12-12
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: `nstack pr-check` (K3, K5, C13), a setting `lot_size`, `nstack deliver` and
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

- A new unit of acceptance: the deliverable stays the one that is accepted — its criteria, its hold, the
  decider's acceptance. A lot is planned (Decision 7), never accepted on its own.
- A command that writes the lots: the refusal gives the line to paste where one correction exists. It
  reopens if, in the first cycle under C13, the form is refused several times or lots are often reworked.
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
7. **The lots are planned in the cycle** (amended 2026-12-27): `lots:` in its front matter, each with its
   deliverables, the lots it waits for and, for a lot of one, why it is not grouped. The pull request that
   gives the cycle the decider's word is refused without them or when they do not hold together (C13), and so is a
   later one that breaks them; a cycle already accepted is exempt, with no marker and no date.
   This comes back on #792, which had declined such a key (D423): how a team groups was its own, and the order went
   to the deliverables. What changed: an independent audit of 100 delivery pull requests of a real project,
   private — of 24 groups planned for one pull request, 11 came apart, 9 of them over the budget —,
   with a plan written in a form that changed from one cycle to the next. The audit advised an optional field,
   later; the decider chose the rule, now: what they accept must be readable when they accept it.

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

### First reading, 2026-12-25

On the project that trials it, merges from 2026-12-13 to 2026-12-25: 18 lots (54 deliverables)
against 53 single pull requests (36 deliverables).

| Measure | Lots | Single pull requests | What it says |
|---|---|---|---|
| Hold to record, median | 10.7 h | 28.6 h | 63% less: the threshold of 20% is met |
| Last commit to merge, per deliverable | 16.4 min | 39.5 min | Less, but an indirect reading of the lock; per pull request the two are equal (41.1 and 39.5 min) |
| Findings per 100 changed lines | 0.24 | 0.25 | Not settled: 5 pull requests read on each side |
| Defects after merge | 1 | 4 | Too early: no revert, a median exposure of 10.5 days for the lots and 4.9 for the others, where the criterion counts 30 |

**Limits**: the coordinator chooses what is grouped, so the two sides are not alike; the deliverables
of one lot are not independent; the count was made once and replayed by nobody.

The criterion as a whole is therefore not shown to be met: keeping the lots is the decider's
judgment. One reading is left: the defects, after **2027-01-24**, when the last of these merges is
30 days old.

## Removal condition

If the reading left shows more defects per deliverable in the lots, the question goes back to the
decider. Should the lots then be dropped, `lot_size` defaults to 1 and the playbook section goes; K3
and K5 keep judging every line.

## Risks and mitigations

- **A diluted review**: the budget is unchanged, and the findings rate is measured.
- **One red deliverable blocking others**: it leaves the lot; dependent risks are grouped, independent
  ones kept apart.
- **A ceiling raised to escape review**: `lot_size` is read at the base, changed only by a pull
  request a human approves.
