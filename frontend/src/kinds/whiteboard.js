// Whiteboard: infinite whiteboard. Mount, toolbar, view (pan and zoom), selection, history,
// keyboard and text editing. Pointer gestures live in whiteboard-tools.js and the drawing of shapes in
// whiteboard-shapes.js (linked by UI.wb).

const WB_DEBOUNCE = 250; // ms between releasing the pointer and sending the list to Python
const WB_HISTORY = 100; // steps kept for undo
const WB_MIN_ZOOM = 0.1;
const WB_MAX_ZOOM = 4;
const WB_ZOOM_STEP = 1.2; // − and + buttons
const WB_WHEEL = 0.01; // zoom per wheel unit with Ctrl
const WB_GRID = 24; // space between the grid dots, in board units
const WB_FIT_PAD = 60; // px of slack when fitting
const WB_FIT_MAX = 2; // maximum zoom when fitting
const WB_NUDGE = 1;
const WB_NUDGE_BIG = 10;
const WB_COPY_OFFSET = 16; // offset of Ctrl+D
const WB_MAX_TEXT = 2000;
const WB_SENT_MAX = 20; // sent lists still waiting for Python's echo
const WB_FONT = 14; // px of the shapes' text (at 100% zoom)
const WB_COLORS = [
  ["default", "Default"],
  ["primary", "Primary"],
  ["destructive", "Destructive"],
  ["success", "Success"],
  ["warning", "Warning"],
  ["info", "Info"],
];
const WB_TOOLS = [
  ["select", "Select", "V"],
  ["hand", "Hand", "H"],
  ["rect", "Rectangle", "R"],
  ["ellipse", "Ellipse", "O"],
  ["diamond", "Diamond", "D"],
  ["line", "Line", "L"],
  ["arrow", "Arrow", "A"],
  ["pen", "Pencil", "P"],
  ["text", "Text", "T"],
  ["note", "Note", "N"],
  ["eraser", "Eraser", "E"],
];
const WB_KEYS = Object.fromEntries(WB_TOOLS.map(([tool, , key]) => [key.toLowerCase(), tool]));
const WB_EDITABLE = new Set(["rect", "ellipse", "diamond", "text", "note"]);
let wbSeq = 0;

// ---------------------------------------------------------------- data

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
  };
}

const wbKey = (list) => JSON.stringify(list.map(wbWire));
const wbSame = (a, b) => a === b || (a.length === b.length && a.every((s, i) => s === b[i]));

