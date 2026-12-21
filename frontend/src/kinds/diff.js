// Diff: Python computes the lines (ctx, del, add, fold) with the code already escaped and highlighted; here it is only drawn.

const DIFF_SIGN = { add: "+", del: "−", ctx: "" };

function diffNum(n, cls, add = null) {
  const td = UI.h("td", `ui-diff-num ${cls}`, n == null ? "" : String(n));
  if (add) td.append(add);
  return td;
}

function diffCode(row, cls) {
  const td = UI.h("td", `ui-diff-code ${cls}`);
  td.innerHTML = row.h; // escaped (and only <span>/<mark> from the lib) in Python, like Code
  return td;
}

/** A line in unified mode: old number, new number, sign and code, then its comments. The "+" is on the side it names. */
function unifiedRow(row, ctx) {
  if (row.k === "hunk") return [UI.diffReview.hunkRow(row, ctx)];
  const tr = UI.h("tr", `ui-diff-row ${row.k}`);
  const code = diffCode(row, row.k);
  code.dataset.sign = DIFF_SIGN[row.k];
  const side = row.k === "del" ? "old" : "new";
  const num = (n, of) => diffNum(n, row.k, of === side ? UI.diffReview.add(ctx, side, n) : null);
  tr.append(num(row.a, "old"), num(row.b, "new"), code);
  if (row.g != null) tr.dataset.hunk = row.g;
  return [tr, ...UI.diffReview.thread(row.t, [[3, null]], row.g)];
}

/** Side by side: each block of removals is paired, line by line, with the additions right after it. */
function splitRows(rows) {
  const out = [];
  for (let i = 0; i < rows.length; ) {
    const row = rows[i];
    if (row.k === "ctx" || row.k === "hunk") {
      out.push(row.k === "hunk" ? row : [row, row]);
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

function splitCell(row, side, ctx) {
  const kind = row ? (row.k === "ctx" ? "ctx" : row.k) : "empty";
  const n = row && (side === 0 ? row.a : row.b);
  const add = row && UI.diffReview.add(ctx, side === 0 ? "old" : "new", n);
  const cells = [diffNum(n, kind, add), diffCode(row ?? { h: "" }, kind)];
  if (row) cells[1].dataset.sign = DIFF_SIGN[row.k];
  return cells;
}

/** A pair of lines side by side, then the comments of each side under its half. */
function splitRow(pair, ctx) {
  if (!Array.isArray(pair)) return [UI.diffReview.hunkRow(pair, ctx)];
  const [left, right] = pair;
  const tr = UI.h("tr", "ui-diff-row");
  tr.append(...splitCell(left, 0, ctx), ...splitCell(right, 1, ctx));
  const hunk = (left ?? right).g;
  if (hunk != null) tr.dataset.hunk = hunk;
  const notes = [...(left?.t ?? []), ...(left === right ? [] : (right?.t ?? []))];
  return [
    tr,
    ...UI.diffReview.thread(
      notes,
      [
        [2, "old"],
        [2, "new"],
      ],
      hunk,
    ),
  ];
}

/** <tr> rows of a sequence (without folds): unified or side by side. */
function diffLines(rows, ctx) {
  return ctx.split
    ? splitRows(rows).flatMap((pair) => splitRow(pair, ctx))
    : rows.flatMap((row) => unifiedRow(row, ctx));
}

/** The fold "N equal lines": on click it turns into the lines themselves. */
function foldRow(row, ctx) {
  const tr = UI.h("tr", "ui-diff-fold");
  const td = UI.h("td");
  td.colSpan = ctx.split ? 4 : 3;
  const btn = UI.h("button", "ui-diff-fold-btn");
  btn.type = "button";
  btn.append(UI.icon(UI.ICONS.updown, 14), UI.h("span", "", UI.t("diff.equal_lines", { count: row.n })));
  btn.setAttribute("aria-expanded", "false");
  btn.addEventListener("click", () => {
    const lines = diffLines(row.rows, ctx);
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
  head.append(
    UI.h("span", "ui-diff-add", `+${UI.fmt.number(p.added)}`),
    UI.h("span", "ui-diff-del", `−${UI.fmt.number(p.removed)}`),
  );
  const btn = UI.glyph("button", "ui-diff-copy", "copy", 14);
  btn.type = "button";
  btn.setAttribute("aria-label", UI.t("diff.copy"));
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
    const ctx = { split: p.mode === "split", id: node.id, accept: p.accept, reject: p.reject, comment: p.comment };
    const el = UI.h("div", "ui-diff");
    if (p.wrap) el.classList.add("wrap");
    if (ctx.split) el.classList.add("split");
    const table = UI.h("table", "ui-diff-table");
    const body = UI.h("tbody");
    ctx.body = body;
    let run = []; // lines between folds: the removal/addition pairing of side by side needs to see them together
    for (const row of [...p.rows, null]) {
      if (row && row.k !== "fold") {
        run.push(row);
        continue;
      }
      body.append(...diffLines(run, ctx));
      run = [];
      if (row) body.append(foldRow(row, ctx));
    }
    for (const row of p.rows) {
      if (row.k === "hunk" && row.state)
        for (const tr of body.querySelectorAll(`[data-hunk="${row.g}"]`)) tr.hidden = true;
    }
    table.append(body);
    const scroll = UI.h("div", "ui-diff-scroll");
    scroll.append(table);
    el.append(diffHeader(p), scroll);
    return el;
  },
  update: () => false,
});
