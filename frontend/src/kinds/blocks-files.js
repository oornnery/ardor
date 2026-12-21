// BlockEditor, blocks that point at something: file and pdf (a card; the app opens it with `on_open`), audio and video
// (native players), bookmark (a link card the app fills). The document holds addresses, never bytes. Python checks
// every address again; the page only gives a source to a player or a link when it is a web, `file:` or relative address.

const BLOCKS_WEB = /^https?:\/\/\S+$/i;
const BLOCKS_PLAYER_PROTOCOLS = ["http:", "https:", "file:"];
const BLOCKS_FILE_KINDS = {
  "file-image": ["png", "jpg", "jpeg", "gif", "webp", "svg", "bmp"],
  "file-audio": ["mp3", "wav", "flac", "ogg", "m4a", "aac"],
  "file-video": ["mp4", "mov", "mkv", "webm", "avi"],
  "file-archive": ["zip", "tar", "gz", "7z", "rar", "xz"],
  "file-code": ["py", "js", "ts", "json", "html", "css", "sh", "c", "rs", "go", "toml", "yaml", "yml"],
  "file-spreadsheet": ["csv", "tsv", "xls", "xlsx", "ods"],
  "file-text": ["txt", "md", "doc", "docx", "odt", "rtf", "pdf"],
};
const BLOCKS_SIZE_UNITS = ["B", "KB", "MB", "GB", "TB", "PB"];
const BLOCKS_FILES = ["file", "pdf"];
const BLOCKS_PLAYERS = ["audio", "video"];
const BLOCKS_POINTING = ["file", "pdf", "audio", "video", "bookmark"];
const blocksFileKey = (b) => JSON.stringify([b.src, b.name, b.size, b.description, b.image]);

/** `1536` as `1.5 KB`. */
function blocksSize(bytes) {
  let n = bytes;
  let unit = 0;
  while (n >= 1000 && unit < BLOCKS_SIZE_UNITS.length - 1) {
    n /= 1000;
    unit++;
  }
  return `${unit ? n.toFixed(n < 10 ? 1 : 0) : n} ${BLOCKS_SIZE_UNITS[unit]}`;
}

