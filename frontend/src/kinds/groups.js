// Grupos: ButtonGroup, InputGroup, Item e Resizable.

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
    // complementos: "start" antes do campo, "end" depois
    const place = (child) => (child.dataset.align === "end" ? box.append(child) : box.insertBefore(child, input));
    wrap._slot = {
      get children() {
        return [...box.children].filter((c) => c !== input);
      },
      append: place,
      insertBefore: place,
    };
    // clicar no texto ou ícone do complemento leva o foco ao campo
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
  el.className = `ui-item ${p.variant || "default"} ${p.size || "default"}`;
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
    if (prop !== "variant" && prop !== "size") return false;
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
      return el;
    },
    update(el, prop, _value, node) {
      if (prop !== "text" && prop !== "text_html") return false;
      UI.rich(el, node.p.text, node.p.text_html);
      return true;
    },
  });
}

// ---------------------------------------------------------------- Resizable

const RESIZE_STEP = 2; // % por tecla de seta; Shift anda mais
const RESIZE_STEP_BIG = 10;

const isHandle = (c) => c.classList.contains("ui-resizable-handle");
const panelsOf = (el) => [...el.children].filter((c) => !isHandle(c));
const minimumOf = (p, i) => (Array.isArray(p.minimum) ? p.minimum[i] : p.minimum) ?? 0;

/** Tamanhos em %: os de `sizes` se casam com os painéis; senão, iguais. */
function resetSizes(el) {
  const count = panelsOf(el).length;
  const given = el._node.p.sizes;
  el._sizes = given?.length === count ? [...given] : Array(count).fill(100 / count);
}

function paintResizable(el) {
  const p = el._node.p;
  const vertical = p.orientation === "vertical";
  el.classList.toggle("vertical", vertical);
  panelsOf(el).forEach((panel, i) => {
    panel.style.flex = `${el._sizes[i]} 1 0%`;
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

/** Move o divisor `i` (entre os painéis i e i+1), a partir dos tamanhos `base`, em `delta` %. */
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

/** Espaço em px que os painéis dividem (o total menos os divisores). */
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
  h.setAttribute("aria-label", "Redimensionar painéis");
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

/** Garante painel, divisor, painel, divisor... Idempotente: só mexe no DOM se a ordem estiver errada. */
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
    el._node = node; // o núcleo só define _node depois do create; os divisores precisam dele antes
    el._handles = [];
    el._sizes = [];
    new MutationObserver(() => syncResizable(el)).observe(el, { childList: true });
    return el;
  },
  mounted: syncResizable,
  update(el, prop) {
    if (!["sizes", "minimum", "orientation"].includes(prop)) return false;
    if (prop === "sizes") resetSizes(el);
    paintResizable(el);
    return true;
  },
});
