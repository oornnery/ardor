// Whiteboard: the change as it travels. Python holds a copy of the board (`el._base`, the last list it sent or
// returned). The page sends the ids in order, the shapes that are new and, for the others, only the fields that
// changed. A change that does not fit one request (`limits.body`) goes in several, each a valid board. Called by
// whiteboard-sync.js.

const WB_ENVELOPE = 200; // bytes of an event around its data
const WB_SENT_MAX = 8; // sent lists still waiting for Python's echo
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

/** What Python needs to know about `s`: all of it when new, the fields that changed otherwise, `null` when none. */
function wbPatch(old, s) {
  if (!old) return s;
  const patch = { id: s.id };
  for (const key of WB_FIELDS) if (!wbSameField(key, old, s)) patch[key] = s[key];
  return Object.keys(patch).length > 1 ? patch : null;
}

/** The sends for the board `wire`, told against `base`: `{data, after}` each, `after` being the list Python holds then. */
function wbPlan(base, wire, limits) {
  const order = wire.map((s) => s.id);
  const patches = wire.map((s) => wbPatch(base.get(s.id), s)).filter(Boolean);
  if (!patches.length && order.join() === [...base.keys()].join()) return [];
  const room = limits.body - WB_ENVELOPE - wbBytes(order);
  const parts = [[]];
  let used = 0;
  for (const patch of patches) {
    const size = wbBytes(patch) + 1; // and the comma
    if (used && used + size > room) {
      parts.push([]);
      used = 0;
    }
    parts.at(-1).push(patch);
    used += size;
  }
  const now = new Map(wire.map((s) => [s.id, s]));
  const held = new Map(base);
  return parts.map((shapes, i) => {
    for (const { id } of shapes) held.set(id, now.get(id));
    const ids = i === parts.length - 1 ? order : order.filter((id) => held.has(id)); // the last one is the whole board
    return { data: { order: ids, shapes }, after: ids.map((id) => held.get(id)) };
  });
}

/** Sends the parts one after the other (the next goes when the last arrived) and notes what each should echo. */
function wbSend(el, parts) {
  const id = el._node.id;
  el._sent.push(...parts.map((part) => part.after));
  el._sent.splice(0, Math.max(0, el._sent.length - WB_SENT_MAX));
  const run = async () => {
    for (const { data } of parts) await UI.emit(id, "change", data);
  };
  el._out = el._out ? el._out.then(run) : run();
  const last = el._out;
  last.then(
    () => el._out === last && (el._out = null),
    () => el._out === last && (el._out = null),
  );
}

UI.wb = Object.assign(UI.wb ?? {}, { plan: wbPlan, send: wbSend, sameList: wbSameList });
