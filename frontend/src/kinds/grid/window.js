// DataGrid, part 3: the window. Above a row count Python sends only `count` and `version`; the rows in view (and a
// few around them) come from `UI.transport.rows`, the call the virtual table makes while it scrolls.
// The row height is fixed (the header's), so row `r` sits at `r * height` and the scroll bar is the real size.
// `el._rows`, `_rowEls`, `_cells` and `_checks` stay indexed by the row's place, with holes for rows not loaded.

const GRID_OVERSCAN = 12; // rows kept drawn above and below the visible ones (more than a PageUp / PageDown)

function gridWinInit(el) {
  el._win = {
    gen: 0,
    fetching: false,
    live: new Set(),
    wait: null,
    queued: false,
    raf: 0,
    first: 0,
    last: 0,
    top: false,
  };
  el._rows = [];
  el._rows.length = Number(el._node.p.count) || 0;
  el._rowEls = [];
  el._cells = [];
  el._checks = [];
  el._table.classList.add("windowed");
  el._scroll.addEventListener("scroll", () => {
    if (el._win.raf) return;
    el._win.raf = requestAnimationFrame(() => {
      el._win.raf = 0;
      gridWinFill(el);
    });
  });
  new ResizeObserver(() => gridWinFill(el)).observe(el._scroll);
}

/** The rows `[first, last)` to keep drawn: the visible ones and the overscan. */
function gridWinBounds(el, h) {
  const count = el._rows.length;
  const top = Math.floor(el._scroll.scrollTop / h);
  const rows = Math.ceil((el._scroll.clientHeight - h) / h) + 1; // the header takes one row of the height
  const first = gridClamp(top - GRID_OVERSCAN, 0, count);
  const last = gridClamp(top + rows + GRID_OVERSCAN, 0, count);
  return [first, last];
}

function gridWinDrop(el, r) {
  const ed = el._editing;
  if (ed?.r === r) {
    if (ed.pop) ed.pop.hidePopover();
    else el._editing = null;
  }
  el._rowEls[r]?.remove();
  delete el._rowEls[r];
  delete el._cells[r];
  delete el._checks[r];
  el._win.live.delete(r);
}

function gridWinAdd(el, r, h) {
  const rowEl = gridRowEl(el, el._rows[r], r);
  rowEl.style.top = `${r * h}px`;
  el._rowEls[r] = rowEl;
  el._body.append(rowEl);
  el._win.live.add(r);
}

/** Draws the cached rows of the window, drops the ones far away (never the current or the edited row) and asks
 * Python for the rest. */
function gridWinFill(el) {
  const w = el._win;
  if (!el.isConnected || !el._cols.length) return;
  const h = el._head.offsetHeight;
  if (!h) return;
  el._body.style.height = `${el._rows.length * h}px`;
  const [first, last] = gridWinBounds(el, h);
  w.first = first;
  w.last = last;
  for (const r of [...w.live]) {
    if ((r < first || r >= last) && r !== el._cur?.r && r !== el._editing?.r) gridWinDrop(el, r);
  }
  let from = -1;
  let added = false;
  for (let r = first; r < last; r++) {
    if (w.live.has(r)) continue;
    if (el._rows[r]) {
      gridWinAdd(el, r, h);
      added = true;
    } else if (from < 0) from = r;
  }
  if (added) {
    gridPaintChecks(el);
    gridPaintSel(el);
  }
  if (w.wait && el._cells[w.wait.r]) {
    const { fn } = w.wait;
    w.wait = null;
    fn();
  }
  if (from >= 0) gridWinFetch(el, from, last);
}

function gridWinPut(el, r, row) {
  if (r >= el._rows.length) return;
  const had = el._rows[r];
  el._rows[r] = row;
  if (!el._rowEls[r]) return; // not drawn: `gridWinFill` draws it
  if (had?.id !== row.id) return gridWinDrop(el, r); // another row came to this place
  el._cols.forEach((col, c) => {
    const cell = el._cells[r][c];
    if (!cell.classList.contains("editing") && !gridSame(row.v[col.key], had.v[col.key])) {
      gridPaint(cell, col, row.v[col.key]);
    }
  });
}

