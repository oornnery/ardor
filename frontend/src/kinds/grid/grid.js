// DataGrid: editable grid. Mount, rows, ticked rows and the footer slot.
// Header: head.js. Selection and keyboard: select.js. Mouse and row menu: pointer.js.
// Cell types, editing, option picker and clipboard: edit.js. The window: window.js.

const GRID_SETTLE = 600; // ms until the grid is rebuilt from Python's data, if it did not answer the edit

const gridClone = (rows) => rows.map((r) => ({ id: r.id, v: { ...r.v } }));
/** A grid position: indexes and also the row id and column key, which survive a redraw. */
const gridAt = (el, r, c) => ({ r, c, id: el._rows[r]?.id, key: el._cols[c]?.key });

function gridSay(el, text) {
  el._live.textContent = "";
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

// Ticked rows. A windowed grid cannot list every id: "select all" is a flag plus the ids left out.
const gridIsOn = (el, id) => (el._allOn ? !el._skip.has(id) : el._checked.has(id));
const gridOnCount = (el) => (el._allOn ? el._rows.length - el._skip.size : el._checked.size);

function gridSetOn(el, id, on) {
  if (el._allOn) el._skip[on ? "delete" : "add"](id);
  else el._checked[on ? "add" : "delete"](id);
}

// ---------------------------------------------------------------- rows

function gridPaintChecks(el) {
  el._rowEls.forEach((row, r) => {
    const on = gridIsOn(el, el._rows[r].id);
    row.classList.toggle("checked", on);
    row.firstChild.firstChild.checked = on;
  });
  const n = gridOnCount(el);
  el._all.checked = n > 0 && n === el._rows.length;
  el._all.indeterminate = n > 0 && n < el._rows.length;
}

function gridRowEl(el, row, r) {
  const rowEl = UI.h("div", "ui-grid-row");
  rowEl.setAttribute("role", "row");
  rowEl.setAttribute("aria-rowindex", String(r + 2));
  rowEl._r = r;
  const check = UI.h("div", "ui-grid-cell ui-grid-checkcell");
  check.setAttribute("role", "gridcell");
  check.setAttribute("aria-colindex", "1");
  check.tabIndex = -1;
  check._r = r;
  check._chk = true;
  el._checks[r] = check;
  const box = UI.h("input", "ui-checkbox");
  box.type = "checkbox";
  box.tabIndex = -1;
  box.setAttribute("aria-label", UI.t("table.select_row", { n: r + 1 }));
  box.addEventListener("change", () => {
    gridSetOn(el, row.id, box.checked);
    gridPaintChecks(el);
  });
  check.append(box);
  rowEl.append(check);
  const cells = el._cols.map((col, c) => {
    const cell = UI.h("div", `ui-grid-cell type-${col.type}${col.align ? ` align-${col.align}` : ""}`);
    cell.setAttribute("role", "gridcell");
    cell.setAttribute("aria-colindex", String(c + 2));
    cell.setAttribute("aria-selected", "false");
    if (!gridCanEdit(el, col)) cell.setAttribute("aria-readonly", "true");
    cell.tabIndex = -1;
    cell._r = r;
    cell._c = c;
    gridPaint(cell, col, row.v[col.key]);
    return cell;
  });
  rowEl.append(...cells);
  el._cells[r] = cells;
  return rowEl;
}

function gridRenderBody(el) {
  if (el._win) return UI.gridWin.render(el);
  const had = el._cur;
  const hadAnchor = el._anchor;
  const focused = el._table.contains(document.activeElement) && !el._editing;
  el._cells = [];
  el._checks = [];
  el._lit = [];
  el._tab = null;
  el._rowEls = el._rows.map((row, r) => gridRowEl(el, row, r));
  el._body.replaceChildren(...el._rowEls);
  el._table.setAttribute("aria-rowcount", String(el._rows.length + 1));
  const ids = new Set(el._rows.map((r) => r.id));
  el._checked = new Set([...el._checked].filter((id) => ids.has(id)));
  gridPaintChecks(el);
  if (!el._rows.length || !el._cols.length) {
    el._cur = null;
    return;
  }
  const find = (at) => {
    const r = Math.max(
      0,
      el._rows.findIndex((row) => row?.id === at?.id),
    );
    const c = Math.max(
      0,
      el._cols.findIndex((col) => col.key === at?.key),
    );
    return gridAt(el, r, c);
  };
  el._anchor = find(hadAnchor);
  const { r, c } = find(had);
  gridSetCur(el, r, c, true, focused);
}

/** Rebuilds the grid without losing the open edit: the field (or picker) follows the row by id and the column by key.
 * If the row vanished, closes without saving. */
function gridKeepEditing(el, render) {
  const ed = el._editing;
  if (!ed) return render();
  ed.moving = true;
  ed.sel = ed.input ? [ed.input.selectionStart, ed.input.selectionEnd] : null;
  ed.kids = ed.input ? [...el._cells[ed.r][ed.c].children] : null;
  render();
  ed.moving = false;
  const r = el._rows.findIndex((row) => row?.id === ed.id);
  const c = el._cols.findIndex((col) => col.key === ed.key);
  if (r < 0 || c < 0) {
    gridSay(el, UI.t("grid.row_changed"));
    if (ed.pop) return ed.pop.hidePopover();
    el._editing = null;
    return;
  }
  ed.r = r;
  ed.c = c;
  if (ed.place) return ed.place();
  const cell = el._cells[r][c];
  cell.classList.add("editing");
  cell.replaceChildren(...ed.kids);
  ed.input.focus();
  ed.input.setSelectionRange(...ed.sel);
}

function gridRender(el) {
  gridKeepEditing(el, () => {
    el._cols = UI.gridHead.ordered(el);
    UI.gridHead.render(el);
    gridRenderBody(el);
  });
}

// If Python did not answer the edit (a handler that ignores it, or a refused value), go back to what it sent last.
function gridSettle(el) {
  clearTimeout(el._settle);
  el._settle = setTimeout(() => {
    if (!el.isConnected) return;
    if (el._editing) return gridSettle(el);
    if (el._win) return UI.gridWin.refetch(el);
    if (JSON.stringify(el._rows) === JSON.stringify(el._node.p.rows)) return;
    el._rows = gridClone(el._node.p.rows);
    gridRenderBody(el);
    gridSay(el, UI.t("grid.value_refused"));
  }, GRID_SETTLE);
}

// ---------------------------------------------------------------- o componente

function gridMake(node) {
  const el = UI.h("div", "ui-datagrid");
  const scroll = UI.h("div", "ui-grid-scroll");
  const table = UI.h("div", "ui-grid-table");
  table.setAttribute("role", "grid");
  table.setAttribute("aria-multiselectable", "true");
  if (node.p.label) table.setAttribute("aria-label", node.p.label);
  if (!node.p.editable) table.setAttribute("aria-readonly", "true");
  const head = UI.h("div", "ui-grid-head");
  head.setAttribute("role", "row");
  head.setAttribute("aria-rowindex", "1");
  const body = UI.h("div", "ui-grid-body");
  body.setAttribute("role", "rowgroup");
  table.append(head, body);
  scroll.append(table);
  const live = UI.h("div", "ui-grid-live");
  live.setAttribute("aria-live", "polite");
  const foot = UI.h("div", "ui-grid-foot"); // the children Python passes: a totals or status line under the rows
  el._slot = foot;
  el.append(scroll, foot, live);
  if (node.p.addable) {
    const add = UI.h("button", "ui-grid-add");
    add.type = "button";
    add.append(UI.icon(node.p.add_icon, 14), UI.h("span", "", UI.t("common.new")));
    add.addEventListener("click", () => {
      el._added = el._rows.length;
      UI.emit(el._node.id, "add");
    });
    scroll.append(add);
  }
  Object.assign(el, {
    _scroll: scroll,
    _table: table,
    _head: head,
    _body: body,
    _live: live,
    _rows: gridClone(node.p.rows || []),
    _checked: new Set(),
    _allOn: false,
    _skip: new Set(),
    _w: {},
    _reset: new Set(),
    _order: null,
    _editing: null,
    _cur: null,
    _anchor: null,
    _lit: [],
  });
  el._node = node;
  if (node.p.windowed) UI.gridWin.init(el);
  table.addEventListener("keydown", (ev) => UI.gridSel.key(el, ev));
  table.addEventListener("pointerdown", (ev) => UI.gridPointer.down(el, ev));
  table.addEventListener("click", (ev) => UI.gridPointer.click(el, ev));
  table.addEventListener("dblclick", (ev) => {
    const cell = ev.target.closest(".ui-grid-cell");
    if (cell?._c !== undefined) gridEdit(el, cell._r, cell._c);
  });
  table.addEventListener("contextmenu", (ev) => UI.gridPointer.menu(el, ev));
  el.addEventListener("copy", (ev) => gridCopy(el, ev));
  el.addEventListener("paste", (ev) => gridPaste(el, ev));
  gridRender(el);
  return el;
}

// New rows from Python. Same rows in the same order (an edit): only repaints the cells that changed.
// Otherwise rebuilds the body; after "+ New" moves the selection to the created row.
function gridRows(el) {
  const next = gridClone(el._node.p.rows);
  clearTimeout(el._settle);
  if (next.length === el._rows.length && next.every((row, r) => row.id === el._rows[r].id)) {
    next.forEach((row, r) => {
      el._cols.forEach((col, c) => {
        const cell = el._cells[r][c];
        if (!cell.classList.contains("editing") && !gridSame(row.v[col.key], el._rows[r].v[col.key])) {
          gridPaint(cell, col, row.v[col.key]);
        }
      });
    });
    el._rows = next;
    return;
  }
  el._rows = next;
  gridKeepEditing(el, () => gridRenderBody(el));
  if (el._added != null && el._rows.length > el._added) {
    gridSetCur(el, el._added, 0, false);
    el._added = null;
  }
}

UI.kind("datagrid", {
  create: gridMake,
  mounted(el) {
    if (el._win) queueMicrotask(() => UI.gridWin.fill(el)); // the element is not in the document yet: measure next
  },
  update(el, prop) {
    if (el._win && (prop === "count" || prop === "version")) UI.gridWin.refresh(el);
    else if (prop === "reset") {
      if (el._win) UI.gridWin.top(el); // another filter or sort: start at the first row
    } else if (prop === "windowed")
      return false; // the grid changed mode: rebuild it
    else if (prop === "rows") {
      if (!el._win) gridRows(el);
    } else if (prop === "columns") {
      if ((el._node.on || []).includes("columns")) {
        el._order = null;
        el._w = {};
        el._reset.clear();
      }
      gridRender(el);
    } else return prop === "add_icon";
    return true;
  },
});

// used by edit.js: Biome looks at one file at a time and would flag them as unused
UI.gridSettle = gridSettle;
