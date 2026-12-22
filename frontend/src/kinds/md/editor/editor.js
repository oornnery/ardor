// MarkdownEditor: "source" and "split" keep the text in a `<textarea>` with transparent text; a mirror behind it
// (md/tokens.js) draws the same characters with the Markdown syntax in classes. Caret, selection, IME, undo and
// spellcheck stay native. "live" is a `contenteditable` with one element per line (md/live/live.js). The preview HTML comes
// from Python (`render_markdown`). Typing goes through the `typing` helper of the other fields: one for both views.

const MD_MODES = [
  ["live", "md.mode.live"],
  ["source", "md.mode.source"],
  ["split", "md.mode.split"],
  ["preview", "md.mode.preview"],
];
const MD_TOOLS = [
  ["bold", "md.tool.bold"],
  ["italic", "md.tool.italic"],
  ["strike", "md.tool.strike"],
  ["code", "md.tool.code"],
  ["link", "md.tool.link"],
  ["heading", "md.tool.heading"],
  ["bullet", "md.tool.bullet"],
  ["number", "md.tool.number"],
  ["task", "md.tool.task"],
  ["quote", "md.tool.quote"],
  ["codeblock", "md.tool.codeblock"],
];
const MD_SPLIT_STEP = 2; // % per arrow key; Shift moves more
const MD_SPLIT_BIG = 10;
const MD_SPLIT_MIN = 20; // % each side keeps at least

function mdButton(label, text) {
  const btn = UI.h("button", "ui-button ghost sm ui-mdedit-btn", text);
  btn.type = "button";
  btn.title = label;
  btn.setAttribute("aria-label", label);
  btn.addEventListener("pointerdown", (ev) => ev.preventDefault()); // the editor keeps the focus and the selection
  return btn;
}

