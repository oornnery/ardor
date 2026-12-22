// Whiteboard: embedded components. The children of the Whiteboard live in an HTML layer over the board that
// follows pan and zoom; each one sits inside the `embed` shape whose `embed` is the child's key.

const WB_EMBED_PAD = 10; // screen px between the border of the box and the component: the border stays grabbable

/** The layer is the board's slot: the children Python sends are built into it. */
function wbEmbedLayer(el) {
  const layer = UI.h("div", "ui-wb-embeds");
  layer.addEventListener("wheel", (ev) => wbWheel(el, ev), { passive: false });
  new MutationObserver(() => wbRender(el)).observe(layer, { childList: true }); // a child came or went
  el._slot = layer;
  return layer;
}

/** Puts the layer on the view and each child in its box (hidden when no shape asks for it). */
function wbEmbeds(el) {
  const v = el._view;
  const layer = el._slot;
  layer.style.transform = `translate(${v.x}px, ${v.y}px) scale(${v.z})`;
  const boxes = new Map();
  for (const s of el._shapes) if (s.type === "embed" && !s.hidden && !boxes.has(s.embed)) boxes.set(s.embed, s);
  for (const child of layer.children) {
    const s = boxes.get(child.dataset.key);
    child.style.display = s ? "" : "none";
    if (!s) continue;
    const b = UI.wb.box(s);
    const pad = Math.min(WB_EMBED_PAD / v.z, b.w / 4, b.h / 4);
    Object.assign(child.style, {
      position: "absolute",
      left: `${b.x + pad}px`,
      top: `${b.y + pad}px`,
      width: `${b.w - 2 * pad}px`,
      height: `${b.h - 2 * pad}px`,
    });
  }
}

UI.wb = Object.assign(UI.wb ?? {}, { embedLayer: wbEmbedLayer, embeds: wbEmbeds });
