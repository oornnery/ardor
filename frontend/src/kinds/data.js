// Tabela virtual: só as linhas visíveis, fatias pedidas ao Python.

const DATA_OVERSCAN = 8;
const DATA_MIN_COL = 56; // menor largura (px) ao arrastar a borda de uma coluna

// ---------------------------------------------------------------- tabela virtual

// Colunas do grid: [caixa de marcar] + colunas + [menu de ações]. `widths` vem do arrasto da borda.
function dataCols(p, widths) {
  const columns = p.columns || [];
  const parts = columns.map((col, i) => {
    const w = widths?.[i];
    if (w != null) return i === columns.length - 1 ? `minmax(${w}px, 1fr)` : `${w}px`;
    if (col.width == null) return "1fr";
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

// Cabeçalho com menu (a tabela tem `filters`): o botão abre ordem, busca na coluna, mover e ocultar.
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
  if (filtered) btn.setAttribute("aria-description", "Coluna filtrada");
  btn.addEventListener("click", () => dataColMenuOpen(el, col, btn));
  cell.append(btn);
}

function dataColMenu() {
  const panel = UI.h("div", "ui-menu ui-table-colmenu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.addEventListener("keydown", (ev) => {
    if (ev.target === panel._input && (ev.key === "Home" || ev.key === "End")) return; // são do campo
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

// Os valores da coluna, com caixa de marcar e a contagem de linhas; a busca do menu também estreita esta lista.
function dataColOptions(el, col, options, input) {
  const st = el._table.st;
  const panel = el._table.colmenu;
  const list = UI.h("div", "ui-table-colopts");
  list.setAttribute("role", "group");
  list.setAttribute("aria-label", `Valores de ${col.label}`);
  const picked = new Set(st.picks[col.name] || []);
  const rows = options.map(([text, count]) => {
    const btn = UI.h("button", "ui-menu-item");
    btn.type = "button";
    btn.setAttribute("role", "menuitemcheckbox");
    btn.setAttribute("aria-checked", String(picked.has(text)));
    btn.tabIndex = -1;
    const box = UI.glyph("span", "ui-table-colbox", "check", 12);
    box.setAttribute("aria-hidden", "true");
    btn.append(box, UI.h("span", "ui-menu-text", text || "(vazio)"), UI.h("span", "ui-menu-shortcut", String(count)));
    btn.addEventListener("click", () => {
      if (picked.has(text)) picked.delete(text);
      else picked.add(text);
      btn.setAttribute("aria-checked", String(picked.has(text)));
      UI.emit(el._node.id, "picks", [col.name, [...picked]]); // o menu fica aberto: dá para marcar várias
    });
    list.append(btn);
    panel._items.push(btn);
    return [btn, text.toLowerCase()];
  });
  const narrow = () => {
    const needle = input.value.trim().toLowerCase();
    for (const [btn, text] of rows) {
      btn.hidden = !!needle && !text.includes(needle);
      btn.disabled = btn.hidden; // fora da navegação por setas
    }
  };
  input.addEventListener("input", narrow);
  narrow();
  return list;
}

const DATA_FILTER_DELAY = 200; // ms sem digitar antes de mandar o filtro da coluna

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
  // uma linha só: a busca da coluna e, ao lado, os dois botões de ordem (só o ícone)
  const bar = UI.h("div", "ui-table-colbar");
  const box = UI.h("label", "ui-table-colsearch");
  const input = UI.h("input", "ui-input-control");
  input.placeholder = `Filtrar ${col.label}...`;
  input.setAttribute("aria-label", `Filtrar ${col.label}`);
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
      ["Ordem crescente", "arrowUp", false],
      ["Ordem decrescente", "arrowDown", true],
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
    const clear = item("Limpar filtro", UI.ICONS.x, "filter", [col.name, ""]);
    clear.addEventListener("click", () => UI.emit(el._node.id, "picks", [col.name, []]));
  }
  if (p.hide) {
    panel.append(UI.h("div", "ui-menu-sep"));
    item("Ocultar coluna", p.menu_icons.hide, "hide", col.name, { disabled: names.length < 2 });
  }
  panel.showPopover();
}

const DATA_DRAG_START = 5; // px que o ponteiro anda antes de o clique virar arrasto

// Segurar e arrastar o cabeçalho troca a coluna de lugar. A coluna acompanha o ponteiro e as vizinhas abrem
// espaço deslizando. Com eventos de ponteiro, não o arrastar-e-soltar nativo, que trava a janela do Qt no Wayland.
function dataHeadDrag(el, cell, col) {
  const t = el._table;
  cell.classList.add("draggable");
  const grip = UI.h("span", "ui-table-grip");
  grip.setAttribute("aria-hidden", "true");
  grip.append(UI.icon(el._node.p.menu_icons.grip, 14));
  cell.prepend(grip);
  cell.addEventListener("pointerdown", (ev) => {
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
      t.dragged = true; // o clique que vem depois de soltar não abre o menu nem ordena
      setTimeout(() => (t.dragged = false));
      const name = e.type === "pointerup" && to !== from ? el._node.p.columns[to]?.name : null;
      if (name != null) {
        // encaixa no lugar novo e espera o Python mandar as colunas na ordem nova (o cabeçalho é refeito)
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
  // capture: chega antes do botão do cabeçalho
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
    t.all = dataCheckbox("Selecionar todas as linhas");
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
    cell.setAttribute("aria-label", "Ações");
    t.head.append(cell);
  }
  // o menu de coluna aberto continua preso ao botão novo do mesmo nome
  if (t.colmenu?._col != null) {
    t.colmenu._trigger = [...t.head.querySelectorAll("[data-menu-col]")].find(
      (btn) => btn.dataset.menuCol === t.colmenu._col,
    );
  }
  dataTableSyncAll(el);
}

// A caixa do cabeçalho: marcada se todas as linhas da tabela estão marcadas, mista se só algumas.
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

// Linha escolhida (clique/Enter) e linha marcada (caixa) têm aparência própria; as duas valem aria-selected.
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
  else cell.textContent = value ?? "";
  return cell;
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
    cell.append(dataCheckbox(`Selecionar linha ${index + 1}`));
    row.append(cell);
  }
  for (const col of p.columns || []) row.append(dataTableCell(col, data[col.name]));
  if (p.actions) {
    const cell = UI.h("div", "ui-table-cell ui-table-actions");
    cell.setAttribute("role", "gridcell");
    const btn = UI.h("button", "ui-button ghost icon-only sm ui-table-actions-btn");
    btn.type = "button";
    btn.setAttribute("aria-label", `Ações da linha ${index + 1}`);
    btn.setAttribute("aria-haspopup", "menu");
    if (p.actions_icon) btn.append(UI.icon(p.actions_icon, 16));
    cell.append(btn);
    row.append(cell);
  }
  dataRowFlags(el, row);
  return row;
}

// Um menu só por tabela: o ⋯ de cada linha o abre e guarda a linha em `panel._row`.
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
  for (const row of t.st.rows.values()) row.remove();
  t.st.rows.clear();
  t.layer.replaceChildren();
  UI.replay(t.layer);
}

// O cabeçalho só reserva o espaço da barra de rolagem quando o corpo tem uma.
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
  const missing = [];
  for (let i = first; i < last; i++) if (!st.rows.has(i)) missing.push(i);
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
        // o servidor corrigiu a contagem: espera o próximo patch ou pede de novo com o total certo
        st.count = data.count;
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
    // espera o patch de seleção? não: o índice é válido agora; a seleção visual já foi feita
    dataTableSync(el);
    UI.emit(el._node.id, "pick", index);
  } else dataTableFill(el);
}

