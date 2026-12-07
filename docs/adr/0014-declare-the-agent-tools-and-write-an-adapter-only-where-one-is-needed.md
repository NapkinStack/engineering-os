# ADR-0014 — Declare the agent tools, and write an adapter only where one is needed

- **Status**: Accepted (2026-12-07), the how of PDR-0028; built in D341
- **Date**: 2026-12-07
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Scope**: `copier.yml` and the skeleton (two adapter files), `nstack init`, `nstack config`,
  `nstack skills`, `nstack doctor` (one rule), the adoption interview, the tooling profile
- **Reversibility**: easy — the answer left empty gives today's project back; the adapters are
  two files the project may delete

---

## Context

PDR-0028 decided the what. The team declares the agent tools it uses, several of them. An
adapter is written only for a declared tool that does not read `AGENTS.md` by default (Gemini
CLI, Aider). Skills go only to the folders the declared tools read. `nstack doctor` checks the
way in. While the answer is absent, nothing changes.

What exists already:
- The decider's settings are answers of `.copier-answers.yml`. `nstack config` changes one on a
  branch and renders the project again at its own version (#529), so the files written from an
  answer follow it.
- A file written only for some answers is left out by a `_exclude` condition. The forge's files
  are written this way (ADR-0010).
- `nstack skills` writes every playbook to `.claude/skills/` and `.agents/skills/` (ADR-0011), and
  removes only the skills it generated.

## Problem

Five choices remain:
1. the answer's shape;
2. how an adapter is written and removed;
3. which skills folders are written;
4. what `doctor` reads;
5. where the tool names live.

## Constraints

- Agent-agnostic, forge optional, no step by hand on the forge.
- The list of tools is open (PDR-0028 4b).
- An update changes nothing for a project that has not answered.
- The team's own lines in an adapter are kept.

---

## Prior art

**Dominant convention of the field:** the installer asks which agents the project uses, and
writes only their files.

**References examined:**

| Reference | What it does | Applicable here? |
|---|---|---|
| [GitHub Spec Kit](https://github.github.io/spec-kit/integrations/index.html), `specify init --integration <key>`, then `specify integration install <key>` | One integration at init; more installed later, one of them the default; `--integration none` for a mixed team | Yes: the tool is named at init and others added later. NapkinStack has no default tool to choose |
| [BMad Method installer](https://docs.bmad-method.org/start/install-bmad/), `npx bmad-method install -t claude-code,codex` | The coding tools picked once, several as a comma-separated list; skills into each tool's folder | Yes: several tools in one comma-separated answer, the shape chosen here |
| [Antigravity CLI](https://antigravity.google/docs/rules/), which replaced Gemini CLI on unpaid tiers (2026-06-18) | Reads `AGENTS.md` and `GEMINI.md` from the starting folder up to the repository root, skills from `.agents/skills/`, with no setting | Known tool, no adapter; Gemini CLI, still served on paid tiers, keeps its adapter |
| Rulesync, Ruler | One source, a file generated for every target tool listed in a config | Yes for the source; no for writing every tool's file |
| Copier, `_exclude` with a condition | A file rendered only when an answer asks for it; an update merges the team's lines | Already the engine's way (ADR-0010) |

---

## Options considered

### Option 1 — The answer as a closed multi-select of Copier
- Description: Copier's own `multiselect` question over a fixed list of tools.
- Advantages: Copier asks it and validates it.
- Drawbacks: a tool not on the list is refused, which breaks the open list of PDR-0028 4b.

### Option 2 — The answer as a comma-separated string, read by the engine (chosen)
- Description: `agents: "claude-code, codex"`. An empty string means not asserted.
- Advantages: it is asked at init as one line and changed by `nstack config agents <list>`, like
  every other setting. An unknown name is kept.
- Drawbacks: the engine parses it, and Jinja splits it in `_exclude`. Both read the same
  normalised form, and a test holds them the same.

### Option 3 — Adapters written by `nstack skills` or by a command of their own
- Drawbacks: a second writer beside Copier, with its own merge rules. An update would no longer
  keep the team's lines the way it keeps them for every other file.

### Option 4 — Do nothing
Rejected by PDR-0028.

---

## Decision

```mermaid
flowchart LR
  A["agents answer<br/>(.copier-answers.yml)"] -->|_exclude| G[".gemini/settings.json"]
  A -->|_exclude| R[".aider.conf.yml"]
  A -->|nstack skills| S[".claude/skills/ · .agents/skills/"]
  A -->|nstack doctor L11| D["each way in leads to AGENTS.md"]
  K["AGENTS.md (one source)"] -.read by.-> G & R & S
```
**Legend.** Solid arrow: what the answer decides, and who writes or checks it. Dotted arrow: the
adapter points to the source and holds nothing else.

**1. The answer.**
- `agents` in `copier.yml` is a string, `""` by default, and is asked at init. `nstack init
  --agents <list>` gives it without the prompt.
- The engine normalises it: lower case, trimmed, duplicates removed, kept in the order given.
- Known names: `claude-code`, `codex`, `cursor`, `copilot`, `windsurf`, `cline`, `kiro`, `junie`,
  `antigravity`, `gemini-cli`, `aider`. The engine holds this table once. For each tool it records whether the
  tool reads `AGENTS.md` by default, which skills folder it reads, and its adapter if it needs one.
- `nstack config agents "<list>"` changes it on a branch, as any setting. `nstack config agents
  ""` withdraws it.
- The adoption interview asks it in its own stage, with the other answers.

**2. The adapters** are skeleton files under a `_exclude` condition, so init, update and config
write them:
- `.gemini/settings.json`: `{"context": {"fileName": ["AGENTS.md", "GEMINI.md"]}}`, only when
  `gemini-cli` is declared.
- `.aider.conf.yml`: `read: [AGENTS.md]`, only when `aider` is declared.

The team's lines in them are merged by an update, as in every file the project owns. When a tool
leaves the answer, its adapter is removed by the same render, and `doctor` names one left behind.

**3. The skills.**
- `.claude/skills/` is written when `claude-code` is declared.
- `.agents/skills/` is written when any other tool is declared, an unknown one included.
- Both are written while the answer is empty.
- A folder no declared tool reads loses the skills `nstack skills` generated there, and nothing
  else. `nstack skills --check` reads the same answer, so CI and the workstation agree.

**4. `doctor`, rule L11** (local, like L1–L10).
- For each declared tool that needs an adapter, the adapter is there and still names
  `AGENTS.md`.
- Whatever the answer, a `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` at the root or in a
  module that holds no `@AGENTS.md` line is named, with the line to add. Its presence alone says
  Claude Code is used.
- An unknown declared tool is said once: no adapter is known for it. That line is information,
  not a gap.
- An adapter left for a tool no longer declared is named.

**5. The tooling profile** gains one row, *Agent tools*: the declared tools, and the minimum
version of each that reads `AGENTS.md` natively (Claude Code v2.1.281). The engine does not read
tool versions. The row is the rule, and a person checks it.

The kernel does not change: §4 already sends the agent to the module's `AGENTS.md`.

---

## Success criterion

> We will consider this was the right call if **PDR-0028's criterion is met on a rehearsal
> project answering `claude-code, codex, gemini-cli`, with no file written by hand** before
> **2027-01-31**.

What we do if it is not: correct the adapter or the check that failed; if the answer itself is
the cause, supersede this record.

---

## Consequences

**Positive:**
- One answer drives the adapters, the skills and the check.
- A project that has not answered sees no change.

**Negative and accepted debt:**
- The table of known tools has to follow the tools. When a tool starts reading `AGENTS.md` by
  default, its adapter is removed (PDR-0028's removal condition).
- Removal of an adapter through an update's render is to be measured in the build. If Copier
  keeps the file, L11 names it and the team deletes it.

**Impacts on other modules or contracts:**
- `copier.yml`, `config.SETTINGS` (a test already binds the two), `skills.FOLDERS`, and `doctor`.

**Context files this changes:**
- The adoption playbook (its interview);
- `RULES.md` (L11);
- `INSTALL.md`;
- `04-ai-context.md` §3, which says which tools read `AGENTS.md`;
- the tooling profile.

**Rule to automate:** L11.

---

## Rejected alternatives

- **A `CLAUDE.md` holding `@AGENTS.md`, written for Claude Code.** A root `CLAUDE.md` stops Claude
  Code from loading a module's `AGENTS.md` by itself (PDR-0028).
- **A closed list of tools** (Option 1), and **a second writer for the adapters** (Option 3).
