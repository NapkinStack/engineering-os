# Playbook — Tests

> **Trigger.** Load this playbook when you are touching: a non-trivial test strategy, a
> flaky test.
>
> For an ordinary task the kernel rule is enough: **write the oracle, watch it fail,
> implement**.
>
> **This project's own rules** on the subject, when it has any: `docs/project/rules/tests.md`
> — read them with this playbook. They add to it or tighten it.

| You have | Read |
|---|---|
| A test level to choose | §1, its diagram |
| End-to-end logs to declare, a run that shares the machine, a heavy check to lock | §1, from *What the run said* |
| A criterion you cannot make executable | §2 |
| What to test first, and the edge cases | §3 and §4 |
| A flaky test | §5 |
| A double to write | §6 |

---

## 1. Choosing the test level

```mermaid
flowchart TD
    A["Behaviour to verify"] --> B{"Is it a pure<br/>business rule?"}
    B -->|Yes| U["UNIT TEST<br/>fast, numerous, edge cases"]
    B -->|No| C{"Does it cross a<br/>module boundary?"}

    C -->|Yes| CT["CONTRACT TEST<br/>on both sides,<br/>each in its own module"]
    C -->|No| D{"Does it depend on<br/>real infrastructure?"}

    D -->|Yes| I["INTEGRATION TEST<br/>targeted, minimal scope"]
    D -->|No| E{"Is it a critical<br/>user journey?"}

    E -->|Yes| E2["E2E — only when<br/>genuinely critical"]
    E -->|No| U

    style U fill:#065f46,color:#fff
    style CT fill:#065f46,color:#fff
    style E2 fill:#7c2d12,color:#fff
```

**Legend** — green: the levels to prefer · red: the level to use sparingly.

Preference rule: **the lowest level that actually verifies the behaviour**. An E2E test
that could have been a unit test costs more, breaks more often, and says less of
the cause.

A scenario replayable end to end belongs in the module's `e2e` command, and its evidence in
`.evidence/`: CI keeps it for the test sheet (`.nstack/handbook/05-workflow.md` §7) — where checks are
attested, the verifier's evidence branch (`verification.md`, *Evidence*).

**What the run said.** `nstack e2e` gives the run a folder of its own, `$NSTACK_EVIDENCE`
(`<module>/.evidence/e2e/`), keeps there the command's output — a traceback included — and then
reads the log files the run wrote there:

- **Write there** the module's logs (`.log`, `.jsonl`) and screenshots; data that are not logs —
  recordings, events — elsewhere. A page's uncaught errors and console errors reach a log there:
  logged by the page itself through the application, or collected by a script the scenario
  injects (`window.onerror`, `unhandledrejection`) — some drivers expose no console.
- **The audit** reads each line's level — JSON keys, `level=`, a level word leading the line, or
  the module's `evidence.levels` expression. A warning or an error the module did not declare is
  quoted with `file:line` and the declaration that would accept it: an error fails the run, a
  warning fails from criticality `high` and is reported below. The first NapkinStack version that
  brings the audit only reports; the project's next minor version judges.
- **Declare** what the scenarios provoke on purpose, in the manifest — a pattern, its level, the
  scenario that provokes it (M12). The manifest is the one place the audit reads: a warning or
  an error a scenario provokes is declared there, even when the scenario asserts it too. A module
  that declares lines and whose run wrote no log into `$NSTACK_EVIDENCE` fails when judged — they
  were checked against nothing.
- **Not run here.** A run that cannot run on this machine — no desktop, no sound server — says
  why on its output and exits 77, the code Automake and Meson read as a skipped test: the run is
  recorded *not run here*, what it logged is shown and nothing judged, and it passes. Exit 0 means
  it ran; 77 for any other reason — some tools use it for a refused permission — reads as *not
  run*, so a run that fails exits with another code. Where checks are attested, a run too long for
  the workstation can be left to the forge this way, on conditions that keep it a gate:
  `.nstack/handbook/07-governance.md` §7, *One long run left to the forge*.

