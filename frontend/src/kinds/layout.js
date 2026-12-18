// Layout: linha, coluna, grade e célula de grade.

UI.kind("row", {
  create(node) {
    const el = UI.h("div", "ui-row");
    el.classList.toggle("wrap", !!node.p.wrap);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "wrap") return false;
    el.classList.toggle("wrap", !!value);
    return true;
  },
});

UI.kind("column", { create: () => UI.h("div", "ui-column") });

function gridColumns(el, p) {
  let cols = "";
  if (p.min_cell != null) cols = `repeat(auto-fill, minmax(min(${UI.size(p.min_cell)}, 100%), 1fr))`;
  else if (typeof p.cols === "number") cols = `repeat(${p.cols}, minmax(0, 1fr))`;
  else if (p.cols) cols = p.cols;
  el.style.gridTemplateColumns = cols;
}

UI.kind("grid", {
  create(node) {
    const el = UI.h("div", "ui-grid");
    gridColumns(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop !== "cols" && prop !== "min_cell") return false;
    gridColumns(el, node.p);
    return true;
  },
});

UI.kind("span", {
  create(node) {
    const el = UI.h("div", "ui-span");
    el.style.gridColumn = `span ${node.p.cols || 1}`;
    el.style.gridRow = `span ${node.p.rows || 1}`;
    return el;
  },
});

// ---------------------------------------------------------------- estrutura

UI.kind("stack", { create: () => UI.h("div", "ui-stack") });
UI.kind("center", { create: () => UI.h("div", "ui-center") });
UI.kind("spacer", { leaf: true, create: () => UI.h("div", "ui-spacer") });
UI.kind("page", { create: () => UI.h("main", "ui-page") });

UI.kind("sidebar", {
  create(node) {
    const p = node.p;
    const el = UI.h("aside", "ui-sidebar");
    el.setAttribute("aria-label", p.title || "Barra lateral");
    el.classList.toggle("collapsed", !!p.collapsed);
    const head = UI.h("div", "ui-sidebar-header");
    const brand = UI.h("div", "ui-sidebar-brand");
    if (p.icon) {
      const logo = UI.h("span", "ui-sidebar-logo");
      logo.append(UI.icon(p.icon, 16));
      brand.append(logo);
    }
    const names = UI.h("div", "ui-sidebar-names");
    names.append(UI.h("span", "ui-sidebar-title", p.title || ""));
    if (p.subtitle) names.append(UI.h("span", "ui-sidebar-subtitle", p.subtitle));
    brand.append(names);
    head.append(brand);
    if ((node.on || []).includes("toggle")) {
      const btn = UI.h("button", "ui-sidebar-toggle");
      btn.type = "button";
      btn.setAttribute("aria-label", "Recolher ou expandir barra lateral");
      btn.append(UI.icon(p.toggle_icon));
      btn.addEventListener("click", () => UI.emit(el._node.id, "toggle"));
      head.append(btn);
    }
    const body = UI.h("nav", "ui-sidebar-body");
    el.append(head, body);
    el._slot = body;
    return el;
  },
  update(el, prop, value) {
    if (prop !== "collapsed") return false;
    el.classList.toggle("collapsed", !!value);
    return true;
  },
});

UI.kind("sidebar-group", {
  create(node) {
    const el = UI.h("div", "ui-sidebar-group");
    el.setAttribute("role", "group");
    if (node.p.label) {
      const label = UI.h("div", "ui-sidebar-group-label", node.p.label);
      label.id = `ui-sidebar-group-${node.id}`;
      el.setAttribute("aria-labelledby", label.id);
      el.append(label);
    }
    return el;
  },
});

UI.kind("sidebar-footer", { create: () => UI.h("div", "ui-sidebar-footer") });

function navContent(el, p) {
  el.replaceChildren();
  if (p.icon) el.append(UI.icon(p.icon));
  el.append(UI.h("span", "ui-nav-label", p.text || ""));
  el.classList.toggle("active", !!p.active);
  if (p.active) el.setAttribute("aria-current", "page");
  else el.removeAttribute("aria-current");
  // a barra recolhida esconde o texto: o nome acessível e a dica (data-label) continuam
  el.setAttribute("aria-label", p.text || p.tooltip || "item");
  el.dataset.label = p.text || p.tooltip || "";
}

UI.kind("nav-item", {
  leaf: true,
  create(node) {
    const el = UI.h("button", "ui-nav-item");
    el.type = "button";
    navContent(el, node.p);
    el.addEventListener("click", () => UI.emit(el._node.id, "click"));
    return el;
  },
  update(el, prop, _value, node) {
    if (!["text", "icon", "active"].includes(prop)) return false;
    navContent(el, node.p);
    return true;
  },
});

