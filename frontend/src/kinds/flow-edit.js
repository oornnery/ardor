// FlowEditor, parte 3: criar nó (menu "Adicionar"), renomear nó, editar o rótulo do cabo e voltar ao que o Python
// tem quando ele recusa a mudança. O resto do editor está em flow.js.

const FLOW_SETTLE = 600; // ms até refazer o fluxo com os dados do Python, se ele não confirmou a mudança
const FLOW_MAX_TEXT = 200; // caracteres de título e de rótulo; o Python recusa mais (MAX_TEXT em components/flow.py)
const FLOW_NEW_H = 64; // px de altura contada para centrar o nó novo antes de ele ser medido

/** O JSON com as chaves em ordem fixa: nó criado pela página e o mesmo nó vindo do Python comparam iguais. */
function flowCanon(m) {
  const sort = (_k, v) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1)))
      : v;
  return JSON.stringify(m, sort);
}

/** O fluxo como o Python mandou por último. Os patches chegam um prop por vez: cabo para nó que saiu fica de fora. */
function flowServer(el) {
  const p = el._node.p;
  const ids = new Set(p.nodes.map((n) => n.id));
  const edges = p.edges.filter((e) => ids.has(e.source) && ids.has(e.target));
  return { nodes: structuredClone(p.nodes), edges: structuredClone(edges) };
}

// Se o Python não confirmou a mudança (handler que ignora, ou `ValueError`), volta ao que ele tem e avisa.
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
    flowSay(el, "Mudança recusada: o fluxo voltou ao que o Python tem.");
  }, FLOW_SETTLE);
}

// ---------------------------------------------------------------- criar nó

function flowNewId(el) {
  const used = new Set([...el._m.nodes, ...el._node.p.nodes].map((n) => n.id));
  let n = el._m.nodes.length + 1;
  while (used.has(`n${n}`)) n++;
  return `n${n}`;
}

/** Cria um nó do modelo `model` com o canto em `at` (mundo); entra no desfazer e é validado no Python. */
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
  flowSay(el, `Nó adicionado: ${title}`);
}

/** O centro da vista, no mundo, menos meio cartão: onde nasce o nó do botão "Adicionar". */
function flowCenterAt(el) {
  const v = el._v;
  return {
    x: (el._box.width / 2 - v.x) / v.k - UI.flow.width / 2,
    y: (el._box.height / 2 - v.y) / v.k - FLOW_NEW_H / 2,
  };
}

/** Menu de modelos. `at` é o ponto do mundo do nó novo; `point` (tela) abre o menu no clique, senão sob o botão. */
function flowAddMenu(el, at, point) {
  const models = el._node.p.palette;
  if (!models?.length || !el._node.p.editable) return;
  const panel = UI.h("div", "ui-menu ui-flow-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.setAttribute("aria-label", "Adicionar nó");
  panel._trigger = el._addBtn;
  panel._items = models.map((model) => {
    const item = UI.h("button", "ui-menu-item");
    item.type = "button";
    item.setAttribute("role", "menuitem");
    item.append(UI.icon(model.icon, 14), UI.h("span", "ui-menu-text", model.title));
    item.addEventListener("click", () => {
      panel.hidePopover();
      flowAddNode(el, model, at || flowCenterAt(el));
    });
    return item;
  });
  panel.append(...panel._items);
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
  panel.addEventListener("toggle", (ev) => ev.newState === "closed" && panel.remove());
  el.append(panel);
  panel.showPopover();
  positionPanel(panel, el._addBtn, point ? { point } : { side: "bottom", align: "start" });
  focusFirstItem(panel);
}

// ---------------------------------------------------------------- renomear

/** Campo de texto que Enter confirma e Esc cancela; `done(valor)` recebe o texto (ou `null` se cancelou). */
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
  const input = flowField(`Título de ${node.title}`, node.title, (value, keys) => {
    const before = flowSnapshot(el);
    if (value) node.title = value;
    flowRender(el);
    if (value && flowCommit(el, before)) flowSay(el, `Nó renomeado: ${value}`);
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
  const input = flowField("Rótulo do cabo", edge.label, (value, keys) => {
    const before = flowSnapshot(el);
    input.remove();
    if (value !== null) edge.label = value;
    flowPaint(el, keys && edgeId);
    if (value !== null && flowCommit(el, before)) flowSay(el, value ? `Rótulo do cabo: ${value}` : "Rótulo removido");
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
