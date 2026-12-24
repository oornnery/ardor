// Whiteboard: what the user does to the selection. Selection, tool and style, delete, duplicate, move by key,
// text editing in place and the keyboard. Called by whiteboard.js.

const WB_NUDGE = 1;
const WB_NUDGE_BIG = 10;
const WB_COPY_OFFSET = 16; // offset of Ctrl+D
const WB_MAX_TEXT = 2000;
const WB_FONT = 14; // px of the shapes' text (at 100% zoom)
const WB_EDITABLE = new Set(["rect", "ellipse", "diamond", "text", "note", "frame", "markdown", "file"]);
const WB_PLAIN = new Set(["text", "frame", "markdown"]); // edited left aligned, without a frame of padding

/** The ids of the selection that can be changed (the locked ones stay out). */
const wbOwn = (el) => new Set(el._shapes.filter((s) => el._sel.has(s.id) && !s.locked).map((s) => s.id));

// ---------------------------------------------------------------- selection, tool and style

function wbSelect(el, ids) {
  el._sel = UI.wb.expand(el._shapes, ids); // a group is selected whole
  for (const g of el._world.children) g.setAttribute("aria-pressed", el._sel.has(g.dataset.sid) ? "true" : "false");
  const first = el._shapes.find((s) => el._sel.has(s.id));
  if (first && el._sel.size === 1) Object.assign(el, { _color: first.color, _fill: first.fill });
  wbPalette(el);
  wbSelBox(el);
  UI.wb.layers(el);
}

function wbSetTool(el, tool) {
  el._tool = tool;
  el._svg.dataset.tool = tool;
  for (const [name, btn] of Object.entries(el._toolBtns)) btn.setAttribute("aria-pressed", String(name === tool));
  wbSelBox(el);
}

function wbPalette(el) {
  for (const [name, btn] of Object.entries(el._colorBtns)) btn.setAttribute("aria-pressed", String(name === el._color));
  el._fillBtn.setAttribute("aria-pressed", String(el._fill));
}

function wbStyle(el, patch) {
  Object.assign(el, patch);
  wbPalette(el);
  const own = wbOwn(el);
  if (!own.size || el._p.readonly) return;
  const before = el._shapes;
  const props = { ...(patch._color && { color: patch._color }), ...("_fill" in patch && { fill: patch._fill }) };
  el._shapes = before.map((s) => (own.has(s.id) ? { ...s, ...props } : s));
  wbRender(el);
  UI.wb.record(el, before);
}

function wbDelete(el) {
  const own = wbOwn(el);
  if (!own.size) return;
  const before = el._shapes;
  el._shapes = before.filter((s) => !own.has(s.id)); // the connectors attached to them are freed by wbRender
  wbRender(el);
  UI.wb.record(el, before);
}

function wbDuplicate(el) {
  const before = el._shapes;
  const own = wbOwn(el);
  const picked = before.filter((s) => own.has(s.id)).slice(0, Math.max(UI.wb.maxShapes - before.length, 0));
  const ids = new Map(picked.map((s) => [s.id, UI.wb.id()]));
  const groups = new Map(picked.filter((s) => s.group).map((s) => [s.group, UI.wb.id()]));
  const copies = picked.map((s) => ({
    ...s,
    id: ids.get(s.id),
    x: s.x + WB_COPY_OFFSET,
    y: s.y + WB_COPY_OFFSET,
    points: s.points.map((p) => [...p]),
    group: groups.get(s.group) || "",
    start: ids.get(s.start) || "", // an end stays attached only to a shape that was copied too
    end: ids.get(s.end) || "",
  }));
  const points = copies.flatMap((c) => c.points);
  if (!copies.length || wbPointsFull(before, points) || UI.wb.srcFull(el, before, copies)) return;
  el._shapes = [...before, ...copies];
  wbRender(el);
  wbSelect(el, new Set(copies.map((s) => s.id)));
  UI.wb.record(el, before);
}

function wbNudge(el, dx, dy) {
  const before = el._shapes;
  el._shapes = UI.wb.shift(before, UI.wb.moveIds(before, wbOwn(el)), dx, dy);
  wbRender(el);
  UI.wb.record(el, before);
}

// ---------------------------------------------------------------- text editing

function wbEditLayout(el) {
  const s = el._shapes.find((x) => x.id === el._edit.id);
  const [v, ta] = [el._view, el._ta];
  const b = UI.wb.box(s);
  const [title, plain] = [s.type === "frame", WB_PLAIN.has(s.type)];
  const [top, height] = title ? [b.y - UI.wb.titleH, UI.wb.titleH] : [b.y, b.h];
  ta.style.left = `${b.x * v.z + v.x}px`;
  ta.style.top = `${top * v.z + v.y}px`;
  ta.style.width = `${Math.max(b.w * v.z, s.type === "text" ? 120 : 0)}px`;
  ta.style.height = `${Math.max(height * v.z, s.type === "text" ? 28 : 0)}px`;
  ta.style.fontSize = `${WB_FONT * v.z}px`;
  ta.classList.toggle("ui-wb-ta-plain", plain);
  ta.classList.toggle("ui-wb-ta-box", plain && s.type !== "text" && !title);
}

