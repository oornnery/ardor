// Terminal on xterm.js (+ fit addon), loaded from libs/xterm only when one is on screen.
// What the app writes arrives through `send` (kind `receive`) and goes only to term.write: never into the DOM as HTML.

const TERM_FLUSH_MS = 16; // output waits this long to be written in one go
const TERM_CHUNK = 262144; // characters per term.write; the next goes when xterm says it is done
const TERM_PENDING_MAX = 1048576; // characters waiting for xterm; over this the oldest is dropped, with a marker
const TERM_DROPPED = "\r\n\x1b[2m[output dropped]\x1b[0m\r\n";
const TERM_INPUT_MAX = 16384; // same as `INPUT_MAX` in components/terminal.py
const TERM_RESIZE_MS = 80;
const TERM_COLS = [2, 1000]; // same limits as COLS_RANGE and ROWS_RANGE in Python
const TERM_ROWS = [1, 1000];
const TERM_FONT = 'ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace';
// Prompts and `ls` tools draw icons from the private use area, where the browser looks only in the fonts it is told.
// The first of these that is installed draws them; the text keeps the theme's font. Windows knows them by the short name.
const TERM_ICONS = [
  "Symbols Nerd Font Mono",
  ...["JetBrainsMono", "CaskaydiaCove", "FiraCode", "Hack", "MesloLGS"].flatMap((n) => [
    `${n} Nerd Font Mono`,
    `${n} NFM`,
  ]),
  "MesloLGS NF",
]
  .map((name) => `"${name}"`)
  .join(", ");
const terminals = new Map(); // key -> element, for the theme

// 16 ANSI colors: [dark, light, fixed fallback]. "--x" is a theme token; "#x" is a fixed color.
const TERM_ANSI = [
  ["--muted", "--foreground", "#3f3f46"], // black
  ["--destructive", "--destructive", "#ef4444"],
  ["--success", "--success", "#22c55e"],
  ["--warning", "--warning", "#eab308"],
  ["--info", "--info", "#3b82f6"],
  ["#c084fc", "#a21caf", "#c084fc"],
  ["#2dd4bf", "#0e7490", "#06b6d4"],
  ["--secondary-foreground", "#a1a1aa", "#e4e4e7"], // white
  ["--muted-foreground", "--muted-foreground", "#71717a"], // bright black
  ["#f87171", "#dc2626", "#f87171"],
  ["#4ade80", "#16a34a", "#4ade80"],
  ["#facc15", "#a16207", "#facc15"],
  ["#60a5fa", "#2563eb", "#60a5fa"],
  ["#e879f9", "#c026d3", "#e879f9"],
  ["#22d3ee", "#0891b2", "#22d3ee"],
  ["--foreground", "#d4d4d8", "#fafafa"], // bright white
];

/** The theme token as hex (xterm cannot read oklch), or `fallback` when the app has no such token. */
function termTone(name, fallback) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() ? themeHex(name) : fallback;
}

function termTheme() {
  const dark = document.documentElement.classList.contains("dark");
  const [bg, fg, ring] = [
    termTone("--background", "#09090b"),
    termTone("--foreground", "#fafafa"),
    termTone("--ring", "#71717a"),
  ];
  const ansi = TERM_ANSI.map(([d, l, fallback]) => {
    const v = dark ? d : l;
    return v.startsWith("--") ? termTone(v, fallback) : v;
  });
  const [black, red, green, yellow, blue, magenta, cyan, white, ...bright] = ansi;
  return {
    background: bg,
    foreground: fg,
    cursor: fg,
    cursorAccent: bg,
    selectionBackground: `${ring}80`,
    selectionInactiveBackground: `${ring}40`,
    black,
    red,
    green,
    yellow,
    blue,
    magenta,
    cyan,
    white,
    brightBlack: bright[0],
    brightRed: bright[1],
    brightGreen: bright[2],
    brightYellow: bright[3],
    brightBlue: bright[4],
    brightMagenta: bright[5],
    brightCyan: bright[6],
    brightWhite: bright[7],
  };
}

function termOptions(p) {
  const mono = getComputedStyle(document.documentElement).getPropertyValue("--font-mono").trim();
  return {
    fontSize: p.font_size ?? 13,
    fontFamily: `${mono || TERM_FONT}, ${TERM_ICONS}`,
    scrollback: p.scrollback ?? 5000,
    cursorBlink: p.cursor_blink ?? true,
    disableStdin: !!p.readonly,
    theme: termTheme(),
  };
}

