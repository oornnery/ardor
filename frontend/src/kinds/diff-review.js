// Diff review: the hunk header (Accept and Reject), the "+" button of a line and the comment threads. Python decides
// what exists (hunks, comments) and checks every event; here it is only drawn. Used by diff.js through `UI.diffReview`.

const DIFF_PLUS = '<path d="M5 12h14"/><path d="M12 5v14"/>';
const DIFF_BADGE = { accepted: "diff.accepted", rejected: "diff.rejected" };
const DIFF_DECISION = {
  accept: { label: "diff.accept", hunk: "diff.accept_hunk" },
  reject: { label: "diff.reject", hunk: "diff.reject_hunk" },
};
const DIFF_COMMENT = { old: "diff.comment_old", new: "diff.comment_new" };

/** The decision button of a hunk header: an icon with a name for assistive technology. */
function diffDecide(ctx, row, name, icon) {
  const btn = UI.glyph("button", `ui-diff-decide ${name}`, icon, 14);
  btn.type = "button";
  btn.title = UI.t(DIFF_DECISION[name].label);
  btn.setAttribute("aria-label", UI.t(DIFF_DECISION[name].hunk, { n: row.g + 1 }));
  btn.setAttribute("aria-pressed", String(row.state === `${name}ed`));
  btn.addEventListener("click", () => UI.emit(ctx.id, name, row.g));
  return btn;
}

/** Shows or hides the lines of a decided hunk (they start hidden). */
function diffFold(ctx, row, bar) {
  const toggle = UI.glyph("button", "ui-diff-hunk-toggle", "right", 14);
  toggle.type = "button";
  toggle.setAttribute("aria-label", UI.t("diff.show_hunk", { n: row.g + 1 }));
  toggle.setAttribute("aria-expanded", "false");
  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(open));
    toggle.classList.toggle("open", open);
    for (const tr of ctx.body.querySelectorAll(`[data-hunk="${row.g}"]`)) tr.hidden = !open;
  });
  bar.append(toggle);
}

/** The hunk header row: `@@ -a,b +c,d @@`, the decision badge and the buttons Python asked for. */
function diffHunkRow(row, ctx) {
  const tr = UI.h("tr", "ui-diff-hunk");
  const td = UI.h("td");
  td.colSpan = ctx.split ? 4 : 3;
  const bar = UI.h("div", "ui-diff-hunk-bar");
  if (row.state) diffFold(ctx, row, bar);
  bar.append(UI.h("span", "ui-diff-hunk-head", row.head));
  if (row.state) bar.append(UI.h("span", `ui-diff-badge ${row.state}`, UI.t(DIFF_BADGE[row.state])));
  const buttons = UI.h("span", "ui-diff-hunk-actions");
  if (ctx.accept) buttons.append(diffDecide(ctx, row, "accept", "check"));
  if (ctx.reject) buttons.append(diffDecide(ctx, row, "reject", "x"));
  bar.append(buttons);
  td.append(bar);
  tr.append(td);
  return tr;
}

/** The "+" of a line, shown on hover and on focus; `null` when the app has no `on_comment`. */
function diffAdd(ctx, side, line) {
  if (!ctx.comment || line == null) return null;
  const btn = UI.h("button", "ui-diff-add-comment");
  btn.type = "button";
  btn.setAttribute("aria-label", UI.t(DIFF_COMMENT[side], { line }));
  btn.append(UI.icon(DIFF_PLUS, 12));
  btn.addEventListener("click", () => UI.emit(ctx.id, "comment", [side, line]));
  return btn;
}

function diffComment(item) {
  const box = UI.h("div", "ui-diff-comment");
  const head = UI.h("div", "ui-diff-comment-head");
  if (item.author) head.append(UI.h("span", "ui-diff-comment-author", item.author));
  if (item.time) head.append(UI.h("span", "ui-diff-comment-time", item.time));
  const body = UI.h("div", "ui-diff-comment-body");
  if (item.html)
    body.innerHTML = item.html; // the lib's sanitised Markdown
  else body.textContent = item.text;
  box.append(head, body);
  return box;
}

/** The row under a line with its comments. `cells`: [colspan, side or null] per cell (null takes every side). */
function diffThread(items, cells, hunk) {
  if (!items?.length) return [];
  const tr = UI.h("tr", "ui-diff-thread");
  for (const [span, side] of cells) {
    const td = UI.h("td");
    td.colSpan = span;
    td.append(...items.filter((c) => !side || c.side === side).map(diffComment));
    tr.append(td);
  }
  if (hunk != null) tr.dataset.hunk = hunk;
  return [tr];
}

UI.diffReview = { hunkRow: diffHunkRow, add: diffAdd, thread: diffThread };
