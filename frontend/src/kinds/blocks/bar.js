// BlockEditor, the floating format bar: it shows over selected text (bold, italic, underline, strike, highlight, code, colour, link). Mouse
// buttons keep the selection; the keyboard reaches the bar with Alt+F10 (arrows move, Esc goes back to the text).
// The panel is `popover="manual"` (focus stays in the text) and uses popover.js positioning.

const BLOCKS_BAR_GAP = 8; // px between the bar and the selection
const BLOCKS_BAR_ACTIONS = [
  ["bold", "B", "format.bold", "b"],
  ["italic", "I", "format.italic", "i"],
  ["underline", "U", "format.underline", "u"],
  ["strike", "S", "format.strike", "s"],
  ["highlight", "H", "format.highlight", "h"],
  ["code", "</>", "format.code", "e"],
  ["color", "A", "format.colour"],
  ["link", "format.link_text", "format.link"],
];
const BLOCKS_TONE_NAMES = UI.tmap({
  muted: "blocks.tone.muted",
  destructive: "blocks.tone.destructive",
  success: "blocks.tone.success",
  warning: "blocks.tone.warning",
  info: "blocks.tone.info",
});

function blocksBarInit(el) {
  const panel = UI.h("div", "ui-menu ui-blocks-bar");
  panel.setAttribute("popover", "manual");
  panel.setAttribute("role", "toolbar");
  panel.setAttribute("aria-label", UI.t("blocks.format"));
  const keep = (btn) => btn.addEventListener("pointerdown", (ev) => ev.preventDefault()); // keeps the text selection
  const buttons = BLOCKS_BAR_ACTIONS.map(([name, label, tip]) => {
    const btn = UI.h("button", `ui-button ghost sm ui-blocks-bar-${name}`, UI.t(label));
    btn.type = "button";
    btn.title = UI.t(tip);
    btn.setAttribute("aria-label", UI.t(tip));
    keep(btn);
    btn.addEventListener("click", () => blocksBarAct(el, name));
    return btn;
  });
  const swatches = ["", ...BLOCKS_TONES].map((tone) => {
    const btn = UI.h("button", `ui-blocks-swatch${tone ? ` t-${tone}` : ""}`, tone ? "A" : "×");
    btn.type = "button";
    btn.setAttribute("aria-label", tone ? BLOCKS_TONE_NAMES[tone] : UI.t("blocks.color_default"));
    keep(btn);
    btn.addEventListener("click", () => blocksBarColor(el, tone));
    return btn;
  });
  const input = UI.h("input", "ui-blocks-bar-url");
  input.placeholder = "https://";
  input.setAttribute("aria-label", UI.t("blocks.link_address"));
  input.addEventListener("keydown", (ev) => blocksLinkKey(el, ev));
  const extra = (el._node.p.text_actions || []).map((a) => {
    const btn = UI.h("button", "ui-button ghost sm ui-blocks-bar-app");
    btn.type = "button";
    btn.disabled = !!a.disabled;
    if (a.icon) btn.append(UI.icon(a.icon, 16));
    btn.append(a.text);
    keep(btn);
    btn.addEventListener("click", () => blocksBarTell(el, a.i));
    return btn;
  });
  panel.append(...buttons, ...extra, ...swatches, input);
  panel.addEventListener("keydown", (ev) => blocksBarKey(el, ev));
  el._bar = {
    panel,
    buttons,
    extra,
    swatches,
    input,
    t: null,
    range: null,
    linking: false,
    coloring: false,
    dismissed: false,
  };
  el.append(panel);
  el._onSel = () => el.isConnected && blocksBarSync(el); // the kind's `removed` drops the listener
  document.addEventListener("selectionchange", el._onSel);
}

function blocksBarText(el) {
  const sel = getSelection();
  const node = sel.anchorNode && blocksElement(sel.anchorNode);
  const t = node?.closest(".ui-block-text");
  if (blocksInView(el, t)) return null; // an editor inside a view has a bar of its own
  const ok = t && el.contains(t) && t.contentEditable === "true" && !sel.isCollapsed && t.contains(sel.focusNode);
  return ok ? t : null;
}

const blocksBarOpen = (bar) => bar.panel.matches(":popover-open");

function blocksBarHide(bar) {
  bar.coloring = false;
  bar.panel.classList.remove("coloring");
  if (blocksBarOpen(bar)) bar.panel.hidePopover();
}

