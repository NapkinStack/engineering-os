---
goal: "<One sentence: the outcome of this cycle>"
status: proposed          # proposed | accepted | closed | stopped — the decider accepts
appetite_weeks: 2         # the time the decider WANTS to spend, not an estimate — appetite_days: N instead, never both, for a cycle shorter than a week
start: 2026-01-05         # YYYY-MM-DD
end: 2026-01-19           # start + appetite: the first day the cycle is over — the circuit breaker
# accepted_on: YYYY-MM-DD # accepted while another cycle runs: stays proposed, the running cycle's closure starts it; kept once accepted
deliverables:
  - id: D1
    title: "<An outcome a user can observe; for a spike, the question it answers>"
    module: "<module name>"   # null for a spike run outside the code, or whose product is a record, not shipped code
    state: proposed       # proposed | ready (testable criteria) | in-progress (older, still read) | accepted (at the closure: nstack deliver --write-states) | deferred | dropped — held and delivered are read from records, never written
    # issues: ["#40"]     # the open issues it takes up: on GitHub, the board closes each as a duplicate of its issue
    # after: [D2]         # the deliverables of this cycle it waits for, if any: nstack plan says those not delivered yet
    acceptance:           # given · when · then, required from ready on: the test sheet starts here
      - "Given <context>, when <action>, then <observable result>"
lots:                     # one entry per pull request, read when the decider accepts the cycle (C13); each deliverable with a module in exactly one
  - {id: L1, deliverables: [D1], alone: "<reason>"}   # alone: why a lot of one is not grouped; none on a lot of several
  # - {id: L2, deliverables: [D2, D3], after: [L1]}   # one module, at most the project's lot_size; after: the lots it waits for, if any
# outcome: completed      # closed: completed | shipped — stopped: reframed | stopped
# ended_on: YYYY-MM-DD
# success:                # at the closure, the charter's success criteria this cycle moved, if any
#   - criterion: 1        # its number in the charter's list, from 1
#     state: observing    # met | observing — the latest closure's record is its state
#     since: YYYY-MM-DD   # observing: the day observation started
---

# Cycle NN — <title>

> The framework's words: `.nstack/handbook/glossary.md`.

> Copied to `docs/project/cycles/NN-<slug>.md` at framing (`.nstack/playbooks/framing.md`). One accepted cycle at a
> time; no automatic extension.

## Goal

<Why this outcome, now.>

## Deliverables

One section per deliverable, under its identifier: a session reads the front matter and the
section of each deliverable it works on, never the others. What binds goes here — why it waits for
another (which one is `after`, above), what it depends on outside the cycle, its decisions and
their links, never who takes a deliverable (a hold says it: `nstack claim`);
what was tried, what it cost and what was refuted goes to the project's log issue (`.nstack/handbook/06-decisions.md` §9).

### D1

<What binds this deliverable that the front matter cannot hold.>

## What needs a person

<What only a person can do in this cycle: a trial, a word, a gesture. `nstack plan` opens with it and stops
showing a row once its deliverables are done: never delete one by hand. Everything else, agents carry.
At framing, delete the rows you do not need.>

| Deliverable | Who | The literal gesture |
|---|---|---|
| <D1> | <who> | <the literal gesture> |

## Out of scope

<Not done in this cycle, even if time remains.>

## Later

<Candidates for the next framing: what framing left out, and ideas that came up during the
cycle.>

## Open questions

**Blocking:** <none left once the cycle is accepted>

**Not blocking:**

## Closure

<Written at the end: what was delivered, which success criteria moved, what was deferred,
where the next framing starts.>

**Documents brought current:** <the front page, the module map, a module's page — each with
its pull request; or "none", and why nothing a reader sees has changed>
