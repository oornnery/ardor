// BlockEditor: editor de texto em blocos. Cada bloco é um `contenteditable`; o texto vai e volta ao Python como
// markdown de linha (negrito, itálico, código e link), nunca HTML. O menu "/" e a barra de formatação ficam em blocks-menu.js.

const BLOCKS_DEBOUNCE_MS = 300; // ms de pausa na digitação antes de mandar os blocos ao Python
const BLOCKS_DRAG_START = 4; // px de arrasto antes de o bloco sair do lugar
const BLOCKS_INFLIGHT_MAX = 20; // envios sem eco guardados (o Python recusando não faz a lista crescer sem fim)
const BLOCKS_FOCUSABLE = 'a[href],button,input,select,textarea,[tabindex],[contenteditable="true"]';
const BLOCK_LABELS = {
  paragraph: "Texto",
  h1: "Título 1",
  h2: "Título 2",
  h3: "Título 3",
  bullet: "Lista com marcadores",
  number: "Lista numerada",
  todo: "Tarefa",
  quote: "Citação",
  code: "Código",
  callout: "Aviso",
  divider: "Divisor",
};
const BLOCK_LISTS = ["bullet", "number", "todo"];
// atalhos de markdown: o que está no bloco (e só isso) vira o tipo
const BLOCKS_SHORTCUTS = {
  "# ": "h1",
  "## ": "h2",
  "### ": "h3",
  "- ": "bullet",
  "* ": "bullet",
  "1. ": "number",
  "[] ": "todo",
  "[ ] ": "todo",
  "> ": "quote",
  "```": "code",
  "---": "divider",
};
const BLOCKS_INLINE = /`([^`]+)`|\*\*(.+?)\*\*|\*([^*\s](?:[^*]*[^*\s])?)\*|\[([^\][]{1,500})\]\(([^)\s(]{1,2048})\)/g;
const BLOCKS_SAFE_LINK = /^(?:https?:|mailto:)/i;

// ---------------------------------------------------------------- markdown de linha <-> DOM

function blocksInline(parent, text) {
  let last = 0;
  for (const m of text.matchAll(BLOCKS_INLINE)) {
    parent.append(text.slice(last, m.index));
    const [all, code, bold, italic, label, url] = m;
    if (code) parent.append(UI.h("code", "", code));
    else if (bold || italic) {
      const tag = UI.h(bold ? "strong" : "em");
      blocksInline(tag, bold || italic);
      parent.append(tag);
    } else if (BLOCKS_SAFE_LINK.test(url)) {
      const a = UI.h("a");
      a.href = url;
      a.rel = "noopener noreferrer";
      blocksInline(a, label);
      parent.append(a);
    } else parent.append(all);
    last = m.index + all.length;
  }
  parent.append(text.slice(last));
}

const BLOCKS_WRAP = { B: "**", STRONG: "**", I: "*", EM: "*", CODE: "`" };

/** O markdown de linha do que está dentro de `node` (texto puro, negrito, itálico, código e link seguro). */
function blocksMd(node) {
  let out = "";
  for (const n of node.childNodes) {
    if (n.nodeType === Node.TEXT_NODE) out += n.nodeValue.replaceAll(" ", " ");
    else if (n.nodeType === Node.ELEMENT_NODE) {
      const inner = blocksMd(n);
      const mark = BLOCKS_WRAP[n.tagName];
      const href = n.tagName === "A" ? n.getAttribute("href") || "" : "";
      if (!inner || n.tagName === "BR") continue;
      if (mark) out += mark + inner + mark;
      else if (BLOCKS_SAFE_LINK.test(href) && !/[\s()]/.test(href)) out += `[${inner}](${href})`;
      else out += inner;
    }
  }
  return out;
}

// Em código o navegador põe um "\n" a mais no fim, para a última linha vazia aparecer: não é do texto.
const blocksRead = (t, type) => (type === "code" ? t.textContent.replace(/\n$/, "") : blocksMd(t));

function blocksFill(t, b) {
  t.replaceChildren();
  if (b.type === "code") t.textContent = b.text.endsWith("\n") ? `${b.text}\n` : b.text;
  else blocksInline(t, b.text);
}

