// MarkdownEditor: the text lives in a `<textarea>` with transparent text; a mirror behind it (md-tokens.js) draws the
// same characters with the Markdown syntax in classes. Caret, selection, IME, undo and spellcheck stay native. The
// preview HTML comes from Python (`render_markdown`). Typing goes through the `typing` helper of the other fields.

const MD_MODES = [
  ["live", "Live"],
  ["source", "Source"],
  ["split", "Split"],
  ["preview", "Preview"],
];
const MD_TOOLS = [
  ["bold", "Bold (Ctrl+B)"],
  ["italic", "Italic (Ctrl+I)"],
  ["strike", "Strikethrough"],
  ["code", "Code (Ctrl+E)"],
  ["link", "Link (Ctrl+K)"],
  ["heading", "Heading"],
  ["bullet", "Bulleted list"],
  ["number", "Numbered list"],
  ["task", "Task list"],
  ["quote", "Quote"],
  ["codeblock", "Code block"],
];
const MD_SPLIT_STEP = 2; // % per arrow key; Shift moves more
const MD_SPLIT_BIG = 10;
const MD_SPLIT_MIN = 20; // % each side keeps at least

function mdButton(label, text) {
  const btn = UI.h("button", "ui-button ghost sm ui-mdedit-btn", text);
  btn.type = "button";
  btn.title = label;
  btn.setAttribute("aria-label", label);
  btn.addEventListener("pointerdown", (ev) => ev.preventDefault()); // the textarea keeps the focus and the selection
  return btn;
}

function mdToolbar(el) {
  const bar = UI.h("div", "ui-mdedit-bar");
  bar.setAttribute("role", "toolbar");
  const fmt = UI.h("div", "ui-mdedit-fmt");
  el._tools = MD_TOOLS.map(([name, label]) => {
    const btn = mdButton(label);
    btn.classList.add("icon-only");
    btn.append(UI.icon(el._node.p.icons[name], 16));
    btn.addEventListener("click", () => UI.mdEdit.act(el._ta, name));
    return btn;
  });
  fmt.append(...el._tools);
  const modes = UI.h("div", "ui-mdedit-modes");
  modes.setAttribute("role", "group");
  modes.setAttribute("aria-label", "View");
  el._modes = MD_MODES.map(([mode, text]) => {
    const btn = mdButton(`${text} view`, text);
    btn.dataset.mode = mode;
    btn.addEventListener("click", () => mdSetMode(el, mode, true));
    return btn;
  });
  modes.append(...el._modes);
  bar.append(fmt, modes);
  bar.addEventListener("keydown", (ev) => mdBarKey(bar, ev));
  bar.addEventListener("focusin", (ev) => mdRoving(el, ev.target));
  el._fmt = fmt;
  return bar;
}

const mdShown = (bar) => [...bar.querySelectorAll("button:not(:disabled)")].filter((b) => !b.closest("[hidden]"));

/** Arrows, Home and End move along the toolbar. */
function mdBarKey(bar, ev) {
  const all = mdShown(bar);
  const at = all.indexOf(document.activeElement);
  const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: all.length - 1 }[ev.key];
  if (at < 0 || to === undefined) return;
  ev.preventDefault();
  all[(to + all.length) % all.length].focus();
}

/** Only one button of the toolbar is in the tab order: the one with the focus, or the first. */
function mdRoving(el, active) {
  const all = mdShown(el._bar);
  for (const btn of el._bar.querySelectorAll("button")) btn.tabIndex = btn === (active || all[0]) ? 0 : -1;
}

function mdSetMode(el, mode, emit) {
  if (el.dataset.mode === mode) return;
  el.dataset.mode = mode;
  mdSplit(el, el._percent);
  for (const btn of el._modes) btn.setAttribute("aria-pressed", String(btn.dataset.mode === mode));
  el._mirror.scrollTop = el._ta.scrollTop;
  if (emit) UI.emit(el._node.id, "mode", mode);
}

// ---------------------------------------------------------------- mirror and preview

function mdPaint(el) {
  el._lines = UI.mdTokens.mdMirror(el._mirror, el._ta.value);
  el._cur = null;
  mdCaret(el);
}

/** Marks the line with the caret: the markers of the others are dimmer in the live view. */
function mdCaret(el) {
  const { selectionStart: at, value } = el._ta;
  const line = document.activeElement === el._ta ? value.slice(0, at).split("\n").length - 1 : -1;
  if (line === el._cur) return;
  el._lines[el._cur]?.classList.remove("cur");
  el._lines[line]?.classList.add("cur");
  el._cur = line;
}

function mdPreview(el, html) {
  const top = el._preview.scrollTop;
  el._preview.innerHTML = html || "";
  enableCopy(el._preview);
  drawMermaid(el._preview);
  el._preview.scrollTop = top;
}

/** Scroll of one pane to the same proportion in the other (the texts differ in height, so it is rough). */
function mdSyncScroll(el, from, to) {
  if (el.dataset.mode !== "split") return;
  const room = (box) => Math.max(1, box.scrollHeight - box.clientHeight);
  const goal = (from.scrollTop / room(from)) * room(to);
  if (Math.abs(goal - to.scrollTop) > 1) to.scrollTop = goal;
}

