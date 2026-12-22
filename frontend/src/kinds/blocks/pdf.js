// BlockEditor, the pdf block: the card has an Open button that shows the file in a `PdfView` right below it. The viewer is
// made only when opened (pdf.js loads then), so a document with several PDFs loads none until asked. It is the
// `pdf-view` kind built from a node of its own: no events go to Python (`on` is empty).

const BLOCKS_PDF_HEIGHT = "28rem";
let blocksPdfNextId = -1; // below zero: never the id of a node Python made

/** The address a viewer or player loads: the media URL Python made for a local file, or the address as it is. */
const blocksMediaSrc = (el, b) => el._node.p.media?.[b.id] || b.src;

/** Takes the viewer of a pdf block away (when it closes, the file changes or the block goes). */
function blocksPdfDispose(root) {
  const view = root._pdfView;
  if (!view) return;
  view._spec.removed(view);
  UI.els.delete(Number(view.dataset.id));
  view.remove();
  root._pdfView = null;
}

function blocksPdfSync(el, root, b, btn) {
  const open = !!root._pdfOpen;
  btn.textContent = UI.t(open ? "common.close" : "common.open");
  btn.setAttribute("aria-expanded", String(open));
  blocksPdfDispose(root);
  if (!open) return;
  const label = b.name || blocksBaseName(b.src);
  const p = {
    src: blocksMediaSrc(el, b),
    page: 1,
    zoom: "width",
    toolbar: true,
    height: BLOCKS_PDF_HEIGHT,
    label,
    icons: el._node.p.pdf_icons,
  };
  root._pdfView = UI.build({ id: blocksPdfNextId--, t: "pdf-view", p, on: [] });
  root._pdfBox.append(root._pdfView);
}

/** The Open button and the box the viewer goes in, for the card of a pdf block. */
function blocksPdfPanel(el, root, b) {
  const wrap = UI.h("div", "ui-block-pdf");
  const btn = UI.h("button", "ui-button outline sm ui-block-pdf-toggle");
  btn.type = "button";
  const box = UI.h("div", "ui-block-pdf-box");
  root._pdfBox = box;
  btn.addEventListener("click", () => blocksPdfToggle(el, root, btn));
  wrap.append(btn, box);
  blocksPdfSync(el, root, b, btn);
  return wrap;
}

function blocksPdfToggle(el, root, btn) {
  root._pdfOpen = !root._pdfOpen;
  blocksPdfSync(el, root, el._blocks[blocksFind(el, root.dataset.id)], btn);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksPdf = { blocksMediaSrc, blocksPdfDispose, blocksPdfPanel };
