// PdfView: the page boxes, the zoom, the scroll and the drawing of the pages that are near the screen.
// A page is drawn (canvas + text layer + marks) when it comes within `PDF_MARGIN` of the viewport and released when it
// leaves, so a long document keeps only a few canvases in memory.

const PDF_PAD = 12; // px around and between the pages
const PDF_UNITS = 96 / 72; // CSS px per point at zoom 1 (100%)
const PDF_MARGIN = "100% 0px"; // pages within one screen height of the viewport stay drawn
const PDF_MAX_PIXELS = 16_000_000; // the most a canvas may hold; a bigger page is drawn at a lower resolution
const PDF_SIZE_BATCH = 25; // page sizes read at a time in the background
const PDF_SIZES_MAX = 500; // pages whose size is read ahead; past this every page is taken to be like the first until drawn
const PDF_ZOOM_LOW = 0.25; // same limits as `ZOOM_RANGE` in components/pdf_view.py
const PDF_ZOOM_HIGH = 5;
const PDF_SAME_SIZE = 0.5; // points of difference that count as another page size

const pdfClamp = (n, low, high) => Math.min(Math.max(n, low), high);

function pdfScale(st) {
  const ref = st.pages[(st.current || 1) - 1];
  const wide = (st.scroll.clientWidth - 2 * PDF_PAD) / ref.w;
  const high = (st.scroll.clientHeight - 2 * PDF_PAD) / ref.h;
  const want = typeof st.zoom === "number" ? st.zoom * PDF_UNITS : st.zoom === "page" ? Math.min(wide, high) : wide;
  return pdfClamp(want, PDF_ZOOM_LOW * PDF_UNITS, PDF_ZOOM_HIGH * PDF_UNITS);
}

/** Sizes every box for the current zoom and keeps the page in view where it was. */
function pdfLayout(el) {
  const st = el._pdf;
  if (!st.pages.length || !st.scroll.clientWidth) return;
  const here = st.pages[(st.current || 1) - 1];
  const inside = st.tops ? (st.scroll.scrollTop - st.tops[here.n - 1]) / (here.h * st.scale) : 0;
  st.scale = pdfScale(st);
  st.scroll.style.setProperty("--total-scale-factor", st.scale);
  let top = PDF_PAD;
  st.tops = st.pages.map((pg) => {
    pg.box.style.width = `${pg.w * st.scale}px`;
    pg.box.style.height = `${pg.h * st.scale}px`;
    const at = top;
    top += pg.h * st.scale + PDF_PAD;
    return at;
  });
  if (st.current) st.scroll.scrollTop = st.tops[here.n - 1] + inside * here.h * st.scale;
  for (const n of st.live) pdfRender(el, n);
  UI.pdfBar.show(el);
}

/** The page at `y` px from the top of the scrolled content. */
function pdfPageAt(st, y) {
  let low = 0;
  let high = st.tops.length - 1;
  while (low < high) {
    const mid = (low + high + 1) >> 1;
    if (st.tops[mid] <= y) low = mid;
    else high = mid - 1;
  }
  return low + 1;
}

/** The page that fills most of the viewport. */
function pdfScrolled(el) {
  const st = el._pdf;
  st.frame = 0;
  if (!st.tops) return;
  const top = st.scroll.scrollTop;
  const bottom = top + st.scroll.clientHeight;
  let best = 0;
  let most = -Infinity;
  for (let n = pdfPageAt(st, top); n <= st.pages.length && st.tops[n - 1] < bottom; n++) {
    const pg = st.pages[n - 1];
    const seen = Math.min(bottom, st.tops[n - 1] + pg.h * st.scale) - Math.max(top, st.tops[n - 1]);
    if (seen > most) [best, most] = [n, seen];
  }
  if (best) UI.pdfView.current(el, best);
}

function pdfGoto(el, n, rect) {
  const st = el._pdf;
  if (!st.tops) return;
  const at = pdfClamp(Math.round(n), 1, st.pages.length);
  const y = rect ? st.tops[at - 1] + rect[1] * st.scale - st.scroll.clientHeight / 3 : st.tops[at - 1] - PDF_PAD;
  st.scroll.scrollTop = Math.max(y, 0);
  UI.pdfView.current(el, pdfPageAt(st, st.scroll.scrollTop + (rect ? st.scroll.clientHeight / 3 : PDF_PAD)));
}

/** The zoom the user chose (`"width"`, `"page"` or a number) or Python sent. */
function pdfZoom(el, zoom, byUser) {
  const st = el._pdf;
  if (zoom === st.zoom && !byUser) return;
  st.zoom = zoom;
  pdfLayout(el);
  if (byUser) UI.pdfView.emit(el, "zoom", typeof zoom === "number" ? Math.round(zoom * 100) / 100 : zoom);
}

// ---------------------------------------------------------------- drawing one page

function pdfRelease(pg) {
  pg.gen++;
  pg.task?.cancel();
  pg.text?.cancel();
  pg.task = pg.text = pg.ready = null;
  for (const canvas of pg.box.querySelectorAll("canvas")) canvas.width = canvas.height = 0; // frees the bitmap now
  pg.box.replaceChildren();
  pg.proxy?.cleanup();
  pg.proxy = null;
}

