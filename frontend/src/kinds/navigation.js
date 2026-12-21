// Layout: bars, breadcrumb, aspect, navigation menu and carousel.

// ---------------------------------------------------------------- bars

UI.kind("header", {
  create(node) {
    const el = UI.h("header", "ui-header");
    const title = UI.h("h1", "ui-header-title", node.p.title || "");
    title.hidden = !node.p.title;
    const actions = UI.h("div", "ui-header-actions");
    el.append(title, actions);
    el._title = title;
    el._slot = actions;
    return el;
  },
  update(el, prop, value) {
    if (prop !== "title") return false;
    el._title.textContent = value ?? "";
    el._title.hidden = !value;
    return true;
  },
});

function pageHeaderText(el, p) {
  el._back.hidden = !p.back;
  el._backLabel.textContent = p.back || "";
  UI.rich(el._title, p.title, p.title_html);
  UI.rich(el._desc, p.description, p.description_html);
  el._desc.hidden = !p.description;
}

UI.kind("page-header", {
  create(node) {
    const el = UI.h("div", "ui-page-header");
    const text = UI.h("div", "ui-page-header-text");
    const back = UI.glyph("button", "ui-page-header-back", "left", 14);
    back.type = "button";
    const backLabel = UI.h("span", "", "");
    back.append(backLabel);
    back.addEventListener("click", () => UI.emit(el._node.id, "back"));
    const title = UI.h("h1", "ui-page-header-title");
    const desc = UI.h("p", "ui-page-header-desc");
    text.append(back, title, desc);
    const actions = UI.h("div", "ui-page-header-actions");
    el.append(text, actions);
    Object.assign(el, { _back: back, _backLabel: backLabel, _title: title, _desc: desc, _slot: actions });
    pageHeaderText(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["title", "description", "title_html", "description_html", "back"].includes(prop)) return false;
    pageHeaderText(el, node.p);
    return true;
  },
});

UI.kind("statusbar", { create: () => UI.h("footer", "ui-statusbar") });

UI.kind("toolbar", {
  create(node) {
    const el = UI.h("div", "ui-toolbar");
    el.setAttribute("role", "toolbar");
    if (node.p.label) el.setAttribute("aria-label", node.p.label);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "label") return false;
    if (value) el.setAttribute("aria-label", value);
    else el.removeAttribute("aria-label");
    return true;
  },
});

// ---------------------------------------------------------------- Breadcrumb

// The menu of an item (siblings, children): a chevron that opens the same panel `DropdownMenu` draws.
function breadcrumbMenu(el, index, label, items) {
  const trigger = UI.glyph("button", "ui-breadcrumb-menu", "down", 14);
  trigger.type = "button";
  trigger.setAttribute("aria-label", UI.t("navigation.menu_of", { label }));
  trigger.setAttribute("aria-haspopup", "menu");
  trigger.setAttribute("aria-expanded", "false");
  const panel = UI.h("div", "ui-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.setAttribute("aria-label", label);
  panel._trigger = trigger;
  panel.id = `ui-crumb-${el._node.id}-${index}`;
  trigger.setAttribute("aria-controls", panel.id);
  trigger.setAttribute("popovertarget", panel.id);
  renderMenu(panel, el, { p: { items } });
  panel.addEventListener("toggle", (ev) => {
    const isOpen = ev.newState === "open";
    trigger.setAttribute("aria-expanded", String(isOpen));
    if (!isOpen) return menuClosed(panel);
    positionPanel(panel, trigger);
    focusFirstItem(panel);
  });
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
  return [trigger, panel];
}

function renderBreadcrumb(el, p) {
  const list = el._list;
  const items = p.items || [];
  list.replaceChildren();
  items.forEach(([label, value, menu], index) => {
    const li = UI.h("li", "ui-breadcrumb-item");
    if (index === items.length - 1) {
      const span = UI.h("span", "ui-breadcrumb-current", label);
      span.setAttribute("aria-current", "page");
      li.append(span);
    } else {
      const btn = UI.h("button", "ui-breadcrumb-link", label);
      btn.type = "button";
      btn.addEventListener("click", () => UI.emit(el._node.id, "click", value));
      li.append(btn);
    }
    if (menu) li.append(...breadcrumbMenu(el, index, label, menu));
    list.append(li);
  });
}

UI.kind("breadcrumb", {
  leaf: true,
  create(node) {
    const el = UI.h("nav", "ui-breadcrumb");
    el._node = node;
    el.setAttribute("aria-label", node.p.label || UI.t("breadcrumb.label"));
    const list = UI.h("ol", "ui-breadcrumb-list");
    el.append(list);
    el._list = list;
    renderBreadcrumb(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "label") el.setAttribute("aria-label", node.p.label || UI.t("breadcrumb.label"));
    if (prop === "items" || prop === "label") {
      renderBreadcrumb(el, node.p);
      return true;
    }
    return false;
  },
});

// ---------------------------------------------------------------- AspectRatio

UI.kind("aspect", {
  create(node) {
    const el = UI.h("div", "ui-aspect");
    el.style.aspectRatio = String(node.p.ratio ?? 16 / 9);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "ratio") return false;
    el.style.aspectRatio = String(value);
    return true;
  },
});

