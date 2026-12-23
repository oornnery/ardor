// BlockEditor, inline text: the line markdown a block holds <-> DOM nodes, the marks (bold, italic, strike, underline,
// highlight, code, link, colour, page link, mention) and the cursor helpers. Python checks the same text; the page only builds nodes with
// `append` and `textContent`, never HTML.

const BLOCKS_INLINE =
  /`([^`]+)`|\*\*(\*[^*]+\*|.+?)\*\*|~~(.+?)~~|\*([^*\s](?:[^*]*[^*\s])?)\*|<u>((?:(?!<u>).)+?)<\/u>|==([^=\s](?:[^=]*[^=\s])?)==|\[([^\][]{1,500})\]\(([^)\s(]{1,2048})\)/g;
const BLOCKS_SAFE_LINK = /^(?:https?:|mailto:)/i;
const BLOCKS_REF = /^[\w.~:/@+-]{1,128}$/; // a page or mention id (Python checks the same)
const BLOCKS_TONES = ["muted", "destructive", "success", "warning", "info"]; // the same as `TONES` in Python
const BLOCKS_BAD_MARK = /\]\((color|page|mention):((?:[^()\s]|\uFEFF)*)\)/g; // Python reads U+FEFF as a letter
const BLOCKS_WRAP = {
  B: "**",
  STRONG: "**",
  I: "*",
  EM: "*",
  CODE: "`",
  S: "~~",
  STRIKE: "~~",
  DEL: "~~",
  U: "<u>",
  MARK: "==",
};

// ---------------------------------------------------------------- line markdown <-> DOM

/** The node for a mark `[label](kind:value)` (`color`, `page` or `mention`), or `null` when it is not valid. */
function blocksMark(kind, value) {
  if (kind === "color" && BLOCKS_TONES.includes(value)) {
    const span = UI.h("span", `ui-block-tone t-${value}`);
    span.dataset.color = value;
    return span;
  }
  if (!BLOCKS_REF.test(value) || (kind !== "page" && kind !== "mention")) return null;
  if (kind === "mention") {
    const span = UI.h("span", "ui-block-ref mention");
    span.dataset.mention = value;
    return span;
  }
  const a = UI.h("a", "ui-block-ref page");
  a.dataset.page = value;
  a.setAttribute("role", "link");
  return a;
}

/** A `[x](color:…)` in the text that names no colour, page or person would be refused by Python: it stays as text. So
 *  does a page or a person that is not `known` (`page:id`, `mention:id`). */
const blocksSafe = (text, known = () => true) =>
  text.replace(BLOCKS_BAD_MARK, (all, kind, value) =>
    blocksMark(kind, value) && (kind === "color" || known(`${kind}:${value}`)) ? all : `] (${kind}:${value})`,
  );

/** The first `max` characters, never half of an emoji. */
const blocksCut = (text, max) =>
  text.length > max ? text.slice(0, Math.max(max, 0)).replace(/[\uD800-\uDBFF]$/, "") : text;

function blocksInline(parent, text) {
  let last = 0;
  for (const m of text.matchAll(BLOCKS_INLINE)) {
    parent.append(text.slice(last, m.index));
    const [all, code, bold, strike, italic, under, mark, label, url] = m;
    const wrapped = bold || strike || italic || under || mark;
    let node = null;
    if (code) parent.append(UI.h("code", "", code));
    else if (wrapped) node = UI.h(bold ? "strong" : strike ? "s" : italic ? "em" : under ? "u" : "mark");
    else if (BLOCKS_SAFE_LINK.test(url)) {
      node = UI.h("a");
      node.href = url;
      node.rel = "noopener noreferrer";
    } else node = blocksMark(...url.split(/:(.*)/s, 2));
    if (node) {
      blocksInline(node, wrapped || label);
      parent.append(node);
    } else if (!code) parent.append(all);
    last = m.index + all.length;
  }
  parent.append(text.slice(last));
}

const blocksWrapLink = (inner, target) => (/[\][]/.test(inner) ? inner : `[${inner}](${target})`);

/** The mark of an element as `[label](target)`: link, colour, page link or mention; `null` for anything else. */
function blocksTarget(n) {
  const { page, mention, color } = n.dataset;
  if (n.tagName === "A" && page && BLOCKS_REF.test(page)) return `page:${page}`;
  if (n.tagName === "SPAN" && mention && BLOCKS_REF.test(mention)) return `mention:${mention}`;
  if (n.tagName === "SPAN" && BLOCKS_TONES.includes(color)) return `color:${color}`;
  const href = n.tagName === "A" ? n.getAttribute("href") || "" : "";
  return BLOCKS_SAFE_LINK.test(href) && !/[\s()]/.test(href) ? href : null;
}

