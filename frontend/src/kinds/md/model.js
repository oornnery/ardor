// MarkdownEditor, the text model. The shortcuts and the toolbar (md/editor/keys.js) only need an object with `value`,
// `selectionStart`, `selectionEnd`, `readOnly` and `edit(from, to, text, a, b)`: replace `from..to` with `text`, then
// select `a..b` (the caret after the text when left out). The textarea has one here; the live view has its own.

UI.md ??= {};

/** Replaces `from..to` of the textarea through the editing history, so the native undo keeps working. */
function mdTextareaEdit(ta, from, to, text, a = from + text.length, b = a) {
  ta.focus();
  ta.setSelectionRange(from, to);
  const done = text ? document.execCommand("insertText", false, text) : document.execCommand("delete");
  if (!done) {
    ta.setRangeText(text, from, to, "end");
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }
  ta.setSelectionRange(a, b);
}

function mdTextareaModel(ta) {
  return {
    get value() {
      return ta.value;
    },
    get selectionStart() {
      return ta.selectionStart;
    },
    get selectionEnd() {
      return ta.selectionEnd;
    },
    get readOnly() {
      return ta.readOnly;
    },
    edit: (...args) => mdTextareaEdit(ta, ...args),
  };
}

UI.md.textareaModel = mdTextareaModel;