// ---------------------------------------------------------------- NavigationMenu

const NAVMENU_OPEN_MS = 150; // brushing past with the mouse does not open
const NAVMENU_CLOSE_MS = 300;

UI.kind("navigation-menu", {
  leaf: true,
  create(node) {
    const el = UI.h("nav", "ui-navmenu");
    el.setAttribute("aria-label", node.p.label || UI.t("navigation.label"));
    const list = UI.h("ul", "ui-navmenu-list");
    el._triggers = [];
    list.append(...(node.p.items || []).map((item, g) => navmenuItem(el, node, item, g)));
    el.append(list);
    return el;
  },
});

function navmenuItem(el, node, item, g) {
  const li = UI.h("li", "ui-navmenu-item");
  const trigger = UI.h("button", "ui-navmenu-trigger");
  trigger.type = "button";
  trigger.append(UI.h("span", "", item.title));
  li.append(trigger);
  el._triggers.push(trigger);
  trigger.addEventListener("keydown", (ev) => navmenuTriggerKey(el, trigger, ev));
  if (!item.links) {
    trigger.addEventListener("click", () => UI.emit(el._node.id, `link:${g}`));
    return li;
  }
  trigger.append(UI.icon(UI.ICONS.down, 12));
  trigger.setAttribute("aria-expanded", "false");
  const panel = UI.h("div", "ui-navmenu-content");
  panel.id = `ui-navmenu-${node.id}-${g}`;
  panel.setAttribute("popover", "auto");
  trigger.setAttribute("aria-controls", panel.id);
  trigger.setAttribute("popovertarget", panel.id);
  panel.append(...item.links.map((link, i) => navmenuLink(el, panel, trigger, link, `link:${g}:${i}`)));
  li.append(panel);
  panel.addEventListener("toggle", (ev) => {
    const isOpen = ev.newState === "open";
    trigger.setAttribute("aria-expanded", String(isOpen));
    if (isOpen) positionPanel(panel, trigger, { gap: 6 });
  });
  panel.addEventListener("keydown", (ev) => navmenuPanelKey(panel, trigger, ev));
  let timer = null;
  const later = (open) => {
    clearTimeout(timer);
    timer = setTimeout(
      () => open !== panel.matches(":popover-open") && panel.togglePopover(open),
      open ? NAVMENU_OPEN_MS : NAVMENU_CLOSE_MS,
    );
  };
  li.addEventListener("pointerenter", () => later(true));
  li.addEventListener("pointerleave", () => later(false));
  return li;
}

