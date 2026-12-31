# 04 — AI context

## 1. Context is a resource, not a reservoir

Loading "the whole repo just in case" is the most common and most expensive mistake. It
has three effects, all bad:

1. **Dilution** — the relevant information drowns; reasoning quality drops as the
   context grows.
2. **Boundary contamination** — an agent that *sees* another module's implementation
   ends up using it. Coupling is born of visibility.
3. **Cost** — in tokens, in latency, and in human attention at review time.

> **Never scan the project wholesale "just in case".**

Context isolation is therefore not a prompting technique: it is an **architectural
concern**. Splitting into modules serves as much to bound what an agent has to load as to
organise deployment.

---

## 2. The scoping procedure

```mermaid
flowchart TD
    T["Incoming task"] --> S{"Scope<br/>identifiable?"}
    S -->|No| S2["Clarify, or state<br/>an explicit assumption"] --> S
    S -->|Yes| U["Load in the kernel's §4 order: charter, your cycle section,<br/>project rules, the module's MANIFEST and AGENTS.md"]

    U --> N["+ the playbooks the task triggers:<br/>the kernel's table, §4 — the only list"]
    N --> V["LOCAL inventory:<br/>code, tests, contracts, decisions"]

    V --> W{"Does the change cross<br/>a boundary?"}
    W -->|No| X["Context frozen<br/>→ oracle, then implementation"]
    W -->|Yes| Y["STOP — explicit widening"]

    Y --> Y1["Name the modules concerned<br/>and what is missing"]
    Y1 --> Y2["Load only their CONTRACTS,<br/>never their implementation"]
    Y2 --> Y3{"Contract<br/>enough?"}
    Y3 -->|Yes| X
    Y3 -->|No| Z["Contract change<br/>→ expand/contract, separate PR"]
    Z --> Z2["A boundary signal to record"]

    style Y fill:#7c2d12,color:#fff
    style Z fill:#7c2d12,color:#fff
    style X fill:#065f46,color:#fff
```

**Legend** — green: the nominal path · red: stop, and what it costs.

"**Context frozen**" means: from that point on, no file is added to the context without
going back through the boundary-crossing question. An exploration that widens gradually
during implementation is the symptom of a failed framing, not of a useful discovery.

---

## 3. Loading order and budget

```
1. kernel AGENTS.md                     always        ~250 lines
2. the charter; of the current cycle,  always        docs/project/ — the cycle's front matter
   its front matter and your sections                 and the section of each deliverable you work on, not the rest
3. the project's own rules              always        always.md, then <x>.md with playbook <x>
4. the target module's MANIFEST         always        short
5. the module's local AGENTS.md         always        ~50-100 lines
6. triggered playbook(s)                conditional   1 to 2 for the work; documentation and pause-and-resume
                                                   come with its pull request
7. relevant local code and tests        targeted      not the whole module
8. contracts consumed                   targeted      the contract, not the implementation
9. ADR/PDR tied to the area changed     when they exist
10. another module                      NEVER without an explicit crossing
```

**What does not exist yet is skipped.** A project fresh from `nstack init` has no charter, no
cycle, no rules file and no module: steps 2 to 5 load nothing. An unframed project (`project.md`,
*Framed, or unframed*) may still hold a proposed charter or a discovery, and a framed one no rules
file: load what is there. The absence is no gap to fill before working — the work goes on unframed.
Discovery (`discovery.md`) or framing (`framing.md`) is loaded only when the task is one, by the
kernel's table; `nstack plan` names the stage the project is in.

**Which tools read `AGENTS.md`.** Every file above named `AGENTS.md` reaches the agent only if its
tool reads it. Codex, Cursor, GitHub Copilot, Windsurf, Cline, Kiro, Junie and Antigravity read it
by default; Claude Code from v2.1.281, unless a `CLAUDE.md`, `.claude/CLAUDE.md` or
`CLAUDE.local.md` is found first — that file then holds the line `@AGENTS.md`. Gemini CLI and
Aider read it through an adapter, which the project writes only when the team declares them: the
`agents` answer, changed with `nstack config agents "<list>"`. `nstack doctor` checks each way in
(L11); the skills go only to the folders the declared tools read, to both while none is declared.

