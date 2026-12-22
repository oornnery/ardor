// DataGrid, part 1: cell types, in-place editing, option picker and clipboard.
// The grid itself (mount, selection, keyboard, columns) is in grid.js.

const GRID_TONES = ["info", "success", "warning", "destructive", "secondary", "outline"];
const GRID_NUMBER_DIGITS = [0, 10]; // a number cell shows up to 10 decimals, no trailing zeros
const GRID_MAX_PASTE = 2000; // cells of one paste; Python refuses more
const GRID_URL = /^(https?:\/\/\S+|mailto:\S+)$/i;
const GRID_YES = new Set(["true", "sim", "1", "x", "s", "yes"]);
const GRID_NO = new Set(["false", "não", "nao", "0", "", "n", "no"]);
const GRID_EMPTY = { text: "", url: "", checkbox: false, multi: [] };

const gridNorm = (v) => (v === "" || (Array.isArray(v) && !v.length) ? null : (v ?? null));
const gridSame = (a, b) => JSON.stringify(gridNorm(a)) === JSON.stringify(gridNorm(b));
const gridEmpty = (col) => GRID_EMPTY[col.type] ?? null;
const gridCanEdit = (el, col) => !!el._node.p.editable && col.editable !== false;

const gridDateText = (iso) => UI.fmt.dateInput(iso);

/** A typed date (the locale's order, or ISO) → ISO, or `null` when it is not a real date. */
const gridDateIso = (text) => UI.fmt.dateParse(text) || UI.fmt.isoParse(text) || null;

/** The value as text: what the edit field shows and what goes to the clipboard. */
function gridText(col, v) {
  if (v == null) return "";
  if (col.type === "number") return String(v).replace(".", UI.locale.decimal);
  if (col.type === "checkbox") return v ? "true" : "false";
  if (col.type === "multi") return v.join(", ");
  if (col.type === "date") return gridDateText(v);
  return String(v);
}

function gridNumber(text) {
  if (!text.trim()) return null;
  return UI.fmt.parse(text) ?? Number.NaN;
}

function gridOption(col, text) {
  const t = text.trim().toLowerCase();
  return col.options.find((o) => o.toLowerCase() === t);
}

function gridParseMulti(col, text) {
  const out = [];
  for (const part of text.split(/[,;]/)) {
    if (!part.trim()) continue;
    const opt = gridOption(col, part);
    if (opt === undefined) return null;
    if (!out.includes(opt)) out.push(opt);
  }
  return { value: out };
}

/** Text -> `{value}` of the column type, or `null` if it does not fit (the field marks an error; paste skips the cell). */
function gridParse(col, text) {
  let hit;
  switch (col.type) {
    case "number": {
      const n = gridNumber(text);
      hit = Number.isNaN(n) ? null : { value: n };
      break;
    }
    case "checkbox": {
      const t = text.trim().toLowerCase();
      hit = GRID_YES.has(t) ? { value: true } : GRID_NO.has(t) ? { value: false } : null;
      break;
    }
    case "select": {
      const opt = text.trim() ? gridOption(col, text) : null;
      hit = opt === undefined ? null : { value: opt };
      break;
    }
    case "multi":
      hit = gridParseMulti(col, text);
      break;
    case "date": {
      const iso = text.trim() ? gridDateIso(text) : null;
      hit = iso === null && text.trim() ? null : { value: iso };
      break;
    }
    case "url":
      hit = !text.trim() || GRID_URL.test(text.trim()) ? { value: text.trim() } : null;
      break;
    default:
      hit = { value: text };
  }
  return hit && col.required && gridNorm(hit.value) === null ? null : hit;
}

function gridBadge(col, opt) {
  return UI.h("span", `ui-badge ${GRID_TONES[col.options.indexOf(opt) % GRID_TONES.length]}`, opt);
}

/** Draws the value inside the cell, by type. */
function gridPaint(cell, col, v) {
  const kids = [];
  if (col.type === "checkbox") {
    const wrap = UI.h("span", "ui-grid-box");
    const box = UI.h("input", "ui-checkbox");
    box.type = "checkbox";
    box.checked = !!v;
    box.tabIndex = -1;
    box.disabled = cell.hasAttribute("aria-readonly");
    box.setAttribute("aria-label", col.title);
    wrap.append(box);
    kids.push(wrap);
  } else if (col.type === "select" && v) kids.push(gridBadge(col, v));
  else if (col.type === "multi" && v?.length) kids.push(...v.map((o) => gridBadge(col, o)));
  else if (col.type === "number" && v != null) {
    const text = col.format === "money" ? UI.fmt.money(v) : UI.fmt.number(v, GRID_NUMBER_DIGITS);
    kids.push(UI.h("span", "ui-grid-text", text));
  } else if (v != null && v !== "" && col.type !== "select" && col.type !== "multi") {
    kids.push(UI.h("span", col.type === "url" ? "ui-grid-text ui-grid-link" : "ui-grid-text", gridText(col, v)));
  }
  cell.replaceChildren(...kids);
}

