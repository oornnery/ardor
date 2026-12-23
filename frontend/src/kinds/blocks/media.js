// BlockEditor, the image block: a picture with a caption (a text line) and a width preset. A picture enters from an
// address typed in the empty block, or from a file pasted or dropped: it becomes a capped `data:` URL (`max_image`
// bytes; over it a toast and nothing is added). Python checks `src` again, like the `Image` component.

const BLOCKS_IMAGE_TYPE = /^image\/(png|jpe?g|gif|webp)$/; // what Python's `Image` check accepts as `data:`
const BLOCKS_IMAGE_URL = /^https?:\/\/\S+$/i;
const BLOCKS_WIDTHS = [25, 50, 75, 100];

function blocksImageBuild(el, root, b, body) {
  const fig = UI.h("figure", "ui-block-fig");
  const pic = UI.h("div", "ui-block-pic");
  pic.tabIndex = 0;
  pic.setAttribute("aria-label", UI.t("blocks.image_remove"));
  pic.addEventListener("keydown", (ev) => blocksAtomKey(el, root, ev));
  const t = blocksTextEl(el, b);
  t.dataset.ph = UI.t("blocks.caption");
  t.setAttribute("aria-label", UI.t("blocks.image_caption"));
  Object.assign(root, { _pic: pic, _fig: fig, _text: t, _focus: pic });
  fig.append(pic, t);
  body.append(fig);
  blocksImageDraw(el, root, b);
}

function blocksImageDraw(el, root, b) {
  const pic = root._pic;
  root._src = b.src;
  pic.replaceChildren();
  if (b.src) {
    const img = UI.h("img");
    img.src = b.src;
    img.alt = root._text.textContent;
    img.referrerPolicy = "no-referrer"; // a remote image does not learn where it is shown
    img.draggable = false;
    img.addEventListener("error", () => pic.classList.add("broken"));
    pic.classList.remove("broken");
    pic.append(img, UI.h("span", "ui-block-pic-error", UI.t("blocks.image_load_failed")));
  } else pic.append(blocksImageEmpty(el, root));
  pic.append(...blocksImageWidths(el, root, b));
}

function blocksImageEmpty(el, root) {
  const box = UI.h("div", "ui-block-pic-empty");
  box.append(UI.h("span", "", UI.t("blocks.image_prompt")));
  if (el._node.p.readonly) return box;
  const input = UI.h("input", "ui-block-pic-url");
  input.placeholder = "https://";
  input.setAttribute("aria-label", UI.t("blocks.image_address"));
  input.addEventListener("keydown", (ev) => {
    if (ev.key !== "Enter") return;
    ev.preventDefault();
    const url = input.value.trim();
    if (!BLOCKS_IMAGE_URL.test(url)) return input.setAttribute("aria-invalid", "true");
    el._blocks[blocksFind(el, root.dataset.id)].src = url;
    blocksRefresh(el, root, el._blocks[blocksFind(el, root.dataset.id)]);
    blocksCommit(el, true);
  });
  box.append(input);
  return box;
}

function blocksImageWidths(el, root, b) {
  if (el._node.p.readonly || !b.src) return [];
  const bar = UI.h("div", "ui-block-picbar");
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", UI.t("blocks.image_width"));
  for (const w of BLOCKS_WIDTHS) {
    const btn = UI.h("button", "ui-button ghost sm", `${w}%`);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(b.width === w));
    btn.addEventListener("click", () => {
      const cur = el._blocks[blocksFind(el, root.dataset.id)];
      cur.width = w;
      blocksRefresh(el, root, cur);
      blocksCommit(el, true);
    });
    bar.append(btn);
  }
  return [bar];
}

function blocksImageRefresh(el, root, b) {
  root._fig.style.setProperty("--w", `${b.width}%`);
  if (root._src !== b.src || root._width !== b.width) blocksImageDraw(el, root, b);
  root._width = b.width;
}

// ---------------------------------------------------------------- paste and drop

/** Reads an image file into a new image block after `after` (a block, or `null` for the end). */
function blocksImageAdd(el, file, after) {
  const max = el._node.p.max_image;
  if (file.size > max) {
    UI.toast({
      text: UI.t("image.too_large"),
      description: UI.t("blocks.image_max", { kb: Math.floor(max / 1000) }),
      tone: "warning",
    });
    return;
  }
  if (blocksFull(el)) return;
  const reader = new FileReader();
  reader.onload = () => {
    if (typeof reader.result !== "string" || blocksFull(el)) return;
    const nb = { ...blocksNew(el, "image", "", 0, after), src: reader.result };
    const spot = after ? blocksFind(el, after.id) : el._blocks.length - 1;
    const blank = after && after.type === "paragraph" && !after.text && !blocksKids(el, after.id).length;
    el._blocks.splice(spot + (blank ? 0 : 1), blank ? 1 : 0, nb); // an empty paragraph makes room for the image
    blocksSync(el);
    blocksFocus(el, nb.id);
    blocksCommit(el, true);
  };
  reader.onerror = () => UI.toast({ text: UI.t("blocks.image_read_failed"), tone: "warning" });
  reader.readAsDataURL(file);
}

/** The images among `files`: adds them and returns `true` when there was at least one image file. */
function blocksImages(el, files, from) {
  const list = [...files].filter((f) => f.type.startsWith("image/"));
  const at = from ? el._blocks[blocksFind(el, from.dataset.id)] : el._blocks.at(-1);
  for (const f of list) {
    if (BLOCKS_IMAGE_TYPE.test(f.type)) blocksImageAdd(el, f, at);
    else UI.toast({ text: UI.t("image.type_unsupported"), description: UI.t("blocks.image_types"), tone: "warning" });
  }
  return list.length > 0;
}

function blocksMediaWire(el) {
  el.addEventListener(
    "paste",
    (ev) => {
      if (blocksInView(el, ev.target) || blocksPasteHasText(ev.clipboardData)) return;
      if (blocksImages(el, ev.clipboardData?.files || [], ev.target.closest?.(".ui-block"))) {
        ev.preventDefault();
        ev.stopPropagation();
      }
    },
    true,
  );
  el.addEventListener("dragover", (ev) => {
    if (ev.dataTransfer?.types.includes("Files")) ev.preventDefault();
  });
  el.addEventListener("drop", (ev) => {
    if (!ev.dataTransfer?.types.includes("Files")) return;
    ev.preventDefault(); // a file dropped on the page would otherwise open in it
    if (!blocksInView(el, ev.target)) blocksImages(el, ev.dataTransfer.files, ev.target.closest?.(".ui-block"));
  });
}

// used by blocks.js: Biome looks at one file at a time and would flag them as unused
UI.blocksMedia = { blocksImageBuild, blocksImageRefresh, blocksMediaWire };
