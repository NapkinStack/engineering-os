# The project's own folder — `docs/project/`

It holds what the framework cannot know about this project: who it is for, when it is finished,
and what is being delivered now. What an agent session reads of it, and in which order, is
`AGENTS.md` §4.

| File | Holds | Written by | Accepted by |
|---|---|---|---|
| `discovery.md` | An idea tested: evidence, value hypothesis, challenge, decision | The framer, then the challenger (`.nstack/playbooks/discovery.md`) | The decider |
| `adoption.md` | An existing project taken over: its study with evidence, the interview, the module cut, the equivalence of the import | The pilot, a challenger from criticality high (`.nstack/playbooks/adoption.md`) | The decider |
| `charter.md` | Users, problem, constraints, risks, success criteria, out of scope | The framer (`.nstack/playbooks/framing.md`) | The decider |
| `cycles/NN-<slug>.md` | One goal, a finite list of deliverables, an appetite, an end date, the closure | The framer | The decider |
| `rules/<subject>.md`, `rules/always.md` | The project's own rules, read with the playbook of the same name; absent until the project has one | Whoever meets the constraint, the decision or the incident | The foundation team |
| `.nstack/forms/` — `discovery.md`, `adoption.md`, `charter.md`, `cycle.md`, `rules.md` | The forms these files are copied from; they are the framework's and live in its folder | — | — |

```mermaid
flowchart LR
    P["proposed"]:::draft -->|"the decider accepts"| A["accepted<br/>running from start"]:::run
    A -->|"every deliverable delivered or accepted"| C["closed<br/>completed"]:::ok
    A -->|"end date reached"| B{"Circuit breaker<br/>the decider chooses"}:::stop
    B -->|"ship what is delivered or accepted"| S["closed<br/>shipped"]:::ok
    B -->|"new cycle"| R["stopped<br/>reframed"]:::stop
    B -->|"stop the project"| X["stopped<br/>stopped"]:::stop

    classDef draft fill:#374151,color:#fff
    classDef run fill:#1e3a8a,color:#fff
    classDef ok fill:#065f46,color:#fff
    classDef stop fill:#7c2d12,color:#fff
```

**Legend** — grey: a proposal · blue: the cycle in progress · green: an accepted end ·
red: the circuit breaker and what it can lead to.

## Framed, or unframed

```mermaid
flowchart LR
    U["UNFRAMED<br/>no accepted charter"]:::un -->|"the decider accepts<br/>the charter"| F["FRAMED<br/>cycles bound the work"]:::fr
    U -.-> RU["Every rule applies<br/>except the cycle's"]:::note
    F -.-> RF["Every rule applies"]:::note

    classDef un fill:#374151,color:#fff
    classDef fr fill:#1e3a8a,color:#fff
    classDef note fill:#065f46,color:#fff
```

**Legend** — grey: a project that has framed nothing yet, a stage and not a fault · blue:
a project whose charter is accepted · green: what judges a change in each.

The stage is read from this folder, never declared, and every run that judges names it. An
unframed project is held to its boundaries, its contracts, the scope of its pull requests,
the test sheet and the hooks; only the rules that bound work inside a cycle — K1 to K3 and K5 — are silent,
since there is no cycle. **Framing is worth its price when there is something to bound** —
several people, a deadline, a decider who is not the one typing. It is one-way: once the
charter is accepted, a project between two cycles is framed, and is told which cycle is
missing.

## What CI checks

| Check | When | Rules |
|---|---|---|
| The plan, a fitness function | Every push | Formats; one accepted cycle at a time, under an accepted charter; `end` = `start` + the appetite; acceptance criteria once a deliverable is ready; closures recorded; a discovery decided with its decider and date, a charter accepted over a discovery only after its go. A charter, a cycle or a deliverable still holding the template's words — a `<placeholder>`, or an opening TODO — is refused; code in backticks, such as `` `<select>` ``, is code, never the template's words. A decision record due at a closure and not yet read is warned of, never refused (C10) |
| The pull request check | Every pull request changing a module beyond its description — manifest, `AGENTS.md`, `README.md`, `docs/`, unless the manifest moves its criticality or its user-visible surface; not a framework update, nor a dependency bot's (`05-workflow.md` §7) — **once the charter is accepted** | An accepted cycle; not past its end date; a ready or in-progress deliverable named — each of a lot's, one `Deliverable:` line each, at most `lot_size` of one module, one of no module on its own —, in the title too, as the squash leaves it: `D<n> — …` or `… (D<n>)`, a lot `… (D<n>, D<m>)`, naming none without its `Deliverable:` line, and on GitHub the one commit's subject of a single-commit pull request —, and, when someone holds it, delivered by its holder — or the `out-of-cycle` label with its justification. An accepted charter changed with no decision record is warned of (C9); on any pull request, a cycle it leaves `proposed` with no `accepted_on`, which its approval does not accept (C11). A pull request that accepts a cycle is refused unless its `lots:` are written and hold together, and a later one that breaks them too (C13, `.nstack/playbooks/framing.md` §2); a cycle accepted before without them is not judged |

