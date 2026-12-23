// Virtual table: the header. Sort, column menu, drag to reorder, resize.

const DATA_MIN_COL = 56; // minimum width (px) when dragging a column's edge
const DATA_FLEX_COL = "minmax(6rem, 1fr)"; // without width=: takes the space left, and past this the table scrolls

// Grid columns: [checkbox] + columns + [actions menu]. `widths` comes from dragging the edge.
function dataCols(p, widths) {
  const columns = p.columns || [];
  const parts = columns.map((col, i) => {
    const w = widths?.[i];
    if (w != null) return i === columns.length - 1 ? `minmax(${w}px, 1fr)` : `${w}px`;
    if (col.width == null) return DATA_FLEX_COL;
    return typeof col.width === "number" ? `${col.width}px` : String(col.width);
  });
  if (p.checked != null) parts.unshift("2.5rem");
  if (p.actions) parts.push("3rem");
  return parts.join(" ") || "1fr";
}

function dataCheckbox(label) {
  const box = UI.h("input", "ui-checkbox");
  box.type = "checkbox";
  box.setAttribute("aria-label", label);
  return box;
}

function dataSortHead(el, cell, col) {
  const sort = el._table.st.sort;
  const dir = sort && sort[0] === col.name ? (sort[1] ? "descending" : "ascending") : "none";
  cell.setAttribute("aria-sort", dir);
  const btn = UI.h("button", "ui-table-sort");
  btn.type = "button";
  btn.append(UI.h("span", "", col.label));
  const icon = dir === "ascending" ? "arrowUp" : dir === "descending" ? "arrowDown" : "updown";
  const arrow = UI.glyph("span", "ui-table-arrow", icon, 14);
  arrow.setAttribute("aria-hidden", "true");
  btn.append(arrow);
  btn.addEventListener("click", () => {
    const now = el._table.st.sort;
    UI.emit(el._node.id, "sort", [col.name, now && now[0] === col.name ? !now[1] : false]);
  });
  cell.append(btn);
}

// Header with menu (the table has `filters`): the button opens sort, column search, move and hide.
function dataMenuHead(el, cell, col) {
  const st = el._table.st;
  const sorted = st.sort && st.sort[0] === col.name;
  if (col.sortable) cell.setAttribute("aria-sort", sorted ? (st.sort[1] ? "descending" : "ascending") : "none");
  const btn = UI.h("button", "ui-table-sort");
  btn.type = "button";
  btn.dataset.menuCol = col.name;
  btn.setAttribute("aria-haspopup", "menu");
  btn.setAttribute("aria-expanded", "false");
  btn.append(UI.h("span", "", col.label));
  const marks = [];
  if (col.sortable) marks.push(UI.ICONS[sorted ? (st.sort[1] ? "arrowDown" : "arrowUp") : "updown"]);
  const filtered = !!st.filters[col.name] || !!st.picks[col.name]?.length;
  if (filtered) marks.push(el._node.p.menu_icons.filter);
  for (const inner of marks) {
    const mark = UI.h("span", `ui-table-arrow${inner === marks[0] && col.sortable && !sorted ? "" : " active"}`);
    mark.setAttribute("aria-hidden", "true");
    mark.append(UI.icon(inner, 14));
    btn.append(mark);
  }
  if (filtered) btn.setAttribute("aria-description", UI.t("table.filtered"));
  btn.addEventListener("click", () => dataColMenuOpen(el, col, btn));
  cell.append(btn);
}

function dataColMenu() {
  const panel = UI.h("div", "ui-menu ui-table-colmenu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.addEventListener("keydown", (ev) => {
    if (ev.target === panel._input && (ev.key === "Home" || ev.key === "End")) return; // those belong to the field
    if (ev.target === panel._input && ev.key === "Enter") panel.hidePopover();
    else menuKeydown(panel, ev);
  });
  panel.addEventListener("toggle", (ev) => {
    const open = ev.newState === "open";
    panel._trigger?.setAttribute("aria-expanded", String(open));
    if (!open) return;
    positionPanel(panel, panel._trigger);
    (panel._input || panel._items[0])?.focus();
  });
  return panel;
}

