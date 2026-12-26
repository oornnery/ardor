// MarkdownEditor, live view, one line: the source line is drawn in its `.md-ln` element. Every character of the line
// stays in the element as text (the markers in `.md-mk` spans, hidden by CSS on the lines without the caret), so the
// `textContent` of a line is always its source. Only text nodes enter the DOM. The inline marks come from `mdInline`
// (md/tokens.js); the block regexes are those of the mirror.

const MDL_ITEM = /^([ \t]*)([-*+]|\d{1,9}[.)])([ \t]+)(\[[ xX]\][ \t]+)?/;
const MDL_NONE = 0; // what a line is in a code fence
const MDL_OPEN = 1;
const MDL_BODY = 2;
const MDL_CLOSE = 3;
const MDL_TAB = 2; // a tab counts as this many spaces of list indentation
const MDL_INDENT = 2; // spaces of one list level

const mdlMark = (text) => (text ? UI.h("span", "md-mk", text) : null);
const mdlDepth = (white) => Math.floor(white.replaceAll("\t", " ".repeat(MDL_TAB)).length / MDL_INDENT);

/** The `md-t` span with the inline marks of `rest`, after the marker nodes `head`. */
function mdlBody(cls, depth, head, rest) {
  const text = UI.h("span", "md-t");
  mdInline(text, rest);
  return { cls, depth, kids: [...head.filter(Boolean), text] };
}

function mdlItem(line, m) {
  const [all, white, bullet, gap, box] = m;
  const ordered = /\d/.test(bullet);
  const used = ordered ? white + bullet + gap : all; // a task box after a number stays plain text
  const task = box && !ordered ? ` md-task${/[xX]/.test(box) ? " md-done" : ""}` : "";
  const head = ordered ? [mdlMark(white), UI.h("span", "md-num", bullet + gap)] : [mdlMark(used)];
  return mdlBody(` md-li ${ordered ? "md-ol" : "md-ul"}${task}`, mdlDepth(white), head, line.slice(used.length));
}

/** Class, indentation depth and child nodes of a line outside a fence. A marker with nothing after it stays plain. */
function mdlBlock(line) {
  if (!line) return { cls: " md-empty", depth: 0, kids: [UI.h("br")] };
  if (MD_RULE.test(line)) return { cls: " md-hr", depth: 0, kids: [mdlMark(line)] };
  const head = MD_HEAD.exec(line);
  if (head && line.length > head[0].length) {
    return mdlBody(` md-h md-h${head[0].trim().length}`, 0, [mdlMark(head[0])], line.slice(head[0].length));
  }
  const quote = MD_QUOTE.exec(line);
  if (quote && line.length > quote[0].length) {
    const depth = quote[0].split(">").length - 1;
    return mdlBody(" md-q", depth, [mdlMark(quote[0])], line.slice(quote[0].length));
  }
  const item = MDL_ITEM.exec(line);
  if (item && line.length > item[0].length) return mdlItem(line, item);
  return mdlBody("", 0, [], line);
}

/** Draws `line` in `el`; `fence` is the code fence the line starts inside ("" for none). Returns the kind of the line.
 *  The element keeps the fence before (`_in`) and after (`_out`) the line. */
function mdlDraw(el, line, fence) {
  const act = el.classList.contains("act") ? " act" : "";
  let kind = MDL_NONE;
  let block = { cls: "", depth: 0, kids: [] };
  el._in = fence;
  el._out = mdFenceAfter(line, fence);
  if (el._out !== fence) {
    kind = fence ? MDL_CLOSE : MDL_OPEN;
    block = { cls: ` md-fence ${fence ? "md-close" : "md-open"}`, depth: 0, kids: [mdlMark(line)] };
  } else if (fence) {
    kind = MDL_BODY;
    block = { cls: " md-code", depth: 0, kids: line ? [line] : [UI.h("br")] };
  } else block = mdlBlock(line);
  el.className = `md-ln${block.cls}${act}`;
  el.style.cssText = block.depth ? `--d:${block.depth}` : "";
  if (kind) el.spellcheck = false;
  else el.removeAttribute("spellcheck");
  el.replaceChildren(...block.kids);
  return kind;
}

UI.md ??= {};
UI.md.draw = mdlDraw;