## A cycle's progress

`nstack plan` opens with what needs a person — `Needs you (n):`, one line each: a charter or a cycle waiting for
the decider's word — a next cycle accepted while one runs (`accepted_on`) waits for its closure, not for them —, a cycle at its end or with nothing left to deliver, and each open row of the cycle's *What needs a
person*. A row closes when its deliverables are accepted, deferred or dropped. A delivery record closes it only when
the row names nothing but ids and its gesture cites what the record cites; a row saying more (`D66, trial`) waits for
the person: a delivery proves a merge, never a person's answer. *Nothing needs you* is said only when certain; a
cycle with no such section, or checks that fail, gives `Needs you: cannot say`. It reads the repository: a pull request waiting for a human approver is not in it yet.
When this clone holds a resume note, the next line says so, with its date (`.nstack/playbooks/pause-and-resume.md`).
A decision whose criterion is due stays a warning below: an agent reads it, and only a missed one comes to a person.

Read, never kept: `nstack plan` computes the progress from the accepted cycle's front matter and says it in
one line, then who holds each deliverable.

```
Cycle 03-the-window: 10 of 14 accepted · 2 in progress · 2 ready · day 5 of 21, 17 left (ends 2026-11-07)
Holds in 03-the-window: 3 held, of which 0 stale (from origin; stale after 7 days without work):
```

Nobody writes progress down during a cycle. Once a deliverable's work is merged and each criterion holds,
the agent records it, with no pull request and nothing under `docs/`, and the plan computes `delivered`:

```bash
nstack deliver D30 --held '#412' --session alice-d30                   # every criterion held by that pull request
nstack deliver D30 --held '1=#412' --held '2=#415' --session alice-d30   # criterion by criterion; an acceptance issue the cycle names counts
nstack deliver D30 --held '1=#412' --held '1=#413' --held '2=#415' --session alice-d30   # a criterion held by two: each kept
nstack deliver D30 --merged 9c66ca9e --held '#412' --session alice-d30   # a merge whose message names D30 in no way deliver reads
```

Once recorded, its last line says the work boundary and the playbook that says when to restart (`.nstack/playbooks/pause-and-resume.md`), then
`nstack plan`; while the deliverable's lot is not whole, it names what is left to record or to deliver instead.

A merge counts when its message names the deliverable as `deliver` reads it: its subject opening `D<n> —`, `D<n>:`, `D<n> (1/2) —`
or `D<n> export:`, ending `(D<n>)`, or a `Deliverable: D<n>` line in its body. A squash keeps the pull request's title, not always
its description — which is why K3 checks the title before the merge. A merge already on the default branch whose message
names it otherwise is named with `--merged <commit>`, once per merge: it must be on the default branch's main line since the
cycle started, not reverted, and name this deliverable or no other — a lot's merge names each of its deliverables — given as a commit id, never a branch, a tag, or a revert itself; a merge another deliverable's record already names is taken only when the cycle names its pull request for this one; the record keeps it with its pull request, and a revert of it takes the record down. `--write-states` takes none. A pull request reverting a delivered one keeps GitHub's `Revert "…"` title: K3 does not ask it to name the deliverable.
Refused, `deliver` lists the cycle's merges that mention the deliverable in other words.

