// PdfView: highlights drawn over the pages (and their clicks) and the user's text selection as `on_select`.
// Rectangles are `[x, y, width, height]` in points from the top left of the page: the zoom does not change them.

const PDF_SELECT_MS = 250; // the selection must rest this long before `on_select` fires
const PDF_SELECT_MAX = 10000; // same as `SELECTED_MAX` in components/pdf_view.py
const PDF_RECTS_MAX = 200; // same as `RECTS_MAX`
const PDF_SELECT_PAGES = 50; // same as `SELECTION_PAGES_MAX`
const PDF_NAME_MAX = 80; // characters of the page text in the name of a highlight
const PDF_LINE_SLACK = 2; // points: boxes this close on one line are joined into one
const PDF_TONES = { yellow: "--warning", green: "--success", blue: "--info", red: "--destructive" };
const pdfViews = new Set();

/** One strip of a highlight. The first strip of each highlight is the one Tab reaches: it is a button (Enter or Space is
 *  a click) with the page and the note in its name. The strips do not take the mouse, so the text under them selects. */
function pdfMarkEl(item, rect, first) {
  const mark = UI.h("div", "ui-pdf-mark");
  if (item.color.startsWith("#")) mark.style.setProperty("--pdf-mark", item.color);
  else mark.style.setProperty("--pdf-mark", `var(${PDF_TONES[item.color] || PDF_TONES.yellow})`);
  const [x, y, w, h] = rect;
  const unit = (n) => `calc(var(--total-scale-factor) * ${n}px)`;
  Object.assign(mark.style, { left: unit(x), top: unit(y), width: unit(w), height: unit(h) });
  if (first) {
    mark.tabIndex = 0;
    mark.setAttribute("role", "button");
    mark.dataset.id = item.id;
    mark.setAttribute("aria-label", pdfMarkName(item, item.note));
  } else mark.setAttribute("aria-hidden", "true");
  return mark;
}

const pdfMarkName = (item, text) =>
  text ? UI.t("pdf.highlight_text", { page: item.page, text }) : UI.t("pdf.highlight_page", { page: item.page });

/** The words of the page under a highlight (a highlight with no note is named by them, read when it gets the focus). */
function pdfMarkText(el, mark) {
  const item = (el._node.p.highlights || []).find((it) => it.id === mark.dataset.id);
  const box = mark.closest(".ui-pdf-page");
  if (!item || !box) return "";
  const at = box.getBoundingClientRect();
  const scale = el._pdf.scale;
  const inside = (b) => {
    const [x, y] = [(b.left + b.width / 2 - at.left) / scale, (b.top + b.height / 2 - at.top) / scale];
    return item.rects.some(([rx, ry, w, h]) => x >= rx && x <= rx + w && y >= ry && y <= ry + h);
  };
  const spans = [...box.querySelectorAll(".ui-pdf-text span")].filter((s) => inside(s.getBoundingClientRect()));
  return spans
    .map((s) => s.textContent)
    .join(" ")
    .slice(0, PDF_NAME_MAX);
}

/** Draws the highlights of a page (or of every drawn page). */
function pdfDraw(el, only) {
  for (const pg of only ? [only] : el._pdf.pages) {
    if (!pg.marks) continue;
    const items = (el._node.p.highlights || []).filter((item) => item.page === pg.n);
    pg.marks.replaceChildren(...items.flatMap((item) => item.rects.map((rect, i) => pdfMarkEl(item, rect, i === 0))));
  }
}

/** The highlight under a click or the pointer, the last drawn first. */
function pdfHit(el, ev) {
  const box = ev.target.closest?.(".ui-pdf-page");
  if (!box) return null;
  const at = box.getBoundingClientRect();
  const x = (ev.clientX - at.left) / el._pdf.scale;
  const y = (ev.clientY - at.top) / el._pdf.scale;
  const inside = ([rx, ry, w, h]) => x >= rx && x <= rx + w && y >= ry && y <= ry + h;
  const items = (el._node.p.highlights || []).filter((it) => it.page === Number(box.dataset.page));
  return { box, item: items.findLast((it) => it.rects.some(inside)) ?? null };
}

