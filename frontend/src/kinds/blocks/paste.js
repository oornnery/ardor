// BlockEditor, paste from elsewhere. `text/html` (a web page, a document) and plain text of several lines become blocks;
// a short piece of a line stays in the line. The HTML is read in an inert document (no script runs, no picture
// loads) and only text, the inline marks and the tags below come out of it, never a node. Python checks the
// blocks again like any other change.

const BLOCKS_PASTE_DROP =
  "script,style,template,noscript,iframe,frame,object,embed,applet,svg,math,canvas,audio,video,head,title,meta,link," +
  "button,select,textarea,input,datalist,dialog,[hidden],[aria-hidden=true]";
const BLOCKS_PASTE_LINES =
  "address,article,aside,blockquote,body,br,center,dd,details,div,dl,dt,fieldset,figcaption,figure,footer,form,h1,h2,h3," +
  "h4,h5,h6,header,hr,li,main,nav,ol,p,pre,section,summary,table,tbody,td,tfoot,th,thead,tr,ul";
const BLOCKS_PASTE_BYTES = 800_000; // of one paste: a change has to fit a web request (`MAX_BODY` in transport/web.py)
const BLOCKS_PASTE_MS = 1500; // to read one paste: what is left after it stays out
const BLOCKS_PASTE_CHUNK = 256; // characters given to the browser's parser at a time
const BLOCKS_PASTE_FORMAT = /<(?:a|b|big|code|em|font|i|nobr|s|small|strike|strong|tt|u)(?=[\s/>])/gi;
const BLOCKS_PASTE_FORMATS = 20_000; // tags of those in one paste, at most
const BLOCKS_PASTE_EACH = 300; // bytes of a block besides its text, at most
const BLOCKS_PASTE_TYPES = { H1: "h1", H2: "h2", H3: "h3", H4: "h3", H5: "h3", H6: "h3", BLOCKQUOTE: "quote" };

// ---------------------------------------------------------------- inline

const blocksPasteFlat = (text) => text.replace(/\s+/g, " ");
const blocksPasteSkip = (n) =>
  n.matches(BLOCKS_PASTE_DROP) || n.style?.display === "none" || n.style?.visibility === "hidden";

