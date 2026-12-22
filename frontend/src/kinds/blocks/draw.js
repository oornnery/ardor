// BlockEditor: drawing a block and syncing the DOM with the block list.

// ---------------------------------------------------------------- drawing

function blocksMarker(el, b) {
  if (b.type === "bullet") return UI.h("span", "ui-block-marker", "•");
  if (b.type === "number") return UI.h("span", "ui-block-marker");
  if (b.type === "callout") return UI.glyph("span", "ui-block-marker", "info", 16);
  if (b.type !== "todo") return null;
  const box = UI.h("button", "ui-block-check");
  box.type = "button";
  box.setAttribute("role", "checkbox");
  box.setAttribute("aria-label", UI.t("blocks.done"));
  box.append(UI.icon(UI.ICONS.check, 12));
  box.disabled = !!el._node.p.readonly && !el._synced;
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
  const ro = p.readonly && !el._synced; // a synced copy is `readonly` for the structure, not for the text
  t.contentEditable = ro ? "false" : BLOCKS_RAW.includes(b.type) ? "plaintext-only" : "true";
  t.setAttribute("role", "textbox");
  t.setAttribute("aria-label", BLOCK_LABELS[b.type]);
  if (b.type === "code") t.setAttribute("aria-multiline", "true");
  if (ro) t.setAttribute("aria-readonly", "true");
  t.spellcheck = b.type !== "code";
  t.dataset.ph = b.type === "paragraph" ? p.placeholder : BLOCK_LABELS[b.type];
  blocksFill(t, b);
  t.addEventListener("input", () => blocksInput(el, t));
  t.addEventListener("keydown", (ev) => (el._synced ? blocksSyncedKey(ev, t) : blocksKeydown(el, t, ev)));
  t.addEventListener("keyup", (ev) => el._synced || blocksMenuKeyup(el, t, ev));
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
  add.setAttribute("aria-label", UI.t("blocks.insert_below"));
  add.append(UI.icon(el._node.p.plus_icon, 16));
  add.addEventListener("click", () => {
    if (blocksFull(el)) return;
    const i = blocksFind(el, root.dataset.id);
    const nb = blocksNew(el, "paragraph", "/", 0, el._blocks[i]);
    el._blocks.splice(i + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    blocksMenuCheck(el, blocksFocusable(el._doms.get(nb.id)), nb);
  });
  const grip = UI.h("button", "ui-block-grip");
  grip.type = "button";
  grip.setAttribute("aria-label", UI.t("blocks.block_help"));
  grip.append(UI.icon(el._node.p.grip_icon, 16));
  grip.addEventListener("pointerdown", (ev) => blocksDrag(el, root, ev));
  grip.addEventListener("click", (ev) => ev.detail === 0 && blocksGripClick(el, root, ev)); // Enter or Space on it
  grip.addEventListener("keydown", (ev) => {
    const b = el._blocks[blocksFind(el, root.dataset.id)];
    if (ev.key === "Delete" || ev.key === "Backspace") {
      ev.preventDefault();
      return blocksDelete(el, b.id);
    }
    const dir = { ArrowUp: -1, ArrowDown: 1 }[ev.key];
    if (!dir) return;
    ev.preventDefault();
    blocksStep(el, b, dir);
    el._doms.get(b.id)._grip.focus();
  });
  root._grip = grip;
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
  if (b.type === "columns") blocksColumnsBuild(el, root, b);
  else root.append(body);
  if (b.type === "divider") {
    const hr = UI.h("div", "ui-block-divider");
    hr.tabIndex = 0;
    hr.setAttribute("role", "separator");
    hr.addEventListener("keydown", (ev) => blocksAtomKey(el, root, ev));
    body.append(hr);
    root._focus = hr;
  } else if (b.type === "table") blocksTableBuild(el, root, b, body);
  else if (b.type === "image") blocksImageBuild(el, root, b, body);
  else if (b.type === "synced") blocksSyncedBuild(el, root, body);
  else if (b.type === "view") blocksViewBuild(el, root, body);
  else if (BLOCKS_POINTING.includes(b.type)) blocksPointBuild(el, root, b, body);
  else if (b.type === "equation") blocksEquationBuild(el, root, b, body);
  else if (b.type !== "columns") {
    root._text = root._focus = blocksTextEl(el, b);
    body.append(root._text);
    if (b.type === "code") body.append(blocksLangInput(el, root, b));
    if (b.type === "toggle") blocksToggleBuild(el, root, b, body);
  }
  blocksRefresh(el, root, b);
  return root;
}

function blocksLangInput(el, root, b) {
  const input = UI.h("input", "ui-block-lang");
  input.placeholder = UI.t("blocks.code_language");
  input.maxLength = 32;
  input.setAttribute("aria-label", UI.t("blocks.code_language"));
  input.readOnly = !!el._node.p.readonly;
  input.value = b.language;
  input.addEventListener("input", () => {
    el._blocks[blocksFind(el, root.dataset.id)].language = input.value.replace(/[^\w+#.-]/g, "");
    blocksCommit(el);
  });
  return input;
}

/** Applies to the DOM of an existing block what changed in the data: task mark, text, toggle, table, image, highlight. */
function blocksRefresh(el, dom, b) {
  if (b.type === "synced") return blocksSyncedDraw(el, dom, b);
  if (b.type === "view") return; // what is inside belongs to the app
  const t = dom._text;
  dom.classList.toggle("checked", b.checked);
  const own = ":scope > .ui-block-body >"; // not the ones of the blocks inside a toggle
  dom.querySelector(`${own} .ui-block-check`)?.setAttribute("aria-checked", String(b.checked));
  const lang = dom.querySelector(`${own} .ui-block-lang`);
  if (lang && lang.value !== b.language) lang.value = b.language;
  if (t && blocksRead(t, b.type) !== b.text) blocksFill(t, b);
  blocksContainerRefresh(dom, b);
  if (b.type === "table") blocksTableRefresh(el, dom, b);
  if (b.type === "image") blocksImageRefresh(el, dom, b);
  if (BLOCKS_POINTING.includes(b.type)) blocksPointRefresh(el, dom, b);
  if (b.type === "equation") blocksEquationDraw(dom, b);
  blocksHighlight(el, dom, b);
}

// The highlight comes from Python (`hl`: id -> [text, html]); it only applies if the text is still the same and the block is not focused.
function blocksHighlight(el, dom, b) {
  const t = dom._text;
  const hl = el._hl[b.id];
  if (b.type !== "code" || !hl || hl[0] !== b.text || t === document.activeElement || t.dataset.hl === hl[1]) return;
  t.innerHTML = hl[1]; // html from `highlight` (already escaped by Python)
  t.dataset.hl = hl[1];
}

function blocksNumbers(el) {
  const counts = [];
  for (const b of blocksOrder(el)) {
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

/** Syncs the DOM with `_blocks`: creates, swaps, moves and removes blocks; focus returns to the same block and position. */
function blocksSync(el) {
  if (!el._blocks.length && !el._node.p.readonly) el._blocks.push(blocksNew(el));
  const active = document.activeElement;
  const own = el.contains(active) ? active.closest(".ui-block") : null;
  const at = own?.contains(active) && active.classList.contains("ui-block-text") ? blocksCaret(active) : null;
  const keep = new Map();
  blocksRootCheck(el);
  for (const b of blocksShown(el)) {
    let dom = el._doms.get(b.id);
    if (!dom || dom._sig !== blocksSig(b)) dom = blocksBuild(el, b);
    else blocksRefresh(el, dom, b);
    keep.set(b.id, dom);
  }
  for (const [id, dom] of el._doms) {
    if (keep.get(id) === dom) continue;
    blocksPdfDispose(dom); // a viewer goes with its block
    blocksViewPark(el, dom);
  }
  el._doms = keep;
  blocksPlaceAll(el, keep);
  blocksViewPlace(el);
  blocksNumbers(el);
  blocksSelPaint(el);
  if (!own || el.contains(document.activeElement)) return;
  // what had the focus moved with its view
  if (blocksInView(el, active)) active.focus({ preventScroll: true });
  else if (keep.has(own.dataset.id)) blocksFocus(el, own.dataset.id, at);
}

/** Focus on block `id`; in a text block, the cursor goes to `offset` (`null` = end). */
function blocksFocus(el, id, offset = null) {
  const f = blocksFocusable(el._doms.get(id));
  if (!f) {
    const kid = el._blocks.find((b) => b.parent === id); // columns hold no text: the cursor goes to the first block inside
    if (kid) blocksFocus(el, kid.id, offset);
    return;
  }
  f.focus();
  if (f.classList.contains("ui-block-text")) blocksPlace(f, offset);
}

function blocksRetype(el, b, type, text = b.text) {
  const more =
    {
      divider: [["paragraph", 0]],
      columns: [
        ["paragraph", 0],
        ["paragraph", 1],
      ],
    }[type] || []; // blocks that come with it
  if (more.length && blocksFull(el, more.length)) return;
  if (BLOCKS_CONTAINERS.includes(b.type) && type !== b.type) blocksPromote(el, b);
  b.type = type;
  b.text = ["divider", "table", "columns", "file", "pdf", "bookmark"].includes(type) ? "" : text;
  if (!BLOCK_LISTS.includes(type)) b.indent = 0;
  for (const [field, owner] of Object.entries(BLOCKS_OWN))
    if (!owner.includes(type)) b[field] = structuredClone(BLOCKS_DEFAULT[field]);
  if (type === "table") Object.assign(b, { rows: Array.from({ length: 3 }, () => ["", "", ""]), header: true });
  if (type === "toggle") b.open = true;
  const added = more.map(([kind, col]) => {
    const nb = blocksNew(el, kind, "", 0, type === "columns" ? { parent: b.id, col } : b);
    el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
    return nb;
  });
  blocksSync(el);
  const first = added[0] || b;
  blocksFocus(el, first.id, first === b && (type === "code" || !text) ? 0 : null);
  blocksSay(el, BLOCK_LABELS[type]);
  blocksCommit(el, true);
}

UI.blocksDraw = { blocksRetype };
