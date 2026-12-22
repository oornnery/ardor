// PdfView: `pdf_find`. Each call goes to the next match (case does not matter), over the whole document, and marks it.
// The match is looked for in the text pdf.js reads from the page, the mark is drawn on the text layer's text.
// shortcut: case is folded with `toLowerCase`; the few letters whose lowercase has another length may shift the mark.

const PDF_FIND_NAME = "ardor-pdf-find"; // the CSS highlight: `::highlight(ardor-pdf-find)` in pdf-view.css
const PDF_FIND_WAIT = 60; // frames to wait for the page to be drawn

/** The text of a page the way the text layer holds it: the strings of the items, one after the other. */
async function pdfPageText(st, n) {
  const page = await st.doc.getPage(n);
  const { items } = await page.getTextContent();
  page.cleanup();
  return items.map((item) => item.str ?? "").join("");
}

/** Where the `k`-th match (from 0) of `needle` starts in `text`, or -1. */
function pdfNth(text, needle, k) {
  let at = -1;
  for (let i = 0; i <= k; i++) {
    at = text.indexOf(needle, at + 1);
    if (at < 0) return -1;
  }
  return at;
}

/** The range of `length` characters from `start` in the text nodes of the page's text layer. */
function pdfFindRange(layer, start, length) {
  const range = document.createRange();
  const walker = document.createTreeWalker(layer, NodeFilter.SHOW_TEXT);
  let seen = 0;
  let began = false;
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const end = seen + node.length;
    if (!began && start < end) {
      range.setStart(node, start - seen);
      began = true;
    }
    if (began && start + length <= end) {
      range.setEnd(node, start + length - seen);
      return range;
    }
    seen = end;
  }
  return null;
}

/** The range of the match once the page has its text layer (a zoom or resize may draw the page again meanwhile). */
async function pdfDrawn(pg, start, length) {
  for (let i = 0; i < PDF_FIND_WAIT; i++) {
    await pg.ready;
    const layer = pg.box.querySelector(".ui-pdf-text");
    const range = layer?.firstChild && pdfFindRange(layer, start, length);
    if (range) return { layer, range };
    await new Promise(requestAnimationFrame);
  }
  return null;
}

async function pdfShowMatch(el, n, start, length) {
  const st = el._pdf;
  UI.pdfPages.goto(el, n);
  const drawn = await pdfDrawn(st.pages[n - 1], start, length);
  if (!drawn || el._dead) return;
  const { layer, range } = drawn;
  if (window.Highlight && CSS.highlights) CSS.highlights.set(PDF_FIND_NAME, new Highlight(range));
  const box = layer.getBoundingClientRect();
  const at = range.getBoundingClientRect();
  UI.pdfPages.goto(el, n, [(at.left - box.left) / st.scale, (at.top - box.top) / st.scale, 0, 0]);
}

/** Goes to the next match of `text`, from the last one found; at the end, back to the first. */
async function pdfFindNext(el, text) {
  const st = el._pdf;
  const needle = text.toLowerCase();
  const last = st.find?.needle === needle ? st.find : null;
  const count = st.pages.length;
  for (let i = 0; i <= count; i++) {
    const n = (((last ? last.n : 1) - 1 + i) % count) + 1;
    const k = i === 0 && last ? last.k + 1 : 0;
    const at = pdfNth((await pdfPageText(st, n)).toLowerCase(), needle, k);
    if (el._dead || !st.doc) return;
    if (at >= 0) {
      st.find = { needle, n, k };
      await pdfShowMatch(el, n, at, needle.length);
      return;
    }
  }
  CSS.highlights?.delete(PDF_FIND_NAME);
  st.find = null;
}

UI.pdfFind = { next: pdfFindNext };
