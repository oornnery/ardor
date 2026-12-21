// MarkdownEditor, the mirror: the text of the textarea drawn again behind it, one `.md-line` per line, with the
// Markdown syntax in classes. The mirror holds exactly the same characters as the textarea (the markers are only
// dimmed, never hidden), so a line wraps in the same place and the caret sits under the text. Only text nodes enter
// the DOM. The inline marks are those of the BlockEditor (`BLOCKS_INLINE`); the live view draws them with `mdInline` too.

const MD_HEAD = /^#{1,6}[ \t]+/;
const MD_QUOTE = /^[ \t]*(?:>[ \t]?)+/;
const MD_ITEM = /^[ \t]*(?:[-*+]|\d{1,9}[.)])[ \t]+(?:\[[ xX]\][ \t]+)?/;
const MD_RULE = /^[ \t]*(?:-{3,}|\*{3,}|_{3,})[ \t]*$/;
const MD_FENCE = /^```/;
const MD_END = "​"; // keeps a last empty line (after a final newline) as tall as in the textarea

function mdMark(parent, text) {
  if (text) parent.append(UI.h("span", "md-mk", text));
}

function mdText(parent, text) {
  if (text) parent.append(text);
}

/** `text` with its inline marks (code, bold, strike, italic, link) inside `parent`; the markers get `md-mk`. */
function mdInline(parent, text) {
  let last = 0;
  for (const m of text.matchAll(BLOCKS_INLINE)) {
    mdText(parent, text.slice(last, m.index));
    const [all, code, bold, strike, italic, under, mark, label, url] = m;
    // the BlockEditor's underline and highlight: plain text here
    if (under || mark) mdText(parent, all);
    else if (code) {
      const span = UI.h("span", "md-c");
      span.spellcheck = false;
      mdMark(span, "`");
      mdText(span, code);
      mdMark(span, "`");
      parent.append(span);
    } else if (label !== undefined) {
      const span = UI.h("span", "md-a");
      const text = UI.h("span", "md-al");
      mdMark(span, "[");
      mdInline(text, label);
      span.append(text);
      mdMark(span, "](");
      const addr = UI.h("span", "md-url", url);
      addr.spellcheck = false;
      span.append(addr);
      mdMark(span, ")");
      parent.append(span);
    } else {
      const [cls, mark, inner] = bold ? ["md-b", "**", bold] : strike ? ["md-s", "~~", strike] : ["md-i", "*", italic];
      const span = UI.h("span", cls);
      mdMark(span, mark);
      mdInline(span, inner);
      mdMark(span, mark);
      parent.append(span);
    }
    last = m.index + all.length;
  }
  mdText(parent, text.slice(last));
}

/** Fills the `.md-line` span of one line; returns whether the next line is inside a code fence. */
function mdLine(span, line, fence) {
  if (MD_FENCE.test(line)) {
    span.classList.add("md-fence");
    mdMark(span, line);
    return !fence;
  }
  if (fence) {
    span.classList.add("md-code");
    mdText(span, line);
    return true;
  }
  const marker = MD_RULE.test(line) ? line : (MD_HEAD.exec(line) || MD_QUOTE.exec(line) || MD_ITEM.exec(line))?.[0];
  mdMark(span, marker);
  const rest = line.slice(marker?.length ?? 0);
  const kind = MD_HEAD.test(line) ? `md-h md-h${marker.trim().length}` : MD_QUOTE.test(line) ? "md-q" : "";
  const body = kind || /\[[xX]\]/.test(marker || "") ? UI.h("span", kind || "md-done") : span;
  mdInline(body, rest);
  if (body !== span) span.append(body);
  return false;
}

/** Draws `text` in `pre`; returns the line spans (the caret line gets `cur`). */
function mdMirror(pre, text) {
  const lines = text.split("\n");
  let fence = false;
  const spans = lines.map((line) => {
    const span = UI.h("span", "md-line");
    fence = mdLine(span, line, fence);
    return span;
  });
  pre.replaceChildren(...spans.flatMap((span, i) => [span, i < spans.length - 1 ? "\n" : MD_END]));
  return spans;
}

UI.mdTokens = { mdMirror };