// ---------------------------------------------------------------- output: queue, batch, backpressure

function termPush(el, data) {
  el._q.push(data);
  el._qSize += data.length;
  while (el._qSize > TERM_PENDING_MAX && el._q.length > 1) {
    el._qSize -= el._q.shift().length;
    el._dropped = true;
  }
  termSchedule(el);
}

function termSchedule(el) {
  if (!el._timer) el._timer = setTimeout(() => termFlush(el), TERM_FLUSH_MS);
}

function termFlush(el) {
  el._timer = 0;
  if (!el._x || el._busy || !el._q.length) return;
  let text = el._q.join("");
  el._q = [];
  el._qSize = 0;
  if (text.length > TERM_CHUNK) {
    el._q.push(text.slice(TERM_CHUNK));
    el._qSize = el._q[0].length;
    text = text.slice(0, TERM_CHUNK);
  }
  if (el._dropped) text = TERM_DROPPED + text;
  el._dropped = false;
  el._busy = true;
  el._x.term.write(text, () => {
    el._busy = false;
    if (el._q.length) termSchedule(el);
  });
}

/** What Python's `send` delivers: write, replay (reset, then write), clear or focus. */
function termReceive(el, act, data) {
  if (act === "focus") return el._x?.term.focus();
  if (act === "replay" || act === "clear") {
    el._q = [];
    el._qSize = 0;
    el._dropped = false;
    el._x?.term.reset();
  }
  if (data) termPush(el, data);
}

// ---------------------------------------------------------------- events to Python, in order

/** Sends events one at a time: two requests in flight could swap keys. Typing that waits is joined in one event. */
function termEmit(el, name, data) {
  const last = el._events[el._events.length - 1];
  if (name === "input" && last?.name === "input" && last !== el._inflight) last.data += data;
  else el._events.push({ name, data });
  if (!el._inflight) termPump(el);
}

function termPump(el) {
  const item = el._events[0];
  el._inflight = item;
  if (!item || el._dead) return;
  let data = item.data;
  if (item.name === "input" && data.length > TERM_INPUT_MAX) {
    const cut = TERM_INPUT_MAX - (data.charCodeAt(TERM_INPUT_MAX - 1) >> 10 === 0x36 ? 1 : 0); // not inside a surrogate pair
    item.data = data.slice(cut);
    data = data.slice(0, cut);
  } else el._events.shift();
  Promise.resolve(UI.emit(el._node.id, item.name, data))
    .catch(() => {})
    .then(() => termPump(el));
}

const termClamp = (n, [low, high]) => Math.min(Math.max(n, low), high);

/** Fits the terminal to its box (or to `rows`/`cols`) and tells Python when the size changed. */
function termFit(el) {
  const { term, fit } = el._x;
  if (!el.offsetWidth || !el.offsetHeight) return; // hidden: the observer calls again when it shows
  const dims = fit.proposeDimensions();
  if (!dims) return;
  const p = el._node.p;
  const cols = termClamp(p.cols || dims.cols, TERM_COLS);
  const rows = termClamp(p.rows || dims.rows, TERM_ROWS);
  if (cols !== term.cols || rows !== term.rows) term.resize(cols, rows);
  const size = `${term.cols}x${term.rows}`;
  if (el._size !== size) {
    el._size = size;
    termEmit(el, "resize", [term.cols, term.rows]);
  }
}

// ---------------------------------------------------------------- keyboard

/** Ctrl+Shift+<letter> (but C and V) and Cmd combos belong to the app, not to the shell. */
function termForApp(ev) {
  const key = ev.key.toLowerCase();
  return ev.metaKey || (ev.ctrlKey && ev.shiftKey && !ev.altKey && key !== "c" && key !== "v");
}

