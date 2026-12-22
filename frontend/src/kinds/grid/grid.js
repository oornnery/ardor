// DataGrid: editable grid. Mount, selection, keyboard, columns and row menu.
// Cell types, editing, option picker and clipboard: edit.js.

const GRID_COL_W = 160; // px of a column without width
const GRID_MIN_COL = 56; // minimum px when resizing
const GRID_CHECK_W = 40; // px of the row checkbox column
const GRID_SETTLE = 600; // ms until the grid is rebuilt from Python's data, if it did not answer the edit
const GRID_DRAG = 5; // px the pointer moves before the click becomes a drag
const GRID_PAGE = 10; // rows of PageUp and PageDown
const GRID_KEY_W = 16; // px of an Alt+Shift+arrow on the column width

const gridClone = (rows) => rows.map((r) => ({ id: r.id, v: { ...r.v } }));
const gridClamp = (n, lo, hi) => Math.max(lo, Math.min(n, hi));
/** A grid position: indexes and also the row id and column key, which survive a redraw. */
const gridAt = (el, r, c) => ({ r, c, id: el._rows[r]?.id, key: el._cols[c]?.key });

function gridSay(el, text) {
  el._live.textContent = "";
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

// ---------------------------------------------------------------- columns

function gridOrdered(el) {
  const cols = el._node.p.columns || [];
  const by = new Map(cols.map((c) => [c.key, c]));
  const keys = (el._order || []).filter((k) => by.has(k));
  for (const c of cols) if (!keys.includes(c.key)) keys.push(c.key);
  el._order = keys;
  return keys.map((k) => by.get(k));
}

const gridWidth = (el, col) => el._w[col.key] ?? col.width ?? GRID_COL_W;

function gridTemplate(el) {
  const widths = el._cols.map((c) => gridWidth(el, c));
  const last = widths.pop();
  const lastCol = last === undefined ? [] : [`minmax(${last}px, 1fr)`];
  return [`${GRID_CHECK_W}px`, ...widths.map((w) => `${w}px`), ...lastCol].join(" ");
}

function gridEmitColumns(el) {
  UI.emit(
    el._node.id,
    "columns",
    el._cols.map((c) => {
      if (el._w[c.key] != null) return [c.key, Math.round(el._w[c.key])];
      return [c.key, el._reset.has(c.key) ? null : (c.width ?? null)];
    }),
  );
}

// Double click on the edge of a column: back to the width Python gave it (emitted as null, "no width of its own").
function gridResizeReset(el, col, ev) {
  ev.preventDefault();
  delete el._w[col.key];
  el._reset.add(col.key);
  el._table.style.setProperty("--gcols", gridTemplate(el));
  gridEmitColumns(el);
}

function gridResizeStart(el, col, ev) {
  ev.preventDefault();
  ev.stopPropagation();
  const x0 = ev.clientX;
  const w0 = gridWidth(el, col);
  const handle = ev.currentTarget;
  handle.setPointerCapture(ev.pointerId);
  const move = (e) => {
    el._reset.delete(col.key);
    el._w[col.key] = Math.max(GRID_MIN_COL, w0 + e.clientX - x0);
    el._table.style.setProperty("--gcols", gridTemplate(el));
  };
  const stop = () => {
    handle.removeEventListener("pointermove", move);
    handle.removeEventListener("pointerup", stop);
    handle.removeEventListener("pointercancel", stop);
    if (el._w[col.key] !== undefined && el._w[col.key] !== w0) gridEmitColumns(el);
  };
  handle.addEventListener("pointermove", move);
  handle.addEventListener("pointerup", stop);
  handle.addEventListener("pointercancel", stop);
}

// Holding and dragging the header swaps the column's place (pointer, never the native HTML5 drag).
function gridReorderStart(el, cell, ev) {
  if (ev.button !== 0 || ev.target.closest(".ui-grid-resize")) return;
  const cells = [...el._head.querySelectorAll(".ui-grid-head-cell[data-c]")];
  const boxes = cells.map((c) => c.getBoundingClientRect());
  const from = cells.indexOf(cell);
  const x0 = ev.clientX;
  let to = from;
  let moving = false;
  const move = (e) => {
    const dx = e.clientX - x0;
    if (!moving && Math.abs(dx) < GRID_DRAG) return;
    moving = true;
    cell.classList.add("dragging");
    el._head.classList.add("reordering");
    cell.style.transform = `translateX(${dx}px)`;
    const mid = boxes[from].left + boxes[from].width / 2 + dx;
    const over = boxes.findIndex((b) => mid >= b.left && mid < b.right);
    to = over < 0 ? (mid < boxes[0].left ? 0 : cells.length - 1) : over;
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
    el._head.classList.remove("reordering");
    if (e.type !== "pointerup" || to === from) {
      for (const c of cells) c.style.transform = "";
      cell.classList.remove("dragging");
      return;
    }
    const [col] = el._order.splice(from, 1);
    el._order.splice(to, 0, col);
    gridRender(el);
    gridEmitColumns(el);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

function gridHeadCell(el, col, c) {
  const cell = UI.h("div", `ui-grid-head-cell type-${col.type}${col.align ? ` align-${col.align}` : ""}`);
  cell.setAttribute("role", "columnheader");
  cell.setAttribute("aria-colindex", String(c + 2));
  cell.dataset.c = String(c);
  cell.tabIndex = -1;
  cell._h = c;
  cell.append(UI.h("span", "ui-grid-head-title", col.title));
  if (col.required) cell.append(UI.h("span", "ui-grid-req", "*"));
  cell.addEventListener("pointerdown", (ev) => gridReorderStart(el, cell, ev));
  const grip = UI.h("span", "ui-grid-resize");
  grip.setAttribute("aria-hidden", "true");
  grip.addEventListener("pointerdown", (ev) => gridResizeStart(el, col, ev));
  grip.addEventListener("dblclick", (ev) => gridResizeReset(el, col, ev));
  cell.append(grip);
  return cell;
}

// Ticked rows. A windowed grid cannot list every id: "select all" is a flag plus the ids left out.
const gridIsOn = (el, id) => (el._allOn ? !el._skip.has(id) : el._checked.has(id));
const gridOnCount = (el) => (el._allOn ? el._rows.length - el._skip.size : el._checked.size);
/** What Delete sends: the ticked ids, or `{all: [ids left out]}` after "select all" over a window. */
const gridOnIds = (el) => (el._allOn ? { all: [...el._skip] } : [...el._checked]);

function gridSetOn(el, id, on) {
  if (el._allOn) el._skip[on ? "delete" : "add"](id);
  else el._checked[on ? "add" : "delete"](id);
}

function gridCheckAll(el, on) {
  el._allOn = !!(on && el._win);
  el._skip = new Set();
  el._checked = on && !el._win ? new Set(el._rows.map((r) => r.id)) : new Set();
  gridPaintChecks(el);
  gridSay(el, on ? UI.t("grid.all_checked") : UI.t("grid.none_checked"));
}

function gridRenderHead(el) {
  const check = UI.h("div", "ui-grid-head-cell ui-grid-checkcell");
  check.setAttribute("role", "columnheader");
  check.setAttribute("aria-colindex", "1");
  check.tabIndex = -1;
  check._h = -1;
  const all = UI.h("input", "ui-checkbox");
  all.type = "checkbox";
  all.tabIndex = -1;
  all.setAttribute("aria-label", UI.t("table.select_all"));
  all.addEventListener("change", () => gridCheckAll(el, all.checked));
  el._all = all;
  check.append(all);
  el._head.replaceChildren(check, ...el._cols.map((col, c) => gridHeadCell(el, col, c)));
  el._table.style.setProperty("--gcols", gridTemplate(el));
  el._table.setAttribute("aria-colcount", String(el._cols.length + 1));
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
    el._cols = gridOrdered(el);
    gridRenderHead(el);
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

// ---------------------------------------------------------------- selection and focus

function gridRange(el) {
  const { _anchor: a, _cur: b } = el;
  return [Math.min(a.r, b.r), Math.min(a.c, b.c), Math.max(a.r, b.r), Math.max(a.c, b.c)];
}

function gridPaintSel(el) {
  for (const cell of el._lit) {
    cell.classList.remove("in-range", "active");
    cell.setAttribute("aria-selected", "false");
  }
  el._lit = [];
  if (!el._cur) return;
  const [r0, c0, r1, c1] = gridRange(el);
  const multi = r0 !== r1 || c0 !== c1;
  const [from, to] = gridDrawn(el, r0, r1);
  for (let r = from; r <= to; r++) {
    if (!el._cells[r]) continue; // windowed: not drawn
    for (let c = c0; c <= c1; c++) {
      const cell = el._cells[r][c];
      cell.classList.add("in-range");
      cell.setAttribute("aria-selected", "true");
      el._lit.push(cell);
    }
  }
  el._table.classList.toggle("ranged", multi);
  const cur = el._cells[el._cur.r]?.[el._cur.c];
  if (!cur) return;
  cur.classList.add("active");
  if (el._tab && el._tab !== cur) el._tab.tabIndex = -1;
  cur.tabIndex = 0;
  el._tab = cur;
}

/** The rows of `r0..r1` that are on the page: all of them, or in a windowed grid the ones drawn. */
function gridDrawn(el, r0, r1) {
  return el._win ? UI.gridWin.clamp(el, r0, r1) : [r0, r1];
}

function gridFocusCur(el) {
  if (!el._cur) return;
  const { r, c } = el._cur;
  if (el._win) UI.gridWin.when(el, r, () => el._cells[r][c].focus());
  else el._cells[r][c].focus();
}

function gridSetCur(el, r, c, extend, focus = true) {
  if (!el._rows.length || !el._cols.length) return;
  el._cur = gridAt(el, gridClamp(r, 0, el._rows.length - 1), gridClamp(c, 0, el._cols.length - 1));
  if (!extend) el._anchor = { ...el._cur };
  if (el._win) UI.gridWin.reveal(el, el._cur.r);
  gridPaintSel(el);
  if (focus) gridFocusCur(el);
}

function gridMove(el, dr, dc, extend) {
  if (el._cur) gridSetCur(el, el._cur.r + dr, el._cur.c + dc, extend);
}

// Tab moves like in a spreadsheet (wraps at the line ends); at the grid's ends focus leaves.
function gridTab(el, back, ev) {
  const { r, c } = el._cur;
  const at = r * el._cols.length + c + (back ? -1 : 1);
  if (at < 0 || at >= el._rows.length * el._cols.length) return;
  ev.preventDefault();
  gridSetCur(el, Math.floor(at / el._cols.length), at % el._cols.length, false);
}

function gridEachInRange(el, fn) {
  const [r0, c0, r1, c1] = gridRange(el);
  const [from, to] = gridDrawn(el, r0, r1);
  for (let r = from; r <= to; r++) for (let c = c0; c <= c1; c++) fn(r, c);
}

function gridClear(el) {
  if (el._win) return el._node.p.editable && gridRangeAsk(el, "clear"); // Python clears the real rows, drawn or not
  const edits = [];
  gridEachInRange(el, (r, c) => {
    if (!el._cols[c].required) edits.push([r, c, gridEmpty(el._cols[c])]);
  });
  gridCommit(el, edits);
}

function gridToggle(el) {
  const edits = [];
  const first = el._rows[el._cur.r].v[el._cols[el._cur.c].key];
  gridEachInRange(el, (r, c) => {
    if (el._cols[c].type === "checkbox") edits.push([r, c, !first]);
  });
  gridCommit(el, edits);
}

function gridDelete(el, ids) {
  if (!el._node.p.deletable || (Array.isArray(ids) && !ids.length)) return;
  UI.emit(el._node.id, "delete", ids);
  el._checked = new Set();
  el._allOn = false;
  gridPaintChecks(el);
}

// ---- header and checkbox column: the keyboard reaches them with the arrows (WCAG 2.1.1)

function gridFocusHead(el, c) {
  el._head.children[c + 1]?.focus(); // c = -1 is the "select all" box
}

/** Alt+←/→ moves the column; Alt+Shift+←/→ changes the width. Both emit `columns` and announce the result. */
function gridHeadAlt(el, c, dir, resize) {
  const col = el._cols[c];
  if (resize) {
    const w = Math.max(GRID_MIN_COL, gridWidth(el, col) + dir * GRID_KEY_W);
    el._w[col.key] = w;
    el._table.style.setProperty("--gcols", gridTemplate(el));
    gridEmitColumns(el);
    return gridSay(el, UI.t("grid.column_width", { name: col.title, width: w }));
  }
  const to = c + dir;
  if (to < 0 || to >= el._cols.length)
    return gridSay(el, UI.t(dir < 0 ? "grid.column_first" : "grid.column_last", { name: col.title }));
  const [key] = el._order.splice(c, 1);
  el._order.splice(to, 0, key);
  gridRender(el);
  gridEmitColumns(el);
  gridFocusHead(el, to);
  gridSay(el, UI.t("grid.column_moved", { name: col.title, at: to + 1, total: el._cols.length }));
}

function gridHeadKey(el, ev) {
  const c = ev.target._h;
  const dir = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
  if (dir && ev.altKey && c >= 0) gridHeadAlt(el, c, dir, ev.shiftKey);
  else if (dir) gridFocusHead(el, gridClamp(c + dir, -1, el._cols.length - 1));
  else if (ev.key === "ArrowDown" && el._rows.length) {
    if (c < 0) gridFocusCheck(el, 0);
    else gridSetCur(el, 0, c, false);
  } else if (ev.key === " " && c < 0) gridCheckAll(el, !el._all.checked);
  else return;
  ev.preventDefault();
}

/** Focus the tick box of row `r` (a windowed grid first draws the row). */
function gridFocusCheck(el, r) {
  if (r < 0 || r >= el._rows.length) return;
  if (el._win) UI.gridWin.when(el, r, () => el._checks[r].focus());
  else el._checks[r].focus();
}

function gridCheckKey(el, ev) {
  const r = ev.target._r;
  if (ev.key === "ArrowUp") {
    if (r > 0) gridFocusCheck(el, r - 1);
    else gridFocusHead(el, -1);
  } else if (ev.key === "ArrowDown") gridFocusCheck(el, r + 1);
  else if (ev.key === "ArrowRight") gridSetCur(el, r, 0, false);
  else if (ev.key === " ") {
    const id = el._rows[r].id;
    const on = !gridIsOn(el, id);
    gridSetOn(el, id, on);
    gridPaintChecks(el);
    gridSay(el, UI.t(on ? "grid.row_checked" : "grid.row_unchecked", { n: r + 1 }));
  } else if (ev.key === "Delete") gridDelete(el, gridOnIds(el));
  else return;
  ev.preventDefault();
}

function gridKey(el, ev) {
  if (ev.target._h !== undefined) return gridHeadKey(el, ev);
  if (ev.target._chk) return gridCheckKey(el, ev);
  if (!el._cur || ev.target._r === undefined) return;
  const mod = ev.ctrlKey || ev.metaKey;
  const { r, c } = el._cur;
  const col = el._cols[c];
  const far = mod ? Number.POSITIVE_INFINITY : 1;
  const arrows = { ArrowUp: [-far, 0], ArrowDown: [far, 0], ArrowLeft: [0, -far], ArrowRight: [0, far] };
  const page = { PageUp: -GRID_PAGE, PageDown: GRID_PAGE }[ev.key];
  const plain = !mod && !ev.shiftKey && !ev.altKey;
  if (plain && ev.key === "ArrowUp" && r === 0) gridFocusHead(el, c);
  else if (plain && ev.key === "ArrowLeft" && c === 0) el._checks[r].focus();
  else if (arrows[ev.key]) gridMove(el, ...arrows[ev.key], ev.shiftKey);
  else if (page) gridMove(el, page, 0, ev.shiftKey);
  else if (ev.key === "Home") gridSetCur(el, mod ? 0 : r, 0, ev.shiftKey);
  else if (ev.key === "End") gridSetCur(el, mod ? el._rows.length : r, el._cols.length, ev.shiftKey);
  else if (ev.key === "Tab") return gridTab(el, ev.shiftKey, ev);
  else if (ev.key === "Enter" && ev.altKey && el._node.p.openable) UI.emit(el._node.id, "open", el._rows[r].id);
  else if (ev.key === "Enter") {
    if (col.type === "checkbox" || ev.shiftKey) gridMove(el, ev.shiftKey ? -1 : 1, 0, false);
    else if (col.type === "url" && (mod || !gridCanEdit(el, col))) gridOpenLink(el, r, c);
    else gridEdit(el, r, c);
  } else if (ev.key === "F2") gridEdit(el, r, c);
  else if (ev.key === " " && col.type === "checkbox") gridToggle(el);
  else if (ev.key === "Backspace" || (ev.key === "Delete" && !gridOnCount(el))) gridClear(el);
  else if (ev.key === "Delete") gridDelete(el, gridOnIds(el));
  else if (ev.key === "Escape") gridSetCur(el, r, c, false);
  else if (mod && ev.key.toLowerCase() === "a") {
    el._anchor = gridAt(el, 0, 0);
    gridSetCur(el, el._rows.length, el._cols.length, true);
  } else if (ev.key.length === 1 && !mod && !ev.altKey && ev.key !== " ") gridEdit(el, r, c, ev.key);
  else if (ev.key !== " ") return;
  ev.preventDefault();
}

// ---------------------------------------------------------------- mouse

function gridCellAt(x, y) {
  const cell = document.elementFromPoint(x, y)?.closest(".ui-grid-cell");
  return cell && cell._c !== undefined ? cell : null;
}

function gridPointer(el, ev) {
  const cell = ev.target.closest?.(".ui-grid-cell");
  if (ev.button !== 0 || !cell || cell._c === undefined || ev.target.closest(".ui-grid-input")) return;
  const already = el._cur?.r === cell._r && el._cur?.c === cell._c && !ev.shiftKey;
  gridSetCur(el, cell._r, cell._c, ev.shiftKey, false);
  const move = (e) => {
    const over = gridCellAt(e.clientX, e.clientY);
    if (over) gridSetCur(el, over._r, over._c, true, false);
  };
  const stop = () => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", stop);
    document.removeEventListener("pointercancel", stop);
    gridFocusCur(el);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
  cell._again = already;
}

function gridClick(el, ev) {
  const cell = ev.target.closest(".ui-grid-cell");
  if (!cell || cell._c === undefined) return;
  const col = el._cols[cell._c];
  if (col.type === "url" && (ev.ctrlKey || ev.metaKey)) gridOpenLink(el, cell._r, cell._c);
  else if (col.type === "checkbox" && ev.target.closest(".ui-grid-box")) gridToggle(el);
  else if ((col.type === "select" || col.type === "multi") && cell._again) gridEdit(el, cell._r, cell._c);
  cell._again = false;
}

function gridMenu(el, ev) {
  const cell = ev.target.closest(".ui-grid-cell");
  const rowEl = ev.target.closest(".ui-grid-row");
  if (!rowEl || !(el._node.p.deletable || el._node.p.openable)) return;
  ev.preventDefault();
  const id = el._rows[rowEl._r].id;
  const ticked = gridIsOn(el, id);
  const ids = ticked ? gridOnIds(el) : [id];
  if (cell?._c !== undefined) gridSetCur(el, cell._r, cell._c, false, false);
  const panel = UI.h("div", "ui-menu ui-grid-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  const entry = (text, cls, run) => {
    const btn = UI.h("button", `ui-menu-item ${cls}`, text);
    btn.type = "button";
    btn.setAttribute("role", "menuitem");
    btn.addEventListener("click", () => {
      panel.hidePopover();
      run();
    });
    return btn;
  };
  if (el._node.p.openable)
    panel.append(entry(UI.t("grid.open_row"), "", () => UI.emit(el._node.id, "open", el._rows[rowEl._r].id)));
  if (el._node.p.deletable) {
    const count = ticked ? gridOnCount(el) : 1;
    panel.append(entry(UI.t("grid.delete_rows", { count }), "destructive", () => gridDelete(el, ids)));
  }
  const item = panel.firstChild;
  panel.addEventListener("toggle", (e) => {
    if (e.newState !== "closed") return;
    panel.remove();
    gridFocusCur(el);
  });
  el.append(panel);
  panel.showPopover();
  positionPanel(panel, null, { point: { x: ev.clientX, y: ev.clientY } });
  item.focus();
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
  el.append(scroll, live);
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
  table.addEventListener("keydown", (ev) => gridKey(el, ev));
  table.addEventListener("pointerdown", (ev) => gridPointer(el, ev));
  table.addEventListener("click", (ev) => gridClick(el, ev));
  table.addEventListener("dblclick", (ev) => {
    const cell = ev.target.closest(".ui-grid-cell");
    if (cell?._c !== undefined) gridEdit(el, cell._r, cell._c);
  });
  table.addEventListener("contextmenu", (ev) => gridMenu(el, ev));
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
  leaf: true,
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
