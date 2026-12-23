// Virtual table: the body rows, the actions menu and the slice fetching.

const DATA_OVERSCAN = 8;

// The chosen row (click/Enter) and the checked row (box) each have their own look; both count as aria-selected.
function dataRowFlags(el, row) {
  const st = el._table.st;
  const picked = st.selected === Number(row.dataset.index);
  const checked = st.checked.has(Number(row.dataset.row));
  row.classList.toggle("selected", picked);
  row.classList.toggle("checked", checked);
  row.setAttribute("aria-selected", String(picked || checked));
  const box = row.querySelector(".ui-table-check input");
  if (box) box.checked = checked;
}

function dataTableCell(col, value) {
  const cell = UI.h("div", `ui-table-cell align-${col.align || "left"}`);
  cell.setAttribute("role", "gridcell");
  if (value && typeof value === "object") cell.append(UI.h("span", `ui-badge ${value.tone || "default"}`, value.t));
  else cell.append(UI.h("span", "ui-table-text", value ?? ""));
  return cell;
}

// A cut text shows whole as `title`: measured when pointed at, so that rows cost nothing while scrolling.
function dataTableTips(el) {
  el.addEventListener("pointerover", (ev) => {
    const text = ev.target.closest(".ui-table-text");
    if (text) UI.cutTip(text);
  });
}

function dataTableRow(el, index, cells) {
  const p = el._node.p;
  const rowh = Number(p.row_height) || 40;
  const data = cells && typeof cells === "object" ? cells : {};
  const row = UI.h("div", "ui-table-row");
  row.id = `ui-tr-${el._node.id}-${index}`;
  row.dataset.index = String(index);
  row.dataset.row = String(data._id ?? index);
  row.setAttribute("role", "row");
  row.setAttribute("aria-rowindex", String(index + 2));
  row.style.top = `${index * rowh}px`;
  row.style.height = `${rowh}px`;
  if (p.checked != null) {
    const cell = UI.h("div", "ui-table-cell ui-table-check");
    cell.setAttribute("role", "gridcell");
    cell.append(UI.dataHead.checkbox(UI.t("table.select_row", { n: index + 1 })));
    row.append(cell);
  }
  for (const col of p.columns || []) row.append(dataTableCell(col, data[col.name]));
  if (p.actions) {
    const cell = UI.h("div", "ui-table-cell ui-table-actions");
    cell.setAttribute("role", "gridcell");
    const btn = UI.h("button", "ui-button ghost icon-only sm ui-table-actions-btn");
    btn.type = "button";
    btn.setAttribute("aria-label", UI.t("table.row_actions", { n: index + 1 }));
    btn.setAttribute("aria-haspopup", "menu");
    if (p.actions_icon) btn.append(UI.icon(p.actions_icon, 16));
    cell.append(btn);
    row.append(cell);
  }
  dataRowFlags(el, row);
  return row;
}

