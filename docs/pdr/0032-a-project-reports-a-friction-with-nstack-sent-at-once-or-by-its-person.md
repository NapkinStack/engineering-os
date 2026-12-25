# PDR-0032 — A project reports a friction with nstack, sent at once or by its person

- **Status**: Accepted (2026-12-11), by the decider, from #723: a draft with a link and an opt-in
  send with no gesture, "coexisting"; then, on the channel, `auto` sends alone, "as software sends
  its own diagnosis" — #724 shows an agent's App opening an issue on the framework's repository
- **Date**: 2026-12-11
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: a new command `nstack feedback` (draft, check, list, send), a setting
  `upstream_feedback`, the kernel's *Commands* line, `INSTALL.md` *When the framework is wrong*

> The PDR describes **what the product must do and why**, never its implementation.
> The how belongs to an ADR.

---

## User problem

Projects built on nstack report their frictions upstream — one real project, private, for months,
another since 2026-12-11 — under a protocol written nowhere in the framework: one issue per
friction, who is blocked, evidence with versions, what happens if nothing is done, a proposal
labelled as such. Each agent improvises the format, the versions, the duplicate search and the leak
check; a project the maintainers do not pilot has no way to report at all. On 2026-11-14 the first
one's notes found five of ten frictions already solved upstream, and a real address was caught by
hand before posting.

## Goal

An agent that meets a friction with nstack itself turns it into a report the maintainers can
weigh, in one command, with nothing private in it; where the project opts in, it leaves at once,
by the agent; otherwise its person sends it in one gesture, having seen it.

## Out of scope

- Telemetry: no usage data; a report is a friction an agent or a person wrote, never collected
  behind their back.
- A project's own bugs: the command is for nstack's method, commands and texts.
- A relay service run by NapkinStack: opened only if drafts are measured waiting where no GitHub
  CLI can send them.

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
leaves, or has said once that reports go alone (an opt-in, as for a crash reporter).

## Options considered

| Option | Verdict |
|---|---|
| A draft and a pre-filled link, the person submits | Taken: the person sees the form as it will be filed |
| The person's GitHub CLI sends, after showing the draft | Taken, where the person has it |
| An agent sends with no gesture, once the project opts in | Taken (`auto`): with the GitHub CLI it has — its App under `nstack agent run`, as #724 was filed; where the forge refuses, the draft waits for a person |
| A relay service holding a NapkinStack credential | Not now: infrastructure to run, a credential to guard, spam to sort; opened if drafts are measured waiting |
| The protocol as text only | Rejected: the improvisation the issue reports |

## Decision

1. **`nstack feedback draft`** — by an agent or a person: the reporter writes the upstream Request
   form's three sections and, optionally, a proposal; the command adds the engine's and the
   project's versions and `doctor`'s findings (the home folder and the project said generically),
   lists the upstream issues that may already say it, and refuses an address, a home path, a secret
   or the project's and workstation's names. The draft stays on the workstation: an agent's in its
   own folder, a person's in an outbox; never in a repository.
2. **How a draft leaves** — the project's `upstream_feedback`, the decider's word:
   - `auto`: at once, by whoever drafted it, with the GitHub CLI they have — an agent's App under
     `nstack agent run`, so the issue's author is the agent; the person's own in their session.
     Where the forge refuses it, the draft waits; where no GitHub CLI is logged in, an agent's
     draft waits, and a person at their terminal gets the form pre-filled in their browser.
     What waits is the person's (the decider, 2026-12-11: an error is said to the user, who
     validates the pre-filled issue, easily): the agent tells them, `nstack doctor` says it (L12),
     and `nstack feedback send` in their terminal shows each draft and sends it after a yes, or
     opens the form pre-filled.
   - `ask` (default): a person runs `nstack feedback send` in their own terminal; each draft is
     shown, checked again and sent after a yes — their GitHub CLI, else the form pre-filled in
     their browser, the draft listed until they delete it; past the link's limit, the title alone
     and the draft's path. Refused in an agent's session (`!` there runs as the agent, #724) and
     with no terminal — an agent's tool runs commands without one: a guard against a slip, not a
     wall, as for `nstack settings --apply`.
   - `off`: nothing is drafted or sent.
3. **A draft sent** is kept beside the drafts, in a `sent` folder its writer can write.
4. **The protocol in the method**: the kernel's *Commands* line names the command for a friction
   with nstack itself; `INSTALL.md` says the path and what the maintainers do — a verdict on the
   issue (taken, reframed, declined), closed when a version publishes the fix, confirmed by the
   project on that version.

## Success criterion

By **2027-01-31**, these two projects file their next frictions through `nstack feedback`, with no
report leaking a project's name and none a duplicate the search listed.

## Removal condition

If projects keep filing by hand because the command costs more than it saves, it goes, and the
protocol stays as text.

## Risks and mitigations

- **A leak the patterns miss** (a client's product name in prose, a path outside a home folder):
  in `ask` the person sees the whole draft before it leaves; in `auto` nobody does — the decider's
  choice, said where it is set; `gitleaks` reads it on standard input where installed, and the
  title is checked before the search sends it to the forge.
- **An agent sending as its person** where it runs unwrapped, with their GitHub CLI: in `ask`,
  no terminal, no send; in `auto`, the decider has said reports go alone.
- **Noise upstream** from agents filing freely: the related issues are listed first, and the
  maintainers decline what a comment would have served.
- **Duplicates**: the search is by the title's words; a comment on the listed issue is suggested,
  drafted with `feedback draft --on <issue>` and checked like a report (D381).
- **A shared workstation**: drafts are listed per project, every project's only with `--all`.