function mdToolbar(el) {
  const bar = UI.h("div", "ui-mdedit-bar");
  bar.setAttribute("role", "toolbar");
  const fmt = UI.h("div", "ui-mdedit-fmt");
  el._tools = MD_TOOLS.map(([name, label]) => {
    const btn = mdButton(UI.t(label));
    btn.classList.add("icon-only");
    btn.append(UI.icon(el._node.p.icons[name], 16));
    btn.addEventListener("click", () => UI.mdEdit.act(mdModel(el), name));
    return btn;
  });
  fmt.append(...el._tools);
  const modes = UI.h("div", "ui-mdedit-modes");
  modes.setAttribute("role", "group");
  modes.setAttribute("aria-label", UI.t("md.view"));
  el._modes = MD_MODES.map(([mode, text]) => {
    const btn = mdButton(UI.t("md.mode_view", { mode: UI.t(text) }), UI.t(text));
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

/** The text model that has the view on screen. */
const mdModel = (el) => (el.dataset.mode === "live" ? el._live : el._tam);

/** The text and the selection go to the editor that shows next (live and the textarea views are two editors). */
function mdHandOver(el, mode) {
  const was = el.dataset.mode;
  if (!was || (was === "live") === (mode === "live")) return;
  const from = mdModel(el);
  const [a, b] = [from.selectionStart, from.selectionEnd];
  el._typing.flush();
  if (mode === "live") {
    el._live.setText(from.value);
    el._live.sel = [a, b];
  } else {
    el._ta.value = from.value;
    el._ta.setSelectionRange(a, b);
    mdPaint(el);
  }
}

function mdSetMode(el, mode, emit) {
  if (el.dataset.mode === mode) return;
  mdHandOver(el, mode);
  el.dataset.mode = mode;
  mdSplit(el, el._percent);
  for (const btn of el._modes) btn.setAttribute("aria-pressed", String(btn.dataset.mode === mode));
  el._mirror.scrollTop = el._ta.scrollTop;
  if (emit) UI.emit(el._node.id, "mode", mode);
}

// ---------------------------------------------------------------- mirror and preview

function mdPaint(el) {
  UI.mdTokens.mdMirror(el._mirror, el._ta.value);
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

/** A text from Python in the view on screen; the caret stays where it was, as far as the new text goes. */
function mdSetText(el, text) {
  if (el.dataset.mode === "live") return el._live.replaceAll(text);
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
  h.setAttribute("aria-label", UI.t("md.resize"));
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

function mdTextarea(el) {
  const ta = UI.h("textarea", "ui-mdedit-ta");
  ta.spellcheck = true;
  el._tam = UI.md.textareaModel(ta);
  ta.addEventListener("input", () => {
    mdPaint(el);
    el._typing.schedule();
  });
  ta.addEventListener("scroll", () => {
    el._mirror.scrollTop = ta.scrollTop;
    mdSyncScroll(el, ta, el._preview);
  });
  ta.addEventListener("keydown", (ev) => UI.mdEdit.key(el._tam, ev));
  ta.addEventListener("paste", (ev) => UI.mdEdit.paste(el._tam, ev));
  return ta;
}

function mdLive(el) {
  const live = UI.md.live(UI.t("md.label"));
  live.onEdit = () => el._typing.schedule();
  live.box.setAttribute("aria-description", UI.t("md.live_help"));
  // inside a textbox the lines are presentational, so a task cannot be a checkbox: the change is spoken from here
  el._status = UI.h("div", "ui-mdedit-status");
  el._status.setAttribute("role", "status");
  live.onTask = (done, text) => {
    el._status.textContent = UI.t(done ? "md.task_done" : "md.task_open", { text });
  };
  UI.md.wire(live);
  return live;
}

/** One `typing` helper (debounce, echoes) for the two editors: it reads the text of the one on screen. */
function mdTyping(el, node) {
  const control = {
    get value() {
      return mdModel(el).value;
    },
    addEventListener: (name, fn) => {
      el._ta.addEventListener(name, fn);
      el._live.addEventListener(name, fn);
    },
  };
  el._ctl = control;
  return typing(control, node, (v) => UI.emit(el._node.id, "change", v));
}

function mdPlaceholder(el, text) {
  el._ta.placeholder = text || "";
  el._live.box.dataset.placeholder = text || "";
}

function mdReadonly(el, on) {
  el._ta.readOnly = !!on;
  el._live.setReadOnly(!!on);
  el._fmt.hidden = !!on;
}

function mdLabel(el, text) {
  const label = text || UI.t("md.label");
  el._ta.setAttribute("aria-label", label);
  el._live.box.setAttribute("aria-label", label);
  el._bar.setAttribute("aria-label", UI.t("md.toolbar", { label }));
}

function mdApply(el, p) {
  const ta = el._ta;
  ta.value = p.value ?? "";
  el._live.setText(ta.value);
  mdPlaceholder(el, p.placeholder);
  mdReadonly(el, p.readonly);
  mdLabel(el, p.label);
  el._bar.hidden = !p.toolbar;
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
    el._ta = mdTextarea(el);
    el._live = mdLive(el);
    el._typing = mdTyping(el, node);
    el._src = UI.h("div", "ui-mdedit-src");
    el._src.append(el._mirror, el._ta);
    el._preview = UI.h("div", "ui-markdown ui-mdedit-preview");
    el._preview.addEventListener("scroll", () => mdSyncScroll(el, el._preview, el._ta));
    el._handle = mdHandle(el);
    el._body = UI.h("div", "ui-resizable ui-mdedit-body");
    el._body.append(el._src, el._live.box, el._status, el._handle, el._preview);
    el.append(el._bar, el._body);
    mdSplit(el, 50);
    mdApply(el, node.p);
    mdSetMode(el, node.p.mode, false);
    mdRoving(el);
    return el;
  },
  removed(el) {
    el._typing.flush();
    UI.md.destroy(el._live);
  },
  update(el, prop, value) {
    if (prop === "value") {
      const text = value ?? "";
      if (el._typing.pending() || el._typing.isEcho(text)) return true; // a patch of an older text
      if (mdModel(el).value !== text && text !== el._ctl._sent) mdSetText(el, text);
      el._ctl._sent = undefined;
    } else if (prop === "html") mdPreview(el, value);
    else if (prop === "mode") mdSetMode(el, value, false);
    else if (prop === "placeholder") mdPlaceholder(el, value);
    else if (prop === "height") el.style.height = value || "";
    else if (prop === "toolbar") el._bar.hidden = !value;
    else if (prop === "readonly") {
      mdReadonly(el, value);
      mdRoving(el);
    } else if (prop === "label") mdLabel(el, value);
    else return prop === "debounce" || prop === "icons";
    return true;
  },
});