/** Applies the edits `[row, column, value]` right away and asks Python to validate; if it does not save, `gridSettle` undoes. */
function gridCommit(el, edits) {
  const out = [];
  for (const [r, c, value] of edits) {
    const col = el._cols[c];
    const row = el._rows[r];
    if (!row || !gridCanEdit(el, col) || gridSame(row.v[col.key], value)) continue; // a windowed grid: row not loaded
    row.v[col.key] = value;
    gridPaint(el._cells[r][c], col, value);
    out.push([row.id, col.key, value]);
  }
  if (!out.length) return;
  // Python refuses more than GRID_MAX_PASTE cells per event: a large range goes in batches
  const lots = Math.ceil(out.length / GRID_MAX_PASTE);
  for (let i = 0; i < out.length; i += GRID_MAX_PASTE) UI.emit(el._node.id, "edit", out.slice(i, i + GRID_MAX_PASTE));
  if (lots > 1) gridSay(el, UI.t("grid.cells_changed", { count: out.length, batches: lots }));
  gridSettle(el);
}

/** Opens the link of a `url` cell through the lib's external link path (the <a> click that `00-core.js` handles). */
function gridOpenLink(el, r, c) {
  const href = el._rows[r].v[el._cols[c].key];
  if (typeof href !== "string" || !GRID_URL.test(href)) return;
  const a = UI.h("a");
  a.href = href;
  a.rel = "noopener";
  a.hidden = true;
  el.append(a);
  a.click();
  a.remove();
}

// ---------------------------------------------------------------- edit field

function gridEdit(el, r, c, seed) {
  const col = el._cols[c];
  if (el._editing || !gridCanEdit(el, col) || col.type === "checkbox") return;
  if (col.type === "select" || col.type === "multi") return gridPicker(el, r, c, seed);
  const cell = el._cells[r][c];
  const input = UI.h("input", "ui-grid-input");
  input.type = "text";
  input.value = seed ?? gridText(col, el._rows[r].v[col.key]);
  input.setAttribute("aria-label", col.title);
  if (col.type === "number") input.inputMode = "decimal";
  if (col.type === "date") input.placeholder = UI.fmt.datePlaceholder();
  const ed = { id: el._rows[r].id, key: col.key, r, c, input };
  el._editing = ed;
  cell.classList.add("editing");
  cell.replaceChildren(input);
  if (col.type === "date" && el._node.p.calendar_icon) cell.append(gridCalButton(el, ed));
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
  input.addEventListener("keydown", (ev) => gridEditKey(el, ed, ev));
  input.addEventListener("input", () => input.removeAttribute("aria-invalid"));
  input.addEventListener("blur", () => {
    if (el._editing === ed && !ed.moving && !ed.pop && !gridFinish(el, true)) gridFinish(el, false);
  });
}

/** Closes the field; `save` stores the text (returns false and marks an error if it does not fit). */
function gridFinish(el, save) {
  const ed = el._editing;
  const col = el._cols[ed.c];
  const parsed = save ? gridParse(col, ed.input.value) : null;
  if (save && !parsed) {
    ed.input.setAttribute("aria-invalid", "true");
    return false;
  }
  el._editing = null;
  const cell = el._cells[ed.r][ed.c];
  cell.classList.remove("editing");
  gridPaint(cell, col, el._rows[ed.r].v[col.key]);
  if (parsed) gridCommit(el, [[ed.r, ed.c, parsed.value]]);
  return true;
}

function gridEditKey(el, ed, ev) {
  ev.stopPropagation();
  if (ev.key === "ArrowDown" && ed.openCal) {
    ev.preventDefault();
    return ed.openCal();
  }
  const move = { Enter: [ev.shiftKey ? -1 : 1, 0], Tab: [0, ev.shiftKey ? -1 : 1] }[ev.key];
  if (ev.key !== "Escape" && !move) return;
  ev.preventDefault();
  if (!gridFinish(el, ev.key !== "Escape")) return;
  if (move) gridMove(el, move[0], move[1], false);
  else gridFocusCur(el);
}

