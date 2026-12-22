// Workspace: document tabs in nested split panes (components/workspace/workspace.py, tree.py). Every change sends the whole new layout to
// Python; nothing is moved here until Python answers. Drag and menu: input.js.

const wsRoot = (el) => el.closest(".ui-workspace");
const wsEditable = (el) => !!el._node.p.editable;
const wsPathOf = (el) => el._node.p.path;

// ---- the layout: a tree of panes ({tabs, active}) and splits ({direction, children, sizes}), copied, changed and
// sent back

const wsCopy = (el) => structuredClone(wsRoot(el)._node.p.layout);

/** The panes under `node`, in reading order. */
const wsPanes = (node) => (node.children ? node.children.flatMap(wsPanes) : [node]);

const wsPaneAt = (layout, path) => wsPanes(path.reduce((node, i) => node.children[i], layout.root))[0];

/** Drops empty panes, turns a split left with one child into that child and merges a split into its parent when
 * both lie the same way. A split whose children changed in number loses its sizes. */
function wsNorm(node) {
  if (!node.children) return node.tabs.length ? node : null;
  const kids = [];
  let merged = false;
  for (const child of node.children) {
    const kid = wsNorm(child);
    if (kid?.children && kid.direction === node.direction) {
      kids.push(...kid.children);
      merged = true;
    } else if (kid) kids.push(kid);
  }
  if (kids.length < 2) return kids[0] ?? null;
  const kept = !merged && kids.length === node.children.length;
  return { direction: node.direction, children: kids, sizes: kept ? node.sizes : [] };
}

function wsEmit(el, layout) {
  layout.root = layout.root && wsNorm(layout.root);
  UI.emit(wsRoot(el)._node.id, "change", layout);
}

/** Takes `doc` out of its pane; a neighbor tab shows in its place if it was the active one. */
function wsTake(layout, doc) {
  const pane = wsPanes(layout.root).find((p) => p.tabs.includes(doc));
  if (!pane) return;
  const at = pane.tabs.indexOf(doc);
  pane.tabs.splice(at, 1);
  if (pane.active === doc) pane.active = pane.tabs[Math.min(at, pane.tabs.length - 1)];
}

function wsActivate(el, doc) {
  const layout = wsCopy(el);
  wsPaneAt(layout, wsPathOf(el)).active = doc;
  wsEmit(el, layout);
}

function wsClose(el, doc) {
  const layout = wsCopy(el);
  wsTake(layout, doc);
  wsEmit(el, layout);
}

/** Moves `doc` into the pane at `path`, before tab number `at` (counting the other tabs of that pane). */
function wsMove(el, doc, path, at) {
  const layout = wsCopy(el);
  const target = wsPaneAt(layout, path);
  wsTake(layout, doc);
  target.tabs.splice(at, 0, doc);
  target.active = doc;
  UI.ws.focus = doc;
  wsEmit(el, layout);
}

/** Moves `doc` into a new pane next to the pane at `path`: that pane becomes a split of `direction` holding it and
 * the new pane (or the new pane joins its parent when that split already lies that way). */
function wsSplit(el, doc, path, direction) {
  const layout = wsCopy(el);
  const target = wsPaneAt(layout, path);
  if (target.tabs.length === 1 && target.tabs[0] === doc) return;
  wsTake(layout, doc);
  const old = { ...target };
  for (const key of Object.keys(target)) delete target[key];
  Object.assign(target, { direction, children: [old, { tabs: [doc], active: doc }], sizes: [] });
  UI.ws.focus = doc;
  wsEmit(el, layout);
}

// ---- tabs

function wsMark(tab) {
  const mark = UI.h("span", `ui-ws-mark${tab.running ? " running" : tab.dirty ? " dirty" : ""}`);
  mark.setAttribute("aria-hidden", "true");
  if (tab.running) mark.append(UI.h("span", "ui-spinner-inline"));
  if (tab.closable !== false) mark.append(UI.icon(UI.ICONS.x, 12));
  return mark;
}

function wsTab(pane, tab) {
  const p = pane._node.p;
  const selected = tab.id === p.active;
  const el = UI.h("div", `ui-ws-tab${selected ? " active" : ""}`);
  el.dataset.doc = tab.id;
  el.setAttribute("role", "tab");
  el.setAttribute("aria-selected", String(selected));
  if (tab.running) el.setAttribute("aria-busy", "true");
  el.setAttribute("aria-label", tab.dirty ? UI.t("workspace.unsaved", { title: tab.title }) : tab.title);
  if (selected) el.setAttribute("aria-controls", pane._slot.id);
  el.tabIndex = selected ? 0 : -1;
  if (tab.icon) el.append(UI.icon(tab.icon, 14));
  el.append(UI.h("span", "ui-ws-tab-title", tab.title));
  const editable = wsEditable(pane);
  if (tab.dirty || tab.running || (editable && tab.closable !== false)) el.append(wsMark(tab));
  if (!editable) return el;
  el.classList.add("editable");
  const closable = tab.closable !== false;
  el.addEventListener("click", (ev) => {
    if (wsRoot(pane)._dragged) return;
    if (closable && ev.target.closest(".ui-ws-mark")) wsClose(pane, tab.id);
    else if (!selected) wsActivate(pane, tab.id);
  });
  el.addEventListener("mousedown", (ev) => ev.button === 1 && ev.preventDefault()); // no autoscroll
  el.addEventListener("auxclick", (ev) => ev.button === 1 && closable && wsClose(pane, tab.id));
  UI.wsInput.wire(pane, el, tab);
  return el;
}

