// MarkdownEditor, editing: the toolbar actions, the shortcuts and the help with lists. Every change goes through
// `execCommand("insertText")`, so the native undo of the textarea keeps working; the textarea stays the only place
// the text lives. Shortcuts: later numbers of a list are not renumbered (the preview numbers by itself).

const MD_INDENT = "  ";
const MD_URL = /^https?:\/\/[^\s()]+$/i;
const MD_BULLET = /^[ \t]*[-*+][ \t]/;
const MD_LIST_ITEM = /^[ \t]*(?:[-*+]|\d{1,9}[.)])[ \t]/;
const MD_NEXT = /^([ \t]*)(?:[-*+]|(\d{1,9})([.)]))[ \t]+(\[[ xX]\][ \t]+)?/;
const MD_WRAP = { bold: "**", italic: "*", strike: "~~", code: "`" };
const MD_KEYS = { b: "bold", i: "italic", e: "code", k: "link" };
const MD_TOGGLE = {
  bullet: { is: (l) => MD_BULLET.test(l) && !/^[ \t]*[-*+][ \t]+\[[ xX]\][ \t]/.test(l), add: () => "- " },
  number: { is: (l) => /^[ \t]*\d{1,9}[.)][ \t]/.test(l), add: (i) => `${i + 1}. ` },
  task: { is: (l) => /^[ \t]*[-*+][ \t]+\[[ xX]\][ \t]/.test(l), add: () => "- [ ] " },
};

/** Replaces `from..to` with `text` through the editing history, then selects `a..b` (the caret when `b` is left out). */
function mdEdit(ta, from, to, text, a = from + text.length, b = a) {
  ta.focus();
  ta.setSelectionRange(from, to);
  const done = text ? document.execCommand("insertText", false, text) : document.execCommand("delete");
  if (!done) {
    ta.setRangeText(text, from, to, "end");
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }
  ta.setSelectionRange(a, b);
  ta.dispatchEvent(new Event("mdcaret"));
}

/** Start of the first and end of the last line the selection touches. */
function mdLines(ta) {
  const { selectionStart: a, selectionEnd: b, value } = ta;
  const from = a ? value.lastIndexOf("\n", a - 1) + 1 : 0;
  const to = value.indexOf("\n", b > a && value[b - 1] === "\n" ? b - 1 : b);
  return [from, to < 0 ? value.length : to];
}

const mdIndent = (line) => /^[ \t]*/.exec(line)[0];
const mdUnlist = (line) =>
  line.slice(mdIndent(line).length).replace(/^(?:[-*+]|\d{1,9}[.)])[ \t]+(?:\[[ xX]\][ \t]+)?/, "");

function mdWrap(ta, mark) {
  const { selectionStart: a, selectionEnd: b, value } = ta;
  const n = mark.length;
  const sel = value.slice(a, b);
  const around =
    a >= n && value.slice(a - n, a) === mark && value.slice(b, b + n) === mark && !(n === 1 && value[a - 2] === mark);
  if (around) return mdEdit(ta, a - n, b + n, sel, a - n, b - n);
  if (sel.length > 2 * n && sel.startsWith(mark) && sel.endsWith(mark)) {
    return mdEdit(ta, a, b, sel.slice(n, -n), a, b - 2 * n);
  }
  mdEdit(ta, a, b, mark + sel + mark, a + n, b + n);
}

/** `[selection](url)`: the url is selected to be typed over; pasted (`pasted`) it stays and the caret goes after. */
function mdLink(ta, url = "url", pasted = false) {
  const { selectionStart: a, selectionEnd: b, value } = ta;
  const sel = value.slice(a, b);
  const at = a + sel.length + 3;
  const end = at + url.length + 1;
  const [x, y] = pasted ? [end, end] : sel ? [at, at + url.length] : [a + 1, a + 1];
  mdEdit(ta, a, b, `[${sel}](${url})`, x, y);
}

/** The lines the selection touches, with `change(line)` applied to each. */
function mdMapLines(ta, change) {
  const [from, to] = mdLines(ta);
  const text = ta.value
    .slice(from, to)
    .split("\n")
    .map((line) => change(line))
    .join("\n");
  const collapsed = ta.selectionStart === ta.selectionEnd;
  mdEdit(ta, from, to, text, collapsed ? from + text.length : from, from + text.length);
}

