// Whiteboard: connectors. A line or an arrow can attach its ends to shapes (`start` and `end` hold the id); the
// end then sits on the border of the shape, toward the other end, and follows it. Also the moves that go with
// that: a shape moving takes its connectors and the shapes inside a frame along. Mirrors
// components/whiteboard_connect.py.

const WB_SNAP = 10; // screen px around a shape where a dragged end attaches to it
const WB_NO_ANCHOR = new Set(["line", "arrow", "pen"]); // an end cannot attach to these
const WB_NO_SNAP = new Set([...WB_NO_ANCHOR, "frame"]); // nor does a dragged end snap to these (a frame is a backdrop)
const WB_NORMS = { ellipse: Math.hypot, diamond: (u, v) => u + v }; // the other shapes are boxes: max(u, v)
const WB_MOVED = 0.001; // a connector that moved less than this has not moved

const wbIsLinear = (s) => s.type === "line" || s.type === "arrow";
const wbCenter = (s) => {
  const b = UI.wb.box(s);
  return { x: b.x + b.w / 2, y: b.y + b.h / 2 };
};

/** The point of the border of `s` on the line from its centre to `t` (`t` itself when it is inside). */
function wbAnchor(s, t) {
  const b = UI.wb.box(s);
  const c = wbCenter(s);
  const norm = (WB_NORMS[s.type] || Math.max)(
    Math.abs(t.x - c.x) / Math.max(b.w / 2, 0.5),
    Math.abs(t.y - c.y) / Math.max(b.h / 2, 0.5),
  );
  const k = norm > 1 ? 1 / norm : 1;
  return { x: UI.wb.round(c.x + (t.x - c.x) * k), y: UI.wb.round(c.y + (t.y - c.y) * k) };
}

/** The connector with its ends where the shapes it points at put them (the same object if nothing moved). */
function wbConnect(s, byId) {
  const pick = (id) => {
    const t = byId.get(id);
    return t && t !== s && !WB_NO_ANCHOR.has(t.type) ? t : null;
  };
  const [a, b] = [pick(s.start), pick(s.end)];
  const [p, q] = [
    { x: s.x, y: s.y },
    { x: s.x + s.w, y: s.y + s.h },
  ];
  const pa = a ? wbAnchor(a, b ? wbCenter(b) : q) : p;
  const pb = b ? wbAnchor(b, a ? wbCenter(a) : p) : q;
  const next = { ...s, start: a ? s.start : "", end: b ? s.end : "", x: pa.x, y: pa.y, w: pb.x - pa.x, h: pb.y - pa.y };
  const near = ["x", "y", "w", "h"].every((k) => Math.abs(next[k] - s[k]) < WB_MOVED);
  return near && next.start === s.start && next.end === s.end ? s : next;
}

/** The list with every attached end on its shape; same array if nothing changed. */
function wbFollow(list) {
  const byId = new Map(list.map((s) => [s.id, s]));
  const out = list.map((s) => (wbIsLinear(s) && (s.start || s.end) ? wbConnect(s, byId) : s));
  return out.some((s, i) => s !== list[i]) ? out : list;
}

/** The topmost shape a dragged end would attach to at the board point `p`. */
function wbShapeAt(list, p, margin, skip = "") {
  for (let i = list.length - 1; i >= 0; i--) {
    const s = list[i];
    if (s.hidden || s.id === skip || WB_NO_SNAP.has(s.type)) continue;
    const b = UI.wb.box(s);
    if (p.x >= b.x - margin && p.x <= b.x + b.w + margin && p.y >= b.y - margin && p.y <= b.y + b.h + margin) return s;
  }
  return null;
}

/** The ends of a line in screen px, for its handles. */
const wbEnds = (s, v) => ({
  start: { x: s.x * v.z + v.x, y: s.y * v.z + v.y },
  end: { x: (s.x + s.w) * v.z + v.x, y: (s.y + s.h) * v.z + v.y },
});

/** The ids that move with `ids`: the shapes whose centre is inside a frame that moves, unless locked. */
function wbMoveIds(list, ids) {
  const out = new Set(ids);
  for (const f of list.filter((s) => s.type === "frame" && ids.has(s.id))) {
    const b = UI.wb.box(f);
    for (const s of list) {
      const c = wbCenter(s);
      if (!s.locked && c.x >= b.x && c.x <= b.x + b.w && c.y >= b.y && c.y <= b.y + b.h) out.add(s.id);
    }
  }
  return out;
}

/** Moves `ids` by (dx, dy). A connector that moves without the shapes it is attached to lets go of them. */
function wbShift(list, ids, dx, dy) {
  return list.map((s) => {
    if (!ids.has(s.id)) return s;
    const next = { ...s, x: s.x + dx, y: s.y + dy };
    if (wbIsLinear(s))
      Object.assign(next, { start: ids.has(s.start) ? s.start : "", end: ids.has(s.end) ? s.end : "" });
    return next;
  });
}

/** The new end of the line `s` when its end `which` is dragged to `p` (the other end stays where it is). */
function wbWithEnd(s, which, p, id) {
  if (which === "end") return { ...s, end: id, w: p.x - s.x, h: p.y - s.y };
  return { ...s, start: id, x: p.x, y: p.y, w: s.x + s.w - p.x, h: s.y + s.h - p.y };
}

/** Drag of an end handle: the end follows the pointer and attaches to the shape it is over. */
function wbDragEnd(el, ev, which) {
  const before = el._shapes;
  const id = [...el._sel][0];
  wbGesture(
    el,
    ev,
    (e) => {
      const p = wbPoint(el, e);
      el._snap = wbShapeAt(el._shapes, p, WB_SNAP / el._view.z)?.id ?? "";
      el._shapes = before.map((s) => (s.id === id ? wbWithEnd(s, which, p, el._snap) : s));
      wbRender(el);
    },
    () => {
      el._snap = "";
      wbRender(el);
      UI.wb.record(el, before);
    },
  );
}

UI.wb = Object.assign(UI.wb ?? {}, {
  follow: wbFollow,
  shapeAt: wbShapeAt,
  ends: wbEnds,
  isLinear: wbIsLinear,
  moveIds: wbMoveIds,
  shift: wbShift,
  dragEnd: wbDragEnd,
  snap: WB_SNAP,
});