function wbFlush(el) {
  clearTimeout(el._timer);
  el._timer = 0;
  if (!el._node || el._held) return; // a Python value is waiting to be adopted: do not cover it with the old list
  const wire = el._shapes.map(wbWire);
  el._sent.push(JSON.stringify(wire));
  if (el._sent.length > WB_SENT_MAX) el._sent.shift();
  UI.emit(el._node.id, "change", wire);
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

// ---------------------------------------------------------------- view and drawing

function wbRender(el) {
  const ids = new Set(el._shapes.map((s) => s.id));
  if ([...el._sel].some((id) => !ids.has(id))) el._sel = new Set([...el._sel].filter((id) => ids.has(id)));
  const held = document.activeElement?.closest?.("[data-sid]")?.dataset.sid;
  const editing = el._edit?.id;
  el._world.replaceChildren(
    ...el._shapes.map((s) => UI.wb.draw(s, { selected: el._sel.has(s.id), editing: s.id === editing })),
  );
  if (held) {
    el._quiet = true;
    [...el._world.children].find((g) => g.dataset.sid === held)?.focus({ preventScroll: true });
    el._quiet = false;
  }
  wbView(el);
}

function wbSelBox(el) {
  el._ui.replaceChildren();
  const v = el._view;
  const sel = el._shapes.filter((s) => el._sel.has(s.id));
  if (sel.length && !el._p.readonly) {
    const b = UI.wb.union(sel);
    const box = { x: b.x * v.z + v.x, y: b.y * v.z + v.y, w: b.w * v.z, h: b.h * v.z };
    el._ui.append(UI.wb.overlay(box, el._tool === "select"));
  }
  const m = el._marquee;
  if (m) el._ui.append(UI.wb.el("rect", { class: "ui-wb-marquee", x: m.x, y: m.y, width: m.w, height: m.h }));
}

function wbView(el) {
  const v = el._view;
  el._world.setAttribute("transform", `translate(${v.x} ${v.y}) scale(${v.z})`);
  const step = WB_GRID * v.z;
  el._dots.setAttribute("patternTransform", `translate(${v.x} ${v.y}) scale(${v.z})`);
  el._grid.style.display = el._p.grid === false || step < 6 ? "none" : "";
  el._zoomLabel.textContent = `${Math.round(v.z * 100)}%`;
  el._undoBtn.disabled = !el._undo.length || !!el._p.readonly;
  el._redoBtn.disabled = !el._redo.length || !!el._p.readonly;
  wbSelBox(el);
}

function wbZoomAt(el, z, cx, cy) {
  const v = el._view;
  const next = wbClamp(z, WB_MIN_ZOOM, WB_MAX_ZOOM);
  v.x = cx - ((cx - v.x) / v.z) * next;
  v.y = cy - ((cy - v.y) / v.z) * next;
  v.z = next;
  wbView(el);
}

function wbZoomBy(el, factor) {
  const r = el._svg.getBoundingClientRect();
  wbZoomAt(el, el._view.z * factor, r.width / 2, r.height / 2);
}

function wbFit(el) {
  const r = el._svg.getBoundingClientRect();
  const v = el._view;
  if (!el._shapes.length) Object.assign(v, { x: 0, y: 0, z: 1 });
  else {
    const b = UI.wb.union(el._shapes);
    const z = (side, size) => (size ? (side - 2 * WB_FIT_PAD) / size : WB_FIT_MAX);
    v.z = wbClamp(Math.min(z(r.width, b.w), z(r.height, b.h), WB_FIT_MAX), WB_MIN_ZOOM, WB_MAX_ZOOM);
    v.x = (r.width - b.w * v.z) / 2 - b.x * v.z;
    v.y = (r.height - b.h * v.z) / 2 - b.y * v.z;
  }
  wbView(el);
}

function wbWheel(el, ev) {
  ev.preventDefault();
  const r = el._svg.getBoundingClientRect();
  if (ev.ctrlKey || ev.metaKey)
    wbZoomAt(el, el._view.z * Math.exp(-ev.deltaY * WB_WHEEL), ev.clientX - r.left, ev.clientY - r.top);
  else {
    el._view.x -= ev.deltaX;
    el._view.y -= ev.deltaY;
    wbView(el);
  }
}

// ---------------------------------------------------------------- selection, tool and style

function wbSelect(el, ids) {
  el._sel = ids;
  for (const g of el._world.children) g.setAttribute("aria-pressed", ids.has(g.dataset.sid) ? "true" : "false");
  const first = el._shapes.find((s) => ids.has(s.id));
  if (first && ids.size === 1) Object.assign(el, { _color: first.color, _fill: first.fill });
  wbPalette(el);
  wbSelBox(el);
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
  if (!el._sel.size || el._p.readonly) return;
  const before = el._shapes;
  const props = { ...(patch._color && { color: patch._color }), ...("_fill" in patch && { fill: patch._fill }) };
  el._shapes = before.map((s) => (el._sel.has(s.id) ? { ...s, ...props } : s));
  wbRender(el);
  wbRecord(el, before);
}

function wbDelete(el) {
  if (!el._sel.size) return;
  const before = el._shapes;
  el._shapes = before.filter((s) => !el._sel.has(s.id));
  wbRender(el);
  wbRecord(el, before);
}

function wbDuplicate(el) {
  const before = el._shapes;
  const room = UI.wb.maxShapes - before.length;
  const copies = before
    .filter((s) => el._sel.has(s.id))
    .slice(0, Math.max(room, 0))
    .map((s) => ({
      ...s,
      id: UI.wb.id(),
      x: s.x + WB_COPY_OFFSET,
      y: s.y + WB_COPY_OFFSET,
      points: s.points.map((p) => [...p]),
    }));
  if (
    !copies.length ||
    wbPointsFull(
      before,
      copies.flatMap((c) => c.points),
    )
  )
    return;
  el._shapes = [...before, ...copies];
  wbRender(el);
  wbSelect(el, new Set(copies.map((s) => s.id)));
  wbRecord(el, before);
}

function wbNudge(el, dx, dy) {
  const before = el._shapes;
  el._shapes = before.map((s) => (el._sel.has(s.id) ? { ...s, x: s.x + dx, y: s.y + dy } : s));
  wbRender(el);
  wbRecord(el, before);
}

// ---------------------------------------------------------------- text editing

function wbEditLayout(el) {
  const s = el._shapes.find((x) => x.id === el._edit.id);
  const [v, ta] = [el._view, el._ta];
  const b = UI.wb.box(s);
  const text = s.type === "text";
  ta.style.left = `${b.x * v.z + v.x}px`;
  ta.style.top = `${b.y * v.z + v.y}px`;
  ta.style.width = `${Math.max(b.w * v.z, text ? 120 : 0)}px`;
  ta.style.height = `${Math.max(b.h * v.z, text ? 28 : 0)}px`;
  ta.style.fontSize = `${WB_FONT * v.z}px`;
  ta.classList.toggle("ui-wb-ta-plain", text);
}

function wbEditStart(el, id, before = el._shapes) {
  const s = el._shapes.find((x) => x.id === id);
  if (!s || !WB_EDITABLE.has(s.type) || el._p.readonly) return;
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
  wbRecord(el, edit.before);
  wbSettle(el);
}

function wbEditInput(el) {
  const edit = el._edit;
  const text = el._ta.value;
  el._shapes = el._shapes.map((s) => (s.id === edit.id && s.type === "text" ? { ...s, ...UI.wb.textSize(text) } : s));
  wbEditLayout(el);
}

// ---------------------------------------------------------------- keyboard

const WB_COMBOS = ["z", "y", "d", "a"]; // the Ctrl combinations the board handles

function wbCombo(el, ev, k) {
  if (k === "z") return ev.shiftKey ? wbStep(el, el._redo, el._undo) : wbStep(el, el._undo, el._redo);
  if (k === "y") return wbStep(el, el._redo, el._undo);
  if (k === "d") return wbDuplicate(el);
  if (k === "a") return wbSelect(el, new Set(el._shapes.map((s) => s.id)));
}

const WB_ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

function wbKeydown(el, ev) {
  if (ev.target.closest("textarea") || ev.altKey) return;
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
    if (!WB_COMBOS.includes(k.toLowerCase())) return; // the rest (Ctrl+K etc.) belongs to the app
    ev.preventDefault();
    return wbCombo(el, ev, k.toLowerCase());
  }
  const step = ev.shiftKey ? WB_NUDGE_BIG : WB_NUDGE;
  if (k in WB_ARROWS && el._sel.size) {
    ev.preventDefault();
    return wbNudge(el, WB_ARROWS[k][0] * step, WB_ARROWS[k][1] * step);
  }
  if (k === "Delete" || k === "Backspace") return wbDelete(el);
  if (k === "Escape") return el._tool === "select" ? wbSelect(el, new Set()) : wbSetTool(el, "select");
  if (k === "Enter" && el._sel.size === 1 && !ev.target.closest("button")) return wbEditStart(el, [...el._sel][0]);
  if (WB_KEYS[k.toLowerCase()]) wbSetTool(el, WB_KEYS[k.toLowerCase()]);
}