Before exploring, an agent must be able to answer five questions. If one has no answer,
the problem is the framing, not the context:

- Which **module** is concerned?
- Which **contracts** are involved?
- Which **tests** already exist on this area?
- Which **decisions** (ADR/PDR) constrain this choice?
- What is this task's **oracle**?

**What a command prints is context too.** Run a command in its quiet form when it has one,
and read a long output through what decides — the failures, the summary line. A failure is
read in full: nothing filters out the lines of the error being fixed. The tool that filters
is the workstation's, or one the project names in its rules (`docs/project/rules/`); the
framework requires none.

**An agent-side tool is a dependency.** A hook, a proxy, a server an agent calls, a filter over
what commands print: each sees everything the agent reads and runs. It is chosen as a dependency
is — a row of `.nstack/tooling-profile.md` or a decision record, the decider's — and never
installed by an agent; `tooling-review.md` proposes one to make agents cheaper only against a cost
the project measured. A project-shared `.mcp.json` stays ignored (`.gitignore`) unless a decision
record allows it, on three conditions: each server pinned — an exact version (`npx -y pkg@1.2.3`)
or an image digest (`@sha256:…`), never `latest` nor a bare package name; no secret — a
credential is a variable each person sets (`${VAR}`), never a value in the file; no workstation
path — commands and paths relative to the repository: hygiene H1 refuses a home directory's, the
reviewer reads the rest. That record's
pull request removes the line from `.gitignore`, and the file is reviewed like code from then on.
`nstack update` never adds the line back by itself: where the framework changed the lines next to
it, the update stops on a conflict in `.gitignore` — keep the framework's new lines, without the
`.mcp.json` line, which the side marked *after updating* (and a `||||||| last update` section,
where git shows one) still holds.

**One session, one task.** A session keeps what its earlier tasks needed. When the task
changes — another module, or another deliverable unless both are in one lot — it writes down what the next
one needs, where things stand and what is left, and a fresh session starts from that
(`.nstack/playbooks/pause-and-resume.md` says when). A wide search runs
in a separate agent, and only its conclusion comes back (§5).

---

## 4. Crossing a boundary

This is the mechanism that separates a system with boundaries from one that merely looks
like it has them. Crossing is not forbidden: it is made **explicit, expensive and
traced**, and therefore rare.

When a task seems to need a second module, one of these four answers almost always
applies — in this order of preference:

| Answer | When | Cost |
|---|---|---|
| **1. The contract is already enough** | The most frequent case. The information exists, it had not been looked for. | None |
| **2. The contract must expand** | A real need on the consumer side. | Expand/contract (`03-contracts.md`) |
| **3. The task was badly split** | It actually contained two tasks. | Re-split, two issues |
| **4. The boundary is wrong** | The contract structurally cannot suffice. | An *Architecture* issue; do not work around it |

**Case 4 is the system's most valuable signal.** Being unable to work through the
contract alone is the most reliable coupling symptom you can collect — and it is
collected for free, on every task, by the agent itself.

Working around it by importing the other module's code directly destroys the information
*and* the boundary in a single move.

---

## 5. Multiple agents

Use several agents **only** when the benefit is clear:

| Legitimate case | Why |
|---|---|
| Genuinely parallel work: distinct modules, or distinct held deliverables of one module | The boundaries, or the holds and one merge at a time, keep the writers apart |
| Independent review | A context uncontaminated by the generation detects more |
| An isolated investigation or spike | Avoids polluting the main task's context |
| Comparing two approaches | Each reasoned without knowing the other |
| One-off specialist expertise | Security, performance, accessibility |

Do not multiply agents for a simple task: the cost of coordinating and synthesising soon
exceeds the gain.

**Delegating: fit, brief, check.** A delegate is any agent started for one part of a task.

- **Fit.** A lookup or a wide read goes to the lightest agent that can do it; framing, judging
  and review go to one as capable as the question is hard. An edit of a few lines, or a search
  whose target is known, is done where it is: the delegate would first have to learn the context.
