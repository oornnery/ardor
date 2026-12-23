// Overlay: popover, menus, tips, hovercard and menubar.

/** The shortcut on the right of a menu or palette item, with the keys separated. */
function menuShortcut(keys) {
  const box = UI.h("span", "ui-menu-shortcut");
  box.append(UI.kbd(keys));
  return box;
}

// Positions a `popover` panel next to the trigger (`side`: side; `align`: start, center or end along it),
// or at the click point (context menu). With no room on the requested side, flips to the opposite.
function positionPanel(panel, trigger, options = {}) {
  const { point = null, gap = 4, side = "bottom", align = "start", shift = 0 } = options;
  const rect = { width: panel.offsetWidth, height: panel.offsetHeight }; // without the enter zoom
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
    // [position on the requested side, position on the opposite side, window limit on that axis]
    const across = (before, after, own, limit) => {
      const [want, other] =
        side === "top" || side === "left" ? [before - gap - own, after + gap] : [after + gap, before - gap - own];
      const fits = (at) => at >= 8 && at + own <= limit - 8;
      return fits(want) || !fits(other) ? want : other;
    };
    if (side === "left" || side === "right") {
      left = across(r.left, r.right, rect.width, vw);
      top = along(r.top, r.height, rect.height) + shift;
    } else {
      left = along(r.left, r.width, rect.width) + shift;
      top = across(r.top, r.bottom, rect.height, vh);
    }
  }
  left = Math.max(8, Math.min(left, vw - rect.width - 8));
  top = Math.max(8, Math.min(top, vh - rect.height - 8));
  panel.style.left = `${Math.max(0, left)}px`;
  panel.style.top = `${Math.max(0, top)}px`;
}

