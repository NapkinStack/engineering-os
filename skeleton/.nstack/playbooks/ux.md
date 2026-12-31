# Playbook — UX/UI

> **Trigger.** Load this playbook when you are touching: a surface visible to the user.
>
> **This project's own rules** on the subject, when it has any: `docs/project/rules/ux.md`
> — read them with this playbook. They add to it or tighten it.

---

## Entry rule: convention wins

This is the ground where the Prior Art Gate (`.nstack/handbook/06-decisions.md`) pays off most.

> For an interface pattern, the value of the convention comes **precisely from the fact
> that the user already knows it**. An unrequested interface innovation is a learning
> cost imposed on every user for the satisfaction of a single designer.

Before designing a component or a journey:

1. does the project's design system already cover it? → use it, done.
2. otherwise, what is the established convention for this problem? → adopt it.
3. departing from it requires a named, observable user value.

**Never create a component that already exists in the design system.** It is the most
common form of wheel reinvention, and the most expensive to undo.

---

## The eight states of an interface

A feature is not finished if one of these states has not been handled. It is the number
one cause of the gap between "it works on my machine" and "it is usable".

```mermaid
flowchart LR
    A["1 · Empty<br/>first use"] --> B["2 · Loading"]
    B --> C["3 · Nominal"]
    C --> D["4 · Partial<br/>incomplete data"]
    D --> E["5 · Error<br/>recoverable"]
    E --> F["6 · Error<br/>blocking"]
    F --> G["7 · Empty after<br/>a filter or search"]
    G --> H["8 · Too much data<br/>pagination, truncation"]

    style A fill:#1f2937,color:#fff
    style E fill:#7c2d12,color:#fff
    style F fill:#7c2d12,color:#fff
```

**Legend** — dark grey: the state every user sees first · red: the error states.

States 1, 7 and 8 are the most systematically forgotten. Yet state 1 is the one **every**
user sees first.

---

## Error messages

| Do | Avoid |
|---|---|
| Say what happened, in the user's language | Showing a technical code alone |
| Say **what to do next** | "An error has occurred" |
| Preserve what the user had typed | Clearing the form |
| Distinguish an input error from a system failure | Treating both the same way |
| Stay discreet about the technical detail | Exposing a trace or an exploitable detail |

An error message with no possible action is a dead end: the user can only start again
identically.

---

## Accessibility

Not negotiable as soon as there is an interface. Minimum checks:

| Point | Test |
|---|---|
| Full keyboard navigation | Go through the whole feature without a mouse |
| Focus visible at all times | Tab from end to end |
| Sufficient contrast | A contrast checker |
| Images and icons that carry meaning | Text alternative |
| Forms | Associated labels, errors tied to the field |
| Information never carried by colour alone | Visual check |
| Consistent heading structure | Document inspection |
| Large enough touch targets | Test on a real mobile device |
| Dynamic region | Change announced to screen readers |

nstack delivers no accessibility check: what can be automated goes into the module's own tests.
**The rest is tested with the keyboard**,
in a few minutes — the best effort-to-detection ratio in the field.

---

## Perceived performance

What matters is the **felt** time, not the measured time.

| Situation | Handling |
|---|---|
| Action expected to be instant | Immediate visual feedback, before the server even answers |
| Short wait | A discreet indicator, no full blocking |
| Long wait | Real progress, and a cancellable action where possible |
| Content arriving in pieces | Reserve the space to avoid layout shifts |
| Optimistic action | Plan the rollback explicitly in case of failure |

---

## Responsive and mobile

The development machine is not representative.

- Check at a narrow width, not only in a resized browser.
- Test touch interactions: no hover as the only trigger.
- Check the behaviour with the virtual keyboard open.
- Check over a slow connection.

---

## An audit by fresh eyes

For a new screen or a reworked journey whose test sheet is due, before it is signed: whoever built it no
longer sees what it asks of a user. A session that did not build it goes through the running
interface, given the accepted drawing, the design system and this playbook, never the builder's
reasons. The verifier of the test sheet can be that session.

- It reports, apart: what **blocks** a user, what **departs** from the drawing or the design
  system, what falls short of the **convention** — naming the product or the guide it compares with.
- Each finding is **seen on the screen before it is reported**: an agent's audit also names
  problems that are not there.
- An agent misses most what changes **from one screen to the next**. It walks the journey end to
  end, and what it could not judge goes under `NOT VERIFIED`, for a person.
- A defect found a second time gets **an automated check**, not a second fix by hand.

---

## Closing checklist

- [ ] The 8 states handled, or explicitly out of scope
- [ ] Convention or design system respected; every deviation justified
- [ ] Error messages actionable
- [ ] Full keyboard navigation, focus visible
- [ ] Contrasts checked
- [ ] Tested at a real mobile width
- [ ] Visual feedback on every action
- [ ] No component reinvented
- [ ] A new screen or reworked journey whose test sheet is due: audited by a session that did not build it
- [ ] The test sheet covers the 8 states, or states which are out of scope (`verification.md`)
- [ ] Whatever could not be verified appears under `NOT VERIFIED` in the summary