// The column values, with checkbox and row count; the menu search also narrows this list.
function dataColOptions(el, col, options, input) {
  const st = el._table.st;
  const panel = el._table.colmenu;
  const list = UI.h("div", "ui-table-colopts");
  list.setAttribute("role", "group");
  list.setAttribute("aria-label", UI.t("table.values_of", { name: col.label }));
  const picked = new Set(st.picks[col.name] || []);
  const rows = options.map(([text, count]) => {
    const btn = UI.h("button", "ui-menu-item");
    btn.type = "button";
    btn.setAttribute("role", "menuitemcheckbox");
    btn.setAttribute("aria-checked", String(picked.has(text)));
    btn.tabIndex = -1;
    const box = UI.glyph("span", "ui-table-colbox", "check", 12);
    box.setAttribute("aria-hidden", "true");
    btn.append(
      box,
      UI.h("span", "ui-menu-text", text || UI.t("table.no_value")),
      UI.h("span", "ui-menu-shortcut", String(count)),
    );
    btn.addEventListener("click", () => {
      if (picked.has(text)) picked.delete(text);
      else picked.add(text);
      btn.setAttribute("aria-checked", String(picked.has(text)));
      UI.emit(el._node.id, "picks", [col.name, [...picked]]); // the menu stays open: several can be checked
    });
    list.append(btn);
    panel._items.push(btn);
    return [btn, text.toLowerCase()];
  });
  const narrow = () => {
    const needle = input.value.trim().toLowerCase();
    for (const [btn, text] of rows) {
      btn.hidden = !!needle && !text.includes(needle);
      btn.disabled = btn.hidden; // out of arrow-key navigation
    }
  };
  input.addEventListener("input", narrow);
  narrow();
  return list;
}

const DATA_FILTER_DELAY = 200; // ms without typing before sending the column filter

function dataColMenuOpen(el, col, trigger) {
  const p = el._node.p;
  const st = el._table.st;
  const panel = el._table.colmenu;
  const names = (p.columns || []).map((c) => c.name);
  Object.assign(panel, { _trigger: trigger, _col: col.name, _items: [], _input: null });
  panel.replaceChildren();
  const item = (text, inner, event, data, { active = false, disabled = false } = {}) => {
    const btn = UI.h("button", "ui-menu-item");
    btn.type = "button";
    btn.setAttribute("role", "menuitem");
    btn.tabIndex = -1;
    btn.disabled = disabled;
    btn.append(UI.icon(inner, 14), UI.h("span", "ui-menu-text", text));
    if (active) btn.append(UI.glyph("span", "ui-menu-shortcut", "check", 14));
    btn.addEventListener("click", () => {
      panel.hidePopover();
      UI.emit(el._node.id, event, data);
    });
    panel.append(btn);
    panel._items.push(btn);
    return btn;
  };
  // a single row: the column search and, beside it, the two sort buttons (icon only)
  const bar = UI.h("div", "ui-table-colbar");
  const box = UI.h("label", "ui-table-colsearch");
  const input = UI.h("input", "ui-input-control");
  input.placeholder = UI.t("table.filter_placeholder", { name: col.label });
  input.setAttribute("aria-label", UI.t("table.filter", { name: col.label }));
  input.value = st.filters[col.name] || "";
  let timer = null;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => UI.emit(el._node.id, "filter", [col.name, input.value]), DATA_FILTER_DELAY);
  });
  box.append(UI.icon(p.menu_icons.search, 14), input);
  bar.append(box);
  panel.append(bar);
  panel._items.push(input);
  panel._input = input;
  if (col.sortable) {
    const now = st.sort && st.sort[0] === col.name ? st.sort[1] : null;
    for (const [label, icon, desc] of [
      [UI.t("table.sort_asc"), "arrowUp", false],
      [UI.t("table.sort_desc"), "arrowDown", true],
    ]) {
      const btn = UI.glyph("button", `ui-table-colsort${now === desc ? " active" : ""}`, icon, 14);
      btn.type = "button";
      btn.title = label;
      btn.setAttribute("aria-label", label);
      btn.setAttribute("aria-pressed", String(now === desc));
      btn.addEventListener("click", () => {
        panel.hidePopover();
        UI.emit(el._node.id, "sort", [col.name, desc]);
      });
      bar.append(btn);
      panel._items.push(btn);
    }
  }
  const options = p.facets?.[col.name] || [];
  if (options.length) panel.append(dataColOptions(el, col, options, input));
  if (st.filters[col.name] || st.picks[col.name]?.length) {
    const clear = item(UI.t("table.clear_filter"), UI.ICONS.x, "filter", [col.name, ""]);
    clear.addEventListener("click", () => UI.emit(el._node.id, "picks", [col.name, []]));
  }
  if (p.hide) {
    panel.append(UI.h("div", "ui-menu-sep"));
    item(UI.t("table.hide_column"), p.menu_icons.hide, "hide", col.name, { disabled: names.length < 2 });
  }
  panel.showPopover();
}

