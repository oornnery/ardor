// Layout: tabs, collapsible, accordion e separator.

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
  if (el._value !== undefined && el._value !== value) UI.replay(el._panel); // troca de aba: o conteúdo entra em fade
  el._value = value;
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

UI.kind("accordion", {
  create() {
    const el = UI.h("div", "ui-accordion");
    // `single`: ao abrir uma seção, fecha as outras (toggle não borbulha: captura)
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
    if (!!value !== labeled) return false; // troca <hr> por <div> (ou vice-versa)
    const span = el.querySelector(".ui-separator-label");
    if (span) span.textContent = value ?? "";
    return true;
  },
});
