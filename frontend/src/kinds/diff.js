// Diff: o Python calcula as linhas (ctx, del, add, fold) com o código já escapado e destacado; aqui só se desenha.

const DIFF_SIGN = { add: "+", del: "−", ctx: "" };

function diffNum(n, cls) {
  return UI.h("td", `ui-diff-num ${cls}`, n == null ? "" : String(n));
}

function diffCode(row, cls) {
  const td = UI.h("td", `ui-diff-code ${cls}`);
  td.innerHTML = row.h; // escapado (e só <span>/<mark> da lib) no Python, como o Code
  return td;
}

/** Uma linha do modo unificado: número antigo, número novo, sinal e código. */
function unifiedRow(row) {
  const tr = UI.h("tr", `ui-diff-row ${row.k}`);
  const code = diffCode(row, row.k);
  code.dataset.sign = DIFF_SIGN[row.k];
  tr.append(diffNum(row.a, row.k), diffNum(row.b, row.k), code);
  return tr;
}

/** Lado a lado: cada bloco de remoções é pareado, linha a linha, com as adições que vêm logo depois. */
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

/** Linhas <tr> de uma sequência (sem dobras): unificado ou lado a lado. */
function diffLines(rows, split) {
  return split ? splitRows(rows).map(splitRow) : rows.map(unifiedRow);
}

/** A dobra "N linhas iguais": ao clicar vira as próprias linhas. */
function foldRow(row, split) {
  const tr = UI.h("tr", "ui-diff-fold");
  const td = UI.h("td");
  td.colSpan = split ? 4 : 3;
  const btn = UI.h("button", "ui-diff-fold-btn");
  btn.type = "button";
  btn.append(
    UI.icon(UI.ICONS.updown, 14),
    UI.h("span", "", `${row.n} ${row.n === 1 ? "linha igual" : "linhas iguais"}`),
  );
  btn.setAttribute("aria-expanded", "false");
  btn.addEventListener("click", () => {
    const lines = diffLines(row.rows, split);
    tr.replaceWith(...lines);
    lines[0]?.setAttribute("tabindex", "-1");
    lines[0]?.focus(); // o botão some: o foco vai para a primeira linha revelada
  });
  td.append(btn);
  tr.append(td);
  return tr;
}

function diffHeader(p) {
  const head = UI.h("div", "ui-diff-head");
  head.append(UI.h("span", "ui-diff-name", p.filename ?? ""));
  if (p.note) head.append(UI.h("span", "ui-diff-note", p.note)); // linhas iguais, mas o fim de linha mudou
  head.append(UI.h("span", "ui-diff-add", `+${p.added}`), UI.h("span", "ui-diff-del", `−${p.removed}`));
  const btn = UI.glyph("button", "ui-diff-copy", "copy", 14);
  btn.type = "button";
  btn.setAttribute("aria-label", "Copiar o texto novo");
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
    let run = []; // linhas seguidas entre dobras: o par remoção/adição do lado a lado precisa vê-las juntas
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