- **One run at a time, unless sealed.** What an end-to-end run drives — a sound server, a
  display, a port — is the machine's, so `nstack e2e` runs one at a time on a machine, and a run
  that waits says for whom, every minute. A module whose run shares nothing with another run
  declares `evidence.sealed: true`: its run neither waits nor holds the machine. Declare it only
  when each of these is true — two runs that share one of them see each other's state, and fail
  for no reason of their own:

  | Not shared | How to check |
  |---|---|
  | Session and devices: display, sound server, session bus | its run starts them, headless, and passes their address to what it drives (`DISPLAY`, `PULSE_SERVER`, `DBUS_SESSION_BUS_ADDRESS` from `dbus-run-session`) |
  | Ports | each server binds port 0 itself and reports the port it got; never a fixed number, nor one picked and released before the server binds it |
  | Files: build output, temporary files, sockets, state, configuration | everything it writes goes under a folder of its own run — the build tool's output folder set per run (`CARGO_TARGET_DIR`, not `build-dir`), `TMPDIR`, `HOME` and `XDG_*_HOME` pointed there —, never a fixed path |
  | Processes | its teardown stops what it started — a process group it created (`setsid`, `start_new_session`), or the PIDs it recorded for a daemon that detaches — never by name or executable path |
  | Per-user kernel limits: file watchers (inotify instances and watches), process count | its run closes what it opens, and as many runs as the machine takes at once stay under the user's limits (`fs.inotify.max_user_instances`, `fs.inotify.max_user_watches`, `ulimit -u`, which counts threads too); a limit run out fails at once, naming it — no folder of its own run isolates these |
  | Timings, whatever the load | it passes with the machine busy; a run that waits for a quiet machine is the opposite of sealed |

  The lock keeps unsealed runs apart, not sealed ones: a run that needs a quiet machine cannot get
  one from the lock while sealed runs go beside it.

```yaml
evidence:
  provoked:
    - pattern: "key refused"
      level: warning
      scenario: S3
  sealed: true   # every row of the table above holds: runs beside any other
```

**Heavy checks beyond `nstack e2e`: one rule, a named lock, the project's command.** Several
agents on one machine also run builds, browser-driven tests, whole test suites, a full
`nstack attest`. Two of them that hold what the machine has once — memory, a display, a browser
driver's sessions, the user's file watchers — fail for no reason of their own: an out-of-memory
kill, a lost session, file watchers run out. Once two such checks run at once have failed on this
machine for one of those reasons, each runs under a **named machine lock**, one name per
resource — never by precaution: a machine with room for both would queue for nothing, and how
much one run does in parallel is its test tool's (its workers, sized to the machine), not the
lock's. `nstack e2e` keeps its own rule above. A check that shares nothing stays free, as a
sealed run does. The lock is the project's: the command its manifest declares (`commands.test`,
`commands.check`…) takes it with the machine's own tool — `flock` on Linux, a service manager's
limit, a CI runner's resource group —; nstack ships none and checks none. A full `nstack attest`
is kept apart by the module commands it runs, each under its own lock. The command that takes
the lock:

- **waits, and says for whom** — a second check queues behind the first, never dropped;
- **lets go when it ends, killed too** — a lock held by an open file, as `flock` takes it, is
  released by the system with the process that holds it: the wrapper alone, never the command,
  for a daemon the command starts — a session bus, a sound or display server — inherits its open
  files and would hold the lock long after it; stopped (TERM, HUP), the wrapper stops its command
  first, and lets go once it has ended; a KILL reaches the wrapper alone and its command runs on
  out of the lock, so kill the process group;
- **never waits for itself** — a locked command that runs another under the same name finds it
  already held (a variable it sets) and runs without it: re-entering its own lock is a deadlock.

