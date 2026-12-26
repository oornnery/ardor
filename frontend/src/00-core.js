// Renderer core: receives the tree and patches from Python and applies them to the DOM.
// Keeps no app state: Python decides what changed. Components register with UI.kind().

const UI = {
  kinds: Object.create(null),
  els: new Map(), // id -> element: patches arrive by id, no DOM lookup
  transport: null,
  keys: new Set(),
  theme: "system",
  vendor: {},
};
window.UI = UI;

const SPACING_REM = 0.25; // Tailwind scale: gap=4 → 1rem

/**
 * Registers a kind: { create(node, ui) -> el, update?(el, prop, value, node) -> true, leaf?, leave? (exits animated),
 * removed?(el) (runs before the node leaves the DOM: drops document listeners and sends what is pending),
 * receive?(el, name, data) (what Python's `send(key, name, data)` delivers to the component with that key) }
 */
UI.kind = (name, spec) => {
  UI.kinds[name] = spec;
};

/** Is there a handler for the event? What nobody listens to does not cross the bridge. */
const hasHandler = (id, name) => {
  const el = UI.els.get(id);
  return !el || (el._node.on || []).includes(name);
};

/** What typing holds back for a moment: functions that send it now. Each returns a promise while it is on its way. */
UI.held = new Set();

/** Runs `send` once the text the user already typed has left: the handler of a click or a shortcut must see it. */
UI.after = (send) => {
  const going = [...UI.held].map((flush) => flush()).filter(Boolean);
  return going.length ? Promise.all(going).then(send) : send();
};

/** Sends an event to Python, if the node has a handler for it, after what typing holds back.
 *  Returns what the transport returns: a promise that settles when the event arrived. */
UI.emit = (id, name, data = null) =>
  hasHandler(id, name) ? UI.after(() => UI.transport.event(id, name, data)) : undefined;

/** `UI.emit` for what is itself held back: it goes now. */
UI.emitNow = (id, name, data = null) => (hasHandler(id, name) ? UI.transport.event(id, name, data) : undefined);

const SCROLL_THROTTLE_MS = 100; // `on_scroll`: the interval between events while scrolling
const SCROLL_EDGE_PX = 8; // how far from the edge still counts as "at the start" / "at the end"

/** `on_scroll`: sends {top, at_top, at_bottom} at most every SCROLL_THROTTLE_MS, and right away when the area
 *  reaches an edge or leaves it. */
UI.watchScroll = (el, id) => {
  let last = null;
  let timer = 0;
  const read = () => ({
    top: Math.max(0, Math.round(el.scrollTop)),
    at_top: el.scrollTop <= SCROLL_EDGE_PX,
    at_bottom: el.scrollHeight - el.scrollTop - el.clientHeight <= SCROLL_EDGE_PX,
  });
  const send = () => {
    timer = 0;
    last = read();
    UI.emit(id, "scroll", last);
  };
  el.addEventListener(
    "scroll",
    () => {
      const now = read();
      if (last && (last.at_top !== now.at_top || last.at_bottom !== now.at_bottom)) {
        clearTimeout(timer);
        send();
      } else if (!timer) timer = setTimeout(send, SCROLL_THROTTLE_MS);
    },
    { passive: true },
  );
};

/** Text with inline markup: `html` comes only from Python's `inline` (already escaped); without it, plain text. */
UI.rich = (el, text, html) => {
  el.classList.toggle("ui-rich", html != null);
  if (html != null) el.innerHTML = html;
  else el.textContent = text ?? "";
};

/** Cut-off text (ellipsis or line clamp) shows all of it as `title`; the title leaves when it fits. An explicit
 * `tooltip` wins. Call it again after the text changes; the observer covers resizes. */
UI.cutTip = (el) => {
  const paint = () => {
    if (el._node?.p.tooltip) return;
    if (el.scrollWidth > el.clientWidth || el.scrollHeight > el.clientHeight) el.title = el.textContent;
    else el.removeAttribute("title");
  };
  if (!el._cut) (el._cut = new ResizeObserver(paint)).observe(el);
  paint();
};