/** The address of a link, ready for `[label](address)`; `""` for one that is not http, https or mailto. */
function blocksPasteHref(n) {
  const href = (n.getAttribute("href") ?? n.getAttribute("src") ?? "").trim();
  const safe = href.replace(/[\s()*`]/g, (c) => `%${c.charCodeAt(0).toString(16).toUpperCase().padStart(2, "0")}`);
  return BLOCKS_SAFE_LINK.test(safe) && safe.length <= 2048 ? safe : "";
}

/** The marks an element puts on what is inside it: the ones of `BLOCKS_WRAP` (by tag or style) and `{ link }`. */
function blocksPasteMarks(n) {
  const { fontWeight = "", fontStyle, textDecorationLine } = n.style || {};
  const target = blocksTarget(n); // copied from an editor: a page link, a mention or a colour
  const href = n.tagName === "A" ? blocksPasteHref(n) : "";
  const marks = new Set();
  if (href || target) marks.add({ link: href || target });
  if (BLOCKS_WRAP[n.tagName]) marks.add(BLOCKS_WRAP[n.tagName]);
  if (/^(?:bold|[6-9]00)/.test(fontWeight) && !/^H\d$/.test(n.tagName)) marks.add("**");
  else if (fontWeight) marks.delete("**"); // Google Docs wraps everything in a <b> of normal weight
  if (fontStyle === "italic") marks.add("*");
  if (textDecorationLine?.includes("line-through")) marks.add("~~");
  return [...marks];
}

/** `marks` and those of `n`, each once; of two links, the inner one. */
function blocksPasteJoin(marks, n) {
  const own = blocksPasteMarks(n);
  const isLink = (m) => typeof m === "object";
  return [...marks.filter((m) => !own.includes(m) && !(isLink(m) && own.some(isLink))), ...own];
}

/** `text` inside `mark`, the spaces at its ends left out. The syntax has no escape: a mark that would not read back the
 *  same is dropped and its text stays. */
function blocksPasteWrap(text, mark) {
  const inner = text.trim();
  if (!inner) return text;
  const at = text.indexOf(inner);
  let out = inner;
  if (typeof mark === "object") out = inner.length <= 500 && !/[\][]/.test(inner) ? `[${inner}](${mark.link})` : inner;
  else if (mark === "<u>") out = inner.includes("</u>") ? inner : `<u>${inner}</u>`;
  else if (mark === "**") out = /^\*[^*]+\*$|^(?!\*)(?!.*\*\*).*[^*]$/.test(inner) ? `**${inner}**` : inner;
  else if (!inner.includes(mark[0]) || (mark === "*" && /^\*\*[^*]+\*\*$/.test(inner))) out = mark + inner + mark;
  return text.slice(0, at) + out + text.slice(at + inner.length);
}

const blocksPasteWrapAll = (text, marks) => marks.reduceRight(blocksPasteWrap, text);

/** The line markdown of a node with no line break inside; nothing once it is `late()`. */
function blocksPasteInline(n, late) {
  if (n.nodeType === Node.TEXT_NODE) return blocksPasteFlat(n.nodeValue);
  if (n.nodeType !== Node.ELEMENT_NODE || late() || blocksPasteSkip(n)) return "";
  if (n.tagName === "IMG") {
    const [alt, href] = [blocksPasteFlat(n.alt).trim(), blocksPasteHref(n)];
    return alt && href ? blocksPasteWrap(alt, { link: href }) : alt; // a remote picture is a link: nothing loads
  }
  if (n.tagName === "CODE") return blocksPasteWrap(blocksPasteFlat(blocksPasteRaw(n)), "`");
  const inner = [...n.childNodes].map((kid) => blocksPasteInline(kid, late)).join("");
  return late() ? "" : blocksPasteWrapAll(inner, blocksPasteMarks(n));
}

// ---------------------------------------------------------------- HTML to blocks

/** The text of a node as it is, `<br>` as a line break. */
function blocksPasteRaw(n) {
  if (n.nodeType === Node.TEXT_NODE) return n.nodeValue;
  if (n.nodeType !== Node.ELEMENT_NODE || blocksPasteSkip(n)) return "";
  return n.tagName === "BR" ? "\n" : [...n.childNodes].map(blocksPasteRaw).join("");
}

/** The table block of a `<table>`, or `null` when the table only lays out a page (under `least`
 *  columns, or tables inside). */
function blocksPasteTable(n, p, cut, least = 2) {
  const all = [...n.rows].filter((r) => r.cells.length && !blocksPasteSkip(r) && !blocksPasteSkip(r.parentNode));
  const cols = Math.max(0, ...all.map((r) => r.cells.length));
  if (cols < least || n.querySelector("table")) return null;
  if (all.length > p.max_rows || cols > p.max_cols) cut();
  const rows = all.slice(0, p.max_rows).map((r) =>
    Array.from({ length: Math.min(cols, p.max_cols) }, (_, i) => {
      const text = r.cells[i] ? blocksPasteFlat(blocksPasteRaw(r.cells[i])).trim() : "";
      if (text.length > p.max_cell) cut();
      return blocksCut(text, p.max_cell);
    }),
  );
  return { type: "table", rows, header: [...all[0].cells].every((c) => c.tagName === "TH") };
}

/** What a list item is: a task when it has a checkbox (or is one), else a bullet or a number. */
function blocksPasteItem(n, list) {
  const box = n.matches("[role=checkbox]") ? n : n.querySelector("input[type=checkbox]");
  const own = box && box.closest("li") === n;
  const checked = !!own && (box.hasAttribute("checked") || box.getAttribute("aria-checked") === "true");
  return { type: own ? "todo" : list.type, indent: list.indent, checked, once: true };
}

/** The elements of `doc` that hold a line of their own somewhere inside. */
function blocksPasteHolders(doc) {
  const holders = new Set();
  for (const n of doc.body.querySelectorAll(BLOCKS_PASTE_LINES))
    for (let up = n.parentNode; up && !holders.has(up); up = up.parentNode) holders.add(up);
  return holders;
}

/** A field called `style` or `childNodes` would hide that property of its form. */
function blocksPasteUnname(doc) {
  for (const n of doc.body.querySelectorAll("[name],[id]"))
    for (const name of ["name", "id"]) Element.prototype.removeAttribute.call(n, name);
}

/** The blocks of an inert document, as fields without an id. `cut()` is called when a limit leaves something out. */
function blocksPasteHtml(doc, p, cut) {
  const out = [];
  let line = "";
  const holders = blocksPasteHolders(doc);
  const end = performance.now() + BLOCKS_PASTE_MS;
  const late = () => {
    if (performance.now() < end && out.length <= p.max_blocks) return false;
    cut();
    return true;
  };
  // `as` is what the next line becomes; a list item gives its type to its first line only
  const flush = (as) => {
    const text = blocksPasteFlat(line).trim();
    line = "";
    if (!text) return;
    out.push({ type: as.type, text, indent: as.indent || 0, checked: !!as.checked });
    if (as.once) Object.assign(as, { type: "paragraph", indent: 0, checked: false, once: false });
  };
  const inside = (n, as, list, marks) => {
    if (n.tagName === "PRE") {
      const lang = /\blang(?:uage)?-([\w+#.-]{1,32})/.exec(`${n.className} ${n.querySelector("code")?.className}`);
      const text = blocksPasteRaw(n).replace(/\r\n?/g, "\n").replace(/^\n/, "").trimEnd();
      if (text) out.push({ type: "code", text, language: lang?.[1] || "" });
      return;
    }
    if (n.tagName === "HR") return out.push({ type: "divider" });
    const table = n.tagName === "TABLE" && blocksPasteTable(n, p, cut);
    if (table) return out.push(table);
    if (n.tagName === "UL" || n.tagName === "OL") {
      const indent = Math.min(list ? list.indent + 1 : 0, p.max_indent);
      return walk(n, as, { type: n.tagName === "OL" ? "number" : "bullet", indent }, marks);
    }
    const type = BLOCKS_PASTE_TYPES[n.tagName];
    const next = n.tagName === "LI" && list ? blocksPasteItem(n, list) : type ? { type } : as;
    walk(n, next, list, marks);
    flush(next);
  };
  const walk = (node, as, list, marks) => {
    for (const n of node.childNodes) {
      if (late()) return;
      const box = n.nodeType === Node.ELEMENT_NODE;
      if (box && blocksPasteSkip(n)) continue;
      if (box && n.tagName === "BR") {
        if (as.once || as.type.startsWith("h")) line += " ";
        else flush(as);
      } else if (box && n.matches(BLOCKS_PASTE_LINES)) {
        flush(as);
        inside(n, as, list, blocksPasteJoin(marks, n));
      } else if (box && holders.has(n)) walk(n, as, list, blocksPasteJoin(marks, n));
      else line += blocksPasteWrapAll(blocksPasteInline(n, late), marks);
    }
  };
  const top = { type: "paragraph" };
  walk(doc.body, top, null, []);
  flush(top);
  return out;
}

// ---------------------------------------------------------------- the clipboard to blocks

/** The blocks that fit: the characters of a block, the blocks of the document (less `spare`) and the size of one change. */
function blocksPasteFit(el, list, cut, spare = 0) {
  const p = el._node.p;
  const room = Math.max(p.max_blocks - el._blocks.length - spare, 0);
  const size = new TextEncoder();
  const known = blocksPasteKnown(el);
  let bytes = 0;
  const out = [];
  for (const b of list) {
    const raw = b.text || "";
    if (raw.length > p.max_text) cut();
    const text = blocksCut(b.type === "code" ? raw : blocksSafe(raw, known), p.max_text);
    bytes += BLOCKS_PASTE_EACH + size.encode(JSON.stringify([text, b.rows])).length;
    if (out.length === room || bytes > BLOCKS_PASTE_BYTES) {
      cut();
      break;
    }
    out.push(b.type === "table" ? b : { ...b, text });
  }
  return out;
}

const BLOCKS_REF_MARK = /\]\(((?:page|mention):[^)\s(]+)\)/g;
const BLOCKS_COPIED = new Set(); // the pages and people in the editors a copy was made from, in this window

/** The pages and people `el` links to (`page:id`, `mention:id`), in its blocks and in its `sources`. */
const blocksPasteRefs = (el) =>
  [...el._blocks, ...[...el._sources.values()].flatMap((s) => s.blocks)].flatMap((b) =>
    [...b.text.matchAll(BLOCKS_REF_MARK)].map((m) => m[1]),
  );

/** Tells the pages and people a paste may link to: those of the document, of `pages=` and `mentions=`, and of an editor
 *  of this window it was copied from. Any other page can write a link to an id it makes up. */
function blocksPasteKnown(sub) {
  const el = blocksSyncedMain(sub);
  const p = el._node.p;
  const refs = new Set([
    ...BLOCKS_COPIED,
    ...blocksPasteRefs(el),
    ...(p.pages || []).map((i) => `page:${i.name}`),
    ...(p.mentions || []).map((i) => `mention:${i.name}`),
  ]);
  return (ref) => refs.has(ref);
}

/** The inert document of `html`, or `null` when reading it takes too long: the parser opens every formatting tag left
 *  open again in each block that follows, so a short text can make millions of elements. */
function blocksPasteParse(html) {
  const formats = html.match(BLOCKS_PASTE_FORMAT)?.length || 0;
  if (html.length > BLOCKS_CLIP_MAX || formats > BLOCKS_PASTE_FORMATS) return null;
  const doc = document.implementation.createHTMLDocument("");
  const end = performance.now() + BLOCKS_PASTE_MS;
  doc.open();
  for (let at = 0; at < html.length; at += BLOCKS_PASTE_CHUNK) {
    if (performance.now() > end) return null;
    doc.write(html.slice(at, at + BLOCKS_PASTE_CHUNK));
  }
  doc.close();
  return doc;
}

/** The inert document of a pasted HTML, or `null` when only its text can be pasted. The links to pages and people not
 *  known here lose their target. */
function blocksPasteDoc(el, data) {
  const html = el._plain ? "" : data.getData("text/html");
  const doc = html && blocksPasteParse(html);
  if (!doc?.body) return null;
  blocksPasteUnname(doc);
  const known = blocksPasteKnown(el);
  for (const kind of ["page", "mention"])
    for (const n of doc.querySelectorAll(`[data-${kind}]`))
      if (!known(`${kind}:${n.getAttribute(`data-${kind}`)}`)) n.removeAttribute(`data-${kind}`);
  return doc;
}

/** Several lines as one. */
const blocksPasteOneLine = (raw) => {
  const lines = raw.split(/[\r\n]+/);
  return lines.length < 2
    ? raw
    : lines
        .map((line) => line.trim())
        .filter(Boolean)
        .join(" ");
};

/** The cells of a paste that is a table and nothing else (a range of a spreadsheet), or `null`. */
function blocksPasteGrid(el, data, cut) {
  const p = el._node.p;
  const doc = blocksPasteDoc(el, data);
  if (doc) {
    const table = doc.querySelector("table");
    if (table && blocksPasteRaw(doc.body).trim() === blocksPasteRaw(table).trim())
      return blocksPasteTable(table, p, cut, 1)?.rows || null;
  }
  const raw = data.getData("text/plain");
  if (!raw.includes("\t")) return null;
  const lines = raw.replace(/\r\n?/g, "\n").replace(/\n$/, "").split("\n");
  if (lines.length > p.max_rows) cut();
  return lines.slice(0, p.max_rows).map((line) =>
    line.split("\t", p.max_cols + 1).map((part) => {
      const text = blocksPasteFlat(part).trim();
      if (text.length > p.max_cell) cut();
      return blocksCut(text, p.max_cell);
    }),
  );
}

/** The blocks of a paste from elsewhere; `[]` when it has none. `el._plain`: Ctrl+Shift+V asks for the text only. */
function blocksPasteRead(el, data, cut) {
  const doc = blocksPasteDoc(el, data);
  let list = doc ? blocksPasteHtml(doc, el._node.p, cut) : [];
  if (!list.length)
    list = data
      .getData("text/plain")
      .split(/[\r\n]+/)
      .map((line) => ({ type: "paragraph", text: blocksPasteFlat(line).trim() }))
      .filter((b) => b.text);
  return list;
}

// ---------------------------------------------------------------- insert

/** One line pasted in the text of `b`: it keeps its marks, in place of the selection. */
function blocksPasteLine(el, t, b, text) {
  const [head, tail] = blocksSplit(t, b.type);
  const max = el._node.p.max_text;
  const room = Math.max(max - head.length - tail.length, 0);
  const safe = blocksSafe(text, blocksPasteKnown(el));
  const piece = blocksCut(safe, room);
  const whole = blocksSafe(head + piece + tail);
  if (piece !== safe || whole.length > max) blocksSay(el, UI.t("blocks.paste_cut", { max }));
  if (whole.length > max) return; // a link cut in two has its address twice
  const start = { ...b, text: blocksSafe(head + piece) };
  const measure = UI.h("div");
  blocksFill(measure, start);
  b.text = whole;
  blocksFill(t, b);
  blocksPlace(t, measure.textContent.length);
  blocksCommit(el, true);
}

/** Pasted blocks at the cursor: what was after it goes on in a block of its own, below them. `false` with no room. */
function blocksPasteBlocks(el, t, b, all, cut) {
  const [head, tail] = blocksSplit(t, b.type);
  const keep = BLOCK_LISTS.includes(b.type); // as Enter does: a list goes on, anything else becomes a paragraph
  const rest = tail.trim() ? [{ type: keep ? b.type : "paragraph", text: tail, indent: keep ? b.indent : 0 }] : [];
  const list = blocksPasteFit(el, all, cut, rest.length);
  if (!list.length) return !blocksFull(el, 1 + rest.length);
  b.text = head.trim() ? head : "";
  const made = blocksClipPut(el, blocksPasteIds([...list, ...rest]), b);
  const last = made[list.length - 1];
  blocksFocus(el, last.id);
  blocksCommit(el, true);
  return true;
}

const blocksPasteIds = (list) => blocksFrom(list.map((b, i) => ({ ...b, id: String(i) })));

/** Paste in a text block. Returns `false` when there is only one plain line, for the browser to type. */
function blocksPasteRich(el, t, ev) {
  const b = el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)];
  if (BLOCKS_RAW.includes(b.type)) return false;
  let short = false;
  const cut = () => {
    short = true;
  };
  const list = blocksPasteRead(el, ev.clipboardData, cut);
  const [first] = list;
  const text = first?.text && first.type !== "code";
  if (list.length === 1 && text && (first.type === "paragraph" || blocksRead(t, b.type).trim())) {
    if (!el._plain && ev.clipboardData.getData("text/html")) blocksPasteLine(el, t, b, first.text);
    else return false;
    return true;
  }
  if (list.length && el._synced) return blocksPasteAfter(...blocksSyncedOuter(el, t), ev); // a copy takes no blocks
  if (list.length && blocksPasteBlocks(el, t, b, list, cut) && short) blocksSay(el, UI.t("blocks.paste_short"));
  return list.length > 0;
}

/** Does the clipboard have text? Then a picture beside it is only a view of that text (a spreadsheet adds one). */
const blocksPasteHasText = (data) => !!data?.getData("text/plain").trim();

function blocksPasteWire(el) {
  const keys = (ev) => {
    el._plain = ev.type === "keydown" && ev.shiftKey && (ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "v";
  };
  const copied = () => {
    for (const ref of blocksPasteRefs(el)) BLOCKS_COPIED.add(ref);
  };
  el.addEventListener("copy", copied);
  el.addEventListener("cut", copied, true); // before the text goes
  el.addEventListener("keydown", keys, true);
  el.addEventListener("keyup", keys, true); // a paste from the mouse, later, is an ordinary one
}

/** What comes from elsewhere goes after block `at` (the last one selected, or a synced copy). */
function blocksPasteAfter(el, at, ev) {
  let short = false;
  const cut = () => {
    short = true;
  };
  const fit = blocksPasteFit(el, blocksPasteRead(el, ev.clipboardData, cut), cut);
  if (fit.length) blocksClipInsert(el, { blocks: blocksPasteIds(fit) }, at);
  if (short) blocksSay(el, UI.t("blocks.paste_short"));
  return fit.length > 0;
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksPaste = {
  blocksPasteRich,
  blocksPasteAfter,
  blocksPasteHasText,
  blocksPasteWire,
  blocksPasteKnown,
  blocksPasteOneLine,
  blocksPasteGrid,
};
