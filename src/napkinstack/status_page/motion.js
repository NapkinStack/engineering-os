// Only in the page of `--live`, before its script. What changed between two answers is
// shown once, in the tab in front of the reader and where it is in sight: the page is
// already as it will stay, these only play towards it.
const motion = (() => {
  const RING = 900;
  const BREATH = 1200;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const style = getComputedStyle(document.documentElement);
  const token = (name) => style.getPropertyValue(name).trim();
  const main = document.querySelector("main");
  const dialog = document.getElementById("panel");
  const cycleOf = (within) => within.querySelector(".cycle-name")?.textContent;
  // A finished cycle is celebrated once, at the first display or here.
  const celebrated = new Set(main.querySelector(".cycle .all") ? [cycleOf(main)] : []);

  let playing = [];
  const play = (node, frames, options = {}, done = () => {}) => {
    const one = node.animate(frames, {
      duration: parseFloat(token("--dur-3")), easing: token("--ease-out"), fill: "backwards", ...options,
    });
    const end = () => {
      playing = playing.filter((other) => other.one !== one);
      one.cancel();
      done();
    };
    playing.push({ one, end });
    one.finished.then(end, end);
  };
  const settle = () => playing.forEach(({ one, end }) => { one.finish(); end(); });
  addEventListener("beforeprint", settle);

  const inSight = (node) => {
    const box = node.getBoundingClientRect();
    // A straight link has no height.
    return box.height + box.width > 0 && box.bottom > 0 && box.top < innerHeight && box.right > 0 && box.left < innerWidth;
  };
  // With reduced motion the ring stands still for as long, then goes.
  const ring = (node) => {
    if (!inSight(node)) return;
    const [from, to] = [token("--ink"), "transparent"].map((colour) => `${token("--ring")} solid ${colour}`);
    // What stands beside, drawn later, would cover it.
    const lifted = getComputedStyle(node).position === "static";
    node.classList.toggle("lifted", lifted);
    play(node, { outline: [from, calm.matches ? from : to], outlineOffset: ["2px", "2px"] }, { duration: RING }, () => {
      node.classList.remove("lifted");
    });
  };

  // What was there, laid over its own place for as long as it goes.
  const ghost = (old, here, parent, before) => {
    const copy = document.importNode(old, true);
    copy.setAttribute("aria-hidden", "true");
    Object.assign(copy.style, {
      position: "absolute",
      boxSizing: "border-box",
      margin: "0",
      left: "0",
      top: "0",
      width: `${here.offsetWidth}px`,
      height: `${here.offsetHeight}px`,
    });
    parent.insertBefore(copy, before);
    const [to, from] = [here, copy].map((one) => one.getBoundingClientRect());
    copy.style.left = `${to.left - from.left}px`;
    copy.style.top = `${to.top - from.top}px`;
    return copy;
  };
  const go = (copy, options) => play(copy, { opacity: [1, 0] }, { ...options, fill: "both" }, () => copy.remove());
  const come = (here, options) => play(here, { opacity: [0, 1] }, options);

  const named = (within, selector, name, of) => [...within.querySelectorAll(selector)]
    .filter((one) => one.querySelector(name)?.textContent === of);

  // A row of Plan or of the panel: the drawing and the word of its state, then the ring.
  const row = (old, here) => {
    if (!inSight(here)) return;
    ring(here);
    const [was, now] = [old, here].map((one) => one?.querySelector(".row"));
    if (was && !calm.matches) {
      // The row of before gives its colours; only its state is seen.
      const block = document.createElement("div");
      block.className = was.className;
      block.append(...was.cloneNode(true).childNodes);
      const copy = ghost(block, now, here, null);
      copy.style.visibility = "hidden";
      copy.style.pointerEvents = "none";
      copy.querySelector(".state").style.visibility = "visible";
      go(copy);
      come(now.querySelector(".state"));
    }
  };

  // A lot's card: its new segments push the old ones out, its drawing and its sentence, then the ring.
  const card = (old, here) => {
    if (!inSight(here)) return;
    if (old && !calm.matches) {
      const [was, now] = [old, here].map((one) => [...one.querySelectorAll(".strip > i")]);
      if (was.length === now.length) {
        now.forEach((segment, at) => {
          if (segment.className === was[at].className || /\bn\d/.test(segment.className)) return;
          const copy = ghost(was[at], segment, segment.parentNode, segment);
          play(segment, { transform: ["scaleX(0)", "none"], transformOrigin: ["left", "left"] });
          play(copy, { transform: ["none", "scaleX(0)"], transformOrigin: ["right", "right"] }, { fill: "both" }, () => copy.remove());
        });
      }
      const [before, after] = [old, here].map((one) => one.querySelector(".is"));
      if (old.className.split(" ")[1] !== here.className.split(" ")[1]) {
        const copy = ghost(before, after, here, after.nextSibling);
        // The card gives its drawing the colour of the state it now has.
        copy.querySelector(".i").style.stroke = `var(--${old.className.split(" ")[1]})`;
        go(copy);
        come(after);
      }
    }
    ring(here);
  };

  // The links of a lot now delivered turn solid once its card has played.
  const links = (old, here) => {
    const delay = parseFloat(token("--dur-3"));
    here.querySelectorAll(".links path.met:not(.far)").forEach((path) => {
      const was = old.querySelector(
        `.links path.open[data-from="${path.dataset.from}"][data-to="${path.dataset.to}"]`,
      );
      if (!was || !inSight(path) || was.getAttribute("d") !== path.getAttribute("d")) return;
      const copy = document.importNode(was, true);
      path.before(copy);
      go(copy, { delay });
      come(path, { delay });
    });
  };

  // One more sheet delivered: it comes down, with what stands on it. The last one is celebrated.
  const pile = (old, here) => {
    const cycle = here.querySelector(".cycle");
    if (!cycle || !inSight(cycle)) return;
    if (cycle.querySelector(".all")) {
      if (old.querySelector(".cycle .all") || celebrated.has(cycleOf(here))) return;
      celebrated.add(cycleOf(here));
      cycle.classList.add("celebrate");
      const ends = cycle.getAnimations({ subtree: true }).map((one) => one.finished);
      Promise.allSettled(ends).then(() => cycle.classList.remove("celebrate"));
      return;
    }
    const [was, now] = [old, here].map((one) => [...one.querySelectorAll(".stack > .done .sheet")]);
    if (now.length <= was.length) return;
    const above = [...here.querySelectorAll(".stack > .done ~ g")];
    [...now.slice(was.length), ...above].forEach((sheet) => {
      play(sheet, { transform: ["translateY(-14px)", "none"] });
    });
  };

  const lane = (old, here) => {
    here.querySelectorAll(".at-work").forEach((dot) => {
      const name = dot.parentNode.textContent;
      const was = named(old, ".lane", ".lane-name", name)[0];
      if (was?.querySelector(".at-work") || !inSight(dot)) return;
      play(dot, { opacity: [1, .35, 1] }, { duration: BREATH });
    });
  };

  return {
    // What moves now ends before the next answer is put in the page; the clock of the Guide's "Play" has no end.
    rest: () => Promise.allSettled(document.getAnimations()
      .filter((one) => one.effect.getComputedTiming().endTime !== Infinity).map((one) => one.finished)),
    // `old` is what the command said before; `idents` changed state, `needs` are the new ones.
    show: (old, { idents, needs }) => {
      const section = main.querySelector(":scope > .shown");
      const finished = main.querySelector(".cycle .all");
      if (finished && section.id !== "overview") celebrated.add(cycleOf(main));
      if (document.hidden) return;
      const front = dialog.open ? dialog : section;
      const cards = new Set();
      idents.forEach((ident) => {
        const [was] = named(old, ".row-item", ".id", ident);
        named(front, ".row-item", ".id", ident).forEach((one) => row(was, one));
        named(front, ".item", ".key", ident).forEach(ring);
        named(front, ".work-table tr", "th", ident).forEach(ring);
        named(main, ".row-item", ".id", ident).forEach((one) => {
          const block = one.closest(".plan-lot").id;
          const link = block && section.querySelector(`.lot a[href="#${CSS.escape(block)}"]`);
          if (link) cards.add(link.closest(".lot"));
        });
      });
      if (dialog.open) return;
      cards.forEach((one) => card(named(old, ".lot[data-lot]", ".key", one.querySelector(".key").textContent)[0], one));
      section.querySelectorAll(".needs > li").forEach((one) => {
        if (needs.includes(one.textContent)) ring(one);
      });
      if (calm.matches) return;
      if (idents.length) links(old, section);
      if (section.id === "overview" && idents.length) pile(old, section);
      if (section.id === "who") lane(old, section);
    },
  };
})();
