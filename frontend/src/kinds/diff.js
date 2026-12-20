// Diff: Python computes the lines (ctx, del, add, fold) with the code already escaped and highlighted; here it is only drawn.

const DIFF_SIGN = { add: "+", del: "−", ctx: "" };

function diffNum(n, cls) {
  return UI.h("td", `ui-diff-num ${cls}`, n == null ? "" : String(n));
}

function diffCode(row, cls) {
  const td = UI.h("td", `ui-diff-code ${cls}`);
  td.innerHTML = row.h; // escaped (and only <span>/<mark> from the lib) in Python, like Code
  return td;
}

/** A line in unified mode: old number, new number, sign and code. */
function unifiedRow(row) {
  const tr = UI.h("tr", `ui-diff-row ${row.k}`);
  const code = diffCode(row, row.k);
  code.dataset.sign = DIFF_SIGN[row.k];
  tr.append(diffNum(row.a, row.k), diffNum(row.b, row.k), code);
  return tr;
}

/** Side by side: each block of removals is paired, line by line, with the additions right after it. */
function splitRows(rows) {
  const out = [];
  for (let i = 0; i < rows.length; ) {
    const row = rows[i];
    if (row.k === "ctx") {
      out.push([row, row]);
      i++;
      continue;
    }
    const dels = [];
    const adds = [];
    for (; rows[i]?.k === "del"; i++) dels.push(rows[i]);
    for (; rows[i]?.k === "add"; i++) adds.push(rows[i]);
    for (let n = 0; n < Math.max(dels.length, adds.length); n++) out.push([dels[n], adds[n]]);
  }
  return out;
}

function splitCell(row, side) {
  const kind = row ? (row.k === "ctx" ? "ctx" : row.k) : "empty";
  const cells = [diffNum(row && (side === 0 ? row.a : row.b), kind), diffCode(row ?? { h: "" }, kind)];
  if (row) cells[1].dataset.sign = DIFF_SIGN[row.k];
  return cells;
}

function splitRow([left, right]) {
  const tr = UI.h("tr", "ui-diff-row");
  tr.append(...splitCell(left, 0), ...splitCell(right, 1));
  return tr;
}

/** <tr> rows of a sequence (without folds): unified or side by side. */
function diffLines(rows, split) {
  return split ? splitRows(rows).map(splitRow) : rows.map(unifiedRow);
}

/** The fold "N equal lines": on click it turns into the lines themselves. */
function foldRow(row, split) {
  const tr = UI.h("tr", "ui-diff-fold");
  const td = UI.h("td");
  td.colSpan = split ? 4 : 3;
  const btn = UI.h("button", "ui-diff-fold-btn");
  btn.type = "button";
  btn.append(UI.icon(UI.ICONS.updown, 14), UI.h("span", "", `${row.n} ${row.n === 1 ? "equal line" : "equal lines"}`));
  btn.setAttribute("aria-expanded", "false");
  btn.addEventListener("click", () => {
    const lines = diffLines(row.rows, split);
    tr.replaceWith(...lines);
    lines[0]?.setAttribute("tabindex", "-1");
    lines[0]?.focus(); // the button goes away: focus moves to the first revealed line
  });
  td.append(btn);
  tr.append(td);
  return tr;
}

function diffHeader(p) {
  const head = UI.h("div", "ui-diff-head");
  head.append(UI.h("span", "ui-diff-name", p.filename ?? ""));
  if (p.note) head.append(UI.h("span", "ui-diff-note", p.note)); // equal lines, but the line ending changed
  head.append(UI.h("span", "ui-diff-add", `+${p.added}`), UI.h("span", "ui-diff-del", `−${p.removed}`));
  const btn = UI.glyph("button", "ui-diff-copy", "copy", 14);
  btn.type = "button";
  btn.setAttribute("aria-label", "Copy the new text");
  btn.addEventListener("click", () => {
    navigator.clipboard?.writeText(p.copy);
    btn.replaceChildren(UI.icon(UI.ICONS.check, 14));
    setTimeout(() => btn.replaceChildren(UI.icon(UI.ICONS.copy, 14)), 1500);
  });
  head.append(btn);
  return head;
}

UI.kind("diff", {
  leaf: true,
  create(node) {
    const p = node.p;
    const split = p.mode === "split";
    const el = UI.h("div", "ui-diff");
    if (p.wrap) el.classList.add("wrap");
    if (split) el.classList.add("split");
    const table = UI.h("table", "ui-diff-table");
    const body = UI.h("tbody");
    let run = []; // lines between folds: the removal/addition pairing of side by side needs to see them together
    for (const row of [...p.rows, null]) {
      if (row && row.k !== "fold") {
        run.push(row);
        continue;
      }
      body.append(...diffLines(run, split));
      run = [];
      if (row) body.append(foldRow(row, split));
    }
    table.append(body);
    const scroll = UI.h("div", "ui-diff-scroll");
    scroll.append(table);
    el.append(diffHeader(p), scroll);
    return el;
  },
  update: () => false,
});
