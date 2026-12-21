// Whiteboard: groups and layers. The order of the list is the order of the layers (last on top): the arrange
// bar moves the selection through it, groups select and move together, and the layers panel lists the shapes
// top to bottom with a lock and an eye on each.

const WB_LAYER_TEXT = 32; // characters of a shape's text shown as its name in the panel
const WB_ARRANGE = [
  ["group", "whiteboard.arrange_group", (el) => wbGroup(el, true)],
  ["ungroup", "whiteboard.arrange_ungroup", (el) => wbGroup(el, false)],
  ["forward", "whiteboard.arrange_forward", (el) => wbArrange(el, "forward")],
  ["backward", "whiteboard.arrange_backward", (el) => wbArrange(el, "backward")],
  ["front", "whiteboard.arrange_front", (el) => wbArrange(el, "front")],
  ["back", "whiteboard.arrange_back", (el) => wbArrange(el, "back")],
];
let wbLayerSeq = 0;

// ---------------------------------------------------------------- groups and order

/** `ids` plus every member of the groups they touch: a group is selected whole. */
function wbExpand(list, ids) {
  const groups = new Set(list.filter((s) => ids.has(s.id) && s.group).map((s) => s.group));
  if (!groups.size) return ids;
  return new Set([...ids, ...list.filter((s) => groups.has(s.group)).map((s) => s.id)]);
}

/** `ids` taken out of the list and put back one step up or down (`forward`, `backward`) or at an end (`front`, `back`). */
function wbReorder(list, ids, mode) {
  const picked = list.filter((s) => ids.has(s.id));
  const rest = list.filter((s) => !ids.has(s.id));
  if (mode === "front") return [...rest, ...picked];
  if (mode === "back") return [...picked, ...rest];
  const out = [...list];
  const step = mode === "forward" ? 1 : -1;
  const order = [...out.keys()];
  for (const i of mode === "forward" ? order.reverse() : order) {
    const next = out[i + step];
    if (ids.has(out[i].id) && next && !ids.has(next.id)) [out[i], out[i + step]] = [next, out[i]];
  }
  return out;
}

function wbArrange(el, mode) {
  if (!el._sel.size || el._p.readonly) return;
  const before = el._shapes;
  el._shapes = wbReorder(before, el._sel, mode);
  wbRender(el);
  UI.wb.record(el, before);
}

/** Ctrl+G ties the selected shapes in one group; Ctrl+Shift+G (`on` false) frees them. */
function wbGroup(el, on) {
  const own = wbOwn(el);
  if (el._p.readonly || (on ? own.size < 2 : !own.size)) return;
  const before = el._shapes;
  const group = on ? UI.wb.id() : "";
  el._shapes = before.map((s) => (own.has(s.id) ? { ...s, group } : s));
  wbRender(el);
  UI.wb.record(el, before);
}

/** Lock or hide (`key`) one shape; undoable like any edit. */
function wbToggle(el, id, key) {
  if (el._p.readonly) return;
  const before = el._shapes;
  el._shapes = before.map((s) => (s.id === id ? { ...s, [key]: !s[key] } : s));
  wbRender(el);
  UI.wb.record(el, before);
}

// ---------------------------------------------------------------- the panel

const wbLayerName = (s) => s.text.split("\n")[0].trim().slice(0, WB_LAYER_TEXT) || UI.wb.names[s.type];

function wbLayerButton(el, cls, label, icon, act, onClick) {
  const b = UI.h("button", `ui-wb-btn ${cls}`);
  b.type = "button";
  b.setAttribute("aria-label", label);
  b.title = label;
  b.dataset.act = act;
  if (icon) b.append(UI.icon(icon, 16));
  b.disabled = !!el._p.readonly && act !== "pick";
  b.addEventListener("click", onClick);
  return b;
}

