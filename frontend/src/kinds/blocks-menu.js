// BlockEditor, part 2: the "/" type menu (listbox, keyboard and search) and the floating format bar.
// Both panels are `popover="manual"` (focus stays in the text) and use popover.js positioning.

const BLOCKS_MENU_MAX_QUERY = 30; // characters after the "/" for which the menu still follows the search
// [type, markdown shortcut shown on the right, glyph, extra search words]
const BLOCKS_MENU = [
  ["paragraph", "", "Aa", "text paragraph plain"],
  ["h1", "#", "H1", "title heading large"],
  ["h2", "##", "H2", "title heading medium"],
  ["h3", "###", "H3", "title heading small"],
  ["bullet", "-", "•", "list bullets bullet"],
  ["number", "1.", "1.", "list numbered ordered"],
  ["todo", "[]", "☐", "task checkbox todo"],
  ["quote", ">", "❝", "quote blockquote"],
  ["code", "```", "</>", "code snippet"],
  ["callout", "", "i", "notice callout highlight"],
  ["divider", "---", "—", "divider line separator"],
];
const BLOCKS_BAR_GAP = 8; // px between the bar and the selection
const BLOCKS_BAR_ACTIONS = [
  ["bold", "B", "Bold (Ctrl+B)"],
  ["italic", "I", "Italic (Ctrl+I)"],
  ["code", "</>", "Code (Ctrl+E)"],
  ["link", "Link", "Link (Ctrl+K)"],
];

const blocksPlain = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

// ---------------------------------------------------------------- menu "/"

function blocksMenuItems(query) {
  const q = blocksPlain(query.trim());
  return BLOCKS_MENU.filter(([type, , , words]) => blocksPlain(`${BLOCK_LABELS[type]} ${words}`).includes(q));
}

/** Opens, updates or closes the menu from the text before the cursor: "/" at the start of the block and the search after it. */
function blocksMenuCheck(el, t, b) {
  const sel = getSelection();
  if (b.type === "code" || !sel.rangeCount || !t.contains(sel.anchorNode)) return blocksMenuClose(el);
  const [head] = blocksSplit(t, b.type);
  if (el._quiet === b.id && head.startsWith("/")) return blocksMenuClose(el);
  el._quiet = null;
  const items = head.startsWith("/") && head.length <= BLOCKS_MENU_MAX_QUERY + 1 ? blocksMenuItems(head.slice(1)) : [];
  if (!items.length) return blocksMenuClose(el);
  if (!el._panel) {
    const panel = UI.h("div", "ui-menu ui-blocks-menu");
    panel.setAttribute("popover", "manual");
    panel.setAttribute("role", "listbox");
    panel.setAttribute("aria-label", "Block types");
    panel.id = `ui-blocks-menu-${el._node.id}`;
    el.append(panel);
    el._panel = panel;
  }
  el._menu = { id: b.id, t, items, active: 0 };
  blocksMenuDraw(el);
  if (!el._panel.matches(":popover-open")) el._panel.showPopover();
  positionPanel(el._panel, t, { side: "bottom", align: "start" });
  t.setAttribute("aria-haspopup", "listbox");
  t.setAttribute("aria-expanded", "true");
  t.setAttribute("aria-controls", el._panel.id);
}

function blocksMenuDraw(el) {
  const m = el._menu;
  el._panel.replaceChildren(
    ...m.items.map(([type, hint, glyph], k) => {
      const item = UI.h("button", "ui-menu-item");
      item.type = "button";
      item.id = `${el._panel.id}-${type}`;
      item.tabIndex = -1;
      item.setAttribute("role", "option");
      item.append(UI.h("span", "ui-blocks-glyph", glyph), UI.h("span", "ui-menu-text", BLOCK_LABELS[type]));
      if (hint) item.append(UI.h("span", "ui-menu-shortcut", hint));
      item.addEventListener("pointerdown", (ev) => ev.preventDefault()); // focus stays in the text
      item.addEventListener("pointerenter", () => {
        m.active = k;
        blocksMenuPaint(el);
      });
      item.addEventListener("click", () => blocksMenuPick(el, type));
      return item;
    }),
  );
  blocksMenuPaint(el);
}

function blocksMenuPaint(el) {
  const m = el._menu;
  [...el._panel.children].forEach((item, k) => {
    item.setAttribute("aria-selected", String(k === m.active));
    if (k === m.active) {
      m.t.setAttribute("aria-activedescendant", item.id);
      item.scrollIntoView({ block: "nearest" });
    }
  });
}

function blocksMenuPick(el, type) {
  const m = el._menu;
  const b = el._blocks[blocksFind(el, m.id)];
  const [, tail] = blocksSplit(m.t, b.type); // what comes after the cursor stays in the block; the "/search" goes away
  blocksMenuClose(el);
  blocksRetype(el, b, type, tail);
}

function blocksMenuClose(el) {
  if (!el._menu) return;
  const t = el._menu.t;
  el._menu = null;
  if (el._panel.matches(":popover-open")) el._panel.hidePopover();
  for (const a of ["aria-haspopup", "aria-expanded", "aria-controls", "aria-activedescendant"]) t.removeAttribute(a);
}

