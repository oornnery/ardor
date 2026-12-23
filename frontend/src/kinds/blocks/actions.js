// BlockEditor, the block menu: turn into, colour, duplicate, focus and remove, for the blocks that are selected. It opens
// from the handle, Ctrl+/ or the menu key. Focus stays on the editor: the arrows, Enter and Esc come through its keydown
// (select.js calls `blocksActionsKey`).

const BLOCKS_GROUP_BLOCK = "blocks.group.block"; // the menu groups are label keys; the draw reads them
const BLOCKS_GROUP_TURN = "blocks.group.turn";
const BLOCKS_GROUP_COLOUR = "blocks.group.colour";
const BLOCKS_GROUP_APP = "app"; // the app's own entries (`actions=`, `group_actions=`): after a line, no title
const BLOCKS_ACTION_TONES = [
  ["", "blocks.tone.default"],
  ["muted", "blocks.tone.muted"],
  ["destructive", "blocks.tone.destructive"],
  ["success", "blocks.tone.success"],
  ["warning", "blocks.tone.warning"],
  ["info", "blocks.tone.info"],
];

/** `[group, label, glyph, hint, run, app entry]` for each entry, by what is selected (`run` null: disabled). */
function blocksActionItems(el) {
  const list = blocksSelList(el);
  const turn = list.some((b) => BLOCKS_TURN.includes(b.type));
  const items = [[BLOCKS_GROUP_BLOCK, UI.t("blocks.delete"), "×", "Del", () => blocksSelDelete(el)]];
  if (list.some((b) => b.type !== "view"))
    items.unshift([BLOCKS_GROUP_BLOCK, UI.t("blocks.duplicate"), "⧉", "Ctrl+D", () => blocksSelDuplicate(el)]);
  const [only, ...more] = blocksSelRoots(el);
  if (only && !more.length && only.type !== "synced" && only.type !== "view")
    items.splice(1, 0, [BLOCKS_GROUP_BLOCK, UI.t("blocks.copy_sync"), "⇄", "", () => blocksSyncedMake(el, only)]);
  if (only && !more.length && BLOCKS_CONTAINERS.includes(only.type))
    items.splice(1, 0, [BLOCKS_GROUP_BLOCK, UI.t("blocks.focus"), "⌖", "", () => blocksSetRoot(el, only.id)]);
  if (turn)
    for (const type of BLOCKS_TURN) {
      const glyph = BLOCKS_MENU.find(([t]) => t === type)[2];
      items.push([BLOCKS_GROUP_TURN, BLOCK_LABELS[type], glyph, "", () => blocksSelTurn(el, type)]);
    }
  if (list.some((b) => BLOCKS_COLORED.includes(b.type)))
    for (const [tone, name] of BLOCKS_ACTION_TONES)
      items.push([BLOCKS_GROUP_COLOUR, UI.t(name), tone ? "A" : "–", tone, () => blocksSelColor(el, tone)]);
  const { actions, group_actions } = el._node.p;
  const [name, entries, target] = more.length
    ? ["group_action", group_actions, list.map((b) => b.id)]
    : ["action", only && actions, only?.id];
  for (const a of entries || []) {
    const run = a.disabled ? null : () => blocksTell(el, name, [target, a.i]);
    items.push([BLOCKS_GROUP_APP, a.text, "", a.shortcut || "", run, a]);
  }
  return items;
}

/** Tells the app about a pick in one of its entries, after the changes: Python then has the text the user sees. */
function blocksTell(el, name, data) {
  blocksCommit(el, true);
  const tell = () => UI.emit(el._node.id, name, data);
  el._out = (el._out || Promise.resolve()).then(tell).catch(() => {});
}

function blocksActionsOpen(el, anchor = null) {
  if (!el._sel.size || el._node.p.readonly) return;
  if (!el._abox) {
    const panel = UI.h("div", "ui-menu ui-blocks-menu ui-block-actions");
    panel.setAttribute("popover", "manual");
    panel.setAttribute("role", "menu");
    panel.setAttribute("aria-label", UI.t("blocks.actions"));
    panel.id = `ui-block-actions-${el._node.id}`;
    el.append(panel);
    el._abox = panel;
  }
  blocksMenuClose(el);
  el._bmenu = { items: blocksActionItems(el), active: 0 };
  blocksActionsDraw(el);
  if (!el._abox.matches(":popover-open")) el._abox.showPopover();
  positionPanel(el._abox, anchor || el._doms.get(el._head), { side: anchor ? "right" : "bottom", align: "start" });
}

function blocksActionsDraw(el) {
  const m = el._bmenu;
  let group = "";
  const nodes = [];
  m.items.forEach(([name, label, glyph, hint, run, app], k) => {
    if (name !== group) {
      group = name;
      const sep = UI.h("div", "ui-menu-sep");
      sep.setAttribute("role", "separator");
      nodes.push(name === BLOCKS_GROUP_APP ? sep : UI.h("div", "ui-menu-label", UI.t(name)));
    }
    const item = UI.h("button", `ui-menu-item${app?.destructive ? " destructive" : ""}`);
    item.type = "button";
    item.id = `${el._abox.id}-${k}`;
    item.tabIndex = -1;
    item.setAttribute("role", "menuitem");
    if (!run) item.setAttribute("aria-disabled", "true");
    const mark = UI.h(
      "span",
      `ui-blocks-glyph${name === BLOCKS_GROUP_COLOUR && hint ? ` ui-block-tone t-${hint}` : ""}`,
      glyph,
    );
    if (app?.icon) mark.append(UI.icon(app.icon, 16));
    item.append(mark, UI.h("span", "ui-menu-text", label));
    if (hint && name !== BLOCKS_GROUP_COLOUR) item.append(UI.h("span", "ui-menu-shortcut", hint));
    item.addEventListener("pointerdown", (ev) => ev.preventDefault()); // focus stays on the editor
    item.addEventListener("pointerenter", () => {
      m.active = k;
      blocksActionsPaint(el);
    });
    item.addEventListener("click", () => {
      if (!run) return;
      blocksActionsClose(el);
      run();
    });
    nodes.push(item);
  });
  el._abox.replaceChildren(...nodes);
  blocksActionsPaint(el);
}

function blocksActionsPaint(el) {
  const items = [...el._abox.querySelectorAll(".ui-menu-item")];
  items.forEach((item, k) => {
    item.toggleAttribute("data-active", k === el._bmenu.active);
    if (k === el._bmenu.active) {
      el.setAttribute("aria-activedescendant", item.id);
      item.scrollIntoView({ block: "nearest" });
    }
  });
}

function blocksActionsClose(el) {
  if (!el._bmenu) return;
  el._bmenu = null;
  el.removeAttribute("aria-activedescendant");
  if (el._abox.matches(":popover-open")) el._abox.hidePopover();
}

/** Keys while the block menu is open; `true` when it used the key. */
function blocksActionsKey(el, ev) {
  const m = el._bmenu;
  const step = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
  if (step) {
    m.active = (m.active + step + m.items.length) % m.items.length;
    blocksActionsPaint(el);
  } else if (ev.key === "Enter" || ev.key === " ") {
    const run = m.items[m.active][4];
    if (run) {
      blocksActionsClose(el);
      run();
    }
  } else if (ev.key === "Escape") blocksActionsClose(el);
  else return false;
  ev.preventDefault();
  ev.stopPropagation(); // Esc does not close a dialog around the editor
  return true;
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksActions = { blocksTell, blocksActionsOpen, blocksActionsClose, blocksActionsKey };
