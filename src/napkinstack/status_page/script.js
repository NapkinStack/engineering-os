document.documentElement.classList.add("js");
{
  const root = document.documentElement;

  // The WAI-ARIA tabs pattern, for the page's tabs and the shelf's piles: each tab
  // controls its panel, a click or the arrows choose. Returns what marks the chosen one,
  // and what dresses the tabs again once the two arrays have changed. `stacked` tabs stand
  // on one another, the first at the bottom: up and down choose too.
  const tabbed = (list, label, tabs, panels, choose, stacked) => {
    let loaded = document.readyState === "complete";
    list.setAttribute("role", "tablist");
    list.setAttribute("aria-label", label);
    const dress = () => tabs.forEach((tab, at) => {
      const panel = panels[at];
      tab.id = `tab-${panel.id}`;
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-controls", panel.id);
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", tab.id);
      if (loaded) panel.tabIndex = 0;
    });
    dress();
    // Only once loaded: a panel focusable earlier takes the focus, and its ring,
    // when the address names it.
    if (!loaded) addEventListener("load", () => { loaded = true; dress(); });

    list.addEventListener("click", (event) => {
      const at = tabs.indexOf(event.target.closest('[role="tab"]'));
      // A modified click keeps its meaning: a new tab of the browser.
      if (at < 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      // A click made by the keyboard counts no press: it does not animate.
      choose(at, event.detail > 0);
    });

    list.addEventListener("keydown", (event) => {
      const at = tabs.indexOf(event.target);
      const to = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: tabs.length - 1, " ": at,
        ...(stacked && { ArrowUp: at + 1, ArrowDown: at - 1 }) }[event.key];
      // Alt and an arrow is the browser's Back.
      if (at < 0 || to === undefined || event.ctrlKey || event.metaKey || event.altKey) return;
      event.preventDefault();
      const next = (to + tabs.length) % tabs.length;
      // The browser brings a focused tab into sight in a list that scrolls.
      tabs[next].focus();
      choose(next);
    });

    const mark = (chosen) => tabs.forEach((tab, at) => {
      tab.setAttribute("aria-selected", at === chosen);
      tab.tabIndex = at === chosen ? 0 : -1;
    });
    return { mark, dress };
  };

  // The live page changes under the reader: each part then takes in what is new.
  const renewed = (follow, options) => document.addEventListener("renewed", (event) => follow(event.detail), options);
  // Called again for a part made anew: what the one before listened to is let go.
  const lasting = () => {
    let gone;
    return () => {
      gone?.abort();
      gone = new AbortController();
      return { signal: gone.signal };
    };
  };
  // Its new words first: the panel copies them.
  renewed(() => pressAll());

  // The first time a panel is seen its filled bars grow, and a finished cycle
  // draws its line over its stack's wave and check. The page holds the final frame: these only play towards it.
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const style = getComputedStyle(root);
  const seen = new Set();
  // One that finishes later, in the live page, is not celebrated here.
  const ended = document.querySelector("main .cycle .all");
  let growing = [];
  const settle = () => {
    growing.forEach((motion) => motion.finish());
    growing = [];
    document.querySelector(".celebrate")?.classList.remove("celebrate");
  };
  // One frame the element comes from, to where the sheet holds it.
  const enter = (element, from, duration, delay = 0) => element.animate([{ ...from, offset: 0 }], {
    duration, delay, easing: style.getPropertyValue("--ease-out"), fill: "backwards",
  });
  // Overview arrives: its line is drawn, the sheets land, the cards rise column by column.
  const arrive = (panel) => {
    const line = panel.querySelector(".said > .pen");
    const moves = line ? [enter(line, { transform: "scaleX(0)" }, 300)] : [];
    if (!panel.querySelector(".cycle .all")) {
      let sheets = panel.querySelectorAll(".stack .sheet");
      if (!sheets.length) sheets = panel.querySelectorAll(".stack > g");
      const bands = Math.min(8, sheets.length);
      sheets.forEach((sheet, at) => moves.push(enter(sheet, { transform: "translateY(-8px)", opacity: 0 }, 240,
        30 * Math.floor((at * bands) / sheets.length))));
    }
    panel.querySelectorAll(".field .col").forEach((column, at) => column.querySelectorAll(".lot")
      .forEach((card) => moves.push(enter(card, { transform: "translateY(8px)", opacity: .6 }, 240,
        Math.min(50 * at, 360)))));
    return moves;
  };
  const display = (panel, moving) => {
    // Unseen while the page is in the background: its first view is still to come.
    if (document.hidden || seen.has(panel)) return;
    seen.add(panel);
    if (!moving || calm.matches) return;
    const each = parseFloat(style.getPropertyValue("--dur-3"));
    const bars = [...panel.querySelectorAll(
      ".days:has(.past, .today), .strip:has(.done, .accepted, .review, .progress), "
      + ".track:has(.on), .token-bar rect",
    )];
    growing = bars.map((bar, at) => {
      const covered = bar.matches(".track");
      // A cover draws back where the bar itself would stretch its icon.
      const frames = covered ? ["scaleX(1)", "scaleX(0)"] : ["scaleX(0)", "scaleX(1)"];
      return bar.animate({ transform: frames }, {
        duration: each,
        delay: (each * at) / Math.max(bars.length - 1, 1),
        easing: style.getPropertyValue("--ease-out"),
        fill: "backwards",
        pseudoElement: covered ? "::before" : null,
      });
    });
    if (panel.id === "overview") growing.push(...arrive(panel));
    const finished = ended && panel.querySelector(".cycle .all");
    if (finished) {
      const cycle = finished.closest(".cycle");
      cycle.classList.add("celebrate");
      // The underline is drawn last: the wave and the check end before it.
      cycle.addEventListener("animationend", (event) => {
        if (event.animationName === "draw") cycle.classList.remove("celebrate");
      });
    }
  };
  addEventListener("beforeprint", settle);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) settle();
    else display(document.querySelector("main > section.shown"), true);
  });

  // Tabs: the header's links and the sections they lead to become the WAI-ARIA pattern.
  const list = document.querySelector("header nav ul");
  const tabs = [...list.querySelectorAll("a")];
  const panels = tabs.map((tab) => document.querySelector(tab.getAttribute("href")));

  const shelves = new Set(); // the tabs whose shelf has been seen
  tabs.forEach((tab) => tab.parentElement.setAttribute("role", "presentation"));
  // Firefox stops on whatever scrolls, and the tabs already are a stop.
  list.tabIndex = -1;
  const { mark } = tabbed(list, "Sections", tabs, panels, (at, fade) => choose(panels[at], fade));

  // The underline comes from the tab left, or from where a glide still has it.
  let gliding = [];
  const lineOf = (tab) => {
    const { m11, m41 } = new DOMMatrix(getComputedStyle(tab, "::after").transform);
    return { tab, left: tab.getBoundingClientRect().left + m41, width: tab.offsetWidth * m11 };
  };
  const glide = (was, tab) => {
    const timing = { duration: 200, easing: style.getPropertyValue("--ease-out") };
    const from = `translateX(${was.left - tab.getBoundingClientRect().left}px) scaleX(${was.width / tab.offsetWidth})`;
    gliding = [
      tab.animate([{ transform: from, opacity: 1 }, { transform: "none", opacity: 1 }],
        { ...timing, pseudoElement: "::after" }),
      tab.animate({ borderBottomColor: ["transparent", "transparent"] }, timing),
    ];
  };

  // The guided tour, while open, follows whatever tab is shown.
  let toured = () => {};
  const select = (chosen, fade = false, moving = fade) => {
    settle();
    const tab = tabs[panels.indexOf(chosen)];
    const left = tabs.find((one) => one.tabIndex === 0);
    let was;
    if (left !== tab) {
      was = left && fade && !calm.matches && lineOf(left);
      gliding.forEach((one) => one.cancel());
    }
    panels.forEach((panel, at) => {
      const on = panel === chosen;
      panel.classList.toggle("shown", on);
      panel.classList.toggle("fade", on && fade);
    });
    mark(panels.indexOf(chosen));
    display(chosen, moving);
    // On a narrow screen the tabs scroll in their own list, never the page.
    list.scrollLeft += tab.getBoundingClientRect().left - list.getBoundingClientRect().left
      - (list.clientWidth - tab.offsetWidth) / 2;
    if (was) glide(was, tab);
    // Back to an address outside the panels brings back the panel seen there.
    history.replaceState(chosen.id, "");
    // A narrow shelf opens on its last pile, the current cycle, or its last decisions.
    // Only once: the reader's own scrolling is kept afterwards.
    const shelf = chosen.querySelector(".shelf-frame, .weeks-frame");
    if (shelf && !shelves.has(panels.indexOf(chosen))) {
      shelf.scrollLeft = shelf.scrollWidth;
      shelves.add(panels.indexOf(chosen));
    }
    // Days of work wider than their frame open on today, once.
    const day = chosen.querySelector(".loom:not([data-seen]) .now");
    if (day) {
      const loom = day.closest(".loom");
      loom.dataset.seen = "";
      loom.scrollLeft = day.getBoundingClientRect().left - loom.getBoundingClientRect().left - loom.clientWidth / 2;
    }
    toured(chosen);
  };

  // pushState and not the link itself: the address changes and Back works,
  // without the jump to the section.
  const choose = (panel, fade, inPlace) => {
    const address = `#${panel.id}`;
    if (location.hash !== address) {
      if (inPlace) history.replaceState(null, "", address);
      else history.pushState(null, "", address);
    }
    select(panel, fade);
  };

  // What a search compares: case and accents apart.
  const fold = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

  // The search and filters of Plan; `reveal` shows a block they hide.
  let reveal = () => {};
  let filters;
  const forFilters = lasting();
  const filter = () => {
    if (filters === document.querySelector(".filters")) return;
    const here = forFilters();
    filters = document.querySelector(".filters");
    if (!filters) return;
    const form = filters;
    const plan = form.closest("section");
    const search = form.querySelector("input");
    const pills = () => [...form.querySelectorAll(".pill")];
    const selects = () => [...form.querySelectorAll("select")];
    const choices = form.querySelector(".choices");
    const summary = choices.querySelector("summary");
    const line = form.querySelector("[role=status]");
    const clear = form.querySelector(".clear");
    // A line break between fields, so no word bridges two.
    const read = () => [...plan.querySelectorAll(".row-item")].map((row) => ({
      row,
      ident: row.querySelector(".id").textContent,
      text: fold([".id", ".title", ".holder", ".pr"].map((cell) => {
        const found = row.querySelector(cell);
        return cell === ".holder" ? found.title : found.textContent;
      }).join("\n")),
      lots: row.dataset.lots.split(" ").filter(Boolean),
      holders: row.dataset.holders.split(" ").filter(Boolean),
    }));
    let rows = read();
    // The rows in sight, by name: a reading takes none away, a gesture does.
    let sight = new Set();
    const among = (ranks, value) => !value || (value === "none" ? !ranks.length : ranks.includes(value));
    const shown = (element) => element.querySelector(".row-item:not([hidden])");

    const apply = (staying) => {
      const total = Number(form.dataset.total);
      const words = fold(search.value).split(/\s+/).filter(Boolean);
      const states = pills().filter((pill) => pill.getAttribute("aria-pressed") === "true")
        .map((pill) => pill.dataset.state);
      const chosen = Object.fromEntries(selects().map((select) => [select.id, select.value]));
      const picked = states.length + selects().filter((select) => select.value).length;
      const on = words.length + picked > 0;
      const found = new Set();
      rows.forEach(({ row, ident, text, lots, holders }) => {
        const match = words.every((word) => text.includes(word))
          && (!states.length || states.includes(row.dataset.state))
          && among(lots, chosen["filter-lot"]) && among(holders, chosen["filter-holder"]);
        row.hidden = !match && !(staying && sight.has(ident));
        if (!row.hidden) found.add(ident);
      });
      sight = found;
      plan.querySelectorAll("ul.rows").forEach((list) => {
        list.hidden = on && !shown(list);
        if (list.matches(".apart")) list.previousElementSibling.hidden = list.hidden;
      });
      plan.querySelectorAll(".plan-lot").forEach((block) => { block.hidden = on && !shown(block); });
      plan.querySelector(".track-head")?.classList.toggle("alone", on && !found.size);
      const all = `${total} deliverable${total === 1 ? "" : "s"}`;
      const said = !on ? all : !found.size ? "No deliverable matches." : `${found.size} of ${all} shown`;
      if (line.textContent !== said) line.textContent = said;
      const named = picked ? `Filters, ${picked} on` : "Filters";
      if (summary.textContent !== named) summary.textContent = named;
      form.classList.toggle("filtered", on);
      clear.hidden = !on;
    };
    const empty = () => {
      search.value = "";
      pills().forEach((pill) => pill.setAttribute("aria-pressed", "false"));
      selects().forEach((select) => { select.value = ""; });
      apply();
    };
    reveal = (block) => { if (block?.closest(".plan-lot[hidden]")) empty(); };

    // The rows still in sight slide from where they were to their new place.
    const inSight = (box) => box.height > 0 && box.bottom > 0 && box.top < innerHeight;
    const slide = (change, moving) => {
      if (!moving || calm.matches) return change();
      const places = new Map();
      rows.forEach(({ row }) => {
        const box = row.getBoundingClientRect();
        if (inSight(box)) places.set(row, box.top);
        row.getAnimations().forEach((one) => one.cancel());
      });
      change();
      places.forEach((top, row) => {
        const box = row.getBoundingClientRect();
        if (inSight(box) && box.top !== top) enter(row, { transform: `translateY(${top - box.top}px)` }, 220);
      });
    };
    // A `change` does not say by what: the last thing done to the form does.
    let byHand = false;
    form.addEventListener("pointerdown", () => { byHand = true; });
    form.addEventListener("keydown", () => { byHand = false; });
    form.addEventListener("submit", (event) => event.preventDefault());
    search.addEventListener("input", () => apply());
    search.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !search.value) return;
      event.preventDefault();
      search.value = "";
      apply();
    });
    form.addEventListener("change", (event) => {
      if (event.target.matches("select")) slide(() => apply(), byHand);
    });
    form.addEventListener("click", (event) => {
      const pill = event.target.closest(".pill");
      if (!pill) return;
      pill.setAttribute("aria-pressed", pill.getAttribute("aria-pressed") !== "true");
      slide(() => apply(), event.detail > 0);
    });
    clear.addEventListener("click", (event) => {
      search.focus();
      slide(empty, event.detail > 0);
    });
    // A key alone can start by accident, by the voice above all: it can be turned off.
    // A finger is shown neither the key nor its switch.
    const slash = form.querySelector(".slash");
    const finger = matchMedia("(pointer: coarse)");
    const turn = (on) => slash.setAttribute("aria-pressed", on);
    try { turn(localStorage.getItem("slash") !== "off"); } catch {}
    slash.addEventListener("click", () => {
      const on = slash.getAttribute("aria-pressed") !== "true";
      turn(on);
      try { localStorage.setItem("slash", on ? "on" : "off"); } catch {}
    });
    // From 760px the choices are always in sight, without their summary.
    const wide = matchMedia("(min-width: 760px)");
    const unfold = () => { choices.open = wide.matches; };
    wide.addEventListener("change", unfold, here);
    unfold();
    // The address may already name the block: no `hashchange` would tell.
    // A link that opens the panel shows a whole copy, and keeps the filters.
    document.addEventListener("click", (event) => {
      const link = event.target.closest('a[href^="#lot-"]');
      if (!link || link.closest(".lot, .panel") || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      reveal(document.getElementById(link.hash.slice(1)));
    }, here);
    addEventListener("keydown", (event) => {
      if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.target.closest?.("input, select, textarea, [contenteditable]")) return;
      if (finger.matches || slash.getAttribute("aria-pressed") !== "true") return;
      if (document.getElementById("panel").open) return;
      event.preventDefault();
      const near = document.querySelector("main > .shown .record-filters input");
      if (near) return near.focus();
      choose(plan);
      search.focus();
    }, here);
    form.hidden = false;
    apply();
    renewed(() => {
      rows = read();
      apply(true);
    }, here);
  };
  filter();
  renewed(filter);

  // An address names a panel or something inside one. An unknown one shows the
  // first panel; one outside the panels, as "Skip to content", keeps the panel.
  // Only the view the page arrives on moves.
  let arriving = true;
  const follow = () => {
    // Firefox warns at an empty id.
    const target = location.hash.length > 1 ? document.getElementById(location.hash.slice(1)) : null;
    const panel = target && panels.find((one) => one.contains(target));
    if (panel) {
      reveal(target);
      select(panel, false, arriving);
      target.scrollIntoView();
    } else if (!target) {
      select(panels[0], false, arriving);
    } else {
      // Read again on Back and on a reload; on the first visit, the panel in sight.
      const before = panels.find((one) => one.id === history.state) || panels.find((one) => one.matches(".shown"));
      select(before || panels[0], false, arriving);
    }
  };

  addEventListener("hashchange", follow);
  follow();
  arriving = false;

  // What stands on a shelf, a cycle's pile or a decision's tile, shows its card when chosen; the
  // cards are written in the page, and the address stays. `name`, for the
  // piles, whose cards bring no id; tiles stand on one another.
  const standing = (frame, one, card, name) => {
    let shelf;
    const forShelf = lasting();
    const stand = () => {
      if (shelf === (document.querySelector(frame) || undefined)) return;
      const here = forShelf();
      shelf = document.querySelector(frame) || undefined;
      if (!shelf) return;
      const own = shelf;
      const piles = [];
      const cards = [];
      let picked;
      const read = () => {
        piles.splice(0, piles.length, ...own.querySelectorAll(one));
        cards.splice(0, cards.length, ...own.parentElement.querySelectorAll(card));
        cards.forEach((each, at) => { if (name) each.id = `${name}-${at}`; });
        own.querySelectorAll(`li:not(${one})`).forEach((column) => column.setAttribute("role", "presentation"));
      };
      const pick = (chosen) => {
        picked = piles[chosen];
        mark(chosen);
        cards.forEach((each, at) => { each.hidden = at !== chosen; });
      };
      // The card the page shows; with no past cycle it shows none, and the current one is last.
      const first = () => {
        const shown = cards.findIndex((each) => !each.hidden);
        pick(shown < 0 ? cards.length - 1 : shown);
      };
      read();
      // The frame's name and its keyboard stop go to the piles: one stop, not two.
      // -1 and not nothing: Firefox stops on whatever scrolls.
      const { mark, dress } = tabbed(own.firstElementChild, own.getAttribute("aria-label"), piles, cards, pick, !name);
      ["role", "aria-label"].forEach((name) => own.removeAttribute(name));
      own.tabIndex = -1;
      first();
      renewed(() => {
        if (!own.isConnected) return;
        read();
        dress();
        if (piles.includes(picked)) pick(piles.indexOf(picked));
        else first();
      }, here);
    };
    stand();
    renewed(stand);
  };
  standing(".shelf-frame", ".cycle-pile", ".shelf-label", "cycle-card");
  standing(".weeks-frame", ".tile", ".record");

  // The search and the states of Decisions: the lists keep what matches, the shelf fades the rest.
  let sought;
  const forRecords = lasting();
  const seek = () => {
    if (sought === document.querySelector(".record-filters")) return;
    const here = forRecords();
    sought = document.querySelector(".record-filters");
    if (!sought) return;
    const form = sought;
    const section = form.closest("section");
    const search = form.querySelector("input");
    const line = form.querySelector("[role=status]");
    const clear = form.querySelector(".clear");
    const all = section.querySelector(".all-records");
    let opened = false; // the whole list, by a search
    const apply = () => {
      const asked = fold(search.value).split(/\s+/).filter(Boolean);
      const states = [...form.querySelectorAll('.pill[aria-pressed="true"]')].map((pill) => pill.dataset.standing);
      // A decision past its check date is still in force.
      if (states.includes("holds")) states.push("late");
      const on = asked.length + states.length > 0;
      const rows = [...section.querySelectorAll(".record-row")];
      // "ADR 7", as the shelf writes it, is that one alone.
      const short = asked.join(" ").replace("-", " ");
      const named = /\d/.test(short) && rows.some((row) => fold(row.dataset.short) === short);
      const found = new Set();
      rows.forEach((row) => {
        const text = fold([".rid", ".record-title"].map((cell) => row.querySelector(cell).textContent).join("\n"));
        const match = (!states.length || states.includes(row.dataset.standing))
          && (named ? fold(row.dataset.short) === short : asked.every((word) => text.includes(word)));
        row.hidden = !match;
        if (match) found.add(row.dataset.record);
      });
      section.querySelectorAll(".tile[data-record]").forEach((tile) => {
        tile.classList.toggle("faded", !found.has(tile.dataset.record));
      });
      const worth = section.querySelector(".worth");
      if (worth) worth.hidden = !worth.querySelector(".record-row:not([hidden])");
      if (on && !all.open) all.open = opened = true;
      if (!on && opened) all.open = opened = false;
      const whole = `${form.dataset.total} decision${form.dataset.total === "1" ? "" : "s"}`;
      const said = !on ? whole : !found.size ? "No decision matches." : `${found.size} of ${whole} shown`;
      if (line.textContent !== said) line.textContent = said;
      form.classList.toggle("filtered", on);
      clear.hidden = !on;
    };
    form.addEventListener("submit", (event) => event.preventDefault());
    search.addEventListener("input", apply);
    form.addEventListener("click", (event) => {
      const pill = event.target.closest(".pill");
      if (pill) pill.setAttribute("aria-pressed", pill.getAttribute("aria-pressed") !== "true");
      else if (event.target === clear) {
        search.value = "";
        form.querySelectorAll(".pill").forEach((one) => one.setAttribute("aria-pressed", "false"));
        search.focus();
      } else return;
      apply();
    });
    form.hidden = false;
    apply();
    renewed(apply, here);
  };
  seek();
  renewed(seek);

  // Theme: the system's, until the person chooses.
  const button = document.querySelector("header > .theme");
  const system = matchMedia("(prefers-color-scheme: dark)");
  // Storage can be refused, and another page of the same origin can write the same key.
  const kept = () => { try { return localStorage.getItem("theme"); } catch { return null; } };
  let chosen = ["dark", "light"].find((theme) => theme === kept());
  const current = () => chosen || (system.matches ? "dark" : "light");
  const paint = (theme = current()) => {
    root.dataset.theme = theme;
    button.setAttribute("aria-label", `Use the ${theme === "dark" ? "light" : "dark"} theme`);
  };

  button.addEventListener("click", (event) => {
    chosen = current() === "dark" ? "light" : "dark";
    try { localStorage.setItem("theme", chosen); } catch {}
    if (!event.detail || calm.matches || !document.startViewTransition) return paint();
    crossFade();
  });
  // A fade gets every click at the page's root: it stops, and what is under the pointer takes it.
  const crossFade = () => {
    const fade = document.startViewTransition(() => paint());
    const through = (event) => {
      if (event.target !== root) return;
      fade.skipTransition();
      const under = document.elementFromPoint(event.clientX, event.clientY)
        ?.closest("a, button, summary, input, select, label");
      if (under?.matches("input, select")) under.focus();
      // The same click, its keys with it.
      under?.dispatchEvent(new MouseEvent("click", event));
    };
    addEventListener("click", through, true);
    fade.finished.finally(() => removeEventListener("click", through, true));
    // Rejects when a second change skips this one.
    fade.ready.catch(() => {});
  };
  system.addEventListener("change", () => paint());
  // Paper is light: the dark colours on it would not be read.
  addEventListener("beforeprint", () => paint("light"));
  addEventListener("afterprint", () => paint());
  paint();
  button.hidden = false;

  // What a `details` opens fades in and comes down, when the pointer opened it.
  document.addEventListener("click", (event) => {
    const summary = event.target.closest("summary");
    if (!summary || !event.detail || calm.matches || summary.parentElement.open
      || event.target.closest("a, button")) return;
    [...summary.parentElement.children].forEach((part) => {
      if (part !== summary) enter(part, { opacity: 0, transform: "translateY(-6px)" }, 180);
    });
  });

  // A lot followed, by the mouse or the keyboard: its chain is lit and said under
  // the map's title. The page holds the ranks and the sentences.
  const LOTS = ".field[data-rest] [data-lot]";
  const points = matchMedia("(any-hover: hover)").matches;
  let hovered;
  let entered;
  let said;
  let rest;
  const light = () => {
    const field = document.querySelector(".field[data-rest]");
    if (!field) return;
    const map = field.closest(".map");
    const line = map.querySelector("h3 + p");
    const card = [hovered, entered].find((one) => one?.isConnected);
    const ranks = card ? [card.dataset.lot, ...card.dataset.chain.split(" ")] : [];
    map.classList.toggle("following", Boolean(card));
    field.querySelectorAll("[data-lot]").forEach((one) => {
      one.classList.toggle("lit", ranks.includes(one.dataset.lot));
    });
    field.querySelectorAll("[data-from]").forEach((one) => {
      one.classList.toggle("lit", ranks.includes(one.dataset.from) && ranks.includes(one.dataset.to));
    });
    // The line holds a word that explains itself: never taken away under the focus.
    if (line.contains(document.activeElement)) return;
    const now = card ? card.querySelector(".chain").textContent : line;
    if (now === said) return;
    // Where nothing can point, the line at rest keeps saying what a card is.
    if (typeof said !== "string") rest = [...line.childNodes];
    said = now;
    line.replaceChildren(...(card ? [now]
      : points ? map.querySelector("template").content.cloneNode(true).childNodes : rest));
  };
  document.addEventListener("pointerover", (event) => {
    // A finger follows nothing: its tap opens the panel.
    if (event.pointerType !== "mouse") return;
    const card = event.target.closest(LOTS);
    if (card === hovered) return;
    hovered = card;
    light();
  });
  root.addEventListener("pointerleave", () => { hovered = null; light(); });
  document.addEventListener("focusin", (event) => {
    if (!event.target.matches(":focus-visible")) return;
    entered = event.target.closest(LOTS);
    if (entered) light();
  });
  document.addEventListener("focusout", (event) => {
    if (!event.target.closest(LOTS)) return;
    entered = null;
    light();
  });
  light();
  renewed(light);

  // A lot's card opens the side panel on a copy of the lot's block in Plan.
  const dialog = document.getElementById("panel");
  const slot = dialog.querySelector(".panel-slot");
  const close = dialog.querySelector(".close");
  let opener;
  let pressed;
  let lot;
  let copied;

  // The block stays the only holder of its ids; the copy's title names the dialog.
  const copyOf = (block) => {
    const copy = block.cloneNode(true);
    [copy, ...copy.querySelectorAll("*")].forEach((element) => {
      ["id", "aria-labelledby", "aria-describedby", "for"].forEach((name) => element.removeAttribute(name));
    });
    // The panel shows the whole block, whatever Plan's filters hide.
    [copy, ...copy.querySelectorAll("[hidden]")].forEach((element) => { element.hidden = false; });
    copy.querySelector(".ringed")?.classList.remove("ringed");
    copy.querySelector("h3").id = "panel-title";
    return copy;
  };

  // The card of the lot shown keeps its ring while the panel is open.
  const ringCard = (shown) => document.querySelectorAll(".lot a").forEach((link) => {
    link.closest(".lot").classList.toggle("opened", link.hash === `#${shown}`);
  });

  // The links of a card and those inside the panel; a modified click keeps its meaning.
  document.addEventListener("click", (event) => {
    const link = event.target.closest('.lot a, .panel a[href^="#lot-"]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const block = document.getElementById(link.hash.slice(1));
    if (!block) return;
    event.preventDefault();
    lot = block.id;
    copied = copyOf(block);
    slot.replaceChildren(copied.cloneNode(true));
    if (!dialog.open) {
      opener = link;
      // The page behind loses its scrollbar, and keeps its width.
      const root = document.documentElement;
      root.style.setProperty("--gutter", `${innerWidth - root.clientWidth}px`);
      dialog.showModal();
    }
    ringCard(lot);
    // Following a link inside the panel removed it: the focus starts again.
    close.focus();
    slot.scrollTop = 0;
  });

  close.addEventListener("click", () => dialog.close());
  // The veil is the dialog itself. A selection dragged out of the panel is released
  // there too: only a press that also began there closes.
  dialog.addEventListener("pointerdown", (event) => { pressed = event.target; });
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog && pressed === dialog) dialog.close();
  });
  dialog.addEventListener("close", () => {
    ringCard();
    // Emptied once it has left; a card opened meanwhile keeps its content.
    Promise.allSettled(dialog.getAnimations().map((one) => one.finished))
      .then(() => { if (!dialog.open) slot.replaceChildren(); });
    // The card may have been drawn again since: the same link, else what now names the page.
    const back = opener.isConnected ? opener : document.querySelector(`.lot a[href="#${CSS.escape(lot)}"]`);
    (back || document.querySelector("main > .shown")).focus({ preventScroll: true });
  });
  // The panel follows its lot, or says that it is gone.
  renewed((morph) => {
    if (!dialog.open || !copied) return;
    ringCard(lot);
    const block = document.getElementById(lot);
    const said = slot.querySelector(".gone");
    if (block) {
      said?.remove();
      morph(slot.firstElementChild, copied, copyOf(block));
      return;
    }
    if (said) return;
    const gone = document.createElement("p");
    gone.className = "gone";
    gone.setAttribute("role", "status");
    gone.textContent = "This lot is no longer in the plan.";
    slot.prepend(gone);
  });
  // Back and Forward change what is under the panel.
  addEventListener("popstate", () => dialog.close());

  // The tour: one step per tab, its words in the page. Not modal: the page stays usable.
  const card = document.querySelector(".tour");
  const start = document.querySelector("header > .tour-button");
  const steps = [...card.querySelectorAll(".tour-step")];
  const back = card.querySelector(".tour-back");
  const next = card.querySelector(".tour-next");
  let step = 0;
  const unring = () => document.querySelector(".ringed")?.classList.remove("ringed");
  // Scrolls only when the ring is out of sight or under the card.
  const sight = (ring) => {
    const at = ring.getBoundingClientRect();
    const over = card.getBoundingClientRect();
    const under = at.left < over.right && at.right > over.left && at.bottom > over.top && at.top < over.bottom;
    // Plan's line of names stays at the top, over what scrolls under it.
    const names = [...document.querySelectorAll(".track-head")].map((one) => one.getBoundingClientRect());
    const hidden = names.some((one) => one.height && at.top < one.bottom && at.bottom > one.top);
    if (at.top >= 0 && at.bottom <= innerHeight && !under && !hidden) return;
    const gap = parseFloat(style.getPropertyValue("--space-4")) + Math.max(0, ...names.map((one) => one.height));
    scrollBy({ top: at.top - gap, behavior: calm.matches ? "instant" : "smooth" });
  };
  toured = (panel, still) => {
    if (card.hidden) return;
    step = panels.indexOf(panel);
    const { tab, ring } = steps[step].dataset;
    steps.forEach((one, at) => { one.hidden = at !== step; });
    card.setAttribute("aria-labelledby", `tour-title-${tab}`);
    card.setAttribute("aria-describedby", `tour-count-${tab} tour-text-${tab}`);
    back.hidden = step === 0;
    next.textContent = step === steps.length - 1 ? next.dataset.last : next.dataset.next;
    unring();
    // What the tab does not hold, or a filter hides, leaves the ring to its heading.
    const found = [...panel.querySelectorAll(ring)].find((one) => one.getClientRects().length)
      || panel.querySelector("h2");
    found.classList.add("ringed");
    if (!still) sight(found);
  };
  renewed(() => {
    if (!document.querySelector("main .ringed")) toured(panels[step], true);
  });
  // Its steps add no entry to the browser's history: the address follows in place.
  const go = (to, moving) => {
    card.hidden = false;
    root.classList.add("touring");
    choose(panels[to], moving, true);
    card.focus({ preventScroll: true });
  };
  const end = () => {
    card.hidden = true;
    root.classList.remove("touring");
    unring();
    start.focus();
  };
  start.addEventListener("click", (event) => go(0, event.detail > 0));
  back.addEventListener("click", (event) => go(step - 1, event.detail > 0));
  next.addEventListener("click", (event) => {
    if (step === steps.length - 1) end();
    else go(step + 1, event.detail > 0);
  });
  card.querySelector(".tour-close").addEventListener("click", end);
  start.hidden = false;

  // A word is text until something can explain it: here it becomes a button.
  const press = (within) => within.querySelectorAll("span.term").forEach((word) => {
    const button = document.createElement("button");
    button.type = "button";
    for (const { name, value } of word.attributes) button.setAttribute(name, value);
    button.append(...word.childNodes);
    word.replaceWith(button);
  });
  const pressAll = () => {
    press(document);
    document.querySelectorAll("template").forEach((held) => press(held.content));
  };
  pressAll();

  // Words and figures: one tooltip, at the word the mouse is on, else at the one
  // focused. The sheet delays it, but not after a press, and places it.
  const tip = document.getElementById("tip");
  let pointed;
  let focused;
  let owner;
  let at;
  const explain = (instant = false) => {
    const next = pointed || focused;
    if (instant) tip.classList.add("instant");
    if (next === owner) return;
    owner?.classList.remove("tipped");
    if (owner?.dataset.tip) owner.removeAttribute("aria-describedby");
    owner = next;
    tip.hidden = !owner;
    tip.classList.toggle("instant", instant);
    if (!owner) return;
    // A figure's source is in the Guide, which already describes it.
    tip.textContent = owner.dataset.tip
      || document.getElementById(owner.getAttribute("aria-describedby")).textContent;
    if (owner.dataset.tip) owner.setAttribute("aria-describedby", tip.id);
    owner.classList.add("tipped");
    // Over an open panel, the tooltip must be inside it to be above it.
    (dialog.open ? dialog : document.body).append(tip);
    at = owner.getBoundingClientRect();
  };
  const dismiss = () => {
    pointed = focused = undefined;
    explain();
  };

  document.addEventListener("pointerover", (event) => {
    if (event.pointerType !== "mouse" || tip.contains(event.target)) return;
    pointed = event.target.closest(".term");
    explain();
  });
  root.addEventListener("pointerleave", () => { pointed = null; explain(); });
  document.addEventListener("focusin", (event) => { focused = event.target.closest(".term"); explain(); });
  document.addEventListener("focusout", () => { focused = null; explain(); });
  document.addEventListener("click", (event) => {
    if (tip.contains(event.target)) return;
    const pressed = event.target.closest(".term");
    if (!pressed) return dismiss();
    focused = pressed;
    explain(true);
  });
  // Escape closes the tooltip first: the panel waits for the next press.
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !owner) return;
    event.preventDefault();
    dismiss();
  });
  dialog.addEventListener("close", dismiss);
  renewed(() => { if (owner && !owner.isConnected) dismiss(); });
  // Heard after the tooltip's Escape; an open panel takes the key for itself.
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !event.defaultPrevented && !card.hidden && !dialog.open) end();
  });
  // A scroll that moved the word closes; the one that brought a focused word in sight did not.
  document.addEventListener("scroll", () => {
    const now = owner?.getBoundingClientRect();
    if (now && (now.top !== at.top || now.left !== at.left)) dismiss();
  }, { capture: true, passive: true });

  // A signal's text goes to the clipboard; where the browser gives none, it is shown and selected.
  const given = new WeakMap();  // what was copied, by the line that says so
  renewed(() => document.querySelectorAll(".copied").forEach((said) => {
    if (given.has(said) && given.get(said) !== said.parentElement.querySelector("pre").textContent) said.textContent = "";
  }));
  document.addEventListener("click", async (event) => {
    const button = event.target.closest(".copy");
    if (!button) return;
    const text = button.parentElement.querySelector("pre");
    const said = button.parentElement.querySelector(".copied");
    given.set(said, text.textContent);
    try {
      await navigator.clipboard.writeText(given.get(said));
      said.textContent = "Copied. Paste it to your agent.";
    } catch {
      button.parentElement.querySelector("details").open = true;
      text.focus();
      getSelection().selectAllChildren(text);
      said.textContent = "Not copied: the text is selected, copy it from here.";
    }
  });
}
