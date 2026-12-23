// BlockEditor, the table block: rows of plain text cells (`contenteditable`), Tab and Enter move between cells and a
// small bar adds or removes rows and columns. Python checks the sizes again (`max_rows`, `max_cols`, `max_cell`).

const BLOCKS_TABLE_ACTIONS = [
  ["row-add", "table.add_row", "table.add_row_tip"],
  ["col-add", "table.add_col", "table.add_col_tip"],
  ["row-del", "table.del_row", "table.del_row_tip"],
  ["col-del", "table.del_col", "table.del_col_tip"],
  ["header", "table.header", "table.header_tip"],
];

const blocksTableKey = (b) => JSON.stringify([b.header, b.rows]);

function blocksTableBuild(el, root, b, body) {
  const wrap = UI.h("div", "ui-block-table");
  const table = UI.h("table", "ui-block-grid");
  table.setAttribute("aria-label", BLOCK_LABELS.table);
  root._table = table;
  root._at = [0, 0];
  if (!el._node.p.readonly) {
    const bar = UI.h("div", "ui-block-tablebar");
    bar.setAttribute("role", "toolbar");
    bar.setAttribute("aria-label", BLOCK_LABELS.table);
    root._tools = BLOCKS_TABLE_ACTIONS.map(([name, label, tip]) => {
      const btn = UI.h("button", "ui-button ghost sm", UI.t(label));
      btn.type = "button";
      btn.title = UI.t(tip);
      btn.setAttribute("aria-label", UI.t(tip));
      btn.addEventListener("click", () => blocksTableAct(el, root, name));
      bar.append(btn);
      return btn;
    });
    wrap.append(bar);
  }
  wrap.append(table);
  body.append(wrap);
  blocksTableDraw(el, root, b);
}

/** Draws the cells again from `b.rows` (a structure change, or a change that came from Python). */
function blocksTableDraw(el, root, b) {
  const ro = !!el._node.p.readonly;
  root._key = blocksTableKey(b);
  root._table.replaceChildren(
    ...b.rows.map((row, r) => {
      const tr = UI.h("tr");
      for (const [c, text] of row.entries()) {
        const head = b.header && r === 0;
        const cell = UI.h(head ? "th" : "td", "ui-block-cell", text);
        if (head) cell.scope = "col";
        cell.contentEditable = ro ? "false" : "plaintext-only";
        cell.setAttribute("role", "textbox");
        cell.setAttribute("aria-label", UI.t("blocks.table_cell", { row: r + 1, col: c + 1 }));
        cell.dataset.r = r;
        cell.dataset.c = c;
        cell.addEventListener("input", () => blocksCellInput(el, root, cell));
        cell.addEventListener("keydown", (ev) => blocksCellKey(el, root, cell, ev));
        cell.addEventListener("paste", (ev) => blocksCellPaste(el, root, cell, ev));
        cell.addEventListener("focus", () => {
          root._at = [r, c];
          blocksTableTools(el, root, b);
        });
        tr.append(cell);
      }
      return tr;
    }),
  );
  root._focus = root._table.querySelector(".ui-block-cell");
  blocksTableTools(el, root, b);
}

/** Disables what the limits forbid and marks the header option. */
function blocksTableTools(el, root, b) {
  if (!root._tools) return;
  const p = el._node.p;
  const off = [
    b.rows.length >= p.max_rows,
    b.rows[0].length >= p.max_cols,
    b.rows.length < 2,
    b.rows[0].length < 2,
    false,
  ];
  root._tools.forEach((btn, k) => {
    btn.disabled = off[k];
  });
  root._tools[4].setAttribute("aria-pressed", String(b.header));
}

function blocksTableRefresh(el, root, b) {
  if (root._key !== blocksTableKey(b)) blocksTableDraw(el, root, b);
}

const blocksCellAt = (root, r, c) => root._table.querySelector(`[data-r="${r}"][data-c="${c}"]`);

function blocksTableAct(el, root, name) {
  const b = el._blocks[blocksFind(el, root.dataset.id)];
  const [r, c] = root._at;
  if (name === "row-add") b.rows.splice(r + 1, 0, Array(b.rows[0].length).fill(""));
  else if (name === "col-add") for (const row of b.rows) row.splice(c + 1, 0, "");
  else if (name === "row-del") b.rows.splice(r, 1);
  else if (name === "col-del") for (const row of b.rows) row.splice(c, 1);
  else b.header = !b.header;
  const to = { "row-add": [r + 1, c], "col-add": [r, c + 1] }[name] || [
    Math.min(r, b.rows.length - 1),
    Math.min(c, b.rows[0].length - 1),
  ];
  blocksTableDraw(el, root, b);
  blocksCellAt(root, ...to)?.focus();
  blocksCommit(el, true);
}