/** Converts a size: number (or digit-only text, "18") = Tailwind scale; other text = CSS as given. */
UI.size = (v) => (typeof v === "number" || /^\d+(\.\d+)?$/.test(v) ? `${Number(v) * SPACING_REM}rem` : v);

UI.h = (tag, cls, text) => {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text != null) el.textContent = text;
  return el;
};

const KEY_NAMES = { ctrl: "Ctrl", alt: "Alt", shift: "Shift", meta: "⌘", up: "↑", down: "↓", left: "←", right: "→" };

/** Shortcut as separate keys with "+" between them: "ctrl+k" → [Ctrl] + [K]. A single key becomes one chip. */
UI.kbd = (keys) => {
  const names = String(keys)
    .split(/\+(?=.)/)
    .map((key) => KEY_NAMES[key.toLowerCase()] || key.charAt(0).toUpperCase() + key.slice(1));
  const chips = names.map((name) => UI.h("kbd", "ui-kbd", name));
  if (chips.length === 1) return chips[0];
  const box = UI.h("span", "ui-kbd-group");
  box.setAttribute("role", "img");
  box.setAttribute("aria-label", names.join("+"));
  chips.forEach((chip, i) => {
    if (i) {
      const plus = UI.h("span", "ui-kbd-plus", "+");
      plus.setAttribute("aria-hidden", "true");
      box.append(plus);
    }
    box.append(chip);
  });
  return box;
};

// Third-party libs of the extras (ardor[mermaid], ardor[map]), loaded only when a component asks.
// `UI.vendor[name]` is the lib folder URL; the transport knows it (mount message).
const VENDOR = {
  mermaid: ["mermaid.min.js"],
  leaflet: ["leaflet.css", "leaflet.js"],
  xterm: ["xterm.css", "xterm.js", "addon-fit.js"],
  codemirror: ["codemirror.js"],
  pdfjs: [], // ES modules: the PdfView imports them itself (`import()`), so there is no script to inject
};
const vendorLoads = new Map();

/** Injects a lib's `vendor/` files once; returns the Promise (the same on later calls). */
UI.load = (name) => {
  if (!vendorLoads.has(name)) {
    const load = (file) =>
      new Promise((resolve, reject) => {
        const css = file.endsWith(".css");
        const el = document.createElement(css ? "link" : "script");
        if (css) el.rel = "stylesheet";
        el[css ? "href" : "src"] = `${UI.vendor[name]}/${file}`;
        el.onload = resolve;
        el.onerror = () => reject(new Error(`ardor: ${file} failed to load`));
        document.head.append(el);
      });
    const all = UI.vendor[name]
      ? Promise.all(VENDOR[name].map(load))
      : Promise.reject(new Error(`ardor: ${name} not installed`));
    all.catch(() => vendorLoads.delete(name)); // retry next time
    vendorLoads.set(name, all);
  }
  return vendorLoads.get(name);
};

/** Lucide icon: Python sends the SVG's inner content (the lib's own data, not the user's). */
UI.icon = (inner, size = 16) => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [k, v] of Object.entries({
    viewBox: "0 0 24 24",
    width: size,
    height: size,
    fill: "none",
    stroke: "currentColor",
    "stroke-width": 2,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    "aria-hidden": "true",
  }))
    svg.setAttribute(k, v);
  svg.classList.add("ui-icon");
  svg.innerHTML = inner;
  return svg;
};

/** Lucide icons the renderer itself uses (arrows, close, check). */
UI.ICONS = {
  check: '<path d="M20 6 9 17l-5-5"/>',
  copy: '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 18 6-6-6-6"/>',
  left: '<path d="m15 18-6-6 6-6"/>',
  up: '<path d="m18 15-6-6-6 6"/>',
  updown: '<path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/>',
  arrowUp: '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
  arrowDown: '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  success: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  warning:
    '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  destructive: '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
  star: '<path d="M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z"/>',
};

/** Button or span with a UI.ICONS icon inside. */
UI.glyph = (tag, cls, name, size = 16) => {
  const el = UI.h(tag, cls);
  el.append(UI.icon(UI.ICONS[name], size));
  return el;
};

