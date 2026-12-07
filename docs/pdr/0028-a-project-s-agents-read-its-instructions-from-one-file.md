# PDR-0028 — A project's agents read its instructions from one file, whichever tool they run in

- **Status**: Accepted (2026-12-07, on the decider's word), from #655; proposed in #656, after
  an independent analysis. Several tools may be declared at once (asked by the decider, 2026-12-07)
- **Date**: 2026-12-07
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: the project's answers and `nstack config`, `nstack init` and the adoption
  interview, `nstack skills`, `nstack doctor`, the kernel `AGENTS.md`, the tooling profile

> The PDR describes **what the product must do and why**, never its implementation.
> The how belongs to an ADR.

---

## User problem

A NapkinStack project gives its agents one instruction file, `AGENTS.md`: the kernel at the root,
and one per module. Whether an agent reads it depends on the tool, and nothing tells the team when
it does not:

| Tool | Reads `AGENTS.md` | Fails silently when |
|---|---|---|
| Codex | Natively, from the root down to the working folder | — |
| Cursor, GitHub Copilot, Windsurf, Cline, Kiro, Junie | Natively, nested files too | — |
| Claude Code | Natively from v2.1.277, nested files when it opens one there | a `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in the folder or above it — `/init` writes one —; the version is older; before v2.1.281, on Amazon Bedrock or with telemetry off |
| Gemini CLI | Only when `context.fileName` names it in `.gemini/settings.json` | always, by default: it reads `GEMINI.md` |
| Antigravity CLI, which replaced Gemini CLI on unpaid tiers on 2026-06-18 (noted by ADR-0014) | Natively, `AGENTS.md` and `GEMINI.md` from the starting folder up to the root | — |
| Aider | Only when its configuration reads it (`read: AGENTS.md`) | always, by default |

When it fails, the agent works with none of the kernel: no five laws, no identity, no playbook
trigger, no verification. The work still looks normal; only the checks catch what they check.

Two more costs, measured on 2026-12-07:
- `nstack skills` writes every playbook twice, in `.claude/skills/` and `.agents/skills/`,
  whichever tools the team uses; Cursor and Copilot read both folders, so they may list each skill
  twice.

## Goal

Every agent the team uses reads the kernel and the module's `AGENTS.md`, from one source the team
edits in one place, and the project holds no file for a tool it does not use.

## Out of scope

- Instructions for one tool only. A sentence true for every agent goes in `AGENTS.md`; a team that
  wants a tool-specific note writes it in that tool's own file, which stays the team's.
- The agents' models (PDR-0024) and their identities (`nstack agent add`).
- A tool's user-level files (`~/.claude/CLAUDE.md`, `~/.gemini/GEMINI.md`): each person's own.

## Prior art

| Product / reference | Solution chosen | What we keep from it |
|---|---|---|
| [AGENTS.md](https://agents.md), Linux Foundation's Agentic AI Foundation since 2025-12 | One Markdown file at the root, nested files per folder, nearest wins; read natively by Codex, Cursor, Copilot and many other tools | **One source**: already NapkinStack's |
| Claude Code, [memory](https://code.claude.com/docs/en/memory.md) | Reads `AGENTS.md` natively, nested files on demand, only with no `CLAUDE.md`; documents a `CLAUDE.md` that imports it with `@AGENTS.md`; a *Project instructions* setting to read both, in the user's settings only | **Native reading, checked**: a `CLAUDE.md` without the import is the failure to name |
| Gemini CLI, [GEMINI.md](https://geminicli.com/docs/cli/gemini-md/) | `context.fileName` in the project's `.gemini/settings.json`, a name or a list | **A one-line adapter** in a file the project commits |
| Aider, [conventions](https://aider.chat/docs/usage/conventions.html) | Reads a file only when its configuration names it | The same adapter |
| Rulesync, Ruler and similar generators | One source, every tool's file generated, all of them | The generation; not "all of them": files for tools nobody uses are noise a reader must skip |
| PDR-0024, NapkinStack | "The file is the adapter: one per tool, generated from one source" | The same principle, for instructions |

**The convention the user already knows**: `AGENTS.md` is the instruction file, and a tool that
does not read it by default is pointed to it by one line.

## Options considered

1. **Say nothing**, as today: works for Codex, Cursor and Copilot, and fails silently elsewhere.
2. **Write every tool's file in every project**: the maintainer's first leaning. Nothing to ask,
   but a project carries files for tools it does not use, which every reader must learn to skip;
   and a root `CLAUDE.md` stops Claude Code from loading a module's `AGENTS.md` by itself.
3. **A check only**: `nstack doctor` names a tool that would not read `AGENTS.md`. It finds the
   gap without closing it.
4. **The team declares its agent tools; the engine writes a one-line adapter only for a declared
   tool that needs one, and `nstack doctor` checks it** (chosen).

## Decision

**1. `AGENTS.md` stays the one source.** The kernel and each module's file are the only places an
instruction for every agent is written.

**2. One answer, `agents`, the decider's**: the agent tools the team uses, several allowed. It is
asked by `nstack init` and in the adoption interview, kept with the project's other answers and
changed the same way, by a pull request a human approves.

**3. Absent means not asserted.** A project that has not answered keeps today's files: no
adapter, and skills in both folders. An update changes nothing for it.

**4. An adapter only where a declared tool does not read `AGENTS.md` by default**, generated,
with nothing in it but the way to it: for Gemini CLI, the project's setting that names `AGENTS.md`
and `GEMINI.md`; for Aider, its configuration that reads `AGENTS.md`. Claude Code reads it natively
from the version the tooling profile requires, and gets no file: a root `CLAUDE.md` would stop it
loading a module's `AGENTS.md` by itself. A team's own lines in an adapter are kept by an update,
as for every file the project owns.

**4b. The list is open.** A tool the engine does not know is accepted: it gets no adapter, its
skills go to `.agents/skills/`, and `nstack doctor` says no adapter is known for it.

**5. Skills follow the answer**: `.claude/skills/` only when Claude Code is declared,
`.agents/skills/` for any other declared tool; both while the answer is absent.

**6. `nstack doctor` checks the way in**: for each declared tool, its adapter is there and still
leads to `AGENTS.md`. For Claude Code, a `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` that
does not import `@AGENTS.md` hides the kernel: it is named, with its fix.

**7. The tooling profile names the minimum version** of a declared tool that reads `AGENTS.md`
natively: for Claude Code, v2.1.281, the first that reads it on every platform.

**8. A module's `AGENTS.md` is still reached** by a tool that does not load nested files: the
kernel already sends the agent to the module's `MANIFEST.yaml` and `AGENTS.md` (§4).

The kernel's length (250 lines; Claude Code's documentation targets under 200 per `CLAUDE.md`
file) is a separate item: adherence, not loading.

## Expected behaviour

- `nstack init` asks which agent tools the team uses; answering Claude Code and Codex gives no
  adapter and skills in both folders.
- A team adding Gemini CLI later runs `nstack config agents …` in a pull request; its setting
  file appears. Its skills are already in `.agents/skills/`.
- A person who runs Claude Code's `/init` in the project, writing a `CLAUDE.md` without the
  import, is told by `nstack doctor`, with the one line to add.

## Success criterion

We will consider this was the right call if, before **2027-01-31**, on a rehearsal project
answering Claude Code, Codex and Gemini CLI: a fresh session of each tool, asked to name the five
laws and the playbook it loads for a security change, answers from the kernel, and after editing
a file in a module names a rule from that module's `AGENTS.md`; and `nstack doctor` names a
`CLAUDE.md` written without the import.

How it is observed: one session per tool on the rehearsal project, its answers in the test sheet.

If the criterion is not met: the adapters are removed, the answer stays as information, and the
handbook says which tools read `AGENTS.md`.

## Removal condition

An adapter is removed when its tool reads `AGENTS.md` by default in every version the tooling
profile supports. The answer is removed if no adapter remains and skills share one folder.

## Impacts

- **Projects**: nothing until they answer. Answering adds at most two small files, and may remove
  a skills folder no declared tool reads.
- **The engine and the skeleton**: one answer, two adapters, a doctor check, a skills filter, a
  line of the tooling profile. The how belongs to an ADR.
