// Groups: ButtonGroup, InputGroup, Item and Resizable.

// ---------------------------------------------------------------- ButtonGroup

function paintButtonGroup(el, p) {
  el.classList.toggle("vertical", p.orientation === "vertical");
  if (p.label) el.setAttribute("aria-label", p.label);
  else el.removeAttribute("aria-label");
}

UI.kind("button-group", {
  create(node) {
    const el = UI.h("div", "ui-button-group");
    el.setAttribute("role", "group");
    paintButtonGroup(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop !== "orientation" && prop !== "label") return false;
    paintButtonGroup(el, node.p);
    return true;
  },
});

// ---------------------------------------------------------------- InputGroup

UI.kind("input-group-addon", {
  create(node) {
    const el = UI.h("div", "ui-input-group-addon");
    el.dataset.align = node.p.align === "end" ? "end" : "start";
    return el;
  },
});

UI.kind("input-group", {
  create(node) {
    const p = node.p;
    const box = UI.h("div", "ui-input-group");
    const input = UI.h("input", "ui-input-group-control");
    input.type = p.type || "text";
    input.value = p.value ?? "";
    input.placeholder = p.placeholder || "";
    input.disabled = !!p.disabled;
    box.append(input);
    const wrap = UI.field(node, input);
    wrap.replaceChild(box, input);
    box.append(input);
    // add-ons: "start" before the field, "end" after
    const place = (child) => (child.dataset.align === "end" ? box.append(child) : box.insertBefore(child, input));
    wrap._slot = {
      get children() {
        return [...box.children].filter((c) => c !== input);
      },
      append: place,
      insertBefore: place,
    };
    // clicking the add-on text or icon moves focus to the field
    box.addEventListener("click", (ev) => {
      if (!ev.target.closest("button, a, input")) input.focus();
    });
    const out = typing(input, node, (v) => UI.emit(wrap._node.id, "change", v));
    input._typing = out;
    input.addEventListener("input", out.schedule);
    input.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter" || ev.isComposing) return;
      out.flush();
      UI.emit(wrap._node.id, "submit", input.value);
    });
    return wrap;
  },
  update(el, prop, value, node) {
    const input = el._control;
    if (prop === "value") {
      if (input._typing.pending() || input._typing.isEcho(value ?? "")) return true;
      if (input.value !== (value ?? "") && value !== input._sent) input.value = value ?? "";
      input._sent = undefined;
    } else if (prop === "placeholder") input.placeholder = value || "";
    else if (prop === "disabled") input.disabled = !!value;
    else if (prop === "debounce") return true;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- Item

const isClickable = (el) => (el._node.on || []).includes("click");

function paintItem(el, p) {
  el.className = `ui-item ${p.variant || "default"} ${p.size || "default"}${p.inset ? " inset" : ""}${p.actions_on_hover ? " actions-on-hover" : ""}`;
}

UI.kind("item", {
  create(node) {
    const el = UI.h("div", "ui-item");
    paintItem(el, node.p);
    if ((node.on || []).includes("click")) {
      el.classList.add("clickable");
      el.setAttribute("role", "button");
      el.tabIndex = 0;
    }
    el.addEventListener("click", (ev) => {
      const inner = ev.target.closest("button, a, input, select, textarea");
      if (isClickable(el) && !(inner && el.contains(inner))) UI.emit(el._node.id, "click");
    });
    el.addEventListener("keydown", (ev) => {
      if (ev.target !== el || !isClickable(el) || (ev.key !== "Enter" && ev.key !== " ")) return;
      ev.preventDefault();
      UI.emit(el._node.id, "click");
    });
    return el;
  },
  update(el, prop, _value, node) {
    if (!["variant", "size", "inset", "actions_on_hover"].includes(prop)) return false;
    const clickable = el.classList.contains("clickable");
    paintItem(el, node.p);
    el.classList.toggle("clickable", clickable);
    return true;
  },
});

for (const [kind, cls, role] of [
  ["item-group", "ui-item-group", "list"],
  ["item-content", "ui-item-content", null],
  ["item-actions", "ui-item-actions", null],
]) {
  UI.kind(kind, {
    create() {
      const el = UI.h("div", cls);
      if (role) el.setAttribute("role", role);
      return el;
    },
  });
}

UI.kind("item-media", {
  create: (node) => UI.h("div", `ui-item-media ${node.p.variant || "default"}`),
  update(el, prop, value) {
    if (prop !== "variant") return false;
    el.className = `ui-item-media ${value || "default"}`;
    return true;
  },
});

for (const [kind, cls] of [
  ["item-title", "ui-item-title"],
  ["item-description", "ui-item-description"],
]) {
  UI.kind(kind, {
    leaf: true,
    create(node) {
      const el = UI.h("div", cls);
      UI.rich(el, node.p.text, node.p.text_html);
      if (kind === "item-description") UI.cutTip(el); // the title does not truncate
      return el;
    },
    update(el, prop, _value, node) {
      if (prop !== "text" && prop !== "text_html") return false;
      UI.rich(el, node.p.text, node.p.text_html);
      if (kind === "item-description") UI.cutTip(el);
      return true;
    },
  });
}

// ---------------------------------------------------------------- Resizable

const RESIZE_STEP = 2; // % per arrow key; Shift moves more
const RESIZE_STEP_BIG = 10;

const isHandle = (c) => c.classList.contains("ui-resizable-handle");
const panelsOf = (el) => [...el.children].filter((c) => !isHandle(c));
const minimumOf = (p, i) => (Array.isArray(p.minimum) ? p.minimum[i] : p.minimum) ?? 0;

/** Sizes in %: those of `sizes` match the panels; otherwise, equal. */
function resetSizes(el) {
  const count = panelsOf(el).length;
  const given = el._node.p.sizes;
  el._sizes = given?.length === count ? [...given] : Array(count).fill(100 / count);
}

function paintResizable(el) {
  const p = el._node.p;
  const vertical = p.orientation === "vertical";
  el.classList.toggle("vertical", vertical);
  const stacked = el.classList.contains("stacked");
  panelsOf(el).forEach((panel, i) => {
    panel.style.flex = stacked ? "" : `${el._sizes[i]} 1 0%`;
  });
  for (const h of el._handles) {
    const i = h._i;
    const pair = el._sizes[i] + el._sizes[i + 1];
    h.setAttribute("aria-orientation", vertical ? "horizontal" : "vertical");
    h.setAttribute("aria-valuenow", String(Math.round(el._sizes[i])));
    h.setAttribute("aria-valuemin", String(Math.round(minimumOf(p, i))));
    h.setAttribute("aria-valuemax", String(Math.round(pair - minimumOf(p, i + 1))));
  }
}

/** Moves divider `i` (between panels i and i+1), from the `base` sizes, by `delta` %. */
function moveHandle(el, i, base, delta) {
  const p = el._node.p;
  const pair = base[i] + base[i + 1];
  const next = Math.min(pair - minimumOf(p, i + 1), Math.max(minimumOf(p, i), base[i] + delta));
  el._sizes = [...base];
  el._sizes[i] = next;
  el._sizes[i + 1] = pair - next;
  paintResizable(el);
}

const emitSizes = (el) =>
  UI.emit(
    el._node.id,
    "change",
    el._sizes.map((n) => Math.round(n * 100) / 100),
  );

/** Space in px that the panels share (the total minus the dividers). */
function flexSpace(el) {
  const key = el._node.p.orientation === "vertical" ? "height" : "width";
  return el.getBoundingClientRect()[key] - el._handles.reduce((sum, h) => sum + h.getBoundingClientRect()[key], 0);
}

function handleKeys(el, h, ev) {
  const vertical = el._node.p.orientation === "vertical";
  const step = ev.shiftKey ? RESIZE_STEP_BIG : RESIZE_STEP;
  const delta = {
    [vertical ? "ArrowUp" : "ArrowLeft"]: -step,
    [vertical ? "ArrowDown" : "ArrowRight"]: step,
    Home: -100,
    End: 100,
  }[ev.key];
  if (delta === undefined) return;
  ev.preventDefault();
  moveHandle(el, h._i, el._sizes, delta);
  emitSizes(el);
}

function makeHandle(el) {
  const h = UI.h("div", "ui-resizable-handle");
  h.setAttribute("role", "separator");
  h.tabIndex = 0;
  h.setAttribute("aria-label", UI.t("groups.resize"));
  if (el._node.p.grip) {
    const grip = UI.h("span", "ui-resizable-grip");
    grip.append(UI.icon(el._node.p.grip, 10));
    h.append(grip);
  }
  const pos = (ev) => (el._node.p.orientation === "vertical" ? ev.clientY : ev.clientX);
  const end = () => {
    h._drag = null;
    el.classList.remove("dragging");
  };
  h.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    ev.preventDefault();
    h.setPointerCapture(ev.pointerId);
    h._drag = { id: ev.pointerId, from: pos(ev), sizes: [...el._sizes] };
    el.classList.add("dragging");
  });
  h.addEventListener("pointermove", (ev) => {
    if (h._drag?.id !== ev.pointerId || !flexSpace(el)) return;
    moveHandle(el, h._i, h._drag.sizes, ((pos(ev) - h._drag.from) / flexSpace(el)) * 100);
  });
  h.addEventListener("pointerup", (ev) => {
    if (h._drag?.id !== ev.pointerId) return;
    end();
    emitSizes(el);
  });
  h.addEventListener("pointercancel", () => {
    end();
    resetSizes(el);
    paintResizable(el);
  });
  h.addEventListener("keydown", (ev) => handleKeys(el, h, ev));
  return h;
}

