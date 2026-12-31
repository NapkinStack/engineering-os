# Playbook — Pause and resume

> **Trigger.** Load this playbook when you are touching: a work boundary — a pull request merged
> or handed over, a wait on a person —, stopping, restarting, handing work over, or resuming a
> session.
>
> **This project's own rules** on the subject, when it has any: `docs/project/rules/pause-and-resume.md`
> — read them with this playbook. They add to it or tighten it.

---

## The rule: the repository holds the state, a note points into it

```mermaid
flowchart LR
    S["Stop<br/>work pushed, tree clean"] --> N["Note<br/>.nstack/local/resume.md"]
    N -. restart .-> R["Resume<br/>read the note, renew holds"]
    R --> P["nstack plan, once"] --> C["check the session<br/>its settings, its holds"] --> G["the noted gesture"]
    classDef state fill:#1f2937,color:#fff
    class S,R state
```

*Legend: solid arrows are what you do in order; the dotted one is the session ending.*

A session ends without warning: a restart, a full context, a person's evening. What it knew must
already be where the next one reads it — commits, pull requests, holds — and the next one must
not have to re-read the history to find it. A note of a few lines says where to look; it never
replaces what it points to.

Your tool's own memory, a chat summary or a transcript are extras: useful to you, invisible to
another tool and to another person. The source is the repository and the forge.

---

## When to restart

A long session costs more and reads worse: every turn resends its whole context, and a model
recalls less of a full context than of a short one. Restart it — stop, then resume in a **new**
session from the note — at a quiet point (nothing running, the last work pushed).

**The budget is a signal, not an order.** The project's rules set it as a fraction of the tool's
context window (`docs/project/rules/pause-and-resume.md`); with none written, the boundaries below
alone decide. Past it, the session restarts at the **next work boundary**, never in the middle of a
task:

- a pull request merged, or handed to its verifier;
- a deliverable done — in a lot, the whole lot —, or the next work being another deliverable or lot
  than the one the context is full of;
- **before a wait longer than the prompt cache lives** — a review, a run, the decider's answer:
  past the cache's life the whole context is paid again at the next turn, so a large context
  that waits costs most, and the restart loses nothing the wait would not;
- **once an update of NapkinStack is merged**, budget or not: an open session keeps the kernel and
  the playbooks it read before it;
- or when the person asks.

**Tell your person.** A session cannot restart itself: the person, or a coordinator, opens the
next one (a verifier's or a reviewer's: `coordination.md`, *Name the verifier*). At a
boundary past the budget, or at any boundary when none is written, say it in one sentence — the
boundary reached, what a restart buys (less paid per turn, a sharper reading), and the gesture: you write the note and stop, they open a new session and say "resume from the note". If they go on, go on: it is their
call. With no budget written, propose its line for `docs/project/rules/pause-and-resume.md` once
in the session, with what the tool's window is; the decider's word writes it, "none" included.
Your tool may show how full its context is (a status line, `/status`, `/context`); a reminder
that reads it is an agent-side tool, added by a tooling review against a measured cost
(`tooling-review.md`), never one that stops a session.

A session cut on a token count alone, mid-task, loses what it had
excluded: its successor tries the same lead again. Near the tool's own limit, with no boundary
in sight, write the note **first** — its *Hypotheses* line included —, then stop.

Never by resuming the old conversation (`--continue`, `--resume`): that brings its context
back. Your tool's compaction is a safety net, not a restart: it keeps a summary you did not write.
It is the only hard ceiling — nstack sets no other.

## Stop

Before you stop, or when you are told the session will end:

1. **Nothing only in the working tree.** Commit what is in progress, on its work branch, and push
   it: the pushed branch shows it, and on GitHub the claim's draft pull request too when the work
   is on its first branch. A commit or a push a hook refuses: fix its cause; what you cannot fix
   before stopping stays as it is, and the note names it with the refusal — never `--no-verify`.
   With no remote, the commit is all there is: say in the note, and to your person, that the work is
   on this machine alone.
2. **Nothing running.** No background job, watcher or server left for the next session to find.
3. **Nothing left over.** Scratch clones, worktrees and local branches of your own that hold no
   work are removed; a worktree that holds work is pushed first. Never the start branch your
   claim made: `nstack deliver` removes a deliverable's, `nstack unclaim` an issue's.
4. **Holds stay.** A deliverable you will resume stays held (`nstack plan` shows it). Past
   `hold_days` without work, anyone may take it over: give back with `nstack unclaim` what you
   will not resume by then.
5. **Write the note.**

## The note

`.nstack/local/resume.md` — one per clone, never committed (`.nstack/local/` is ignored).
Fifteen lines at most; over that, it repeats what the repository already says. Rewrite it
whole at each stop: it states the present, not a journal.

```markdown
# Resume — 2026-11-24 18:40, session <id>, for <person>
- Merged since the last note: D30 (#41)
- Open: D31, pull request #44 — next: answer the verifier's finding on the empty state; mine
- Open: D32, branch d32-export, pushed, no pull request yet — next: the test sheet; mine
- Owed by others: the decider's approval of #42; the verifier's run of #44
- Not pushed: (nothing) — or the commit, the files, and the hook's refusal
- Hypotheses: (none open) — or what is being tested, and the leads already excluded, with why
- Next id: D33
- Relaunch: nstack agent run <agent> -- <tool>
```

Handing over to another session or person: give them the note's text with the hand-over, and
give the hold back (`nstack unclaim`) for them to claim. Never hand over a clone.

## Resume

1. **Read the note, and only the note.** Not the history, not the transcripts. No note: `git
   status`, `git log` of your branches and `nstack plan` say the same, more slowly.
2. **Renew your holds** under this new session. In `nstack agent run`:
   `nstack claim <id> --person <person> --session <this session>` renews a hold your own agent
   held. Outside it, a new session of yours takes its hold over, on your person's word:
   `nstack claim <id> --take-over --person <person> --session <this session>`
   (`.nstack/handbook/project.md`, *Who holds a deliverable*).
3. **`nstack plan`, once**: what changed while you were away — merges, holds, what turned stale.
   Where it disagrees with the note, the repository is right; the note was the past.
4. **Check the session before the first gesture.** Where `NSTACK_AGENT` is set, `nstack agent status` says who it runs as (unset, you run as your person: skip it);
   your tool's own status command says the model and effort it runs with —
   and they are the ones the person set — for an agent, in its own settings file
   (`.nstack/handbook/INSTALL.md`) or in its start command; `nstack plan` shows your holds under this session.
   A difference is said to the person before any work: a session on other settings than
   intended is found here, not on the bill.
5. **Continue at the noted gesture.** A gesture owed by someone else is not yours to redo.