It is refused with no merge of the deliverable on the default branch since the cycle started — when it was made `accepted` on the default branch on its start day, since that commit, so that a cycle framed the day the one before closed leaves that morning's merges to it —, with a criterion
unanswered, or with an answer that is no merge of it, nor named for it by the cycle — its acceptance issue, or another
deliverable's merge that holds one of its criteria too, named in its section, beside its state, or on a table's row with its id. Carried from
an earlier cycle, its merges there, only what the cycle names for it answers. A session on the hold, its person or the decider records it, a stale hold
being taken over first. A delivered deliverable is not held, never goes stale, cannot be taken, and its issue
closes; its recorder or the decider withdraws a record found wrong with `nstack unclaim`, and once a merge it names or every merge is seen reverted it reads as back in work; a revert that names nothing it undoes is not seen.
The rule sees that a merge exists, never that a criterion is really met: the closure's reading is what
catches a false record. Below the holds, `nstack plan` names what is merged and not recorded, read from commit
titles, no approval checked, and each deliverable still open past ten merges: every pull request may be within the
budget while one deliverable takes the whole cycle. That is said, never refused; the decider splits it, or drops something else. At the closure, `nstack deliver --write-states` writes each recorded deliverable as `accepted` in the cycle file,
for the closure's one pull request: its approval is the acceptance (`.nstack/playbooks/framing.md` §5).

*Accepted* counts what the decider accepted; a `dropped` deliverable counts in nothing. From its
end date — the first day the cycle is over — the line says the circuit breaker fell and the
decider chooses, and the pull request check refuses delivery work (K2). The project's own
success — the charter's criteria — is recorded at a cycle's closure, and said with the project
below. An agent reporting
progress gives this line, so that one figure circulates.

### On the forge

On GitHub only — elsewhere `nstack plan` is the display, and an issue a deliverable takes up is closed
by hand. The same plan, where a person already looks: after every merge to the default branch, and once a
day — so that a new holder shows within a day —, the workflow *Plan on the forge* runs `nstack board`. Each cycle the decider accepted,
closed or stopped is a **milestone** — titled by the cycle file's heading, due on its end date,
its description carrying the line above, counts only — and each deliverable an **issue** in it: its acceptance
criteria as a checklist, its module and state, who holds it, the pull requests that name it.
An issue closes as *completed* when the deliverable is delivered or accepted, as *not planned* when it is
dropped, deferred, or left unfinished by a closed cycle. Framed again in a later cycle under its id and its title, it
is shown there: its issue moves to that cycle's milestone and reopens. Any other identifier used twice — accepted
earlier, under another title, in two cycles still running, twice in one cycle — is two deliverables: neither is shown, and the run says so.

Nothing is maintained by hand and nothing on the forge is the plan: an issue or a milestone edited
there is put back at the next run, and the run says it updated it — it cannot tell an edit by
hand from the plan moving: the plan is edited in the cycle files, in a pull request. The display
finds its own objects by a marker in their body, counted only on an issue an App or a person the forge reads as the
repository's owner, a member of its organisation — read access only included — or a collaborator made, as the forge reads it at each run (a run by hand from a person whose membership is private
is not counted: start it from the workflow; an outsider's marked issue counts once its author becomes a member or a collaborator) — anyone may write a marker in an issue of their own. Any other issue, and a milestone a person
made, is never touched — but one a deliverable names as taken up, below —, and a person's milestone already holding a cycle's title is said, not overwritten. What cannot be shown — no token, a refusal, holds unreadable — is said in the
run's summary, never a failed merge. The first run on a project creates an issue per deliverable,
and the repository's watchers get a notification for each.

**An issue filed before the cycle.** A deliverable that takes up an open issue names it in the cycle
file — `issues: ["#40"]` —, so that the subject is counted once. When the cycle is shown, the board
closes that issue as a duplicate (*not planned* where the forge refuses that reason), once, and
comments on it — *Duplicate of* the deliverable's issue, and who holds it out of cycle, if anyone,
told to claim the deliverable. It never closes one tied to a deliverable dropped or deferred, and reopens
the one it closed, saying why, when the deliverable is dropped, deferred or left unfinished by its
cycle — never while another deliverable still planned takes it up: then it stays closed and a
comment hands it over to that deliverable, the usual case of work carried over under a new id. A
person who reopens a taken issue is left alone, whichever deliverable took it, and one they then
close as completed stays closed — closed again as duplicate or not planned, it reads as the board's
close. Taken off the list, or with its deliverable gone from the file, an issue stays closed: reopen
it by hand. Only a person's open issue is taken: a pull request or the display's own issue is said
and left. `nstack board --dry-run`, and the preview of a proposed cycle in its framing pull request,
list every issue the board would close; `nstack plan` shows `takes #40` beside the deliverable. On a
public repository the comment and the closing are public, on a stranger's issue too: the cycle file
names it in a pull request the decider approves.
A pull request whose description says `Closes #40` is harmless: at its merge the taken issue is
already closed, as a duplicate of the deliverable.