// ---------------------------------------------------------------- calendar of the `date` cell

function gridCalButton(el, ed) {
  const b = UI.h("button", "ui-grid-cal");
  b.type = "button";
  b.tabIndex = -1;
  b.setAttribute("aria-label", UI.t("calendar.open"));
  b.setAttribute("aria-haspopup", "dialog");
  b.append(UI.icon(el._node.p.calendar_icon, 14));
  b.addEventListener("pointerdown", (ev) => ev.preventDefault()); // the field keeps focus
  ed.openCal = () => gridCalendar(el, ed);
  b.addEventListener("click", ed.openCal);
  return b;
}

function gridCalendar(el, ed) {
  if (ed.pop) return ed.pop.hidePopover();
  const pop = UI.h("div", "ui-grid-picker ui-grid-calendar");
  pop.setAttribute("popover", "auto");
  pop.setAttribute("role", "dialog");
  pop.setAttribute("aria-label", UI.t("calendar.pick_date"));
  const cal = buildCalendar({
    value: gridDateIso(ed.input.value) || "",
    onPick: (iso) => {
      ed.input.value = gridDateText(iso);
      ed.pop = null;
      pop.hidePopover();
      if (el._editing === ed && !gridFinish(el, true)) gridFinish(el, false);
      gridFocusCur(el);
    },
  });
  pop.append(cal);
  pop.addEventListener("toggle", (ev) => {
    if (ev.newState !== "closed") return;
    pop.remove();
    if (ed.pop !== pop) return;
    ed.pop = null;
    if (el._editing === ed) ed.input.focus();
  });
  ed.pop = pop;
  el.append(pop);
  pop.showPopover();
  positionPanel(pop, el._cells[ed.r][ed.c], { side: "bottom", align: "start", gap: 2 });
  cal._cal.focus();
}

// ---------------------------------------------------------------- option picker (select and multi)

function gridPicker(el, r, c, seed) {
  const col = el._cols[c];
  const multi = col.type === "multi";
  const pop = UI.h("div", "ui-grid-picker");
  pop.setAttribute("popover", "auto");
  const input = UI.h("input", "ui-grid-search");
  input.placeholder = multi ? UI.t("grid.search_check") : UI.t("grid.search");
  input.setAttribute("aria-label", UI.t("grid.options_for", { name: col.title }));
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-expanded", "true");
  const list = UI.h("div", "ui-grid-options");
  list.setAttribute("role", "listbox");
  list.id = `ui-grid-list-${el._node.id}`;
  input.setAttribute("aria-controls", list.id);
  if (multi) list.setAttribute("aria-multiselectable", "true");
  input.value = seed ?? "";
  pop.append(input, list);
  const ed = { id: el._rows[r].id, key: col.key, r, c, picker: true, pop };
  el._editing = ed;
  let items = [];
  let active = 0;
  const current = () => el._rows[ed.r].v[col.key];
  const picked = (opt) => (multi ? (current() || []).includes(opt) : current() === opt);
  const choose = (opt) => {
    if (opt === null) gridCommit(el, [[ed.r, ed.c, gridEmpty(col)]]);
    else if (multi) {
      const now = current() || [];
      gridCommit(el, [[ed.r, ed.c, now.includes(opt) ? now.filter((o) => o !== opt) : [...now, opt]]]);
    } else gridCommit(el, [[ed.r, ed.c, opt]]);
    if (multi && opt !== null) paint();
    else pop.hidePopover();
  };
  const paint = () => {
    const q = input.value.trim().toLowerCase();
    items = col.options.filter((o) => o.toLowerCase().includes(q));
    if (!col.required && !q && gridNorm(current()) !== null) items.push(null);
    active = Math.max(0, Math.min(active, items.length - 1));
    list.replaceChildren(
      ...items.map((opt, i) => {
        const row = UI.h(
          "div",
          `ui-option${opt !== null && picked(opt) ? " selected" : ""}${i === active ? " active" : ""}`,
        );
        row.id = `${list.id}-${i}`;
        row.setAttribute("role", "option");
        row.setAttribute("aria-selected", String(opt !== null && picked(opt)));
        row.append(opt === null ? UI.h("span", "ui-grid-clear", UI.t("common.clear")) : gridBadge(col, opt));
        if (opt !== null && picked(opt)) {
          const mark = UI.h("span", "ui-option-check");
          mark.append(UI.icon(UI.ICONS.check, 14));
          row.append(mark);
        }
        row.addEventListener("pointerdown", (ev) => {
          ev.preventDefault(); // the search field keeps focus
          choose(opt);
        });
        return row;
      }),
    );
    if (!items.length) list.append(UI.h("div", "ui-option-empty", UI.t("common.no_options")));
    input.setAttribute("aria-activedescendant", items.length ? `${list.id}-${active}` : "");
    list.children[active]?.scrollIntoView?.({ block: "nearest" });
  };
  input.addEventListener("input", () => {
    active = 0;
    paint();
  });
  input.addEventListener("keydown", (ev) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
    if (step) {
      active = (active + step + items.length) % Math.max(items.length, 1);
      paint();
    } else if (ev.key === "Enter" && items.length) choose(items[active]);
    else if (ev.key === "Tab" || ev.key === "Escape") pop.hidePopover();
    else return;
    ev.preventDefault();
  });
  pop.addEventListener("toggle", (ev) => {
    if (ev.newState !== "closed") return;
    pop.remove();
    el._editing = null;
    gridFocusCur(el);
  });
  // the row may change index (or the column place) while the picker is open: repositions on the new cell
  ed.place = () => {
    const cell = el._cells[ed.r][ed.c];
    pop.style.minWidth = `${Math.max(cell.offsetWidth, 208)}px`;
    positionPanel(pop, cell, { side: "bottom", align: "start", gap: 2 });
    paint();
  };
  el.append(pop);
  pop.showPopover();
  ed.place();
  input.focus();
}

