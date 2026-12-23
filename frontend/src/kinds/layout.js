// Layout: row, column, grid, structure, sidebar, scroll and fit.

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
  el.classList.toggle("has-narrow", p.narrow != null);
  const narrow = typeof p.narrow === "number" ? `repeat(${p.narrow}, minmax(0, 1fr))` : p.narrow;
  el.style.setProperty("--grid-narrow", narrow ?? "");
}

UI.kind("grid", {
  create(node) {
    const el = UI.h("div", "ui-grid");
    gridColumns(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["cols", "min_cell", "narrow"].includes(prop)) return false;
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

// ---------------------------------------------------------------- structure

UI.kind("stack", { create: () => UI.h("div", "ui-stack") });
UI.kind("center", { create: () => UI.h("div", "ui-center") });
UI.kind("spacer", { leaf: true, create: () => UI.h("div", "ui-spacer") });
UI.kind("page", {
  create() {
    const el = UI.h("main", "ui-page");
    el.dataset.turn = "a";
    // done: a child that arrives or is rebuilt later must not play the page's entrance
    el.addEventListener("animationend", (ev) => {
      if (ev.target.parentElement === el && ev.animationName.startsWith("ui-page-in")) delete el.dataset.turn;
    });
    return el;
  },
  update(el, prop) {
    if (prop !== "route") return false;
    // `route` comes before the patches that swap the content: waiting for them spares the browser a layout of the
    // page being left. The new page starts at the top, and the other of two equal animations restarts the entrance.
    queueMicrotask(() => {
      el.scrollTop = 0;
      el.dataset.turn = el.dataset.turn === "a" ? "b" : "a";
    });
    return true;
  },
});

UI.kind("app-shell", {
  create() {
    const el = UI.h("div", "ui-shell");
    UI.watchShell(el);
    return el;
  },
});
UI.kind("sidebar-inset", { create: () => UI.h("div", "ui-inset") });

/** The brand of the sidebar as the button of a menu (`menu=`). */
function sidebarMenu(el, head, brand, node) {
  const more = UI.h("span", "ui-sidebar-more");
  more.append(UI.icon(node.p.more_icon, 14));
  brand.append(more);
  brand.type = "button";
  brand.title = node.p.title || UI.t("menu.label");
  const panel = UI.h("div", "ui-menu");
  panel.id = `ui-sidebar-menu-${node.id}`;
  menuPanel(panel, brand, () => ({ side: "bottom", align: "start" }));
  renderMenu(panel, el, { p: { items: node.p.menu } });
  head.append(panel);
  el._panel = panel;
}

UI.kind("sidebar", {
  create(node) {
    const p = node.p;
    const el = UI.h("aside", "ui-sidebar");
    el.setAttribute("aria-label", p.title || UI.t("layout.sidebar"));
    el.id = `ui-sidebar-${node.id}`;
    el.classList.toggle("collapsed", !!p.collapsed);
    const head = UI.h("div", "ui-sidebar-header");
    const brand = UI.h(p.menu ? "button" : "div", "ui-sidebar-brand");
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
    if (p.menu) sidebarMenu(el, head, brand, node);
    const body = UI.h("nav", "ui-sidebar-body");
    el.append(head, body);
    el._slot = body;
    UI.sidebarDrawer(el);
    UI.syncShells();
    return el;
  },
  update(el, prop, value) {
    if (prop === "menu" && value && el._panel) {
      syncMenu(el._panel, el, value);
      return true;
    }
    if (prop !== "collapsed") return false;
    el.classList.toggle("collapsed", !!value);
    UI.syncShells(); // a drawer is never collapsed
    return true;
  },
});

// The trigger sits outside the bar (in the header): finds the page's bar for aria-controls.
UI.kind("sidebar-trigger", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("button", "ui-button ghost sm icon-only ui-sidebar-trigger");
    el.type = "button";
    el.setAttribute("aria-label", p.label);
    el.title = p.label;
    el.append(UI.icon(p.icon, 16));
    if (p.text) el.append(UI.h("span", "ui-nav-label", p.text));
    el.setAttribute("aria-expanded", String(!p.collapsed));
    requestAnimationFrame(() => {
      const bar = document.querySelector(".ui-sidebar");
      if (bar) el.setAttribute("aria-controls", bar.id);
    });
    el.addEventListener("click", () => {
      if (!el.popoverTargetElement) UI.emit(el._node.id, "change", !el._node.p.collapsed); // else it opens the drawer
    });
    UI.syncShells();
    return el;
  },
  removed: () => UI.syncShells(),
  update(el, prop, value) {
    if (prop !== "collapsed") return false;
    el.setAttribute("aria-expanded", String(!value));
    UI.syncShells();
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

UI.kind("bottom-nav", {
  create(node) {
    const el = UI.h("nav", "ui-bottom-nav");
    el.setAttribute("aria-label", node.p.label);
    UI.syncShells();
    return el;
  },
  removed: () => UI.syncShells(),
});

UI.kind("nav-row", { create: () => UI.h("div", "ui-nav-row") });

UI.kind("sidebar-footer", { create: () => UI.h("div", "ui-sidebar-footer") });

/** Scrolls the sidebar the minimum to show the active item. Only the sidebar body scrolls: the page and focus stay. */
function revealNav(el) {
  const body = el.closest(".ui-sidebar-body");
  if (!body) return;
  const box = body.getBoundingClientRect();
  const r = el.getBoundingClientRect();
  if (r.height === 0) return; // hidden (collapsed bar in another tab etc.)
  // the footer is pinned over the end of the list: the item must not end up behind it
  const bottom = box.bottom - (body.querySelector(":scope > .ui-sidebar-footer")?.offsetHeight || 0);
  if (r.top < box.top) body.scrollTop += r.top - box.top;
  else if (r.bottom > bottom) body.scrollTop += r.bottom - bottom;
}

function navContent(el, p) {
  el.replaceChildren();
  if (p.icon) el.append(UI.icon(p.icon));
  el.append(UI.h("span", "ui-nav-label", p.text || ""));
  if (p.badge) el.append(UI.h("span", "ui-badge default ui-nav-badge", p.badge));
  el.classList.toggle("has-badge", !!p.badge);
  el.classList.toggle("active", !!p.active);
  if (p.active) el.setAttribute("aria-current", "page");
  else el.removeAttribute("aria-current");
  // the collapsed bar hides the text: the accessible name and the tip (data-label) remain
  const name = p.text || p.tooltip || "item";
  el.setAttribute("aria-label", p.badge ? `${name}, ${p.badge}` : name);
  el.dataset.label = p.text || p.tooltip || "";
  // only when it becomes active; on the first draw the item is not in the page yet, so it waits for the frame
  if (p.active && !el._wasActive) requestAnimationFrame(() => el.isConnected && revealNav(el));
  el._wasActive = !!p.active;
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
    if (!["text", "icon", "active", "badge"].includes(prop)) return false;
    navContent(el, node.p);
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
    UI.watchScroll(el, node.id);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "follow") return false;
    el._follow = !!value;
    if (value) el._followNow();
    return true;
  },
});

// ---------------------------------------------------------------- Fit

// Shows only the child whose limit (`at`, in px) is the largest that fits the container's own width.
function paintFit(el) {
  const at = el._node?.p.at || [];
  const width = el.clientWidth;
  let pick = 0;
  at.forEach((min, i) => {
    if (width >= min) pick = i;
  });
  [...el.children].forEach((child, i) => {
    child.classList.toggle("fit-off", i !== pick);
  });
}

UI.kind("fit", {
  create() {
    const el = UI.h("div", "ui-fit");
    new ResizeObserver(() => paintFit(el)).observe(el);
    new MutationObserver(() => paintFit(el)).observe(el, { childList: true });
    return el;
  },
  update(el, prop) {
    if (prop !== "at") return false;
    paintFit(el);
    return true;
  },
});