function mdSetText(el, text) {
  const ta = el._ta;
  const at = Math.min(ta.selectionStart, text.length);
  ta.value = text;
  ta.setSelectionRange(at, at);
  mdPaint(el);
}

// ---------------------------------------------------------------- split divider

function mdSplit(el, percent) {
  const p = Math.min(100 - MD_SPLIT_MIN, Math.max(MD_SPLIT_MIN, percent));
  el._src.style.flex = el.dataset.mode === "split" ? `0 0 ${p}%` : ""; // the other views let the source fill the box
  el._handle.setAttribute("aria-valuenow", String(Math.round(p)));
  el._percent = p;
}

function mdHandle(el) {
  const h = UI.h("div", "ui-resizable-handle ui-mdedit-handle");
  h.setAttribute("role", "separator");
  h.setAttribute("aria-label", "Resize the editor and the preview");
  h.setAttribute("aria-orientation", "vertical");
  h.setAttribute("aria-valuemin", String(MD_SPLIT_MIN));
  h.setAttribute("aria-valuemax", String(100 - MD_SPLIT_MIN));
  h.tabIndex = 0;
  h.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    ev.preventDefault();
    h.setPointerCapture(ev.pointerId);
    h._drag = ev.pointerId;
  });
  h.addEventListener("pointermove", (ev) => {
    if (h._drag !== ev.pointerId) return;
    const box = el._body.getBoundingClientRect();
    mdSplit(el, ((ev.clientX - box.left) / box.width) * 100);
  });
  h.addEventListener("pointerup", () => {
    h._drag = null;
  });
  h.addEventListener("keydown", (ev) => {
    const step = (ev.shiftKey ? MD_SPLIT_BIG : MD_SPLIT_STEP) * { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
    if (!step) return;
    ev.preventDefault();
    mdSplit(el, el._percent + step);
  });
  return h;
}

// ---------------------------------------------------------------- the kind

function mdTextarea(el, node) {
  const ta = UI.h("textarea", "ui-mdedit-ta");
  ta.spellcheck = true;
  const out = typing(ta, node, (v) => UI.emit(el._node.id, "change", v));
  ta._typing = out;
  ta.addEventListener("input", () => {
    mdPaint(el);
    out.schedule();
  });
  ta.addEventListener("scroll", () => {
    el._mirror.scrollTop = ta.scrollTop;
    mdSyncScroll(el, ta, el._preview);
  });
  ta.addEventListener("keydown", (ev) => UI.mdEdit.key(ta, ev));
  ta.addEventListener("paste", (ev) => UI.mdEdit.paste(ta, ev));
  for (const name of ["keyup", "pointerup", "focus", "blur", "mdcaret"]) ta.addEventListener(name, () => mdCaret(el));
  return ta;
}

function mdApply(el, p) {
  const ta = el._ta;
  ta.value = p.value ?? "";
  ta.placeholder = p.placeholder || "";
  ta.readOnly = !!p.readonly;
  ta.setAttribute("aria-label", p.label || "Markdown editor");
  el._bar.setAttribute("aria-label", `${p.label || "Markdown editor"} toolbar`);
  el._bar.hidden = !p.toolbar;
  el._fmt.hidden = !!p.readonly;
  el.style.height = p.height || "";
  mdPaint(el);
  mdPreview(el, p.html);
}

UI.kind("md-editor", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-mdedit");
    el._node = node; // the core sets it after `create`; the toolbar and the textarea need it before
    el._bar = mdToolbar(el);
    el._mirror = UI.h("pre", "ui-mdedit-mirror");
    el._mirror.setAttribute("aria-hidden", "true");
    el._ta = mdTextarea(el, node);
    el._src = UI.h("div", "ui-mdedit-src");
    el._src.append(el._mirror, el._ta);
    el._preview = UI.h("div", "ui-markdown ui-mdedit-preview");
    el._preview.addEventListener("scroll", () => mdSyncScroll(el, el._preview, el._ta));
    el._handle = mdHandle(el);
    el._body = UI.h("div", "ui-resizable ui-mdedit-body");
    el._body.append(el._src, el._handle, el._preview);
    el.append(el._bar, el._body);
    mdSplit(el, 50);
    mdApply(el, node.p);
    mdSetMode(el, node.p.mode, false);
    mdRoving(el);
    return el;
  },
  removed(el) {
    el._ta._typing.flush();
  },
  update(el, prop, value) {
    const ta = el._ta;
    if (prop === "value") {
      if (ta._typing.pending() || ta._typing.isEcho(value ?? "")) return true; // a patch of an older text
      if (ta.value !== (value ?? "") && value !== ta._sent) mdSetText(el, value ?? "");
      ta._sent = undefined;
    } else if (prop === "html") mdPreview(el, value);
    else if (prop === "mode") mdSetMode(el, value, false);
    else if (prop === "placeholder") ta.placeholder = value || "";
    else if (prop === "height") el.style.height = value || "";
    else if (prop === "toolbar") el._bar.hidden = !value;
    else if (prop === "readonly") {
      ta.readOnly = !!value;
      el._fmt.hidden = !!value;
      mdRoving(el);
    } else if (prop === "label") ta.setAttribute("aria-label", value || "Markdown editor");
    else return prop === "debounce" || prop === "icons";
    return true;
  },
});