function termKeys(el, term) {
  term.attachCustomKeyEventHandler((ev) => {
    if (ev.type !== "keydown") return true;
    if (ev.key === "F6" && ev.ctrlKey) {
      // Tab belongs to the shell, so this is the keyboard's way out: forward, or back with Shift
      ev.preventDefault();
      termLeave(el, ev.shiftKey);
      return false;
    }
    if (termForApp(ev)) return false; // xterm sends nothing; the page's listeners still see it
    if (ev.ctrlKey && ev.shiftKey && !ev.altKey && ["c", "v"].includes(ev.key.toLowerCase())) {
      // copy goes through the clipboard path the other components use; paste is the browser's paste event
      if (ev.key.toLowerCase() === "c" && term.hasSelection()) {
        ev.preventDefault();
        navigator.clipboard?.writeText(term.getSelection());
      }
      return false;
    }
    return true;
  });
  // the shell needs Ctrl+K, Alt+arrows and the rest: they do not reach the app's shortcuts or the palette
  el.addEventListener("keydown", (ev) => {
    if (!termForApp(ev)) ev.stopPropagation();
  });
}

/** Moves the focus to what comes after the terminal in the page (before it when `back`). */
function termLeave(el, back) {
  const all = [
    ...document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]:not([tabindex="-1"])'),
  ];
  const outside = all.filter((n) => !el.contains(n) && !n.disabled && n.getClientRects().length);
  const after = outside.filter((n) => el.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_FOLLOWING);
  const before = outside.filter((n) => el.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_PRECEDING);
  (back ? (before.at(-1) ?? after.at(-1)) : (after[0] ?? before[0]))?.focus();
}

// ---------------------------------------------------------------- start and stop

function termStart(el) {
  if (el._dead) return;
  const term = new window.Terminal({
    ...termOptions(el._node.p),
    allowProposedApi: false,
    // OSC 8 links stay inert: the default would confirm() and window.open() a URL the output chose
    linkHandler: { activate() {}, allowNonHttpProtocols: false },
  });
  const fit = new window.FitAddon.FitAddon();
  term.loadAddon(fit);
  term.open(el);
  term.textarea?.setAttribute("aria-label", el._node.p.label || UI.t("terminal.label"));
  term.textarea?.setAttribute("aria-description", UI.t("terminal.leave"));
  el._x = { term, fit };
  termKeys(el, term);
  term.onData((data) => termEmit(el, "input", data));
  el._watch = new ResizeObserver(() => {
    clearTimeout(el._fitTimer);
    if (el._size === undefined) termFit(el);
    else el._fitTimer = setTimeout(() => termFit(el), TERM_RESIZE_MS);
  });
  el._watch.observe(el);
  termEmit(el, "ready", null); // Python answers with the output it kept, if any
  termFlush(el);
}

/** Disposes once the writes, the timer and the frame xterm.js has pending ran: it does not cancel them, and each one
 *  throws ("reading 'dimensions'") on a disposed terminal. */
function termDispose(term) {
  term.write("", () => requestAnimationFrame(() => setTimeout(() => term.dispose())));
}

const termSetTheme = UI.setTheme;
UI.setTheme = (mode) => {
  termSetTheme(mode);
  for (const el of terminals.values()) if (el._x) el._x.term.options.theme = termTheme();
};

UI.kind("terminal", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-terminal");
    el.setAttribute("role", "group");
    el.setAttribute("aria-label", node.p.label || UI.t("terminal.label"));
    Object.assign(el, { _q: [], _qSize: 0, _events: [], _timer: 0, _busy: false, _dropped: false, _dead: false });
    terminals.set(node.k, el);
    UI.load("xterm")
      .then(() => termStart(el))
      .catch((err) => el.append(UI.h("p", "ui-terminal-error", err.message)));
    return el;
  },
  receive: termReceive,
  update(el, prop, value, node) {
    if (prop === "label") {
      el.setAttribute("aria-label", value || UI.t("terminal.label"));
      el._x?.term.textarea?.setAttribute("aria-label", value || UI.t("terminal.label"));
    } else if (["font_size", "scrollback", "cursor_blink", "readonly"].includes(prop)) {
      if (el._x) Object.assign(el._x.term.options, termOptions(node.p));
    } else if (!["rows", "cols"].includes(prop)) return false;
    if (el._x) termFit(el);
    return true;
  },
  removed(el) {
    el._dead = true;
    clearTimeout(el._timer);
    clearTimeout(el._fitTimer);
    el._watch?.disconnect();
    if (el._x) termDispose(el._x.term);
    el._x = null;
    if (terminals.get(el._node.k) === el) terminals.delete(el._node.k);
  },
});
