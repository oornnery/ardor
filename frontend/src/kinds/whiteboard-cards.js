// Whiteboard: what the shapes besides the plain ones add to the drawing: the title of a frame, an image, rendered
// Markdown, a file card and the placeholder of an embed with no component. Stateless; called by wbDraw.

const WB_TITLE_H = 24; // height of the title of a frame, above its top edge
const WB_PIC_REF = "no-referrer"; // a remote image does not carry the page address

function wbFrame(s, o) {
  const y = s.y - WB_TITLE_H;
  const hit = UI.wb.el("rect", { class: "ui-wb-hit-fill", x: s.x, y, width: Math.max(s.w, 1), height: WB_TITLE_H });
  const title = UI.wb.el("foreignObject", { x: s.x, y, width: Math.max(s.w, 1), height: WB_TITLE_H });
  const div = document.createElement("div");
  div.className = "ui-wb-frame-title";
  div.textContent = o.editing ? "" : s.text; // always text, never HTML
  title.append(div);
  return [hit, title];
}

function wbPicture(s) {
  if (!s.src) return [];
  const img = UI.wb.el("image", { x: s.x, y: s.y, width: s.w, height: s.h, preserveAspectRatio: "xMidYMid meet" });
  img.setAttribute("href", s.src);
  img.setAttribute("referrerpolicy", WB_PIC_REF);
  return [img];
}

function wbHtmlBox(s, className) {
  const fo = UI.wb.el("foreignObject", { x: s.x, y: s.y, width: Math.max(s.w, 1), height: Math.max(s.h, 1) });
  const div = document.createElement("div");
  div.className = className;
  fo.append(div);
  return [fo, div];
}

/** Markdown: `html` is what Python rendered (and sanitized); until it arrives the source shows as plain text. */
function wbMarkdown(s, o) {
  if (o.editing) return [];
  const [fo, div] = wbHtmlBox(s, "ui-wb-md ui-markdown");
  const html = o.html?.[s.id];
  if (html == null) div.textContent = s.text;
  else div.innerHTML = html;
  return [fo];
}

function wbFile(s, o) {
  if (o.editing) return [];
  const [fo, div] = wbHtmlBox(s, "ui-wb-file");
  const icon = document.createElement("span");
  icon.className = "ui-wb-file-icon";
  if (o.icons?.file) icon.append(UI.icon(o.icons.file, 16));
  const name = document.createElement("span");
  name.className = "ui-wb-file-name";
  name.textContent = s.text || UI.t("whiteboard.untitled"); // always text, never HTML
  div.append(icon, name);
  return [fo];
}

/** An embed whose component is not there: an empty box with the key it asked for. */
function wbEmbedEmpty(s, o) {
  if (o.keys?.has(s.embed)) return [];
  const [fo, div] = wbHtmlBox(s, "ui-wb-label ui-wb-embed-empty");
  div.textContent = s.embed;
  return [fo];
}

const WB_CARDS = {
  frame: wbFrame,
  image: wbPicture,
  markdown: wbMarkdown,
  file: wbFile,
  embed: wbEmbedEmpty,
};

UI.wb = Object.assign(UI.wb ?? {}, { card: (s, o) => WB_CARDS[s.type]?.(s, o) ?? [], titleH: WB_TITLE_H });
