// FlowEditor, part 3: create a node ("Add" menu), rename a node, edit a wire label and go back to what Python
// has when it refuses the change. The rest of the editor is in flow.js.

const FLOW_SETTLE = 600; // ms until the flow is rebuilt from Python's data, if it did not confirm the change
const FLOW_MAX_TEXT = 200; // characters of title and label; Python refuses more (MAX_TEXT in components/flow/flow.py)
const FLOW_NEW_H = 64; // px of height assumed to center the new node before it is measured

/** The JSON with keys in a fixed order: a node created by the page and the same node coming from Python compare equal. */
function flowCanon(m) {
  const sort = (_k, v) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1)))
      : v;
  return JSON.stringify(m, sort);
}

/** The flow as Python last sent it. Patches arrive one prop at a time: a wire to a node that left stays out. */
function flowServer(el) {
  const p = el._node.p;
  const ids = new Set(p.nodes.map((n) => n.id));
  const edges = p.edges.filter((e) => ids.has(e.source) && ids.has(e.target));
  return { nodes: structuredClone(p.nodes), edges: structuredClone(edges) };
}

// If Python did not confirm the change (a handler that ignores it, or `ValueError`), go back to what it has and warn.
function flowSettle(el) {
  clearTimeout(el._settle);
  el._settle = setTimeout(() => {
    const kept = el._pend;
    el._pend = null;
    if (!el.isConnected || flowCanon(el._m) === flowCanon(flowServer(el))) return;
    el._m = flowServer(el);
    if (kept != null) el._undo.length = Math.min(el._undo.length, kept);
    el._selN = new Set([...el._selN].filter((id) => el._m.nodes.some((n) => n.id === id)));
    el._selE = new Set([...el._selE].filter((id) => el._m.edges.some((e) => e.id === id)));
    flowRender(el);
    UI.drag.say(el, UI.t("flow.change_refused"));
  }, FLOW_SETTLE);
}

// ---------------------------------------------------------------- create node

function flowNewId(el) {
  const used = new Set([...el._m.nodes, ...el._node.p.nodes].map((n) => n.id));
  let n = el._m.nodes.length + 1;
  while (used.has(`n${n}`)) n++;
  return `n${n}`;
}

/** Creates a node of model `model` with its corner at `at` (world); enters the undo history and is validated in Python. */
function flowAddNode(el, model, at) {
  const before = flowSnapshot(el);
  const id = flowNewId(el);
  const { title, kind, icon, icon_name, description, inputs, outputs } = model;
  const x = flowSnapTo(at.x);
  const y = flowSnapTo(at.y);
  el._m.nodes.push({ id, title, x, y, kind, icon, icon_name, description, inputs: [...inputs], outputs: [...outputs] });
  flowRender(el);
  flowCommit(el, before);
  flowSelect(el, [id]);
  el._cards.get(id)?.focus({ preventScroll: true });
  UI.drag.say(el, UI.t("flow.node_added", { title }));
}

/** The center of the view, in the world, minus half a card: where the node of the "Add" button is born. */
function flowCenterAt(el) {
  const v = el._v;
  return {
    x: (el._box.width / 2 - v.x) / v.k - UI.flow.width / 2,
    y: (el._box.height / 2 - v.y) / v.k - FLOW_NEW_H / 2,
  };
}

/** Model menu. `at` is the world point of the new node; `point` (screen) opens the menu at the click, otherwise under the button. */
function flowAddMenu(el, at, point) {
  const models = el._node.p.palette;
  if (!models?.length || !el._node.p.editable) return;
  const pick = (model) => flowAddNode(el, model, at || flowCenterAt(el));
  flowModelMenu(el, el._addBtn, UI.t("flow.add_node"), pick, point && { point });
}

