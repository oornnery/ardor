// BlockEditor, page preview: hovering or focusing a page link opens a small card with the preview Python sent for that
// page (`previews`, HTML made by `render_markdown`). Only links to a page that has a preview open it; Esc closes it.

const BLOCKS_PREVIEW_OPEN_MS = 450;
const BLOCKS_PREVIEW_CLOSE_MS = 150;

function blocksPreviewWire(el) {
  const panel = UI.h("div", "ui-hovercard-content ui-block-preview");
  panel.setAttribute("popover", "manual");
  panel.setAttribute("role", "tooltip");
  panel.id = `ui-block-preview-${el._node.id}`;
  const body = UI.h("div", "ui-markdown");
  panel.append(body);
  el.append(panel);
  let timer = 0;
  let link = null;
  const open = () => panel.matches(":popover-open");
  const hide = () => {
    clearTimeout(timer);
    if (open()) panel.hidePopover();
    link?.removeAttribute("aria-describedby");
    link = null;
  };
  const show = (a) => {
    const html = el._node.p.previews?.[a.dataset.page];
    if (!html || !a.isConnected) return;
    hide();
    body.innerHTML = html;
    link = a;
    a.setAttribute("aria-describedby", panel.id);
    panel.showPopover();
    positionPanel(panel, a, { side: "bottom", align: "start" });
  };
  const later = (fn, ms) => {
    clearTimeout(timer);
    timer = setTimeout(fn, ms);
  };
  const pageLink = (node) => (blocksInView(el, node) ? null : node?.closest?.("a[data-page]"));
  const near = (node) => pageLink(node) || (node && panel.contains(node));
  el.addEventListener("mouseover", (ev) => {
    const a = pageLink(ev.target);
    if (a) later(() => show(a), BLOCKS_PREVIEW_OPEN_MS);
    else if (panel.contains(ev.target)) clearTimeout(timer);
  });
  el.addEventListener("mouseout", (ev) => {
    if (!near(ev.relatedTarget) && (pageLink(ev.target) || panel.contains(ev.target)))
      later(hide, BLOCKS_PREVIEW_CLOSE_MS);
  });
  el.addEventListener("focusin", (ev) => {
    const a = pageLink(ev.target);
    if (a) later(() => show(a), BLOCKS_PREVIEW_OPEN_MS);
  });
  el.addEventListener("focusout", (ev) => !near(ev.relatedTarget) && hide());
  el.addEventListener("pointerdown", hide);
  el.addEventListener(
    "keydown",
    (ev) => {
      if (ev.key !== "Escape" || !open()) return;
      ev.stopPropagation(); // the first Esc closes the card; the editor keeps its own Esc for the next one
      hide();
    },
    true,
  );
}

UI.blocksPreview = { blocksPreviewWire };
