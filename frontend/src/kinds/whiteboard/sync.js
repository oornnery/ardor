// Whiteboard: the shape list as data. The wire shape, the undo history and the exchange with Python (send on
// release, adopt what Python returns; the change itself is built in wire.js). Called by whiteboard.js and
// tools.js.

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

/** The changes sent that Python had not taken when it made the last board. */
const wbGoing = (el) => el._waiting.map((w) => w.data);

function wbFlush(el) {
  if (el._held) return; // a board of Python waits for the end of the edit: this change goes then, over it (`wbSettle`)
  clearTimeout(el._timer);
  el._timer = 0;
  if (!el._node) return;
  el._told = el._shapes.map(wbWire);
  UI.wb.send(el, UI.wb.plan(el._base, el._told, el._p.limits, wbGoing(el)));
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

/** Python sent `shapes`. The echo of what the page sent neither repaints nor loses the selection. */
function wbAdopt(el, value) {
  el._held = wbShapes(value);
  el._base = wbBaseOf(el._held); // what Python holds now: the next change is told against it
  wbSettle(el);
  return true;
}

/** The board of Python replaces the one on the page, except for what Python had not seen when it made it: the changes on
 *  their way and the one not sent yet go over it. During a gesture or an edit it waits for the end. */
function wbSettle(el) {
  if (!el._held) return;
  const now = el._shapes.map(wbWire);
  const typed = UI.wb.delta(wbBaseOf(el._told), now);
  const next = UI.wb.follow(UI.wb.over(el._held, typed ? [...wbGoing(el), typed] : wbGoing(el))).map(wbWire);
  const same = UI.wb.sameList(next, now);
  if (!same && (el._busy || el._edit)) return;
  el._held = null;
  if (same) return;
  el._undo.push(el._shapes);
  el._redo = [];
  el._shapes = next;
  wbRender(el);
  if (typed) wbFlush(el);
  else el._told = next;
}

UI.wb = Object.assign(UI.wb ?? {}, {
  sync: wbSync,
  record: wbRecord,
  step: wbStep,
  adopt: wbAdopt,
  took: (el, n) => UI.blocksMerge.blocksTook(el, n),
  start: (el) => {
    el._waiting = [];
    el._base = wbBaseOf(el._shapes.map(wbWire));
    // the board as last told to Python, or got from it, drawn: the page moving a connector to its shapes is no edit
    el._told = UI.wb.follow(el._shapes).map(wbWire);
  },
});