// ---------------------------------------------------------------- Split

const SPLIT_HANDLE = "1px";

function splitBounds(p) {
  const min = Number(p.minimum ?? 0.1);
  const max = Number(p.maximum ?? 0.9);
  return [Math.min(min, max), Math.max(min, max)];
}

function paintSplit(el, p, ratio) {
  const [min, max] = splitBounds(p);
  const r = Math.min(max, Math.max(min, Number(ratio) || 0));
  el.classList.toggle("vertical", !!p.vertical);
  if (p.vertical) {
    el.style.gridTemplateColumns = "minmax(0, 1fr)";
    el.style.gridTemplateRows = `${r}fr ${SPLIT_HANDLE} ${1 - r}fr`;
  } else {
    el.style.gridTemplateRows = "minmax(0, 1fr)";
    el.style.gridTemplateColumns = `${r}fr ${SPLIT_HANDLE} ${1 - r}fr`;
  }
  el._ratio = r;
  const div = el._divider;
  div.setAttribute("aria-orientation", p.vertical ? "horizontal" : "vertical");
  div.setAttribute("aria-valuenow", String(Math.round(r * 100)));
  div.setAttribute("aria-valuemin", String(Math.round(min * 100)));
  div.setAttribute("aria-valuemax", String(Math.round(max * 100)));
  return r;
}

function splitPointerRatio(el, ev) {
  const box = el.getBoundingClientRect();
  const vertical = !!el._node.p.vertical;
  const total = vertical ? box.height : box.width;
  if (!total) return 0.5;
  return vertical ? (ev.clientY - box.top) / total : (ev.clientX - box.left) / total;
}

function splitKeys(el, ev) {
  const vertical = !!el._node.p.vertical;
  const step = ev.shiftKey ? 0.1 : 0.02;
  let next = null;
  if (ev.key === (vertical ? "ArrowUp" : "ArrowLeft")) next = el._ratio - step;
  else if (ev.key === (vertical ? "ArrowDown" : "ArrowRight")) next = el._ratio + step;
  else if (ev.key === "Home") next = 0;
  else if (ev.key === "End") next = 1;
  if (next == null) return;
  ev.preventDefault();
  const r = paintSplit(el, el._node.p, next);
  UI.emit(el._node.id, "change", Math.round(r * 1000) / 1000);
}

UI.kind("split", {
  create(node) {
    const el = UI.h("div", "ui-split");
    const paneA = UI.h("div", "ui-split-pane");
    const paneB = UI.h("div", "ui-split-pane");
    const divider = UI.h("div", "ui-split-divider");
    divider.setAttribute("role", "separator");
    divider.setAttribute("tabindex", "0");
    divider.setAttribute("aria-label", "Redimensionar painéis");
    el.append(paneA, divider, paneB);
    el._divider = divider;
    // Os dois filhos vão para painéis diferentes, na ordem em que o núcleo os acrescenta.
    el._slot = {
      get children() {
        return [...paneA.children, ...paneB.children];
      },
      append(child) {
        (paneA.children.length === 0 ? paneA : paneB).append(child);
      },
      insertBefore(child, ref) {
        if (ref && paneB.contains(ref)) paneB.insertBefore(child, ref);
        else if (ref) paneA.insertBefore(child, ref);
        else (paneA.children.length === 0 ? paneA : paneB).append(child);
      },
    };
    paintSplit(el, node.p, node.p.ratio ?? 0.5);
    let drag = null;
    divider.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      divider.setPointerCapture(ev.pointerId);
      drag = ev.pointerId;
      el.classList.add("dragging");
    });
    divider.addEventListener("pointermove", (ev) => {
      if (drag !== ev.pointerId) return;
      paintSplit(el, el._node.p, splitPointerRatio(el, ev));
    });
    divider.addEventListener("pointerup", (ev) => {
      if (drag !== ev.pointerId) return;
      drag = null;
      el.classList.remove("dragging");
      UI.emit(el._node.id, "change", Math.round(el._ratio * 1000) / 1000);
    });
    divider.addEventListener("pointercancel", () => {
      drag = null;
      el.classList.remove("dragging");
      paintSplit(el, el._node.p, el._node.p.ratio ?? 0.5);
    });
    divider.addEventListener("keydown", (ev) => splitKeys(el, ev));
    return el;
  },
  update(el, prop, _value, node) {
    if (!["ratio", "vertical", "minimum", "maximum"].includes(prop)) return false;
    paintSplit(el, node.p, node.p.ratio ?? 0.5);
    return true;
  },
});