/** Width in px of a CSS length (rem, em, vw...): measures a probe element. */
function cssPx(value) {
  const probe = UI.h("div");
  probe.style.cssText = `position:fixed;visibility:hidden;width:${value}`;
  document.body.append(probe);
  const px = probe.getBoundingClientRect().width;
  probe.remove();
  return px;
}

/** `stack_below`: narrower than this, the panels stack and the divider goes away (horizontal only). */
function paintStack(el) {
  const p = el._node.p;
  const below = p.stack_below && p.orientation !== "vertical" ? cssPx(p.stack_below) : 0;
  const stacked = el.getBoundingClientRect().width < below;
  if (stacked === el.classList.contains("stacked")) return;
  el.classList.toggle("stacked", stacked);
  paintResizable(el);
}

/** Ensures panel, divider, panel, divider... Idempotent: only touches the DOM if the order is wrong. */
function syncResizable(el) {
  const panels = panelsOf(el);
  el._handles ??= [];
  while (el._handles.length < panels.length - 1) el._handles.push(makeHandle(el));
  el._handles.length = Math.max(0, panels.length - 1);
  el._handles.forEach((h, i) => {
    h._i = i;
  });
  const want = panels.flatMap((panel, i) => (i ? [el._handles[i - 1], panel] : [panel]));
  if (want.length !== el.children.length || want.some((c, i) => c !== el.children[i])) el.replaceChildren(...want);
  if (el._sizes?.length !== panels.length) resetSizes(el);
  paintResizable(el);
}

