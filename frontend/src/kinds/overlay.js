// Sobreposição: diálogos nativos, popovers, menus, dicas e paleta de comandos.

// Posiciona um painel `popover` abaixo de um gatilho, ou no ponto do clique (menu de contexto).
function positionPanel(panel, trigger, options = {}) {
  const { point = null, gap = 4 } = options;
  const rect = panel.getBoundingClientRect();
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  let left;
  let top;
  if (point) {
    left = point.x;
    top = point.y;
  } else {
    const r = trigger.getBoundingClientRect();
    left = r.left;
    top = r.bottom + gap;
    if (top + rect.height > vh - 8 && r.top - gap - rect.height > 8) top = r.top - gap - rect.height;
  }
  left = Math.max(8, Math.min(left, vw - rect.width - 8));
  top = Math.max(8, Math.min(top, vh - rect.height - 8));
  panel.style.left = `${Math.max(0, left)}px`;
  panel.style.top = `${Math.max(0, top)}px`;
}

// ---------------------------------------------------------------- modal nativo

function applyModalText(el, p) {
  el._title.textContent = p.title || "";
  el._title.hidden = !p.title;
  el._desc.textContent = p.description || "";
  el._desc.hidden = !p.description;
  if (p.title) {
    el.setAttribute("aria-labelledby", el._title.id);
    el.removeAttribute("aria-label");
  } else {
    el.removeAttribute("aria-labelledby");
    el.setAttribute("aria-label", el.classList.contains("ui-sheet") ? "Painel" : "Diálogo");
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
  close.setAttribute("aria-label", "Fechar");
  close.addEventListener("click", () => el.close("close"));
  head.append(titles, close);
  el._title = title;
  el._desc = desc;
  applyModalText(el, p);
  return head;
}

function bindModal(el, onOpen) {
  el.addEventListener("close", () => {
    if (el._syncing) {
      el._syncing = false;
      return;
    }
    UI.emit(el._node.id, "change", false);
  });
  // Clique no fundo: o alvo do clique é o próprio <dialog>.
  el.addEventListener("click", (ev) => {
    if (ev.target === el) el.close("backdrop");
  });
  el._openModal = () => {
    if (el.open) return;
    el.showModal();
    // como o Radix: foco no primeiro controle do conteúdo, não no X do cabeçalho (autofocus explícito ganha)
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

function syncModalText(el, node) {
  applyModalText(el, node.p);
}

UI.kind("dialog", {
  create(node) {
    const el = UI.h("dialog", "ui-modal");
    el.append(buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    return el;
  },
  update(el, prop, value, node) {
    if (prop === "open") {
      el._syncOpen(!!value);
      return true;
    }
    if (prop === "title" || prop === "description") {
      syncModalText(el, node);
      return true;
    }
    return false;
  },
  mounted: openOnMount,
});

const SHEET_SIDES = ["right", "left", "top", "bottom"];

UI.kind("sheet", {
  create(node) {
    const p = node.p;
    const el = UI.h("dialog", `ui-modal ui-sheet side-${p.side || "right"}`);
    el.append(buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    return el;
  },
  update(el, prop, value, node) {
    if (prop === "open") {
      el._syncOpen(!!value);
      return true;
    }
    if (prop === "title" || prop === "description") {
      syncModalText(el, node);
      return true;
    }
    if (prop === "side") {
      for (const side of SHEET_SIDES) el.classList.remove(`side-${side}`);
      el.classList.add(`side-${SHEET_SIDES.includes(value) ? value : "right"}`);
      return true;
    }
    return false;
  },
  mounted: openOnMount,
});

const DRAWER_CLOSE_PX = 100; // arrastou mais que isso para baixo: fecha (como o vaul)

// Arrastar a gaveta para baixo pela alça ou pelo cabeçalho; soltar antes do limite volta ao lugar.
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
    const far = ev.clientY - startY > DRAWER_CLOSE_PX;
    reset();
    if (far) el.close("drag");
  });
  el.addEventListener("pointercancel", reset);
}

UI.kind("drawer", {
  create(node) {
    const el = UI.h("dialog", "ui-modal ui-drawer");
    el.append(UI.h("div", "ui-drawer-handle"), buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    dragToClose(el);
    return el;
  },
  update(el, prop, value, node) {
    if (prop === "open") el._syncOpen(!!value);
    else if (prop === "title" || prop === "description") syncModalText(el, node);
    else return false;
    return true;
  },
  mounted: openOnMount,
});

// ---------------------------------------------------------------- Popover

UI.kind("popover", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-popover-wrap");
    const trigger = UI.h("button", `ui-button outline md ui-popover-trigger${p.trigger_text ? "" : " icon-only"}`);
    trigger.type = "button";
    if (p.trigger_icon) trigger.append(UI.icon(p.trigger_icon, 16));
    if (p.trigger_text) trigger.append(UI.h("span", "", p.trigger_text));
    else trigger.setAttribute("aria-label", p.tooltip || "Abrir");
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-expanded", "false");
    const panel = UI.h("div", "ui-popover-panel");
    panel.id = `ui-popover-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", p.trigger_text || "Popover");
    trigger.setAttribute("aria-controls", panel.id);
    trigger.setAttribute("popovertarget", panel.id);
    el.append(trigger, panel);
    el._slot = panel;
    panel.addEventListener("toggle", (ev) => {
      const isOpen = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(isOpen));
      if (!isOpen) return;
      positionPanel(panel, trigger);
      const focusable = panel.querySelector("button, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])");
      focusable?.focus();
    });
    panel.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape") return;
      ev.preventDefault();
      panel.hidePopover();
      trigger.focus();
    });
    return el;
  },
});

// ---------------------------------------------------------------- menus

function renderMenu(panel, host, node) {
  panel.replaceChildren();
  const buttons = [];
  for (const item of node.p.items || []) {
    if (item.sep) {
      const sep = UI.h("div", "ui-menu-sep");
      sep.setAttribute("role", "separator");
      panel.append(sep);
      continue;
    }
    if (item.label != null) {
      panel.append(UI.h("div", "ui-menu-label", item.label));
      continue;
    }
    const btn = UI.h("button", `ui-menu-item${item.destructive ? " destructive" : ""}`);
    btn.type = "button";
    btn.setAttribute("role", "menuitem");
    btn.tabIndex = -1;
    btn.disabled = !!item.disabled;
    if (item.icon) btn.append(UI.icon(item.icon, 14));
    btn.append(UI.h("span", "ui-menu-text", item.text));
    if (item.shortcut) btn.append(UI.h("span", "ui-menu-shortcut", item.shortcut));
    btn.addEventListener("click", () => activateMenu(panel, host, item));
    panel.append(btn);
    buttons.push(btn);
  }
  panel._items = buttons;
}

function activateMenu(panel, host, item) {
  const back = panel._returnFocus || panel._trigger;
  panel.hidePopover();
  back?.focus?.();
  UI.emit(host._node.id, `item:${item.i}`);
}

function menuKeydown(panel, ev) {
  const items = (panel._items || []).filter((b) => !b.disabled);
  if (!items.length) return;
  const index = items.indexOf(document.activeElement);
  let next = null;
  if (ev.key === "ArrowDown") next = index < 0 || index === items.length - 1 ? 0 : index + 1;
  else if (ev.key === "ArrowUp") next = index <= 0 ? items.length - 1 : index - 1;
  else if (ev.key === "Home") next = 0;
  else if (ev.key === "End") next = items.length - 1;
  else if (ev.key === "Escape") {
    ev.preventDefault();
    const back = panel._returnFocus || panel._trigger;
    panel.hidePopover();
    back?.focus?.();
    return;
  } else if (ev.key === "Tab") {
    panel.hidePopover();
    return;
  } else {
    return;
  }
  ev.preventDefault();
  items[next]?.focus();
}

function focusFirstItem(panel) {
  (panel._items || []).find((b) => !b.disabled)?.focus();
}

UI.kind("dropdown-menu", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-menu-wrap");
    const trigger = UI.h("button", `ui-button outline md${p.trigger ? "" : " icon-only"}`);
    trigger.type = "button";
    if (p.trigger_icon) trigger.append(UI.icon(p.trigger_icon, 16));
    if (p.trigger) trigger.append(UI.h("span", "", p.trigger));
    else trigger.setAttribute("aria-label", p.tooltip || "Menu");
    trigger.setAttribute("aria-haspopup", "menu");
    trigger.setAttribute("aria-expanded", "false");
    const panel = UI.h("div", "ui-menu");
    panel.id = `ui-menu-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "menu");
    trigger.setAttribute("aria-controls", panel.id);
    trigger.setAttribute("popovertarget", panel.id);
    el.append(trigger, panel);
    el._trigger = trigger;
    panel._trigger = trigger;
    renderMenu(panel, el, node);
    panel.addEventListener("toggle", (ev) => {
      const isOpen = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(isOpen));
      if (!isOpen) return;
      positionPanel(panel, trigger);
      focusFirstItem(panel);
    });
    panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
    return el;
  },
});

