// Overlay: command palette.

// ---------------------------------------------------------------- CommandPalette

const PALETTE_QUERY_DEBOUNCE_MS = 150; // typing pause before sending the text to Python (`on_query`)
const PALETTE_QUERY_MAX = 200; // the same limit as Python

function paletteText(value) {
  return String(value).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

// MenuLabel opens a group; the group (and its title) goes away when the search leaves none of its items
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
  if (item.shortcut) btn.append(menuShortcut(item.shortcut));
  btn.addEventListener("click", () => pickPalette(el, item));
  return btn;
}

function renderPalette(el) {
  // `search` (`on_query` set): Python already searched, so the items shown are exactly what it sent
  const query = el._node.p.search ? "" : paletteText(el._input.value.trim());
  let groups = paletteGroups(el._node.p.items || [], query);
  let filtered = groups.flatMap((g) => g.items);
  const typed = el._input.value.trim();
  if (!filtered.length && typed && el._node.p.submit_label) {
    // `on_submit`: with no matching item, a row uses the text
    const text = el._node.p.submit_label.replace("{query}", typed);
    filtered = [{ i: "submit", text, submit: true }];
    groups = [{ label: null, items: filtered }];
  }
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

function paletteFooter() {
  const foot = UI.h("div", "ui-palette-footer");
  foot.setAttribute("aria-hidden", "true");
  for (const [keys, text] of [
    [["up", "down"], "move"],
    [["Enter"], "open"],
    [["Esc"], "close"],
  ]) {
    const hint = UI.h("span", "ui-palette-hint");
    hint.append(...keys.map(UI.kbd), text);
    foot.append(hint);
  }
  return foot;
}

// `on_query`: sends the text after the pause; `now` sends at once (on close, so Python is not left with the old text)
function queryPalette(el, now = false) {
  clearTimeout(el._queryTimer);
  const send = () => {
    const text = el._input.value.trim();
    if (text === el._sentQuery) return;
    el._sentQuery = text;
    UI.emit(el._node.id, "query", text);
  };
  if (now) send();
  else el._queryTimer = setTimeout(send, PALETTE_QUERY_DEBOUNCE_MS);
}

function pickPalette(el, item) {
  if (!item || item.disabled) return;
  if (item.submit) UI.emit(el._node.id, "submit", el._input.value.trim());
  else UI.emit(el._node.id, `item:${item.i}`);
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

// Ctrl+K / ⌘K opens the mounted palette, without the app registering anything; an app `keys={"ctrl+k": ...}` takes priority.
document.addEventListener("keydown", (ev) => {
  if (ev.key.toLowerCase() !== "k" || !(ev.ctrlKey || ev.metaKey) || ev.altKey || ev.shiftKey) return;
  if (UI.keys.has("ctrl+k") || UI.keys.has("meta+k")) return;
  const palette = document.querySelector("dialog.ui-palette");
  if (!palette || palette.open) return;
  ev.preventDefault();
  UI.emit(palette._node.id, "change", true);
});

UI.kind("command-palette", {
  leave: true,
  create(node) {
    const el = UI.h("dialog", "ui-modal ui-palette");
    el.setAttribute("aria-label", node.p.placeholder || UI.t("palette.label"));
    const search = UI.h("div", "ui-palette-search");
    if (node.p.search_icon) search.append(UI.icon(node.p.search_icon, 16));
    const input = UI.h("input", "ui-palette-input");
    input.type = "text";
    input.placeholder = node.p.placeholder || UI.t("palette.placeholder");
    input.maxLength = PALETTE_QUERY_MAX;
    input.setAttribute("aria-label", node.p.placeholder || UI.t("palette.search"));
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-expanded", "true");
    input.setAttribute("aria-controls", `ui-palette-list-${node.id}`);
    input.setAttribute("aria-autocomplete", "list");
    search.append(input);
    const list = UI.h("div", "ui-palette-list");
    list.id = `ui-palette-list-${node.id}`;
    list.setAttribute("role", "listbox");
    const empty = UI.h("div", "ui-palette-empty", UI.t("common.no_results"));
    empty.hidden = true;
    el.append(search, list, empty, paletteFooter());
    el._input = input;
    el._list = list;
    el._empty = empty;
    el._active = 0;
    el._filtered = [];
    el._sentQuery = "";
    bindModal(el, () => {
      input.value = "";
      el._active = 0;
      renderPalette(el);
      input.focus();
    });
    el.addEventListener("close", () => {
      input.value = "";
      queryPalette(el, true); // Python is not left with the earlier text
    });
    input.addEventListener("input", () => {
      el._active = 0;
      renderPalette(el);
      queryPalette(el);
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
