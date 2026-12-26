// BlockEditor, the clipboard for whole blocks. Copy and cut put two things there: Markdown as `text/plain` (the same
// text `blocks_to_markdown` writes in Python; a copy of it, because a clipboard event cannot wait for Python) and the
// blocks as JSON in a private type, for a lossless paste in an editor. A pasted JSON is checked here (sizes, fields,
// addresses), gets new ids, and Python checks the result again like any other event.

const BLOCKS_CLIP_MIME = "application/x-ardor-blocks";
const BLOCKS_CLIP_MAX = 4_000_000; // characters of a pasted JSON
const BLOCKS_CLIP_VERSION = 1;
const BLOCKS_CLIP_TEXT = ["id", "type", "text", "language", "parent", "src", "name", "description", "image", "ref"];
const BLOCKS_ADDRESS = /^https?:\/\/\S+$/i;
const BLOCKS_PREFIX = { h1: "# ", h2: "## ", h3: "### ", bullet: "- ", todo: "- [ ] ", quote: "> " };
const BLOCKS_MD_MARKS =
  /`[^`]+`|\*\*(\*[^*]+\*|.+?)\*\*|~~(.+?)~~|\*([^*\s](?:[^*]*[^*\s])?)\*|\[([^\][]{1,500})\]\(([^)\s(]{1,2048})\)/g;

// ---------------------------------------------------------------- Markdown (what blocks_to_markdown writes)

/** The line markdown of a text: page link as `[[id]]`, mention as `@id`, colour as its label. */
function blocksMdText(text) {
  return text.replace(BLOCKS_MD_MARKS, (all, bold, strike, italic, label, url) => {
    if (bold) return `**${blocksMdText(bold)}**`;
    if (strike) return `~~${blocksMdText(strike)}~~`;
    if (italic) return `*${blocksMdText(italic)}*`;
    if (!label) return all;
    const [kind, ...rest] = url.split(":");
    const value = rest.join(":");
    const inner = blocksMdText(label);
    if (kind === "page") return inner === value ? `[[${value}]]` : `[[${value}|${inner}]]`;
    return { mention: `@${value}`, color: inner }[kind] ?? `[${inner}](${url})`;
  });
}

function blocksMdTable(rows, header) {
  const cols = rows[0].length;
  const lines = [...(header ? [] : [Array(cols).fill("")]), ...rows].map(
    (r) => `| ${r.map((c) => c.replaceAll("|", "\\|")).join(" | ")} |`,
  );
  return [lines[0], `|${" --- |".repeat(cols)}`, ...lines.slice(1)].join("\n");
}

/** `code` between fences longer than any fence in it. */
function blocksMdCode(code, language) {
  const runs = [...code.matchAll(/^[ \t]*(`{3,})/gm)].map((m) => m[1].length + 1);
  const fence = "`".repeat(Math.max(3, ...runs));
  return { fence, text: `${fence}${language}\n${code}\n${fence}` };
}

/** The Markdown of one block (`runs` counts the numbered list it is in). */
function blocksMdBlock(b, runs) {
  const text = b.type === "code" ? b.text : blocksMdText(b.text);
  const pad = "  ".repeat(b.indent);
  if (b.type === "number") {
    for (const k of Object.keys(runs)) if (Number(k) > b.indent) delete runs[k];
    runs[b.indent] = (runs[b.indent] || 0) + 1;
    return `${pad}${runs[b.indent]}. ${text}`;
  }
  const link = (label) => (b.src ? `[${label.replace(/[\][]/g, "")}](${b.src})` : label);
  const simple = {
    code: blocksMdCode(b.text, b.language).text,
    divider: "---",
    callout: `> [!NOTE] ${text}`,
    table: b.rows.length ? blocksMdTable(b.rows, b.header) : "",
    image: b.src ? `![${text}](${b.src})` : text,
    file: link(b.name || b.src),
    pdf: link(b.name || b.src),
    bookmark: link(b.name || b.src),
    audio: link(text || b.src),
    video: link(text || b.src),
    equation: b.text ? `$$ ${b.text} $$` : "",
  };
  if (b.type in simple) return simple[b.type];
  return `${pad}${b.checked ? "- [x] " : (BLOCKS_PREFIX[b.type] ?? "")}${text}`;
}