```sh
#!/usr/bin/env bash
# scripts/locked.sh <name> <command…> — e.g. commands.test: scripts/locked.sh browser npm test
name=$1; shift
held=LOCK_HELD_$(printf %s "$name" | tr -c 'A-Za-z0-9_' _)
[ -n "$(printenv "$held")" ] && exec "$@"   # the caller holds it: never wait for yourself
export "$held=1"
lock="${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}}/$(printf %s "$name" | tr / _)-$(id -u).lock"
exec 9>>"$lock"                             # the lock is this open file, held by this shell
if ! flock -n 9; then
  echo "waiting for the $name lock, held by: $(cat "$lock")" >&2
  flock 9
fi
echo "$$ $*" > "$lock"                      # whom the next one waits for
child= stopped= code=127
trap 'stopped=1; kill -TERM $child 2>/dev/null' TERM HUP   # killed, the wrapper stops its command
trap : INT                                  # Ctrl-C reaches the command by itself: wait for its end
# In the background a command would read no input and ignore Ctrl-C; never the lock (9) in its hands
{ trap - INT QUIT; exec "$@"; } <&0 9>&- &
child=$!
trap '' INT                                 # from here Ctrl-C cuts no wait short: the code is the command's
[ -z "$stopped" ] || kill -TERM "$child" 2>/dev/null       # stopped before its command had a pid
while kill -0 "$child" 2>/dev/null; do wait "$child"; code=$?; done  # a signal ends a wait only
wait "$child" 2>/dev/null; last=$?; [ "$last" -eq 127 ] || code=$last  # its own exit code, unless already given
# Ended by Ctrl-C, or with its code, die of it too: a script that calls the wrapper then stops there
[ "$code" -ne 130 ] || { trap - INT; kill -INT $$; }
exit "$code"
```

---

## 2. The oracle

| Requirement | Why |
|---|---|
| Written **before** the implementation | Otherwise it is written to pass, not to verify |
| Watched **failing** first | A test never seen red may test nothing |
| Fails for the **right reason** | A compilation failure is not a test failure |
| Named after the **behaviour**, not the function | `refuses_an_order_without_stock`, not `test_create_order_2` |

### When the oracle is impossible

| Cause | Response |
|---|---|
| Subjective criterion | Restate it as an observable behaviour |
| Exploratory task | Requalify it as a *spike*: the deliverable is knowledge |
| Untestable area | Make it testable first, as a separate task |
| Vague need | Back to framing — it was not *Ready* |

In every case: **do not generate while waiting.**

---

## 3. What to test first

```
1. business rules           2. critical journeys       3. permissions
4. contracts                5. errors                  6. edge cases
7. regressions that happened   8. high user impact
```

**Every regression fixed gets a test** that failed before the fix. That is the only
guarantee it will not come back quietly.

**Do not aim at a coverage percentage.** Coverage tells you what is not tested; it never
tells you that what is tested is tested well.

---

## 4. Edge cases to consider every time

```
empty · null · absent · zero · negative · very large · very long
special characters · unicode · leading and trailing whitespace
duplicate · concurrency · repeated call (idempotence)
dependency unavailable · timeout · partial response
authorisation refused · not authenticated · session expired
time zone · daylight saving · deadline date
```

---

## 5. Flaky tests

A flaky test is an **engineering problem**, never a fact of life. Its real cost: it
teaches the team to ignore a CI failure. A single tolerated flaky test degrades the
value of the whole suite.