/** The last part of an address or path, for a file the page names by its address. */
const blocksBaseName = (src) => decodeURIComponent(src.split(/[?#]/)[0].split(/[/\\]/).filter(Boolean).at(-1) || src);
const blocksExt = (name) => (name.includes(".") ? name.split(".").at(-1).toLowerCase() : "");

/** Can a player or a link take this address? Web, `file:` and relative addresses only; never `javascript:` or `data:`. */
function blocksSafeSource(src) {
  if (!src) return false;
  try {
    return BLOCKS_PLAYER_PROTOCOLS.includes(new URL(src, document.baseURI).protocol);
  } catch {
    return false;
  }
}

function blocksFileIcon(el, b) {
  const ext = blocksExt(b.name || b.src);
  const kind = Object.keys(BLOCKS_FILE_KINDS).find((k) => BLOCKS_FILE_KINDS[k].includes(ext)) || "file";
  return UI.icon(el._node.p.icons[b.type === "pdf" ? "file-text" : kind], 20);
}

// ---------------------------------------------------------------- the empty block: an address can be typed

function blocksSourceInput(el, root, label, hint) {
  const box = UI.h("div", "ui-block-pic-empty");
  box.append(UI.h("span", "", hint));
  if (el._node.p.readonly) return box;
  const input = UI.h("input", "ui-block-pic-url");
  input.placeholder = "https://";
  input.setAttribute("aria-label", label);
  input.addEventListener("keydown", (ev) => {
    if (ev.key !== "Enter") return;
    ev.preventDefault();
    const url = input.value.trim();
    if (!BLOCKS_WEB.test(url) || url.length > el._node.p.max_src) return input.setAttribute("aria-invalid", "true");
    const cur = el._blocks[blocksFind(el, root.dataset.id)];
    cur.src = url;
    if (BLOCKS_FILES.includes(cur.type) || cur.type === "bookmark") cur.name = blocksBaseName(url).slice(0, 255);
    blocksRefresh(el, root, cur);
    blocksCommit(el, true);
  });
  box.append(input);
  return box;
}

/** Keys on the card or player box itself (the controls inside keep theirs): arrows, Delete, Enter adds a paragraph. */
function blocksPointKey(el, root, ev) {
  if (ev.target !== root._focus || (ev.key === "Enter" && ev.target.tagName !== "DIV")) return; // Enter opens a card
  blocksAtomKey(el, root, ev);
}

// ---------------------------------------------------------------- file, pdf and bookmark: a card in a holder

function blocksHolderBuild(el, root, b, body) {
  const holder = UI.h("div", "ui-block-mark");
  holder.addEventListener("keydown", (ev) => blocksPointKey(el, root, ev));
  root._holder = holder;
  body.append(holder);
  blocksCardDraw(el, root, b);
}

/** The empty state (an address can be typed) or the card; the card is what takes the focus. */
function blocksCardDraw(el, root, b) {
  const holder = root._holder;
  blocksPdfDispose(root);
  holder.replaceChildren();
  const bookmark = b.type === "bookmark";
  const empty = bookmark ? !BLOCKS_WEB.test(b.src) : !b.src && !b.name;
  holder.tabIndex = empty ? 0 : -1;
  root._focus = holder;
  if (empty) {
    const what = bookmark ? UI.t("blocks.what_link") : b.type === "pdf" ? "PDF" : UI.t("blocks.what_file");
    return holder.append(
      blocksSourceInput(el, root, UI.t("blocks.address_of", { what }), UI.t("blocks.none_yet", { what })),
    );
  }
  const card = bookmark ? blocksBookmarkCard(b) : blocksFileCard(el, root, b);
  holder.append(card);
  root._focus = card;
  if (b.type === "pdf") holder.append(blocksPdfPanel(el, root, b));
}

function blocksFileCard(el, root, b) {
  const opens = el._node.p.opens_files;
  const card = UI.h(opens ? "button" : "div", "ui-block-file");
  if (opens) card.type = "button";
  else card.tabIndex = 0;
  card.addEventListener("click", () => {
    const cur = el._blocks[blocksFind(el, root.dataset.id)];
    if (opens && cur.src) UI.emit(el._node.id, "open", cur.id);
  });
  const title = b.name || blocksBaseName(b.src);
  const meta = [b.type === "pdf" ? "PDF" : blocksExt(title).toUpperCase(), b.size ? blocksSize(b.size) : ""];
  const text = UI.h("span", "ui-block-file-text");
  text.append(
    UI.h("span", "ui-block-file-name", title),
    UI.h("span", "ui-block-file-meta", meta.filter(Boolean).join(" · ")),
  );
  card.append(blocksFileIcon(el, b), text);
  if (opens) card.append(UI.icon(el._node.p.icons["external-link"], 16));
  card.setAttribute(
    "aria-label",
    UI.t(opens ? "blocks.file_opens" : "blocks.file_label", { type: BLOCK_LABELS[b.type], title }),
  );
  return card;
}

function blocksBookmarkCard(b) {
  const host = new URL(b.src).hostname;
  const card = UI.h("a", "ui-block-bookmark");
  card.href = b.src;
  card.target = "_blank";
  card.rel = "noopener noreferrer";
  const text = UI.h("span", "ui-block-bookmark-text");
  text.append(UI.h("span", "ui-block-file-name", b.name || host));
  if (b.description) text.append(UI.h("span", "ui-block-bookmark-desc", b.description));
  text.append(UI.h("span", "ui-block-file-meta", host));
  card.append(text);
  if (b.image && (BLOCKS_WEB.test(b.image) || /^data:image\//i.test(b.image))) {
    const img = UI.h("img", "ui-block-bookmark-img");
    img.src = b.image;
    img.alt = "";
    img.referrerPolicy = "no-referrer";
    img.addEventListener("error", () => img.remove());
    card.append(img);
  }
  return card;
}

// ---------------------------------------------------------------- audio and video

function blocksPlayerBuild(el, root, b, body) {
  const fig = UI.h("figure", "ui-block-fig ui-block-player");
  const box = UI.h("div", "ui-block-pic");
  box.tabIndex = 0;
  box.setAttribute("aria-label", UI.t("blocks.file_remove", { type: BLOCK_LABELS[b.type] }));
  box.addEventListener("keydown", (ev) => blocksPointKey(el, root, ev));
  const t = blocksTextEl(el, b);
  t.dataset.ph = UI.t("blocks.caption");
  t.setAttribute("aria-label", UI.t("blocks.file_caption", { type: BLOCK_LABELS[b.type] }));
  Object.assign(root, { _pic: box, _fig: fig, _text: t, _focus: box });
  fig.append(box, t);
  body.append(fig);
  blocksPlayerDraw(el, root, b);
}

function blocksPlayerDraw(el, root, b) {
  const box = root._pic;
  box.replaceChildren();
  const src = blocksMediaSrc(el, b);
  if (!blocksSafeSource(src))
    return box.append(
      blocksSourceInput(
        el,
        root,
        UI.t("blocks.address_of", { what: BLOCK_LABELS[b.type].toLowerCase() }),
        UI.t("blocks.none_yet", { what: BLOCK_LABELS[b.type].toLowerCase() }),
      ),
    );
  const media = UI.h(b.type);
  media.controls = true;
  media.preload = "none";
  if (b.type === "video") media.preload = "metadata";
  media.src = src;
  media.setAttribute("aria-label", root._text.textContent || BLOCK_LABELS[b.type]);
  box.append(media);
}

// ---------------------------------------------------------------- what to do on a change

/** Builds the part of a block that points at something (the three kinds above). */
function blocksPointBuild(el, root, b, body) {
  if (BLOCKS_PLAYERS.includes(b.type)) blocksPlayerBuild(el, root, b, body);
  else blocksHolderBuild(el, root, b, body);
  root._seen = blocksFileKey(b);
}

/** A block changed (typing, Python's value): draws again only when its address, name or size changed. */
function blocksPointRefresh(el, root, b) {
  const key = blocksFileKey(b);
  if (root._seen === key) return;
  root._seen = key;
  if (BLOCKS_PLAYERS.includes(b.type)) blocksPlayerDraw(el, root, b);
  else blocksCardDraw(el, root, b);
}

/** Python sent other media URLs: the cards and players that depend on them draw again. */
function blocksPointMedia(el) {
  for (const b of el._blocks) {
    const dom = BLOCKS_POINTING.includes(b.type) && el._doms.get(b.id);
    if (!dom) continue;
    dom._seen = null;
    blocksPointRefresh(el, dom, b);
  }
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksFiles = { blocksPointBuild, blocksPointRefresh, blocksPointMedia, BLOCKS_POINTING };