function navmenuLink(el, panel, trigger, link, event) {
  const btn = UI.h("button", "ui-navmenu-link");
  btn.type = "button";
  const title = UI.h("span", "ui-navmenu-link-title");
  if (link.icon) title.append(UI.icon(link.icon, 16));
  title.append(UI.h("span", "", link.title));
  btn.append(title);
  if (link.description) btn.append(UI.h("span", "ui-navmenu-link-desc", link.description));
  btn.addEventListener("click", () => {
    panel.hidePopover();
    trigger.focus();
    UI.emit(el._node.id, event);
  });
  return btn;
}

function navmenuTriggerKey(el, trigger, ev) {
  const all = el._triggers;
  const i = all.indexOf(trigger);
  if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
    all[(i + (ev.key === "ArrowRight" ? 1 : -1) + all.length) % all.length].focus();
  } else if (ev.key === "ArrowDown" && trigger.getAttribute("aria-controls")) {
    const panel = document.getElementById(trigger.getAttribute("aria-controls"));
    if (!panel.matches(":popover-open")) panel.showPopover();
    panel.querySelector(".ui-navmenu-link")?.focus();
  } else return;
  ev.preventDefault();
}

function navmenuPanelKey(panel, trigger, ev) {
  const links = [...panel.querySelectorAll(".ui-navmenu-link")];
  const i = links.indexOf(document.activeElement);
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
    links[(i + (ev.key === "ArrowDown" ? 1 : -1) + links.length) % links.length]?.focus();
  } else if (ev.key === "Escape") {
    panel.hidePopover();
    trigger.focus();
  } else return;
  ev.preventDefault();
}

// ---------------------------------------------------------------- Carousel

// The slide changes right away (without waiting for Python); `change` only reports the state.
const DRAG_START = 6; // px until the gesture becomes a drag
const DRAG_SWIPE = 0.2; // fraction of the width that confirms the change

function carouselDrag(el, viewport) {
  let drag = null;
  viewport.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    drag = { x: ev.clientX, id: ev.pointerId, dx: 0, on: false };
  });
  viewport.addEventListener("pointermove", (ev) => {
    if (!drag || ev.pointerId !== drag.id) return;
    drag.dx = ev.clientX - drag.x;
    if (!drag.on && Math.abs(drag.dx) > DRAG_START) {
      drag.on = true;
      viewport.setPointerCapture(ev.pointerId);
      el.classList.add("dragging");
    }
    if (drag.on) el._slot.style.transform = `translateX(calc(${-el._index * 100}% + ${drag.dx}px))`;
  });
  const end = () => {
    if (!drag) return;
    const { dx, on } = drag;
    drag = null;
    if (!on) return;
    el.classList.remove("dragging");
    const swallow = (ev) => ev.stopPropagation(); // a drag is not a click
    viewport.addEventListener("click", swallow, true);
    setTimeout(() => viewport.removeEventListener("click", swallow, true));
    const step = Math.abs(dx) > viewport.clientWidth * DRAG_SWIPE ? (dx < 0 ? 1 : -1) : 0;
    carouselGo(el, el._index + step, true);
  };
  viewport.addEventListener("pointerup", end);
  viewport.addEventListener("pointercancel", end);
}

