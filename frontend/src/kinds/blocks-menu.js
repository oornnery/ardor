// BlockEditor, parte 2: o menu "/" de tipos (listbox, teclado e busca) e a barra flutuante de formatação.
// Os dois painéis são `popover="manual"` (o foco fica no texto) e usam o posicionamento de popover.js.

const BLOCKS_MENU_MAX_QUERY = 30; // caracteres depois da "/" em que o menu ainda acompanha a busca
// [tipo, atalho de markdown mostrado à direita, glifo, palavras extras da busca]
const BLOCKS_MENU = [
  ["paragraph", "", "Aa", "texto paragrafo normal"],
  ["h1", "#", "H1", "titulo heading grande"],
  ["h2", "##", "H2", "titulo heading medio"],
  ["h3", "###", "H3", "titulo heading pequeno"],
  ["bullet", "-", "•", "lista marcadores bullet"],
  ["number", "1.", "1.", "lista numerada ordenada"],
  ["todo", "[]", "☐", "tarefa checkbox todo"],
  ["quote", ">", "❝", "citacao quote"],
  ["code", "```", "</>", "codigo code"],
  ["callout", "", "i", "aviso callout destaque"],
  ["divider", "---", "—", "divisor linha separador"],
];
const BLOCKS_BAR_GAP = 8; // px entre a barra e a seleção
const BLOCKS_BAR_ACTIONS = [
  ["bold", "B", "Negrito (Ctrl+B)"],
  ["italic", "I", "Itálico (Ctrl+I)"],
  ["code", "</>", "Código (Ctrl+E)"],
  ["link", "Link", "Link (Ctrl+K)"],
];

const blocksPlain = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

// ---------------------------------------------------------------- menu "/"

function blocksMenuItems(query) {
  const q = blocksPlain(query.trim());
  return BLOCKS_MENU.filter(([type, , , words]) => blocksPlain(`${BLOCK_LABELS[type]} ${words}`).includes(q));
}

/** Abre, atualiza ou fecha o menu conforme o texto antes do cursor: "/" no começo do bloco e a busca depois dela. */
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
    panel.setAttribute("aria-label", "Tipos de bloco");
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
      item.addEventListener("pointerdown", (ev) => ev.preventDefault()); // o foco fica no texto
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
  const [, tail] = blocksSplit(m.t, b.type); // o que vem depois do cursor fica no bloco; a "/busca" some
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
    ev.stopPropagation(); // não fecha o diálogo em volta
  } else return false;
  ev.preventDefault();
  return true;
}

// Setas e Home/End mexem no cursor sem digitar: confere de novo se ele ainda está depois da "/".
function blocksMenuKeyup(el, t, ev) {
  if (!el._menu || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(ev.key)) return;
  blocksMenuCheck(el, t, el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)]);
}

// ---------------------------------------------------------------- barra flutuante

function blocksBarInit(el) {
  const panel = UI.h("div", "ui-menu ui-blocks-bar");
  panel.setAttribute("popover", "manual");
  panel.setAttribute("role", "toolbar");
  panel.setAttribute("aria-label", "Formatação do texto");
  const buttons = BLOCKS_BAR_ACTIONS.map(([name, label, tip]) => {
    const btn = UI.h("button", `ui-button ghost sm ui-blocks-bar-${name}`, label);
    btn.type = "button";
    btn.title = tip;
    btn.setAttribute("aria-label", tip);
    btn.addEventListener("pointerdown", (ev) => ev.preventDefault()); // não tira a seleção do texto
    btn.addEventListener("click", () => blocksBarAct(el, name));
    return btn;
  });
  const input = UI.h("input", "ui-blocks-bar-url");
  input.placeholder = "https://";
  input.setAttribute("aria-label", "Endereço do link");
  input.addEventListener("keydown", (ev) => blocksLinkKey(el, ev));
  panel.append(...buttons, input);
  el._bar = { panel, buttons, input, t: null, range: null, linking: false };
  el.append(panel);
  el._onSel = () => el.isConnected && blocksBarSync(el); // `removed` do kind solta o ouvinte
  document.addEventListener("selectionchange", el._onSel);
}

function blocksBarText(el) {
  const sel = getSelection();
  const node = sel.anchorNode?.nodeType === Node.ELEMENT_NODE ? sel.anchorNode : sel.anchorNode?.parentElement;
  const t = node?.closest(".ui-block-text");
  const ok = t && el.contains(t) && t.contentEditable === "true" && !sel.isCollapsed && t.contains(sel.focusNode);
  return ok ? t : null;
}

/** Mostra a barra sobre o texto selecionado (só em bloco de texto) e marca o que já está aplicado. */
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
    bar.input.setAttribute("aria-invalid", "true"); // só http, https e mailto, sem espaço nem parêntese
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

// usadas por blocks.js: o Biome olha um arquivo por vez e as daria como sem uso
UI.blocksMenu = { blocksMenuKey, blocksMenuKeyup, blocksBarInit };