// ---------------------------------------------------------------- mount

function wbButton(icon, label, onClick, cls = "ui-wb-btn") {
  const b = UI.h("button", cls);
  b.type = "button";
  b.setAttribute("aria-label", label);
  b.title = label;
  if (icon) b.append(UI.icon(icon, 16));
  b.addEventListener("click", onClick);
  return b;
}

function wbToolbar(el, icons) {
  const bar = UI.h("div", "ui-wb-bar ui-wb-tools");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Board tools");
  el._toolBtns = {};
  for (const [tool, name, key] of WB_TOOLS) {
    const b = wbButton(icons[tool], `${name} (${key})`, () => wbSetTool(el, tool));
    b.setAttribute("aria-pressed", "false");
    b.setAttribute("aria-keyshortcuts", key);
    el._toolBtns[tool] = b;
    bar.append(b);
    if (tool === "hand") bar.append(UI.h("span", "ui-wb-sep"));
  }
  return bar;
}

function wbColors(el, icons) {
  const bar = UI.h("div", "ui-wb-bar ui-wb-colors");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Color and fill");
  el._colorBtns = {};
  for (const [color, name] of WB_COLORS) {
    const b = wbButton(null, `Color: ${name}`, () => wbStyle(el, { _color: color }), "ui-wb-btn ui-wb-swatch");
    b.dataset.color = color;
    b.append(UI.h("span", `ui-wb-dot ui-wb-c-${color}`));
    el._colorBtns[color] = b;
    bar.append(b);
  }
  bar.append(UI.h("span", "ui-wb-sep"));
  el._fillBtn = wbButton(icons.fill, "Fill", () => wbStyle(el, { _fill: !el._fill }));
  bar.append(el._fillBtn);
  return bar;
}

