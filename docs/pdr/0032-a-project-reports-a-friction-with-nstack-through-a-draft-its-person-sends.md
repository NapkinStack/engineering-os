# PDR-0032 — A project reports a friction with nstack through a draft its person sends

- **Status**: Proposed (2026-12-11), from #723: the decider's direction on the issue, the prior-art
  study posted there, and the decider's answer of 2026-12-11 on the channel — a draft with a link,
  and an opt-in send without a question, "coexisting"; the reading of that answer below waits on
  their word
- **Date**: 2026-12-11
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: a new command `nstack feedback` (draft, check, list, send), a setting
  `upstream_feedback`, the kernel's *Commands* line, `INSTALL.md` *When the framework is wrong*

> The PDR describes **what the product must do and why**, never its implementation.
> The how belongs to an ADR.

---

## User problem

Projects built on nstack report their frictions upstream — kitokey for months, briefed since
2026-12-11 — under a protocol written nowhere in the framework: one issue per friction, who is
blocked, evidence with versions, what happens if nothing is done, a proposal labelled as such. Each
agent improvises the format, the versions, the duplicate search and the leak check; a project the
maintainers do not pilot has no way to report at all. On 2026-11-14 kitokey's notes found five of
ten frictions already solved upstream, and a real address was caught by hand before posting.

## Goal

An agent that meets a friction with nstack itself turns it into a report the maintainers can
weigh, in one command, with nothing private in it; its person sends it in one gesture, under their
own identity, having seen it.

## Out of scope

- Telemetry: nothing is sent that a person did not see; no usage data, no automatic crash report.
- A project's own bugs: the command is for nstack's method, commands and texts.
- Sending from an agent's session: its forge identity is its App, which never writes upstream
  (ADR-0004), and holds no credential of its person.

## Prior art

Posted on #723 (2026-12-11), each with its source: Claude Code's `/bug` (the person chooses how
much session history to include and confirms on a consent screen before anything is sent; the
report goes to its maintainers, not to a public tracker); Homebrew's troubleshooting guide (a
report includes the command, the complete error, `brew config` and `brew doctor` output);
`npm bugs` (opens the package's tracker in the browser); GitHub's pre-filled issue links (`title`,
`body`, `labels`, `template` and issue-form field ids as query parameters; `414 URI Too Long` past
the server's limit); telemetry policies (Homebrew, Next.js, VS Code): what is sent is listed, and
can be turned off.
Common ground: the environment is gathered by the tool, the person sees the whole before it
leaves. No tool found sends a report without a person's gesture
from a session that holds no credential of theirs.

## Options considered

| Option | Verdict |
|---|---|
| A draft and a pre-filled link, the person submits | Taken: the person sees the form as it will be filed |
| The person's GitHub CLI sends, after showing the draft | Taken, where the person has it |
| An agent sends with no gesture, once the project opts in | Not possible without its person's credential in the agent's reach (ADR-0004): read as a send that does not ask, below |
| A relay service holding a NapkinStack credential | Rejected: infrastructure to run, a credential to guard, for a gesture of seconds |
| The protocol as text only | Rejected: the improvisation the issue reports |

## Decision

1. **`nstack feedback draft`** — by an agent or a person: the reporter writes the upstream Request
   form's three sections and, optionally, a proposal; the command adds the engine's and the
   project's versions and `doctor`'s findings (the home folder and the project said generically),
   lists the upstream issues that may already say it, and refuses an address, a home path, a secret
   or the project's and workstation's names. The draft stays on the workstation: an agent's in its
   own folder, a person's in an outbox; never in a repository.
2. **`nstack feedback send`** — a person's gesture, in their own terminal: refused in an agent's
   session (`!` there runs as the agent, #724), and wherever there is no terminal, in every mode —
   an agent working in its person's own session runs commands without one, with the person's gh;
   a guard against a slip, not a wall, as for `nstack settings --apply`. Each draft of this project
   is shown, checked again, then sent under the person's identity: their GitHub CLI (the draft then
   kept as sent), else the form pre-filled in their browser, which they submit — the draft stays
   listed until they delete it; past the link's limit, the title alone and the draft's path.
3. **The decider's reading of "coexisting"** — the project's `upstream_feedback` setting: `ask`
   (default) asks before each draft; `auto` sends every draft of the project without asking, the
   person's single gesture being the command, at a terminal; `off` drafts and sends nothing.
4. **The protocol in the method**: the kernel's *Commands* line names the command for a friction
   with nstack itself; `INSTALL.md` says the path and what the maintainers do — a verdict on the
   issue (taken, reframed, declined), closed when a version publishes the fix, confirmed by the
   project on that version.

## Success criterion

By **2027-01-31**, kitokey and briefed file their next frictions through `nstack feedback`, with no
report leaking a project's name and none a duplicate the search listed.

## Removal condition

If projects keep filing by hand because the command costs more than it saves, it goes, and the
protocol stays as text.

## Risks and mitigations

- **A leak the patterns miss** (a client's product name in prose, a path outside a home folder):
  the person sees the whole draft before it leaves; `gitleaks` reads it on standard input where
  installed, and the title is checked before the search sends it to the forge.
- **An agent sending as its person** where it runs unwrapped, with their gh: no terminal, no send;
  an agent that fakes one already holds the person's credential, which no command of the framework
  can withdraw.
- **Duplicates**: the search is by the title's words; a comment on the listed issue is suggested.
- **A shared workstation**: drafts are listed per project, every project's only with `--all`.
