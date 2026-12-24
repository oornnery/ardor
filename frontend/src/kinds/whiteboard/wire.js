// Whiteboard: the change as it travels. Python holds a copy of the board (`el._base`, the last list it sent). The page
// sends `order` (the ids; null when nothing was added, removed or moved), `shapes` (whole when new, only the fields that
// changed for the others), `gone` (the ids it removed) and `again` (the new ones a change on its way already has: told
// again in case that one fails, and left out when the app took it and did not keep the shape). A change that does not fit one request (`limits.body`) goes in
// several, each a valid board. Each waits in `el._waiting` under a name `n` until Python says it took it. Called by
// sync.js.

const WB_ENVELOPE = 200; // bytes of an event around its data
const WB_WAITING_MAX = 20; // changes kept while Python has not taken them
const WB_FIELDS = [
  "type",
  "x",
  "y",
  "w",
  "h",
  "points",
  "text",
  "color",
  "fill",
  "src",
  "start",
  "end",
  "group",
  "embed",
  "locked",
  "hidden",
];

const wbBytes = (value) => new TextEncoder().encode(JSON.stringify(value)).length;

/** The same field on two wire shapes: `src` is one string (equal by identity is quick), points compare by value. */
function wbSameField(key, a, b) {
  if (key !== "points") return a[key] === b[key];
  return (
    a.points === b.points ||
    (a.points.length === b.points.length &&
      a.points.every((p, i) => p[0] === b.points[i][0] && p[1] === b.points[i][1]))
  );
}

const wbSameShape = (a, b) => a === b || (a.id === b.id && WB_FIELDS.every((key) => wbSameField(key, a, b)));
const wbSameList = (a, b) => a.length === b.length && a.every((s, i) => wbSameShape(s, b[i]));

/** What Python needs to know about `s`: all of it when new, else the fields that differ from `old` or from a change on
 *  its way (`told`, patches of `s`); `null` when none. */
function wbPatch(old, s, told = []) {
  if (!old) return s;
  const patch = { id: s.id };
  for (const key of WB_FIELDS) {
    const same = wbSameField(key, old, s) && told.every((p) => !(key in p) || wbSameField(key, p, s));
    if (!same) patch[key] = s[key];
  }
  return Object.keys(patch).length > 1 ? patch : null;
}

const wbWhole = (patch) => Object.keys(patch).length > WB_FIELDS.length;

/** The change from `base` (what Python holds) and the changes `waiting` to reach it, to the board `wire`; `null` when
 *  there is none. */
function wbDelta(base, wire, waiting = []) {
  const now = new Set(wire.map((s) => s.id));
  const told = new Map(); // id -> its patches on the way
  for (const p of waiting.flatMap((w) => w.shapes)) told.set(p.id, [...(told.get(p.id) || []), p]);
  const dropped = new Set(waiting.flatMap((w) => w.gone));
  const shapes = wire.map((s) => wbPatch(dropped.has(s.id) ? null : base.get(s.id), s, told.get(s.id))).filter(Boolean);
  const added = [...told].filter(([, patches]) => patches.some(wbWhole)).map(([id]) => id);
  const gone = [...new Set([...base.keys(), ...added])].filter((id) => !now.has(id));
  const again = added.filter((id) => now.has(id) && !base.has(id) && !dropped.has(id));
  const orders = [[...base.keys()], ...waiting.map((w) => w.order).filter(Boolean)];
  const order = [...now];
  const moved = orders.some((ids) => ids.join() !== order.join());
  return shapes.length || moved ? { order: moved ? order : null, shapes, gone, again } : null;
}

/** The changes to send for the board `wire`: none, one, or several when one request cannot hold it. */
function wbPlan(base, wire, limits, waiting) {
  const change = wbDelta(base, wire, waiting);
  if (!change) return [];
  const { order, gone, again } = change;
  const room = limits.body - WB_ENVELOPE - wbBytes(order) - wbBytes(gone) - wbBytes(again);
  const parts = [[]];
  let used = 0;
  for (const patch of change.shapes) {
    const size = wbBytes(patch) + 1; // and the comma
    if (used && used + size > room) {
      parts.push([]);
      used = 0;
    }
    parts.at(-1).push(patch);
    used += size;
  }
  const held = new Set(base.keys());
  return parts.map((shapes, i) => {
    for (const { id } of shapes) held.add(id);
    const last = i === parts.length - 1; // the last one is the whole board
    return { order: order && (last ? order : order.filter((id) => held.has(id))), shapes, gone, again };
  });
}

/** `list` with `changes` over it, in order. What the app removed stays out and what it added stays in: same rules as
 *  `_late` in components/whiteboard/whiteboard.py, so both sides reach the same board. */
function wbOver(list, changes) {
  return changes.reduce((held, change) => {
    const by = new Map(held.map((s) => [s.id, s]));
    for (const patch of change.shapes) {
      const s = by.get(patch.id);
      if (s) by.set(patch.id, { ...s, ...patch });
      else if (change.order && wbWhole(patch) && !change.again.includes(patch.id)) by.set(patch.id, patch);
    }
    return change.order ? UI.blocksMerge.blocksLateOrder(held, by, change) : [...by.values()];
  }, list);
}

/** Sends the changes one after the other: the next goes when the last arrived. */
function wbSend(el, changes) {
  const id = el._node.id;
  const named = changes.map((data) => ({ n: Math.random().toString(36).slice(2), data }));
  el._waiting.push(...named);
  el._waiting.splice(0, Math.max(0, el._waiting.length - WB_WAITING_MAX));
  const run = async () => {
    for (const { n, data } of named) await UI.emit(id, "change", { n, ...data });
  };
  el._out = el._out ? el._out.then(run, run) : run();
  const last = el._out;
  last.then(
    () => el._out === last && (el._out = null),
    () => el._out === last && (el._out = null),
  );
}

UI.wb = Object.assign(UI.wb ?? {}, { delta: wbDelta, plan: wbPlan, over: wbOver, send: wbSend, sameList: wbSameList });