```mermaid
flowchart TD
    A["Flaky test detected"] --> B["First flake: name it.<br/>Second within 30 days, not fixed at once:<br/>quarantine it, do not delete it"]
    B --> C{"Cause?"}
    C -->|"Real time"| D1["Inject the clock"]
    C -->|"Execution order"| D2["Isolate state between tests"]
    C -->|"Concurrency"| D3["Synchronise on the event,<br/>never on a duration"]
    C -->|"Network / external"| D4["Deterministic double"]
    C -->|"Shared state"| D5["Reset for every test"]
    C -->|"Undetermined"| E["The test proves nothing:<br/>rewrite it or delete it"]

    D1 --> F["Fixed, and out of quarantine<br/>if it was in it"]
    D2 --> F
    D3 --> F
    D4 --> F
    D5 --> F

    style E fill:#7c2d12,color:#fff
    style F fill:#065f46,color:#fff
```

**Legend** — green: back to a trustworthy suite · red: the test is not worth keeping.

**One retry, bounded and named; never "re-run until it passes".** The module's test runner
may retry a failed test **once**, and only the failed tests (Playwright `retries: 1`, pytest
`--reruns 1`, nextest `--retries 1`, Gradle's test-retry plugin with `maxRetries = 1`). A test
that passes on its retry is green and **named**: the module's `e2e` command writes its name, one per
line, to `$NSTACK_EVIDENCE/flaky.txt` — converting the runner's report is one line of that command
(Playwright's JSON report gives such a test the status `flaky`). `nstack e2e` prints
`FLAKY [e2e] <module>: <names>`, keeps them in the run's `audit.json`, and `nstack attest`'s record
carries them; name them in the pull request's description too, where the reviewer reads them.
Two failures stay red. What stays forbidden: a retry without a bound,
one nobody names, a whole run started again until it passes — nstack never re-runs a check
— and any retry at criticality `critical`, whose runner keeps retries off: there `nstack e2e`
fails a run that names one. nstack sees only what the `e2e` command writes: a retry in the unit
suite (`nstack test`), or a runner that retries and writes no `flaky.txt`, is the reviewer's to
catch.

**The second flake: quarantine, owned and dated.** A test named flaky on two commits within 30
days is said by `nstack attest`: `quarantine due: <module>: <name> (flaky at <c1>, <c2>)`. The
team then fixes it, or quarantines it in the module's manifest, where the reviewer reads it:

```yaml
evidence:
  quarantined:
    - test: "sign-in › keeps the email typed"   # the name the runner writes
      issue: "#214"                              # where its fix is tracked
      owner: "@alice"                            # who brings it back
      until: 2027-01-15                          # at most 30 days after the commit that sets it
```

`nstack manifests` (M14) fails an entry without one of the four, or with an `until` more than 30
days after the commit that sets it. Past its `until`, the entry is said with its owner by
`nstack fitness` on every pull request and in `nstack plan`'s *Needs you*, and the cycle cannot
close (C12) until it is renewed — a new `until`, within 30 days of that change — or removed. A
delivery is never red by the date alone. The module's runner skips a quarantined test, by its own
means (Playwright's `test.fixme`, pytest's `skip` marker, a filter in the `e2e` command): nstack
cannot see that it does, and the reviewer checks it. Without its entry, a disabled test never comes
back.

Fixed waits (`sleep`) are the most widespread cause of flakiness: wait for an
**observable state**, never for a duration.

---

## 6. Doubles

| Double | Do not double |
|---|---|
| External services, network, clock, randomness | The business logic of the module under test |
| Slow or expensive dependencies | What the test is meant to verify |
| Other modules — through their **contract** | The database, in an integration test |

> **Never double another module's behaviour by guessing.** You double its contract, and
> the contract test guarantees the contract matches reality. An invented double goes
> green while production breaks.

---

## 7. Warning signals

| Signal | Reading |
|---|---|
| A test breaks at every refactor with no behaviour change | It tests the implementation, not the behaviour |
| You have to start another module to test | Bad boundary (`.nstack/handbook/02-modules.md` §9) |
| The test is longer than the code it tests | The code is probably too coupled |
| Nobody understands what this test tests | Delete it or rewrite it; it protects nothing |
| The suite takes more than 10 minutes | It will be bypassed — making it fast is a priority task |