// ---------------------------------------------------------------- clipboard (TSV)

/** A range of a windowed grid goes to Python by row place and column key: it holds the rows the page does not. */
function gridRangeAsk(el, op, extra = {}) {
  const [r0, c0, r1, c1] = gridRange(el);
  const keys = el._cols.slice(c0, c1 + 1).map((col) => col.key);
  UI.emit(el._node.id, "range", { op, rows: [r0, r1], cols: keys, ...extra });
}

function gridCopy(el, ev) {
  if (el._editing || !el._cur) return;
  ev.preventDefault();
  if (el._win) return gridRangeAsk(el, "copy"); // Python sends the text back through the clipboard effect
  const [r0, c0, r1, c1] = gridRange(el);
  const lines = [];
  for (let r = r0; r <= r1; r++) {
    const cells = [];
    for (let c = c0; c <= c1; c++) {
      cells.push(gridText(el._cols[c], el._rows[r]?.v[el._cols[c].key]).replace(/[\t\r\n]+/g, " "));
    }
    lines.push(cells.join("\t"));
  }
  ev.clipboardData.setData("text/plain", lines.join("\n"));
}

function gridPaste(el, ev) {
  if (el._editing || !el._cur) return;
  ev.preventDefault();
  const text = ev.clipboardData.getData("text/plain").replace(/\r\n?/g, "\n").replace(/\n$/, "");
  const edits = [];
  let rows = 0;
  let cols = 0;
  text.split("\n").forEach((line, i) => {
    const r = el._cur.r + i;
    if (r >= el._rows.length) return;
    rows = i + 1;
    line.split("\t").forEach((part, j) => {
      const c = el._cur.c + j;
      if (c >= el._cols.length) return;
      cols = Math.max(cols, j + 1);
      const hit = gridCanEdit(el, el._cols[c]) ? gridParse(el._cols[c], part) : null; // read-only: never sent
      if (hit) edits.push([r, c, hit.value]);
    });
  });
  if (el._win) {
    if (edits.length)
      UI.emit(el._node.id, "range", { op: "paste", cells: edits.map(([r, c, v]) => [r, el._cols[c].key, v]) });
  } else {
    gridCommit(el, edits.slice(0, GRID_MAX_PASTE));
    if (edits.length > GRID_MAX_PASTE)
      gridSay(el, UI.t("grid.paste_cut", { max: GRID_MAX_PASTE, total: edits.length }));
  }
  if (rows && cols) {
    el._anchor = { ...el._cur };
    gridSetCur(el, el._cur.r + rows - 1, el._cur.c + cols - 1, true);
  }
}

// used by grid.js: Biome looks at one file at a time and would flag them as unused
UI.gridEdit = { gridOpenLink, gridEdit, gridCopy, gridPaste };