// ---------------------------------------------------------------- cursor

function blocksRangeAt(t, offset) {
  const r = document.createRange();
  let left = offset ?? Number.POSITIVE_INFINITY;
  const walk = document.createTreeWalker(t, NodeFilter.SHOW_TEXT);
  let last = null;
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    last = n;
    if (left <= n.length) {
      r.setStart(n, left);
      r.collapse(true);
      return r;
    }
    left -= n.length;
  }
  r.setStart(last || t, last ? last.length : 0);
  r.collapse(true);
  return r;
}

function blocksPlace(t, offset) {
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(blocksRangeAt(t, offset));
}

function blocksCaret(t) {
  const sel = getSelection();
  if (!sel.rangeCount || !t.contains(sel.anchorNode)) return null;
  const r = document.createRange();
  r.selectNodeContents(t);
  r.setEnd(sel.anchorNode, sel.anchorOffset);
  return r.toString().length;
}

function blocksRect(range, t) {
  return range.getClientRects()[0] || t.getBoundingClientRect();
}

/** O texto do bloco antes e depois da seleção, como markdown (a seleção em si some, como ao digitar). */
function blocksSplit(t, type) {
  const r = getSelection().getRangeAt(0);
  const head = document.createRange();
  head.selectNodeContents(t);
  head.setEnd(r.startContainer, r.startOffset);
  const tail = document.createRange();
  tail.selectNodeContents(t);
  tail.setStart(r.endContainer, r.endOffset);
  const read = (range) => {
    const box = document.createElement("div");
    box.append(range.cloneContents());
    return blocksRead(box, type);
  };
  return [read(head), read(tail)];
}

// ---------------------------------------------------------------- estado local

const blocksFind = (el, id) => el._blocks.findIndex((b) => b.id === id);
const blocksFocusable = (dom) => dom?.querySelector(".ui-block-text, .ui-block-divider");
const blocksKey = (list) => JSON.stringify(list.map((b) => [b.id, b.type, b.text, b.checked, b.language, b.indent]));
const blocksFrom = (list) =>
  list.map((b) => ({
    id: b.id,
    type: b.type,
    text: b.text || "",
    checked: !!b.checked,
    language: b.language || "",
    indent: b.indent || 0,
  }));
const blocksSig = (b) => `${b.type}|${b.indent}`;

function blocksNewId(el) {
  let id;
  do id = `b${Math.random().toString(36).slice(2, 9)}`;
  while (blocksFind(el, id) >= 0);
  return id;
}

function blocksNew(el, type = "paragraph", text = "", indent = 0) {
  return { id: blocksNewId(el), type, text, checked: false, language: "", indent };
}

