// Layout: tabs, collapsible, accordion and separator.

// ---------------------------------------------------------------- Tabs

function renderTabButtons(el, node) {
  const p = node.p;
  const tabs = p.tabs || [];
  el._tablist.replaceChildren();
  el._tablist.setAttribute("aria-label", p.label || UI.t("tabs.label"));
  tabs.forEach(([id, label, opts], index) => {
    const btn = UI.h("button", "ui-tab");
    if (opts?.icon) btn.append(UI.icon(opts.icon, 16));
    btn.append(label);
    btn.disabled = !!opts?.disabled;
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

const TABS_RING = 4; // px beside a tab: 3 for its focus ring and 1 because the scroll stops at whole pixels

/** Scrolls the list alone (`scrollIntoView` would move the page too) until the tab is whole in it. */
function tabsReveal(el) {
  requestAnimationFrame(() => {
    const list = el._tablist;
    const btn = list.querySelector('[aria-selected="true"]'); // now: a patch may have drawn the buttons again
    if (!btn) return;
    const [box, tab] = [list.getBoundingClientRect(), btn.getBoundingClientRect()];
    const [left, right] = [box.left + TABS_RING, box.right - TABS_RING];
    if (tab.left < left) list.scrollLeft -= left - tab.left;
    else if (tab.right > right) list.scrollLeft += tab.right - right;
  });
}

function syncTabs(el, node) {
  const value = String(node.p.value ?? "");
  if (el._value !== undefined && el._value !== value) UI.replay(el._panel); // tab switch: the content fades in
  el._value = value;
  const buttons = [...el._tablist.querySelectorAll('[role="tab"]')];
  let active = null;
  buttons.forEach((btn, index) => {
    const selected = String((el._tabIds || [])[index] ?? "") === value;
    btn.setAttribute("aria-selected", String(selected));
    btn.tabIndex = selected ? 0 : -1;
    if (selected) active = btn;
  });
  // a new badge leaves the scroll where the person put it; a value may come before the tab it names
  if (active && el._revealed !== value) {
    el._revealed = value;
    tabsReveal(el);
  }
  const first = buttons.find((b) => !b.disabled);
  if (!active && first) {
    first.tabIndex = 0;
    active = first;
  }
  if (active) el._panel.setAttribute("aria-labelledby", active.id);
  else el._panel.removeAttribute("aria-labelledby");
}

// The enabled tab closest to `from` in direction `step` (wraps around); -1 if there is none.
function nextEnabledTab(buttons, from, step) {
  for (let i = 1; i <= buttons.length; i++) {
    const at = (from + step * i + buttons.length * i) % buttons.length;
    if (!buttons[at].disabled) return at;
  }
  return -1;
}

function tabsKeys(el, ev) {
  const vertical = el._node.p.orientation === "vertical";
  const [back, forward] = vertical ? ["ArrowUp", "ArrowDown"] : ["ArrowLeft", "ArrowRight"];
  if (![back, forward, "Home", "End"].includes(ev.key)) return;
  const buttons = [...el._tablist.querySelectorAll('[role="tab"]')];
  if (!buttons.length) return;
  const current = Math.max(
    buttons.indexOf(document.activeElement),
    buttons.findIndex((b) => b.tabIndex === 0),
  );
  let next = current;
  if (ev.key === forward) next = nextEnabledTab(buttons, current, 1);
  else if (ev.key === back) next = nextEnabledTab(buttons, current, -1);
  else if (ev.key === "Home") next = nextEnabledTab(buttons, -1, 1);
  else if (ev.key === "End") next = nextEnabledTab(buttons, buttons.length, -1);
  ev.preventDefault();
  if (next < 0) return;
  buttons[next].focus();
  if (buttons[next].getAttribute("aria-selected") !== "true") UI.emit(el._node.id, "change", el._tabIds[next]);
}

function tabsLook(el, p) {
  el.classList.toggle("vertical", p.orientation === "vertical");
  el.classList.toggle("line", p.variant === "line");
  el._tablist.setAttribute("aria-orientation", p.orientation === "vertical" ? "vertical" : "horizontal");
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
    tabsLook(el, node.p);
    renderTabButtons(el, node);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "value") {
      syncTabs(el, node);
      return true;
    }
    if (prop === "orientation" || prop === "variant") {
      tabsLook(el, node.p);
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

UI.kind("accordion", {
  create() {
    const el = UI.h("div", "ui-accordion");
    // `single`: opening a section closes the others (toggle does not bubble: capture)
    el.addEventListener(
      "toggle",
      (ev) => {
        if (!el._node?.p.single || !ev.target.open || ev.target.parentElement !== el) return;
        for (const d of el.querySelectorAll(":scope > details[open]")) if (d !== ev.target) d.open = false;
      },
      true,
    );
    return el;
  },
  update: (_el, prop) => prop === "single",
});

// ---------------------------------------------------------------- Separator

UI.kind("separator", {
  leaf: true,
  create(node) {
    if (node.p.orientation === "vertical") {
      const hr = UI.h("hr", "ui-separator vertical");
      hr.setAttribute("aria-orientation", "vertical");
      return hr;
    }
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
    if (!!value !== labeled) return false; // swaps <hr> for <div> (or vice versa)
    const span = el.querySelector(".ui-separator-label");
    if (span) span.textContent = value ?? "";
    return true;
  },
});
