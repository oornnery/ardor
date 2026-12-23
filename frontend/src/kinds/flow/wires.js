// FlowEditor, part 1: link rule, wire geometry and minimap. Shared by UI.flow (flow.js).
// The rule is the same as Python's (`link_error` in components/flow/flow.py).

const FLOW_NODE_W = 224; // px of a card (the CSS uses the same width via --flow-w)
const FLOW_ARROW = 8; // px of arrow length
const FLOW_PORT_R = 6; // px of port radius
const FLOW_BEND_MIN = 40; // minimum px of wire curvature
const FLOW_MINI = [132, 84]; // px of the minimap
const FLOW_MINI_PAD = 80; // px of world slack around the minimap
const SVG_NS = "http://www.w3.org/2000/svg";

function flowSvg(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}

/** Why link `edge` does not fit in `m` ("" if it fits): a node or port that does not exist, to itself, duplicate, cycle. */
function flowLinkError(m, edge) {
  const src = m.nodes.find((n) => n.id === edge.source);
  const dst = m.nodes.find((n) => n.id === edge.target);
  if (!src || !dst) return UI.t("flow.error.node");
  if (!src.outputs.includes(edge.source_port) || !dst.inputs.includes(edge.target_port)) return UI.t("flow.error.port");
  if (edge.source === edge.target) return UI.t("flow.error.self");
  const same = (e) =>
    e.source === edge.source &&
    e.source_port === edge.source_port &&
    e.target === edge.target &&
    e.target_port === edge.target_port;
  if (m.edges.some(same)) return UI.t("flow.error.dup");
  const seen = new Set();
  const todo = [edge.target];
  while (todo.length) {
    const here = todo.pop();
    if (here === edge.source) return UI.t("flow.error.cycle");
    if (seen.has(here)) continue;
    seen.add(here);
    for (const e of m.edges) if (e.source === here) todo.push(e.target);
  }
  return "";
}

/** Position (in the world) of port `i` of `n` of the node, input (`out` false) or output. */
function flowPortAt(el, node, i, n, out) {
  const size = el._size.get(node.id) || { w: FLOW_NODE_W, h: 64 };
  return { x: node.x + (out ? size.w : 0), y: node.y + (size.h * (i + 1)) / (n + 1) };
}

/** Bézier curve from a to b with the arrow tip arriving horizontally; `mid` is the label point. */
function flowCurve(a, b) {
  const bend = Math.max(FLOW_BEND_MIN, Math.abs(b.x - a.x) / 2);
  const tipX = b.x - FLOW_PORT_R - 1;
  const endX = tipX - FLOW_ARROW;
  const d = `M${a.x} ${a.y}C${a.x + bend} ${a.y} ${endX - bend} ${b.y} ${endX} ${b.y}`;
  const arrow = `M${endX} ${b.y - 4}L${tipX} ${b.y}L${endX} ${b.y + 4}z`;
  return { d, arrow, mid: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 } };
}

function flowEdgePoints(el, edge) {
  const by = el._by;
  const src = by.get(edge.source);
  const dst = by.get(edge.target);
  const oi = src.outputs.indexOf(edge.source_port);
  const ii = dst.inputs.indexOf(edge.target_port);
  return [flowPortAt(el, src, oi, src.outputs.length, true), flowPortAt(el, dst, ii, dst.inputs.length, false)];
}

function flowDrawWires(el) {
  const g = el._wires;
  g.replaceChildren();
  for (const edge of el._m.edges) {
    const [a, b] = flowEdgePoints(el, edge);
    const { d, arrow, mid } = flowCurve(a, b);
    const wire = flowSvg("g", { class: "ui-flow-wire", "data-edge": edge.id });
    wire.classList.toggle("selected", el._selE.has(edge.id));
    const title = `${el._by.get(edge.source).title} → ${el._by.get(edge.target).title}`;
    const hit = flowSvg("path", { d, class: "ui-flow-hit", tabindex: 0, role: "button" });
    hit.setAttribute(
      "aria-label",
      UI.t(edge.label ? "flow.link_from_label" : "flow.link_from", { title, label: edge.label }),
    );
    wire.append(
      flowSvg("path", { d, class: "ui-flow-line" }),
      flowSvg("path", { d: arrow, class: "ui-flow-tip" }),
      hit,
    );
    if (edge.label) {
      const text = flowSvg("text", { x: mid.x, y: mid.y, class: "ui-flow-label" });
      text.textContent = edge.label;
      wire.append(text);
    }
    g.append(wire);
  }
}

/** World box that covers all the nodes (or nothing: null). */
function flowBounds(el) {
  const nodes = el._m.nodes;
  if (!nodes.length) return null;
  const box = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  for (const n of nodes) {
    const size = el._size.get(n.id) || { w: FLOW_NODE_W, h: 64 };
    box.x0 = Math.min(box.x0, n.x);
    box.y0 = Math.min(box.y0, n.y);
    box.x1 = Math.max(box.x1, n.x + size.w);
    box.y1 = Math.max(box.y1, n.y + size.h);
  }
  return box;
}

/** What the minimap shows: the nodes plus the current window, with slack. Keeps the scale in `el._mini` for clicks. */
function flowDrawMini(el) {
  const box = flowBounds(el) || { x0: 0, y0: 0, x1: 1, y1: 1 };
  const v = el._v;
  const view = { x0: -v.x / v.k, y0: -v.y / v.k, x1: (el._box.width - v.x) / v.k, y1: (el._box.height - v.y) / v.k };
  const x0 = Math.min(box.x0, view.x0) - FLOW_MINI_PAD;
  const y0 = Math.min(box.y0, view.y0) - FLOW_MINI_PAD;
  const w = Math.max(box.x1, view.x1) + FLOW_MINI_PAD - x0;
  const h = Math.max(box.y1, view.y1) + FLOW_MINI_PAD - y0;
  const s = Math.min(FLOW_MINI[0] / w, FLOW_MINI[1] / h);
  el._mini = { x0, y0, s, ox: (FLOW_MINI[0] - w * s) / 2, oy: (FLOW_MINI[1] - h * s) / 2 };
  const g = el._miniSvg;
  g.replaceChildren();
  for (const n of el._m.nodes) {
    const size = el._size.get(n.id) || { w: FLOW_NODE_W, h: 64 };
    const r = flowSvg("rect", { class: `ui-flow-mini-node ${n.kind}`, rx: 2 });
    flowPlace(r, el._mini, n.x, n.y, size.w, size.h);
    g.append(r);
  }
  const win = flowSvg("rect", { class: "ui-flow-mini-view", rx: 2 });
  flowPlace(win, el._mini, view.x0, view.y0, view.x1 - view.x0, view.y1 - view.y0);
  g.append(win);
}

function flowPlace(rect, mini, x, y, w, h) {
  rect.setAttribute("x", mini.ox + (x - mini.x0) * mini.s);
  rect.setAttribute("y", mini.oy + (y - mini.y0) * mini.s);
  rect.setAttribute("width", Math.max(w * mini.s, 1));
  rect.setAttribute("height", Math.max(h * mini.s, 1));
}

UI.flow = Object.assign(UI.flow || {}, {
  svg: flowSvg,
  linkError: flowLinkError,
  portAt: flowPortAt,
  curve: flowCurve,
  drawWires: flowDrawWires,
  drawMini: flowDrawMini,
  bounds: flowBounds,
  width: FLOW_NODE_W,
  mini: FLOW_MINI,
});