/** The line markdown of what is inside `node` (plain text and the marks above). */
function blocksMd(node) {
  let out = "";
  for (const n of node.childNodes) {
    if (n.nodeType === Node.TEXT_NODE) out += n.nodeValue.replaceAll(" ", " ");
    else if (n.nodeType === Node.ELEMENT_NODE) {
      const inner = blocksMd(n);
      const mark = BLOCKS_WRAP[n.tagName];
      const target = mark ? null : blocksTarget(n);
      if (!inner || n.tagName === "BR") continue;
      if (mark) out += mark + inner + (mark === "<u>" ? "</u>" : mark);
      else out += target ? blocksWrapLink(inner, target) : inner;
    }
  }
  return out;
}

// In code the browser adds an extra "\n" at the end, so the last empty line shows up: it is not part of the text.
const BLOCKS_RAW = ["code", "equation"]; // blocks whose text is kept as typed, not read as marks
const blocksRead = (t, type) =>
  BLOCKS_RAW.includes(type) ? t.textContent.replace(/\n$/, "") : blocksSafe(blocksMd(t));

function blocksFill(t, b) {
  t.replaceChildren();
  if (BLOCKS_RAW.includes(b.type)) t.textContent = b.type === "code" && b.text.endsWith("\n") ? `${b.text}\n` : b.text;
  else blocksInline(t, b.text);
  if (t.contentEditable === "false") for (const a of t.querySelectorAll("a[data-page]")) a.tabIndex = 0; // reachable by Tab
}

// ---------------------------------------------------------------- marks over the selection

const blocksElement = (node) => (node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement);

/** Wraps the selection in a node from `make()`, or unwraps it if it is already inside a `selector` node of `t`. */
function blocksToggleWrap(t, selector, make) {
  const sel = getSelection();
  if (!sel.rangeCount || sel.isCollapsed || !t.contains(sel.anchorNode)) return;
  const r = sel.getRangeAt(0);
  const open = blocksElement(r.commonAncestorContainer).closest(selector);
  if (open && t.contains(open)) {
    open.replaceWith(...open.childNodes);
    t.normalize();
    return;
  }
  const wrap = make();
  wrap.append(r.extractContents());
  r.insertNode(wrap);
  sel.selectAllChildren(wrap);
}

/** Text colour over the selection: `tone` of `BLOCKS_TONES`, or `""` to clear it. */
function blocksSetColor(t, tone) {
  const sel = getSelection();
  if (!sel.rangeCount || sel.isCollapsed || !t.contains(sel.anchorNode)) return;
  const open = blocksElement(sel.getRangeAt(0).commonAncestorContainer).closest("[data-color]");
  if (open && t.contains(open) && tone && open.dataset.color !== tone) {
    open.dataset.color = tone;
    open.className = `ui-block-tone t-${tone}`;
  } else if (open || tone) {
    blocksToggleWrap(t, "[data-color]", () => blocksMark("color", tone));
  }
}

/** Bold, italic, code (Ctrl+E), underline (Ctrl+U), strike or highlight (`h`, only from the bar) over the selection. */
function blocksApply(el, t, key) {
  const wraps = { e: ["code", "code"], s: ["s,strike,del", "s"], u: ["u", "u"], h: ["mark", "mark"] }[key];
  if (wraps) blocksToggleWrap(t, wraps[0], () => document.createElement(wraps[1]));
  else document.execCommand(key === "b" ? "bold" : "italic");
  blocksInput(el, t);
  blocksBarSync(el);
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

/** The block text before and after the selection, as markdown (the selection itself goes away, as when typing). */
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

const BLOCKS_ENDS = ["\uFDD0", "\uFDD1"]; // stand for the ends of the selection: no text has these characters

/** The selection in `t` as `[start, end]` in the markdown of the block, in characters as Python counts them. */
function blocksSpan(t, type) {
  const r = getSelection().getRangeAt(0);
  const twin = t.cloneNode(true);
  const same = (node) =>
    node === t ? twin : same(node.parentNode).childNodes[[...node.parentNode.childNodes].indexOf(node)];
  const ends = [
    [same(r.startContainer), r.startOffset],
    [same(r.endContainer), r.endOffset],
  ];
  for (const k of [1, 0]) {
    const at = document.createRange();
    at.setStart(...ends[k]);
    at.insertNode(document.createTextNode(BLOCKS_ENDS[k]));
  }
  const text = blocksRead(twin, type);
  const [start, end] = BLOCKS_ENDS.map((c) => text.indexOf(c));
  return [[...text.slice(0, start)].length, [...text.slice(0, end)].length - 1];
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksInline = {
  blocksSafe,
  blocksCut,
  blocksSpan,
  blocksFill,
  blocksPlace,
  blocksSetColor,
  blocksCaret,
  blocksRect,
  blocksSplit,
  blocksApply,
};