function blocksMenuKey(el, ev) {
  const m = el._menu;
  const step = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
  if (step) {
    m.active = (m.active + step + m.items.length) % m.items.length;
    blocksMenuPaint(el);
  } else if (ev.key === "Enter" || ev.key === "Tab") blocksMenuPick(el, m.items[m.active][0]);
  else if (ev.key === "Escape") {
    el._quiet = m.id;
    blocksMenuClose(el);
    ev.stopPropagation(); // does not close the surrounding dialog
  } else return false;
  ev.preventDefault();
  return true;
}

// Arrows and Home/End move the cursor without typing: check again that it is still after the "/".
function blocksMenuKeyup(el, t, ev) {
  if (!el._menu || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(ev.key)) return;
  blocksMenuCheck(el, t, el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)]);
}

// ---------------------------------------------------------------- floating bar

function blocksBarInit(el) {
  const panel = UI.h("div", "ui-menu ui-blocks-bar");
  panel.setAttribute("popover", "manual");
  panel.setAttribute("role", "toolbar");
  panel.setAttribute("aria-label", "Text formatting");
  const buttons = BLOCKS_BAR_ACTIONS.map(([name, label, tip]) => {
    const btn = UI.h("button", `ui-button ghost sm ui-blocks-bar-${name}`, label);
    btn.type = "button";
    btn.title = tip;
    btn.setAttribute("aria-label", tip);
    btn.addEventListener("pointerdown", (ev) => ev.preventDefault()); // does not clear the text selection
    btn.addEventListener("click", () => blocksBarAct(el, name));
    return btn;
  });
  const input = UI.h("input", "ui-blocks-bar-url");
  input.placeholder = "https://";
  input.setAttribute("aria-label", "Link address");
  input.addEventListener("keydown", (ev) => blocksLinkKey(el, ev));
  panel.append(...buttons, input);
  el._bar = { panel, buttons, input, t: null, range: null, linking: false };
  el.append(panel);
  el._onSel = () => el.isConnected && blocksBarSync(el); // the kind's `removed` drops the listener
  document.addEventListener("selectionchange", el._onSel);
}

function blocksBarText(el) {
  const sel = getSelection();
  const node = sel.anchorNode?.nodeType === Node.ELEMENT_NODE ? sel.anchorNode : sel.anchorNode?.parentElement;
  const t = node?.closest(".ui-block-text");
  const ok = t && el.contains(t) && t.contentEditable === "true" && !sel.isCollapsed && t.contains(sel.focusNode);
  return ok ? t : null;
}

/** Shows the bar over the selected text (text blocks only) and marks what is already applied. */
function blocksBarSync(el) {
  const bar = el._bar;
  if (bar.linking) return;
  const t = blocksBarText(el);
  if (!t) return bar.panel.matches(":popover-open") && bar.panel.hidePopover();
  bar.t = t;
  bar.panel.classList.remove("linking");
  if (!bar.panel.matches(":popover-open")) bar.panel.showPopover();
  const rect = getSelection().getRangeAt(0).getBoundingClientRect();
  positionPanel(bar.panel, null, { point: { x: rect.left, y: rect.top - bar.panel.offsetHeight - BLOCKS_BAR_GAP } });
  const anchor = getSelection().anchorNode;
  const within = (tag) => (anchor.nodeType === Node.ELEMENT_NODE ? anchor : anchor.parentElement).closest(tag);
  const on = {
    bold: document.queryCommandState("bold"),
    italic: document.queryCommandState("italic"),
    code: !!within("code"),
    link: !!within("a"),
  };
  for (const [k, [name]] of BLOCKS_BAR_ACTIONS.entries()) bar.buttons[k].setAttribute("aria-pressed", String(on[name]));
}

function blocksBarAct(el, name) {
  const t = el._bar.t;
  if (!t) return;
  if (name === "link") blocksLinkOpen(el, t);
  else blocksApply(el, t, { bold: "b", italic: "i", code: "e" }[name]);
}

function blocksLinkOpen(el, t) {
  const sel = getSelection();
  const bar = el._bar;
  if (!sel.rangeCount || sel.isCollapsed || !t.contains(sel.anchorNode)) return;
  blocksBarSync(el);
  const node = sel.anchorNode.nodeType === Node.ELEMENT_NODE ? sel.anchorNode : sel.anchorNode.parentElement;
  bar.range = sel.getRangeAt(0).cloneRange();
  bar.linking = true;
  bar.panel.classList.add("linking");
  bar.input.value = node.closest("a")?.getAttribute("href") || "";
  bar.input.removeAttribute("aria-invalid");
  bar.input.focus();
}

function blocksLinkKey(el, ev) {
  const bar = el._bar;
  if (ev.key !== "Enter" && ev.key !== "Escape") return;
  ev.preventDefault();
  ev.stopPropagation();
  let url = bar.input.value.trim();
  if (ev.key === "Enter" && url && !/^[a-z][a-z0-9+.-]*:/i.test(url)) url = `https://${url}`;
  if (ev.key === "Enter" && url && (!BLOCKS_SAFE_LINK.test(url) || /[\s()]/.test(url))) {
    bar.input.setAttribute("aria-invalid", "true"); // only http, https and mailto, no spaces or parentheses
    return;
  }
  bar.linking = false;
  bar.t.focus();
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(bar.range);
  if (ev.key === "Enter") {
    if (url) document.execCommand("createLink", false, url);
    else document.execCommand("unlink");
    blocksInput(el, bar.t);
  }
  blocksBarSync(el);
}

// used by blocks.js: Biome looks at one file at a time and would flag them as unused
UI.blocksMenu = { blocksMenuKey, blocksMenuKeyup, blocksBarInit };
