// Graph: graph of linked notes on <canvas>. Force simulation in graph-sim.js (UI.graph); pan and zoom in canvas-view.js.

const GRAPH_RADIUS = 5; // world px of a size 1 node
const GRAPH_LABEL_K = 0.8; // below this zoom the labels vanish
const GRAPH_FONT_PX = 12;
const GRAPH_HIT_PAD = 4; // screen px of slack when hitting a node
const GRAPH_DRAG_MIN = 3; // px before a click becomes a drag
const GRAPH_REHEAT = 0.3; // heat when dragging a node
const GRAPH_SETTLE_MS = 250; // maximum time of the steps at once (mount and reduced motion)
const GRAPH_FIT_MAX_K = 1.6; // maximum zoom when fitting to the screen
const GRAPH_DIM = 0.14; // opacity of what is not a neighbor of the node under the pointer
const GRAPH_REFIT_EVERY = 12; // frames between refits while the user has not touched the view
const GRAPH_PALETTE = ["--chart-1", "--chart-2", "--chart-3", "--chart-4", "--chart-5"];
const GRAPH_TOKENS = ["--foreground", "--muted-foreground", "--background", "--primary", "--ring"];
const graphCalm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

function graphReadColors(el) {
  const css = getComputedStyle(el);
  const read = (name) => css.getPropertyValue(name).trim() || "gray";
  el._c = Object.fromEntries(GRAPH_TOKENS.map((t) => [t, read(t)]));
  el._palette = GRAPH_PALETTE.map(read);
  el._font = `${GRAPH_FONT_PX}px ${css.fontFamily}`;
}

// ---------------------------------------------------------------- data

function graphLoad(el) {
  const p = el._node.p;
  const old = el._ids && new Map(el._ids.map((id, i) => [id, { x: el._sim.x[i], y: el._sim.y[i] }]));
  el._data = p.nodes;
  el._ids = p.nodes.map((n) => n.id);
  el._idx = new Map(el._ids.map((id, i) => [id, i]));
  el._adj = p.nodes.map(() => []);
  for (const [a, b] of p.links) {
    el._adj[a].push(b);
    el._adj[b].push(a);
  }
  const groups = [...new Set(p.nodes.map((n) => n.group).filter(Boolean))];
  el._color = p.nodes.map((n) => (n.group ? groups.indexOf(n.group) % GRAPH_PALETTE.length : -1));
  el._r = p.nodes.map((n) => GRAPH_RADIUS * Math.sqrt(n.size));
  el._sim = UI.graph.create(p.nodes.length, p.links, old && p.nodes.map((n) => old.get(n.id)));
  el._hover = -1;
  el._sel = p.selected == null ? -1 : (el._idx.get(p.selected) ?? -1);
  el._focus = Math.min(el._focus ?? -1, p.nodes.length - 1);
  graphList(el);
}

function graphList(el) {
  const items = el._data.map((n, i) => {
    const li = UI.h("li", "ui-graph-item", UI.t("graph.links", { label: n.label, count: el._adj[i].length }));
    li.id = `${el._uid}-${i}`;
    li.setAttribute("role", "option");
    li.setAttribute("aria-selected", String(i === el._sel));
    return li;
  });
  el._list.replaceChildren(...items);
  graphActive(el);
}

function graphActive(el) {
  if (el._focus >= 0) el._list.setAttribute("aria-activedescendant", `${el._uid}-${el._focus}`);
  else el._list.removeAttribute("aria-activedescendant");
}

// ---------------------------------------------------------------- drawing

const graphWorld = (el, ev) => {
  const r = el._canvas.getBoundingClientRect();
  return { x: (ev.clientX - r.left - el._v.x) / el._v.k, y: (ev.clientY - r.top - el._v.y) / el._v.k };
};

function graphNodeAt(el, ev) {
  const w = graphWorld(el, ev);
  const { x, y } = el._sim;
  for (let i = el._sim.n - 1; i >= 0; i--) {
    const reach = el._r[i] + GRAPH_HIT_PAD / el._v.k;
    if ((x[i] - w.x) ** 2 + (y[i] - w.y) ** 2 <= reach * reach) return i;
  }
  return -1;
}