// Keeps an open panel beside its trigger: the page around may still be laying out when it opens (a side panel
// arriving, a theme change) and the panel's own content may grow.
function followTrigger(panel, trigger, options) {
  let seen = "";
  const step = () => {
    if (!panel.isConnected || !panel.matches(":popover-open")) return;
    const r = trigger.getBoundingClientRect();
    const now = `${r.left},${r.top},${r.width},${r.height},${panel.offsetWidth},${panel.offsetHeight}`;
    if (now !== seen) positionPanel(panel, trigger, options());
    seen = now;
    requestAnimationFrame(step);
  };
  step();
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
    else trigger.setAttribute("aria-label", p.tooltip || UI.t("common.open"));
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-expanded", "false");
    const panel = UI.h("div", "ui-popover-panel");
    panel.id = `ui-popover-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", p.trigger_text || UI.t("popover.label"));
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
      followTrigger(panel, trigger, () => ({ side: el._node?.p.side, align: el._node?.p.align }));
      const focusable = panel.querySelector("button, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])");
      focusable?.focus();
    });
    panel.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape") return;
      ev.preventDefault();
      panel.hidePopover();
      trigger.focus();
    });
    // opened by the app (open=): waits for the trigger to enter the page to position
    if (p.open) requestAnimationFrame(() => panel.isConnected && panel.showPopover());
    return el;
  },
  update(el, prop, value, node) {
    // icon-only: the name follows the tooltip; `title` comes from the common props
    if (prop === "tooltip" && !node.p.trigger_text)
      el.firstChild.setAttribute("aria-label", value || UI.t("common.open"));
    const label = el.firstChild.querySelector(":scope > span");
    if (prop === "trigger_text" && label && value) {
      // "Filter" becomes "Filter · 1": the open panel must stay open, so the text changes in place
      label.textContent = value;
      el._slot.setAttribute("aria-label", value);
      return true;
    }
    if (prop !== "open") return false;
    const panel = el._slot;
    if (value !== panel.matches(":popover-open")) value ? panel.showPopover() : panel.hidePopover();
    return true;
  },
});

// ---------------------------------------------------------------- menus

const RADIO_DOT = '<circle cx="12" cy="12" r="5" fill="currentColor"/>';
const SUB_OPEN_DELAY = 100; // ms with the mouse on the item before opening the submenu
const SUB_CLOSE_DELAY = 150; // ms before closing the submenu when moving to another item (leaves time to reach it)
const SUB_GRACE_MS = 300; // ms the pointer has to reach the submenu while crossing other items
const SUB_GRACE_PX = 8; // slack above and below the submenu in the tolerance zone
const MENU_ROLES = { check: "menuitemcheckbox", radio: "menuitemradio" };

function menuButton(panel, host, item, root) {
  const btn = UI.h("button", `ui-menu-item${item.destructive ? " destructive" : ""}`);
  btn.type = "button";
  btn.setAttribute("role", MENU_ROLES[item.mode] || "menuitem");
  btn.tabIndex = -1;
  btn.disabled = !!item.disabled;
  btn.dataset.item = item.i;
  if (item.mode) {
    const mark = UI.h("span", "ui-menu-mark");
    mark.append(UI.icon(item.mode === "radio" ? RADIO_DOT : UI.ICONS.check, 14));
    btn.append(mark);
    btn.setAttribute("aria-checked", String(!!item.checked));
  }
  if (item.icon) btn.append(UI.icon(item.icon, 14));
  btn.append(UI.h("span", "ui-menu-text", item.text));
  if (item.shortcut) btn.append(menuShortcut(item.shortcut));
  btn.addEventListener("pointerenter", (ev) => menuHover(panel, btn, item, ev));
  btn.addEventListener("pointermove", (ev) => {
    panel._lastPoint = { x: ev.clientX, y: ev.clientY };
  });
  if (item.sub) menuSub(panel, host, btn, item, root);
  else btn.addEventListener("click", () => menuClick(panel, host, btn, item));
  return btn;
}

function renderMenu(panel, host, node, root = null) {
  panel.replaceChildren();
  const buttons = [];
  for (const item of node.p.items || []) {
    if (item.sep) {
      const sep = UI.h("div", "ui-menu-sep");
      sep.setAttribute("role", "separator");
      panel.append(sep);
    } else if (item.label != null) panel.append(UI.h("div", "ui-menu-label", item.label));
    else {
      const btn = menuButton(panel, host, item, root || panel);
      panel.append(btn);
      buttons.push(btn);
      if (btn._sub) panel.append(btn._sub);
    }
  }
  panel._items = buttons;
  panel._shape = menuShape(node.p.items);
}

// the shape of the items without the checked state: if only that changed, just update the ✓ in place
const menuShape = (items) => JSON.stringify(items, (key, value) => (key === "checked" ? undefined : value));

function syncMenu(panel, host, items) {
  if (panel._shape !== menuShape(items)) {
    renderMenu(panel, host, { p: { items } });
    return;
  }
  const walk = (list) => {
    for (const item of list || []) {
      if (item.mode)
        panel.querySelector(`[data-item="${item.i}"]`)?.setAttribute("aria-checked", String(!!item.checked));
      if (item.sub) walk(item.sub);
    }
  };
  walk(items);
}

function menuClick(panel, host, btn, item) {
  if (!item.mode) return activateMenu(panel, host, item);
  // check and choose do not close the menu; the new state comes back from Python
  const data = item.mode === "check" ? btn.getAttribute("aria-checked") !== "true" : undefined;
  UI.emit(host._node.id, `item:${item.i}`, data);
}

function activateMenu(panel, host, item) {
  const root = panel._root || panel;
  const back = root._returnFocus || root._trigger;
  root.hidePopover();
  back?.focus?.();
  UI.emit(host._node.id, `item:${item.i}`);
}

// Is the pointer heading to the open submenu? Inside the triangle between the last point and the submenu edge.
function towardSub(panel, ev) {
  const from = panel._lastPoint;
  const sub = panel._openSub;
  if (!from || !sub) return false;
  const r = sub.getBoundingClientRect();
  const x = r.left > from.x ? r.left : r.right; // submenu edge facing the pointer
  const side = (ay, by) => (x - from.x) * (ev.clientY - ay) - (by - ay) * (ev.clientX - from.x);
  const moving = Math.abs(ev.clientX - from.x) > 0 && Math.sign(ev.clientX - from.x) === Math.sign(x - from.x);
  return moving && side(from.y, r.top - SUB_GRACE_PX) >= 0 !== side(from.y, r.bottom + SUB_GRACE_PX) >= 0;
}

// Root panel closed: no submenu timer may open anything afterward.
function menuClosed(panel) {
  clearTimeout(panel._subTimer);
  panel._lastPoint = null;
}

function menuHover(panel, btn, item, ev) {
  clearTimeout(panel._subTimer);
  const open = item.sub && !item.disabled;
  if (!open && !panel._openSub) return;
  if (btn._sub !== panel._openSub && towardSub(panel, ev)) {
    // on the way to the submenu: waits for the pointer to arrive; if it stops here, this item counts
    panel._subTimer = setTimeout(() => menuHover(panel, btn, item, { clientX: NaN, clientY: NaN }), SUB_GRACE_MS);
    return;
  }
  if (!open || btn._sub !== panel._openSub)
    panel._subTimer = setTimeout(
      () => (open ? menuSubOpen(panel, btn, false) : panel._openSub?.hidePopover()),
      open ? SUB_OPEN_DELAY : SUB_CLOSE_DELAY,
    );
}

function menuSubOpen(panel, btn, focus) {
  const sub = btn._sub;
  if (panel._openSub && panel._openSub !== sub) panel._openSub.hidePopover();
  sub._focus = focus;
  if (sub.matches(":popover-open")) focus && focusFirstItem(sub);
  else sub.showPopover();
  panel._openSub = sub;
}

function menuSub(panel, host, btn, item, root) {
  const sub = UI.h("div", "ui-menu");
  sub.setAttribute("popover", "auto"); // inside the parent panel: opening the submenu does not close the parent
  sub.setAttribute("role", "menu");
  sub._trigger = btn;
  sub._root = root;
  btn._sub = sub;
  btn.setAttribute("aria-haspopup", "menu");
  btn.setAttribute("aria-expanded", "false");
  btn.append(UI.glyph("span", "ui-menu-chevron", "right", 14));
  renderMenu(sub, host, { p: { items: item.sub } }, root);
  btn.addEventListener("click", () => menuSubOpen(panel, btn, true));
  btn.addEventListener("keydown", (ev) => {
    if (ev.key !== "ArrowRight") return;
    ev.preventDefault();
    ev.stopPropagation(); // the menubar would use the arrow to switch menus
    menuSubOpen(panel, btn, true);
  });
  sub.addEventListener("pointerenter", () => clearTimeout(panel._subTimer));
  sub.addEventListener("keydown", (ev) => {
    ev.stopPropagation(); // the parent panel must not handle the submenu's keys
    if (ev.key !== "ArrowLeft") return menuKeydown(sub, ev);
    ev.preventDefault();
    sub.hidePopover();
    btn.focus();
  });
  sub.addEventListener("toggle", (ev) => {
    const open = ev.newState === "open";
    btn.setAttribute("aria-expanded", String(open));
    if (!open) {
      if (panel._openSub === sub) panel._openSub = null;
      return;
    }
    positionPanel(sub, btn, { side: "right", gap: 2, shift: -5 }); // -5: the panel border and breathing room
    if (sub._focus) focusFirstItem(sub);
  });
}

// Typing a letter focuses the next item that starts with it (wraps to the first after the last).
function menuTypeahead(items, index, key) {
  const label = (btn) => btn.querySelector(".ui-menu-text")?.textContent.trim().toLowerCase() ?? "";
  for (let step = 1; step <= items.length; step++) {
    const at = (index + step) % items.length;
    if (label(items[at]).startsWith(key.toLowerCase())) return at;
  }
  return -1;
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
    (panel._root || panel).hidePopover();
    return;
  } else if (ev.key.length === 1 && ev.key !== " " && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
    if (ev.target.matches?.("input, textarea")) return; // the letter belongs to the field inside the panel
    next = menuTypeahead(items, index, ev.key);
    if (next < 0) return;
  } else {
    return;
  }
  ev.preventDefault();
  items[next]?.focus();
}

function focusFirstItem(panel) {
  (panel._items || []).find((b) => !b.disabled)?.focus();
}

// New items (a ✓ that changes): updates in place, without closing the open menu.
function menuUpdate(el, prop, value) {
  if (prop !== "items") return false;
  syncMenu(el._panel, el, value);
  return true;
}

/** Wires a button to the menu panel it opens: ARIA, position (`place()` gives the side and align), focus and keys. */
function menuPanel(panel, trigger, place) {
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel._trigger = trigger;
  trigger.setAttribute("aria-haspopup", "menu");
  trigger.setAttribute("aria-expanded", "false");
  trigger.setAttribute("aria-controls", panel.id);
  trigger.setAttribute("popovertarget", panel.id);
  panel.addEventListener("toggle", (ev) => {
    const isOpen = ev.newState === "open";
    trigger.setAttribute("aria-expanded", String(isOpen));
    if (!isOpen) return menuClosed(panel);
    positionPanel(panel, trigger, place());
    focusFirstItem(panel);
  });
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
}

UI.kind("dropdown-menu", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-menu-wrap");
    const trigger = UI.h(
      "button",
      `ui-button ${p.variant || "outline"} ${p.size || "md"}${p.trigger ? "" : " icon-only"}`,
    );
    trigger.type = "button";
    if (p.trigger_icon) trigger.append(UI.icon(p.trigger_icon, 16));
    if (p.trigger) trigger.append(UI.h("span", "", p.trigger));
    else trigger.setAttribute("aria-label", p.tooltip || UI.t("menu.label"));
    const panel = UI.h("div", "ui-menu");
    panel.id = `ui-menu-${node.id}`;
    menuPanel(panel, trigger, () => ({ side: el._node?.p.side, align: el._node?.p.align }));
    el.append(trigger, panel);
    el._trigger = trigger;
    el._panel = panel;
    renderMenu(panel, el, node);
    return el;
  },
  update(el, prop, value, node) {
    // icon-only: the name follows the tooltip; `title` comes from the common props
    if (prop === "tooltip" && !node.p.trigger) el._trigger.setAttribute("aria-label", value || UI.t("menu.label"));
    return menuUpdate(el, prop, value);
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
    el._panel = panel;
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
      if (ev.newState !== "open") return menuClosed(panel);
      const point = el._menuPoint;
      el._menuPoint = null;
      positionPanel(panel, area, point ? { point } : {});
      focusFirstItem(panel);
    });
    panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
    return el;
  },
  update: menuUpdate,
});

// ---------------------------------------------------------------- Tooltip

const TIP_GAP = 6;

// Opens after `delay` on mouse hover, at once on keyboard focus; closes on leave, click, scroll or Esc.
function tooltipEvents(el, bubble) {
  let timer = null;
  const isOpen = () => bubble.matches(":popover-open");
  const hide = () => {
    clearTimeout(timer);
    if (isOpen()) bubble.hidePopover();
  };
  const show = () => {
    clearTimeout(timer);
    if (isOpen()) return;
    const p = el._node.p;
    bubble.showPopover();
    positionPanel(bubble, el, { side: p.side, align: p.align, gap: TIP_GAP });
  };
  const onKey = (ev) => ev.key === "Escape" && hide();
  bubble.addEventListener("toggle", (ev) => {
    const method = ev.newState === "open" ? "addEventListener" : "removeEventListener";
    document[method]("keydown", onKey);
    window[method]("scroll", hide, true);
  });
  el.addEventListener("pointerenter", () => {
    clearTimeout(timer);
    timer = setTimeout(show, (el._node.p.delay ?? 0.3) * 1000);
  });
  el.addEventListener("pointerleave", hide);
  el.addEventListener("pointerdown", hide);
  el.addEventListener("focusin", (ev) => ev.target.matches(":focus-visible") && show());
  el.addEventListener("focusout", hide);
}

UI.kind("tooltip", {
  create(node) {
    const el = UI.h("span", "ui-tip");
    const bubble = UI.h("span", "ui-tip-bubble", node.p.text || "");
    bubble.id = `ui-tooltip-${node.id}`;
    bubble.setAttribute("role", "tooltip");
    bubble.setAttribute("popover", "manual");
    el.append(bubble);
    tooltipEvents(el, bubble);
    return el;
  },
  update(el, prop, value) {
    if (prop === "text") el.querySelector(".ui-tip-bubble").textContent = value ?? "";
    else if (!["side", "align", "delay"].includes(prop)) return false; // read at open time
    return true;
  },
  mounted(el) {
    const bubble = el.querySelector(".ui-tip-bubble");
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

// Opens and closes with a delay, like Radix: moving the mouse across ardor does not flash the card.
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

// One trigger per menu (`role=menubar`, roving focus): only one is in the Tab order, the arrows move between them.
UI.kind("menubar", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-menubar");
    el.setAttribute("role", "menubar");
    el.setAttribute("aria-label", node.p.label || UI.t("menu.label"));
    el._menus = (node.p.menus || []).map((menu, m) => menubarMenu(el, node, menu, m));
    return el;
  },
  update(el, prop, value) {
    const same =
      value.length === el._menus.length && value.every((menu, m) => menu.label === el._menus[m].trigger.textContent);
    if (prop !== "menus" || !same) return false;
    for (const [m, menu] of value.entries()) syncMenu(el._menus[m].panel, el, menu.items);
    return true;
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
    if (!isOpen) return menuClosed(panel);
    positionPanel(panel, trigger);
    focusFirstItem(panel);
  });
  // with a menu open, hovering another trigger switches menus (as in a native menu bar)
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