function gridWinFetch(el, start, end) {
  const w = el._win;
  if (w.fetching) return;
  w.fetching = true;
  const gen = w.gen;
  Promise.resolve(UI.transport.rows(el._node.id, start, end))
    .then((data) => {
      if (gen !== w.gen || !el.isConnected) return;
      w.fetching = false;
      const rows = Array.isArray(data?.rows) ? data.rows : [];
      for (const [k, row] of rows.entries()) gridWinPut(el, start + k, row);
      if (rows.length) gridWinFill(el); // an empty answer would ask again for ever: the next patch fixes the count
    })
    .catch(() => {
      if (gen === w.gen) w.fetching = false;
    });
}

/** Scrolls so that row `r` is in view (under the sticky header), then draws. */
function gridWinReveal(el, r) {
  const h = el._head.offsetHeight;
  if (!h) return;
  const s = el._scroll;
  if (r * h < s.scrollTop) s.scrollTop = r * h;
  else if ((r + 2) * h > s.scrollTop + s.clientHeight) s.scrollTop = (r + 2) * h - s.clientHeight;
  gridWinFill(el);
}

/** Runs `fn` once row `r` is drawn (now, or when its slice arrives). */
function gridWinWhen(el, r, fn) {
  if (el._cells[r]) return fn();
  el._win.wait = { r, fn };
  gridWinReveal(el, r);
}

/** The first and last row of `r0..r1` that may be drawn: those between the drawn ones. */
function gridWinClamp(el, r0, r1) {
  const live = [...el._win.live];
  if (!live.length) return [1, 0];
  return [Math.max(r0, Math.min(...live)), Math.min(r1, Math.max(...live))];
}

/** Draws the grid again (columns changed): every row element is rebuilt from the cached rows. */
function gridWinRender(el) {
  const had = el._cur;
  const focused = el._table.contains(document.activeElement) && !el._editing;
  for (const r of [...el._win.live]) gridWinDrop(el, r);
  el._lit = [];
  el._tab = null;
  el._table.setAttribute("aria-rowcount", String(el._rows.length + 1));
  gridPaintChecks(el);
  if (!el._rows.length || !el._cols.length) {
    el._cur = null;
    return;
  }
  const c = Math.max(
    0,
    el._cols.findIndex((col) => col.key === had?.key),
  );
  el._anchor = null;
  gridSetCur(el, had?.r ?? 0, c, false, focused);
  gridWinFill(el);
}

/** The rows changed in Python (`count` or `version`): keeps what is drawn and asks again for the window. */
function gridWinRefresh(el) {
  const w = el._win;
  if (w.queued) return;
  w.queued = true;
  queueMicrotask(() => {
    w.queued = false;
    gridWinRefetch(el);
  });
}

/** Back to the first row at the next refetch, when the new rows are in. */
function gridWinTop(el) {
  el._win.top = true;
  gridWinRefresh(el);
}

function gridWinRefetch(el) {
  const w = el._win;
  const count = Math.max(0, Number(el._node.p.count) || 0);
  const kept = [];
  kept.length = count;
  for (const r of [...w.live]) {
    if (r < count) kept[r] = el._rows[r];
    else gridWinDrop(el, r);
  }
  el._rows = kept;
  if (w.top) {
    w.top = false;
    el._scroll.scrollTop = 0;
    if (count && el._cols.length) gridSetCur(el, 0, el._cur?.c ?? 0, false, false); // same column, first row
  }
  w.gen += 1;
  w.fetching = false;
  el._table.setAttribute("aria-rowcount", String(count + 1));
  if (el._cur && el._cur.r >= count) {
    el._cur = null;
    if (count && el._cols.length) gridSetCur(el, count - 1, 0, false, false);
  }
  const h = el._head.offsetHeight;
  if (!el.isConnected || !h) return;
  el._body.style.height = `${count * h}px`;
  const [first, last] = gridWinBounds(el, h);
  if (first < last) gridWinFetch(el, first, last);
  gridWinFill(el);
  if (el._added != null && count > el._added) {
    gridSetCur(el, el._added, 0, false);
    el._added = null;
  }
}

// used by grid.js: Biome looks at one file at a time and would flag them as unused
UI.gridWin = {
  init: gridWinInit,
  fill: gridWinFill,
  top: gridWinTop,
  render: gridWinRender,
  refresh: gridWinRefresh,
  refetch: gridWinRefetch,
  reveal: gridWinReveal,
  when: gridWinWhen,
  clamp: gridWinClamp,
};
