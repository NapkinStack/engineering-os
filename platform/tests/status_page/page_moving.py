"""What the tests of the gestures' motion read: what moves, held at its start, and a page to move."""

from dataclasses import replace

import page_builders as build
from page_serving import State, having, page

from napkinstack.status_page.model import Page

# Held at its start as soon as the gesture made it, so a slow machine misses none of it.
HOLD = """
  const hold = () => document.getAnimations().forEach(a => a.pause());
  ['DOMContentLoaded', 'click', 'keydown'].forEach(one => addEventListener(one, hold));
  addEventListener('close', hold, true);
  if (document.startViewTransition) {
    const start = document.startViewTransition.bind(document);
    document.startViewTransition = (change) => {
      const made = start(change);
      made.ready.then(() => { hold(); window.faded = true; }, () => {});
      return made;
    };
  }
  null;  // Playwright would call the function a script ends on.
"""
# Held as the script makes it: the first display may be over before the page says it is read.
AT_ONCE = """
  const animate = Element.prototype.animate;
  Element.prototype.animate = function (...all) {
    const one = animate.apply(this, all); one.pause(); return one;
  };
  null;
"""
# [what, pseudo-element, how, end], of all that moves just now.
MOVING = """document.getAnimations().map(a => {
  const t = a.effect.getComputedTiming(), e = a.effect.target, pseudo = a.effect.pseudoElement;
  const how = a.transitionProperty || a.animationName || Object.keys(a.effect.getKeyframes()[0])
    .filter(k => !['offset', 'easing', 'composite', 'computedOffset'].includes(k)).sort().join();
  return [e.getAttribute('class') || e.tagName, pseudo, how, t.delay + t.duration];
})"""
ENDED = (
    "Promise.all(document.getAnimations().map(a => (a.finish(), a.finished.catch(() => {}))))"
    ".then(() => new Promise(requestAnimationFrame)).then(() => null)"
)


def whole() -> Page:
    """Fifteen deliverables in three lots, one column of the map each, some of them delivered."""
    base = page(15)
    lots = tuple(
        build.lot(lot.id, lot.deliverables, (f"L{at - 1}",) if at else (), name=lot.name)
        for at, lot in enumerate(base.lots)
    )
    states = {f"D{no}": State.DONE for no in (1, 2, 3)} | {"D4": State.REVIEW, "D5": State.PROGRESS}
    return having(replace(base, lots=lots), **states)
