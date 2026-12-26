// Whiteboard: infinite whiteboard. Mount, toolbar, view (pan and zoom) and drawing. The data and history live in
// sync.js, the user's edits and the keyboard in edit.js, pointer gestures in
// tools.js, connectors in connect.js, groups, layers and the layers panel in
// layers.js, embedded components in embed.js, pasted and dropped files in
// media.js and the drawing of shapes in shapes.js and cards.js (linked by UI.wb).

const WB_MIN_ZOOM = 0.1;
const WB_MAX_ZOOM = 4;
const WB_ZOOM_STEP = 1.2; // − and + buttons
const WB_WHEEL = 0.01; // zoom per wheel unit with Ctrl
const WB_GRID = 24; // space between the grid dots, in board units
const WB_FIT_PAD = 60; // px of slack when fitting
const WB_FIT_MAX = 2; // maximum zoom when fitting
const WB_COLORS = [
  ["default", "whiteboard.color.default"],
  ["primary", "whiteboard.color.primary"],
  ["destructive", "whiteboard.color.destructive"],
  ["success", "whiteboard.color.success"],
  ["warning", "whiteboard.color.warning"],
  ["info", "whiteboard.color.info"],
];
const WB_TOOLS = [
  ["select", "whiteboard.tool.select", "V"],
  ["hand", "whiteboard.tool.hand", "H"],
  ["rect", "whiteboard.tool.rect", "R"],
  ["ellipse", "whiteboard.tool.ellipse", "O"],
  ["diamond", "whiteboard.tool.diamond", "D"],
  ["line", "whiteboard.tool.line", "L"],
  ["arrow", "whiteboard.tool.arrow", "A"],
  ["pen", "whiteboard.tool.pen", "P"],
  ["text", "whiteboard.tool.text", "T"],
  ["note", "whiteboard.tool.note", "N"],
  ["frame", "whiteboard.tool.frame", "F"],
  ["markdown", "whiteboard.tool.markdown", "M"],
  ["eraser", "whiteboard.tool.eraser", "E"],
];
let wbSeq = 0;

// ---------------------------------------------------------------- view and drawing

function wbRender(el) {
  el._shapes = UI.wb.follow(el._shapes); // connectors follow their shapes; ends left pointing at nothing are freed
  const ids = new Set(el._shapes.map((s) => s.id));
  if ([...el._sel].some((id) => !ids.has(id))) el._sel = new Set([...el._sel].filter((id) => ids.has(id)));
  const held = document.activeElement?.closest?.("[data-sid]")?.dataset.sid;
  const around = {
    html: el._html,
    icons: el._p.icons,
    keys: new Set([...el._slot.children].map((c) => c.dataset.key)),
  };
  const drawn = el._shapes.filter((s) => !s.hidden);
  el._world.replaceChildren(
    ...drawn.map((s) =>
      UI.wb.draw(s, {
        ...around,
        selected: el._sel.has(s.id),
        editing: s.id === el._edit?.id,
        snap: s.id === el._snap,
      }),
    ),
  );
  if (held) {
    el._quiet = true;
    [...el._world.children].find((g) => g.dataset.sid === held)?.focus({ preventScroll: true });
    el._quiet = false;
  }
  wbView(el);
  UI.wb.layers(el);
}