function mdPrefix(ta, kind) {
  const [from, to] = mdLines(ta);
  const lines = ta.value.slice(from, to).split("\n");
  const live = (l) => l.trim() || lines.length === 1;
  if (kind === "heading") {
    const level = /^#{1,6}(?=[ \t])/.exec(lines[0])?.[0].length ?? 0;
    const next = level >= 3 ? 0 : level + 1; // cycles H1, H2, H3, plain
    return mdMapLines(ta, (l) =>
      live(l) ? `${next ? `${"#".repeat(next)} ` : ""}${l.replace(/^#{1,6}[ \t]+/, "")}` : l,
    );
  }
  if (kind === "quote") {
    const off = lines.filter(live).every((l) => /^>/.test(l));
    return mdMapLines(ta, (l) => (!live(l) ? l : off ? l.replace(/^>[ \t]?/, "") : `> ${l}`));
  }
  const spec = MD_TOGGLE[kind];
  const off = lines.filter(live).every(spec.is);
  let n = 0;
  mdMapLines(ta, (l) => (!live(l) ? l : mdIndent(l) + (off ? "" : spec.add(n++)) + mdUnlist(l)));
}

function mdFence(ta) {
  const [from, to] = mdLines(ta);
  const body = ta.value.slice(from, to);
  mdEdit(ta, from, to, `\`\`\`\n${body}\n\`\`\``, from + 4, from + 4 + body.length);
}

function mdAct(ta, name) {
  if (ta.readOnly) return;
  if (MD_WRAP[name]) mdWrap(ta, MD_WRAP[name]);
  else if (name === "link") mdLink(ta);
  else if (name === "codeblock") mdFence(ta);
  else mdPrefix(ta, name);
}

/** Enter in a list, task or quote line: the next line starts with the same marker; an empty item ends the list. */
function mdEnter(ta) {
  const { selectionStart: at, value } = ta;
  if (at !== ta.selectionEnd) return false;
  const from = value.lastIndexOf("\n", at - 1) + 1;
  const head = value.slice(from, at);
  const quote = /^[ \t]*(?:>[ \t]?)+/.exec(head);
  const item = MD_NEXT.exec(head);
  const marker = quote?.[0] ?? item?.[0];
  if (!marker || head.length < marker.length || (value[at] ?? "\n") !== "\n") return false;
  if (head.length === marker.length)
    mdEdit(ta, from, at, ""); // an empty item ends the list
  else {
    const dot = item?.[2] ? `${Number(item[2]) + 1}${item[3]}` : marker.trim().charAt(0);
    mdEdit(ta, at, at, `\n${quote ? marker : `${item[1]}${dot} ${item[4] ? "[ ] " : ""}`}`);
  }
  return true;
}

/** Tab and Shift+Tab on list items indent and outdent them; elsewhere Tab keeps moving the focus. */
function mdTab(ta, back) {
  const [from, to] = mdLines(ta);
  const lines = ta.value.slice(from, to).split("\n");
  if (!lines.every((l) => MD_LIST_ITEM.test(l))) return false;
  const change = (l) => (back ? l.replace(/^(?: {1,2}|\t)/, "") : MD_INDENT + l);
  const out = lines.map(change);
  if (out.every((l, i) => l === lines[i])) return false;
  const first = out[0].length - lines[0].length;
  const total = out.join("\n").length - (to - from);
  const { selectionStart: a, selectionEnd: b } = ta;
  mdEdit(ta, from, to, out.join("\n"), Math.max(from, a + first), b + total);
  return true;
}

/** A URL pasted over selected text makes it a link. */
function mdPaste(ta, ev) {
  const text = ev.clipboardData?.getData("text/plain")?.trim();
  if (ta.readOnly || !text || !MD_URL.test(text) || ta.selectionStart === ta.selectionEnd) return;
  ev.preventDefault();
  mdLink(ta, text, true);
}

function mdKey(ta, ev) {
  if (ta.readOnly || ev.isComposing) return;
  const mod = ev.ctrlKey || ev.metaKey;
  const bare = !mod && !ev.altKey;
  let done = false;
  if (mod && !ev.altKey && !ev.shiftKey && MD_KEYS[ev.key.toLowerCase()]) {
    mdAct(ta, MD_KEYS[ev.key.toLowerCase()]);
    done = true;
  } else if (bare && ev.key === "Enter" && !ev.shiftKey) done = mdEnter(ta);
  else if (bare && ev.key === "Tab") done = mdTab(ta, ev.shiftKey);
  if (done) ev.preventDefault();
}

UI.mdEdit = { act: mdAct, key: mdKey, paste: mdPaste };
