# PDR-0031 — A project's tools are reviewed against its needs: the product's at discovery, the agents' against a measured cost

- **Status**: Accepted (2026-12-08, on the decider's word), from #675: an independent study, then the
  decider's direction on the issue (2026-12-08); the four questions answered, last section
- **Date**: 2026-12-08
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: a new playbook *tooling review* and its skill, `discovery.md`, `framing.md`
  (a closure's decisions due), `adoption.md` (the interview), the tooling profile's choice criteria,
  `04-ai-context.md` §3, `security.md`; at most one line of `nstack plan`

> The PDR describes **what the product must do and why**, never its implementation.
> The how belongs to an ADR.

---

## User problem

A project picks its tools once, by habit, and rarely again:

- **Tools the product needs are found late.** A desktop application's end-to-end tests need a way to
  drive its interface; a web application's, a browser; an API's, contract tests. Today the tooling
  profile has the rows (*Driving a browser or an emulator*, *UI inspection*, *Contract compatibility*)
  but nothing asks who fills them, nor when: a project meets the gap at its first test sheet, after
  modules were cut without it.
- **Tools that make agents cheaper are chosen by popularity.** The study on #675 found the category's
  best-known tool (an output-compacting proxy, ~89k stars) measured at **+7.6 % cost at low effort,
  +0.1 % at high effort** in an independent paired benchmark, because the agent's own read and search
  tools bypass it; most of the forty-odd tools catalogued have no independent measurement at all. An
  agent asked to "survey proven tools" from stars and READMEs recommends it confidently.
- **An agent-side tool is a dependency with full access.** A hook, a proxy or an MCP server sees every
  input and output of the agent, credentials in reach; malicious MCP servers have been published
  (postmark-mcp, 2025), and models invent package names (≈ 5–20 %, Spracklen et al., USENIX Security
  2025). Nothing in nstack says so.
- **A choice is never revisited.** A tool that stopped paying, changed licence (source-available parts)
  or was overtaken stays, because no moment asks.

## Goal

At discovery, the tools the product needs are proposed to the decider from what the product is; later,
on events the project already has, the choice is replayed — kept, refined, replaced or dropped; an
agent-efficiency tool is proposed only against a cost the project measured. Every choice is the
decider's, recorded with a dated criterion, and no agent installs anything.

## Out of scope

- **A curated list of tools** shipped by nstack: stale at each release, and a liability.
- **Installing, enabling or configuring** a tool: the person's gesture, outside the agent's session.
- **A tool's name in the kernel or the playbooks**: the tooling profile alone names tools (unchanged).
- **A timer, a doctor rule on tools**: a market survey is no deterministic fact.
- **Measuring agent cost**: #620's work, or a project's own measurement, counted as PDR-0024 describes
  (rejected 2027-01-02, its counting kept); this PDR consumes it.

---

## Prior art

| Product / reference | Solution chosen | What we keep from it |
|---|---|---|
| GitHub Spec Kit, BMAD, Kiro steering (`tech.md`) | Declare the agent and the tools in use at start; no recommendation | **Declaration first**: the tooling profile and the `agents` answer (D341) already do it |
| OpenAI Codex best practices | "Add tools only when they unlock a real workflow. Do not start by wiring in every tool you use" | **The product scope**: a tool is proposed for a workflow the product needs |
| Claude Code *Manage costs*, `/usage` | Recommends configuration changes from measured usage, one per cause over 10 % of usage; prefers existing CLIs; disable unused MCP servers | **The efficiency scope**: proposed from a measured cost, tool-free levers first |
| Renovate, devcontainer Features | Keep declared dependencies current; a catalogue a person picks from | **Replay** of declared choices, never discovery by a bot |
| nstack's niche filter (`06-decisions.md` §3) and Prior Art Gate | Adoption, maintenance, licence and security, way out | **The criteria**, plus the measured effect and the declared agent tools |

**The convention the user already knows**: tools are declared where the project lives, chosen by
people, revisited when a dependency's state changes. **Why depart from it**: nobody proposes product
tools at the start; nstack's discovery already studies the product, so it is the one moment a need is
known before a module is cut.

---

## Options considered

| Option | What the user experiences | Cost | Chosen? |
|---|---|---|---|
| Do nothing | Gaps met at the first test sheet; agent tools chosen by popularity | 0 | No |
| Text only (the study's minimal design): a paragraph, a criterion, a security line | A rule that says how to choose, and no moment that asks | Very low | Kept as part of the decision, not enough alone |
| A market survey at discovery, every scope | A step on every project; agent tools proposed with no cost known | Medium, and against the evidence | No |
| **A *tooling review* playbook and skill, two scopes, run at discovery (product scope) and replayed on events** | One proposal at discovery, then one when an event calls for it; "none" a valid answer | Low: text, at most one line of `nstack plan` | **Yes** |

---

## Decision

### 1. One playbook, *tooling review*, with two scopes

| Scope | Examples | Needs a measured cost first? |
|---|---|---|
| **Product** — this project's nature | driving a desktop UI and reading its accessibility tree, a browser for a web app, contract tests for an API, fixtures for a data pipeline, load or accessibility tools | **No**: the need follows from the product |
| **Agent efficiency** — any project | compact output, search then excerpt, model routing (PDR-0024, since rejected: on a measured cost only), restarts (#620), context hygiene | **Yes**, and the tool-free levers first |

The playbook, exposed as a skill (`nstack skills`, ADR-0011), runs this sequence:

1. **The need**, named from the product (product scope) or from a measured cost (efficiency scope:
   which share, from which source). With no measurement, the efficiency scope stops here and says so.
2. **The tool-free levers first** (efficiency scope): quiet output, restart at a boundary, a lighter
   model for reading, skills over a long context file, existing CLIs over a server, a filter of a few
   lines the project writes.
3. **A live search, never recall** (`04-ai-context.md` §6): primary sources — the repository, its
   licence file, its security policy, its releases — and **independent measurements**. Each candidate
   with its canonical address and package coordinates, against lookalikes and name collisions.
4. **The criteria**: the niche filter (adoption, maintenance, licence and security, way out), plus the
   project's declared agent tools it supports (the `agents` answer), plus, for the efficiency scope, its
   **measured effect** independent of its vendor — "no independent measurement" said plainly.
5. **A proposal with "none" as a valid answer**, and a trial: what is measured before and after, on
   comparable work.
6. **The decider decides; the agent never installs.** The result is the tooling profile's row (*Tool
   chosen*, *Decision*); a structuring tool — one that sees every command or all traffic, a shared
   server — gets a decision record with its way out and a **dated success criterion**, read at its
   closure like any other (C10).

### 2. When it runs

- **At discovery**, product scope only: after *Shape*, before the challenge, the tools the product will
  need are proposed and the decider's answer recorded. Nothing is measured yet, so the efficiency scope
  does not run.
- **At adoption**, declaration first: the interview records the tools the existing project already runs
  (hooks, servers, filters found in the source) as tooling-profile rows, then the product scope runs on
  the gaps.
- **Replayed on events the project already has**, starting from the last run's decisions and what was
  measured since:
  - a cycle's closure, offered among the decisions due;
  - a new module (its nature may need a tool: a first UI, a first API);
  - a measured friction — a module's failure rate or duration, a session's cost;
  - a tool's success criterion reached or missed (C10);
  - the decider's request.
- Nothing runs on a timer.

### 3. Rules every project gets, whether it runs the review or not

- `04-ai-context.md` §3: an agent-side tool (hook, proxy, server, filter) sees everything the agent reads
  and runs; it is a dependency, chosen as one, never installed by an agent.
- The tooling profile's choice criteria: for an agent tool, its measured effect independent of its vendor,
  and the declared agent tools it supports.
- `security.md`: agent-side tools count as dependencies; a project-shared server that headless agent
  sessions load without asking is reviewed like code.

---

## Expected behaviour

```mermaid
flowchart LR
    D["discovery<br/>product scope"] --> R["proposal<br/>none is valid"]
    E["an event:<br/>closure, new module,<br/>measured friction,<br/>criterion due, request"] --> P{"scope"}
    P -->|product| R
    P -->|"efficiency,<br/>cost measured"| L["tool-free levers first"] --> R
    P -->|"efficiency,<br/>nothing measured"| S["stops, says why"]
    R --> X["the decider decides<br/>profile row, or a record<br/>with a dated criterion"]
    X --> I["the person installs"]
```

**Legend** — a box is a step; a diamond, the choice of scope. Only the decider's box decides; only the
person's box installs.

**Nominal journey**: a desktop application's discovery shapes its first deliverable; the review proposes
two ways to drive its interface, with their licences, maintenance and the agent tools each supports, and
"write a thin driver ourselves"; the decider picks one; the profile's *Driving a browser or an emulator*
row names it with the decision; the person installs it.

**Edge cases**: no product need found — the review says so in one line; an efficiency request with no
measurement — it stops and names the measurement to make (PDR-0024's counting); a candidate with no
independent measurement — proposed only with that said, and a trial plan.

**Business rules**: never install; never a tool's name outside the profile and the decision records;
"none" always offered; the efficiency scope never runs without a measured cost.

**Permissions**: the decider decides; any agent may run the review; only a person installs.

**Acceptance criteria**: a fresh agent session, given a discovery of a desktop application, proposes
product tools with sources and "none", and installs nothing; asked for an efficiency review with no
measurement, it stops and says what to measure.

---

## Build stages

| # | Stage | Gate |
|---|---|---|
| 1 | The rules of §3 (text), and the shared `.mcp.json` the decider allowed (question 4) | — |
| 2 | The playbook and its skill; the discovery and adoption lines; the closure's offer | Stage 1 |
| 3 | `nstack plan` says at a closure that a review may be offered, where a module was created or a tool's criterion fell due in the cycle — only if stage 2's closures show it forgotten | Two closures read |

## Success criterion

We will consider this was the right call if, before **2027-03-31**, on the next two projects through
discovery or adoption: each records its product tools as the decider's decision before its first test
sheet, none meets an unfilled tooling row at that sheet, and no agent installed a tool. For the efficiency
scope, by the same date: every agent tool adopted on a project carries a measured before/after on its
decision.

How it is observed: the tooling profile's rows and their decisions; the projects' first test sheets;
the decision records' reading lines.

<!-- Read at <cycle>'s closure, <YYYY-MM-DD>: met | missed | superseded -->

## Removal condition

The playbook is removed if, by 2027-06-30, no project ran it twice, or if the agent tools themselves offer
a review from measured usage that covers both scopes; the rules of §3 stay.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Ceremony at discovery | Product scope only, one proposal, "none" valid; PDR-0011's ceremony follows consequence |
| Recommendation bias toward what is popular | Live primary sources, independent measurements, "no measurement" said |
| A malicious or renamed package | Canonical address and coordinates; the person installs, after reading |
| Licence drift after adoption | The way out recorded; replay at a closure |
| The efficiency scope never fires | Accepted: no measurement, no proposal; it waits for a project's measurement or #620 |

## Impacts

- **Existing users**: a new playbook and skill on `nstack update`; nothing asked until an event.
- **Context files this changes**: none — the kernel gains no line; `04-ai-context.md` is the handbook.
- **Data**: none.

## The decider's answers (2026-12-08)

1. Discovery: does the product review sit after *Shape* and before the challenge, or at the decision?
   **After *Shape*, before the challenge**, as proposed.
2. A closure: is the review offered among the decisions due, or only run on a trigger that fired in the
   cycle? **Offered**, as proposed.
3. Adoption: does the interview record agent-side tools already in use as profile rows? **Yes**, as
   proposed.
4. A project-shared `.mcp.json`, ignored today by H1: allowed by a decision record, or never? **Allowed
   by a decision record**, on two conditions: each server pinned to a version, and no secret in the file.
   Without such a record the file stays ignored.
