# Playbook — Tooling review

> **Trigger.** Load this playbook when you are touching: a tool the product or its agents need:
> proposing, reviewing or replacing one.
>
> **This project's own rules** on the subject, when it has any: `docs/project/rules/tooling-review.md`
> — read them with this playbook. They add to it or tighten it.

---

## The rule: you propose, the decider decides, a person installs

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

*Legend: a box is a step, the diamond the choice of scope. Only the decider's box decides; only
the person's box installs.*

A project picks its tools once, by habit: the tools its product needs turn up at the first test
sheet, after its modules were cut without them, and the tools that would make its agents cheaper
are picked by popularity, then never looked at again. This review asks at the moments the project
already has. **"None" is always a valid answer**, and you never install, enable or configure a
tool: that is a person's gesture, outside your session.

## Two scopes

| Scope | What it covers | Runs when |
|---|---|---|
| **Product** | What this product's nature needs: a way to drive a desktop interface and read its accessibility tree, a browser for a web application, contract tests for an API, fixtures for a data pipeline, load or accessibility checks | The product is known: no measurement needed |
| **Agent efficiency** | What makes the agents' work cheaper: compact output, search then excerpt, the model a task runs on, restarts at a boundary, context hygiene | **Only against a cost the project measured**: which share of which sessions, from which source — the agent tool's own usage report over comparable sessions. With none, the review stops here and names the measurement to make |

## When it runs

- **At discovery**, product scope only: after *Shape*, before the challenge (`discovery.md`).
  Nothing is measured yet, so the efficiency scope does not run.
- **At adoption**, declaration first: the interview records the tools the project already runs —
  hooks, servers, filters found in the source — as rows of `.nstack/tooling-profile.md`; then the
  product scope runs on the rows the product needs and nobody fills (`adoption.md`).
- **Replayed** on events the project already has, starting from the last run's decisions — the
  profile's rows, their records — and what was measured since:
  - a cycle's closure, where it is offered among the decisions due (`framing.md`);
  - a new module, whose nature may need a tool: a first interface, a first API (`nstack new-module`
    names this review among its next steps, before the first file of code);
  - a measured friction: a module's checks failing or slow, a session's cost;
  - a tool's success criterion reached or missed, read at a closure (C10);
  - the decider's request.

Nothing runs on a timer: a market survey is not a fact a check can compute.

## The review

1. **The need.** Name it from the product — "the end-to-end tests of a desktop application must
   drive its interface" — or, for the efficiency scope, from the measurement: the share, the
   sessions, the source. A need you cannot name ends the review: say so in one line.
2. **The tool-free levers first** (efficiency scope). A command's quiet form; a restart at a
   boundary (`pause-and-resume.md`); a lighter model for reading; a playbook loaded on its trigger
   rather than a longer context file; a command the workstation already has rather than a server;
   a filter of a few lines the project writes. Propose a tool only for what these leave.
3. **A live search, never recall** (`.nstack/handbook/04-ai-context.md` §6). Primary sources — the
   tool's repository, its licence file, its security policy, its releases — and **measurements made
   by someone other than its vendor**. Give each candidate's canonical address and package
   coordinates, checked against lookalikes and names that collide: a model invents package names,
   and malicious servers have been published under plausible ones.
4. **The criteria.** The niche filter (`.nstack/handbook/06-decisions.md` §3): adoption,
   maintenance, licence and security, the way out; the declared agent tools it works with (the
   `agents` answer); and for the efficiency scope its measured effect — "no independent
   measurement" said plainly when there is none. Popularity is not a criterion.
5. **The proposal**, the table below, with "none" — and "a few lines of our own" where that is
   smaller — as rows; and for a candidate, **a trial**: what is measured before and after, on
   comparable work.
6. **The decider decides.** Recording is the decider's answer, written:
   - a tool chosen: its row of `.nstack/tooling-profile.md` — the capability it serves, a row
     added when none fits —, *Tool chosen*, and *Decision* with the date and the review;
   - a **structuring** tool — one that sees every command or all traffic, or a server the team
     shares — gets a decision record (`.nstack/handbook/06-decisions.md`) with its way out and a
     **dated success criterion**, `**YYYY-MM-DD**`, read at its closure like any other (C10); a
     shared `.mcp.json` follows `.nstack/handbook/04-ai-context.md` §3;
   - "none": one line where the review ran — the discovery's section, the closure, the pull
     request.

```markdown
**Need:** <from the product, or the measured cost: share, sessions, source>
**Tool-free levers:** <efficiency scope only: tried or proposed first>

| Candidate | Address and coordinates | Licence | Maintained | Security | Agent tools | Measured, independently | Way out |
|---|---|---|---|---|---|---|---|
| None | — | — | — | — | — | — | — |
| <tool> | <repository · package@version> | <licence> | <last release, maintainers> | <policy, advisories> | <declared ones it works with> | <source, or "none": required for the efficiency scope> | <what replacing it costs> |

**Proposed:** <one row, and why> · **Trial:** <measured before and after, on what work>
**Decided:** <the decider's answer, date>
```

## Bounds

- A review is one session and one proposal. A replay reads the last decisions first and proposes
  only what changed since.
- A tool's name is written in the tooling profile and the decision records alone — never in the
  kernel, a playbook or the project's rules (`.nstack/tooling-profile.md`).
- You never install, enable, configure or start a tool, even one the decider chose: you give the
  person the gesture, from the tool's own documentation.
- Measuring the agents' cost is not this review's work: it consumes a measurement; it never
  invents one.
