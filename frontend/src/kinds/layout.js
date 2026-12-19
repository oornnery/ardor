// Layout: linha, coluna, grade, estrutura, sidebar, split e scroll.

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

/** Rola a barra lateral o mínimo para mostrar o item ativo. Só o corpo da barra rola: a página e o foco ficam. */
function revealNav(el) {
  const body = el.closest(".ui-sidebar-body");
  if (!body) return;
  const box = body.getBoundingClientRect();
  const r = el.getBoundingClientRect();
  if (r.height === 0) return; // escondido (barra recolhida em outra aba etc.)
  if (r.top < box.top) body.scrollTop += r.top - box.top;
  else if (r.bottom > box.bottom) body.scrollTop += r.bottom - box.bottom;
}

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
  // só quando passa a ser o ativo; no primeiro desenho o item ainda não está na página, então espera o quadro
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