// ---------------------------------------------------------------- Scroll

UI.kind("scroll", {
  create(node) {
    const el = UI.h("div", "ui-scroll");
    el.tabIndex = 0;
    el._follow = !!node.p.follow;
    el._followNow = () => {
      if (el._follow) el.scrollTop = el.scrollHeight;
    };
    new MutationObserver(el._followNow).observe(el, { childList: true, subtree: true, characterData: true });
    queueMicrotask(el._followNow);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "follow") return false;
    el._follow = !!value;
    if (value) el._followNow();
    return true;
  },
});

// ---------------------------------------------------------------- Tabs

function renderTabButtons(el, node) {
  const p = node.p;
  const tabs = p.tabs || [];
  el._tablist.replaceChildren();
  el._tablist.setAttribute("aria-label", p.label || "Abas");
  tabs.forEach(([id, label], index) => {
    const btn = UI.h("button", "ui-tab", label);
    btn.type = "button";
    btn.id = `ui-tab-${node.id}-${index}`;
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-controls", `ui-tabpanel-${node.id}`);
    btn.addEventListener("click", () => {
      if (btn.getAttribute("aria-selected") !== "true") UI.emit(el._node.id, "change", id);
    });
    el._tablist.append(btn);
  });
  el._tabIds = tabs.map(([id]) => id);
  syncTabs(el, node);
}

function syncTabs(el, node) {
  const value = String(node.p.value ?? "");
  const buttons = [...el._tablist.querySelectorAll('[role="tab"]')];
  let active = null;
  buttons.forEach((btn, index) => {
    const selected = String((el._tabIds || [])[index] ?? "") === value;
    btn.setAttribute("aria-selected", String(selected));
    btn.tabIndex = selected ? 0 : -1;
    if (selected) active = btn;
  });
  if (!active && buttons[0]) {
    buttons[0].tabIndex = 0;
    active = buttons[0];
  }
  if (active) el._panel.setAttribute("aria-labelledby", active.id);
  else el._panel.removeAttribute("aria-labelledby");
}

function tabsKeys(el, ev) {
  if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(ev.key)) return;
  const buttons = [...el._tablist.querySelectorAll('[role="tab"]')];
  if (!buttons.length) return;
  const current = Math.max(
    buttons.indexOf(document.activeElement),
    buttons.findIndex((b) => b.tabIndex === 0),
  );
  let next = current;
  if (ev.key === "ArrowRight") next = (current + 1) % buttons.length;
  else if (ev.key === "ArrowLeft") next = (current - 1 + buttons.length) % buttons.length;
  else if (ev.key === "Home") next = 0;
  else if (ev.key === "End") next = buttons.length - 1;
  ev.preventDefault();
  const btn = buttons[next];
  btn.focus();
  if (btn.getAttribute("aria-selected") !== "true") UI.emit(el._node.id, "change", el._tabIds[next]);
}

UI.kind("tabs", {
  create(node) {
    const el = UI.h("div", "ui-tabs");
    const list = UI.h("div", "ui-tablist");
    list.setAttribute("role", "tablist");
    const panel = UI.h("div", "ui-tabpanel");
    panel.id = `ui-tabpanel-${node.id}`;
    panel.setAttribute("role", "tabpanel");
    panel.tabIndex = 0;
    el.append(list, panel);
    el._tablist = list;
    el._panel = panel;
    el._slot = panel;
    list.addEventListener("keydown", (ev) => tabsKeys(el, ev));
    renderTabButtons(el, node);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "value") {
      syncTabs(el, node);
      return true;
    }
    if (prop === "tabs" || prop === "label") {
      const hadFocus = el._tablist.contains(document.activeElement);
      renderTabButtons(el, node);
      if (hadFocus) el._tablist.querySelector('[aria-selected="true"]')?.focus();
      return true;
    }
    return false;
  },
});

// ---------------------------------------------------------------- Collapsible / Accordion