function pdfPointer(el) {
  const { scroll } = el._pdf;
  scroll.addEventListener("click", (ev) => {
    const hit = pdfHit(el, ev);
    if (hit?.item && getSelection().isCollapsed) UI.pdfView.emit(el, "highlight", hit.item.id);
  });
  scroll.addEventListener("keydown", (ev) => {
    const mark = ev.target.closest?.(".ui-pdf-mark[data-id]");
    if (!mark || (ev.key !== "Enter" && ev.key !== " ")) return;
    ev.preventDefault();
    ev.stopPropagation(); // the view's own keys (scroll, page) are not for a button
    UI.pdfView.emit(el, "highlight", mark.dataset.id);
  });
  scroll.addEventListener("focusin", (ev) => {
    const mark = ev.target.closest?.(".ui-pdf-mark[data-id]");
    if (!mark) return;
    const item = (el._node.p.highlights || []).find((it) => it.id === mark.dataset.id);
    if (item && !item.note) mark.setAttribute("aria-label", pdfMarkName(item, pdfMarkText(el, mark)));
  });
  scroll.addEventListener("mousemove", (ev) => {
    const hit = pdfHit(el, ev);
    if (hit) hit.box.title = hit.item?.note || "";
  });
}

// ---------------------------------------------------------------- the selection

/** Joins the boxes of one line that touch, so a highlight of a sentence is a few strips, not one per word. */
function pdfJoin(rects) {
  const out = [];
  for (const r of rects) {
    const last = out.at(-1);
    const sameLine = last && Math.abs(last[1] - r[1]) < PDF_LINE_SLACK && Math.abs(last[3] - r[3]) < PDF_LINE_SLACK;
    if (sameLine && r[0] <= last[0] + last[2] + PDF_LINE_SLACK) {
      last[2] = Math.max(last[0] + last[2], r[0] + r[2]) - last[0];
      last[3] = Math.max(last[3], r[3]);
    } else out.push([...r]);
  }
  return out;
}

/** The part of `range` inside `layer`, as rects in points. */
function pdfRangeRects(range, layer, scale) {
  const base = layer.getBoundingClientRect();
  const rects = [];
  const walker = document.createTreeWalker(layer, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!range.intersectsNode(node)) continue;
    const part = document.createRange();
    part.selectNodeContents(node);
    if (node === range.startContainer) part.setStart(node, range.startOffset);
    if (node === range.endContainer) part.setEnd(node, range.endOffset);
    const b = part.getBoundingClientRect();
    if (b.width > 0 && b.height > 0)
      rects.push([(b.left - base.left) / scale, (b.top - base.top) / scale, b.width / scale, b.height / scale]);
  }
  return pdfJoin(rects)
    .slice(0, PDF_RECTS_MAX)
    .map((r) => r.map((n) => Math.round(n * 100) / 100));
}

function pdfReport(el) {
  const sel = getSelection();
  const text = sel.toString().trim();
  if (!text || !sel.rangeCount || !(el.contains(sel.anchorNode) || el.contains(sel.focusNode))) return;
  const range = sel.getRangeAt(0);
  const layers = [...el.querySelectorAll(".ui-pdf-text")].filter((l) => range.intersectsNode(l));
  if (!layers.length) return;
  const pages = layers.slice(0, PDF_SELECT_PAGES).map((layer) => ({
    page: Number(layer.parentElement.dataset.page),
    rects: pdfRangeRects(range, layer, el._pdf.scale),
  }));
  UI.pdfView.emit(el, "select", { ...pages[0], text: text.slice(0, PDF_SELECT_MAX), pages });
}

function pdfSelectionChanged() {
  for (const el of pdfViews) {
    clearTimeout(el._pdf.selectTimer);
    el._pdf.selectTimer = setTimeout(() => (el._node.on || []).includes("select") && pdfReport(el), PDF_SELECT_MS);
  }
}

function pdfWatch(el) {
  if (!pdfViews.size) document.addEventListener("selectionchange", pdfSelectionChanged);
  pdfViews.add(el);
  pdfPointer(el);
}

function pdfUnwatch(el) {
  clearTimeout(el._pdf.selectTimer);
  pdfViews.delete(el);
  if (!pdfViews.size) document.removeEventListener("selectionchange", pdfSelectionChanged);
}

UI.pdfMarks = { draw: pdfDraw, watch: pdfWatch, unwatch: pdfUnwatch };