- **Brief.** The delegate works from its brief; unless the tool hands it the conversation, it
  knows nothing else. The brief says the goal, what is already ruled out, the files and
  sources to start from, what not to touch, and the report expected: its length, and
  `file:line` or a link behind each finding. **Not for whoever verifies or reviews a change**:
  they are told where it is and nothing of what you think of it (`verification.md`, and
  `coordination.md`, *Name the verifier*).
- **Check.** A report is a claim, not a result. Whoever delegated opens the evidence of what they
  are about to act on, before relaying or merging it. A draft is challenged by another session,
  never approved by the one who wrote it.

**Consistency rule.** The agents share the same sources of truth, the same contracts and
the same decision formats. They **never** each invent their own conventions. Typical
roles: Architect, Product, Software Engineer, QA, Security, UX/UI, DevOps/SRE, Reviewer,
Researcher.

**Boundary rule: one writer per module's files at a time.** Two agents never write the same
files at once. Parallel work is on distinct modules, or on distinct deliverables of one module,
each held (`nstack claim`) on its own branch and merged one at a time, brought up to date at the
last moment (G22). Two agents on the same deliverable, or on the same files, means a merge
conflict and an impossible review. Where several agents work, one may pilot them: the
**coordinator** names each author its deliverable or lot, names each verifier, orders the merges and alone addresses the decider
(`coordination.md`).

---

## 6. Research and verification

When the information is likely to have changed — versions, APIs, options, tool
capabilities, the state of an ecosystem — look it up **before** deciding.

| Do | Do not |
|---|---|
| Prefer primary sources and official documentation | Rely on a memory from training |
| Check versions and compatibility constraints | Assume an option exists because it would be logical |
| Distinguish facts from opinions | Present a preference as a technical constraint |
| Say when the information is not known | Invent an API, a command, a version, a capability |

Order for resolving an uncertainty, from cheapest to most expensive:

```
1. inspect the module and its tests
2. read the contract concerned
3. read the related ADR/PDR
4. look up the official documentation
5. ask for clarification  ← only when genuinely blocking
```

Asking for clarification on something findable in thirty seconds is an unjustified
coordination cost. Moving ahead on an undeclared assumption is worse. The right middle
answer: **move ahead with an explicitly stated assumption**, and surface it in the
closing summary.

---

## 7. Writing and keeping a context file

A context file is what an agent reads on every task it is given: a module's `AGENTS.md`,
the project's rules (`docs/project/rules/`). It pays for every sentence on every task, and a
file generated from the code tells it nothing it could not read. It is written by the agent,
from the decider's words, and kept current by the project's events, never regenerated.

- **Every sentence cites its source**: an answer of the decider, a decision, an incident,
  with its date. A sentence with no source is not written. A rule's source goes in its *Why*.
- **Only what nothing else states**: what the code, a manifest or another file proves is
  left out, so the file stays short. Check it against the front page, the product or charter,
  the module's README and `MANIFEST.yaml`, and the kernel.
- **Read back**: before the pull request, the decider reads the text, not the diff, and
  corrects it in their own words.
- **Tested** when the file is first written: a fresh session given only the file answers
  the questions it was written from that a future task needs; a different answer names a
  missing sentence.

| Event | What changes, in that event's own pull request |
|---|---|
| A person's **correction** of an agent, on what a context file should have said (the kernel, §9) | The sentence is added to that file, cited `(correction, @<handle>, <YYYY-MM-DD>)` |
| A **module is created** | Its `AGENTS.md`: what is specific to it, from the decider's answers recorded in its creation ADR |
| A **decision is accepted** that changes how the work is done | Each file its record names under *Context files this changes* |
| A context file **contradicts the code** | The agent reports it. A statement of fact gives way: the agent follows the code and the sentence is corrected. A rule or a decision stands: the code that departs from it is reported, and changed by its own task |

No command does this: an engine cannot write the sentences, and a command runs when someone
remembers it. Adoption writes the first files the same way (`.nstack/playbooks/adoption.md` §5).