UI.kind("resizable", {
  create(node) {
    const el = UI.h("div", "ui-resizable");
    el._node = node; // the core only sets _node after create; the dividers need it before
    el._handles = [];
    el._sizes = [];
    new MutationObserver(() => syncResizable(el)).observe(el, { childList: true });
    if (node.p.stack_below) new ResizeObserver(() => paintStack(el)).observe(el);
    return el;
  },
  mounted: syncResizable,
  update(el, prop) {
    if (!["sizes", "minimum", "orientation"].includes(prop)) return false;
    if (prop === "sizes") resetSizes(el);
    paintResizable(el);
    if (prop === "orientation") paintStack(el);
    return true;
  },
});

// ---------------------------------------------------------------- SidePanel

const SIDE_STEP = 8; // px per arrow key; Shift moves more
const SIDE_STEP_BIG = 32;

/** Sets the width (clamped between minimum and maximum); `commit` tells Python. */
function sideSet(el, width, commit) {
  const p = el._node.p;
  const w = Math.round(Math.min(p.maximum, Math.max(p.minimum, width)));
  el._width = w;
  el.style.width = `${w}px`;
  const h = el._handle;
  h.setAttribute("aria-valuemin", String(p.minimum));
  h.setAttribute("aria-valuemax", String(p.maximum));
  h.setAttribute("aria-valuenow", String(w));
  if (commit) UI.emit(el._node.id, "change", w);
}

function sideKeys(el, ev) {
  const p = el._node.p;
  const grow = p.side === "left" ? "ArrowRight" : "ArrowLeft";
  const step = ev.shiftKey ? SIDE_STEP_BIG : SIDE_STEP;
  const width = {
    [grow]: el._width + step,
    [grow === "ArrowRight" ? "ArrowLeft" : "ArrowRight"]: el._width - step,
    Home: p.minimum,
    End: p.maximum,
  }[ev.key];
  if (width === undefined) return;
  ev.preventDefault();
  sideSet(el, width, true);
}

UI.kind("sidepanel", {
  create(node) {
    const el = UI.h("aside", `ui-sidepanel ${node.p.side}`);
    const body = UI.h("div", "ui-sidepanel-body");
    const h = UI.h("div", "ui-sidepanel-handle");
    h.setAttribute("role", "separator");
    h.setAttribute("aria-orientation", "vertical");
    h.setAttribute("aria-label", UI.t("groups.resize_side"));
    h.tabIndex = 0;
    el.append(body, h);
    el._slot = body;
    el._handle = h;
    const sign = () => (el._node.p.side === "left" ? 1 : -1);
    const end = () => {
      el._drag = null;
      el.classList.remove("dragging");
    };
    h.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      h.setPointerCapture(ev.pointerId);
      el._drag = { id: ev.pointerId, from: ev.clientX, width: el._width };
      el.classList.add("dragging");
    });
    h.addEventListener("pointermove", (ev) => {
      if (el._drag?.id === ev.pointerId) sideSet(el, el._drag.width + (ev.clientX - el._drag.from) * sign(), false);
    });
    h.addEventListener("pointerup", (ev) => {
      if (el._drag?.id !== ev.pointerId) return;
      const moved = el._width !== el._drag.width;
      end();
      if (moved) UI.emit(el._node.id, "change", el._width);
    });
    h.addEventListener("pointercancel", () => {
      sideSet(el, el._drag?.width ?? el._width, false);
      end();
    });
    h.addEventListener("keydown", (ev) => sideKeys(el, ev));
    el._node = node; // the core only sets _node after create; the width needs it
    sideSet(el, node.p.size, false);
    return el;
  },
  update(el, prop, value) {
    if (prop === "side") el.className = `ui-sidepanel ${value}${el._drag ? " dragging" : ""}`;
    else if (prop === "size") {
      if (!el._drag) sideSet(el, value, false);
    } else if (prop === "minimum" || prop === "maximum") sideSet(el, el._width, false);
    else return false;
    return true;
  },
});
