// What a reader sees of the elements a selector names, as words: `look([[selector, fact names], ...])`.
// A length is in px. A colour, a mix with the card or a shadow is said by the name of its token.
(() => {
  const TOKENS = "page card sunk ink soft line edge link dot shadow-veil"
    + " done review progress waiting free deferred";
  const names = new Map();
  // The names in the theme of the moment.
  const learn = () => {
    const probe = document.body.appendChild(document.createElement("i"));
    const one = (property, value, name) => {
      probe.style[property] = value;
      names.set(getComputedStyle(probe)[property], name);
      probe.style[property] = "";
    };
    names.clear();
    for (const token of TOKENS.split(" ")) {
      one("backgroundColor", `var(--${token})`, token);
      for (const part of [12, 13, 25, 55]) {
        const mixed = `color-mix(in srgb, var(--${token}) ${part}%, var(--card))`;
        one("backgroundColor", mixed, `${token}/${part}`);
      }
    }
    for (const shadow of ["lift", "high"]) one("boxShadow", `var(--shadow-${shadow})`, shadow);
    names.set("rgba(0, 0, 0, 0)", "none");
    probe.remove();
  };
  const named = (value) => names.get(value) ?? value.replaceAll(" ", "");
  const px = (value) => Math.round((parseFloat(value) || 0) * 10) / 10;

  // The box of an element, of a piece of text or of a pseudo-element placed in its element.
  const box = (node, style) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const range = document.createRange();
      range.selectNodeContents(node);
      return range.getBoundingClientRect();
    }
    const own = node.getBoundingClientRect();
    if (!style) return own;
    const placed = style.position !== "static", holds = getComputedStyle(node).position !== "static";
    const around = placed && !holds ? node.offsetParent ?? document.body : node;
    const from = around.getBoundingClientRect();
    const left = from.left + around.clientLeft + (placed ? px(style.left) + px(style.marginLeft) : 0);
    const top = from.top + around.clientTop + (placed ? px(style.top) + px(style.marginTop) : 0);
    const wide = px(style.width), high = px(style.height);
    return { left, top, width: wide, height: high, right: left + wide, bottom: top + high };
  };
  const first = (node) => {
    const range = document.createRange();
    range.selectNodeContents(node);
    return range.getClientRects()[0];
  };
  const drawn = (node) => {
    if (node.nodeType === Node.TEXT_NODE) return node.data.trim() !== "" && box(node).width > 0;
    if (node.nodeType !== Node.ELEMENT_NODE) return false;
    if (node.closest("symbol")) return true;
    return node.checkVisibility() && !node.matches(".sr, .hatching")
      && (box(node).width > 0 || box(node).height > 0);
  };
  const before = (node) => {
    let one = node.previousSibling;
    while (one && !drawn(one)) one = one.previousSibling;
    return one ?? node;
  };
  const middle = (rect) => (rect.top + rect.bottom) / 2;
  const edge = (s, side) => {
    const [wide, style, colour] = ["Width", "Style", "Color"].map((part) => s[`border${side}${part}`]);
    return `${px(wide)} ${style} ${named(colour)}`;
  };
  // The numbers of a transform: two of its turn, two of its size, two of its move.
  const matrix = (s) => s.transform === "none"
    ? [1, 0, 0, 1, 0, 0]
    : s.transform.slice(7, -1).split(",").map(Number);
  // From the edges of one box to another inside it: left, top, right, bottom.
  const from = (r, out) =>
    [r.left - out.left, r.top - out.top, out.right - r.right, out.bottom - r.bottom].map(px).join(" ");

  const FACTS = {
    text: (e, s) => `${px(s.fontSize)}/${px(s.lineHeight)} ${s.fontWeight} ${named(s.color)}`
      + (/mono/i.test(s.fontFamily) ? " mono" : "")
      + (s.letterSpacing === "normal" ? "" : ` ${px(s.letterSpacing)}`)
      + (s.textDecorationLine === "none" ? "" : ` ${s.textDecorationLine}-${s.textDecorationStyle}`),
    // Its distances to the four edges of the nearest `.name`: left, top, right, bottom.
    in: (e, s, r, name, pseudo) => {
      const around = box((pseudo ? e : e.parentElement).closest(name) ?? document.querySelector(name));
      return from(r, around);
    },
    figures: (e, s) => s.fontVariantNumeric,
    below: (e, s, r) => px(r.top - box(before(e)).bottom),
    beside: (e, s, r) => px(r.left - box(before(e)).right),
    // How far the middle of what it holds is from the middle of the nearest `.name`.
    off: (e, s, r, name, pseudo) => {
      const held = document.createRange();
      held.selectNodeContents(e);
      const around = (pseudo ? e : e.parentElement).closest(name);
      return px(middle(pseudo ? r : held.getBoundingClientRect()) - middle(box(around)));
    },
    // The room between it and `.name`, above or under it.
    near: (e, s, r, name) => {
      const other = box(document.querySelector(name));
      return px(Math.max(r.top - other.bottom, other.top - r.bottom));
    },
    // From the one before it, on its line or above it.
    after: (e, s, r) => {
      const last = box(before(e));
      return px(r.left >= last.right - 1 ? r.left - last.right : r.top - last.bottom);
    },
    // Between its first two parts, and how level they stand.
    gap: (e) => {
      const [one, two] = [...e.childNodes].filter(drawn).map((part) => box(part));
      return two ? `${px(two.left - one.right)} ${px(middle(two) - middle(one))}` : "none";
    },
    // From its edges to what it holds.
    pad: (e, s, r) => {
      const range = document.createRange();
      range.selectNodeContents(e);
      return from(range.getBoundingClientRect(), r);
    },
    // Where its first word starts, and how level it stands with the first line of its title.
    starts: (e, s, r) => px(first(e).left - r.left),
    even: (e) => px(middle(first(e)) - middle(first(e.parentElement.querySelector(".title")))),
    // From the edges of the window, without the room of a scrollbar.
    window: (e, s, r) => [r.left, r.top, document.documentElement.getBoundingClientRect().right - r.right, innerHeight - r.bottom].map(px).join(" "),
    cut: (e, s) => (e.scrollWidth <= e.clientWidth + 1 ? "whole" : `${s.overflowX} ${s.textOverflow}`),
    bullet: (e, s) => (s.display === "list-item" || !e.matches("li, summary") ? s.listStyleType : "none"),
    size: (e, s, r) => `${px(r.width)} ${px(r.height)}`,
    lines: (e, s, r) => Math.round(r.height / parseFloat(s.lineHeight)),
    line: (e, s) => edge(s, "Top"),
    under: (e, s) => edge(s, "Bottom"),
    on: (e, s) => named(s.backgroundColor) + (s.backgroundImage === "none" ? "" : " drawn"),
    round: (e, s, r) => Math.min(px(s.borderTopLeftRadius), px(Math.min(r.width, r.height) / 2)),
    shadow: (e, s) => names.get(s.boxShadow) ?? s.boxShadow.replace(/rgba?\([^)]*\)/g, named),
    pen: (e, s) => `${named(s.stroke)} ${px(s.strokeWidth)} `
      + (s.strokeDasharray === "none" ? "" : "dashed ") + named(s.fill),
    // Where it is carried to: across, down.
    shift: (e, s) => matrix(s).slice(4).map(px).join(" "),
    nib: (e, s) => `${s.strokeLinecap} ${s.vectorEffect}`,
    turn: (e, s) => Math.round(Math.atan2(matrix(s)[1], matrix(s)[0]) * 180 / Math.PI),
    ring: (e, s) => `${px(s.outlineWidth)} ${s.outlineStyle} ${named(s.outlineColor)} ${px(s.outlineOffset)}`,
    align: (e, s) => s.textAlign,
    // The line drawn through or under its words.
    rule: (e, s) => `${s.textDecorationLine} ${s.textDecorationStyle} `
      + `${px(s.textDecorationThickness)} ${px(s.textUnderlineOffset)}`,
    faint: (e, s) => s.opacity,
    cursor: (e, s) => s.cursor,
    scrolls: (e, s) => `${s.overflowX} ${s.overflowY}`,
    moves: (e, s) => `${s.animationName} ${s.transitionDuration}`,
    // How it is held, and over what.
    sticks: (e, s) => `${s.position} ${s.top} ${s.zIndex}`,
    shows: (e) => e.checkVisibility(),
  };

  // What each element the selector names and draws says of a fact, once each.
  const say = ([selector, facts]) => {
    const [, name, pseudo] = selector.match(/^(.*?)(::[a-z-]+)?$/);
    // A pseudo-element with no content, or not displayed, is not drawn, and its style would still answer.
    const there = (e) => {
      if (!/^::(before|after)$/.test(pseudo ?? "")) return true;
      const { content, display } = getComputedStyle(e, pseudo);
      return content !== "none" && display !== "none";
    };
    const found = [...document.querySelectorAll(name)].filter((e) => drawn(e) && there(e));
    const one = (e, fact) => {
      const s = getComputedStyle(e, pseudo), [key, ...rest] = fact.split(" ");
      return String(FACTS[key](e, s, box(e, pseudo && s), rest.join(" "), pseudo));
    };
    return facts.map((fact) => [...new Set(found.map((e) => one(e, fact)))]);
  };
  window.look = (rows) => { learn(); return rows.map(say); };
})();
