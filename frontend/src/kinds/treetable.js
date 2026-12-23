// TreeTable: tree table (treegrid). With state bound Python sends only the visible rows; without, it sends all and open/close is local.

function ttRows(el) {
  return [...el._tt.body.children];
}

function ttCell(col, value, row, first) {
  const cell = dataTableCell(col, value);
  if (!first) return cell;
  const caret = row.kids
    ? UI.glyph("span", "ui-tree-caret", row.open ? "down" : "right", 14)
    : UI.h("span", "ui-tree-caret");
  caret.setAttribute("aria-hidden", "true");
  cell.classList.add("ui-tt-first");
  cell.style.setProperty("--level", String(row.level - 1));
  cell.prepend(caret);
  return cell;
}

function ttRow(el, row) {
  const st = el._tt;
  const tr = UI.h("div", "ui-tt-row");
  tr.setAttribute("role", "row");
  tr.dataset.key = row.id;
  tr.setAttribute("aria-level", String(row.level));
  tr.setAttribute("aria-selected", String(st.selected === row.id));
  if (row.kids) tr.setAttribute("aria-expanded", String(row.open));
  if (row.kids && row.open && row.loading) tr.setAttribute("aria-busy", "true");
  tr.classList.toggle("selected", st.selected === row.id);
  tr.tabIndex = row.id === st.active ? 0 : -1;
  st.cols.forEach((col, i) => {
    tr.append(ttCell(col, row.cells[i], row, i === 0));
  });
  return tr;
}

/** The spinner row under an open row whose children are being loaded. */
function ttLoadingRow(st, row) {
  const tr = UI.h("div", "ui-tt-row ui-tree-loading");
  tr.setAttribute("role", "presentation");
  tr.setAttribute("aria-hidden", "true");
  st.cols.forEach((_col, i) => {
    const cell = UI.h("div", "ui-table-cell");
    if (i === 0) {
      cell.classList.add("ui-tt-first");
      cell.style.setProperty("--level", String(row.level));
      cell.append(UI.h("span", "ui-tree-caret"), UI.h("span", "ui-spinner"));
    }
    tr.append(cell);
  });
  return tr;
}

// Local mode: `st.all` has all rows and `st.open` the open ids; the visible ones come from there.
function ttShow(st) {
  if (!st.local) {
    st.rows = st.all;
    return;
  }
  const hidden = new Set();
  st.rows = [];
  for (const r of st.all) {
    if (hidden.has(r.parent)) {
      hidden.add(r.id);
      continue;
    }
    const open = r.kids && st.open.has(r.id);
    if (r.kids && !open) hidden.add(r.id);
    st.rows.push({ ...r, open });
  }
}

function ttRender(el) {
  const st = el._tt;
  const hadFocus = el.contains(document.activeElement);
  if (!st.rows.some((r) => r.id === st.active)) {
    const shown = st.rows.some((r) => r.id === st.selected);
    st.active = shown ? st.selected : (st.rows[0]?.id ?? null);
  }
  st.body.replaceChildren(
    ...st.rows.flatMap((r) => (r.loading && r.open ? [ttRow(el, r), ttLoadingRow(st, r)] : [ttRow(el, r)])),
  );
  if (hadFocus)
    ttRows(el)
      .find((tr) => tr.dataset.key === st.active)
      ?.focus();
}

function ttMove(el, key) {
  const st = el._tt;
  if (key == null) return;
  st.active = key;
  for (const tr of ttRows(el)) tr.tabIndex = tr.dataset.key === key ? 0 : -1;
  ttRows(el)
    .find((tr) => tr.dataset.key === key)
    ?.focus();
}

function ttSelect(el, key) {
  const st = el._tt;
  st.selected = key;
  ttMove(el, key);
  for (const tr of ttRows(el)) {
    const on = tr.dataset.key === key;
    tr.classList.toggle("selected", on);
    tr.setAttribute("aria-selected", String(on));
  }
  UI.emit(el._node.id, "pick", key);
}

function ttToggle(el, key, open) {
  const st = el._tt;
  st.active = key;
  if (st.local) {
    if (open) st.open.add(key);
    else st.open.delete(key);
    ttShow(st);
    ttRender(el);
  }
  UI.emit(el._node.id, "toggle", [key, open]);
}

function ttKey(el, ev) {
  const st = el._tt;
  const tr = ev.target.closest(".ui-tt-row");
  const at = st.rows.findIndex((r) => r.id === tr?.dataset.key);
  if (at < 0) return;
  const row = st.rows[at];
  let handled = true;
  if (ev.key === "ArrowDown") ttMove(el, st.rows[Math.min(st.rows.length - 1, at + 1)].id);
  else if (ev.key === "ArrowUp") ttMove(el, st.rows[Math.max(0, at - 1)].id);
  else if (ev.key === "Home") ttMove(el, st.rows[0].id);
  else if (ev.key === "End") ttMove(el, st.rows[st.rows.length - 1].id);
  else if (ev.key === "ArrowRight" && row.kids) {
    if (row.open) ttMove(el, st.rows[at + 1].id);
    else ttToggle(el, row.id, true);
  } else if (ev.key === "ArrowLeft" && (row.open || row.parent)) {
    if (row.open) ttToggle(el, row.id, false);
    else ttMove(el, row.parent);
  } else if (ev.key === "Enter" || ev.key === " ") ttSelect(el, row.id);
  else handled = false;
  if (handled) ev.preventDefault();
}

UI.kind("treetable", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-table ui-treetable");
    el.setAttribute("role", "treegrid");
    if (p.label) el.setAttribute("aria-label", p.label);
    el.style.setProperty("--tcols", dataCols(p, null));
    el.style.setProperty("--rowh", "40px");
    const head = UI.h("div", "ui-table-head");
    head.setAttribute("role", "row");
    for (const col of p.columns || []) {
      const cell = UI.h("div", `ui-table-head-cell align-${col.align || "left"}`, col.label);
      cell.setAttribute("role", "columnheader");
      head.append(cell);
    }
    const body = UI.h("div", "ui-table-body");
    body.setAttribute("role", "rowgroup");
    el.append(head, body);
    el._tt = {
      cols: p.columns || [],
      body,
      all: p.rows || [],
      rows: [],
      local: !!p.local,
      open: new Set((p.rows || []).filter((r) => r.open).map((r) => r.id)),
      selected: p.selected ?? null,
      active: p.selected ?? null,
    };
    ttShow(el._tt);
    el.addEventListener("click", (ev) => {
      const tr = ev.target.closest(".ui-tt-row");
      const row = el._tt.rows.find((r) => r.id === tr?.dataset.key);
      if (!row) return;
      if (row.kids && ev.target.closest(".ui-tree-caret")) ttToggle(el, row.id, !row.open);
      else ttSelect(el, row.id);
    });
    el.addEventListener("keydown", (ev) => ttKey(el, ev));
    UI.dataRows.tips(el);
    body.addEventListener("scroll", () => {
      head.scrollLeft = body.scrollLeft;
    });
    new ResizeObserver(() => UI.dataRows.gutter({ head, body })).observe(body);
    ttRender(el);
    return el;
  },
  update(el, prop, value) {
    const st = el._tt;
    if (prop === "rows") {
      st.all = value || [];
      if (st.local) st.open = new Set(st.all.filter((r) => r.open).map((r) => r.id));
      ttShow(st);
    } else if (prop === "selected") st.selected = value ?? null;
    else return false;
    ttRender(el);
    return true;
  },
});