### The dashboard: on one page

`nstack dashboard` writes one HTML file and opens it, for the person who decides: what waits for
them, the lots and what each unlocks, the past cycles, who did what, the decisions, the versions. An agent choosing its work reads
`nstack plan` instead.

```mermaid
flowchart LR
    P["nstack plan --json"]:::src --> S["nstack dashboard"]:::eng
    C["Check records"]:::src --> S
    D["docs/adr, docs/pdr"]:::src --> S
    F["GitHub"]:::opt -.-> S
    T["Claude Code's files"]:::opt -.-> S
    S --> H["index.html"]:::out

    classDef src fill:#1e3a5f,color:#fff
    classDef eng fill:#14532d,color:#fff
    classDef opt fill:#4b5563,color:#fff
    classDef out fill:#92400e,color:#fff
```

Legend: blue, what is read; grey, read when it is there; green, the command; brown, what opens.

- **It changes nothing** in the project or on the forge, and shows the moment it was written: run it
  again for a newer one, or keep it open with `--live`. Opening it needs no network.
- **What was not read is said so**, never shown as zero or free. With no forge the page is written all the
  same, and says that pull requests were not read: a deliverable in review may then show as in progress.
- **Work that may have been done twice has a text for your agent.** Under *History*, three rules look
  for it: checks run again and a deliverable in many pull requests, in the open cycle or else the last
  one that ended; changes over the review budget, in the twenty pull requests checked last by then. Each
  one that found something has a *Copy for my agent* button: the text holds what was found, the links,
  the rule and one question, was it waste or justified. A rule can be wrong, so the text asks the agent
  to check and answer, and to change nothing before you do. The button says *Copied* for two seconds;
  where the browser gives no clipboard, the text is selected for you to copy.
- **It moves a little, and never to be waited for**: a lot's letter goes from its card to the panel it
  opens, a tab builds its drawing the first time it is seen. The page is already whole and takes every
  click meanwhile. When you use the keyboard, only the side panel slides; nothing moves when your system
  asks for less motion.
- **The project's decisions have a tab**, read from `docs/adr` and `docs/pdr` at its root: which are in
  force, replaced, abandoned or still proposed, and which check date has passed. A check date is the one
  rule C10 reads, written in bold in the success criterion; it counts as read once a line *Read at …'s
  closure, <date>: met* answers it, as at a closure. The page calls a date passed from the next day on,
  where C10 waits for a closure. A criterion that names a cycle instead says which one, not whether that
  closure has passed: `nstack plan` does. A record with neither says *No check date read*. *Worth a look*
  lists the dates passed with no reading found, the criteria read as missed or superseded, and the
  decisions still marked as proposed: it is what the files say, and a file may be behind. To change what the page says, change the record.
- **The nstack used has a tab**: the version the project records in `.copier-answers.yml`, and the one on
  this machine, which wrote the page. When they differ, it says which is behind and what to do: between two
  cycles, `nstack update` for the project, or the command that installs the project's version on this
  machine. It then shows what each of the six newest versions changed, in the words of the CHANGELOG that
  comes with nstack: no network, and nothing newer than this machine's version. `nstack doctor` is what
  says that a newer one is published.
- **The Guide says how a team works with nstack**, for whoever joins the project: one piece of work
  followed in eight steps, from the idea to the end of its cycle, with who acts, what the decider does and
  the command; then who does what, and one search over the main commands and the words of the page. Each
  command opens on when to use it, in the words of its `--help`. *Play* walks the road by itself and stops
  when you act, scroll it out of sight, leave the tab or ask your system for less motion. Without the script, and on paper, the
  eight steps stand one under the other.
- **It holds people's names**, and titles. It goes to a new folder outside the project, whose path is
  printed; `--out DIR` names another, where it replaces the page already there. Share it as you
  would those names.