/** Field label; `p.info` adds an ⓘ with the hint in a bubble (hover or focus). */
UI.label = (p, tag = "span") => {
  const label = UI.h(tag, "ui-label", p.label);
  if (!p.info) return label;
  const tip = UI.h("span", "ui-tooltip-wrap ui-label-info");
  const btn = UI.glyph("button", "ui-label-info-btn", "info", 13);
  btn.type = "button";
  btn.setAttribute("aria-label", p.info);
  const bubble = UI.h("span", "ui-tooltip-bubble", p.info);
  bubble.setAttribute("role", "tooltip");
  bubble.setAttribute("aria-hidden", "true");
  tip.append(btn, bubble);
  label.append(tip);
  return label;
};

// ---------------------------------------------------------------- props common to every component

const ALIGN = { start: "flex-start", end: "flex-end", center: "center", stretch: "stretch", baseline: "baseline" };
const JUSTIFY = { ...ALIGN, between: "space-between", around: "space-around", evenly: "space-evenly" };

const common = {
  gap: (el, v) => el.style.setProperty("--gap", v == null ? "" : UI.size(v)),
  pad: (el, v) => {
    el.style.padding = v == null ? "" : UI.size(v);
  },
  grow: (el, v) => el.classList.toggle("ui-grow", !!v),
  width: (el, v) => {
    el.style.width = v == null ? "" : UI.size(v);
  },
  height: (el, v) => {
    el.style.height = v == null ? "" : UI.size(v);
  },
  align: (el, v) => {
    el.style.alignItems = v == null ? "" : ALIGN[v] || v;
  },
  justify: (el, v) => {
    el.style.justifyContent = v == null ? "" : JUSTIFY[v] || v;
  },
  hidden: (el, v) => {
    el.hidden = !!v;
  },
  tooltip: (el, v) => {
    if (v == null) el.removeAttribute("title");
    else el.title = v;
  },
  cls: (el, v) => {
    for (const c of el._extra || []) el.classList.remove(c);
    el._extra = v ? String(v).split(/\s+/).filter(Boolean) : [];
    for (const c of el._extra) el.classList.add(c);
  },
  css: (el, v) => {
    for (const k of el._css || []) el.style.removeProperty(k);
    el._css = [];
    for (const [k, val] of Object.entries(v || {})) {
      const name = k.replace(/_/g, "-");
      el.style.setProperty(name, typeof val === "number" ? `${val}px` : val);
      el._css.push(name);
    }
  },
};

function applyCommon(el, name, value, node) {
  const fn = common[name];
  if (!fn) return false;
  fn(el, value, node);
  return true;
}

// ---------------------------------------------------------------- mount

UI.slot = (el) => el._slot || el;

UI.build = (node) => {
  const spec = UI.kinds[node.t] || UI.kinds.box;
  const el = spec.create(node, UI);
  el.dataset.id = node.id;
  if (node.k != null) el.dataset.key = node.k;
  el._node = node;
  el._spec = spec;
  UI.els.set(node.id, el);
  for (const [name, value] of Object.entries(node.p || {})) applyCommon(el, name, value, node);
  if (!spec.leaf) for (const child of node.c || []) UI.slot(el).append(UI.build(child));
  spec.mounted?.(el, node);
  return el;
};

/** Removes the element and its descendants from the map; only those the map still points to (a node reinserted with the same id stays). */
function forget(el) {
  for (const e of [el, ...el.querySelectorAll("[data-id]")]) {
    e._spec?.removed?.(e); // still in the DOM and in the map: may send the last event
    const id = Number(e.dataset.id);
    if (UI.els.get(id) === e) UI.els.delete(id);
  }
}

// ---------------------------------------------------------------- animated exit

const EXIT_TIMEOUT_MS = 500; // safety net: an animation that never ends does not hold the node forever

/**
 * Animated exit, the single mechanism: sets `data-state="closed"` (the exit CSS hooks into it) and calls `done` when
 * the node's animations finish. Without animation (turned off, or the CSS has no exit) `done` runs right away.
 * Infinite animation (spinner) does not count: it would never finish.
 */