function wbSelBox(el) {
  el._ui.replaceChildren();
  const v = el._view;
  const sel = el._shapes.filter((s) => el._sel.has(s.id) && !s.hidden);
  if (sel.length && !el._p.readonly) {
    const b = UI.wb.union(sel);
    const box = { x: b.x * v.z + v.x, y: b.y * v.z + v.y, w: b.w * v.z, h: b.h * v.z };
    const [one] = sel;
    const ends = sel.length === 1 && UI.wb.isLinear(one) && !one.locked ? UI.wb.ends(one, v) : null;
    el._ui.append(UI.wb.overlay(box, el._tool === "select" && sel.every((s) => !s.locked), ends));
  }
  const m = el._marquee;
  if (m) el._ui.append(UI.wb.el("rect", { class: "ui-wb-marquee", x: m.x, y: m.y, width: m.w, height: m.h }));
  UI.wb.tell(el);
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
  UI.wb.embeds(el);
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
  const drawn = el._shapes.filter((s) => !s.hidden);
  if (!drawn.length) Object.assign(v, { x: 0, y: 0, z: 1 });
  else {
    const b = UI.wb.union(drawn);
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
  bar.setAttribute("aria-label", UI.t("whiteboard.tools"));
  el._toolBtns = {};
  for (const [tool, name, key] of WB_TOOLS) {
    const b = wbButton(icons[tool], `${UI.t(name)} (${key})`, () => wbSetTool(el, tool));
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
  bar.setAttribute("aria-label", UI.t("whiteboard.color_fill"));
  el._colorBtns = {};
  for (const [color, name] of WB_COLORS) {
    const b = wbButton(null, `Color: ${name}`, () => UI.wb.style(el, { _color: color }), "ui-wb-btn ui-wb-swatch");
    b.dataset.color = color;
    b.append(UI.h("span", `ui-wb-dot ui-wb-c-${color}`));
    el._colorBtns[color] = b;
    bar.append(b);
  }
  bar.append(UI.h("span", "ui-wb-sep"));
  el._fillBtn = wbButton(icons.fill, UI.t("whiteboard.fill"), () => UI.wb.style(el, { _fill: !el._fill }));
  bar.append(el._fillBtn);
  return bar;
}

function wbZoomBar(el, icons) {
  const bar = UI.h("div", "ui-wb-bar ui-wb-zoom");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", UI.t("whiteboard.zoom_history"));
  el._undoBtn = wbButton(icons.undo, UI.t("whiteboard.undo"), () => UI.wb.step(el, el._undo, el._redo));
  el._redoBtn = wbButton(icons.redo, UI.t("whiteboard.redo"), () => UI.wb.step(el, el._redo, el._undo));
  el._zoomLabel = wbButton(
    null,
    UI.t("whiteboard.zoom_reset"),
    () => {
      wbZoomBy(el, 1 / el._view.z);
    },
    "ui-wb-btn ui-wb-pct",
  );
  const minus = wbButton(null, UI.t("common.zoom_out"), () => wbZoomBy(el, 1 / WB_ZOOM_STEP));
  minus.append(UI.h("span", "ui-wb-glyph", "−"));
  const plus = wbButton(icons.plus, UI.t("common.zoom_in"), () => wbZoomBy(el, WB_ZOOM_STEP));
  const fit = wbButton(icons.fit, UI.t("whiteboard.fit"), () => wbFit(el));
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
    if (sid) UI.wb.double(el, sid);
  });
  svg.addEventListener("focusin", (ev) => {
    const sid = ev.target.closest?.("[data-sid]")?.dataset.sid;
    if (sid && !el._quiet && !el._busy && !el._sel.has(sid)) wbSelect(el, new Set([sid]));
  });
  el.addEventListener("keydown", (ev) => UI.wb.keydown(el, ev));
  el.addEventListener("keyup", (ev) => {
    if (ev.key !== " ") return;
    el._space = false;
    svg.classList.remove("panning-ready");
  });
  el.addEventListener("focusout", (ev) => {
    if (!el.contains(ev.relatedTarget)) UI.wb.sync(el);
  });
  UI.wb.media(el);
  el._ta.addEventListener("blur", () => UI.wb.editEnd(el));
  el._ta.addEventListener("input", () => UI.wb.editInput(el));
  el._ta.addEventListener("keydown", (ev) => {
    ev.stopPropagation();
    if (ev.key === "Escape" || (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey))) {
      ev.preventDefault();
      UI.wb.editEnd(el);
      svg.focus({ preventScroll: true });
    }
  });
}

UI.wb.keys = Object.fromEntries(WB_TOOLS.map(([tool, , key]) => [key.toLowerCase(), tool]));

UI.kind("whiteboard", {
  create(node) {
    const p = node.p;
    const icons = p.icons || {};
    const el = UI.h("div", "ui-whiteboard");
    Object.assign(el, {
      _p: p,
      _shapes: wbShapes(p.shapes),
      _sel: new Set(),
      _undo: [],
      _redo: [],
      _color: "default",
      _fill: false,
      _edit: null,
      _space: false,
      _timer: 0,
      _held: null, // the `shapes` Python sent during a gesture, edit or pending send
      _html: p.html || {}, // the Markdown shapes, already rendered by Python
      _snap: "", // id of the shape a connector end is about to attach to
    });
    UI.wb.start(el);
    UI.wb.tellStart(el);
    const ta = UI.h("textarea", "ui-wb-ta");
    ta.hidden = true;
    ta.maxLength = WB_MAX_TEXT;
    ta.setAttribute("aria-label", UI.t("whiteboard.shape_text"));
    el._ta = ta;
    const foot = UI.h("div", "ui-wb-foot");
    foot.append(wbZoomBar(el, icons), UI.wb.arrangeBar(el, icons));
    const bars = UI.h("div", "ui-wb-bars");
    bars.append(wbToolbar(el, icons), wbColors(el, icons), foot);
    el.append(wbSvg(el, p.label), UI.wb.embedLayer(el), bars, el._layers, ta);
    wbListen(el);
    el.classList.toggle("ui-wb-readonly", !!p.readonly);
    wbSetTool(el, p.tool || "select");
    wbPalette(el);
    wbRender(el);
    return el;
  },
  removed(el) {
    UI.wb.editEnd(el);
    UI.wb.sync(el); // the last change goes out before the node
    UI.wb.tellStop(el);
  },
  receive(el, name, data) {
    if (name === "goto") UI.wb.goto(el, data);
  },
  update(el, prop, value, node) {
    el._p = node.p;
    if (prop === "shapes") return UI.wb.adopt(el, value);
    if (prop === "took") {
      UI.wb.took(el, value); // comes before `shapes`
      return true;
    }
    if (prop === "html") {
      el._html = value || {};
      wbRender(el);
      return true;
    }
    if (prop === "tool") wbSetTool(el, value || "select");
    else if (prop === "readonly") el.classList.toggle("ui-wb-readonly", !!value);
    else if (prop === "label") el._svg.setAttribute("aria-label", value ?? "");
    else if (prop !== "grid" && prop !== "icons" && prop !== "limits" && prop !== "view") return false;
    wbView(el);
    return true;
  },
});
