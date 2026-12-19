// Sobreposição: popover, menus, dicas, hovercard e menubar.

/** O atalho à direita de um item de menu ou da paleta, com as teclas separadas. */
function menuShortcut(keys) {
  const box = UI.h("span", "ui-menu-shortcut");
  box.append(UI.kbd(keys));
  return box;
}

// Posiciona um painel `popover` junto ao gatilho (`side`: lado; `align`: start, center ou end ao longo dele),
// ou no ponto do clique (menu de contexto). Sem espaço no lado pedido, vira para o oposto.
function positionPanel(panel, trigger, options = {}) {
  const { point = null, gap = 4, side = "bottom", align = "start" } = options;
  const rect = { width: panel.offsetWidth, height: panel.offsetHeight }; // sem o zoom de entrada
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  let left;
  let top;
  if (point) {
    left = point.x;
    top = point.y;
  } else {
    const r = trigger.getBoundingClientRect();
    const along = (start, size, own) =>
      start + (align === "center" ? (size - own) / 2 : align === "end" ? size - own : 0);
    // [posição no lado pedido, posição no lado oposto, limite da janela nesse eixo]
    const across = (before, after, own, limit) => {
      const [want, other] =
        side === "top" || side === "left" ? [before - gap - own, after + gap] : [after + gap, before - gap - own];
      const fits = (at) => at >= 8 && at + own <= limit - 8;
      return fits(want) || !fits(other) ? want : other;
    };
    if (side === "left" || side === "right") {
      left = across(r.left, r.right, rect.width, vw);
      top = along(r.top, r.height, rect.height);
    } else {
      left = along(r.left, r.width, rect.width);
      top = across(r.top, r.bottom, rect.height, vh);
    }
  }
  left = Math.max(8, Math.min(left, vw - rect.width - 8));
  top = Math.max(8, Math.min(top, vh - rect.height - 8));
  panel.style.left = `${Math.max(0, left)}px`;
  panel.style.top = `${Math.max(0, top)}px`;
}

// ---------------------------------------------------------------- Popover

UI.kind("popover", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-popover-wrap");
    const trigger = UI.h(
      "button",
      `ui-button ${p.variant} ${p.size} ui-popover-trigger${p.trigger_text ? "" : " icon-only"}`,
    );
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
      if (el._node && el._node.p.open !== undefined && el._node.p.open !== isOpen)
        UI.emit(el._node.id, "change", isOpen);
      if (!isOpen) return;
      positionPanel(panel, trigger, { side: el._node?.p.side, align: el._node?.p.align });
      const focusable = panel.querySelector("button, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])");
      focusable?.focus();
    });
    panel.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape") return;
      ev.preventDefault();
      panel.hidePopover();
      trigger.focus();
    });
    // aberto pela app (open=): espera o gatilho entrar na página para posicionar
    if (p.open) requestAnimationFrame(() => panel.isConnected && panel.showPopover());
    return el;
  },
  update(el, prop, value) {
    if (prop !== "open") return false;
    const panel = el._slot;
    if (value !== panel.matches(":popover-open")) value ? panel.showPopover() : panel.hidePopover();
    return true;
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
    if (item.shortcut) btn.append(menuShortcut(item.shortcut));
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
      positionPanel(panel, trigger, { side: el._node?.p.side, align: el._node?.p.align });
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

// ---------------------------------------------------------------- Tooltip

UI.kind("tooltip", {
  create(node) {
    const el = UI.h("span", `ui-tooltip-wrap ${node.p.side || "top"}`);
    const bubble = UI.h("span", "ui-tooltip-bubble", node.p.text || "");
    bubble.id = `ui-tooltip-${node.id}`;
    bubble.setAttribute("role", "tooltip");
    el.append(bubble);
    return el;
  },
  update(el, prop, value) {
    if (prop === "side") el.className = `ui-tooltip-wrap ${value || "top"}`;
    else if (prop === "text") el.querySelector(".ui-tooltip-bubble").textContent = value ?? "";
    else return false;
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