/** The "+" after the last tab: sends the number of this pane, in reading order. */
function wsNewButton(pane) {
  const p = pane._node.p;
  const btn = UI.h("button", "ui-ws-new");
  btn.type = "button";
  btn.setAttribute("aria-label", p.new_label);
  btn.append(UI.icon(p.new_icon, 14));
  btn.addEventListener("click", () => {
    const layout = wsCopy(pane);
    UI.emit(wsRoot(pane)._node.id, "new", wsPanes(layout.root).indexOf(wsPaneAt(layout, wsPathOf(pane))));
  });
  return btn;
}

function wsTabs(pane) {
  const p = pane._node.p;
  const bar = pane._bar;
  const had = pane._refocus || bar.contains(document.activeElement);
  bar.setAttribute("aria-label", p.label || UI.t("workspace.label"));
  bar.replaceChildren(...p.tabs.map((tab) => wsTab(pane, tab)), ...(p.new_label ? [wsNewButton(pane)] : []));
  const active = bar.querySelector(".active");
  const wanted = bar.querySelector(`[data-doc="${CSS.escape(UI.ws.focus ?? "")}"]`);
  if (wanted) UI.ws.focus = null;
  const target = wanted || active;
  if (had || wanted) target?.focus({ preventScroll: true });
  pane._refocus = (had || !!wanted) && !target; // the active tab is not there yet: the next update focuses it
  if (active?.offsetLeft < bar.scrollLeft) bar.scrollLeft = active.offsetLeft;
  else if (active) bar.scrollLeft = Math.max(bar.scrollLeft, active.offsetLeft + active.offsetWidth - bar.clientWidth);
}

// ---- keyboard: arrows, Home and End move between tabs; Delete or Ctrl+W closes; Ctrl+Tab cycles

function wsStep(pane, doc, by) {
  const tabs = pane._node.p.tabs;
  const at = tabs.findIndex((tab) => tab.id === doc);
  const next = tabs[(at + by + tabs.length) % tabs.length];
  if (next && next.id !== doc) wsActivate(pane, next.id);
}

function wsBarKeys(pane, ev) {
  const tab = ev.target.closest(".ui-ws-tab");
  if (!tab || !wsEditable(pane)) return;
  const doc = tab.dataset.doc;
  const tabs = pane._node.p.tabs;
  const meta = tabs.find((t) => t.id === doc);
  const last = tabs.length - 1;
  if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") wsStep(pane, doc, ev.key === "ArrowLeft" ? -1 : 1);
  else if (ev.key === "Home" || ev.key === "End") {
    const to = tabs[ev.key === "Home" ? 0 : last];
    if (to.id !== doc) wsActivate(pane, to.id);
  } else if ((ev.key === "Delete" || (ev.ctrlKey && ev.key.toLowerCase() === "w")) && meta.closable !== false) {
    wsClose(pane, doc);
  } else return;
  ev.preventDefault();
}

function wsPaneKeys(pane, ev) {
  if (ev.ctrlKey && ev.key === "Tab" && wsEditable(pane)) {
    ev.preventDefault();
    const doc = pane._node.p.active;
    wsStep(pane, doc, ev.shiftKey ? -1 : 1);
  }
}

// ---- kinds

UI.kind("workspace-pane", {
  create(node) {
    const el = UI.h("section", "ui-ws-pane");
    const bar = UI.h("div", "ui-ws-tabbar");
    const body = UI.h("div", "ui-ws-body");
    bar.setAttribute("role", "tablist");
    body.setAttribute("role", "tabpanel");
    body.id = `ui-ws-body-${node.id}`;
    el.append(bar, body);
    Object.assign(el, { _node: node, _bar: bar, _slot: body });
    bar.addEventListener("keydown", (ev) => wsBarKeys(el, ev));
    el.addEventListener("keydown", (ev) => wsPaneKeys(el, ev));
    wsTabs(el);
    return el;
  },
  update(el, prop) {
    if (!["tabs", "active", "path", "editable", "label", "new_label", "new_icon"].includes(prop)) return false;
    wsTabs(el);
    return true;
  },
});

/** A document stays mounted when its tab is not active: hidden, not focusable, not read out, with its scroll kept
 * (some engines drop the scroll of a box that goes display:none). */
function wsDocShow(el, active) {
  if (!active && !el.hidden) el._scroll = [el.scrollLeft, el.scrollTop];
  el.hidden = !active;
  el.inert = !active;
  if (active && el._scroll) {
    [el.scrollLeft, el.scrollTop] = el._scroll;
    el._scroll = null;
  }
}

UI.kind("workspace-doc", {
  create(node) {
    const el = UI.h("div", "ui-ws-doc");
    wsDocShow(el, node.p.active !== false);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "active") return false;
    wsDocShow(el, value !== false);
    return true;
  },
});

/** The look props: `variant="flush"` drops the border and the radius; `tab_height` is the tab strip's height. */
function wsLook(el, p) {
  el.classList.toggle("flush", p.variant === "flush");
  if (p.tab_height) el.style.setProperty("--ws-tab-height", p.tab_height);
  else el.style.removeProperty("--ws-tab-height");
}

UI.kind("workspace", {
  create(node) {
    const el = UI.h("div", "ui-workspace");
    wsLook(el, node.p);
    el.setAttribute("role", "group");
    el.setAttribute("aria-label", node.p.label || UI.t("workspace.label"));
    el.dataset.empty = node.p.empty || "";
    return el;
  },
  update(el, prop, value) {
    if (prop === "empty") el.dataset.empty = value || "";
    else if (prop === "label") el.setAttribute("aria-label", value || UI.t("workspace.label"));
    else if (prop === "variant" || prop === "tab_height") wsLook(el, el._node.p);
    else if (prop !== "layout") return false;
    return true;
  },
});

UI.ws = {
  focus: null,
  root: wsRoot,
  editable: wsEditable,
  path: wsPathOf,
  move: wsMove,
  split: wsSplit,
  close: wsClose,
};
