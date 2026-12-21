// Outline: table of contents. A click scrolls the heading into view inside `target`; the page itself follows the
// scroll (IntersectionObserver) and marks the heading at the top, with no trip to Python.

const OUTLINE_LINE_PX = 64; // a heading wholly above this line (from the top of the scroll area) is "passed"
const OUTLINE_INDENT_REM = 0.75;
const OUTLINE_LOCK_MS = 800; // after a click the spy waits for the smooth scroll, so the clicked item stays current

/** The element of a heading inside the target: a BlockEditor block (`data-id`) or a Markdown heading (`id`). */
function outlineHeading(el, id) {
  const key = el._node.p.target;
  const root = key == null ? null : document.querySelector(`[data-key="${CSS.escape(String(key))}"]`);
  if (!root) return null;
  const safe = CSS.escape(id);
  return root.querySelector(`.ui-block[data-id="${safe}"], [id="${safe}"]`);
}

/** The nearest ancestor that scrolls (null: the page itself). */
function outlineScroller(node) {
  for (let p = node.parentElement; p; p = p.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(p).overflowY) && p.scrollHeight > p.clientHeight) return p;
  }
  return null;
}

function outlinePaint(el) {
  for (const btn of el._buttons) {
    if (btn.dataset.item === el._active) btn.setAttribute("aria-current", "location");
    else btn.removeAttribute("aria-current");
  }
}

function outlineSet(el, id) {
  if (id === el._active) return;
  el._active = id;
  outlinePaint(el);
}

/** The scroll spy: the last heading that has gone above the line; before the first one, the first. */
function outlineSpy(el) {
  if (performance.now() < el._lock) return;
  const heads = el._heads.map((h, i) => [h, el._items[i][2]]).filter(([h]) => h);
  if (!heads.length) return;
  const top = el._root ? el._root.getBoundingClientRect().top : 0;
  const passed = heads.filter(([h]) => h.getBoundingClientRect().bottom <= top + OUTLINE_LINE_PX);
  const box = el._root || document.documentElement;
  const atEnd = box.scrollTop > 0 && box.scrollTop + box.clientHeight >= box.scrollHeight - 2; // the last ones never reach the top
  outlineSet(el, (atEnd ? heads.at(-1) : passed.at(-1) || heads[0])[1]);
}

/** (Re)observes the headings that exist now; cheap when nothing changed, so it also runs on DOM changes. */
function outlineSync(el) {
  if (!el.isConnected) return;
  const heads = el._items.map(([, , id]) => outlineHeading(el, id));
  if (heads.length === el._heads.length && heads.every((h, i) => h === el._heads[i])) return;
  el._io?.disconnect();
  el._end?.[0].removeEventListener("scrollend", el._end[1]);
  el._heads = heads;
  const found = heads.filter(Boolean);
  if (!found.length) return;
  el._root = outlineScroller(found[0]);
  el._io = new IntersectionObserver(() => outlineSpy(el), {
    root: el._root,
    rootMargin: `-${OUTLINE_LINE_PX}px 0px 0px 0px`,
  });
  for (const h of found) el._io.observe(h);
  const spy = () => outlineSpy(el);
  el._end = [el._root || document, spy]; // IntersectionObserver only speaks at the line; this covers the end of the area
  el._end[0].addEventListener("scrollend", spy);
  outlineSpy(el);
}

function outlineWatch(el) {
  const key = el._node.p.target;
  const root = key == null ? null : document.querySelector(`[data-key="${CSS.escape(String(key))}"]`);
  el._mo?.disconnect();
  if (!root) return;
  el._mo = new MutationObserver(() => requestAnimationFrame(() => outlineSync(el)));
  el._mo.observe(root, { childList: true, subtree: true });
}

function outlineGo(el, id) {
  const head = outlineHeading(el, id);
  if (head) {
    const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
    const box = outlineScroller(head); // only that area moves; the page around it stays where it is
    if (box)
      box.scrollTo({
        top: box.scrollTop + head.getBoundingClientRect().top - box.getBoundingClientRect().top,
        behavior,
      });
    else head.scrollIntoView({ block: "start", behavior });
  }
  el._lock = performance.now() + OUTLINE_LOCK_MS;
  outlineSet(el, id);
  UI.emit(el._node.id, "select", id);
}

function outlineBuild(el) {
  const { items, active, label } = el._node.p;
  el._items = items;
  el._active = active ?? items[0]?.[2] ?? null;
  el._buttons = [];
  el.setAttribute("aria-label", label);
  const list = UI.h("ul", "ui-outline-list");
  for (const [level, text, id] of items) {
    const btn = UI.h("button", "ui-outline-item", text);
    btn.type = "button";
    btn.dataset.item = id;
    btn.style.paddingInlineStart = `${(level - 1) * OUTLINE_INDENT_REM + 0.5}rem`;
    btn.addEventListener("click", () => outlineGo(el, id));
    const li = UI.h("li");
    li.append(btn);
    list.append(li);
    el._buttons.push(btn);
  }
  el.replaceChildren(list);
  outlinePaint(el);
  el._heads = [];
  el._lock = 0;
  requestAnimationFrame(() => {
    outlineWatch(el);
    outlineSync(el);
  });
}

UI.kind("outline", {
  leaf: true,
  create(node) {
    const el = UI.h("nav", "ui-outline");
    el._node = node;
    outlineBuild(el);
    return el;
  },
  update(el, prop, value) {
    if (prop === "active") outlineSet(el, value ?? el._active);
    else if (prop === "items" || prop === "target" || prop === "label") outlineBuild(el);
    else return false;
    return true;
  },
  removed(el) {
    el._end?.[0].removeEventListener("scrollend", el._end[1]);
    el._io?.disconnect();
    el._mo?.disconnect();
  },
});
