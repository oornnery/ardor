// FileUpload (file drop area) and TransferList (two lists with moving between them).
// `DROP_NATIVE` (extras.js) and `formSame` (form.js) are top-level in the same bundle.

// ---------------------------------------------------------------- FileUpload

const TL_SETTLE = 600; // ms until repaint with Python's value, if it did not answer the change
const UPLOAD_MAX_FILES = 10; // Python refuses more than this at a time

/** `dataTransfer.files` becomes what Python accepts: only name, size and type (the path comes from the native transport). */
const uploadFiles = (list) =>
  [...list].slice(0, UPLOAD_MAX_FILES).map((f) => ({ name: f.name || "file", size: f.size, type: f.type }));

function uploadPaint(el, p) {
  el._icon.replaceChildren(UI.icon(p.upload_icon, 20));
  el._title.textContent = p.title ?? "";
  el._desc.textContent = p.description ?? "";
  el._desc.hidden = !p.description;
  el._pick.disabled = !!p.disabled;
  el.toggleAttribute("data-disabled", !!p.disabled);
  el._list.hidden = !p.files?.length;
  el._list.replaceChildren(
    ...(p.files || []).map((file, index) => {
      const row = UI.h("li", "ui-file-upload-item");
      row.append(UI.icon(p.file_icon, 16), UI.h("span", "ui-file-upload-name", file.name));
      row.lastChild.title = file.name;
      if (file.size) row.append(UI.h("span", "ui-file-upload-size", file.size));
      if (p.removable) {
        const remove = UI.glyph("button", "ui-button ghost icon-only sm ui-file-upload-remove", "x", 14);
        remove.type = "button";
        remove.disabled = !!p.disabled;
        remove.setAttribute("aria-label", UI.t("common.remove_item", { label: file.name }));
        remove.addEventListener("click", () => {
          UI.emit(el._node.id, "remove", index);
          el._pick.focus();
        });
        row.append(remove);
      }
      return row;
    }),
  );
}

/** Drop: on native the real path reaches Python through the transport (`drop`); on the web the page sends name and size. */
function uploadWireDrop(el) {
  const carries = (ev) => [...(ev.dataTransfer?.types || [])].includes("Files");
  el.addEventListener("dragover", (ev) => {
    if (!carries(ev) || el._node.p.disabled) return;
    ev.preventDefault();
    ev.dataTransfer.dropEffect = "copy";
    el.toggleAttribute("data-over", true); // with this the children let go of the mouse and the `drop` target is the area itself
  });
  el.addEventListener("dragleave", (ev) => {
    if (!el.contains(ev.relatedTarget)) el.toggleAttribute("data-over", false);
  });
  el.addEventListener("drop", (ev) => {
    if (!carries(ev)) return;
    ev.preventDefault();
    el.toggleAttribute("data-over", false);
    if (DROP_NATIVE || el._node.p.disabled) return;
    if (UI.webRead.on(el)) UI.webRead.send(el, [...ev.dataTransfer.files]);
    else UI.emit(el._node.id, "files", uploadFiles(ev.dataTransfer.files));
  });
}

UI.kind("file-upload", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-file-upload");
    const zone = UI.h("div", "ui-file-upload-zone");
    el._icon = UI.h("span", "ui-file-upload-icon");
    el._title = UI.h("span", "ui-file-upload-title");
    el._desc = UI.h("span", "ui-file-upload-desc");
    el._pick = UI.h("button", "ui-button outline sm", UI.t("transfer.choose"));
    el._pick.type = "button";
    zone.append(el._icon, el._title, el._desc, el._pick);
    zone.addEventListener("click", () => {
      if (el._node.p.disabled) return;
      if (UI.webRead.on(el)) UI.webRead.pick(el);
      else UI.emit(el._node.id, "pick");
    });
    el._list = UI.h("ul", "ui-file-upload-list");
    el.append(zone, el._list);
    uploadPaint(el, node.p);
    uploadWireDrop(el);
    return el;
  },
  update(el, _prop, _value, node) {
    uploadPaint(el, node.p);
    return true;
  },
});

// ---------------------------------------------------------------- TransferList

const TL_AVAILABLE = 0;
const TL_CHOSEN = 1;

/** The items of each side: available in option order, chosen in the order they entered. */
function transferSides(el) {
  const options = el._node.p.options || [];
  const chosen = (el._local || el._node.p.value || [])
    .map((v) => options.find((o) => formSame(o.value, v)))
    .filter(Boolean);
  return [options.filter((o) => !chosen.includes(o)), chosen];
}

const transferVisible = (items, query) =>
  items.filter((o) => o.label.toLowerCase().includes(query.trim().toLowerCase()));