UI.exit = (el, done) => {
  el.dataset.state = "closed";
  const running = el
    .getAnimations({ subtree: true })
    .filter((a) => a.effect.getComputedTiming().iterations !== Infinity);
  if (!running.length) return done();
  const timeout = new Promise((resolve) => setTimeout(resolve, EXIT_TIMEOUT_MS));
  Promise.race([Promise.allSettled(running.map((a) => a.finished)), timeout]).then(done);
};

/** Shows or hides (`hidden`) an element with enter and exit; the CSS animates `data-state="open"` and `"closed"`. */
UI.setOpen = (el, open) => {
  el.dataset.state = open ? "open" : "closed";
  if (open) el.hidden = false;
  else
    UI.exit(el, () => {
      if (el.dataset.state === "closed") el.hidden = true; // reopened during the exit: stays
    });
};

/** Replays the element's enter animation (the same CSS, without creating another node). */
UI.replay = (el) => {
  el.style.animation = "none";
  void el.offsetWidth; // forces a style recalc: without it the browser merges the two changes
  el.style.animation = "";
};

/** Rebuilds an element with the new props, carrying over the children that already exist. */
function rebuild(el) {
  const node = el._node;
  const kids = [...UI.slot(el).children].filter((c) => c.dataset?.id);
  el._spec.removed?.(el); // only it: the children go to the new one
  const fresh = UI.build({ ...node, c: [] });
  for (const kid of kids) UI.slot(fresh).append(kid);
  el.replaceWith(fresh);
  UI.els.set(node.id, fresh);
}

// ---------------------------------------------------------------- patches

/** In dev mode, a patch for a node that does not exist warns (a bug was once hidden by that silence). */
function missing(op, id) {
  if (UI.dev) console.warn(`ardor: patch ${op} for node ${id}, which does not exist`);
}

const sendWarned = new Set(); // keys already warned about (in dev), so a stream to a hidden component warns once

/** Runs `show` when the focus leaves the control (the window losing it does not count); only the last one runs. */
function holdBack(control, show) {
  if (control._back === undefined)
    control.addEventListener("blur", () => {
      const back = control._back;
      if (!back || document.activeElement === control) return;
      control._back = null;
      back();
    });
  control._back = show;
}