- **It shows the tokens used, model by model, when Claude Code's files are on this machine**, at the end of
  *Who did what*, and one line under the cycle on *Overview* leads to them; when none is found, it says
  nothing of them. They are those of the sessions named by the
  commits (`Agent-Session`) of the open cycle and by its holds in progress, or by the commits of the last
  cycle that ended. Only a session named by its Claude Code identifier can be found, and the page says how
  many were. Each is counted whole, whatever else it did. They are looked for in `~/.claude`, or in the
  folder `CLAUDE_CONFIG_DIR` names; of a session, the page takes the models and the counts, never its words.

**`nstack dashboard --live`** keeps the page up to date while agents work: it writes no file, serves
the page to this machine and opens it, until Ctrl-C.

- **It reads only while someone looks**: with every tab hidden or closed, nothing is asked. What is on
  this machine is read every five seconds at most, the plan about once a minute (as `nstack plan`, it
  fetches the remote), the forge about every ninety seconds. All are spaced out when reading takes
  long, as on a large project, and the forge when it refuses.
- **A source that stops answering is said**: the page keeps what it last knew, with the time it was
  read. The button beside that time pauses the updates.
- **Its address holds a random key**, new at each run: another account of this machine cannot find the
  page without it.
- **`--host ADDRESS` opens it to other devices**, to read it from a phone for instance: `--host 0.0.0.0`
  serves it at every address of this machine, and the command prints the one to type. The page then
  travels unencrypted, with no password: whoever has the whole address, or sees the traffic, reads
  names, titles and the tokens shown. It takes an IPv4 address, or a name. Use it on a network you trust; stop it with Ctrl-C.

## The project across its cycles

There is no backlog to measure the project against: framing bounds one cycle at a time, and
what it leaves out waits in that cycle's *Later*. `nstack plan` says the project as it stands,
read from this folder and kept nowhere else — the charter's success criteria, every cycle in one
line, and what the latest cycle left for the next framing:

```
Project: 0 of 3 success criteria met · criterion 1 observed since 2026-10-17 · 3 cycles: 1 accepted, 1 closed, 1 stopped
  01-first-meeting  stopped (reframed) on 2026-10-13 · 1 of 7 accepted · 6 deferred
  02-the-audio      closed (completed) on 2026-10-17 · 9 of 9 accepted
  03-the-window     in progress, ends 2026-11-07 · 18 of 20 accepted · 2 in progress
  Later in 03-the-window, for the next framing: 9 candidates
```

**The project's progress is its charter's success criteria.** A closure records the ones the
decider says it moved, in the cycle's front matter — the charter itself changes only through a
decision:

```yaml
success:
  - criterion: 1          # its number in the charter's list, from 1
    state: observing      # met | observing
    since: 2026-10-17     # observing: the day observation started
```

A criterion's state is its latest record, in the order of the cycles; one never recorded is not
yet met. Numbers follow the charter's list; a criterion still holding the form's words is
listed, never counted. When every criterion is met, the line says the charter's goal is reached,
and the decider says whether the project is finished. A record outside a closure, twice in one,
on a number the charter does not fill, in an unknown state, or observing with no day is refused
(C6).

Each cycle is counted as its own line above counts it. Deliverables are never added up across
cycles: one deferred by a cycle is often framed again in the next, and a total would count it
twice. *Later* is the running cycle's, or between two cycles the last one ended — where the next
framing starts; its candidates are counted when the section is a list, one item each, and prose is
said as prose. A status or an outcome the plan's rules refuse is said as unknown, and a date they refuse is left
out: none is printed raw. The view is `nstack plan`'s alone — `nstack fitness` and CI keep to the cycle in progress.

## Who holds a deliverable

With several contributors, a deliverable is **held** before its first change, so that two of
them never deliver it twice:

```bash
nstack claim D30 --person @alice --session <session>   # held; its first work branch d30-… made, unless one exists
nstack plan                                             # who holds what, since when; what is stale
nstack unclaim D30 --session <session>                 # given back: by its holder's session (its person read from the hold), the decider, anyone once stale; a record: who made it, the decider
nstack claim D30 --take-over --person @alice            # a hold nobody worked on for hold_days, or your own person's other session
nstack claim '#14' --person @alice --session <session>  # an issue no cycle plans — a bug, a flaky test: held the same way, work on issue-14-…
```

The hold works the same on any forge, and on none. On GitHub, with a token, the claim also opens a
draft pull request from its first work branch, where people look; on another forge nothing is shown
there, the claim says so, and `nstack plan` is where the hold is seen.

