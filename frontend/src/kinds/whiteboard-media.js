// Whiteboard: images pasted or dropped on the board. An image file becomes an `image` shape holding a `data:` URL
// (within the limits Python also enforces); any other file becomes a `file` card with its name. Nothing is read
// beyond that: the page has no file access.

const WB_MAX_IMAGE = 2_000_000; // bytes of one image, the same limit as Python
const WB_MAX_SRC = Math.floor((WB_MAX_IMAGE * 4) / 3) + 100; // characters of one `src`, as a base64 `data:` URL
const WB_MAX_TOTAL_SRC = 5 * WB_MAX_SRC; // characters of all the images on the board, the same limit as Python
const WB_IMAGE_TYPE = /^image\/(png|jpe?g|gif|webp|svg\+xml)$/; // what Python's `Image` check accepts as `data:`
const WB_PIC_SIDE = 480; // longest side of a new picture, in board units
const WB_PIC_FALLBACK = 200; // side of a picture whose size cannot be read
const WB_FILE_SIZE = [200, 48]; // a file card
const WB_DROP_STEP = 24; // offset between the shapes of one drop

const wbSrcSize = (list) => list.reduce((n, s) => n + s.src.length, 0);

function wbMediaToast(text, description) {
  UI.toast({ text, description, tone: "warning" });
}

/** Would `extra` more images pass the board's image limit? If not, warns and returns `true`. */
function wbSrcFull(list, extra) {
  const full = wbSrcSize(list) + wbSrcSize(extra) > WB_MAX_TOTAL_SRC;
  if (full) wbMediaToast("Board image limit reached", "Remove an image to add another.");
  return full;
}

const wbRead = (file) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });

const wbNaturalSize = (src) =>
  new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve([img.naturalWidth || WB_PIC_FALLBACK, img.naturalHeight || WB_PIC_FALLBACK]);
    img.onerror = () => resolve([WB_PIC_FALLBACK, WB_PIC_FALLBACK]);
    img.src = src;
  });

/** The shape for one file at `at`, or `null` (with a toast) when the file is refused. */
async function wbFromFile(el, file, at) {
  const base = (type, size) => ({
    ...wbNew(el, type, { x: at.x - size[0] / 2, y: at.y - size[1] / 2 }),
    w: size[0],
    h: size[1],
  });
  if (!file.type.startsWith("image/")) return { ...base("file", WB_FILE_SIZE), text: file.name.slice(0, 200) };
  if (!WB_IMAGE_TYPE.test(file.type)) return wbMediaToast("Image not supported", "Use PNG, JPEG, GIF, WebP or SVG.");
  if (file.size > WB_MAX_IMAGE)
    return wbMediaToast("Image too large", `Up to ${WB_MAX_IMAGE / 1_000_000} MB per image.`);
  const src = await wbRead(file);
  if (src.length > WB_MAX_SRC)
    return wbMediaToast("Image too large", `Up to ${WB_MAX_IMAGE / 1_000_000} MB per image.`);
  const [w, h] = await wbNaturalSize(src);
  const k = Math.min(1, WB_PIC_SIDE / Math.max(w, h));
  return { ...base("image", [Math.round(w * k), Math.round(h * k)]), src };
}

/** Adds what the files become, around the board point `at`; one step of undo for the whole drop. */
async function wbAddFiles(el, files, at) {
  if (el._p.readonly || !files.length) return;
  const made = [];
  for (const [i, file] of files.entries()) {
    const s = await wbFromFile(el, file, { x: at.x + i * WB_DROP_STEP, y: at.y + i * WB_DROP_STEP });
    if (s) made.push(s);
  }
  const before = el._shapes;
  if (!made.length || before.length + made.length > UI.wb.maxShapes || wbSrcFull(before, made)) return;
  el._shapes = [...before, ...made];
  wbRender(el);
  wbSelect(el, new Set(made.map((s) => s.id)));
  UI.wb.record(el, before);
  UI.wb.sync(el);
}

const wbViewCenter = (el) => {
  const r = el._svg.getBoundingClientRect();
  return wbPoint(el, { clientX: r.left + r.width / 2, clientY: r.top + r.height / 2 });
};

/** Paste and drop of files on the board. */
function wbMedia(el) {
  el.addEventListener("paste", (ev) => {
    const files = [...(ev.clipboardData?.files ?? [])];
    if (ev.target.closest("textarea, .ui-wb-embeds") || !files.length) return;
    ev.preventDefault();
    wbAddFiles(el, files, wbViewCenter(el));
  });
  el.addEventListener("dragover", (ev) => {
    if (!el._p.readonly && ev.dataTransfer?.types.includes("Files")) ev.preventDefault();
  });
  el.addEventListener("drop", (ev) => {
    if (el._p.readonly || !ev.dataTransfer?.files.length) return;
    ev.preventDefault();
    wbAddFiles(el, [...ev.dataTransfer.files], wbPoint(el, ev));
  });
}

UI.wb = Object.assign(UI.wb ?? {}, { media: wbMedia, srcFull: wbSrcFull });