function transferItem(el, side, option, tabbable) {
  const marked = el._sel[side].has(option.value);
  const row = UI.h("div", "ui-transfer-item");
  row.setAttribute("role", "option");
  row.setAttribute("aria-selected", String(marked));
  row.tabIndex = tabbable ? 0 : -1;
  row._value = option.value;
  const box = UI.h("input", "ui-checkbox");
  box.type = "checkbox";
  box.tabIndex = -1;
  box.checked = marked;
  box.disabled = !!el._node.p.disabled;
  box.setAttribute("aria-hidden", "true");
  row.append(box, UI.h("span", "ui-transfer-label", option.label));
  row.addEventListener("focus", () => (el._cur[side] = option.value));
  row.addEventListener("click", (ev) => {
    ev.preventDefault(); // the click belongs to the whole row; the checkbox only shows the state
    row.focus();
    transferToggle(el, side, option.value);
  });
  return row;
}

function transferToggle(el, side, value) {
  if (el._node.p.disabled) return;
  const marked = el._sel[side];
  if (!marked.delete(value)) marked.add(value);
  transferPaint(el);
}

/** Moves `values` to the other side and tells Python the new list of chosen ones. */
function transferMove(el, from, values) {
  if (el._node.p.disabled || !values.length) return;
  const chosen = transferSides(el)[TL_CHOSEN].map((o) => o.value);
  const next =
    from === TL_AVAILABLE ? [...chosen, ...values] : chosen.filter((v) => !values.some((m) => formSame(m, v)));
  el._sel[from].clear();
  el._local = next; // optimistic until Python sends the value back (`update`)
  transferPaint(el);
  UI.emit(el._node.id, "change", next);
  clearTimeout(el._settle); // Python refused (no `update` arrived): goes back to its value
  el._settle = setTimeout(() => {
    el._local = null;
    transferPaint(el);
  }, TL_SETTLE);
}

/** The checked ones (in option order) or, with none checked, only the focused item. */
function transferMarked(el, side, focused) {
  const items = transferSides(el)[side];
  const marked = items.filter((o) => el._sel[side].has(o.value)).map((o) => o.value);
  return marked.length || focused === undefined ? marked : [focused];
}

function transferKey(el, side, ev) {
  const row = ev.target.closest(".ui-transfer-item");
  if (!row) return;
  const rows = [...row.parentElement.children];
  const at = rows.indexOf(row);
  const go = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: rows.length - 1 }[ev.key];
  if (go !== undefined) {
    ev.preventDefault();
    rows[Math.max(0, Math.min(go, rows.length - 1))].focus();
  } else if (ev.key === " ") {
    ev.preventDefault();
    transferToggle(el, side, row._value);
  } else if (ev.key === "Enter") {
    ev.preventDefault();
    transferMove(el, side, transferMarked(el, side, row._value));
  }
}

function transferPanel(el, side) {
  const box = UI.h("div", "ui-transfer-panel");
  box.setAttribute("role", "group");
  const head = UI.h("div", "ui-transfer-head");
  const all = UI.h("input", "ui-checkbox");
  all.type = "checkbox";
  all.addEventListener("change", () => {
    const { items } = el._panels[side];
    const visible = transferVisible(items, el._q[side]);
    for (const o of visible) el._sel[side][all.checked ? "add" : "delete"](o.value);
    transferPaint(el);
  });
  const title = UI.h("span", "ui-transfer-title");
  const count = UI.h("span", "ui-transfer-count");
  head.append(all, title, count);
  const search = UI.h("div", "ui-input ui-transfer-search");
  const field = UI.h("input", "ui-input-control");
  field.type = "search";
  field.placeholder = UI.t("common.search");
  field.addEventListener("input", () => {
    el._q[side] = field.value;
    transferPaint(el);
  });
  search.append(field);
  const list = UI.h("div", "ui-transfer-list");
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-multiselectable", "true");
  list.addEventListener("keydown", (ev) => transferKey(el, side, ev));
  box.append(head, search, list);
  return { box, all, title, count, search, field, list, items: [] };
}

function transferButton(name, onClick) {
  const btn = UI.h("button", "ui-button outline icon-only sm");
  btn.type = "button";
  btn.addEventListener("click", onClick);
  btn._icon = name;
  return btn;
}

/** Focus survives the repaint: returns to the same item, or to the neighbor from when it changed side. */
function transferRefocus(el, side, held) {
  const rows = [...el._panels[side].list.children].filter((r) => r._value !== undefined);
  const row = rows.find((r) => formSame(r._value, held.value)) || rows[Math.min(held.index, rows.length - 1)];
  row?.focus();
}

