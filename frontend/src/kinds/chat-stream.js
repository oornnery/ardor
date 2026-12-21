// The streaming tail of a chat message: what Python's `chat_append` adds is appended as text and never parsed as
// Markdown, so a token costs one `appendData`. A fenced block (```) is monospace; everything else is plain text with
// its line breaks (pre-wrap). The full Markdown is drawn once, when the app sets the final text.

const CHAT_FENCE = "```";

/** Forgets the tail (the element and the parser state). Call `chatPaint` after, to show or hide the bubble. */
function chatTailClear(el) {
  el._tail?.remove();
  Object.assign(el, { _tail: null, _hold: "", _fence: false, _skip: false, _span: null });
}

/** The tail element: made on the first append, after the rendered html, so the caret follows the last text. */
function chatTailEl(el) {
  if (!el._tail) {
    el._tail = UI.h("p", "ui-chat-tail");
    el._text.append(el._tail);
    chatPaint(el, el._node.p);
  }
  return el._tail;
}

/** Text into the current span (plain or code); the first line after an opening fence is the language: not shown. */
function chatTailText(el, part) {
  let text = part;
  if (el._skip) {
    const end = text.indexOf("\n");
    if (end < 0) return;
    text = text.slice(end + 1);
    el._skip = false;
  }
  if (!text) return;
  if (!el._span) {
    el._span = UI.h("span", el._fence ? "ui-chat-tail-code" : "");
    el._span.append(document.createTextNode(""));
    el._tail.append(el._span);
  }
  el._span.lastChild.appendData(text); // the same text node grows: a selection in it stays
}

function chatTail(el, delta) {
  if (typeof delta !== "string" || !delta) return;
  chatTailEl(el);
  let text = el._hold + delta;
  const held = (/`+$/.exec(text)?.[0].length ?? 0) % CHAT_FENCE.length; // 1 or 2 backticks may start a fence
  el._hold = text.slice(text.length - held);
  text = text.slice(0, text.length - held);
  text.split(CHAT_FENCE).forEach((part, i) => {
    if (i) {
      el._fence = !el._fence;
      el._skip = el._fence;
      el._span = null;
    }
    chatTailText(el, part);
  });
}

/** What Python's `send` delivers to a message: append, replay (the text kept in Python, after a rebuild) or end. */
UI.chatReceive = (el, name, data) => {
  if (name === "replay") chatTailClear(el);
  if (name === "append" || name === "replay") chatTail(el, data);
  else if (name === "end") {
    chatTailClear(el);
    chatPaint(el, el._node.p);
  }
};
