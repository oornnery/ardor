// DataGrid: selection, focus, range actions and the keyboard (cells, header and the checkbox column).

const GRID_PAGE = 10; // rows of PageUp and PageDown
const GRID_KEY_W = 16; // px of an Alt+Shift+arrow on the column width

const gridClamp = (n, lo, hi) => Math.max(lo, Math.min(n, hi));
/** What Delete sends: the ticked ids, or `{all: [ids left out]}` after "select all" over a window. */
const gridOnIds = (el) => (el._allOn ? { all: [...el._skip] } : [...el._checked]);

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
  if (el._win) return el._node.p.editable && gridRangeAsk(el, "toggle", { value: !first });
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

// used by grid.js and pointer.js: Biome looks at one file at a time and would flag them as unused
UI.gridSel = { key: gridKey, onIds: gridOnIds };