const ops = {
  set(id, prop, value) {
    const el = UI.els.get(id);
    if (!el) return missing("set", id);
    const node = el._node;
    if (prop === "$on") {
      node.on = value;
      return;
    }
    if (el._control?._back && prop === "value") el._control._back = null; // a newer value takes its place
    if (value == null) delete node.p[prop];
    else node.p[prop] = value;
    if (el._spec.update?.(el, prop, value, node) === true) return;
    if (applyCommon(el, prop, value, node)) return;
    rebuild(el); // the component cannot update this prop: rebuild the element, keeping the children
  },
  /** Python's answer to an edit: what it holds, shown even if it equals what the field last got (a clamp, a refusal).
   *  `late`: a field being typed in shows it when the person leaves, or "80" could never be erased to type "443". */
  echo(id, prop, value, late) {
    const control = UI.els.get(id)?._control;
    if (late && control === document.activeElement) return holdBack(control, () => ops.echo(id, prop, value));
    if (control) control._sent = undefined;
    control?._typing?.forget();
    ops.set(id, prop, value);
  },
  insert(parentId, index, node) {
    const parent = UI.els.get(parentId);
    if (!parent) return missing("insert", parentId);
    const slot = UI.slot(parent);
    const kids = [...slot.children].filter((c) => c.dataset?.id);
    slot.insertBefore(UI.build(node), kids[index] || null);
  },
  remove(id) {
    const el = UI.els.get(id);
    if (!el) return missing("remove", id);
    forget(el);
    if (!el._spec.leave) return el.remove();
    // exits animated: stops being a node (no data-id or key, nobody finds or counts it in the index) and vanishes at the end
    el.removeAttribute("data-id");
    el.removeAttribute("data-key");
    if (el instanceof HTMLDialogElement && el.open) {
      el._syncing = true; // open <dialog>: closes without telling Python (it was Python that asked to remove it)
      el.close();
    }
    UI.exit(el, () => el.remove());
  },
  replace(id, node) {
    const el = UI.els.get(id);
    if (!el) return missing("replace", id);
    forget(el);
    el.replaceWith(UI.build(node));
  },
  order(parentId, ids) {
    const parent = UI.els.get(parentId);
    if (!parent) return;
    const slot = UI.slot(parent);
    for (const id of ids) {
      const el = UI.els.get(id);
      if (el) slot.append(el); // append moves the element to the end, in the new order
    }
  },
  theme: (mode) => UI.setTheme(mode),
  keys: (keys) => {
    UI.keys = new Set(keys);
  },
  title: (text) => {
    document.title = text;
  },
  toast: (props) => UI.toast(props),
  dialog: (props) => UI.dialog(props),
  notify: (props) => UI.notify(props),
  dismiss_notification: (key) => UI.notifyDismiss(key),
  png: (job) => UI.svgExport(job),
  open_url: (url) => {
    if (/^https?:\/\//i.test(url)) window.open(url, "_blank", "noopener");
  },
  download: (url) => {
    // `download` keeps an error answer from taking the tab away from the app
    if (url.startsWith("/download/")) Object.assign(document.createElement("a"), { href: url, download: "" }).click();
  },
  copy: (text) => navigator.clipboard?.writeText(text),
  focus(key) {
    const el = byKey(key);
    const target = el?.matches("input,textarea,select,button")
      ? el
      : el?.querySelector("input,textarea,select,button,[tabindex]");
    (target || el)?.focus();
  },
  scroll: (key) => byKey(key)?.scrollIntoView({ behavior: "smooth", block: "nearest" }),
  /** Python's `send`: the component with this key, whose kind has `receive`, gets (name, data). No tree involved. */
  send({ key, name, data }) {
    const keyed = document.querySelectorAll(`[data-key="${CSS.escape(String(key))}"]`);
    const el = [...keyed].find((e) => e._spec?.receive);
    if (el) return el._spec.receive(el, name, data);
    if (UI.dev && !sendWarned.has(key)) {
      sendWarned.add(key);
      console.warn(`ardor: send(${JSON.stringify(key)}): no component with that key and a receive()`);
    }
  },
};

function byKey(key) {
  return document.querySelector(`[data-key="${CSS.escape(String(key))}"]`);
}

// ---------------------------------------------------------------- messages from Python

UI.receive = (msg) => {
  if (msg.op === "mount") return mount(msg);
  if (msg.op === "patch") {
    for (const [op, ...args] of msg.patches) {
      try {
        ops[op]?.(...args);
      } catch (err) {
        console.error("ardor: patch failed", op, args, err);
      }
    }
  }
};

// --dev: page errors also reach the Python terminal (uncaught, rejected promises, console.error)
let reporting = false;
function reportErrors() {
  if (reporting) return;
  reporting = true;
  const send = (text) => UI.transport.event(0, "js_error", String(text).slice(0, 4000));
  const full = (err) => err?.stack || err?.message || String(err);
  // a resize that causes another one waits for the next frame: the browser reports it, nothing failed
  const looped = (ev) => String(ev.message).startsWith("ResizeObserver loop");
  window.addEventListener(
    "error",
    (ev) => looped(ev) || send(`${full(ev.error || ev.message)}\n  at ${ev.filename}:${ev.lineno}`),
  );
  window.addEventListener("unhandledrejection", (ev) => send(`unhandled rejection: ${full(ev.reason)}`));
  const error = console.error;
  console.error = (...args) => {
    error.apply(console, args);
    send(args.map((a) => (a instanceof Error ? full(a) : typeof a === "string" ? a : JSON.stringify(a))).join(" "));
  };
}

function mount(msg) {
  document.title = msg.title || document.title;
  setStyle("ardor-tokens", msg.tokens);
  setStyle("ardor-user", `@layer user{${(msg.css || []).join("\n")}}`);
  UI.keys = new Set(msg.keys || []);
  UI.dev = !!msg.dev;
  if (UI.dev) reportErrors();
  UI.vendor = msg.vendor || {};
  UI.l10n(msg.l10n);
  document.documentElement.lang = UI.locale.language;
  UI.setTheme(msg.theme);
  document.documentElement.classList.toggle("compact", msg.density === "compact");
  UI.toastPosition = msg.toast_position || "bottom-right";
  document.getElementById("ui-toasts")?.setAttribute("data-position", UI.toastPosition);
  // the user's JS runs before mounting: the kinds it registers (UI.kind) already apply on the 1st mount
  for (const code of msg.js || []) {
    if (UI._loaded?.has(code)) continue;
    const script = document.createElement("script");
    script.textContent = code;
    document.head.append(script);
    UI._loaded = (UI._loaded || new Set()).add(code);
  }
  for (const el of UI.els.values()) el._spec?.removed?.(el);
  UI.els.clear();
  document.getElementById("root").replaceChildren(UI.build(msg.tree));
}

function setStyle(id, css) {
  let el = document.getElementById(id);
  if (!el) {
    el = document.createElement("style");
    el.id = id;
    document.head.append(el);
  }
  el.textContent = css || "";
}

// ---------------------------------------------------------------- theme

const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
UI.setTheme = (mode) => {
  UI.theme = mode || "system";
  const dark = UI.theme === "dark" || (UI.theme === "system" && darkQuery.matches);
  document.documentElement.classList.toggle("dark", dark);
  document.documentElement.style.colorScheme = dark ? "dark" : "light";
};
darkQuery.addEventListener("change", () => UI.theme === "system" && UI.setTheme("system"));

// ---------------------------------------------------------------- app shortcuts

// An outside link never navigates inside the app window: the target page would receive the bridge to Python.
// Opens in another window, which pywebview hands to the system browser.
document.addEventListener(
  "click",
  (ev) => {
    const a = ev.target.closest?.("a[href]");
    if (!a || a.target === "_blank" || a.protocol === "javascript:" || a.origin === location.origin) return;
    ev.preventDefault();
    window.open(a.href, "_blank", "noopener");
  },
  true,
);
document.addEventListener("submit", (ev) => ev.target.getAttribute("action") && ev.preventDefault(), true); // same: <form action>

// side mouse buttons: 3 goes back, 4 forward in page history
document.addEventListener("mouseup", (ev) => {
  if (ev.button !== 3 && ev.button !== 4) return;
  ev.preventDefault();
  UI.after(() => UI.transport.event("app", "nav", ev.button === 3 ? -1 : 1));
});

const MODS = ["ctrl", "alt", "shift", "meta"];

/** The shortcut text of a key event ("ctrl+shift+k", as Python's `App(keys=)` writes it); `null` for a bare modifier. */
UI.combo = (ev) => {
  const key = { " ": "space", Control: "ctrl" }[ev.key] || ev.key.toLowerCase();
  return MODS.includes(key) ? null : [...MODS.filter((m) => ev[`${m}Key`]), key].join("+");
};

/** An app shortcut (`App(keys=)`, `set_keys`) on this combination wins over an editor's own binding of it. */
UI.appKey = (ev) => UI.keys.has(UI.combo(ev));

document.addEventListener("keydown", (ev) => {
  if (!UI.keys.size || ev.repeat) return;
  const combo = UI.combo(ev);
  if (!combo) return;
  // a key without Ctrl/Alt/Meta belongs to the focused field, dialog or popup (Esc closes the palette, does not clear the app selection)
  const plain = !ev.ctrlKey && !ev.altKey && !ev.metaKey;
  const local =
    ev.target instanceof Element &&
    ev.target.closest("input, textarea, select, [contenteditable], dialog[open], :popover-open");
  if (ev.defaultPrevented || (plain && local)) return;
  if (UI.keys.has(combo)) {
    ev.preventDefault();
    UI.after(() => UI.transport.event("app", "key", combo));
  }
});
