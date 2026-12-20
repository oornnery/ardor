// FlowEditor, parte 2: teclado (Tab entre nós, setas movem, Delete, desfazer) e ligar por teclado (tecla C).

const FLOW_BIG_STEP = 5; // quantas casas da grade uma seta com Shift anda
const FLOW_ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

function flowPortEl(el, id, port) {
  return el._stage.querySelector(`.ui-flow-port.in[data-node="${CSS.escape(id)}"][data-port="${CSS.escape(port)}"]`);
}

function flowNudge(el, card, ev) {
  if (!el._node.p.editable) return;
  const [dx, dy] = FLOW_ARROWS[ev.key];
  const id = card.dataset.node;
  const ids = el._selN.has(id) ? [...el._selN] : [id];
  const step = UI.flow.snap * (ev.shiftKey ? FLOW_BIG_STEP : 1);
  const before = UI.flow.snapshot(el);
  for (const i of ids) {
    const n = el._by.get(i);
    n.x += dx * step;
    n.y += dy * step;
    el._cards.get(i).style.transform = `translate(${n.x}px, ${n.y}px)`;
  }
  UI.flow.paint(el);
  UI.flow.commit(el, before);
}

// ---------------------------------------------------------------- ligar por teclado

function flowLinkShow(el) {
  const { id, sp, cands, i } = el._link;
  for (const p of el._stage.querySelectorAll(".ui-flow-port.hot")) p.classList.remove("hot");
  const to = cands[i];
  const src = el._by.get(id);
  const dst = el._by.get(to.id);
  flowPortEl(el, to.id, to.port)?.classList.add("hot");
  const from = UI.flow.portAt(el, src, src.outputs.indexOf(sp), src.outputs.length, true);
  UI.flow.ghost(el, from, UI.flow.portAt(el, dst, dst.inputs.indexOf(to.port), dst.inputs.length, false));
  UI.flow.say(el, `Destino ${i + 1} de ${cands.length}: ${dst.title}. Enter liga, Tab troca, Esc cancela`);
}

function flowLinkStart(el, id) {
  if (!el._node.p.editable) return;
  const src = el._by.get(id);
  const sp = src.outputs[0];
  const cands = [];
  for (const n of el._m.nodes)
    for (const port of n.inputs) {
      const edge = { source: id, source_port: sp, target: n.id, target_port: port };
      if (sp && !UI.flow.linkError(el._m, edge)) cands.push({ id: n.id, port });
    }
  if (!cands.length) return UI.flow.say(el, `${src.title} não tem destino possível`);
  el._link = { id, sp, cands, i: 0 };
  flowLinkShow(el);
}

function flowLinkEnd(el, confirm) {
  const { id, sp, cands, i } = el._link;
  el._link = null;
  for (const p of el._stage.querySelectorAll(".ui-flow-port.hot")) p.classList.remove("hot");
  UI.flow.ghost(el);
  if (confirm) UI.flow.addEdge(el, id, sp, cands[i].id, cands[i].port);
  else UI.flow.say(el, "Ligação cancelada");
  el._cards.get(id)?.focus({ preventScroll: true });
}

function flowLinkKey(el, ev) {
  const link = el._link;
  if (ev.key === "Tab") {
    link.i = (link.i + (ev.shiftKey ? -1 : 1) + link.cands.length) % link.cands.length;
    flowLinkShow(el);
  } else if (ev.key === "Enter") flowLinkEnd(el, true);
  else if (ev.key === "Escape") flowLinkEnd(el, false);
  else return;
  ev.preventDefault();
}

// ---------------------------------------------------------------- teclas

function flowCardKey(el, card, ev) {
  const id = card.dataset.node;
  if (ev.key === "Enter") UI.flow.select(el, [id]);
  else if (ev.key === "F2") UI.flow.rename(el, id);
  else if (ev.key in FLOW_ARROWS) flowNudge(el, card, ev);
  else if (ev.key.toLowerCase() === "c" && !ev.ctrlKey && !ev.metaKey) flowLinkStart(el, id);
  else return;
  ev.preventDefault();
}

function flowKey(el, ev) {
  if (el._link) return flowLinkKey(el, ev);
  const mod = ev.ctrlKey || ev.metaKey;
  const key = ev.key.toLowerCase();
  const card = ev.target.closest?.(".ui-flow-node");
  const hit = ev.target.closest?.(".ui-flow-hit");
  if (ev.target.closest?.("input")) return;
  if (ev.target.closest?.("button") && key !== "delete") return;
  if (key === " ") el._space = true;
  else if (mod && (key === "z" || key === "y")) {
    const redo = key === "y" || ev.shiftKey;
    UI.flow.restore(el, redo ? el._redo : el._undo, redo ? el._undo : el._redo);
  } else if (key === "delete" || key === "backspace") {
    if (card && !el._selN.has(card.dataset.node)) UI.flow.select(el, [card.dataset.node]);
    if (hit) UI.flow.select(el, [], [hit.closest(".ui-flow-wire").dataset.edge]);
    UI.flow.remove(el);
  } else if (key === "+" || key === "=") UI.flow.zoomBy(el, 1.2);
  else if (key === "-") UI.flow.zoomBy(el, 1 / 1.2);
  else if (key === "0") UI.flow.fit(el);
  else if (hit && key === "enter") UI.flow.select(el, [], [hit.closest(".ui-flow-wire").dataset.edge]);
  else if (hit && key === "f2") UI.flow.editLabel(el, hit.closest(".ui-flow-wire").dataset.edge);
  else if (card) return flowCardKey(el, card, ev);
  else return;
  ev.preventDefault();
}

UI.flow = Object.assign(UI.flow || {}, { key: flowKey });
