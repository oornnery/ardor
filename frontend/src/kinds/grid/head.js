// DataGrid: the column header. Widths, resizing, reordering by pointer and the header cells.

const GRID_COL_W = 160; // px of a column without width
const GRID_MIN_COL = 56; // minimum px when resizing
const GRID_CHECK_W = 40; // px of the row checkbox column
const GRID_DRAG = 5; // px the pointer moves before the click becomes a drag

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

// used by grid.js: Biome looks at one file at a time and would flag them as unused
UI.gridHead = { ordered: gridOrdered, render: gridRenderHead };