function dataTableKey(el, ev) {
  const t = el._table;
  const st = t.st;
  if (ev.target !== t.body) return; // teclas dos botões e caixas dentro das linhas são deles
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

function dataTableListen(el) {
  const t = el._table;
  t.body.addEventListener("scroll", () => {
    t.head.scrollLeft = t.body.scrollLeft;
    if (el._raf) return;
    el._raf = requestAnimationFrame(() => {
      el._raf = null;
      dataTableFill(el);
    });
  });
  new ResizeObserver(() => dataTableGutter(t)).observe(t.body);
  t.body.addEventListener("keydown", (ev) => dataTableKey(el, ev));
  t.layer.addEventListener("change", (ev) => {
    const row = ev.target.closest(".ui-table-row");
    if (!row || !ev.target.closest(".ui-table-check")) return;
    UI.emit(el._node.id, "check", [Number(row.dataset.row), ev.target.checked]);
  });
  t.layer.addEventListener("click", (ev) => {
    const row = ev.target.closest(".ui-table-row");
    if (!row || row.parentElement !== t.layer) return;
    const more = ev.target.closest(".ui-table-actions-btn");
    if (more && t.menu) {
      t.menu._trigger = more;
      t.menu._row = Number(row.dataset.index);
      t.menu.showPopover();
    } else if (!ev.target.closest(".ui-table-check")) {
      t.body.focus({ preventScroll: true });
      dataTableSelect(el, Number(row.dataset.index), true, false);
    }
  });
}

UI.kind("table", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", `ui-table${p.fit ? " fit" : ""}`);
    el.setAttribute("role", "grid");
    if (p.label) el.setAttribute("aria-label", p.label);
    if (p.checked != null) el.setAttribute("aria-multiselectable", "true");
    el.setAttribute("aria-colcount", String((p.columns || []).length + (p.checked != null) + !!p.actions));
    el.style.setProperty("--tcols", dataCols(p, null));
    el.style.setProperty("--rowh", `${p.row_height || 40}px`);
    const head = UI.h("div", "ui-table-head");
    head.setAttribute("role", "row");
    head.setAttribute("aria-rowindex", "1");
    const body = UI.h("div", "ui-table-body");
    body.setAttribute("role", "rowgroup");
    body.tabIndex = 0;
    const spacer = UI.h("div", "ui-table-spacer");
    const layer = UI.h("div", "ui-table-layer");
    body.append(spacer, layer);
    const empty = UI.h("div", "ui-table-empty", p.empty || "");
    el.append(head, body, empty);
    el._table = {
      head,
      body,
      spacer,
      layer,
      empty,
      all: null,
      menu: p.actions ? dataActionsMenu(el, p.actions) : null,
      colmenu: p.filters != null ? dataColMenu() : null,
      dragged: false,
      st: {
        rows: new Map(),
        version: p.version,
        fetching: false,
        gen: 0,
        count: p.count ?? 0,
        selected: p.selected ?? null,
        sort: p.sort || null,
        filters: p.filters || {},
        picks: p.picks || {},
        checked: new Set(p.checked || []),
        widths: null,
      },
    };
    if (el._table.menu) el.append(el._table.menu);
    if (el._table.colmenu) el.append(el._table.colmenu);
    dataTableListen(el);
    el._fill = () => dataTableFill(el);
    return el;
  },
  mounted(el) {
    dataTableHead(el);
    dataTableSync(el);
    // a montagem ainda não ligou o elemento ao documento: mede e pede a fatia no próximo microtask
    queueMicrotask(() => dataTableFill(el));
  },
  update(el, prop, value, _node) {
    const t = el._table;
    if (prop === "version" || prop === "count") {
      if (prop === "version") t.st.version = value;
      dataTableReset(el);
      dataTableSync(el);
      dataTableSyncAll(el);
      dataTableFill(el);
    } else if (prop === "row_height") {
      el.style.setProperty("--rowh", `${value || 40}px`);
      dataTableReset(el);
      dataTableSync(el);
      dataTableFill(el);
    } else if (prop === "selected") {
      t.st.selected = value ?? null;
      for (const row of t.st.rows.values()) dataRowFlags(el, row);
      dataTableSync(el);
    } else if (prop === "checked" && value != null && t.all) {
      t.st.checked = new Set(value);
      for (const row of t.st.rows.values()) dataRowFlags(el, row);
      dataTableSyncAll(el);
    } else if (prop === "sort") {
      t.st.sort = value || null;
      dataTableHead(el);
    } else if ((prop === "filters" || prop === "picks") && t.colmenu) {
      t.st[prop] = value || {};
      dataTableHead(el);
    } else if (prop === "empty") {
      t.empty.textContent = value || "";
    } else return false;
    return true;
  },
});
