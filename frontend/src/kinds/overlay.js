// Overlay: native dialogs, sheet and drawer.

// ---------------------------------------------------------------- native modal

function applyModalText(el, p) {
  UI.rich(el._title, p.title, p.title_html);
  el._title.hidden = !p.title;
  UI.rich(el._desc, p.description, p.description_html);
  el._desc.hidden = !p.description;
  if (p.title) {
    el.setAttribute("aria-labelledby", el._title.id);
    el.removeAttribute("aria-label");
  } else {
    el.removeAttribute("aria-labelledby");
    el.setAttribute("aria-label", el.classList.contains("ui-sheet") ? UI.t("overlay.panel") : UI.t("overlay.dialog"));
  }
}

function buildModalHeader(el, node) {
  const p = node.p;
  const head = UI.h("div", "ui-modal-header");
  const titles = UI.h("div", "ui-modal-titles");
  const title = UI.h("h2", "ui-modal-title");
  title.id = `ui-modal-title-${node.id}`;
  const desc = UI.h("p", "ui-modal-desc");
  titles.append(title, desc);
  const close = UI.glyph("button", "ui-modal-close", "x");
  close.type = "button";
  close.setAttribute("aria-label", UI.t("common.close"));
  close.addEventListener("click", () => el.close("close"));
  head.append(titles, close);
  el._title = title;
  el._desc = desc;
  applyModalText(el, p);
  return head;
}

const dismissable = (el) => el._node.p.dismissable !== false;

function bindModal(el, onOpen) {
  el.addEventListener("close", () => {
    if (el._syncing) {
      el._syncing = false;
      return;
    }
    UI.emit(el._node.id, "change", false);
  });
  // Click on the backdrop: the click target is the <dialog> itself.
  el.addEventListener("click", (ev) => {
    if (ev.target === el && dismissable(el)) el.close("backdrop");
  });
  // Esc: keydown blocks the browser close and `cancel` covers the rest (Chrome closes on the second Esc)
  el.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !dismissable(el)) ev.preventDefault();
  });
  el.addEventListener("cancel", (ev) => {
    if (!dismissable(el)) ev.preventDefault();
  });
  el._openModal = () => {
    if (el.open) return;
    el.showModal();
    // like Radix: focus on the first control of the content, not on the header X (explicit autofocus wins)
    const first = el.querySelector(
      "[autofocus], .ui-modal-body :is(input, textarea, select, button, [tabindex]):not([disabled], [tabindex='-1'])",
    );
    first?.focus();
    onOpen?.();
  };
  el._syncOpen = (value) => {
    if (value) {
      if (!el.open) el._openModal();
    } else if (el.open) {
      el._syncing = true;
      el.close("prop");
    }
  };
}

function openOnMount(el) {
  if (!el._node.p.open) return;
  queueMicrotask(() => {
    if (el.isConnected && el._node.p.open && !el.open) el._openModal();
  });
}

const MODAL_TEXT = ["title", "description", "title_html", "description_html"];
const MODAL_SIZES = ["sm", "md", "lg", "xl", "full"];

// open, texts, size and dismissable (read at click or Esc time) are the same in every modal
function modalUpdate(el, prop, value, node) {
  if (prop === "open") el._syncOpen(!!value);
  else if (MODAL_TEXT.includes(prop)) applyModalText(el, node.p);
  else if (prop === "size") {
    for (const size of MODAL_SIZES) el.classList.remove(`size-${size}`);
    el.classList.add(`size-${MODAL_SIZES.includes(value) ? value : "md"}`);
  } else return prop === "dismissable";
  return true;
}

const sizeClass = (p) => (p.size ? ` size-${p.size}` : "");

UI.kind("dialog", {
  leave: true,
  create(node) {
    const el = UI.h("dialog", `ui-modal${sizeClass(node.p)}`);
    el.append(buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    return el;
  },
  update: modalUpdate,
  mounted: openOnMount,
});

const SHEET_SIDES = ["right", "left", "top", "bottom"];

UI.kind("sheet", {
  leave: true,
  create(node) {
    const p = node.p;
    const el = UI.h("dialog", `ui-modal ui-sheet side-${p.side || "right"}${sizeClass(p)}`);
    el.append(buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    return el;
  },
  update(el, prop, value, node) {
    if (prop !== "side") return modalUpdate(el, prop, value, node);
    for (const side of SHEET_SIDES) el.classList.remove(`side-${side}`);
    el.classList.add(`side-${SHEET_SIDES.includes(value) ? value : "right"}`);
    return true;
  },
  mounted: openOnMount,
});

const DRAWER_CLOSE_PX = 100; // dragged more than this downward: closes (like vaul)

// Drag the drawer down by the handle or the header; releasing before the limit goes back in place.
function dragToClose(el) {
  let startY = null;
  const reset = () => {
    startY = null;
    el.style.transform = "";
    el.style.transition = "";
  };
  el.addEventListener("pointerdown", (ev) => {
    if (!ev.target.closest(".ui-drawer-handle, .ui-modal-header") || ev.target.closest("button")) return;
    startY = ev.clientY;
    el.setPointerCapture(ev.pointerId);
    el.style.transition = "none";
  });
  el.addEventListener("pointermove", (ev) => {
    if (startY !== null) el.style.transform = `translateY(${Math.max(0, ev.clientY - startY)}px)`;
  });
  el.addEventListener("pointerup", (ev) => {
    if (startY === null) return;
    const far = dismissable(el) && ev.clientY - startY > DRAWER_CLOSE_PX;
    reset();
    if (far) el.close("drag");
  });
  el.addEventListener("pointercancel", reset);
}

UI.kind("drawer", {
  leave: true,
  create(node) {
    const el = UI.h("dialog", `ui-modal ui-drawer${sizeClass(node.p)}`);
    if (node.p.content) el.dataset.content = node.p.content;
    el.append(UI.h("div", "ui-drawer-handle"), buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    dragToClose(el);
    return el;
  },
  update(el, prop, value, node) {
    if (prop !== "content") return modalUpdate(el, prop, value, node);
    if (value) el.dataset.content = value;
    else delete el.dataset.content;
    return true;
  },
  mounted: openOnMount,
});