/** Menu of the palette models of `el`, under `trigger` (or where `place` says); `pick(model)` gets the chosen one. */
function flowModelMenu(el, trigger, label, pick, place) {
  const panel = UI.h("div", "ui-menu ui-flow-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.setAttribute("aria-label", label);
  panel._trigger = trigger;
  panel._items = el._node.p.palette.map((model) => {
    const item = UI.h("button", "ui-menu-item");
    item.type = "button";
    item.setAttribute("role", "menuitem");
    item.append(UI.icon(model.icon, 14), UI.h("span", "ui-menu-text", model.title));
    item.addEventListener("click", () => {
      panel.hidePopover();
      pick(model);
    });
    return item;
  });
  panel.append(...panel._items);
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
  panel.addEventListener("toggle", (ev) => ev.newState === "closed" && panel.remove());
  el.append(panel);
  panel.showPopover();
  positionPanel(panel, trigger, place || { side: "bottom", align: "start" });
  focusFirstItem(panel);
}

// ---------------------------------------------------------------- rename

/** Text field that Enter confirms and Esc cancels; `done(value)` receives the text (or `null` if cancelled). */
function flowField(label, value, done) {
  const input = UI.h("input", "ui-flow-input");
  input.type = "text";
  input.value = value;
  input.maxLength = FLOW_MAX_TEXT;
  input.setAttribute("aria-label", label);
  let over = false;
  const end = (save, keys) => {
    if (over) return;
    over = true;
    done(save ? input.value.trim() : null, keys);
  };
  input.addEventListener("keydown", (ev) => {
    ev.stopPropagation();
    if (ev.key === "Enter") end(true, true);
    else if (ev.key === "Escape") end(false, true);
    else return;
    ev.preventDefault();
  });
  input.addEventListener("blur", () => end(true, false));
  return input;
}

function flowRename(el, id) {
  const title = el._cards.get(id)?.querySelector(".ui-flow-title");
  const node = el._by.get(id);
  if (!el._node.p.editable || !title) return;
  const input = flowField(UI.t("flow.title_of", { title: node.title }), node.title, (value, keys) => {
    const before = flowSnapshot(el);
    if (value) node.title = value;
    flowRender(el);
    if (value && flowCommit(el, before)) UI.drag.say(el, UI.t("flow.node_renamed", { title: value }));
    if (keys) el._cards.get(id)?.focus({ preventScroll: true });
  });
  title.replaceWith(input);
  input.focus();
  input.select();
}

function flowEditLabel(el, edgeId) {
  const edge = el._m.edges.find((e) => e.id === edgeId);
  if (!el._node.p.editable || !edge) return;
  const [a, b] = flowEdgePoints(el, edge);
  const { mid } = flowCurve(a, b);
  const input = flowField(UI.t("flow.wire_label"), edge.label, (value, keys) => {
    const before = flowSnapshot(el);
    input.remove();
    if (value !== null) edge.label = value;
    flowPaint(el, keys && edgeId);
    if (value !== null && flowCommit(el, before))
      UI.drag.say(el, value ? UI.t("flow.wire_labelled", { label: value }) : UI.t("flow.label_removed"));
  });
  input.classList.add("ui-flow-label-input");
  input.style.left = `${mid.x}px`;
  input.style.top = `${mid.y}px`;
  el._stage.append(input);
  input.focus();
  input.select();
}

function flowDblClick(el, ev) {
  if (!el._node.p.editable || ev.target.closest("button, input")) return;
  const card = ev.target.closest(".ui-flow-node");
  const hit = ev.target.closest(".ui-flow-hit");
  if (ev.target.closest(".ui-flow-title")) return flowRename(el, card.dataset.node);
  if (hit) return flowEditLabel(el, hit.closest(".ui-flow-wire").dataset.edge);
  if (card) return;
  const p = flowPoint(el, ev);
  flowAddMenu(el, { x: p.wx, y: p.wy }, { x: ev.clientX, y: ev.clientY });
}

UI.flow = Object.assign(UI.flow || {}, {
  settle: flowSettle,
  canon: flowCanon,
  server: flowServer,
  addMenu: flowAddMenu,
  rename: flowRename,
  editLabel: flowEditLabel,
  dblclick: flowDblClick,
});
