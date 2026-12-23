// What every reordering component shares: following a press until it is a drag, and saying what happened.

const DRAG_HOLD = 300; // ms a finger rests before it drags; shorter than the browser's own long press
const DRAG_SLOP = 4; // px before a press becomes a drag; below it, it stays a click

/**
 * Follows the press `ev`. `start()` runs once it is a drag, `move(e)` with the last pointer event, also when the page
 * scrolls under a still pointer, and `end(dropped)` at the release, only if it was a drag. No native drag: it freezes Qt.
 */
function dragTrack(ev, { start, move, end }) {
  let last = ev;
  let moving = false;
  const onMove = (e) => {
    if (e.type !== "scroll") last = e;
    if (!moving) {
      if (Math.hypot(last.clientX - ev.clientX, last.clientY - ev.clientY) < DRAG_SLOP) return;
      moving = true;
      start();
    }
    move(last);
  };
  const stop = (e) => {
    document.removeEventListener("pointermove", onMove);
    document.removeEventListener("scroll", onMove, true);
    document.removeEventListener("pointerup", stop);
    document.removeEventListener("pointercancel", stop);
    if (moving) end(e.type === "pointerup");
  };
  document.addEventListener("pointermove", onMove);
  document.addEventListener("scroll", onMove, true);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

/**
 * `begin(ev)` on each press of `el`: at once for a mouse, and for a finger or pen only once it is held still, so that a
 * swipe that starts on `el` scrolls. From then on `begin` follows the pointer as usual and the page stays put.
 */
function dragPress(el, begin) {
  let held = false;
  const keep = (ev) => held && ev.cancelable && ev.preventDefault();
  el.addEventListener("touchmove", keep, { passive: false }); // the scroll the browser would start
  el.addEventListener("contextmenu", (ev) => held && ev.preventDefault()); // what a long press opens on Android
  el.addEventListener("pointerdown", (ev) => {
    if (ev.pointerType !== "touch" && ev.pointerType !== "pen") return begin(ev);
    const timer = setTimeout(() => {
      if (!el.isConnected) return stop(); // a patch took it away while the finger rested
      held = true;
      el.classList.add("held");
      begin(ev);
    }, DRAG_HOLD);
    const moved = (e) => !held && Math.hypot(e.clientX - ev.clientX, e.clientY - ev.clientY) >= DRAG_SLOP * 2 && stop();
    const stop = () => {
      clearTimeout(timer);
      held = false;
      el.classList.remove("held");
      for (const type of ["pointerup", "pointercancel"]) document.removeEventListener(type, stop);
      document.removeEventListener("pointermove", moved);
    };
    document.addEventListener("pointermove", moved);
    document.addEventListener("pointerup", stop);
    document.addEventListener("pointercancel", stop);
  });
}

/** A region only screen readers get; `mode` is `polite` or `assertive`. */
function liveRegion(mode) {
  const live = UI.h("div", "ui-live");
  live.setAttribute("aria-live", mode);
  live.setAttribute("aria-atomic", "true");
  return live;
}

function liveSay(el, text) {
  el._live.textContent = "";
  // text equal to the previous one is only read again if the node changes
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

UI.drag = { track: dragTrack, press: dragPress, region: liveRegion, say: liveSay };