/** The Markdown of `list` (blocks in list order): toggles as `<details>`, columns one after the other. */
function blocksMarkdown(list) {
  const ids = new Set(list.map((b) => b.id));
  const kids = new Map();
  for (const b of [...list].sort((a, c) => a.col - c.col)) {
    const key = ids.has(b.parent) ? b.parent : "";
    kids.set(key, [...(kids.get(key) || []), b]);
  }
  const pieces = [];
  const emit = (parent, col = null) => {
    let runs = {};
    for (const b of kids.get(parent) || []) {
      if (b.type === "view" || (col !== null && b.col !== col)) continue;
      if (b.type !== "number") runs = {};
      if (b.type === "toggle") {
        pieces.push(["toggle", `<details${b.open ? " open" : ""}>\n<summary>${blocksMdText(b.text)}</summary>`]);
        emit(b.id);
        pieces.push(["toggle", "</details>"]);
      } else if (b.type === "columns") {
        pieces.push(["columns", "<!-- columns -->"]);
        for (let n = 0; n < b.cols; n++) {
          if (n) pieces.push(["columns", "<!-- column -->"]);
          emit(b.id, n);
        }
        pieces.push(["columns", "<!-- /columns -->"]);
      } else pieces.push([b.type, blocksMdBlock(b, runs)]);
    }
  };
  emit("");
  let [out, prev] = ["", ""];
  for (const [kind, text] of pieces) {
    out += (out ? (BLOCK_LISTS.includes(kind) && kind === prev ? "\n" : "\n\n") : "") + text;
    prev = kind;
  }
  return out;
}

// ---------------------------------------------------------------- copy and cut

function blocksClipCopy(el, ev, cut) {
  if (!el._sel.size || ev.target !== el) return;
  const all = blocksSelList(el);
  const list = all.filter((b) => b.type !== "view");
  if (!list.length || (cut && list.length < all.length)) return blocksSay(el, UI.t("blocks.view_no_copy")); // a cut would lose it
  const roots = new Set(blocksSelRoots(el).filter((b) => b.type !== "view"));
  el._undo.clip = list.flatMap((b) => [b.src, b.image]);
  const blocks = list.map((b) => (roots.has(b) ? { ...b, parent: "", col: 0 } : b));
  ev.preventDefault();
  ev.clipboardData.setData("text/plain", blocksMarkdown(list));
  ev.clipboardData.setData(BLOCKS_CLIP_MIME, JSON.stringify({ v: BLOCKS_CLIP_VERSION, app: el._node.p.clip, blocks }));
  blocksSay(el, UI.t(cut ? "blocks.count_cut" : "blocks.count_copied", { count: roots.size }));
  if (cut) blocksSelDelete(el);
}

// ---------------------------------------------------------------- paste

/** The address of a pasted block: a web address or a picture inline, or one this document holds or just had cut. */
function blocksClipAddress(el, b, value) {
  const known = el._undo.clip.includes(value) || el._blocks.some((x) => x.src === value || x.image === value);
  if (!value || known || BLOCKS_ADDRESS.test(value)) return value;
  return b.type === "image" && /^data:image\/(png|jpe?g|gif|webp);base64,[\w+/=]+$/i.test(value) ? value : "";
}

/** `{ blocks, short }` of a pasted JSON (`short`: a text was cut), or `null` if it is not ours or not valid (no new ids yet). */
function blocksClipRead(el, raw) {
  if (!raw || raw.length > BLOCKS_CLIP_MAX) return null;
  let data;
  try {
    data = JSON.parse(raw);
  } catch {
    return null;
  }
  const p = el._node.p;
  const list = data?.blocks;
  if (data?.v !== BLOCKS_CLIP_VERSION || !Array.isArray(list) || !list.length || list.length > p.max_blocks)
    return null;
  const seen = new Set();
  for (const b of list) {
    const ok =
      b &&
      typeof b === "object" &&
      Object.keys(b).every((k) => BLOCK_FIELDS.includes(k)) &&
      BLOCKS_CLIP_TEXT.every((k) => b[k] === undefined || typeof b[k] === "string") &&
      b.id &&
      b.id.length <= 64 &&
      !seen.has(b.id) &&
      BLOCK_LABELS[b.type] &&
      b.type !== "view" && // only the app makes one
      (b.text || "").length <= p.max_text;
    if (!ok) return null;
    seen.add(b.id);
  }
  const known = data.app === p.clip ? undefined : blocksPasteKnown(el);
  let short = false;
  const fit = (b) => {
    const text = blocksSafe(b.text, known); // a link that becomes text takes one more character
    short ||= text.length > p.max_text;
    return blocksCut(text, p.max_text);
  };
  const blocks = blocksFrom(list).map((b) => ({
    ...b,
    text: BLOCKS_RAW.includes(b.type) ? b.text : fit(b),
    src: blocksClipAddress(el, b, b.src),
    image: blocksClipAddress(el, b, b.image),
  }));
  return { blocks, short };
}