An issue is held as a deliverable is, in a framed project or not: the forge's assignee says who
works on it and refuses nobody, the hold does. `nstack plan` lists the issues held. Quote `'#14'`
— `#` starts a shell comment — or write `14`. Its work merged, its holder gives it back
(`nstack unclaim '#14'`): an issue's hold does not end with a cycle. The empty branch its claim started
goes with it, here and on the remote, unless a push gave it work; an issue closed on the forge and never
given back keeps its hold and that branch.

Two agents one person runs are two holders: a session renews only a hold it is on, or one its
own agent put there. Another agent's session of that person, or any session outside `nstack
agent run`, is refused like anyone else, and takes the hold with `--take-over` when the person
says so, stale or not; a person with no `--session` renews their own. An agent restarted under a new session is the same holder: in
`nstack agent run`, when its own App's identity committed every event that put a session on the
hold, `nstack claim D30 --person @alice --session <it>` renews it, says so and records the session
it leaves, and `nstack unclaim D30 --person @alice --session <it>` gives it back. Two live sessions
of one agent are therefore one holder. The hold keeps every session put on it, which K5 reads; what
`claim`, `nstack plan`, a take-over, a delivery's record and a refusal say names the latest one,
`session <it> (+N earlier)`, and a renewal from an earlier session makes it the latest again. K5's
failure lists them all: the sessions it accepts. A renewed
hold with no work branch left gets its first one again, unless the deliverable is merged.
What is said of a hold also names its **agent** — `held by @alice, agent shop-dev[bot], session …` —:
the GitHub App account its events were committed as, so that five agents of one person read apart.
A person's own address names no agent, and nothing is said.

**What waits for what.** A deliverable that cannot start before another of its cycle names it in the
cycle file — `after: [D1]`. With a remote, once that line is merged, `nstack plan` shows `after D1` beside each one ready or held until D1 is
accepted or delivered, read from the current cycle and its records, and again if D1's merge is
reverted; one dropped or deferred is shown as such. It refuses no claim: it tells a person or an
agent choosing the next deliverable which ones are really free to start.

`nstack plan --json` gives the same reading as one JSON object, for a team's own status page or
script, so that nothing parses the text. Schema 1 — a field may be added, none renamed or removed
without a new number: `schema`; `stage` (`framed`, `unframed`, `unreadable` or null); `needs_you`
(the lines, each whole where the text cuts a long gesture, or null) and `needs_you_unknown` (why
they cannot be said, or null); `checks` (`passed`, and `said`, the findings' text); `cycle` (`name`,
`progress`, or null); `cycles` (every cycle file, in order: `number`, `name`, `title` — its heading
—, `goal`, `status`, `accepted_on`, `start`, `end`, `ended_on`, `outcome`, `lots`, `lots_problem` and `deliverables`, each
`{id, title, module, state, acceptance, takes, after, delivered}` — the state `nstack plan` counts, `delivered` read
from the records; `acceptance` one entry per criterion, in its order; null where the file says
nothing readable, such as a criterion holding `: ` and written without quotes; `delivered`, `{at, person}`: when the delivery
was recorded and by whom, as they declared it, each null where the record does not say it, read from the hold's branch even once the cycle is closed; null when
the deliverable is neither `accepted` nor `delivered`, or no such record was read; `lots`, each `{id, deliverables, after,
alone}`, `after` holding what the deliverables' own order adds and `alone` null on a lot of several; null
where none is written, and where they do not hold together: `lots_problem` then says why, in one sentence, and is null otherwise); `project` (its
lines); `holds` (null with no accepted cycle, here or on the default branch, else `cycle`, `remote`,
`stale_after_days`, `unread` — why the holds were not read, or null —, `differs` — why this
checkout's cycle is not the default branch's, which the holds follow when it has one, or null —,
`held`, `stale`, `deliverables`, `merged` and `empty_starts` — each a line as the text says it —,
`shallow`); `issues`; `empty_starts`, the same lines with or without an accepted cycle, and
`finished_holds`, how many hold branches belong to closed cycles — both null when the remote cannot be
read. Each of `holds.deliverables` and `issues` is `{id, state, person, agents,
sessions, since, last_worked, said}` — `id` a string for a deliverable (`D3`), a number for an issue
(`40`); `person` null when free —, `state` one of `free`, `held`, `stale`, `ended`, `delivered`,
times in UTC (`2026-12-14T08:00:00Z`); one of `holds.deliverables` also has `takes`, the issue
numbers its `issues:` names (`[40]`, or `[]`), `lot`, the id of its lot, or null, `waits_for`, those of its `after:` neither accepted
nor delivered (`["D1"]`, or `[]`; `[]` once it is itself `delivered` or `ended`), and `merges`, its merges since the cycle started,
reverted ones left out, each `{commit, pull_request}` — the number the commit's title gives, or null
—, null when they cannot be read (a shallow clone, a cycle with no start, no remote and no branch
`main`). The exit is the plan's checks', as without `--json`.

An empty branch its claim started for another title of the same id — an earlier cycle's `D30` —
is never this deliverable's work: the claim makes its own beside it. Nor is a `d30-…` branch titled
otherwise whose every copy, here and on the remote, holds only work from before the day the cycle
before closed: the claim goes on with this deliverable's own branch, or makes one beside it, names the earlier one with the way back — work on it
instead, `git switch` to it, when it is this deliverable carried over — and the literal command to
archive it under `archive/`; it is never taken, never deleted, and its pull request hears nothing of
the hold. The branch checked out is never set aside. An earlier branch merged by a merge commit holds
no work of its own and is still taken, as is a branch with no commit of its own.

When a deliverable's work went on other branches, the empty branch its claim started — one empty
commit — is the framework's own: `nstack deliver` removes it with the delivery, here and on the
remote, unless a push since gave it work. `nstack plan` names those left — the default branch
records the deliverable's delivery on its main line (its `Deliverable:` line, or a subject opening `D<n> —`, `D<n>:` or `D<n> <scope>:` or
ending `(D<n>)` or a lot's `(D<n>, D<m>)`, a part letter or a marked part allowed after the id, as `nstack deliver` counts them — `.nstack/playbooks/framing.md` §4), it is no longer `ready` or `in-progress`, or it belongs to another cycle —, and those of issues given back, whether or not a cycle is in progress;
`nstack plan --prune` removes them all, the decider's one command for what no delivery meets.

The hold is a branch of the shared remote, `nstack/hold/<cycle>/D30`, whose commits are its
events; the remote takes the first of two claims and refuses the second. The cycle a claim reads
is the one on that remote's default branch, whatever this checkout holds. `nstack plan` lists the
holds, and `--prune` the empty branches, by that same cycle, and a NOTE says when this checkout's is
another; the cycle and its progress, `needs_you` and `cycles` stay the checkout's. `nstack deliver`
reads the default branch's cycle too, its criteria and the issues it names included: an acceptance issue
counts once the line naming it is merged there. `nstack unclaim` reads it too, save that a cycle
this checkout has closed has ended its holds. A remote that is
somebody's clone — a `git clone --shared` of a working clone — is refused: a hold pushed there is
nobody else's. A local hub, bare or a working tree cloned from nowhere, stays a shared remote. A hold's last work is
its newest event or commit on a branch `d30-…`; with none for `hold_days` (an answer of the
project, 7 by default) it is **stale**, and anyone may take it over — recorded, with whom it was
taken from; the previous work is kept. The pull request check refuses delivery work for a
deliverable someone else holds (K5): its commits name none of the hold's sessions, and no
author, committer or opener is its person; nobody holds it, it asks nothing. A holder working
from a new session takes it first, on the person's word — `nstack claim D30 --take-over --person @alice --session <it>` —,
or, an agent restarted under its own identity, renews it with `nstack claim D30 --person @alice --session <it>`. The
previous session's work goes on with the new one: its commits — a merge of the default branch into
the former branch is enough — name the new session, and K5 reads it there. A hold says who is
accountable; it proves nobody's identity.

**A hold lasts its cycle.** Once the cycle is closed or stopped, nothing it guarded can be delivered, and
a deliverable framed again is held afresh, on a branch of the new cycle. `nstack unclaim` says such a
hold ended rather than refusing it. Its branch is never deleted (G20, where the forge can refuse it): it is the
hold's record, and the cycle in its name tells a finished hold from a live one. On a long project they are
most of the remote's branches: `nstack plan` says how many, and there is nothing to clean.

The charter changes only through a PDR (`.nstack/handbook/06-decisions.md` §4). A cycle is never
extended: past its end date, delivery work stops until the decider records a decision.