function wbZoomBar(el, icons) {
  const bar = UI.h("div", "ui-wb-bar ui-wb-zoom");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Zoom and history");
  el._undoBtn = wbButton(icons.undo, "Undo (Ctrl+Z)", () => wbStep(el, el._undo, el._redo));
  el._redoBtn = wbButton(icons.redo, "Redo (Ctrl+Shift+Z)", () => wbStep(el, el._redo, el._undo));
  el._zoomLabel = wbButton(
    null,
    "Zoom 100%: back to 100%",
    () => {
      wbZoomBy(el, 1 / el._view.z);
    },
    "ui-wb-btn ui-wb-pct",
  );
  const minus = wbButton(null, "Diminuir o zoom", () => wbZoomBy(el, 1 / WB_ZOOM_STEP));
  minus.append(UI.h("span", "ui-wb-glyph", "−"));
  const plus = wbButton(icons.plus, "Zoom in", () => wbZoomBy(el, WB_ZOOM_STEP));
  const fit = wbButton(icons.fit, "Fit to content", () => wbFit(el));
  bar.append(el._undoBtn, el._redoBtn, UI.h("span", "ui-wb-sep"), minus, el._zoomLabel, plus, fit);
  return bar;
}

function wbSvg(el, label) {
  const id = `ui-wb-dots-${++wbSeq}`;
  const svg = UI.wb.el("svg", { class: "ui-wb-svg", tabindex: "0", role: "group", "aria-label": label });
  const dots = UI.wb.el("pattern", { id, width: WB_GRID, height: WB_GRID, patternUnits: "userSpaceOnUse" });
  dots.append(UI.wb.el("circle", { class: "ui-wb-dot-grid", cx: 1, cy: 1, r: 1 }));
  const defs = UI.wb.el("defs");
  defs.append(dots);
  const grid = UI.wb.el("rect", { class: "ui-wb-grid", width: "100%", height: "100%", fill: `url(#${id})` });
  Object.assign(el, { _svg: svg, _dots: dots, _grid: grid, _world: UI.wb.el("g"), _ui: UI.wb.el("g") });
  svg.append(defs, grid, el._world, el._ui);
  return svg;
}

