---
decision: proposed          # proposed | go | clarify | stop — the decider decides
decider: "@<github-handle>" # the human who decides
decided_on:                 # YYYY-MM-DD, with the decision
challenger: ""              # from criticality high: @human, or the agent session
source: "<path or URL>"     # read, never written
read_at: "<commit, or date and tree hash>"
round: 1
---

# Adoption

> The framework's words: `.nstack/handbook/glossary.md`.

> Run by your agent (`.nstack/playbooks/adoption.md`). The source is never written.

## 1. Study

<A row per claim, numbered across the headings; each heading has a claim or "not found".>

| # | Heading | Claim | Evidence (`file:line`) | Settled by |
|---|---|---|---|---|
| C1 | Stack and commands | | | |
| C2 | Structure | | | |
| C3 | Behaviour's surface | | | |
| C4 | Data and secrets | | | |
| C5 | Delivery | | | |
| C6 | Defects seen | | | |

**Assumptions** — what the code cannot show about the product, a row each, as the question that settles it:

| # | Question | Settled by |
|---|---|---|
| A1 | | |

## 2. Interview

| # | Question | Answer, rewritten and confirmed | Settles |
|---|---|---|---|
| R1 | | | |

**Open questions:**

## 3. Proposal

| Module | From (source folder) | Responsibility | Criticality | Why |
|---|---|---|---|---|
| | | | | |

| # | Given · when · then | Compared by |
|---|---|---|
| S1 | | |

**Not imported, and why:**

**Debt:**

**Challenge** *(from criticality high; below it, "not required")*:

## 4. Import

<Per module: the pull request, and each scenario's result on the source and on the import.>

## 5. Decision

<go · clarify · stop, the reasons, and for a go why each objection does not block it.>