/** Shows the bar over the selected text (text blocks only) and marks what is already applied. */
function blocksBarSync(el) {
  const bar = el._bar;
  if (bar.linking || bar.panel.contains(document.activeElement)) return;
  const t = blocksBarText(el);
  if (!t) {
    bar.dismissed = false; // a new selection shows the bar again
    return blocksBarHide(bar);
  }
  if (bar.dismissed) return;
  bar.t = t;
  const held = blocksFind(el, t.closest(".ui-block").dataset.id) >= 0; // not in the copy of another document's block
  for (const btn of bar.extra) btn.hidden = !held;
  bar.panel.classList.remove("linking");
  bar.panel.classList.toggle("coloring", bar.coloring);
  if (!blocksBarOpen(bar)) bar.panel.showPopover();
  const rect = getSelection().getRangeAt(0).getBoundingClientRect();
  positionPanel(bar.panel, null, { point: { x: rect.left, y: rect.top - bar.panel.offsetHeight - BLOCKS_BAR_GAP } });
  const within = (tag) => blocksElement(getSelection().anchorNode).closest(tag);
  const on = {
    bold: document.queryCommandState("bold"),
    italic: document.queryCommandState("italic"),
    underline: !!within("u"),
    strike: !!within("s,strike,del"),
    highlight: !!within("mark"),
    code: !!within("code"),
    color: !!within("[data-color]"),
    link: !!within("a:not([data-page])"),
  };
  for (const [k, [name]] of BLOCKS_BAR_ACTIONS.entries()) bar.buttons[k].setAttribute("aria-pressed", String(on[name]));
}

/** Back from the bar to the selection in the text (after Alt+F10 the buttons act on the saved range). */
function blocksBarBack(el) {
  const bar = el._bar;
  if (!bar.range || !bar.t?.isConnected) return;
  bar.t.focus();
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(bar.range);
}

/** Alt+F10 in the text: focus goes to the first button of the bar (it needs a selection, so a visible bar). */
function blocksBarFocus(el) {
  const bar = el._bar;
  if (!blocksBarOpen(bar)) return false;
  bar.range = getSelection().getRangeAt(0).cloneRange();
  bar.buttons[0].focus();
  return true;
}

function blocksBarKey(el, ev) {
  const bar = el._bar;
  const shown = [...bar.panel.querySelectorAll("button")].filter((b) => b.offsetParent);
  const at = shown.indexOf(document.activeElement);
  const step = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
  if (ev.key === "Escape" && !bar.linking) {
    ev.preventDefault();
    ev.stopPropagation();
    bar.coloring = false;
    blocksBarBack(el);
    blocksBarSync(el);
  } else if (step && at >= 0) {
    ev.preventDefault();
    shown[(at + step + shown.length) % shown.length].focus();
  } else if ((ev.key === "Home" || ev.key === "End") && at >= 0) {
    ev.preventDefault();
    shown[ev.key === "Home" ? 0 : shown.length - 1].focus();
  }
}

function blocksBarAct(el, name) {
  const bar = el._bar;
  const t = bar.t;
  if (!t) return;
  if (bar.panel.contains(document.activeElement)) blocksBarBack(el);
  const key = BLOCKS_BAR_ACTIONS.find((a) => a[0] === name)[3];
  if (name === "link") blocksLinkOpen(el, t);
  else if (name === "color") {
    bar.coloring = !bar.coloring;
    blocksBarSync(el);
  } else blocksApply(el, t, key);
}

/** One of the app's own buttons (`text_actions=`): Python gets the block and the piece of its text. */
function blocksBarTell(el, key) {
  const bar = el._bar;
  if (bar.panel.contains(document.activeElement)) blocksBarBack(el);
  const b = el._blocks[blocksFind(el, bar.t.closest(".ui-block").dataset.id)];
  const [start, end] = blocksSpan(bar.t, b.type);
  if (start < end) blocksTell(el, "text_action", [b.id, start, end, key]);
}

function blocksBarColor(el, tone) {
  const bar = el._bar;
  if (bar.panel.contains(document.activeElement)) blocksBarBack(el);
  bar.coloring = false;
  blocksSetColor(bar.t, tone);
  blocksInput(el, bar.t);
  blocksBarSync(el);
}

function blocksLinkOpen(el, t) {
  const sel = getSelection();
  const bar = el._bar;
  if (!sel.rangeCount || sel.isCollapsed || !t.contains(sel.anchorNode)) return;
  blocksBarSync(el);
  bar.range = sel.getRangeAt(0).cloneRange();
  bar.linking = true;
  bar.panel.classList.add("linking");
  bar.input.value = blocksElement(sel.anchorNode).closest("a")?.getAttribute("href") || "";
  bar.input.removeAttribute("aria-invalid");
  bar.input.focus();
}

function blocksLinkKey(el, ev) {
  const bar = el._bar;
  if (ev.key.toLowerCase() === "k" && (ev.ctrlKey || ev.metaKey)) {
    ev.preventDefault();
    return ev.stopPropagation(); // Ctrl+K in the prompt does not open the command palette either
  }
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
  blocksBarBack(el);
  if (ev.key === "Enter") {
    if (url) document.execCommand("createLink", false, url);
    else document.execCommand("unlink");
    blocksInput(el, bar.t);
  }
  blocksBarSync(el);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
/** Esc in the text: hides the bar until the next selection. `false` if there was no bar. */
function blocksBarEscape(el) {
  const bar = el._bar;
  if (!blocksBarOpen(bar)) return false;
  bar.dismissed = true;
  blocksBarHide(bar);
  return true;
}

UI.blocksBar = { blocksBarInit, blocksBarFocus, blocksBarEscape, blocksLinkOpen };