function wbListen(el) {
  const svg = el._svg;
  svg.addEventListener("pointerdown", (ev) => UI.wb.down(el, ev));
  svg.addEventListener("wheel", (ev) => wbWheel(el, ev), { passive: false });
  svg.addEventListener("dblclick", (ev) => {
    const sid = ev.target.closest("[data-sid]")?.dataset.sid;
    if (!sid) return;
    wbSelect(el, new Set([sid]));
    wbEditStart(el, sid);
  });
  svg.addEventListener("focusin", (ev) => {
    const sid = ev.target.closest?.("[data-sid]")?.dataset.sid;
    if (sid && !el._quiet && !el._busy && !el._sel.has(sid)) wbSelect(el, new Set([sid]));
  });
  el.addEventListener("keydown", (ev) => wbKeydown(el, ev));
  el.addEventListener("keyup", (ev) => {
    if (ev.key !== " ") return;
    el._space = false;
    svg.classList.remove("panning-ready");
  });
  el.addEventListener("focusout", (ev) => {
    if (!el.contains(ev.relatedTarget)) wbSync(el);
  });
  el._ta.addEventListener("blur", () => wbEditEnd(el));
  el._ta.addEventListener("input", () => wbEditInput(el));
  el._ta.addEventListener("keydown", (ev) => {
    ev.stopPropagation();
    if (ev.key === "Escape" || (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey))) {
      ev.preventDefault();
      wbEditEnd(el);
      svg.focus({ preventScroll: true });
    }
  });
}

UI.kind("whiteboard", {
  leaf: true,
  create(node) {
    const p = node.p;
    const icons = p.icons || {};
    const el = UI.h("div", "ui-whiteboard");
    Object.assign(el, {
      _p: p,
      _shapes: wbShapes(p.shapes),
      _sel: new Set(),
      _view: { x: 0, y: 0, z: 1 },
      _undo: [],
      _redo: [],
      _color: "default",
      _fill: false,
      _edit: null,
      _space: false,
      _timer: 0,
      _held: null, // the `shapes` Python sent during a gesture, edit or pending send
    });
    el._sent = [wbKey(el._shapes)];
    const ta = UI.h("textarea", "ui-wb-ta");
    ta.hidden = true;
    ta.maxLength = WB_MAX_TEXT;
    ta.setAttribute("aria-label", "Shape text");
    el._ta = ta;
    el.append(wbSvg(el, p.label), wbToolbar(el, icons), wbColors(el, icons), wbZoomBar(el, icons), ta);
    wbListen(el);
    el.classList.toggle("ui-wb-readonly", !!p.readonly);
    wbSetTool(el, p.tool || "select");
    wbPalette(el);
    wbRender(el);
    return el;
  },
  removed(el) {
    wbEditEnd(el);
    wbSync(el); // the last change goes out before the node
  },
  update(el, prop, value, node) {
    el._p = node.p;
    if (prop === "shapes") return wbAdopt(el, value);
    if (prop === "tool") wbSetTool(el, value || "select");
    else if (prop === "readonly") el.classList.toggle("ui-wb-readonly", !!value);
    else if (prop === "label") el._svg.setAttribute("aria-label", value ?? "");
    else if (prop !== "grid" && prop !== "icons") return false;
    wbView(el);
    return true;
  },
});

const wbShapes = (list) => (list || []).map((s) => ({ ...wbWire(s) }));

/**
 * Python returned `shapes`: the echo of what the page sent neither repaints nor loses the selection. A different value is
 * Python's and wins over the local edit; if a gesture or edit is in progress, waits for the end (`wbSettle`).
 */
function wbAdopt(el, value) {
  const incoming = wbShapes(value);
  const at = el._sent.indexOf(wbKey(incoming));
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
  el._sent = [wbKey(incoming)];
  if (wbKey(incoming) === wbKey(el._shapes)) return;
  el._undo.push(el._shapes);
  el._redo = [];
  el._shapes = incoming;
  wbRender(el);
}
