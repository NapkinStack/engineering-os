// Only in the page of `--live`, before the page's own script. It asks the address the page
// comes from again, and changes in the page only what differs between two answers.
{
  const AGAIN = 5000; // after an answer
  const STOPPED = 30000; // once the command has stopped
  const LONGEST = 10000; // for one answer
  const main = document.querySelector("main");
  const parts = ["body > header", "main", "body > footer"];

  // What the command said last, kept as it was written, and for each of its nodes the one
  // in the page: the page's own script adds roles, classes and buttons only there.
  const shows = new WeakMap();
  const pair = (old, here) => {
    shows.set(old, here);
    const children = [...here.childNodes];
    [...old.childNodes].forEach((child, at) => pair(child, children[at]));
  };
  const said = parts.map((part) => {
    const here = document.querySelector(part);
    const old = here.cloneNode(true);
    pair(old, here);
    return old;
  });
  // The page's script puts a button in the place of a word: what the word holds went with it.
  const shown = (old) => (old.nodeType === 1 && old.matches(".term")
    ? shows.get(old.firstChild).parentNode : shows.get(old));

  // What makes a child the same one in two answers: its id, else the words that name it, else its place.
  const NAMED = ".row-item, .lot, .item, .cycle-pile, .shelf-label, .lane, .needs > li, tr, option, .tile, .record-row";
  const NAME = ".id, .key, .number, .lane-name, th, h3, .rid";
  const names = (nodes) => {
    const found = new Map();
    const count = new Map();
    nodes.forEach((node) => {
      let name = node.nodeName;
      if (node.nodeType === 1) {
        const classes = node.getAttribute("class") ?? "";
        const own = node.getAttribute("id") ?? (node.matches(".pill, .board > .col") ? classes
          : node.matches(".choose") ? node.querySelector("select").id
          : node.matches(NAMED) ? (node.querySelector(NAME) ?? node).textContent : "");
        name += ` ${classes.split(" ")[0]} ${own}`;
      }
      const no = count.get(name) ?? 0;
      count.set(name, no + 1);
      found.set(`${name} ${no}`, node);
    });
    return found;
  };

  let changed = false;
  const dress = (old, now, here) => {
    new Set([...old.getAttributeNames(), ...now.getAttributeNames()]).forEach((name) => {
      const before = old.getAttribute(name);
      const after = now.getAttribute(name);
      if (before === after) return;
      changed = true;
      if (name === "class") {
        const [gone, come] = [before, after].map((text) => (text ?? "").split(" ").filter(Boolean));
        here.classList.remove(...gone.filter((one) => !come.includes(one)));
        here.classList.add(...come.filter((one) => !gone.includes(one)));
      }
      [old, ...(name === "class" ? [] : [here])].forEach((one) => {
        if (after === null) one.removeAttribute(name);
        else one.setAttribute(name, after);
      });
    });
  };

  // A pill or an option the reader has chosen stays, even when nothing bears it any more.
  const held = (old, here) => {
    if (old.nodeType !== 1) return false;
    if (old.matches("option") && here.value && here.selected) {
      [old, here].forEach((one) => one.setAttribute("value", "gone"));
      return true;
    }
    return old.matches(".pill") ? here.getAttribute("aria-pressed") === "true"
      : old.matches(".choose") && Boolean(here.querySelector("select").value);
  };

  const arrange = (old, now, here) => {
    const left = names(old.childNodes);
    const wanted = [];
    names(now.childNodes).forEach((node, name) => {
      const same = left.get(name);
      left.delete(name);
      if (same) morph(same, node);
      const kept = same ?? document.importNode(node, true);
      if (!same) pair(kept, kept.cloneNode(true));
      wanted.push(kept);
    });
    left.forEach((node) => {
      const gone = shown(node);
      if (held(node, gone)) {
        wanted.splice(wanted.indexOf(node.previousSibling) + 1, 0, node);
        return;
      }
      changed = true;
      gone.remove();
      node.remove();
    });
    let next = old.firstChild;
    wanted.forEach((node) => {
      if (node === next) {
        next = next.nextSibling;
        return;
      }
      changed = true;
      const before = next && shown(next);
      old.insertBefore(node, next);
      here.insertBefore(shown(node), before?.parentNode === here ? before : null);
    });
  };

  const morph = (old, now) => {
    // The read line and the footer's sentence are written here, not by the command.
    if (old.isEqualNode(now) || (old.nodeType === 1 && old.matches(".read-line, .updates"))) return;
    const here = shown(old);
    if (old.nodeType !== 1) {
      changed = true;
      [old, here].forEach((one) => { one.data = now.data; });
      return;
    }
    dress(old, now, here);
    arrange(old, now, here);
  };

  // What the reader looks at stays where it is on the screen: the block with the focus, else
  // under the pointer, else the first in sight; with what holds it, in case it goes.
  let pointer;
  addEventListener("pointermove", (event) => {
    pointer = event.pointerType === "mouse" ? [event.clientX, event.clientY] : undefined;
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => { pointer = undefined; });
  // The browser's own correction would come on top of this one.
  document.documentElement.style.overflowAnchor = "none";
  const inSight = (box) => box.height > 0 && box.bottom > 0 && box.top < innerHeight;
  const hold = () => {
    const section = main.querySelector(":scope > .shown");
    let block = [document.activeElement, pointer && document.elementFromPoint(...pointer)]
      .find((one) => one && one !== section && section.contains(one) && inSight(one.getBoundingClientRect()));
    if (!block) {
      block = section;
      for (let next = section; next;) {
        block = next;
        // What sticks to the edge says nothing of what scrolls under it.
        next = [...block.children].find((child) => inSight(child.getBoundingClientRect())
          && !["sticky", "absolute"].includes(getComputedStyle(child).position));
      }
    }
    const blocks = [];
    for (; block !== section; block = block.parentElement) blocks.push([block, block.getBoundingClientRect().top]);
    return () => {
      const [same, top] = blocks.find(([one]) => one.isConnected && one.getClientRects().length) ?? [];
      const moved = same ? same.getBoundingClientRect().top - top : 0;
      if (Math.abs(moved) >= 1) scrollBy({ top: moved, behavior: "instant" });
    };
  };

  // A row that goes to another list is drawn again there: it stays open, and keeps the focus.
  const ROW = ".row-item";
  const identOf = (row) => row.querySelector(".id").textContent;
  const again = (row, home) => [...home.querySelectorAll(ROW)].find((one) => identOf(one) === identOf(row));
  const unfolded = () => {
    const open = [...document.querySelectorAll(`${ROW} > [open]`)]
      .map((one) => [one.parentNode, one.closest("section, dialog")]);
    return () => open.forEach(([row, home]) => {
      const details = !row.isConnected && again(row, home)?.querySelector("details");
      if (details) details.open = true;
    });
  };

  // A focus lost with its node goes to the same link or row drawn again, else to the title of its section.
  const focus = () => {
    const active = document.activeElement;
    const around = [];
    for (let one = active.parentElement; one; one = one.parentElement) {
      if (one.matches("section, dialog")) around.push(one);
    }
    return () => {
      if (document.activeElement === active) return;
      let to = active;
      if (!active.isConnected) {
        const home = around.find((one) => one.isConnected);
        if (!home) return;
        const link = active.getAttribute("href");
        const row = active.matches("summary") && active.closest(ROW);
        to = (link && home.querySelector(`a[href="${CSS.escape(link)}"]`)) 
          || (row && again(row, home)?.querySelector("summary")) || home.querySelector(".close, h2, h3");
        if (to.matches("h2, h3")) to.tabIndex = -1;
      }
      to.focus({ preventScroll: true });
    };
  };

  const selection = () => {
    const chosen = getSelection();
    if (chosen.isCollapsed) return () => {};
    const { anchorNode, anchorOffset, focusNode, focusOffset } = chosen;
    const within = (node, at) => Math.min(at, node.nodeType === 1 ? node.childNodes.length : node.data.length);
    return () => {
      if (!anchorNode.isConnected || !focusNode.isConnected) return;
      if (chosen.anchorNode === anchorNode && chosen.anchorOffset === anchorOffset
        && chosen.focusNode === focusNode && chosen.focusOffset === focusOffset) return;
      chosen.setBaseAndExtent(anchorNode, within(anchorNode, anchorOffset), focusNode, within(focusNode, focusOffset));
    };
  };

  // One region says in words what changed; in place from the start, a reader hears only what comes after.
  const region = document.createElement("p");
  region.className = "sr";
  region.setAttribute("role", "status");
  document.body.append(region);
  const tell = (words) => { if (words) region.textContent = words; };

  const states = (within) => new Map([...within.querySelectorAll(".row-item")].map((row) => [
    row.querySelector(".id").textContent,
    row.querySelector(".state .word, .state .sr").textContent.toLowerCase(),
  ]));
  const needs = (within) => [...within.querySelectorAll(".needs > li")].map((need) => need.textContent);
  const text = (within, selector) => within.querySelector(selector)?.textContent;
  // What is new to the reader: who changed state, and what newly waits. Nothing is, in another
  // cycle; and the needs not read before are not new.
  const compare = (old, now) => {
    if (text(old, ".cycle-name") !== text(now, ".cycle-name")) return { changed: [], needs: [], other: true };
    const was = states(old);
    const known = needs(old);
    return {
      changed: [...states(now)].filter(([ident, state]) => was.has(ident) && was.get(ident) !== state),
      needs: old.querySelector(".needs-card") ? needs(now).filter((need) => !known.includes(need)) : [],
    };
  };
  const news = (old, now, { changed, needs: come, other }) => {
    if (other) {
      const cycle = text(now, ".cycle-name");
      return cycle ? `${cycle} is open.` : text(now, "#overview > .no-cycle") ?? "";
    }
    const words = [];
    if (changed.length > 3) {
      const counts = new Map();
      changed.forEach(([, state]) => counts.set(state, (counts.get(state) ?? 0) + 1));
      const each = [...counts].map(([state, count]) => `${count} ${state}`).join(", ");
      words.push(`${changed.length} deliverables changed: ${each}.`);
    } else {
      words.push(...changed.map(([ident, state]) => `${ident} is ${state}.`));
    }
    if (come.length) {
      words.push(come.length === 1 ? "One new thing waits on you." : `${come.length} new things wait on you.`);
    }
    const [late, later] = [old, now].map((one) => (
      [...one.querySelectorAll(".unread-line")].map((line) => `${line.textContent}.`)));
    if (late.length && !later.length) words.push("Every source is read again.");
    words.push(...later.filter((line) => !late.includes(line)));
    return words.join(" ");
  };

  // The read line, written twice in the page, is one button that stops and resumes the updates.
  let paused = false;
  let failures = 0;
  let read = main.querySelector(".read-line time").cloneNode(true);
  const lines = [...document.querySelectorAll(".read-line")].map((line) => {
    const button = document.createElement("button");
    const words = document.createElement("span");
    const action = document.createElement("span");
    button.type = "button";
    action.className = "sr";
    button.append(words, action);
    line.replaceChildren(button);
    button.addEventListener("click", () => {
      paused = !paused;
      paint();
      if (paused) clearTimeout(timer);
      else ask();
    });
    return { line, button, words, action };
  });
  const write = (node, words) => { if (node.textContent !== words) node.textContent = words; };
  const paint = () => {
    const stopped = failures > 1;
    const full = read.textContent;
    const [day, hour] = read.getAttribute("datetime").split("T");
    const today = new Date();
    const same = day === [today.getFullYear(), today.getMonth() + 1, today.getDate()]
      .map((part) => String(part).padStart(2, "0")).join("-");
    const action = paused ? "Resume updates" : "Pause updates";
    lines.forEach(({ line, button, words, action: said }) => {
      line.classList.toggle("on", !paused && !stopped);
      line.classList.toggle("stopped", !paused && stopped);
      write(words, `${paused ? "Paused" : stopped ? "Stopped" : "Live"}, read ${same ? hour.slice(0, 5) : full}`);
      write(said, `. ${action}`);
      const title = `Read ${full}. ${action}`;
      if (button.title !== title) button.title = title;
    });
  };
  paint();
  document.querySelector(".updates").textContent = "This page updates itself while the command runs.";

  // The command has stopped: a line under the action card, gone when it answers again.
  const HALTED = "The command has stopped. Run it again to go on.";
  // It runs, and its page broke: running it again is not the remedy.
  const BROKEN = "The page could not be made. The command's terminal says why.";
  const halted = document.createElement("p");
  halted.className = "unread-line";

  const renew = (page) => {
    const now = parts.map((part) => page.querySelector(part));
    const old = said[1].cloneNode(true);
    const fresh = compare(old, now[1]);
    const words = news(old, now[1], fresh);
    const back = [selection(), unfolded(), focus(), hold()];
    changed = false;
    said.forEach((part, at) => morph(part, now[at]));
    if (!changed) return;
    // The page's script takes in what is new; it is handed what follows a copy of a block.
    document.dispatchEvent(new CustomEvent("renewed", {
      detail: (here, old, next) => { pair(old, here); morph(old, next); },
    }));
    if (document.title !== page.title) document.title = page.title;
    back.forEach((put) => put());
    if (!fresh.other) motion.show(old, { idents: fresh.changed.map(([ident]) => ident), needs: fresh.needs });
    tell(words);
  };

  const READ = "main > .read-line time";
  let timer;
  let asking = false;
  let last;
  const ask = async () => {
    clearTimeout(timer);
    if (asking || paused || document.hidden) return;
    asking = true;
    try {
      await take();
    } finally {
      asking = false;
      if (!paused) timer = setTimeout(ask, failures > 1 ? STOPPED : AGAIN);
    }
  };
  const take = async () => {
    let answer;
    let page;
    let broken = false;
    try {
      const got = await fetch(location.pathname, { cache: "no-store", signal: AbortSignal.timeout(LONGEST) });
      broken = got.status === 500;
      if (got.ok) answer = await got.text();
      page = answer && new DOMParser().parseFromString(answer, "text/html");
      // Another program may answer there once the command has stopped.
      if (!page?.querySelector(READ)) answer = undefined;
      if (answer !== undefined && answer !== last) await motion.rest();
    } catch {
      answer = undefined;
    }
    // Paused meanwhile: the page stays as it was left.
    if (paused) return;
    if (answer === undefined) {
      failures += 1;
      const words = broken ? BROKEN : HALTED;
      if (failures === 2) (main.querySelector(".needs-card") ?? main.querySelector(".headline")).after(halted);
      // A page that broke may be followed by a command that stops.
      if (failures === 2 || (failures > 2 && halted.textContent !== words)) {
        halted.textContent = words;
        tell(words);
      }
    } else {
      const returned = failures > 1;
      failures = 0;
      if (returned) {
        halted.remove();
        tell("The page is live again.");
      }
      if (answer !== last) {
        read = page.querySelector(READ);
        renew(page);
        last = answer;
      }
    }
    paint();
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) clearTimeout(timer);
    else ask();
  });
  timer = setTimeout(ask, AGAIN);
}
