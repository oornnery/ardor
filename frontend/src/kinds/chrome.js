// Moldura do app: busca do cabeçalho, botão flutuante, lista de atalhos e painel de aparência.

UI.kind("theme-toggle", {
  leaf: true,
  create(node) {
    const el = UI.h("button", "ui-button ghost md icon-only ui-theme-toggle");
    el.type = "button";
    el.setAttribute("aria-label", "Trocar tema claro e escuro");
    el.title = "Trocar tema";
    // os dois ícones ficam no botão; o CSS mostra o certo para o tema atual
    const moon = UI.h("span", "ui-theme-moon");
    moon.append(UI.icon(node.p.moon, 16));
    const sun = UI.h("span", "ui-theme-sun");
    sun.append(UI.icon(node.p.sun, 16));
    el.append(moon, sun);
    el.addEventListener("click", () => {
      const mode = document.documentElement.classList.contains("dark") ? "light" : "dark";
      UI.setTheme(mode);
      UI.emit(el._node.id, "change", mode);
    });
    return el;
  },
});

UI.kind("search-button", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("button", "ui-search-button");
    el.type = "button";
    el.setAttribute("aria-label", `${p.text} (${p.shortcut})`);
    if (p.search_icon) el.append(UI.icon(p.search_icon, 14));
    el.append(UI.h("span", "ui-search-button-text", p.text), UI.kbd(p.shortcut));
    el.addEventListener("click", () => {
      if ((el._node.on || []).includes("click")) return UI.emit(el._node.id, "click");
      // sem handler: abre a CommandPalette montada, como o Ctrl+K
      const palette = document.querySelector("dialog.ui-palette");
      if (palette && !palette.open) UI.emit(palette._node.id, "change", true);
    });
    return el;
  },
});

UI.kind("fab", {
  leaf: true,
  create(node) {
    const el = UI.h("button", "ui-fab");
    el.type = "button";
    el.setAttribute("aria-label", node.p.label);
    el.title = node.p.label;
    el.append(UI.icon(node.p.icon, 18));
    el.addEventListener("click", () => UI.emit(el._node.id, "click"));
    return el;
  },
});

UI.kind("shortcuts", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-shortcuts");
    for (const group of node.p.groups || []) {
      const box = UI.h("section", "ui-shortcuts-group");
      box.append(UI.h("h3", "ui-shortcuts-title", group.title));
      const list = UI.h("dl", "ui-shortcuts-list");
      for (const [keys, text] of group.keys) {
        const row = UI.h("div", "ui-shortcuts-row");
        const term = UI.h("dt");
        term.append(UI.kbd(keys));
        row.append(term, UI.h("dd", "", text));
        list.append(row);
      }
      box.append(list);
      el.append(box);
    }
    return el;
  },
});

// ---------------------------------------------------------------- Appearance

const LOOK_FIELDS = ["mode", "base", "accent", "radius", "scale", "motion"];

function lookSection(el, title, field, options) {
  const box = UI.h("div", "ui-look-section");
  const label = UI.h("div", "ui-look-label", title);
  label.id = `ui-look-${el._id}-${field}`;
  const grid = UI.h("div", `ui-look-grid ${field}`);
  grid.setAttribute("role", "group");
  grid.setAttribute("aria-labelledby", label.id);
  for (const [value, text, extra] of options) {
    const btn = UI.h("button", "ui-look-option");
    btn.type = "button";
    btn.dataset.field = field;
    btn._value = value;
    if (field === "mode") btn.append(UI.icon(extra, 14));
    else if (extra) {
      const dot = UI.h("span", "ui-look-swatch");
      dot.style.background = extra;
      btn.append(dot);
    }
    btn.append(String(text));
    btn.addEventListener("click", () => lookPick(el, field, value));
    grid.append(btn);
  }
  box.append(label, grid);
  return box;
}

function lookPick(el, field, value) {
  const p = el._node.p;
  const next = Object.fromEntries(LOOK_FIELDS.map((name) => [name, p[name]]));
  next[field] = value;
  UI.emit(el._node.id, "change", next);
}

function lookPaint(el, p) {
  for (const btn of el.querySelectorAll(".ui-look-option")) {
    btn.setAttribute("aria-pressed", String(p[btn.dataset.field] === btn._value));
  }
  el._motion.setAttribute("aria-checked", String(!!p.motion));
  setStyle("ardor-look", p.css);
  // escala e raio mudam o tamanho do painel aberto: reposiciona para não vazar da tela
  const panel = el.closest(".ui-popover-panel:popover-open");
  if (panel) positionPanel(panel, panel.previousElementSibling);
  UI.setTheme(p.mode);
}

UI.kind("appearance", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-appearance");
    el._id = node.id; // el._node só existe depois do create
    if (p.heading !== false)
      el.append(UI.h("div", "ui-look-title", "Aparência"), UI.h("p", "ui-look-desc", "Aplica na hora."));
    el.append(lookSection(el, "Modo", "mode", p.modes));
    el.append(lookSection(el, "Cor base", "base", p.bases));
    el.append(lookSection(el, "Destaque", "accent", p.accents));
    el.append(
      lookSection(
        el,
        "Raio",
        "radius",
        p.radii.map((r) => [r, r]),
      ),
    );
    el.append(
      lookSection(
        el,
        "Escala",
        "scale",
        p.scales.map((s) => [s, `${s}%`]),
      ),
    );
    const row = UI.h("label", "ui-switch-row setting");
    const text = UI.h("span", "ui-switch-text");
    text.append(
      UI.h("span", "ui-switch-label", "Animações"),
      UI.h("span", "ui-switch-desc", "Desligado, muda na hora."),
    );
    const motion = UI.h("button", "ui-switch");
    motion.type = "button";
    motion.setAttribute("role", "switch");
    motion.append(UI.h("span", "ui-switch-thumb"));
    motion.addEventListener("click", () => lookPick(el, "motion", !el._node.p.motion));
    row.append(text, motion);
    el.append(row);
    el._motion = motion;
    lookPaint(el, p);
    return el;
  },
  update(el, prop, _value, node) {
    if (![...LOOK_FIELDS, "css"].includes(prop)) return false;
    lookPaint(el, node.p);
    return true;
  },
});