// One menu per table: the ⋯ of each row opens it and keeps the row in `panel._row`.
function dataActionsMenu(el, items) {
  const panel = UI.h("div", "ui-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel._items = [];
  for (const item of items) {
    if (item.sep || item.label != null) continue;
    const btn = UI.h("button", `ui-menu-item${item.destructive ? " destructive" : ""}`);
    btn.type = "button";
    btn.setAttribute("role", "menuitem");
    btn.tabIndex = -1;
    btn.disabled = !!item.disabled;
    if (item.icon) btn.append(UI.icon(item.icon, 14));
    btn.append(UI.h("span", "ui-menu-text", item.text));
    btn.addEventListener("click", () => {
      panel.hidePopover();
      panel._trigger?.focus();
      UI.emit(el._node.id, "action", [panel._row, item.i]);
    });
    panel.append(btn);
    panel._items.push(btn);
  }
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
  panel.addEventListener("toggle", (ev) => {
    const open = ev.newState === "open";
    panel._trigger?.setAttribute("aria-expanded", String(open));
    if (!open) return;
    positionPanel(panel, panel._trigger);
    focusFirstItem(panel);
  });
  return panel;
}

function dataTableReset(el) {
  const t = el._table;
  t.st.gen += 1;
  t.st.fetching = false;
  t.st.stale = false;
  for (const row of t.st.rows.values()) row.remove();
  t.st.rows.clear();
  t.layer.replaceChildren();
  UI.replay(t.layer);
}

// New data: the old rows stay on screen until the new slice arrives (no empty frame).
function dataTableRefresh(el) {
  const st = el._table.st;
  st.gen += 1;
  st.fetching = false;
  st.stale = true;
}

// The header only reserves space for the scrollbar when the body has one.
function dataTableGutter(t) {
  t.head.style.paddingRight = `${t.body.offsetWidth - t.body.clientWidth}px`;
}

function dataTableFill(el) {
  if (!el._node || !el.isConnected) return;
  const t = el._table;
  dataTableGutter(t);
  const st = t.st;
  const p = el._node.p;
  const rowh = Number(p.row_height) || 40;
  const count = Math.max(0, Number(p.count) || 0);
  t.spacer.style.height = `${count * rowh}px`;
  const viewTop = t.body.scrollTop;
  const viewH = t.body.clientHeight || 480;
  const first = Math.max(0, Math.floor(viewTop / rowh) - DATA_OVERSCAN);
  const last = Math.min(count, Math.ceil((viewTop + viewH) / rowh) + DATA_OVERSCAN);
  for (const [i, row] of st.rows) {
    if (i < first || i >= last) {
      row.remove();
      st.rows.delete(i);
    }
  }
  if (st.stale && first >= last) dataTableReset(el);
  const missing = [];
  for (let i = first; i < last; i++) if (st.stale || !st.rows.has(i)) missing.push(i);
  if (!missing.length || st.fetching) return;
  st.fetching = true;
  const gen = st.gen;
  const start = missing[0];
  const end = missing[missing.length - 1] + 1;
  Promise.resolve(UI.transport.rows(el._node.id, start, end))
    .then((data) => {
      if (gen !== st.gen || !el.isConnected) return;
      st.fetching = false;
      if (data && Number.isInteger(data.count) && data.count !== Number(el._node.p.count)) {
        // the server corrected the count: waits for the next patch or asks again with the right total
        st.count = data.count;
      }
      if (st.stale) {
        st.stale = false;
        for (const row of st.rows.values()) row.remove();
        st.rows.clear();
      }
      if (data && Array.isArray(data.rows)) {
        data.rows.forEach((cells, k) => {
          const index = start + k;
          if (index >= count || st.rows.has(index)) return;
          const row = dataTableRow(el, index, cells);
          t.layer.append(row);
          st.rows.set(index, row);
        });
      }
      dataTableFill(el);
    })
    .catch(() => {
      st.fetching = false;
    });
}

function dataTableSelect(el, index, emitPick, scroll) {
  const t = el._table;
  const st = t.st;
  const count = Math.max(0, Number(el._node.p.count) || 0);
  if (!Number.isInteger(index) || index < 0 || index >= count) return;
  st.selected = index;
  for (const row of st.rows.values()) dataRowFlags(el, row);
  if (scroll) {
    const rowh = Number(el._node.p.row_height) || 40;
    const top = index * rowh;
    const bottom = top + rowh;
    if (top < t.body.scrollTop) t.body.scrollTop = top;
    else if (bottom > t.body.scrollTop + t.body.clientHeight) t.body.scrollTop = bottom - t.body.clientHeight;
  }
  if (emitPick) {
    // wait for the selection patch? no: the index is valid now; the visual selection was already done
    UI.dataHead.sync(el);
    UI.emit(el._node.id, "pick", index);
  } else dataTableFill(el);
}

function dataTableKey(el, ev) {
  const t = el._table;
  const st = t.st;
  if (ev.target !== t.body) return; // keys of the buttons and boxes inside the rows are theirs
  const count = Math.max(0, Number(el._node.p.count) || 0);
  if (!count) return;
  const page = Math.max(1, Math.floor((t.body.clientHeight || 400) / (Number(el._node.p.row_height) || 40)));
  const cur = st.selected == null ? null : st.selected;
  let next = null;
  if (ev.key === "ArrowDown") next = cur == null ? 0 : Math.min(count - 1, cur + 1);
  else if (ev.key === "ArrowUp") next = cur == null ? count - 1 : Math.max(0, cur - 1);
  else if (ev.key === "Home") next = 0;
  else if (ev.key === "End") next = count - 1;
  else if (ev.key === "PageDown") next = Math.min(count - 1, (cur ?? 0) + page);
  else if (ev.key === "PageUp") next = Math.max(0, (cur ?? 0) - page);
  else if (ev.key === "Enter") {
    if (cur == null) return;
    ev.preventDefault();
    UI.emit(el._node.id, "pick", cur);
    return;
  } else if (ev.key === " " && cur != null && el._node.p.checked != null) {
    const id = Number(st.rows.get(cur)?.dataset.row);
    ev.preventDefault();
    if (Number.isInteger(id)) UI.emit(el._node.id, "check", [id, !st.checked.has(id)]);
    return;
  } else return;
  ev.preventDefault();
  dataTableSelect(el, next, false, true);
}

// used by the other files of the table: Biome looks at one file at a time and would flag them as unused
UI.dataRows = {
  flags: dataRowFlags,
  actionsMenu: dataActionsMenu,
  reset: dataTableReset,
  refresh: dataTableRefresh,
  gutter: dataTableGutter,
  fill: dataTableFill,
  select: dataTableSelect,
  key: dataTableKey,
  tips: dataTableTips,
};
