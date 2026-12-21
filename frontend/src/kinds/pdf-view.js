// PdfView on pdf.js, loaded from libs/pdfjs only when one is on screen. The pages and layers are in pdf-view-pages.js,
// the toolbar and keys in pdf-view-bar.js, marks and selection in pdf-view-marks.js, search in pdf-view-find.js.
// PDFs are untrusted: no scripting, no eval, no annotation layer (so no links), text only through pdf.js' text layer.

const PDF_PAGE_MS = 150; // the page must rest this long before `on_page` fires
const PDF_ERRORS = {
  MissingPDFException: "The file was not found.",
  InvalidPDFException: "The file is not a valid PDF.",
  PasswordException: "The PDF is protected by a password.",
  ResponseException: "The server did not give the file.",
  UnexpectedResponseException: "The server did not give the file.",
};
const PDF_UNKNOWN_ERROR = "The PDF could not be opened.";
let pdfLoading = null; // the pdf.js module, imported once

/** The pdf.js module (an ES module: `import()` from the lib folder, which both transports serve). */
function pdfLib() {
  pdfLoading ??= UI.load("pdfjs")
    .then(() => import(new URL(`${UI.vendor.pdfjs}/pdf.min.mjs`, document.baseURI).href))
    .then((lib) => {
      lib.GlobalWorkerOptions.workerSrc = new URL(`${UI.vendor.pdfjs}/pdf.worker.min.mjs`, document.baseURI).href;
      return lib;
    });
  pdfLoading.catch(() => {
    pdfLoading = null; // retry next time
  });
  return pdfLoading;
}

function pdfEmit(el, name, data) {
  if (!(el._node.on || []).includes(name)) return;
  UI.emit(el._node.id, name, data);
}

function pdfFail(el, err) {
  if (el._dead) return;
  const box = UI.h("div", "ui-empty ui-pdf-error");
  box.setAttribute("role", "alert");
  const icon = UI.h("div", "ui-empty-icon");
  icon.append(UI.icon(el._node.p.icons.error, 40));
  box.append(icon, UI.h("h3", "ui-empty-title", PDF_ERRORS[err?.name] || PDF_UNKNOWN_ERROR));
  el._pdf.scroll.replaceChildren(box);
  el._pdf.failed = true;
}

async function pdfOpen(el) {
  const st = el._pdf;
  try {
    if (!el._node.p.src) throw Object.assign(new Error("no file"), { name: "MissingPDFException" });
    const lib = await pdfLib();
    if (el._dead) return;
    st.lib = lib;
    st.task = lib.getDocument({
      url: el._node.p.src,
      isEvalSupported: false, // no code made from the file's data
      enableScripting: false, // no JavaScript of the PDF
      disableAutoFetch: true, // only the ranges that are shown
      verbosity: lib.VerbosityLevel.ERRORS,
    });
    const doc = await st.task.promise;
    if (el._dead) return void doc.destroy();
    st.doc = doc;
    await UI.pdfPages.build(el);
  } catch (err) {
    pdfFail(el, err);
  }
}

/** Drops the document and its pages, so `pdfOpen` can start again (the `src` changed). */
function pdfClose(el) {
  const st = el._pdf;
  UI.pdfPages.clear(el);
  st.task?.destroy();
  Object.assign(st, { task: null, doc: null, pages: [], failed: false });
  st.scroll.replaceChildren();
}

/** Page `n` is now the one in view: the box shows it and Python hears of it after a pause. */
function pdfCurrent(el, n) {
  const st = el._pdf;
  if (n === st.current) return;
  st.current = n;
  UI.pdfBar.show(el);
  clearTimeout(st.pageTimer);
  st.pageTimer = setTimeout(() => {
    if (st.reported === st.current) return; // Python already has it (it set `page` itself, or it is the start)
    st.reported = st.current;
    pdfEmit(el, "page", st.current);
  }, PDF_PAGE_MS);
}

function pdfReceive(el, name, data) {
  const st = el._pdf;
  if (!st.doc) {
    st.early.push([name, data]); // still loading
    return;
  }
  if (name === "goto") UI.pdfPages.goto(el, data.page, data.rect);
  else if (name === "find") UI.pdfFind.next(el, data.text);
}

UI.pdfView = { emit: pdfEmit, current: pdfCurrent, receive: pdfReceive };

UI.kind("pdf-view", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-pdf-view");
    el.setAttribute("role", "region");
    el.setAttribute("aria-label", p.label);
    el.style.height = p.height || "";
    const scroll = UI.h("div", "ui-pdf-scroll");
    scroll.tabIndex = 0;
    scroll.setAttribute("aria-label", p.label);
    el._pdf = { scroll, pages: [], live: new Set(), early: [], zoom: p.zoom, current: 0, scale: 1, reported: p.page };
    scroll.addEventListener("scroll", () => UI.pdfPages.scroll(el));
    el.append(UI.pdfBar.build(el, node), scroll);
    UI.pdfBar.keys(el);
    UI.pdfMarks.watch(el);
    return el;
  },
  mounted: pdfOpen, // the node is known to the element only now
  receive: pdfReceive,
  update(el, prop, value) {
    const st = el._pdf;
    if (prop === "height") el.style.height = value || "";
    else if (prop === "toolbar") UI.pdfBar.show(el);
    else if (prop === "label") el.setAttribute("aria-label", value);
    else if (prop === "src") {
      pdfClose(el);
      pdfOpen(el);
    } else if (prop === "page") {
      st.reported = value;
      if (st.doc && value !== st.current) UI.pdfPages.goto(el, value);
    } else if (prop === "zoom") UI.pdfPages.zoom(el, value, false);
    else if (prop === "highlights") UI.pdfMarks.draw(el);
    else return false;
    return true;
  },
  removed(el) {
    el._dead = true;
    clearTimeout(el._pdf.pageTimer);
    UI.pdfMarks.unwatch(el);
    pdfClose(el);
  },
});