/** The real size of a page, when it is not the one the layout assumed. */
function pdfResize(pg, view) {
  if (Math.abs(view.width - pg.w) < PDF_SAME_SIZE && Math.abs(view.height - pg.h) < PDF_SAME_SIZE) return false;
  [pg.w, pg.h] = [view.width, view.height];
  return true;
}

async function pdfPaint(el, pg, gen) {
  const st = el._pdf;
  const page = await st.doc.getPage(pg.n);
  if (gen !== pg.gen) return;
  pg.proxy = page;
  if (pdfResize(pg, page.getViewport({ scale: 1 }))) return void pdfLayout(el); // draws again at the new size
  const viewport = page.getViewport({ scale: st.scale });
  const canvas = UI.h("canvas", "ui-pdf-canvas");
  const dpr = Math.min(window.devicePixelRatio || 1, Math.sqrt(PDF_MAX_PIXELS / (viewport.width * viewport.height)));
  canvas.width = Math.floor(viewport.width * dpr);
  canvas.height = Math.floor(viewport.height * dpr);
  const marks = UI.h("div", "ui-pdf-marks");
  const layer = UI.h("div", "ui-pdf-text");
  pg.box.replaceChildren(canvas, marks, layer);
  pg.marks = marks;
  UI.pdfMarks.draw(el, pg);
  pg.task = page.render({ canvas, viewport, transform: dpr === 1 ? null : [dpr, 0, 0, dpr, 0, 0] });
  await pg.task.promise;
  if (gen !== pg.gen) return;
  pg.text = new st.lib.TextLayer({ textContentSource: page.streamTextContent(), container: layer, viewport });
  await pg.text.render();
}

function pdfRender(el, n) {
  const pg = el._pdf.pages[n - 1];
  pdfRelease(pg);
  const gen = pg.gen;
  pg.ready = pdfPaint(el, pg, gen).catch((err) => {
    if (err?.name !== "RenderingCancelledException" && gen === pg.gen) console.error("ardor: PdfView:", err);
  });
}

function pdfVisible(el, entries) {
  const st = el._pdf;
  for (const entry of entries) {
    const n = Number(entry.target.dataset.page);
    if (entry.isIntersecting) {
      st.live.add(n);
      pdfRender(el, n);
    } else {
      st.live.delete(n);
      pdfRelease(st.pages[n - 1]);
    }
  }
}

// ---------------------------------------------------------------- the whole document

/** Reads the size of the other pages in the background, so the scroll positions are right before they are drawn.
 *  Documents of more pages skip it: a page of another size is found when it is drawn. */
async function pdfSizes(el, from) {
  const st = el._pdf;
  for (let n = from; n <= st.pages.length && !el._dead; n += PDF_SIZE_BATCH) {
    const batch = st.pages.slice(n - 1, n - 1 + PDF_SIZE_BATCH);
    const views = await Promise.all(
      batch.map((pg) =>
        st.doc.getPage(pg.n).then((page) => {
          const view = page.getViewport({ scale: 1 });
          page.cleanup();
          return view;
        }),
      ),
    );
    if (el._dead || !st.doc) return;
    const changed = batch.map((pg, i) => pdfResize(pg, views[i]));
    if (changed.includes(true)) pdfLayout(el);
    await new Promise(requestAnimationFrame);
  }
}

async function pdfBuild(el) {
  const st = el._pdf;
  const size = (await st.doc.getPage(1)).getViewport({ scale: 1 });
  st.pages = Array.from({ length: st.doc.numPages }, (_, i) => {
    const box = UI.h("div", "ui-pdf-page");
    box.dataset.page = i + 1;
    box.setAttribute("role", "group");
    box.setAttribute("aria-label", UI.t("pdf.page_n", { n: i + 1 }));
    return { n: i + 1, box, w: size.width, h: size.height, gen: 0 };
  });
  st.scroll.replaceChildren(UI.h("div", "ui-pdf-pages"));
  st.scroll.firstChild.append(...st.pages.map((pg) => pg.box));
  st.io = new IntersectionObserver((entries) => pdfVisible(el, entries), { root: st.scroll, rootMargin: PDF_MARGIN });
  st.ro = new ResizeObserver(() => st.doc && typeof st.zoom === "string" && requestAnimationFrame(() => pdfLayout(el)));
  st.ro.observe(st.scroll);
  pdfLayout(el);
  pdfGoto(el, el._node.p.page);
  for (const pg of st.pages) st.io.observe(pg.box);
  for (const [name, data] of st.early.splice(0)) UI.pdfView.receive(el, name, data);
  if (st.pages.length <= PDF_SIZES_MAX) pdfSizes(el, 2); // shortcut: the pass costs memory in the worker, ~0.1 MB a page
}

function pdfClear(el) {
  const st = el._pdf;
  st.io?.disconnect();
  st.ro?.disconnect();
  cancelAnimationFrame(st.frame);
  for (const pg of st.pages) pdfRelease(pg);
  st.doc?.destroy();
  Object.assign(st, { io: null, ro: null, tops: null, frame: 0, current: 0 });
  st.live.clear();
}

/** A scroll of the area: the page in view is worked out once per frame. */
function pdfOnScroll(el) {
  const st = el._pdf;
  st.frame ||= requestAnimationFrame(() => pdfScrolled(el));
}

UI.pdfPages = {
  scroll: pdfOnScroll,
  build: pdfBuild,
  clear: pdfClear,
  goto: pdfGoto,
  zoom: pdfZoom,
  layout: pdfLayout,
};