UI.kind("collapsible", {
  create(node) {
    const p = node.p;
    const el = UI.h("details", "ui-collapsible");
    const summary = UI.h("summary", "ui-collapsible-summary");
    summary.append(UI.h("span", "ui-collapsible-chevron"), UI.h("span", "ui-collapsible-title", p.title || ""));
    const body = UI.h("div", "ui-collapsible-body");
    el.append(summary, body);
    el._slot = body;
    el.open = !!p.open;
    el.addEventListener("toggle", () => {
      if (el._syncing) {
        el._syncing = false;
        return;
      }
      UI.emit(el._node.id, "change", el.open);
    });
    return el;
  },
  update(el, prop, value) {
    if (prop === "open") {
      if (el.open !== !!value) {
        el._syncing = true;
        el.open = !!value;
      }
      return true;
    }
    if (prop === "title") {
      el.querySelector(".ui-collapsible-title").textContent = value ?? "";
      return true;
    }
    return false;
  },
});

UI.kind("accordion", { create: () => UI.h("div", "ui-accordion") });

// ---------------------------------------------------------------- Separator

UI.kind("separator", {
  leaf: true,
  create(node) {
    if (node.p.label) {
      const el = UI.h("div", "ui-separator with-label");
      el.setAttribute("role", "separator");
      el.append(UI.h("span", "ui-separator-label", node.p.label));
      return el;
    }
    return UI.h("hr", "ui-separator");
  },
  update(el, prop, value) {
    if (prop !== "label") return false;
    const labeled = el.classList.contains("with-label");
    if (!!value !== labeled) return false; // troca <hr> por <div> (ou vice-versa)
    const span = el.querySelector(".ui-separator-label");
    if (span) span.textContent = value ?? "";
    return true;
  },
});

// ---------------------------------------------------------------- barras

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
  el._title.textContent = p.title || "";
  el._desc.textContent = p.description || "";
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
    if (!["title", "description", "back"].includes(prop)) return false;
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

function renderBreadcrumb(el, p) {
  const list = el._list;
  const items = p.items || [];
  list.replaceChildren();
  items.forEach(([label, value], index) => {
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
    list.append(li);
  });
}

UI.kind("breadcrumb", {
  leaf: true,
  create(node) {
    const el = UI.h("nav", "ui-breadcrumb");
    el.setAttribute("aria-label", node.p.label || "Trilha");
    const list = UI.h("ol", "ui-breadcrumb-list");
    el.append(list);
    el._list = list;
    renderBreadcrumb(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "label") el.setAttribute("aria-label", node.p.label || "Trilha");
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

const NAVMENU_OPEN_MS = 150; // passar o mouse de raspão não abre
const NAVMENU_CLOSE_MS = 300;

UI.kind("navigation-menu", {
  leaf: true,
  create(node) {
    const el = UI.h("nav", "ui-navmenu");
    el.setAttribute("aria-label", node.p.label || "Navegação");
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

// O slide muda na hora (sem esperar o Python); o `change` só avisa o estado.
UI.kind("carousel", {
  create(node) {
    const el = UI.h("div", "ui-carousel");
    el.tabIndex = 0;
    el.setAttribute("role", "region");
    el.setAttribute("aria-roledescription", "carrossel");
    el.setAttribute("aria-label", node.p.label || "Carrossel");
    const viewport = UI.h("div", "ui-carousel-viewport");
    const track = UI.h("div", "ui-carousel-track");
    track.setAttribute("aria-live", "polite");
    viewport.append(track);
    const prev = UI.glyph("button", "ui-carousel-nav prev", "left");
    const next = UI.glyph("button", "ui-carousel-nav next", "right");
    prev.type = next.type = "button";
    prev.setAttribute("aria-label", "Slide anterior");
    next.setAttribute("aria-label", "Próximo slide");
    el.append(viewport, prev, next);
    el._slot = track;
    el._index = node.p.index || 0;
    const go = (step) => carouselGo(el, el._index + step, true);
    prev.addEventListener("click", () => go(-1));
    next.addEventListener("click", () => go(1));
    el.addEventListener("keydown", (ev) => {
      if (ev.target !== el || (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight")) return;
      ev.preventDefault();
      go(ev.key === "ArrowRight" ? 1 : -1);
    });
    return el;
  },
  update(el, prop, value) {
    if (prop === "index") carouselGo(el, value || 0, false);
    else if (prop === "loop") carouselGo(el, el._index, false);
    else return false;
    return true;
  },
  mounted: (el) => carouselGo(el, el._index, false),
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
    slide.setAttribute("aria-roledescription", "slide");
    slide.setAttribute("aria-label", `${i + 1} de ${count}`);
    slide.inert = i !== index;
  });
  el.querySelector(".ui-carousel-nav.prev").disabled = !loop && index === 0;
  el.querySelector(".ui-carousel-nav.next").disabled = !loop && index === count - 1;
  if (emit && changed) UI.emit(el._node.id, "change", index);
}
