// Sobreposição: paleta de comandos.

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
