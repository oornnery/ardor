// PdfView: highlights drawn over the pages (and their clicks) and the user's text selection as `on_select`.
// Rectangles are `[x, y, width, height]` in points from the top left of the page: the zoom does not change them.

const PDF_SELECT_MS = 250; // the selection must rest this long before `on_select` fires
const PDF_SELECT_MAX = 10000; // same as `SELECTED_MAX` in components/pdf_view.py
const PDF_RECTS_MAX = 200; // same as `RECTS_MAX`
const PDF_LINE_SLACK = 2; // points: boxes this close on one line are joined into one
const PDF_TONES = { yellow: "--warning", green: "--success", blue: "--info", red: "--destructive" };
const pdfViews = new Set();

function pdfMarkEl(item, rect) {
  const mark = UI.h("div", "ui-pdf-mark");
  if (item.color.startsWith("#")) mark.style.setProperty("--pdf-mark", item.color);
  else mark.style.setProperty("--pdf-mark", `var(${PDF_TONES[item.color] || PDF_TONES.yellow})`);
  const [x, y, w, h] = rect;
  const unit = (n) => `calc(var(--total-scale-factor) * ${n}px)`;
  Object.assign(mark.style, { left: unit(x), top: unit(y), width: unit(w), height: unit(h) });
  return mark;
}

/** Draws the highlights of a page (or of every drawn page). */
function pdfDraw(el, only) {
  for (const pg of only ? [only] : el._pdf.pages) {
    if (!pg.marks) continue;
    const items = (el._node.p.highlights || []).filter((item) => item.page === pg.n);
    pg.marks.replaceChildren(...items.flatMap((item) => item.rects.map((rect) => pdfMarkEl(item, rect))));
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
  const layer = [...el.querySelectorAll(".ui-pdf-text")].find((l) => range.intersectsNode(l));
  if (!layer) return;
  const page = Number(layer.parentElement.dataset.page);
  const rects = pdfRangeRects(range, layer, el._pdf.scale);
  UI.pdfView.emit(el, "select", { page, text: text.slice(0, PDF_SELECT_MAX), rects });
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
