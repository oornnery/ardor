// DataGrid: mouse selection, clicks and the row menu.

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
  const ids = ticked ? UI.gridSel.onIds(el) : [id];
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

// used by grid.js: Biome looks at one file at a time and would flag them as unused
UI.gridPointer = { down: gridPointer, click: gridClick, menu: gridMenu };