function wbLayerRow(el, s) {
  const icons = el._p.icons || {};
  const name = wbLayerName(s);
  const li = UI.h("li", `ui-wb-layer${s.hidden ? " ui-wb-layer-off" : ""}`);
  li.dataset.layer = s.id;
  const pick = wbLayerButton(el, "ui-wb-layer-name", `Select ${name}`, icons[s.type], "pick", (ev) => {
    wbSelect(el, ev.shiftKey ? new Set([...el._sel, s.id]) : new Set([s.id]));
  });
  pick.setAttribute("aria-pressed", String(el._sel.has(s.id)));
  pick.append(UI.h("span", "ui-wb-layer-text", name));
  const lock = s.locked ? [UI.t("whiteboard.unlock"), icons.lock] : [UI.t("whiteboard.lock"), icons.unlock];
  const eye = s.hidden ? [UI.t("whiteboard.show"), icons.hide] : [UI.t("whiteboard.hide"), icons.show];
  li.append(
    pick,
    wbLayerButton(el, "ui-wb-layer-lock", `${lock[0]} ${name}`, lock[1], "lock", () => wbToggle(el, s.id, "locked")),
    wbLayerButton(el, "ui-wb-layer-eye", `${eye[0]} ${name}`, eye[1], "eye", () => wbToggle(el, s.id, "hidden")),
  );
  return li;
}

/** Fills the list; the focus stays on the same button of the same row (the list is rebuilt on every change). */
function wbLayersFill(el) {
  const at = document.activeElement;
  const [row, act] = el._layers.contains(at) ? [at.closest("[data-layer]")?.dataset.layer, at.dataset.act] : [];
  const list = UI.h("ul", "ui-wb-layer-list");
  list.setAttribute("role", "list");
  list.append(...[...el._shapes].reverse().map((s) => wbLayerRow(el, s)));
  el._layersBody.replaceChildren(list);
  if (!row) return;
  for (const li of list.children) {
    if (li.dataset.layer === row) li.querySelector(`[data-act="${act}"]`)?.focus({ preventScroll: true });
  }
}

/** Redraws the panel if it is open: at once when it holds the focus, otherwise on the next frame. */
function wbLayers(el) {
  if (!el._layers || el._layers.hidden) return;
  if (el._layers.contains(document.activeElement)) return wbLayersFill(el);
  cancelAnimationFrame(el._layersFrame);
  el._layersFrame = requestAnimationFrame(() => wbLayersFill(el));
}

function wbLayersPanel(el) {
  const panel = UI.h("div", "ui-wb-layers");
  panel.id = `ui-wb-layers-${++wbLayerSeq}`;
  panel.hidden = true;
  panel.setAttribute("role", "region");
  panel.setAttribute("aria-label", UI.t("whiteboard.layers"));
  el._layersBody = UI.h("div", "ui-wb-layers-body");
  panel.append(UI.h("div", "ui-wb-layers-head", UI.t("whiteboard.layers")), el._layersBody);
  el._layers = panel;
  return panel;
}

function wbLayersToggle(el, btn) {
  const open = el._layers.hidden;
  el._layers.hidden = !open;
  btn.setAttribute("aria-expanded", String(open));
  if (open) wbLayersFill(el);
}

/** The bar with group, order and the layers button. */
function wbArrangeBar(el, icons) {
  const panel = wbLayersPanel(el); // the caller puts `el._layers` in the board
  const bar = UI.h("div", "ui-wb-bar ui-wb-arrange");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", UI.t("whiteboard.arrange"));
  for (const [icon, label, run] of WB_ARRANGE) {
    const b = wbButton(icons[icon], UI.t(label), () => run(el));
    b.setAttribute("aria-keyshortcuts", UI.t(label).match(/\((.+)\)/)[1]);
    bar.append(b);
    if (icon === "ungroup" || icon === "back") bar.append(UI.h("span", "ui-wb-sep"));
  }
  const toggle = wbButton(icons.layers, UI.t("whiteboard.layers"), () => wbLayersToggle(el, toggle));
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-controls", panel.id);
  bar.append(toggle);
  return bar;
}

UI.wb = Object.assign(UI.wb ?? {}, {
  expand: wbExpand,
  reorder: wbReorder,
  arrange: wbArrange,
  group: wbGroup,
  layers: wbLayers,
  arrangeBar: wbArrangeBar,
});