const DATA_DRAG_START = 5; // px the pointer moves before the click becomes a drag

// Holding and dragging the header swaps the column's place. The column follows the pointer and the neighbors slide
// open. With pointer events, not native drag and drop, which freezes the Qt window on Wayland.
function dataHeadDrag(el, cell, col) {
  const t = el._table;
  cell.classList.add("draggable");
  const grip = UI.h("span", "ui-table-grip");
  grip.setAttribute("aria-hidden", "true");
  grip.append(UI.icon(el._node.p.menu_icons.grip, 14));
  cell.prepend(grip);
  UI.drag.press(cell, (ev) => {
    if (ev.button !== 0 || ev.target.closest(".ui-table-resize")) return;
    const cells = [...t.head.querySelectorAll("[data-col]")];
    const boxes = cells.map((c) => c.getBoundingClientRect());
    const from = cells.indexOf(cell);
    const x0 = ev.clientX;
    let to = from;
    let moving = false;
    const move = (e) => {
      const dx = e.clientX - x0;
      if (!moving && Math.abs(dx) < DATA_DRAG_START) return;
      moving = true;
      cell.classList.add("dragging");
      t.head.classList.add("reordering");
      cell.style.transform = `translateX(${dx}px)`;
      const center = boxes[from].left + boxes[from].width / 2 + dx;
      const over = boxes.findIndex((r) => center >= r.left && center < r.right);
      to = over < 0 ? (center < boxes[0].left ? 0 : cells.length - 1) : over;
      cells.forEach((other, i) => {
        if (other === cell) return;
        const shift = from < to && i > from && i <= to ? -1 : to < from && i >= to && i < from ? 1 : 0;
        other.style.transform = shift ? `translateX(${shift * boxes[from].width}px)` : "";
      });
    };
    const stop = (e) => {
      document.removeEventListener("pointermove", move);
      document.removeEventListener("pointerup", stop);
      document.removeEventListener("pointercancel", stop);
      if (!moving) return;
      t.dragged = true; // the click that follows the drop does not open the menu or sort
      setTimeout(() => (t.dragged = false));
      const name = e.type === "pointerup" && to !== from ? el._node.p.columns[to]?.name : null;
      if (name != null) {
        // snaps into the new place and waits for Python to send the columns in the new order (the header is rebuilt)
        cell.style.transform = `translateX(${boxes[to].left - boxes[from].left + (to > from ? boxes[to].width - boxes[from].width : 0)}px)`;
        UI.emit(el._node.id, "reorder", [col.name, name]);
        return;
      }
      for (const other of cells) other.style.transform = "";
      cell.addEventListener("transitionend", () => t.head.classList.remove("reordering"), { once: true });
      cell.classList.remove("dragging");
    };
    document.addEventListener("pointermove", move);
    document.addEventListener("pointerup", stop);
    document.addEventListener("pointercancel", stop);
  });
  // capture: arrives before the header button
  cell.addEventListener("click", (ev) => t.dragged && ev.stopPropagation(), true);
}