function blocksSay(el, text) {
  el._live.textContent = "";
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

/** Chegou ao `max_blocks`? Avisa pela região aria-live (quem insere bloco confere antes de mexer em qualquer coisa). */
function blocksFull(el) {
  const full = el._blocks.length >= el._node.p.max_blocks;
  if (full) blocksSay(el, `Limite de ${el._node.p.max_blocks} blocos atingido.`);
  return full;
}

/** Manda a lista inteira ao Python; `now` ignora a pausa (mudança de estrutura, sair do foco). */
function blocksCommit(el, now = false) {
  clearTimeout(el._timer);
  const send = () => {
    el._timer = 0;
    const key = blocksKey(el._blocks);
    if (key === el._sent) return; // o mesmo conteúdo que já foi (e talvez recusado): não manda de novo
    el._sent = key;
    if (el._inflight.at(-1) !== key) el._inflight.push(key);
    if (el._inflight.length > BLOCKS_INFLIGHT_MAX) el._inflight.shift();
    UI.emit(
      el._node.id,
      "change",
      el._blocks.map((b) => ({ ...b })),
    );
  };
  if (now) send();
  else el._timer = setTimeout(send, BLOCKS_DEBOUNCE_MS);
}

// ---------------------------------------------------------------- desenho

function blocksMarker(el, b) {
  if (b.type === "bullet") return UI.h("span", "ui-block-marker", "•");
  if (b.type === "number") return UI.h("span", "ui-block-marker");
  if (b.type === "callout") return UI.glyph("span", "ui-block-marker", "info", 16);
  if (b.type !== "todo") return null;
  const box = UI.h("button", "ui-block-check");
  box.type = "button";
  box.setAttribute("role", "checkbox");
  box.setAttribute("aria-label", "Concluída");
  box.append(UI.icon(UI.ICONS.check, 12));
  box.disabled = !!el._node.p.readonly;
  box.addEventListener("click", () => {
    const cur = el._blocks[blocksFind(el, box.closest(".ui-block").dataset.id)];
    cur.checked = !cur.checked;
    blocksRefresh(el, box.closest(".ui-block"), cur);
    blocksCommit(el, true);
  });
  return box;
}

function blocksTextEl(el, b) {
  const p = el._node.p;
  const t = UI.h("div", `ui-block-text${b.type === "code" ? " ui-code" : ""}`);
  t.contentEditable = p.readonly ? "false" : b.type === "code" ? "plaintext-only" : "true";
  t.setAttribute("role", "textbox");
  t.setAttribute("aria-label", BLOCK_LABELS[b.type]);
  if (b.type === "code") t.setAttribute("aria-multiline", "true");
  if (p.readonly) t.setAttribute("aria-readonly", "true");
  t.spellcheck = b.type !== "code";
  t.dataset.ph = b.type === "paragraph" ? p.placeholder : BLOCK_LABELS[b.type];
  blocksFill(t, b);
  t.addEventListener("input", () => blocksInput(el, t));
  t.addEventListener("keydown", (ev) => blocksKeydown(el, t, ev));
  t.addEventListener("keyup", (ev) => blocksMenuKeyup(el, t, ev));
  t.addEventListener("paste", (ev) => blocksPaste(el, t, ev));
  t.addEventListener("blur", () => {
    const cur = el._blocks[blocksFind(el, b.id)];
    if (cur && t.isConnected) blocksHighlight(el, t.closest(".ui-block"), cur);
  });
  return t;
}

function blocksHandles(el, root) {
  const add = UI.h("button", "ui-block-add");
  add.type = "button";
  add.setAttribute("aria-label", "Inserir bloco abaixo");
  add.append(UI.icon(el._node.p.plus_icon, 16));
  add.addEventListener("click", () => {
    if (blocksFull(el)) return;
    const i = blocksFind(el, root.dataset.id);
    const nb = blocksNew(el, "paragraph", "/");
    el._blocks.splice(i + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    blocksMenuCheck(el, blocksFocusable(el._doms.get(nb.id)), nb);
  });
  const grip = UI.h("button", "ui-block-grip");
  grip.type = "button";
  grip.setAttribute("aria-label", "Mover bloco (arraste, ou use as setas)");
  grip.append(UI.icon(el._node.p.grip_icon, 16));
  grip.addEventListener("pointerdown", (ev) => blocksDrag(el, root, ev));
  grip.addEventListener("keydown", (ev) => {
    const to = blocksFind(el, root.dataset.id) + (ev.key === "ArrowUp" ? -1 : ev.key === "ArrowDown" ? 1 : 0);
    if (to === blocksFind(el, root.dataset.id) || !el._blocks[to]) return;
    ev.preventDefault();
    blocksMove(el, blocksFind(el, root.dataset.id), to);
    el._doms.get(root.dataset.id).querySelector(".ui-block-grip").focus();
  });
  return [add, grip];
}

function blocksBuild(el, b) {
  const ro = !!el._node.p.readonly;
  const root = UI.h("div", `ui-block t-${b.type}`);
  root.dataset.id = b.id;
  root.dataset.type = b.type;
  root.style.setProperty("--indent", b.indent);
  root.setAttribute("role", "group");
  root.setAttribute("aria-label", BLOCK_LABELS[b.type]);
  root._sig = blocksSig(b);
  if (!ro) root.append(...blocksHandles(el, root));
  const body = UI.h("div", "ui-block-body");
  const mark = blocksMarker(el, b);
  if (mark) body.append(mark);
  if (b.type === "divider") {
    const hr = UI.h("div", "ui-block-divider");
    hr.tabIndex = 0;
    hr.setAttribute("role", "separator");
    hr.addEventListener("keydown", (ev) => blocksDividerKey(el, root, ev));
    body.append(hr);
  } else {
    body.append(blocksTextEl(el, b));
    if (b.type === "code") body.append(blocksLangInput(el, root, b));
  }
  root.append(body);
  blocksRefresh(el, root, b);
  return root;
}

function blocksLangInput(el, root, b) {
  const input = UI.h("input", "ui-block-lang");
  input.placeholder = "linguagem";
  input.maxLength = 32;
  input.setAttribute("aria-label", "Linguagem do código");
  input.readOnly = !!el._node.p.readonly;
  input.value = b.language;
  input.addEventListener("input", () => {
    el._blocks[blocksFind(el, root.dataset.id)].language = input.value.replace(/[^\w+#.-]/g, "");
    blocksCommit(el);
  });
  return input;
}

/** Põe no DOM de um bloco que já existe o que mudou nos dados: marcação de tarefa, texto, realce. */
function blocksRefresh(el, dom, b) {
  const t = dom.querySelector(".ui-block-text");
  dom.classList.toggle("checked", b.checked);
  dom.querySelector(".ui-block-check")?.setAttribute("aria-checked", String(b.checked));
  const lang = dom.querySelector(".ui-block-lang");
  if (lang && lang.value !== b.language) lang.value = b.language;
  if (t && blocksRead(t, b.type) !== b.text) blocksFill(t, b);
  blocksHighlight(el, dom, b);
}

// O realce vem do Python (`hl`: id -> [texto, html]); só vale se o texto ainda for o mesmo e o bloco não estiver em foco.
function blocksHighlight(el, dom, b) {
  const t = dom.querySelector(".ui-block-text");
  const hl = el._hl[b.id];
  if (b.type !== "code" || !hl || hl[0] !== b.text || t === document.activeElement || t.dataset.hl === hl[1]) return;
  t.innerHTML = hl[1]; // html de `highlight` (já escapado pelo Python)
  t.dataset.hl = hl[1];
}

function blocksNumbers(el) {
  const counts = [];
  for (const b of el._blocks) {
    if (b.type !== "number") {
      counts.length = 0;
      continue;
    }
    counts.length = b.indent + 1;
    counts[b.indent] = (counts[b.indent] || 0) + 1;
    const mark = el._doms.get(b.id).querySelector(".ui-block-marker");
    mark.textContent = `${counts[b.indent]}.`;
  }
}

/** Acerta o DOM com `_blocks`: cria, troca, move e tira blocos; o foco volta ao mesmo bloco e posição. */
function blocksSync(el) {
  if (!el._blocks.length && !el._node.p.readonly) el._blocks.push(blocksNew(el));
  const active = document.activeElement;
  const own = el.contains(active) ? active.closest(".ui-block") : null;
  const at = own?.contains(active) && active.classList.contains("ui-block-text") ? blocksCaret(active) : null;
  const keep = new Map();
  for (const b of el._blocks) {
    let dom = el._doms.get(b.id);
    if (!dom || dom._sig !== blocksSig(b)) dom = blocksBuild(el, b);
    else blocksRefresh(el, dom, b);
    keep.set(b.id, dom);
  }
  el._doms = keep;
  let ref = el._list.firstChild;
  for (const dom of keep.values()) {
    if (dom === ref) ref = ref.nextSibling;
    else el._list.insertBefore(dom, ref);
  }
  for (const dom of [...el._list.children]) if (!new Set(keep.values()).has(dom)) dom.remove();
  blocksNumbers(el);
  if (own && !el.contains(document.activeElement) && keep.has(own.dataset.id)) blocksFocus(el, own.dataset.id, at);
}

/** Foco no bloco `id`; em bloco de texto, o cursor vai para `offset` (`null` = fim). */
function blocksFocus(el, id, offset = null) {
  const f = blocksFocusable(el._doms.get(id));
  if (!f) return;
  f.focus();
  if (f.classList.contains("ui-block-text")) blocksPlace(f, offset);
}

function blocksRetype(el, b, type, text = b.text) {
  if (type === "divider" && blocksFull(el)) return;
  b.type = type;
  b.text = type === "divider" ? "" : text;
  if (type !== "todo") b.checked = false;
  if (type !== "code") b.language = "";
  if (!BLOCK_LISTS.includes(type)) b.indent = 0;
  const i = blocksFind(el, b.id);
  if (type === "divider") {
    const nb = blocksNew(el);
    el._blocks.splice(i + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
  } else {
    blocksSync(el);
    blocksFocus(el, b.id, type === "code" || !text ? 0 : null);
  }
  blocksSay(el, BLOCK_LABELS[type]);
  blocksCommit(el, true);
}

// ---------------------------------------------------------------- edição

function blocksInput(el, t) {
  const b = el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)];
  if (!t.textContent) t.replaceChildren(); // tira o <br> que o navegador deixa
  const shortcut = b.type === "paragraph" && BLOCKS_SHORTCUTS[t.textContent.replaceAll(" ", " ")];
  if (shortcut) {
    blocksRetype(el, b, shortcut, "");
    return;
  }
  const text = blocksRead(t, b.type);
  if (text.length > el._node.p.max_text) {
    blocksFill(t, b); // passou do limite: fica o que já valia
    blocksPlace(t, null);
    return blocksSay(el, `Limite de ${el._node.p.max_text} caracteres por bloco atingido.`);
  }
  b.text = text;
  blocksMenuCheck(el, t, b);
  blocksCommit(el);
}

function blocksPaste(el, t, ev) {
  ev.preventDefault();
  const code = t.classList.contains("ui-code");
  const raw = ev.clipboardData.getData("text/plain");
  const text = code ? raw : raw.replace(/\s*\n\s*/g, " ");
  const room =
    el._node.p.max_text - blocksRead(t, code ? "code" : "paragraph").length + getSelection().toString().length;
  if (text.length > room) blocksSay(el, `Colagem cortada no limite de ${el._node.p.max_text} caracteres por bloco.`);
  document.execCommand("insertText", false, text.slice(0, Math.max(room, 0)));
}

function blocksEnter(el, t, b) {
  if (b.type === "code") return blocksCodeEnter(el, t, b);
  if (!b.text && b.type !== "paragraph") {
    if (b.indent) b.indent -= 1;
    else b.type = "paragraph";
    b.checked = false;
    blocksSync(el);
    blocksFocus(el, b.id);
    return blocksCommit(el, true);
  }
  if (blocksFull(el)) return;
  const [head, tail] = blocksSplit(t, b.type);
  const list = BLOCK_LISTS.includes(b.type);
  b.text = head;
  const nb = blocksNew(el, list ? b.type : "paragraph", tail, list ? b.indent : 0);
  el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
  blocksSync(el);
  blocksFocus(el, nb.id, 0);
  blocksCommit(el, true);
}

// Em código, Enter quebra a linha; Enter numa linha final vazia sai do bloco, para um parágrafo novo.
function blocksCodeEnter(el, t, b) {
  const text = blocksRead(t, "code");
  if (text.endsWith("\n") && blocksCaret(t) === text.length) {
    if (blocksFull(el)) return;
    b.text = text.slice(0, -1);
    const nb = blocksNew(el);
    el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    return blocksCommit(el, true);
  }
  document.execCommand("insertLineBreak");
}

function blocksBackspace(el, b) {
  if (b.type !== "paragraph") {
    if (b.indent) b.indent -= 1;
    else {
      b.type = "paragraph";
      b.language = "";
    }
    b.checked = false;
    blocksSync(el);
    blocksFocus(el, b.id, 0);
    return blocksCommit(el, true);
  }
  const i = blocksFind(el, b.id);
  const prev = el._blocks[i - 1];
  if (!prev) return;
  if (prev.type === "divider") el._blocks.splice(i - 1, 1);
  else {
    const at = blocksFocusable(el._doms.get(prev.id)).textContent.length;
    prev.text += b.text;
    el._blocks.splice(i, 1);
    blocksSync(el);
    blocksFocus(el, prev.id, at);
    return blocksCommit(el, true);
  }
  blocksSync(el);
  blocksFocus(el, b.id, 0);
  blocksCommit(el, true);
}

/** Tira até dois espaços do começo da linha do cursor, em código; `false` se não havia o que tirar. */
function blocksOutdent(t) {
  const at = blocksCaret(t);
  const text = blocksRead(t, "code");
  if (at === null) return false;
  const start = at ? text.lastIndexOf("\n", at - 1) + 1 : 0;
  const n = /^ {1,2}/.exec(text.slice(start))?.[0].length;
  if (!n) return false;
  const r = blocksRangeAt(t, start);
  const end = blocksRangeAt(t, start + n);
  r.setEnd(end.startContainer, end.startOffset);
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(r);
  document.execCommand("delete");
  return true;
}

/** Tab no bloco: recua em lista e em código; só devolve `true` (e o navegador não move o foco) se mudou algo. */
function blocksTab(el, t, b, ev) {
  if (b.type === "code") {
    if (!ev.shiftKey) return document.execCommand("insertText", false, "  ");
    return blocksOutdent(t);
  }
  if (!BLOCK_LISTS.includes(b.type)) return false;
  const indent = Math.max(0, Math.min(el._node.p.max_indent, b.indent + (ev.shiftKey ? -1 : 1)));
  if (indent === b.indent) return false;
  b.indent = indent;
  blocksSync(el);
  blocksCommit(el, true);
  return true;
}

/** Depois de Esc, Tab sai do editor: foco no próximo (ou anterior, com Shift) elemento focável fora dele. */
function blocksLeave(el, ev) {
  const pos = ev.shiftKey ? Node.DOCUMENT_POSITION_PRECEDING : Node.DOCUMENT_POSITION_FOLLOWING;
  const out = [...document.querySelectorAll(BLOCKS_FOCUSABLE)].filter(
    (x) => !el.contains(x) && !x.closest("[inert],[hidden]") && x.tabIndex >= 0 && el.compareDocumentPosition(x) & pos,
  );
  const target = ev.shiftKey ? out.at(-1) : out[0];
  if (target) target.focus();
  else document.activeElement.blur();
}

/** Ctrl+B, Ctrl+I, Ctrl+E (código) e Ctrl+K (link): só em bloco de texto, sobre a seleção. */
function blocksFormat(el, t, b, ev) {
  const key = ev.key.toLowerCase();
  if (!(ev.ctrlKey || ev.metaKey) || ev.altKey || !["b", "i", "e", "k"].includes(key)) return false;
  ev.preventDefault();
  if (b.type === "code") return true;
  if (key === "k") blocksLinkOpen(el, t);
  else blocksApply(el, t, key);
  return true;
}

function blocksApply(el, t, key) {
  if (key === "e") blocksToggleCode(t);
  else document.execCommand(key === "b" ? "bold" : "italic");
  blocksInput(el, t);
  blocksBarSync(el);
}

function blocksToggleCode(t) {
  const sel = getSelection();
  if (!sel.rangeCount || sel.isCollapsed || !t.contains(sel.anchorNode)) return;
  const r = sel.getRangeAt(0);
  const node = r.commonAncestorContainer;
  const open = (node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement).closest("code");
  if (open && t.contains(open)) {
    open.replaceWith(...open.childNodes);
    t.normalize();
    return;
  }
  const code = document.createElement("code");
  code.append(r.extractContents());
  r.insertNode(code);
  sel.selectAllChildren(code);
}

function blocksKeydown(el, t, ev) {
  const b = el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)];
  if (el._menu && blocksMenuKey(el, ev)) return;
  if (blocksFormat(el, t, b, ev)) return;
  const sel = getSelection();
  const edge = sel.isCollapsed && !ev.shiftKey;
  const plain = !ev.ctrlKey && !ev.metaKey && !ev.altKey;
  const leaving = el._leave;
  if (ev.key !== "Tab" && ev.key !== "Shift") el._leave = false;
  if (ev.key === "Escape" && plain) {
    el._leave = true;
    return blocksSay(el, "Editor em pausa: Tab ou Shift+Tab saem dele.");
  }
  if (ev.key === "Tab" && plain && leaving) {
    ev.preventDefault();
    el._leave = false;
    return blocksLeave(el, ev);
  }
  let handled = true;
  if (ev.key === "Enter" && plain && !ev.isComposing) blocksEnter(el, t, b);
  else if (ev.key === "Backspace" && plain && edge && blocksCaret(t) === 0) blocksBackspace(el, b);
  else if (ev.key === "Tab" && plain) handled = blocksTab(el, t, b, ev);
  else if (ev.altKey && (ev.key === "ArrowUp" || ev.key === "ArrowDown")) blocksAltMove(el, b, ev.key);
  else if ((ev.key === "ArrowUp" || ev.key === "ArrowDown") && plain && edge) handled = blocksArrow(el, t, b, ev.key);
  else handled = false;
  if (handled) ev.preventDefault();
}

// ---------------------------------------------------------------- setas entre blocos

/** O cursor está na primeira (`up`) ou na última linha visual do bloco? */
function blocksAtEdge(t, up) {
  const r = getSelection().getRangeAt(0).cloneRange();
  r.collapse(true);
  return Math.abs(blocksRect(r, t).top - blocksRect(blocksRangeAt(t, up ? 0 : null), t).top) < 2;
}

function blocksArrow(el, t, b, key) {
  const up = key === "ArrowUp";
  if (!blocksAtEdge(t, up)) return false;
  const next = el._blocks[blocksFind(el, b.id) + (up ? -1 : 1)];
  if (!next) return false;
  const r = getSelection().getRangeAt(0).cloneRange();
  r.collapse(true);
  blocksGoto(el, next.id, up, blocksRect(r, t).left);
  return true;
}

// Foco no bloco vizinho, na linha de entrada (a última subindo, a primeira descendo) e perto da coluna `x`.
function blocksGoto(el, id, up, x) {
  const f = blocksFocusable(el._doms.get(id));
  f.focus();
  if (!f.classList.contains("ui-block-text")) return;
  const edge = blocksRect(blocksRangeAt(f, up ? null : 0), f);
  const at = document.caretRangeFromPoint?.(x, edge.top + edge.height / 2);
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(at && f.contains(at.startContainer) ? at : blocksRangeAt(f, up ? null : 0));
}

function blocksDividerKey(el, root, ev) {
  const i = blocksFind(el, root.dataset.id);
  if (ev.key === "ArrowUp" || ev.key === "ArrowDown") {
    const next = el._blocks[i + (ev.key === "ArrowUp" ? -1 : 1)];
    if (next) blocksFocus(el, next.id, ev.key === "ArrowUp" ? null : 0);
  } else if (ev.key === "Enter") {
    if (blocksFull(el)) return ev.preventDefault();
    const nb = blocksNew(el);
    el._blocks.splice(i + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    blocksCommit(el, true);
  } else if (ev.key === "Backspace" || ev.key === "Delete") {
    const near = el._blocks[i - 1] || el._blocks[i + 1];
    el._blocks.splice(i, 1);
    blocksSync(el);
    if (near) blocksFocus(el, near.id);
    blocksCommit(el, true);
  } else return;
  ev.preventDefault();
}

// ---------------------------------------------------------------- mover e arrastar

function blocksMove(el, from, to) {
  const [b] = el._blocks.splice(from, 1);
  el._blocks.splice(to, 0, b);
  blocksSync(el);
  blocksSay(el, `${BLOCK_LABELS[b.type]} movido para a posição ${to + 1} de ${el._blocks.length}.`);
  blocksCommit(el, true);
}

function blocksAltMove(el, b, key) {
  const i = blocksFind(el, b.id);
  const to = i + (key === "ArrowUp" ? -1 : 1);
  if (el._blocks[to]) blocksMove(el, i, to);
}

// Arrasto por ponteiro (sem o arrastar nativo, que trava o Qt): o bloco segue o mouse e os vizinhos abrem espaço.
function blocksDrag(el, dom, ev) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  const doms = [...el._list.children];
  const rects = doms.map((d) => d.getBoundingClientRect());
  const from = doms.indexOf(dom);
  const step = rects[from].height + (Number.parseFloat(getComputedStyle(el._list).rowGap) || 0);
  let to = from;
  let moving = false;
  const move = (e) => {
    const dy = e.clientY - ev.clientY;
    if (!moving && Math.abs(dy) < BLOCKS_DRAG_START) return;
    moving = true;
    el.classList.add("reordering");
    dom.classList.add("dragging");
    dom.style.transform = `translateY(${dy}px)`;
    const mid = rects[from].top + rects[from].height / 2 + dy;
    to = rects.filter((r, k) => k !== from && r.top + r.height / 2 < mid).length;
    doms.forEach((d, k) => {
      if (k === from) return;
      const at = k < from ? k : k - 1; // posição entre os outros
      const shift = k < from ? (at >= to ? step : 0) : at < to ? -step : 0;
      d.style.transform = shift ? `translateY(${shift}px)` : "";
    });
  };
  const stop = (e) => {
    for (const type of ["pointermove", "pointerup", "pointercancel"])
      document.removeEventListener(type, type === "pointermove" ? move : stop);
    for (const d of doms) d.style.transform = "";
    dom.classList.remove("dragging");
    el.classList.remove("reordering");
    if (moving && e.type === "pointerup" && to !== from) blocksMove(el, from, to);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

// ---------------------------------------------------------------- o componente

UI.kind("block_editor", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-blocks");
    const list = UI.h("div", "ui-blocks-list");
    list.setAttribute("role", "group");
    list.setAttribute("aria-label", "Documento (Esc e depois Tab saem do editor)");
    const tail = UI.h("div", "ui-blocks-tail");
    const live = UI.h("div", "ui-blocks-live");
    live.setAttribute("aria-live", "polite");
    el.append(list, tail, live);
    Object.assign(el, {
      _list: list,
      _live: live,
      _doms: new Map(),
      _hl: node.p.hl,
      _inflight: [],
      _sent: null,
      _leave: false,
      _timer: 0,
      _menu: null,
    });
    el._node = node; // o primeiro desenho já precisa do nó (o núcleo o repõe depois)
    el._blocks = blocksFrom(node.p.blocks);
    blocksSync(el);
    tail.addEventListener("click", () => blocksTailClick(el));
    el.addEventListener("focusout", (ev) => blocksFocusOut(el, ev));
    blocksBarInit(el);
    return el;
  },
  removed(el) {
    document.removeEventListener("selectionchange", el._onSel);
    if (el._timer) blocksCommit(el, true); // a última mudança não se perde com o nó saindo
  },
  update(el, prop, value) {
    if (prop === "hl") {
      el._hl = value;
      for (const b of el._blocks) blocksHighlight(el, el._doms.get(b.id), b);
      return true;
    }
    if (prop !== "blocks") return false;
    const key = blocksKey(blocksFrom(value));
    const at = el._inflight.indexOf(key);
    if (at >= 0)
      el._inflight.splice(0, at + 1); // o eco do que a página mandou: nada a repintar
    else if (key !== blocksKey(el._blocks)) {
      el._inflight = [];
      el._sent = null;
      el._blocks = blocksFrom(value);
      blocksSync(el);
    }
    return true;
  },
});

function blocksTailClick(el) {
  if (el._node.p.readonly) return;
  const last = el._blocks[el._blocks.length - 1];
  if (last?.type !== "paragraph" || last.text) {
    if (blocksFull(el)) return;
    el._blocks.push(blocksNew(el));
    blocksSync(el);
    blocksCommit(el, true);
  }
  blocksFocus(el, el._blocks[el._blocks.length - 1].id);
}

function blocksFocusOut(el, ev) {
  if (!el.contains(ev.relatedTarget)) {
    blocksMenuClose(el);
    el._leave = false;
    if (el._timer) blocksCommit(el, true);
  }
}
