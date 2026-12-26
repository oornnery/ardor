// MarkdownEditor, editing: the toolbar actions, the shortcuts and the help with lists. They work on a text model (see
// md/model.js: `value`, `selectionStart`, `selectionEnd`, `readOnly` and `edit(from, to, text, a, b)`), so the textarea
// and the live view share them. Shortcuts: later numbers of a list are not renumbered (the preview numbers by itself).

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

/** Start of the first and end of the last line the selection touches. */
function mdLines(m) {
  const { selectionStart: a, selectionEnd: b, value } = m;
  const from = a ? value.lastIndexOf("\n", a - 1) + 1 : 0;
  const to = value.indexOf("\n", b > a && value[b - 1] === "\n" ? b - 1 : b);
  return [from, to < 0 ? value.length : to];
}

const mdIndent = (line) => /^[ \t]*/.exec(line)[0];
const mdUnlist = (line) =>
  line.slice(mdIndent(line).length).replace(/^(?:[-*+]|\d{1,9}[.)])[ \t]+(?:\[[ xX]\][ \t]+)?/, "");

function mdWrap(m, mark) {
  const { selectionStart: a, selectionEnd: b, value } = m;
  const n = mark.length;
  const sel = value.slice(a, b);
  const around =
    a >= n && value.slice(a - n, a) === mark && value.slice(b, b + n) === mark && !(n === 1 && value[a - 2] === mark);
  if (around) return m.edit(a - n, b + n, sel, a - n, b - n);
  if (sel.length > 2 * n && sel.startsWith(mark) && sel.endsWith(mark)) {
    return m.edit(a, b, sel.slice(n, -n), a, b - 2 * n);
  }
  m.edit(a, b, mark + sel + mark, a + n, b + n);
}

/** `[selection](url)`: the url is selected to be typed over; pasted (`pasted`) it stays and the caret goes after. */
function mdLink(m, url = "url", pasted = false) {
  const { selectionStart: a, selectionEnd: b, value } = m;
  const sel = value.slice(a, b);
  const at = a + sel.length + 3;
  const end = at + url.length + 1;
  const [x, y] = pasted ? [end, end] : sel ? [at, at + url.length] : [a + 1, a + 1];
  m.edit(a, b, `[${sel}](${url})`, x, y);
}

/** The lines the selection touches, with `change(line)` applied to each. */
function mdMapLines(m, change) {
  const [from, to] = mdLines(m);
  const text = m.value
    .slice(from, to)
    .split("\n")
    .map((line) => change(line))
    .join("\n");
  const collapsed = m.selectionStart === m.selectionEnd;
  m.edit(from, to, text, collapsed ? from + text.length : from, from + text.length);
}

function mdPrefix(m, kind) {
  const [from, to] = mdLines(m);
  const lines = m.value.slice(from, to).split("\n");
  const live = (l) => l.trim() || lines.length === 1;
  if (kind === "heading") {
    const level = /^#{1,6}(?=[ \t])/.exec(lines[0])?.[0].length ?? 0;
    const next = level >= 3 ? 0 : level + 1; // cycles H1, H2, H3, plain
    return mdMapLines(m, (l) =>
      live(l) ? `${next ? `${"#".repeat(next)} ` : ""}${l.replace(/^#{1,6}[ \t]+/, "")}` : l,
    );
  }
  if (kind === "quote") {
    const off = lines.filter(live).every((l) => /^>/.test(l));
    return mdMapLines(m, (l) => (!live(l) ? l : off ? l.replace(/^>[ \t]?/, "") : `> ${l}`));
  }
  const spec = MD_TOGGLE[kind];
  const off = lines.filter(live).every(spec.is);
  let n = 0;
  mdMapLines(m, (l) => (!live(l) ? l : mdIndent(l) + (off ? "" : spec.add(n++)) + mdUnlist(l)));
}

function mdFence(m) {
  const [from, to] = mdLines(m);
  const body = m.value.slice(from, to);
  const { fence, text } = blocksMdCode(body, "");
  const at = from + fence.length + 1;
  m.edit(from, to, text, at, at + body.length);
}

function mdAct(m, name) {
  if (m.readOnly) return;
  if (MD_WRAP[name]) mdWrap(m, MD_WRAP[name]);
  else if (name === "link") mdLink(m);
  else if (name === "codeblock") mdFence(m);
  else mdPrefix(m, name);
}

/** Enter in a list, task or quote line: the next line starts with the same marker; an empty item ends the list. */
function mdEnter(m) {
  const { selectionStart: at, value } = m;
  if (at !== m.selectionEnd) return false;
  const from = value.lastIndexOf("\n", at - 1) + 1;
  const head = value.slice(from, at);
  const quote = /^[ \t]*(?:>[ \t]?)+/.exec(head);
  const item = MD_NEXT.exec(head);
  const marker = quote?.[0] ?? item?.[0];
  if (!marker || head.length < marker.length || (value[at] ?? "\n") !== "\n") return false;
  if (head.length === marker.length)
    m.edit(from, at, ""); // an empty item ends the list
  else {
    const dot = item?.[2] ? `${Number(item[2]) + 1}${item[3]}` : marker.trim().charAt(0);
    m.edit(at, at, `\n${quote ? marker : `${item[1]}${dot} ${item[4] ? "[ ] " : ""}`}`);
  }
  return true;
}

/** Tab and Shift+Tab on list items indent and outdent them; elsewhere Tab keeps moving the focus. */
function mdTab(m, back) {
  const [from, to] = mdLines(m);
  const lines = m.value.slice(from, to).split("\n");
  if (!lines.every((l) => MD_LIST_ITEM.test(l))) return false;
  const change = (l) => (back ? l.replace(/^(?: {1,2}|\t)/, "") : MD_INDENT + l);
  const out = lines.map(change);
  if (out.every((l, i) => l === lines[i])) return false;
  const first = out[0].length - lines[0].length;
  const total = out.join("\n").length - (to - from);
  const { selectionStart: a, selectionEnd: b } = m;
  m.edit(from, to, out.join("\n"), Math.max(from, a + first), b + total);
  return true;
}

/** A URL pasted over selected text makes it a link. */
function mdPaste(m, ev) {
  const text = ev.clipboardData?.getData("text/plain")?.trim();
  if (m.readOnly || !text || !MD_URL.test(text) || m.selectionStart === m.selectionEnd) return;
  ev.preventDefault();
  mdLink(m, text, true);
}

function mdKey(m, ev) {
  if (m.readOnly || ev.isComposing) return;
  const mod = ev.ctrlKey || ev.metaKey;
  const bare = !mod && !ev.altKey;
  let done = false;
  if (UI.appKey(ev)) return; // an app shortcut on the same combination wins; the page handler runs it
  if (mod && !ev.altKey && !ev.shiftKey && MD_KEYS[ev.key.toLowerCase()]) {
    mdAct(m, MD_KEYS[ev.key.toLowerCase()]);
    if (ev.key.toLowerCase() === "k") ev.stopPropagation(); // the link only: not the app's Ctrl+K or the palette
    done = true;
  } else if (bare && ev.key === "Enter" && !ev.shiftKey) done = mdEnter(m);
  else if (bare && ev.key === "Tab") done = mdTab(m, ev.shiftKey);
  if (done) ev.preventDefault();
}

UI.mdEdit = { act: mdAct, key: mdKey, paste: mdPaste };
