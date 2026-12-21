// PdfView: the toolbar (page box, previous and next, zoom, fit) and the keys of the scroll area.
// PgUp, PgDn, Home, End and the arrows are the scroll area's own: it is focusable.

const PDF_STEPS = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4, 5]; // zoom levels of the buttons and Ctrl + / Ctrl -
const PDF_ZOOM_KEYS = { "+": 1, "=": 1, "-": -1 };

function pdfButton(label, icon, run, size = 16) {
  const btn = UI.h("button", "ui-button ghost sm icon-only");
  btn.type = "button";
  btn.setAttribute("aria-label", label);
  btn.title = label;
  btn.append(UI.icon(icon, size));
  btn.addEventListener("click", run);
  return btn;
}

const pdfDivider = () => UI.h("span", "ui-pdf-divider");

/** The next zoom level up (`way` 1) or down (-1) from what is shown now. */
function pdfStep(el, way) {
  const now = el._pdf.scale / PDF_UNITS;
  const eps = 0.005;
  const next = way > 0 ? PDF_STEPS.find((z) => z > now + eps) : PDF_STEPS.findLast((z) => z < now - eps);
  UI.pdfPages.zoom(el, next ?? (way > 0 ? PDF_STEPS.at(-1) : PDF_STEPS[0]), true);
}

function pdfStepPage(el, way) {
  const st = el._pdf;
  if (st.doc) UI.pdfPages.goto(el, (st.current || 1) + way);
}

function pdfBuildBar(el, node) {
  const { icons } = node.p;
  const input = UI.h("input", "ui-pdf-page-input");
  Object.assign(input, { type: "number", min: 1, value: 1 });
  input.setAttribute("aria-label", UI.t("pdf.page"));
  input.addEventListener("keydown", (ev) => {
    ev.stopPropagation(); // typing a page is not a shortcut of the app
    if (ev.key === "Enter" && el._pdf.doc) UI.pdfPages.goto(el, Number(input.value) || 1);
  });
  input.addEventListener("change", () => el._pdf.doc && UI.pdfPages.goto(el, Number(input.value) || 1));
  const total = UI.h("span", "ui-pdf-total", "/ 0");
  const zoom = UI.h("span", "ui-pdf-zoom", "100%");
  zoom.setAttribute("aria-live", "polite");
  const width = pdfButton(UI.t("pdf.fit_width"), icons.width, () => UI.pdfPages.zoom(el, "width", true));
  const page = pdfButton(UI.t("pdf.fit_page"), icons.fit, () => UI.pdfPages.zoom(el, "page", true));
  const bar = UI.h("div", "ui-pdf-bar");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", UI.t("pdf.controls"));
  bar.append(
    pdfButton(UI.t("pagination.previous"), icons.prev, () => pdfStepPage(el, -1)),
    input,
    total,
    pdfButton(UI.t("pagination.next"), icons.next, () => pdfStepPage(el, 1)),
    pdfDivider(),
    pdfButton(UI.t("common.zoom_out"), icons.out, () => pdfStep(el, -1)),
    zoom,
    pdfButton(UI.t("common.zoom_in"), icons.in, () => pdfStep(el, 1)),
    pdfDivider(),
    width,
    page,
  );
  Object.assign(el._pdf, { bar, input, total, zoomLabel: zoom, fit: { width, page } });
  bar.hidden = node.p.toolbar === false;
  return bar;
}

/** Shows what the view is at: the page, the page count, the zoom and which fit is on. */
function pdfShowBar(el) {
  const st = el._pdf;
  if (!st.bar) return;
  st.bar.hidden = el._node.p.toolbar === false;
  if (document.activeElement !== st.input) st.input.value = st.current || 1;
  const count = st.pages.length;
  st.input.max = count || 1;
  st.total.textContent = `/ ${count}`;
  st.zoomLabel.textContent = `${Math.round((st.scale / PDF_UNITS) * 100)}%`;
  for (const mode of ["width", "page"]) st.fit[mode].setAttribute("aria-pressed", String(st.zoom === mode));
}

function pdfKeys(el) {
  el._pdf.scroll.addEventListener("keydown", (ev) => {
    if (!(ev.ctrlKey || ev.metaKey) || !el._pdf.doc) return;
    if (ev.key in PDF_ZOOM_KEYS) pdfStep(el, PDF_ZOOM_KEYS[ev.key]);
    else if (ev.key === "0") UI.pdfPages.zoom(el, "width", true);
    else return;
    ev.preventDefault(); // not the browser's own zoom
    ev.stopPropagation();
  });
}

UI.pdfBar = { build: pdfBuildBar, show: pdfShowBar, keys: pdfKeys };
