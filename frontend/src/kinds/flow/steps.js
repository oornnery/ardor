// FlowSteps: an ordered list of steps, with blocks that hold other lists. The model (`el._m`) is the nested array Python
// sent; each change is drawn at once, enters the undo history and goes to Python whole. Moving is sortable/drag.js.

const stepsCopy = (steps) => JSON.parse(JSON.stringify(steps));
const stepsBranches = (step) => [step.steps, step.otherwise].filter(Boolean);

/** The array step `id` is in and its position there. */
function stepsFind(steps, id) {
  const at = steps.findIndex((s) => s.id === id);
  if (at >= 0) return [steps, at];
  for (const branch of steps.flatMap(stepsBranches)) {
    const found = stepsFind(branch, id);
    if (found) return found;
  }
  return null;
}

const stepsIds = (steps) => steps.flatMap((s) => [s.id, ...stepsBranches(s).flatMap(stepsIds)]);

// ---------------------------------------------------------------- history

/** Tells Python; if it does not confirm, goes back to what it has, history included. */
function stepsSend(el, history) {
  el._kept ??= history;
  const wire = ({ id, title, kind, icon_name, steps, otherwise }) => ({
    id,
    title,
    kind,
    icon_name,
    steps: steps?.map(wire) ?? null,
    otherwise: otherwise?.map(wire) ?? null,
  });
  UI.emit(el._node.id, "change", el._m.map(wire));
  clearTimeout(el._settle);
  el._settle = setTimeout(() => {
    const kept = el._kept;
    el._kept = null;
    if (!el.isConnected || flowCanon(el._m) === flowCanon(el._node.p.steps)) return;
    el._m = stepsCopy(el._node.p.steps);
    Object.assign(el, kept);
    stepsRender(el);
    UI.drag.say(el, UI.t("flow.change_refused"));
  }, FLOW_SETTLE);
}

const stepsHistory = (el) => ({ _undo: el._undo.slice(), _redo: el._redo.slice() });

/** Runs `edit` on the model; if it changed something, draws, records it to be undone and tells Python. */
function stepsChange(el, edit) {
  const before = JSON.stringify(el._m);
  const history = stepsHistory(el);
  edit();
  if (JSON.stringify(el._m) === before) return false;
  el._undo.push(before);
  if (el._undo.length > FLOW_HISTORY) el._undo.shift();
  el._redo = [];
  stepsRender(el);
  stepsSend(el, history);
  return true;
}

function stepsRestore(el, redo) {
  const [from, to] = redo ? [el._redo, el._undo] : [el._undo, el._redo];
  if (!from.length) return;
  const history = stepsHistory(el);
  to.push(JSON.stringify(el._m));
  el._m = JSON.parse(from.pop());
  stepsRender(el);
  stepsSend(el, history);
  UI.drag.say(el, UI.t(redo ? "blocks.redone" : "blocks.undone"));
}

// ---------------------------------------------------------------- edits

/** `find` gives the list now: the steps may have changed while the menu was open. */
function stepsAdd(el, find, model) {
  const list = find();
  if (!list) return;
  const used = new Set([...stepsIds(el._m), ...stepsIds(el._node.p.steps)]);
  let n = 1;
  const fresh = (step) => {
    while (used.has(`s${n}`)) n++;
    used.add(`s${n}`);
    const branch = (steps) => steps?.map(fresh) ?? null;
    return { ...step, id: `s${n}`, steps: branch(step.steps), otherwise: branch(step.otherwise) };
  };
  const step = fresh(model);
  stepsChange(el, () => list.push(step));
  stepsFocus(el, step.id, "ui-steps-title");
  UI.drag.say(el, UI.t("flow.steps.added", { title: step.title }));
}

function stepsRemove(el, id) {
  const [list, at] = stepsFind(el._m, id);
  const { title } = list[at];
  stepsChange(el, () => list.splice(at, 1));
  const next = list[at] || list[at - 1];
  if (next) stepsFocus(el, next.id, "ui-steps-title");
  UI.drag.say(el, UI.t("flow.steps.removed", { title }));
}

function stepsRename(el, id, button) {
  const { title } = stepsStep(el, id);
  const input = flowField(UI.t("flow.steps.edit", { title }), title, (value, keys) => {
    const step = stepsStep(el, id);
    if (value && step && stepsChange(el, () => (step.title = value)))
      UI.drag.say(el, UI.t("flow.steps.renamed", { title: value }));
    else if (input.isConnected) input.replaceWith(button);
    if (keys) stepsFocus(el, id, "ui-steps-title");
  });
  button.replaceWith(input);
  input.focus();
  input.select();
}

function stepsStep(el, id) {
  const found = stepsFind(el._m, id);
  return found?.[0][found[1]];
}

/** A step dropped `before` or `after` the step `target`, or `into` the empty `list`. */
function stepsDrop(el, list, id, target, place) {
  stepsChange(el, () => {
    const [from, at] = stepsFind(el._m, id);
    const [step] = from.splice(at, 1);
    const beside = list.findIndex((s) => s.id === target);
    list.splice(place === "into" ? 0 : beside + (place === "after" ? 1 : 0), 0, step);
  });
}

// ---------------------------------------------------------------- drawing