/** The blocks of `made` Python takes: a synced one needs its source in the document, in `sources` or among them. */
function blocksClipHeld(el, made) {
  const all = new Map([...el._blocks, ...made].map((b) => [b.id, b]));
  const kept = [...el._blocks, ...made.filter((b) => b.type !== "synced")];
  const out = new Set();
  for (const b of made) {
    if (b.type === "synced") {
      const source = all.get(b.ref);
      const found = source ? !["synced", "view"].includes(source.type) : el._sources.has(b.ref);
      if (!found || blocksSyncedNested([...kept, b])) continue;
      kept.push(b);
    }
    out.add(b);
  }
  return out;
}

/** Puts `blocks` after block `at` (which an empty paragraph gives up its place to) and returns the outermost ones that
 *  went in (a synced copy with no source stays out). */
function blocksClipPut(el, blocks, at) {
  const deep = at && blocksDepth(el, at) + blocksForestHeight(blocks) > el._node.p.max_depth;
  const where = at && !deep ? { parent: at.parent, col: at.col } : { parent: "", col: 0 };
  const { made, roots } = blocksClone(el, blocks, where);
  const held = blocksClipHeld(el, made);
  if (!held.size) return [];
  const blank = blocksBlank(el, at) && !made.some((b) => b.ref === at.id);
  const spot = at ? blocksFind(el, at.id) + (blank ? 0 : 1) : el._blocks.length;
  el._blocks.splice(spot, blank ? 1 : 0, ...held);
  blocksSync(el);
  return roots.filter((b) => held.has(b));
}

/** Pasted `blocks` after block `at`; they come out selected. */
function blocksClipInsert(el, { blocks, short }, at) {
  if (blocksFull(el, blocks.length)) return;
  const copies = () => el._blocks.filter((b) => b.type === "synced").length;
  const due = copies() + blocks.filter((b) => b.type === "synced").length;
  const roots = blocksClipPut(el, blocks, at);
  if (roots.length) {
    blocksSelSet(
      el,
      roots.map((b) => b.id),
    );
    blocksCommit(el, true);
  }
  if (short) blocksSay(el, UI.t("blocks.paste_short"));
  if (copies() < due) blocksSay(el, UI.t("blocks.source_removed")); // after what the selection says
}

/** Paste in a text block: our blocks go after it (after the copy, in a synced one); anything else is left to the text
 *  paste. */
function blocksClipPaste(sub, t, ev) {
  const [el, at] = blocksSyncedOuter(sub, t);
  const read = el._plain ? null : blocksClipRead(el, ev.clipboardData?.getData(BLOCKS_CLIP_MIME));
  if (!read) return false;
  ev.preventDefault();
  blocksClipInsert(el, read, at);
  return true;
}

function blocksClipWire(el) {
  el.addEventListener("copy", (ev) => blocksClipCopy(el, ev, false));
  el.addEventListener("cut", (ev) => blocksClipCopy(el, ev, true));
  el.addEventListener("paste", (ev) => {
    if (!el._sel.size || ev.target !== el) return;
    const read = el._plain ? null : blocksClipRead(el, ev.clipboardData?.getData(BLOCKS_CLIP_MIME));
    const at = blocksSelList(el).at(-1);
    if (read) blocksClipInsert(el, read, at);
    else if (!blocksPasteAfter(el, at, ev)) return;
    ev.preventDefault();
  });
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksClip = { blocksClipHeld, blocksClipPut, blocksClipPaste, blocksClipWire, blocksMarkdown };
