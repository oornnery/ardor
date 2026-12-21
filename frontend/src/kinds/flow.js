// FlowEditor: canvas with pan and zoom, node cards, wires, selection, drag, linking and undo.
// Link rule, geometry and minimap: flow-wires.js. Keyboard: flow-keys.js. Pan and zoom: canvas-view.js.

const FLOW_SNAP = 20; // px of the snap grid when moving nodes
const FLOW_DRAG_MIN = 3; // px the pointer moves before a click becomes a drag
const FLOW_HISTORY = 50; // how many steps Ctrl+Z keeps
const FLOW_ZOOM_STEP = 1.2;
const FLOW_STATUS_ICON = { success: "success", error: "destructive" };
const flowSnapTo = (n) => Math.round(n / FLOW_SNAP) * FLOW_SNAP;
const flowSnapshot = (el) => JSON.stringify(el._m);

function flowSay(el, text) {
  el._live.textContent = "";
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

/** The pointer point on the editor screen and in the world. */
function flowPoint(el, ev) {
  const r = el._view.getBoundingClientRect();
  const x = ev.clientX - r.left;
  const y = ev.clientY - r.top;
  return { x, y, wx: (x - el._v.x) / el._v.k, wy: (y - el._v.y) / el._v.k };
}

// ---------------------------------------------------------------- view

function flowApplyView(el) {
  const v = el._v;
  el._stage.style.transform = `translate(${v.x}px, ${v.y}px) scale(${v.k})`;
  el._view.style.backgroundSize = `${FLOW_SNAP * v.k}px ${FLOW_SNAP * v.k}px`;
  el._view.style.backgroundPosition = `${v.x}px ${v.y}px`;
  el._pct.textContent = `${Math.round(v.k * 100)}%`;
  UI.flow.drawMini(el);
}

function flowFit(el) {
  el._touched = false;
  const box = UI.flow.bounds(el);
  if (box) UI.viewport.fit(el._v, box, el._box.width, el._box.height);
  flowApplyView(el);
}

function flowZoomBy(el, factor) {
  el._touched = true;
  UI.viewport.zoomAt(el._v, el._box.width / 2, el._box.height / 2, factor);
  flowApplyView(el);
}

// ---------------------------------------------------------------- cards

function flowStatusIcon(el, n) {
  const icons = el._node.p.icons;
  if (n.status === "running") {
    const spin = UI.icon(icons["loader-circle"], 14);
    spin.classList.add("ui-flow-spin");
    return spin;
  }
  return UI.icon(UI.ICONS[FLOW_STATUS_ICON[n.status]], 14);
}

function flowPorts(card, n) {
  for (const [dir, names] of [
    ["in", n.inputs],
    ["out", n.outputs],
  ]) {
    names.forEach((name, i) => {
      const port = UI.h("span", `ui-flow-port ${dir}`);
      port.dataset.port = name;
      port.dataset.node = n.id;
      port.style.top = `${((i + 1) / (names.length + 1)) * 100}%`;
      port.title = name;
      card.append(port);
    });
  }
}

function flowCard(el, n) {
  const card = UI.h("div", `ui-flow-node ${n.kind}`);
  card.dataset.node = n.id;
  card.tabIndex = 0;
  card.setAttribute("role", "group");
  card.setAttribute("aria-label", `${n.title}${n.status ? `, ${n.status}` : ""}`);
  card.style.transform = `translate(${n.x}px, ${n.y}px)`;
  if (n.status) card.dataset.status = n.status;
  const head = UI.h("div", "ui-flow-head");
  const icon = UI.h("span", "ui-flow-icon");
  icon.append(UI.icon(n.icon, 14));
  head.append(icon, UI.h("span", "ui-flow-title", n.title));
  if (n.status) head.append(flowStatusIcon(el, n));
  if (el._node.p.runnable) {
    const run = UI.h("button", "ui-flow-run");
    run.type = "button";
    run.setAttribute("aria-label", UI.t("flow.run", { title: n.title }));
    run.append(UI.icon(el._node.p.icons.play, 12));
    run.addEventListener("click", () => UI.emit(el._node.id, "run", n.id));
    head.append(run);
  }
  card.append(head);
  if (n.description) card.append(UI.h("p", "ui-flow-desc", n.description));
  flowPorts(card, n);
  return card;
}

/** Real size of the cards (only exists once the editor enters the page); the wires depend on it. */
function flowMeasure(el) {
  for (const [id, card] of el._cards) el._size.set(id, { w: card.offsetWidth, h: card.offsetHeight });
}

function flowRender(el) {
  const focus = document.activeElement?.closest?.(".ui-flow-node")?.dataset.node;
  el._by = new Map(el._m.nodes.map((n) => [n.id, n]));
  for (const old of el._stage.querySelectorAll(".ui-flow-node")) old.remove();
  el._cards = new Map();
  for (const n of el._m.nodes) {
    const card = flowCard(el, n);
    el._cards.set(n.id, card);
    el._stage.append(card);
  }
  flowMeasure(el);
  if (focus) el._cards.get(focus)?.focus({ preventScroll: true });
  flowPaint(el);
}

/** Wires, selection classes and minimap (what changes when a node moves or the selection changes). */
function flowPaint(el, focusEdge) {
  const edge = focusEdge ?? document.activeElement?.closest?.(".ui-flow-wire")?.dataset.edge;
  for (const [id, card] of el._cards) card.classList.toggle("selected", el._selN.has(id));
  UI.flow.drawWires(el);
  UI.flow.drawMini(el);
  // the wires are redrawn: focus that was on one of them returns to the new one
  if (edge) el._wires.querySelector(`[data-edge="${CSS.escape(edge)}"] .ui-flow-hit`)?.focus({ preventScroll: true });
}

// ---------------------------------------------------------------- selection and history

function flowSelect(el, nodes, edges = [], focusEdge) {
  el._selN = new Set(nodes);
  el._selE = new Set(edges);
  flowPaint(el, focusEdge);
  const one = el._selN.size === 1 && !el._selE.size ? [...el._selN][0] : null;
  if (one !== el._lastSel) {
    el._lastSel = one;
    UI.emit(el._node.id, "select", one);
  }
}

function flowEmit(el) {
  const known = new Map(el._node.p.nodes.map((n) => [n.id, n]));
  const nodes = el._m.nodes.map((n) => {
    if (known.has(n.id))
      return known.get(n.id).title === n.title ? [n.id, n.x, n.y] : [n.id, n.x, n.y, { title: n.title }];
    const { title, kind, icon_name, description, inputs, outputs } = n;
    return [n.id, n.x, n.y, { title, kind, icon_name, description, inputs, outputs }];
  });
  const edges = el._m.edges.map((e) => [e.id, e.source, e.target, e.source_port, e.target_port, e.label]);
  UI.emit(el._node.id, "change", { nodes, edges });
  flowSettle(el);
}

/** Records `before` in the history and tells Python, if the model changed since. */
function flowCommit(el, before) {
  if (flowSnapshot(el) === before) return false;
  el._pend ??= el._undo.length;
  el._undo.push(before);
  if (el._undo.length > FLOW_HISTORY) el._undo.shift();
  el._redo = [];
  flowEmit(el);
  return true;
}

function flowRestore(el, from, to) {
  const snap = from.pop();
  if (snap === undefined) return;
  to.push(flowSnapshot(el));
  el._m = JSON.parse(snap);
  const ids = new Set(el._m.nodes.map((n) => n.id));
  const edges = new Set(el._m.edges.map((e) => e.id));
  el._selN = new Set([...el._selN].filter((id) => ids.has(id)));
  el._selE = new Set([...el._selE].filter((id) => edges.has(id)));
  flowRender(el);
  flowEmit(el);
}

function flowDelete(el) {
  if (!el._node.p.editable || !(el._selN.size || el._selE.size)) return;
  const before = flowSnapshot(el);
  const m = el._m;
  m.nodes = m.nodes.filter((n) => !el._selN.has(n.id));
  m.edges = m.edges.filter((e) => !el._selE.has(e.id) && !el._selN.has(e.source) && !el._selN.has(e.target));
  el._selN = new Set();
  el._selE = new Set();
  flowRender(el);
  flowCommit(el, before);
  flowSelect(el, []);
}

function flowAddEdge(el, source, sp, target, tp) {
  const edge = { id: "", source, target, source_port: sp, target_port: tp, label: "" };
  const why = UI.flow.linkError(el._m, edge);
  if (why) return flowSay(el, UI.t("flow.refused", { why }));
  const used = new Set(el._m.edges.map((e) => e.id));
  let n = el._m.edges.length + 1;
  while (used.has(`e${n}`)) n++;
  edge.id = `e${n}`;
  const before = flowSnapshot(el);
  el._m.edges.push(edge);
  flowPaint(el);
  flowCommit(el, before);
  flowSay(el, UI.t("flow.linked", { from: el._by.get(source).title, to: el._by.get(target).title }));
}

// ---------------------------------------------------------------- pointer

function flowMoveNodes(el, ids, dx, dy, from) {
  for (const id of ids) {
    const n = el._by.get(id);
    n.x = flowSnapTo(from.get(id).x + dx);
    n.y = flowSnapTo(from.get(id).y + dy);
    el._cards.get(id).style.transform = `translate(${n.x}px, ${n.y}px)`;
  }
  flowPaint(el);
}

function flowDragNodes(el, ev) {
  const ids = [...el._selN];
  const from = new Map(ids.map((id) => [id, { x: el._by.get(id).x, y: el._by.get(id).y }]));
  const before = flowSnapshot(el);
  let moved = false;
  UI.viewport.track(
    ev,
    (_e, dx, dy) => {
      moved ||= Math.hypot(dx, dy) > FLOW_DRAG_MIN;
      if (moved) flowMoveNodes(el, ids, dx / el._v.k, dy / el._v.k, from);
    },
    () => moved && flowCommit(el, before),
  );
}

function flowPickNode(el, card, ev, onHead) {
  const id = card.dataset.node;
  if (ev.shiftKey) {
    const next = new Set(el._selN);
    if (!next.delete(id)) next.add(id);
    flowSelect(el, next, el._selE);
    return;
  }
  if (!el._selN.has(id) || el._selE.size) flowSelect(el, [id]);
  if (onHead && el._node.p.editable) flowDragNodes(el, ev);
}

function flowPickEdge(el, hit, ev) {
  const id = hit.closest(".ui-flow-wire").dataset.edge;
  const edges = new Set(ev.shiftKey ? el._selE : []);
  if (!edges.delete(id)) edges.add(id);
  flowSelect(el, ev.shiftKey ? el._selN : [], edges, id);
}

function flowPan(el, ev, clearOnClick) {
  ev.preventDefault();
  const v0 = { ...el._v };
  let moved = false;
  el._touched = true;
  el.classList.add("panning");
  UI.viewport.track(
    ev,
    (_e, dx, dy) => {
      moved ||= Math.hypot(dx, dy) > FLOW_DRAG_MIN;
      el._v.x = v0.x + dx;
      el._v.y = v0.y + dy;
      flowApplyView(el);
    },
    () => {
      el.classList.remove("panning");
      if (!moved && clearOnClick) flowSelect(el, []);
    },
  );
}

function flowMarquee(el, ev) {
  const start = flowPoint(el, ev);
  const base = new Set(el._selN);
  const box = el._marquee;
  box.hidden = false;
  UI.viewport.track(
    ev,
    (e) => {
      const p = flowPoint(el, e);
      const [x0, x1] = [Math.min(start.wx, p.wx), Math.max(start.wx, p.wx)];
      const [y0, y1] = [Math.min(start.wy, p.wy), Math.max(start.wy, p.wy)];
      Object.assign(box.style, {
        left: `${Math.min(start.x, p.x)}px`,
        top: `${Math.min(start.y, p.y)}px`,
        width: `${Math.abs(p.x - start.x)}px`,
        height: `${Math.abs(p.y - start.y)}px`,
      });
      const hit = el._m.nodes.filter((n) => {
        const s = el._size.get(n.id);
        return n.x < x1 && n.x + s.w > x0 && n.y < y1 && n.y + s.h > y0;
      });
      flowSelect(el, new Set([...base, ...hit.map((n) => n.id)]));
    },
    () => {
      box.hidden = true;
    },
  );
}

function flowGhost(el, from, to) {
  el._ghost.setAttribute("d", from && to ? UI.flow.curve(from, { x: to.x + 7, y: to.y }).d : "");
}

function flowConnect(el, port, ev) {
  ev.preventDefault();
  const sid = port.dataset.node;
  const src = el._by.get(sid);
  const sp = port.dataset.port;
  const from = UI.flow.portAt(el, src, src.outputs.indexOf(sp), src.outputs.length, true);
  const ports = [...el._stage.querySelectorAll(".ui-flow-port.in")];
  const test = (p) =>
    !UI.flow.linkError(el._m, {
      source: sid,
      source_port: sp,
      target: p.dataset.node,
      target_port: p.dataset.port,
    });
  for (const p of ports) p.classList.toggle("ok", test(p));
  el.classList.add("linking");
  let over = null;
  UI.viewport.track(
    ev,
    (e) => {
      const p = flowPoint(el, e);
      flowGhost(el, from, { x: p.wx, y: p.wy });
      over = document.elementFromPoint(e.clientX, e.clientY)?.closest(".ui-flow-port.in") || null;
      for (const q of ports) q.classList.toggle("hot", q === over && q.classList.contains("ok"));
    },
    () => {
      el.classList.remove("linking");
      for (const q of ports) q.classList.remove("ok", "hot");
      flowGhost(el);
      if (over) flowAddEdge(el, sid, sp, over.dataset.node, over.dataset.port);
    },
  );
}

function flowDown(el, ev) {
  if (ev.target.closest("button, input")) return;
  if (ev.button === 1 || (ev.button === 0 && el._space)) return flowPan(el, ev, false);
  if (ev.button !== 0) return;
  const port = ev.target.closest(".ui-flow-port.out");
  const hit = ev.target.closest(".ui-flow-hit");
  const card = ev.target.closest(".ui-flow-node");
  if (port && el._node.p.editable) return flowConnect(el, port, ev);
  if (hit) return flowPickEdge(el, hit, ev);
  if (card) return flowPickNode(el, card, ev, !!ev.target.closest(".ui-flow-head"));
  if (ev.shiftKey) return flowMarquee(el, ev);
  flowPan(el, ev, true);
}

// ---------------------------------------------------------------- mount

function flowButton(label, child, onClick) {
  const b = UI.h("button", "ui-flow-btn");
  b.type = "button";
  b.setAttribute("aria-label", label);
  if (child instanceof Node) b.append(child);
  else b.textContent = child;
  b.addEventListener("click", onClick);
  return b;
}

function flowChrome(el, icons) {
  const bar = UI.h("div", "ui-flow-controls");
  el._pct = flowButton(UI.t("flow.zoom_reset"), "100%", () => {
    el._touched = true;
    UI.viewport.zoomAt(el._v, el._box.width / 2, el._box.height / 2, 1 / el._v.k);
    flowApplyView(el);
  });
  bar.append(
    flowButton(UI.t("common.zoom_out"), UI.icon(icons.minus, 14), () => flowZoomBy(el, 1 / FLOW_ZOOM_STEP)),
    el._pct,
    flowButton(UI.t("common.zoom_in"), UI.icon(icons.plus, 14), () => flowZoomBy(el, FLOW_ZOOM_STEP)),
    flowButton(UI.t("flow.fit"), UI.icon(icons.maximize, 14), () => flowFit(el)),
  );
  const mini = UI.h("div", "ui-flow-mini");
  el._miniSvg = UI.flow.svg("svg", { width: UI.flow.mini[0], height: UI.flow.mini[1], "aria-hidden": "true" });
  mini.append(el._miniSvg);
  mini.addEventListener("pointerdown", (ev) => {
    const move = (e) => {
      el._touched = true;
      const r = mini.getBoundingClientRect();
      const m = el._mini;
      const wx = (e.clientX - r.left - m.ox) / m.s + m.x0;
      const wy = (e.clientY - r.top - m.oy) / m.s + m.y0;
      el._v.x = el._box.width / 2 - wx * el._v.k;
      el._v.y = el._box.height / 2 - wy * el._v.k;
      flowApplyView(el);
    };
    move(ev);
    UI.viewport.track(ev, move);
  });
  return [bar, mini];
}

/** UI.t("common.add") button (only with `palette`): opens the model menu; the node is born at the center of the view. */
function flowAddBar(el) {
  const bar = UI.h("div", "ui-flow-addbar");
  const btn = UI.h("button", "ui-flow-btn");
  btn.type = "button";
  btn.setAttribute("aria-haspopup", "menu");
  btn.append(UI.icon(el._node.p.icons.plus, 14), UI.h("span", "", UI.t("common.add")));
  btn.addEventListener("click", () => flowAddMenu(el));
  el._addBtn = btn;
  bar.hidden = !el._node.p.editable;
  bar.append(btn);
  return bar;
}

function flowBuild(el, node) {
  const view = UI.h("div", "ui-flow-view");
  const stage = UI.h("div", "ui-flow-stage");
  const svg = UI.flow.svg("svg", { class: "ui-flow-svg", "aria-hidden": "true" });
  el._wires = UI.flow.svg("g");
  el._ghost = UI.flow.svg("path", { class: "ui-flow-ghost" });
  svg.append(el._wires, el._ghost);
  stage.append(svg);
  el._marquee = UI.h("div", "ui-flow-marquee");
  el._marquee.hidden = true;
  el._live = UI.h("div", "ui-flow-live");
  el._live.setAttribute("aria-live", "polite");
  view.append(stage, el._marquee);
  Object.assign(el, { _view: view, _stage: stage, _node: node });
  el.append(view, el._live, ...flowChrome(el, node.p.icons));
  if (node.p.palette?.length) el.append(flowAddBar(el));
}

function flowWatch(el) {
  let first = true;
  const watcher = new ResizeObserver(() => {
    if (!el.isConnected) return watcher.disconnect(); // the editor left the page: the observer goes with it
    el._box = { width: el._view.clientWidth, height: el._view.clientHeight };
    if (first) {
      flowMeasure(el);
      flowPaint(el);
    }
    if (el._box.width && (first || !el._touched)) {
      first = false;
      flowFit(el);
    } else flowApplyView(el);
  });
  watcher.observe(el._view);
}

UI.kind("flow", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-flow");
    const p = node.p;
    el.setAttribute("aria-label", p.label || UI.t("flow.label"));
    Object.assign(el, { _m: { nodes: structuredClone(p.nodes), edges: structuredClone(p.edges) } });
    Object.assign(el, { _v: UI.viewport.make(), _size: new Map(), _box: { width: 0, height: 0 } });
    Object.assign(el, { _selN: new Set(), _selE: new Set(), _undo: [], _redo: [], _lastSel: null });
    flowBuild(el, node);
    el._view.addEventListener("pointerdown", (ev) => flowDown(el, ev));
    el._view.addEventListener("dblclick", (ev) => flowDblClick(el, ev));
    el._view.addEventListener(
      "wheel",
      (ev) => {
        ev.preventDefault();
        el._touched = true;
        if (UI.viewport.wheel(ev, el._v, el._view.getBoundingClientRect())) flowApplyView(el);
      },
      { passive: false },
    );
    el.addEventListener("keydown", (ev) => UI.flow.key(el, ev));
    el.addEventListener("keyup", (ev) => ev.key === " " && (el._space = false));
    return el;
  },
  mounted(el) {
    el._box = { width: el._view.clientWidth, height: el._view.clientHeight };
    flowRender(el);
    flowWatch(el);
  },
  update(el, prop) {
    if (!["nodes", "edges", "editable", "runnable"].includes(prop)) return false;
    const server = flowServer(el);
    const same = flowCanon(el._m) === flowCanon(server);
    if (same && prop !== "editable" && prop !== "runnable") return true;
    if (!same) el._m = server;
    if (el._addBtn) el._addBtn.parentElement.hidden = !el._node.p.editable;
    el._selN = new Set([...el._selN].filter((id) => el._m.nodes.some((n) => n.id === id)));
    el._selE = new Set([...el._selE].filter((id) => el._m.edges.some((e) => e.id === id)));
    flowRender(el);
    return true;
  },
});

UI.flow = Object.assign(UI.flow || {}, {
  select: flowSelect,
  commit: flowCommit,
  snapshot: flowSnapshot,
  render: flowRender,
  paint: flowPaint,
  remove: flowDelete,
  addEdge: flowAddEdge,
  restore: flowRestore,
  zoomBy: flowZoomBy,
  fit: flowFit,
  say: flowSay,
  applyView: flowApplyView,
  ghost: flowGhost,
  snap: FLOW_SNAP,
});
