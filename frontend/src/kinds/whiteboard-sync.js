// Whiteboard: the shape list as data. The wire shape, the undo history and the exchange with Python (send on
// release, adopt what Python returns; the change itself is built in whiteboard-wire.js). Called by whiteboard.js and
// whiteboard-tools.js.

const WB_DEBOUNCE = 250; // ms between releasing the pointer and sending the list to Python
const WB_HISTORY = 100; // steps kept for undo

const wbClamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));

/** The shape as Python receives it: rounded numbers and within the limit. */
function wbWire(s) {
  const n = (v) => wbClamp(UI.wb.round(Number(v) || 0), -UI.wb.maxCoord, UI.wb.maxCoord);
  return {
    id: s.id,
    type: s.type,
    x: n(s.x),
    y: n(s.y),
    w: n(s.w),
    h: n(s.h),
    points: (s.points || []).map(([px, py]) => [n(px), n(py)]),
    text: s.text || "",
    color: s.color || "default",
    fill: !!s.fill,
    src: s.src || "",
    start: s.start || "",
    end: s.end || "",
    group: s.group || "",
    embed: s.embed || "",
    locked: !!s.locked,
    hidden: !!s.hidden,
  };
}

const wbSame = (a, b) => a === b || (a.length === b.length && a.every((s, i) => s === b[i]));
const wbShapes = (list) => (list || []).map(wbWire);
const wbBaseOf = (list) => new Map(list.map((s) => [s.id, s]));

function wbFlush(el) {
  clearTimeout(el._timer);
  el._timer = 0;
  if (!el._node || el._held) return; // a Python value is waiting to be adopted: do not cover it with the old list
  UI.wb.send(el, UI.wb.plan(el._base, el._shapes.map(wbWire), el._p.limits));
}

/** End of gesture, of edit or loss of focus: adopts the Python value that was waiting, or sends what is pending. */
function wbSync(el) {
  wbSettle(el);
  if (el._timer) wbFlush(el);
}

function wbChanged(el) {
  clearTimeout(el._timer);
  el._timer = setTimeout(() => wbFlush(el), WB_DEBOUNCE);
  wbView(el);
}

/** Closes a change: `before` (the list from before) becomes an undo step. */
function wbRecord(el, before) {
  if (wbSame(before, el._shapes)) return;
  el._undo.push(before);
  if (el._undo.length > WB_HISTORY) el._undo.shift();
  el._redo = [];
  wbChanged(el);
}

function wbStep(el, from, to) {
  if (!from.length) return;
  to.push(el._shapes);
  el._shapes = from.pop();
  wbRender(el);
  wbChanged(el);
}

/**
 * Python returned `shapes`: the echo of what the page sent neither repaints nor loses the selection. A different value is
 * Python's and wins over the local edit; if a gesture or edit is in progress, waits for the end (`wbSettle`).
 */
function wbAdopt(el, value) {
  const incoming = wbShapes(value);
  el._base = wbBaseOf(incoming); // what Python holds now: the next change is told against it
  const at = el._sent.findIndex((list) => UI.wb.sameList(list, incoming));
  if (at >= 0) el._sent.splice(0, at + 1);
  else {
    el._held = incoming;
    wbSettle(el);
  }
  return true;
}

function wbSettle(el) {
  if (!el._held || el._busy || el._edit) return;
  const incoming = el._held;
  el._held = null;
  clearTimeout(el._timer); // the pending local change loses to Python's value
  el._timer = 0;
  el._sent = [incoming];
  if (UI.wb.sameList(incoming, el._shapes.map(wbWire))) return;
  el._undo.push(el._shapes);
  el._redo = [];
  el._shapes = incoming;
  wbRender(el);
}

UI.wb = Object.assign(UI.wb ?? {}, {
  sync: wbSync,
  record: wbRecord,
  step: wbStep,
  adopt: wbAdopt,
  start: (el) => {
    el._sent = [el._shapes.map(wbWire)];
    el._base = wbBaseOf(el._sent[0]);
  },
});