function blocksCellInput(el, root, cell) {
  const b = el._blocks[blocksFind(el, root.dataset.id)];
  const max = el._node.p.max_cell;
  let text = blocksPasteOneLine(cell.textContent);
  if (text.length > max) {
    text = blocksCut(text, max);
    cell.textContent = text;
    getSelection().selectAllChildren(cell);
    getSelection().collapseToEnd();
    blocksSay(el, UI.t("blocks.cell_limit", { max }));
  }
  b.rows[Number(cell.dataset.r)][Number(cell.dataset.c)] = text;
  root._key = blocksTableKey(b);
  blocksCommit(el);
}

/** Fills the table from `cell` on with `grid`, which adds the rows and columns it needs, up to the limits. */
function blocksCellFill(el, root, cell, grid, cut) {
  const p = el._node.p;
  const b = el._blocks[blocksFind(el, root.dataset.id)];
  const [r, c] = [Number(cell.dataset.r), Number(cell.dataset.c)];
  const wide = Math.max(...grid.map((row) => row.length));
  const rows = Math.min(p.max_rows, Math.max(b.rows.length, r + grid.length));
  const cols = Math.min(p.max_cols, Math.max(b.rows[0].length, c + wide));
  if (r + grid.length > rows || c + wide > cols) cut();
  b.rows = Array.from({ length: rows }, (_, i) =>
    Array.from({ length: cols }, (_, j) => grid[i - r]?.[j - c] ?? b.rows[i]?.[j] ?? ""),
  );
  blocksTableDraw(el, root, b);
  blocksCellAt(root, Math.min(r + grid.length, rows) - 1, Math.min(c + wide, cols) - 1).focus();
  blocksCommit(el, true);
}

/** A range of a spreadsheet fills the cells; any other text goes in this one, in one line. */
function blocksCellPaste(el, root, cell, ev) {
  ev.preventDefault();
  if (cell.contentEditable === "false") return;
  let short = false;
  const cut = () => {
    short = true;
  };
  const grid = blocksPasteGrid(el, ev.clipboardData, cut);
  if (grid && (grid.length > 1 || grid[0].length > 1)) {
    blocksCellFill(el, root, cell, grid, cut);
    if (short) blocksSay(el, UI.t("blocks.paste_short"));
    return;
  }
  const room = el._node.p.max_cell - cell.textContent.length + getSelection().toString().length;
  const text = blocksPasteOneLine(ev.clipboardData.getData("text/plain"));
  if (text.length > room) blocksSay(el, UI.t("blocks.cell_limit", { max: el._node.p.max_cell }));
  document.execCommand("insertText", false, blocksCut(text, room));
}

function blocksCellKey(el, root, cell, ev) {
  const b = el._blocks[blocksFind(el, root.dataset.id)];
  const [r, c] = [Number(cell.dataset.r), Number(cell.dataset.c)];
  const [rows, cols] = [b.rows.length, b.rows[0].length];
  const plain = !ev.ctrlKey && !ev.metaKey && !ev.altKey;
  const leaving = el._leave;
  if (ev.key !== "Tab" && ev.key !== "Shift") el._leave = false;
  if (!plain || ev.isComposing) return;
  let to = null; // [row, column]; a row outside the table goes to the next or previous block
  if (ev.key === "Escape") {
    el._leave = true;
    return blocksSay(el, UI.t("blocks.editor_paused"));
  }
  if (ev.key === "Tab" && leaving) {
    ev.preventDefault();
    el._leave = false;
    return blocksLeave(el, ev);
  }
  if (ev.key === "Tab") {
    const i = r * cols + c + (ev.shiftKey ? -1 : 1);
    to = [Math.floor(i / cols), ((i % cols) + cols) % cols];
  } else if (ev.key === "ArrowUp" || ev.key === "ArrowDown") to = [r + (ev.key === "ArrowUp" ? -1 : 1), c];
  else if (ev.key === "Enter") {
    ev.preventDefault();
    if (r === rows - 1 && rows >= el._node.p.max_rows)
      return blocksSay(el, UI.t("blocks.row_limit", { max: el._node.p.max_rows }));
    if (r === rows - 1) {
      root._at = [r, c];
      return blocksTableAct(el, root, "row-add");
    }
    return blocksCellAt(root, r + 1, c).focus();
  } else return;
  if (to[0] >= 0 && to[0] < rows) {
    ev.preventDefault();
    return blocksCellAt(root, ...to).focus();
  }
  const next = blocksNeighbor(el, b.id, to[0] < 0 ? -1 : 1);
  if (!next) return;
  ev.preventDefault();
  blocksStepTo(el, next.id, to[0] < 0, cell.getBoundingClientRect().left);
}

// used by blocks.js: Biome looks at one file at a time and would flag them as unused
UI.blocksTable = { blocksTableBuild, blocksTableRefresh };