// Switches on its own every `autoplay` seconds; stops on hover, on focus and with reduced motion.
function carouselAutoplay(el) {
  clearTimeout(el._timer);
  const seconds = Number(el._node.p.autoplay) || 0;
  el._track.setAttribute("aria-live", seconds ? "off" : "polite");
  if (!seconds || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  el._timer = setTimeout(() => {
    if (!el.isConnected) return;
    const count = el._slot.children.length;
    const last = !el._node.p.loop && el._index >= count - 1;
    if (!el._paused && !last) carouselGo(el, el._index + 1, true);
    if (!last) carouselAutoplay(el);
  }, seconds * 1000);
}

function carouselDots(el) {
  const count = el._slot.children.length;
  const on = el._node.p.indicators !== false && count > 1;
  if (!on) return el._dots.replaceChildren();
  if (el._dots.children.length !== count) {
    el._dots.replaceChildren(
      ...Array.from({ length: count }, (_, i) => {
        const dot = UI.h("button", "ui-carousel-dot");
        dot.type = "button";
        dot.setAttribute("aria-label", UI.t("carousel.go_to", { n: i + 1 }));
        dot.addEventListener("click", () => carouselGo(el, i, true));
        return dot;
      }),
    );
  }
  [...el._dots.children].forEach((dot, i) => {
    if (i === el._index) dot.setAttribute("aria-current", "true");
    else dot.removeAttribute("aria-current");
  });
}

UI.kind("carousel", {
  create(node) {
    const el = UI.h("div", "ui-carousel");
    el.tabIndex = 0;
    el.setAttribute("role", "region");
    el.setAttribute("aria-roledescription", UI.t("carousel.role"));
    el.setAttribute("aria-label", node.p.label || UI.t("carousel.label"));
    const stage = UI.h("div", "ui-carousel-stage");
    const viewport = UI.h("div", "ui-carousel-viewport");
    const track = UI.h("div", "ui-carousel-track");
    viewport.append(track);
    const prev = UI.glyph("button", "ui-carousel-nav prev", "left");
    const next = UI.glyph("button", "ui-carousel-nav next", "right");
    prev.type = next.type = "button";
    prev.setAttribute("aria-label", UI.t("carousel.previous"));
    next.setAttribute("aria-label", UI.t("carousel.next"));
    stage.append(viewport, prev, next);
    const dots = UI.h("div", "ui-carousel-dots");
    el.append(stage, dots);
    Object.assign(el, { _slot: track, _track: track, _dots: dots, _index: node.p.index || 0, _paused: false });
    const go = (step) => carouselGo(el, el._index + step, true);
    prev.addEventListener("click", () => go(-1));
    next.addEventListener("click", () => go(1));
    el.addEventListener("keydown", (ev) => {
      if (ev.target !== el || (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight")) return;
      ev.preventDefault();
      go(ev.key === "ArrowRight" ? 1 : -1);
    });
    for (const [on, paused] of [
      ["pointerenter", true],
      ["pointerleave", false],
      ["focusin", true],
    ]) {
      el.addEventListener(on, () => (el._paused = paused));
    }
    el.addEventListener("focusout", () => (el._paused = el.matches(":hover")));
    carouselDrag(el, viewport);
    return el;
  },
  update(el, prop, value) {
    if (prop === "index") carouselGo(el, value || 0, false);
    else if (prop === "loop" || prop === "indicators") carouselGo(el, el._index, false);
    else if (prop === "autoplay") carouselAutoplay(el);
    else return false;
    return true;
  },
  mounted(el) {
    carouselGo(el, el._index, false);
    carouselAutoplay(el);
  },
});

function carouselGo(el, target, emit) {
  const slides = [...el._slot.children];
  const count = slides.length;
  if (!count) return;
  const loop = !!el._node?.p.loop;
  const index = loop ? (target + count) % count : Math.max(0, Math.min(target, count - 1));
  const changed = index !== el._index;
  el._index = index;
  el._slot.style.transform = `translateX(${-index * 100}%)`;
  slides.forEach((slide, i) => {
    slide.setAttribute("aria-roledescription", UI.t("carousel.slide_role"));
    // the slide's own label stays; only the automatic "N of M" is redone
    if (!slide.hasAttribute("aria-label") || slide.dataset.autolabel) {
      slide.setAttribute("aria-label", UI.t("common.n_of", { n: i + 1, total: count }));
      slide.dataset.autolabel = "1";
    }
    slide.inert = i !== index;
  });
  el.querySelector(".ui-carousel-nav.prev").disabled = !loop && index === 0;
  el.querySelector(".ui-carousel-nav.next").disabled = !loop && index === count - 1;
  carouselDots(el);
  if (emit && changed) UI.emit(el._node.id, "change", index);
}