function graphLit(el) {
  const listFocused = document.activeElement === el._list;
  const at = el._hover >= 0 ? el._hover : listFocused ? el._focus : -1;
  return at >= 0 ? new Set([at, ...el._adj[at]]) : null;
}

function graphEdges(el, lit, at) {
  const { ctx, _c: c, _sim: sim } = el;
  ctx.lineWidth = 1 / el._v.k;
  for (const strong of [false, true]) {
    ctx.beginPath();
    for (const [a, b] of sim.links) {
      if (lit && (a === at || b === at) !== strong) continue;
      if (!lit && strong) continue;
      ctx.moveTo(sim.x[a], sim.y[a]);
      ctx.lineTo(sim.x[b], sim.y[b]);
    }
    ctx.strokeStyle = strong ? c["--foreground"] : c["--muted-foreground"];
    ctx.globalAlpha = strong ? 0.85 : lit ? GRAPH_DIM * 0.6 : 0.4;
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

function graphNodes(el, lit) {
  const { ctx, _c: c, _sim: sim, _v: v } = el;
  const listFocused = document.activeElement === el._list;
  for (let i = 0; i < sim.n; i++) {
    const r = Math.max(el._r[i], 2 / v.k);
    ctx.globalAlpha = lit && !lit.has(i) ? GRAPH_DIM : 1;
    ctx.beginPath();
    ctx.arc(sim.x[i], sim.y[i], r, 0, 2 * Math.PI);
    ctx.fillStyle = el._color[i] < 0 ? c["--muted-foreground"] : el._palette[el._color[i]];
    ctx.fill();
    const ring = i === el._sel ? c["--primary"] : listFocused && i === el._focus ? c["--ring"] : null;
    if (ring || i === el._hover) {
      ctx.lineWidth = 2 / v.k;
      ctx.strokeStyle = ring || c["--foreground"];
      ctx.beginPath();
      ctx.arc(sim.x[i], sim.y[i], r + 3 / v.k, 0, 2 * Math.PI);
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
}

function graphLabels(el, lit) {
  const { ctx, _c: c, _sim: sim, _v: v } = el;
  const always = new Set([el._hover, el._sel, document.activeElement === el._list ? el._focus : -1]);
  const crowd = el._node.p.labels && v.k >= GRAPH_LABEL_K;
  ctx.font = el._font;
  ctx.textAlign = "center";
  ctx.lineWidth = 3;
  ctx.lineJoin = "round";
  for (let i = 0; i < sim.n; i++) {
    if (!(always.has(i) || (crowd && (!lit || lit.has(i))))) continue;
    const sx = sim.x[i] * v.k + v.x;
    const sy = sim.y[i] * v.k + v.y + el._r[i] * v.k + GRAPH_FONT_PX;
    if (sx < 0 || sy < 0 || sx > el._w || sy > el._h + GRAPH_FONT_PX) continue;
    ctx.globalAlpha = lit && !lit.has(i) ? GRAPH_DIM : 1;
    ctx.strokeStyle = c["--background"];
    ctx.strokeText(el._data[i].label, sx, sy);
    ctx.fillStyle = c["--foreground"];
    ctx.fillText(el._data[i].label, sx, sy);
  }
  ctx.globalAlpha = 1;
}

function graphDraw(el) {
  const { ctx, _v: v, _dpr: dpr } = el;
  const lit = graphLit(el);
  const at = el._hover >= 0 ? el._hover : document.activeElement === el._list ? el._focus : -1;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, el._w, el._h);
  ctx.setTransform(dpr * v.k, 0, 0, dpr * v.k, dpr * v.x, dpr * v.y);
  graphEdges(el, lit, at);
  graphNodes(el, lit);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  graphLabels(el, lit);
}

// ---------------------------------------------------------------- loop

function graphFit(el) {
  const { x, y, n } = el._sim;
  if (!n || !el._w) return;
  const box = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  for (let i = 0; i < n; i++) {
    box.x0 = Math.min(box.x0, x[i]);
    box.y0 = Math.min(box.y0, y[i]);
    box.x1 = Math.max(box.x1, x[i]);
    box.y1 = Math.max(box.y1, y[i]);
  }
  UI.viewport.fit(el._v, box, el._w, el._h, GRAPH_FIT_MAX_K);
}

function graphFrame(el) {
  el._raf = 0;
  if (!el.isConnected) return;
  if (el._visible && el._sim.alpha > UI.graph.min) {
    el._hot = UI.graph.step(el._sim); // one step per frame: cools in ~5 s
    el._frames = (el._frames || 0) + 1;
    if (!el._touched && (!el._hot || el._frames % GRAPH_REFIT_EVERY === 0)) graphFit(el);
  }
  graphDraw(el);
  if (el._visible && el._sim.alpha > UI.graph.min) graphSchedule(el);
}

function graphSchedule(el) {
  if (!el._raf) el._raf = requestAnimationFrame(() => graphFrame(el));
}

/** Heats the simulation (with reduced motion, solves everything at once and draws only the result). */
function graphKick(el, alpha = 1) {
  el._sim.alpha = Math.max(el._sim.alpha, alpha);
  if (graphCalm()) {
    UI.graph.run(el._sim, GRAPH_SETTLE_MS);
    if (!el._touched) graphFit(el);
  }
  graphSchedule(el);
}

function graphResize(el) {
  const r = el._canvas.getBoundingClientRect();
  el._dpr = window.devicePixelRatio || 1;
  el._w = Math.round(r.width);
  el._h = Math.round(r.height);
  el._canvas.width = Math.round(el._w * el._dpr);
  el._canvas.height = Math.round(el._h * el._dpr);
  if (!el._touched) graphFit(el);
  graphSchedule(el);
}

// ---------------------------------------------------------------- pointer

function graphSelect(el, i) {
  el._sel = i;
  el._focus = i;
  graphActive(el);
  for (const [k, li] of [...el._list.children].entries()) li.setAttribute("aria-selected", String(k === i));
  graphSchedule(el);
  if (i >= 0) UI.emit(el._node.id, "select", el._ids[i]);
}

function graphDragNode(el, i, ev) {
  const start = graphWorld(el, ev);
  const sim = el._sim;
  const from = { x: sim.x[i], y: sim.y[i] };
  let moved = false;
  sim.fixed[i] = 1;
  UI.viewport.track(
    ev,
    (e, dx, dy) => {
      moved ||= Math.hypot(dx, dy) > GRAPH_DRAG_MIN;
      if (!moved) return;
      const w = graphWorld(el, e);
      sim.x[i] = from.x + w.x - start.x;
      sim.y[i] = from.y + w.y - start.y;
      graphKick(el, GRAPH_REHEAT);
    },
    () => {
      sim.fixed[i] = 0;
      if (!moved) graphSelect(el, i);
      else graphKick(el, GRAPH_REHEAT);
    },
  );
}

function graphPan(el, ev) {
  const v0 = { ...el._v };
  el._canvas.classList.add("panning");
  UI.viewport.track(
    ev,
    (_e, dx, dy) => {
      el._touched = true;
      el._v.x = v0.x + dx;
      el._v.y = v0.y + dy;
      graphDraw(el);
    },
    () => el._canvas.classList.remove("panning"),
  );
}

function graphHover(el, ev) {
  const i = ev.type === "pointerleave" ? -1 : graphNodeAt(el, ev);
  if (i === el._hover) return;
  el._hover = i;
  el._canvas.classList.toggle("over", i >= 0);
  graphSchedule(el);
}

// ---------------------------------------------------------------- keyboard

function graphKey(el, ev) {
  const n = el._sim.n;
  const move = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[ev.key];
  if (move !== undefined && n) el._focus = Math.max(0, Math.min(n - 1, el._focus < 0 ? 0 : el._focus + move));
  else if (ev.key === "Home") el._focus = 0;
  else if (ev.key === "End") el._focus = n - 1;
  else if (ev.key === "Enter" && el._focus >= 0) graphSelect(el, el._focus);
  else return;
  ev.preventDefault();
  graphActive(el);
  graphReveal(el);
  graphSchedule(el);
}

/** Pans the view if the focused node left the screen. */
function graphReveal(el) {
  const i = el._focus;
  if (i < 0) return;
  const sx = el._sim.x[i] * el._v.k + el._v.x;
  const sy = el._sim.y[i] * el._v.k + el._v.y;
  if (sx >= 0 && sy >= 0 && sx <= el._w && sy <= el._h) return;
  el._touched = true;
  el._v.x = el._w / 2 - el._sim.x[i] * el._v.k;
  el._v.y = el._h / 2 - el._sim.y[i] * el._v.k;
}

// ---------------------------------------------------------------- mount

function graphWatch(el) {
  // the observers only start after the element enters the page (before that, the first notice is wrong)
  new ResizeObserver(() => {
    if (!el._watching) {
      el._watching = true;
      new IntersectionObserver(([entry]) => {
        el._visible = entry.isIntersecting;
        graphSchedule(el);
      }).observe(el);
    }
    graphReadColors(el);
    graphResize(el);
  }).observe(el);
  const theme = new MutationObserver(() => {
    if (!el.isConnected) return theme.disconnect();
    graphReadColors(el);
    graphSchedule(el);
  });
  theme.observe(document.documentElement, { attributes: true, attributeFilter: ["class", "style"] });
}

let graphSeq = 0;

UI.kind("graph", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-graph");
    el._uid = `ui-graph-${++graphSeq}`;
    el._canvas = UI.h("canvas", "ui-graph-canvas");
    el._canvas.setAttribute("role", "img");
    el._canvas.setAttribute(
      "aria-label",
      UI.t("graph.summary", { label: node.p.label || UI.t("graph.default_label"), count: node.p.nodes.length }),
    );
    el._list = UI.h("ul", "ui-graph-list");
    el._list.setAttribute("role", "listbox");
    el._list.setAttribute("aria-label", node.p.label || UI.t("graph.label"));
    el._list.tabIndex = 0;
    el.append(el._canvas, el._list);
    Object.assign(el, { _v: UI.viewport.make(), _w: 0, _h: 0, _dpr: 1, _visible: true, _touched: false });
    el.ctx = el._canvas.getContext("2d");
    return el;
  },
  mounted(el, node) {
    el._node = node;
    graphReadColors(el);
    graphLoad(el);
    el._canvas.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      const i = graphNodeAt(el, ev);
      if (i >= 0) graphDragNode(el, i, ev);
      else graphPan(el, ev);
    });
    for (const type of ["pointermove", "pointerleave"]) el._canvas.addEventListener(type, (ev) => graphHover(el, ev));
    el._canvas.addEventListener("dblclick", (ev) => {
      if (graphNodeAt(el, ev) >= 0) return;
      el._touched = false;
      graphFit(el);
      graphDraw(el);
    });
    el._canvas.addEventListener(
      "wheel",
      (ev) => {
        ev.preventDefault();
        el._touched = true;
        UI.viewport.wheel(ev, el._v, el._canvas.getBoundingClientRect(), true);
        graphDraw(el);
      },
      { passive: false },
    );
    el._list.addEventListener("keydown", (ev) => graphKey(el, ev));
    for (const type of ["focus", "blur"]) el._list.addEventListener(type, () => graphSchedule(el));
    graphResize(el);
    graphKick(el);
    graphWatch(el);
  },
  update(el, prop) {
    if (prop === "selected") {
      el._sel = el._node.p.selected == null ? -1 : (el._idx.get(el._node.p.selected) ?? -1);
      for (const [k, li] of [...el._list.children].entries()) li.setAttribute("aria-selected", String(k === el._sel));
    } else if (prop === "nodes" || prop === "links") {
      const p = el._node.p;
      const same =
        JSON.stringify(p.nodes) === JSON.stringify(el._data) &&
        JSON.stringify(p.links) === JSON.stringify(el._sim.links);
      if (same) return true;
      graphLoad(el);
      graphKick(el, GRAPH_REHEAT);
    } else if (prop !== "labels") return false;
    graphSchedule(el);
    return true;
  },
});