function transferPaint(el) {
  const p = el._node.p;
  const off = !!p.disabled;
  const active = document.activeElement?.closest(".ui-transfer-item");
  const sides = transferSides(el);
  const held = [TL_AVAILABLE, TL_CHOSEN]
    .filter((s) => active && el._panels[s].list.contains(active))
    .map((s) => ({ side: s, value: active._value, index: [...active.parentElement.children].indexOf(active) }))[0];
  for (const side of [TL_AVAILABLE, TL_CHOSEN]) {
    const panel = el._panels[side];
    const items = sides[side];
    const marked = el._sel[side];
    for (const v of [...marked]) if (!items.some((o) => formSame(o.value, v))) marked.delete(v);
    const visible = transferVisible(items, el._q[side]);
    const on = visible.filter((o) => marked.has(o.value)).length;
    const tabbable = visible.some((o) => formSame(o.value, el._cur[side])) ? el._cur[side] : visible[0]?.value;
    panel.items = items;
    panel.box.setAttribute("aria-label", p.titles[side]);
    panel.list.setAttribute("aria-label", p.titles[side]);
    panel.title.textContent = p.titles[side];
    panel.count.textContent = UI.t("common.n_of", { n: marked.size, total: items.length });
    panel.all.checked = !!visible.length && on === visible.length;
    panel.all.indeterminate = on > 0 && on < visible.length;
    panel.all.disabled = off || !visible.length;
    panel.all.setAttribute("aria-label", UI.t("transfer.check_all", { title: p.titles[side] }));
    panel.search.hidden = !p.searchable;
    panel.field.disabled = off;
    panel.field.setAttribute("aria-label", UI.t("transfer.search_in", { title: p.titles[side] }));
    panel.list.replaceChildren(
      ...(visible.length
        ? visible.map((o) => transferItem(el, side, o, formSame(o.value, tabbable)))
        : [UI.h("p", "ui-transfer-empty", items.length ? UI.t("transfer.nothing_found") : UI.t("transfer.empty"))]),
    );
  }
  if (held) transferRefocus(el, held.side, held);
  transferButtons(el, sides, p, off);
}

function transferButtons(el, sides, p, off) {
  const [from0, from1] = [TL_AVAILABLE, TL_CHOSEN];
  const visible = (side) => transferVisible(sides[side], el._q[side]).map((o) => o.value);
  const rules = [
    [el._btns.allRight, UI.t("transfer.all_to", { title: p.titles[1] }), visible(from0).length],
    [el._btns.right, UI.t("transfer.checked_to", { title: p.titles[1] }), transferMarked(el, from0).length],
    [el._btns.left, UI.t("transfer.checked_to", { title: p.titles[0] }), transferMarked(el, from1).length],
    [el._btns.allLeft, UI.t("transfer.all_to", { title: p.titles[0] }), visible(from1).length],
  ];
  for (const [btn, label, count] of rules) {
    btn.disabled = off || !count;
    btn.title = label;
    btn.setAttribute("aria-label", label);
    btn.replaceChildren(UI.icon(p.icons[btn._icon], 16));
  }
  el.toggleAttribute("data-disabled", off);
}

UI.kind("transfer-list", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-transfer");
    el.setAttribute("role", "group");
    Object.assign(el, { _sel: [new Set(), new Set()], _q: ["", ""], _cur: [undefined, undefined], _local: null });
    el._panels = [transferPanel(el, TL_AVAILABLE), transferPanel(el, TL_CHOSEN)];
    const visible = (side) => transferVisible(el._panels[side].items, el._q[side]).map((o) => o.value);
    el._btns = {
      allRight: transferButton("chevrons-right", () => transferMove(el, TL_AVAILABLE, visible(TL_AVAILABLE))),
      right: transferButton("chevron-right", () => transferMove(el, TL_AVAILABLE, transferMarked(el, TL_AVAILABLE))),
      left: transferButton("chevron-left", () => transferMove(el, TL_CHOSEN, transferMarked(el, TL_CHOSEN))),
      allLeft: transferButton("chevrons-left", () => transferMove(el, TL_CHOSEN, visible(TL_CHOSEN))),
    };
    const mid = UI.h("div", "ui-transfer-actions");
    mid.append(...Object.values(el._btns));
    el.append(el._panels[TL_AVAILABLE].box, mid, el._panels[TL_CHOSEN].box);
    el._node = node; // does not exist yet during `create`: the drawing needs `p`
    transferPaint(el);
    return el;
  },
  update(el, _prop, _value, node) {
    el._node = node;
    clearTimeout(el._settle);
    el._local = null;
    transferPaint(el);
    return true;
  },
});