function stepsHead(el, item, step) {
  const { editable, icons } = el._node.p;
  const head = UI.h("div", "ui-steps-head");
  const icon = UI.h("span", "ui-steps-icon");
  icon.append(UI.icon(step.icon, 14));
  const title = UI.h(editable ? "button" : "span", "ui-steps-title", step.title);
  head.append(icon, title);
  if (!editable) return head;
  title.type = "button";
  title.setAttribute("aria-label", UI.t("flow.steps.edit", { title: step.title }));
  title.addEventListener("click", () => stepsRename(el, step.id, title));
  const remove = flowButton(UI.t("common.remove_item", { label: step.title }), UI.icon(icons.x, 14), () =>
    stepsRemove(el, step.id),
  );
  head.prepend(UI.sort.grip(item, icons.grip));
  head.append(remove);
  return head;
}

function stepsItem(el, step) {
  const item = UI.h("div", "ui-sort-item ui-steps-item");
  item.setAttribute("role", "listitem");
  item.dataset.item = step.id;
  item._title = step.title;
  item.append(stepsHead(el, item, step));
  for (const name of ["steps", "otherwise"]) {
    if (!step[name]) continue;
    const branch = UI.h("div", "ui-steps-branch");
    const said = step.otherwise && UI.t(name === "steps" ? "flow.steps.then" : "flow.steps.else");
    if (said) branch.append(UI.h("span", "ui-steps-name", said));
    const label = said ? UI.t("flow.steps.branch", { title: step.title, branch: said }) : step.title;
    branch.append(stepsList(el, () => stepsStep(el, step.id)?.[name], label));
    item.append(branch);
  }
  return item;
}

/** One list, which `find` gives from the model: its steps and, with a palette, the button that adds one at the end. */
function stepsList(el, find, label) {
  const steps = find();
  const { palette, editable, icons } = el._node.p;
  const box = UI.h("div", "ui-steps-list");
  const list = UI.h("div", "ui-sort");
  list.setAttribute("role", "list");
  list.setAttribute("aria-label", label);
  list.dataset.empty = editable ? UI.t("sortable.empty") : "";
  list._sort = {
    group: el,
    label,
    say: (text) => UI.drag.say(el, text),
    drop: (id, target, place) => stepsDrop(el, steps, id, target, place),
  };
  list.append(...steps.map((step) => stepsItem(el, step)));
  box.append(list);
  if (!editable || !palette) return box;
  const add = UI.h("button", "ui-steps-add");
  add.type = "button";
  add.setAttribute("aria-haspopup", "menu");
  add.append(UI.icon(icons.plus, 14), UI.h("span", "", UI.t("flow.steps.add")));
  add.addEventListener("click", () => flowModelMenu(el, add, UI.t("flow.steps.add"), (m) => stepsAdd(el, find, m)));
  box.append(add);
  return box;
}

function stepsFocus(el, id, cls) {
  el.querySelector(`[data-item="${CSS.escape(id)}"] .${cls}`)?.focus({ preventScroll: true });
}

/** Draws the model again; the focus stays on the same control of the same step, or at least in the component. */
function stepsRender(el) {
  const had = document.activeElement;
  const inside = el._body.contains(had);
  const id = had?.closest(".ui-steps-item")?.dataset.item;
  const label = el._node.p.label || UI.t("flow.steps.label");
  el._body.replaceChildren(stepsList(el, () => el._m, label));
  el._bar.hidden = !el._node.p.editable;
  el._buttons[0].setAttribute("aria-disabled", String(!el._undo.length));
  el._buttons[1].setAttribute("aria-disabled", String(!el._redo.length));
  if (!inside) return;
  if (id) stepsFocus(el, id, had.classList.contains("ui-sort-grip") ? "ui-sort-grip" : "ui-steps-title");
  if (!el.contains(document.activeElement)) el.focus({ preventScroll: true });
}

function stepsKey(el, ev) {
  if (!el._node.p.editable || UI.sort.holding()) return;
  const key = ev.key.toLowerCase();
  const control = ev.target.closest(".ui-steps-title, .ui-sort-grip");
  if ((ev.ctrlKey || ev.metaKey) && (key === "z" || key === "y")) stepsRestore(el, key === "y" || ev.shiftKey);
  else if (key === "delete" && control) stepsRemove(el, control.closest(".ui-steps-item").dataset.item);
  else return;
  ev.preventDefault();
}

UI.kind("flow-steps", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-steps");
    const { icons } = node.p;
    el.tabIndex = -1; // takes the focus when the control that had it is gone, so Ctrl+Z still works
    el.setAttribute("role", "group");
    el.setAttribute("aria-label", node.p.label || UI.t("flow.steps.label"));
    el._node = node; // the first draw already needs the node (the core restores it later)
    el._live = UI.drag.region("assertive");
    el._bar = UI.h("div", "ui-steps-bar");
    el._buttons = [
      flowButton(UI.t("whiteboard.undo"), UI.icon(icons.undo, 14), () => stepsRestore(el, false)),
      flowButton(UI.t("whiteboard.redo"), UI.icon(icons.redo, 14), () => stepsRestore(el, true)),
    ];
    el._bar.append(...el._buttons);
    el._body = UI.h("div", "ui-steps-body");
    el.append(el._bar, el._body, el._live);
    Object.assign(el, { _m: stepsCopy(node.p.steps), _undo: [], _redo: [], _kept: null });
    stepsRender(el);
    el.addEventListener("keydown", (ev) => stepsKey(el, ev));
    return el;
  },
  update(el, prop) {
    if (!["steps", "editable", "palette"].includes(prop)) return false;
    const same = flowCanon(el._m) === flowCanon(el._node.p.steps);
    if (prop === "steps" && same) {
      el._kept = null; // confirmed: a later refusal goes back to here
      return true;
    }
    el._m = stepsCopy(el._node.p.steps);
    stepsRender(el);
    return true;
  },
});