UI.kind("context-menu", {
  create(node) {
    const el = UI.h("div", "ui-context-wrap");
    const area = UI.h("div", "ui-context-area");
    const panel = UI.h("div", "ui-menu");
    panel.id = `ui-menu-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "menu");
    panel._trigger = area;
    el.append(area, panel);
    el._slot = area;
    renderMenu(panel, el, node);
    area.addEventListener("contextmenu", (ev) => {
      ev.preventDefault();
      panel._returnFocus = document.activeElement;
      const point = { x: ev.clientX, y: ev.clientY };
      if (panel.matches(":popover-open")) {
        positionPanel(panel, area, { point });
        focusFirstItem(panel);
      } else {
        el._menuPoint = point;
        panel.showPopover();
      }
    });
    panel.addEventListener("toggle", (ev) => {
      if (ev.newState !== "open") return;
      const point = el._menuPoint;
      el._menuPoint = null;
      positionPanel(panel, area, point ? { point } : {});
      focusFirstItem(panel);
    });
    panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
    return el;
  },
});

// ---------------------------------------------------------------- CommandPalette

function paletteText(value) {
  return String(value).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

// MenuLabel abre um grupo; o grupo (e o título) some quando a busca não deixa nenhum item dele
function paletteGroups(items, query) {
  const groups = [];
  let group = { label: null, items: [] };
  for (const item of items) {
    if (item.label != null) {
      groups.push(group);
      group = { label: item.label, items: [] };
    } else if (!item.sep && (!query || paletteText(item.text).includes(query))) group.items.push(item);
  }
  groups.push(group);
  return groups.filter((g) => g.items.length);
}

function paletteButton(el, item, index) {
  const btn = UI.h("button", `ui-palette-item${item.destructive ? " destructive" : ""}`);
  btn.type = "button";
  btn.id = `ui-palette-${el._node.id}-${item.i}`;
  btn.setAttribute("role", "option");
  btn.setAttribute("aria-selected", String(index === el._active));
  btn.disabled = !!item.disabled;
  if (item.icon) btn.append(UI.icon(item.icon, 16));
  btn.append(UI.h("span", "ui-menu-text", item.text));
  if (item.shortcut) btn.append(UI.h("span", "ui-menu-shortcut", item.shortcut));
  btn.addEventListener("click", () => pickPalette(el, item));
  return btn;
}

function renderPalette(el) {
  const query = paletteText(el._input.value.trim());
  const groups = paletteGroups(el._node.p.items || [], query);
  const filtered = groups.flatMap((g) => g.items);
  el._filtered = filtered;
  el._active = Math.min(el._active, Math.max(0, filtered.length - 1));
  el._list.replaceChildren();
  let index = 0;
  for (const group of groups) {
    const box = UI.h("div", "ui-palette-group");
    box.setAttribute("role", "group");
    if (group.label) {
      const title = UI.h("div", "ui-palette-label", group.label);
      title.id = `ui-palette-${el._node.id}-g${index}`;
      box.setAttribute("aria-labelledby", title.id);
      box.append(title);
    }
    for (const item of group.items) box.append(paletteButton(el, item, index++));
    el._list.append(box);
  }
  el._empty.hidden = filtered.length > 0;
  const activeItem = filtered[el._active];
  if (activeItem) el._input.setAttribute("aria-activedescendant", `ui-palette-${el._node.id}-${activeItem.i}`);
  else el._input.removeAttribute("aria-activedescendant");
  el._list.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
}

/** Teclas como chips: "ctrl+shift+k" → Ctrl Shift K. */
UI.kbd = (keys) => {
  const NAMES = { ctrl: "Ctrl", alt: "Alt", shift: "Shift", meta: "⌘", up: "↑", down: "↓", left: "←", right: "→" };
  const box = UI.h("span", "ui-kbd-group");
  for (const key of String(keys).split("+")) {
    const name = NAMES[key.toLowerCase()] || key.charAt(0).toUpperCase() + key.slice(1);
    box.append(UI.h("kbd", "ui-kbd", name));
  }
  return box;
};

function paletteFooter() {
  const foot = UI.h("div", "ui-palette-footer");
  foot.setAttribute("aria-hidden", "true");
  for (const [keys, text] of [
    ["up+down", "mover"],
    ["Enter", "abrir"],
    ["Esc", "fechar"],
  ]) {
    const hint = UI.h("span", "ui-palette-hint");
    hint.append(UI.kbd(keys), text);
    foot.append(hint);
  }
  return foot;
}

function pickPalette(el, item) {
  if (!item || item.disabled) return;
  UI.emit(el._node.id, `item:${item.i}`);
  el.close("pick");
}

function paletteKey(el, ev) {
  const items = el._filtered || [];
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
    ev.preventDefault();
    if (!items.length) return;
    const delta = ev.key === "ArrowDown" ? 1 : -1;
    el._active = (el._active + delta + items.length) % items.length;
    renderPalette(el);
  } else if (ev.key === "Enter") {
    ev.preventDefault();
    pickPalette(el, items[el._active]);
  } else if (ev.key === "Escape") {
    ev.preventDefault();
    el.close("escape");
  }
}

// Ctrl+K / ⌘K abre a paleta montada, sem a app registrar nada; um `keys={"ctrl+k": ...}` da app tem prioridade.
document.addEventListener("keydown", (ev) => {
  if (ev.key.toLowerCase() !== "k" || !(ev.ctrlKey || ev.metaKey) || ev.altKey || ev.shiftKey) return;
  if (UI.keys.has("ctrl+k") || UI.keys.has("meta+k")) return;
  const palette = document.querySelector("dialog.ui-palette");
  if (!palette || palette.open) return;
  ev.preventDefault();
  UI.emit(palette._node.id, "change", true);
});

UI.kind("command-palette", {
  create(node) {
    const el = UI.h("dialog", "ui-modal ui-palette");
    el.setAttribute("aria-label", node.p.placeholder || "Buscar comandos");
    const search = UI.h("div", "ui-palette-search");
    if (node.p.search_icon) search.append(UI.icon(node.p.search_icon, 16));
    const input = UI.h("input", "ui-palette-input");
    input.type = "text";
    input.placeholder = node.p.placeholder || "Buscar...";
    input.setAttribute("aria-label", node.p.placeholder || "Buscar");
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-expanded", "true");
    input.setAttribute("aria-controls", `ui-palette-list-${node.id}`);
    input.setAttribute("aria-autocomplete", "list");
    search.append(input);
    const list = UI.h("div", "ui-palette-list");
    list.id = `ui-palette-list-${node.id}`;
    list.setAttribute("role", "listbox");
    const empty = UI.h("div", "ui-palette-empty", "Nenhum resultado");
    empty.hidden = true;
    el.append(search, list, empty, paletteFooter());
    el._input = input;
    el._list = list;
    el._empty = empty;
    el._active = 0;
    el._filtered = [];
    bindModal(el, () => {
      input.value = "";
      el._active = 0;
      renderPalette(el);
      input.focus();
    });
    input.addEventListener("input", () => {
      el._active = 0;
      renderPalette(el);
    });
    input.addEventListener("keydown", (ev) => paletteKey(el, ev));
    return el;
  },
  update(el, prop, value) {
    if (prop === "open") {
      el._syncOpen(!!value);
      return true;
    }
    if (prop === "items") {
      renderPalette(el);
      return true;
    }
    if (prop === "placeholder") {
      el._input.placeholder = value || "";
      return true;
    }
    return false;
  },
  mounted: openOnMount,
});

// ---------------------------------------------------------------- Tooltip

UI.kind("tooltip", {
  create(node) {
    const el = UI.h("span", "ui-tooltip-wrap");
    const bubble = UI.h("span", "ui-tooltip-bubble", node.p.text || "");
    bubble.id = `ui-tooltip-${node.id}`;
    bubble.setAttribute("role", "tooltip");
    el.append(bubble);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "text") return false;
    el.querySelector(".ui-tooltip-bubble").textContent = value ?? "";
    return true;
  },
  mounted(el) {
    const bubble = el.querySelector(".ui-tooltip-bubble");
    const target = [...el.children].find((child) => child !== bubble);
    const focusable = target?.matches?.("button,a,input,select,textarea,[tabindex]")
      ? target
      : target?.querySelector?.("button,a,input,select,textarea,[tabindex]");
    if (!focusable || !bubble) return;
    const ids = new Set((focusable.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean));
    ids.add(bubble.id);
    focusable.setAttribute("aria-describedby", [...ids].join(" "));
  },
});

// ---------------------------------------------------------------- HoverCard

UI.kind("hovercard-content", {
  create(node) {
    const el = UI.h("div", "ui-hovercard-content");
    el.id = `ui-hovercard-${node.id}`;
    el.setAttribute("popover", "manual");
    el.setAttribute("role", "dialog");
    return el;
  },
});

// Abre e fecha com atraso, como o Radix: passar o mouse de ardor não pisca o cartão.
UI.kind("hovercard", {
  create() {
    const el = UI.h("span", "ui-hovercard");
    let timer = null;
    const panel = () => el.querySelector(":scope > .ui-hovercard-content");
    const trigger = () => [...el.children].find((c) => !c.classList.contains("ui-hovercard-content"));
    const later = (open) => {
      clearTimeout(timer);
      const p = el._node.p;
      timer = setTimeout(() => toggleHoverCard(panel(), trigger(), open), (open ? p.open_delay : p.close_delay) * 1000);
    };
    el.addEventListener("mouseenter", () => later(true));
    el.addEventListener("mouseleave", () => later(false));
    el.addEventListener("focusin", () => later(true));
    el.addEventListener("focusout", (ev) => !el.contains(ev.relatedTarget) && later(false));
    el.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape" || !panel()?.matches(":popover-open")) return;
      clearTimeout(timer);
      toggleHoverCard(panel(), trigger(), false);
    });
    return el;
  },
});

function toggleHoverCard(panel, trigger, open) {
  if (!panel || open === panel.matches(":popover-open")) return;
  if (!open) {
    panel.hidePopover();
    return;
  }
  panel.showPopover();
  positionPanel(panel, trigger);
}

// ---------------------------------------------------------------- Menubar

// Um gatilho por menu (`role=menubar`, foco itinerante): só um fica no Tab, as setas andam entre eles.
UI.kind("menubar", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-menubar");
    el.setAttribute("role", "menubar");
    el.setAttribute("aria-label", node.p.label || "Menu");
    el._menus = (node.p.menus || []).map((menu, m) => menubarMenu(el, node, menu, m));
    return el;
  },
});

function menubarMenu(el, node, menu, m) {
  const trigger = UI.h("button", "ui-menubar-trigger", menu.label);
  trigger.type = "button";
  trigger.tabIndex = m === 0 ? 0 : -1;
  trigger.setAttribute("role", "menuitem");
  trigger.setAttribute("aria-haspopup", "menu");
  trigger.setAttribute("aria-expanded", "false");
  const panel = UI.h("div", "ui-menu");
  panel.id = `ui-menubar-${node.id}-${m}`;
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.setAttribute("aria-label", menu.label);
  panel._trigger = trigger;
  trigger.setAttribute("aria-controls", panel.id);
  trigger.setAttribute("popovertarget", panel.id);
  renderMenu(panel, el, { p: { items: menu.items } });
  el.append(trigger, panel);
  panel.addEventListener("toggle", (ev) => {
    const isOpen = ev.newState === "open";
    trigger.setAttribute("aria-expanded", String(isOpen));
    trigger.classList.toggle("open", isOpen);
    if (!isOpen) return;
    positionPanel(panel, trigger);
    focusFirstItem(panel);
  });
  // com um menu aberto, passar o mouse noutro gatilho troca de menu (como numa barra de menus nativa)
  trigger.addEventListener("pointerenter", () => {
    if (el._menus.some((x) => x.panel !== panel && x.panel.matches(":popover-open"))) panel.showPopover();
  });
  trigger.addEventListener("keydown", (ev) => menubarTriggerKey(el, m, ev));
  panel.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") {
      ev.preventDefault();
      menubarOpen(el, m + (ev.key === "ArrowRight" ? 1 : -1));
    } else menuKeydown(panel, ev);
  });
  return { trigger, panel };
}

function menubarIndex(el, m) {
  return (m + el._menus.length) % el._menus.length;
}

function menubarFocus(el, m) {
  const next = menubarIndex(el, m);
  el._menus.forEach((x, i) => {
    x.trigger.tabIndex = i === next ? 0 : -1;
  });
  el._menus[next].trigger.focus();
  return next;
}

function menubarOpen(el, m) {
  el._menus[menubarFocus(el, m)].panel.showPopover();
}

function menubarTriggerKey(el, m, ev) {
  if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") menubarFocus(el, m + (ev.key === "ArrowRight" ? 1 : -1));
  else if (ev.key === "ArrowDown") menubarOpen(el, m);
  else if (ev.key === "Home") menubarFocus(el, 0);
  else if (ev.key === "End") menubarFocus(el, -1);
  else return;
  ev.preventDefault();
}