function dataResizeStart(el, index, ev) {
  const st = el._table.st;
  const cells = el._table.head.querySelectorAll("[data-col]");
  if (!st.widths) st.widths = [...cells].map((cell) => cell.getBoundingClientRect().width);
  const x0 = ev.clientX;
  const w0 = st.widths[index];
  const handle = ev.currentTarget;
  handle.setPointerCapture(ev.pointerId);
  const move = (e) => {
    st.widths[index] = Math.max(DATA_MIN_COL, w0 + e.clientX - x0);
    el.style.setProperty("--tcols", dataCols(el._node.p, st.widths));
  };
  const stop = () => {
    handle.removeEventListener("pointermove", move);
    handle.removeEventListener("pointerup", stop);
    handle.removeEventListener("pointercancel", stop);
  };
  handle.addEventListener("pointermove", move);
  handle.addEventListener("pointerup", stop);
  handle.addEventListener("pointercancel", stop);
}

function dataHeadCell(el, col, index, last) {
  const cell = UI.h("div", `ui-table-head-cell align-${col.align || "left"}`);
  cell.setAttribute("role", "columnheader");
  cell.dataset.col = String(index);
  if (el._node.p.filters != null) dataMenuHead(el, cell, col);
  else if (col.sortable) dataSortHead(el, cell, col);
  else cell.append(UI.h("span", "", col.label));
  if (el._node.p.reorder) dataHeadDrag(el, cell, col);
  if (!last) {
    const grip = UI.h("span", "ui-table-resize");
    grip.setAttribute("aria-hidden", "true");
    grip.addEventListener("pointerdown", (ev) => dataResizeStart(el, index, ev));
    cell.append(grip);
  }
  return cell;
}

function dataTableHead(el) {
  const t = el._table;
  const p = el._node.p;
  const columns = p.columns || [];
  t.head.replaceChildren();
  t.all = null;
  if (p.checked != null) {
    const cell = UI.h("div", "ui-table-head-cell ui-table-check");
    cell.setAttribute("role", "columnheader");
    t.all = dataCheckbox(UI.t("table.select_all"));
    t.all.addEventListener("change", () => UI.emit(el._node.id, "check_all", t.all.checked));
    cell.append(t.all);
    t.head.append(cell);
  }
  columns.forEach((col, i) => {
    t.head.append(dataHeadCell(el, col, i, i === columns.length - 1));
  });
  if (p.actions) {
    const cell = UI.h("div", "ui-table-head-cell");
    cell.setAttribute("role", "columnheader");
    cell.setAttribute("aria-label", UI.t("table.actions"));
    t.head.append(cell);
  }
  // the open column menu stays attached to the new button of the same name
  if (t.colmenu?._col != null) {
    t.colmenu._trigger = [...t.head.querySelectorAll("[data-menu-col]")].find(
      (btn) => btn.dataset.menuCol === t.colmenu._col,
    );
  }
  dataTableSyncAll(el);
}

// The header box: checked if all the table's rows are checked, mixed if only some.
function dataTableSyncAll(el) {
  const box = el._table.all;
  if (!box) return;
  const p = el._node.p;
  const n = (p.checked || []).length;
  const count = Number(p.count) || 0;
  box.checked = count > 0 && n === count;
  box.indeterminate = n > 0 && n < count;
  if (box.indeterminate) box.setAttribute("aria-checked", "mixed");
  else box.removeAttribute("aria-checked");
}

function dataTableSync(el) {
  const t = el._table;
  const p = el._node.p;
  const count = Math.max(0, Number(p.count) || 0);
  const rowh = Number(p.row_height) || 40;
  t.st.count = count;
  t.spacer.style.height = `${count * rowh}px`;
  t.empty.hidden = count > 0;
  t.empty.textContent = p.empty || "";
  el.setAttribute("aria-rowcount", String(count + 1));
  if (t.st.selected != null && t.st.selected < count) {
    t.body.setAttribute("aria-activedescendant", `ui-tr-${el._node.id}-${t.st.selected}`);
  } else t.body.removeAttribute("aria-activedescendant");
}

// used by the other files of the table: Biome looks at one file at a time and would flag them as unused
UI.dataHead = {
  cols: dataCols,
  checkbox: dataCheckbox,
  colMenu: dataColMenu,
  render: dataTableHead,
  syncAll: dataTableSyncAll,
  sync: dataTableSync,
};