function wbEditStart(el, id, before = el._shapes) {
  const s = el._shapes.find((x) => x.id === id);
  if (!s || s.locked || !WB_EDITABLE.has(s.type) || el._p.readonly) return;
  el._edit = { id, before };
  el._ta.value = s.text;
  el._ta.hidden = false;
  wbRender(el);
  wbEditLayout(el);
  el._ta.focus();
  el._ta.select();
}

function wbEditEnd(el) {
  const edit = el._edit;
  if (!edit) return;
  el._edit = null;
  el._ta.hidden = true;
  const text = el._ta.value.slice(0, WB_MAX_TEXT);
  const keep = text.trim() !== "" || el._shapes.find((s) => s.id === edit.id)?.type !== "text";
  el._shapes = keep
    ? el._shapes.map((s) => {
        if (s.id !== edit.id || s.text === text) return s;
        return { ...s, text, ...(s.type === "text" && UI.wb.textSize(text)) };
      })
    : el._shapes.filter((s) => s.id !== edit.id);
  wbRender(el);
  UI.wb.record(el, edit.before);
  UI.wb.sync(el);
}

function wbEditInput(el) {
  const edit = el._edit;
  const text = el._ta.value;
  el._shapes = el._shapes.map((s) => (s.id === edit.id && s.type === "text" ? { ...s, ...UI.wb.textSize(text) } : s));
  wbEditLayout(el);
}

/** Double click: a file card is opened by the app (if it listens); anything else with text is edited. */
function wbDouble(el, sid) {
  wbSelect(el, new Set([sid]));
  const s = el._shapes.find((x) => x.id === sid);
  if (s?.type !== "file" || !el._node.on?.includes("open")) return wbEditStart(el, sid);
  UI.wb.sync(el); // the app sees the card before it is asked to open it
  UI.emit(el._node.id, "open", sid);
}

// ---------------------------------------------------------------- keyboard

const WB_COMBOS = {
  z: (el, ev) => (ev.shiftKey ? UI.wb.step(el, el._redo, el._undo) : UI.wb.step(el, el._undo, el._redo)),
  y: (el) => UI.wb.step(el, el._redo, el._undo),
  d: wbDuplicate,
  a: (el) => wbSelect(el, new Set(el._shapes.filter((s) => !s.locked && !s.hidden).map((s) => s.id))),
  g: (el, ev) => UI.wb.group(el, !ev.shiftKey),
  "]": (el) => UI.wb.arrange(el, "front"),
  "[": (el) => UI.wb.arrange(el, "back"),
};

const WB_ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

function wbKeydown(el, ev) {
  if (ev.target.closest("textarea, .ui-wb-embeds") || ev.altKey) return; // an embedded component keeps its keys
  const k = ev.key;
  const mod = ev.ctrlKey || ev.metaKey;
  if (k === " " && !ev.target.closest("button")) {
    ev.preventDefault();
    el._space = true;
    el._svg.classList.add("panning-ready");
    return;
  }
  if (k === "+" || k === "=") return wbZoomBy(el, WB_ZOOM_STEP);
  if (k === "-") return wbZoomBy(el, 1 / WB_ZOOM_STEP);
  if (k === "0" && !mod) {
    Object.assign(el._view, { x: 0, y: 0, z: 1 });
    return wbView(el);
  }
  if (el._p.readonly) return;
  if (mod) {
    const combo = WB_COMBOS[k.toLowerCase()]; // the rest (Ctrl+K etc.) belongs to the app
    if (!combo) return;
    ev.preventDefault();
    return combo(el, ev);
  }
  const step = ev.shiftKey ? WB_NUDGE_BIG : WB_NUDGE;
  if (k in WB_ARROWS && el._sel.size) {
    ev.preventDefault();
    return wbNudge(el, WB_ARROWS[k][0] * step, WB_ARROWS[k][1] * step);
  }
  if (k === "]" || k === "[") return UI.wb.arrange(el, k === "]" ? "forward" : "backward");
  if (k === "Delete" || k === "Backspace") return wbDelete(el);
  if (k === "Escape") return el._tool === "select" ? wbSelect(el, new Set()) : wbSetTool(el, "select");
  if (k === "Enter" && el._sel.size === 1 && !ev.target.closest("button")) {
    ev.preventDefault(); // the same press would write a line break over the text, which opens selected
    return wbEditStart(el, [...el._sel][0]);
  }
  if (UI.wb.keys[k.toLowerCase()]) wbSetTool(el, UI.wb.keys[k.toLowerCase()]);
}

UI.wb = Object.assign(UI.wb ?? {}, {
  style: wbStyle,
  editEnd: wbEditEnd,
  editInput: wbEditInput,
  double: wbDouble,
  keydown: wbKeydown,
});
