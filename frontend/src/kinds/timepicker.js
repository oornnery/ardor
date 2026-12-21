// Time picker: typeable field + popover with scrolling columns (hour, minute, second, AM/PM).

const tpPad = (n) => String(n).padStart(2, "0");
const TP_SETTLE = 600; // ms until repaint with Python's value, if it did not answer the change
const TP_TYPED = /^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([ap])?m?$/i;

/** "HH:MM[:SS]" → seconds of the day, or null. */
function tpSecs(text) {
  const m = /^(\d{2}):(\d{2})(?::(\d{2}))?$/.exec(text || "");
  return m ? Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3] || 0) : null;
}

function tpIso(t, c) {
  const part = `${tpPad((t / 3600) | 0)}:${tpPad(((t / 60) | 0) % 60)}`;
  return c.seconds ? `${part}:${tpPad(t % 60)}` : part;
}

// What the columns and the field need to know, taken from the props.
function tpConfig(p) {
  return {
    lo: tpSecs(p.min) ?? 0,
    hi: tpSecs(p.max) ?? 86399,
    step: p.step || 1,
    seconds: !!p.seconds,
    h12: !!p.hour12,
  };
}

function tpText(t, c) {
  const h = (t / 3600) | 0;
  if (!c.h12) return tpIso(t, c);
  const rest = tpIso(t, c).slice(2);
  return `${tpPad(h % 12 || 12)}${rest} ${h >= 12 ? "PM" : "AM"}`;
}

// shortcut: the adjustment only aligns minute and second; if min/max do not match the step, the hour lands on the nearest limit.
function tpFit(t, c) {
  let x = Math.min(Math.max(t, c.lo), c.hi);
  if (!c.seconds) x -= x % 60;
  x -= ((((x / 60) | 0) % 60) % c.step) * 60;
  while (x < c.lo) x += 60 * c.step;
  return x;
}

/** What was typed → seconds of the day, `null` if invalid or outside min/max and the step. */
function tpParse(text, c) {
  const m = TP_TYPED.exec(text.trim());
  if (!m) return null;
  let h = Number(m[1]);
  if (m[4]) {
    if (h < 1 || h > 12) return null;
    h = (h % 12) + (m[4].toLowerCase() === "p" ? 12 : 0);
  }
  const [min, sec] = [Number(m[2]), Number(m[3] || 0)];
  if (h > 23 || min > 59 || sec > 59 || (sec && !c.seconds)) return null;
  const t = h * 3600 + min * 60 + sec;
  return tpFit(t, c) === t ? t : null;
}

const tpHour = (t) => (t / 3600) | 0;
const tpMinute = (t) => ((t / 60) | 0) % 60;

// Each column: what it shows, how it reads the current value, how it writes it into a time and which unit it compares when validating.
function tpColumns(c) {
  const range = (n, step = 1) => Array.from({ length: Math.ceil(n / step) }, (_, i) => i * step);
  const hours = c.h12 ? [12, ...range(11).map((i) => i + 1)] : range(24);
  const cols = [
    {
      label: UI.t("time.hours"),
      items: hours.map((v) => [v, tpPad(v)]),
      read: (t) => (c.h12 ? tpHour(t) % 12 || 12 : tpHour(t)),
      write: (t, v) => (c.h12 ? (v % 12) + (tpHour(t) >= 12 ? 12 : 0) : v) * 3600 + (t % 3600),
      unit: tpHour,
    },
    {
      label: UI.t("time.minutes"),
      items: range(60, c.step).map((v) => [v, tpPad(v)]),
      read: tpMinute,
      write: (t, v) => tpHour(t) * 3600 + v * 60 + (t % 60),
      unit: (t) => (t / 60) | 0,
    },
  ];
  if (c.seconds) {
    cols.push({
      label: UI.t("time.seconds"),
      items: range(60).map((v) => [v, tpPad(v)]),
      read: (t) => t % 60,
      write: (t, v) => t - (t % 60) + v,
      unit: (t) => t,
    });
  }
  if (c.h12) {
    cols.push({
      label: UI.t("time.period"),
      items: [
        [0, "AM"],
        [1, "PM"],
      ],
      read: (t) => (t >= 43200 ? 1 : 0),
      write: (t, v) => (t % 43200) + v * 43200,
      unit: (t) => (t >= 43200 ? 1 : 0),
    });
  }
  return cols;
}

// A scrollable column (listbox): `items` are the buttons in order; the arrow skips the disabled.
function tpBuildColumn(col, pick) {
  const el = UI.h("div", "ui-timepicker-col");
  el.setAttribute("role", "listbox");
  el.setAttribute("aria-label", col.label);
  el.items = col.items.map(([value, text]) => {
    const btn = UI.h("button", "ui-timepicker-item", text);
    btn.type = "button";
    btn.setAttribute("role", "option");
    btn.addEventListener("click", () => pick(col, value));
    return btn;
  });
  el.append(...el.items);
  el.addEventListener("keydown", (ev) => {
    const at = el.items.indexOf(document.activeElement);
    const dir = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
    let next = dir ? at + dir : { Home: 0, End: el.items.length - 1 }[ev.key];
    if (next === undefined || at < 0) return;
    ev.preventDefault();
    while (el.items[next]?.disabled) next += dir || (ev.key === "Home" ? 1 : -1);
    if (el.items[next]) el.items[next].click();
    el.items[next]?.focus();
  });
  return el;
}

/** Builds the panel. `st.v` is the time in seconds (null without a value); `onPick(t)` receives the chosen time. */
function tpBuildPanel(c, st, onPick) {
  const panel = UI.h("div", "ui-timepicker-cols");
  const base = () => st.v ?? tpFit(0, c);
  const cols = tpColumns(c);
  const els = cols.map((col) =>
    tpBuildColumn(col, (picked, value) => {
      const t = picked.write(base(), value);
      onPick(tpFit(t, c));
    }),
  );
  panel.append(...els);
  panel.refresh = () => {
    cols.forEach((col, i) => {
      const now = st.v === null ? null : col.read(st.v);
      const chosen = col.items.findIndex(([v]) => v === now);
      els[i].items.forEach((btn, k) => {
        const t = col.write(base(), col.items[k][0]);
        btn.disabled = col.unit(tpFit(t, c)) !== col.unit(t);
        btn.classList.toggle("selected", k === chosen);
        btn.setAttribute("aria-selected", String(k === chosen));
        btn.tabIndex = k === chosen || (chosen < 0 && k === els[i].items.findIndex((b) => !b.disabled)) ? 0 : -1;
      });
    });
  };
  panel.reveal = () => {
    for (const el of els) {
      const on = el.querySelector(".selected");
      if (on) el.scrollTop = on.offsetTop - (el.clientHeight - on.offsetHeight) / 2;
    }
  };
  panel.firstItem = () => els[0].querySelector("[tabindex='0']");
  return panel;
}

function tpSync(wrap, p = wrap._node.p) {
  const tp = wrap._tp;
  tp.input.value = tp.st.v === null ? "" : tpText(tp.st.v, tp.cfg);
  tp.input.removeAttribute("aria-invalid");
  tp.input.placeholder =
    p.placeholder || UI.t(p.seconds ? "time.placeholder_seconds" : "time.placeholder") + (p.hour12 ? " AM" : "");
  tp.clear.hidden = tp.st.v === null || !!p.disabled;
  tp.panel.refresh();
}

// Changes the time (null clears), updates the screen and tells Python.
function tpCommit(wrap, t) {
  const tp = wrap._tp;
  if (t === tp.st.v) return tpSync(wrap);
  tp.st.v = t;
  tpSync(wrap);
  UI.emit(wrap._node.id, "change", t === null ? "" : tpIso(t, tp.cfg));
  // Python refused (no `update` arrived): goes back to its value
  clearTimeout(wrap._settle);
  wrap._settle = setTimeout(() => {
    tp.st.v = tpSecs(wrap._node.p.value);
    tpSync(wrap);
  }, TP_SETTLE);
}

function tpTyped(wrap) {
  const tp = wrap._tp;
  const text = tp.input.value.trim();
  const t = text ? tpParse(text, tp.cfg) : null;
  if (text && t === null) tp.input.setAttribute("aria-invalid", "true");
  else tpCommit(wrap, t);
}

function tpTrigger(p) {
  const trigger = UI.h("button", "ui-input-action ui-timepicker-trigger");
  trigger.type = "button";
  trigger.disabled = !!p.disabled;
  trigger.setAttribute("aria-label", UI.t("time.open"));
  trigger.setAttribute("aria-haspopup", "dialog");
  trigger.setAttribute("aria-expanded", "false");
  if (p.clock_icon) trigger.append(UI.icon(p.clock_icon, 16));
  return trigger;
}

UI.kind("timepicker", {
  leaf: true,
  create(node) {
    const p = node.p;
    const cfg = tpConfig(p);
    const input = UI.h("input", "ui-input-control ui-timepicker-input");
    input.type = "text";
    input.autocomplete = "off";
    input.disabled = !!p.disabled;
    const wrap = formBox(node, input, "ui-timepicker");
    const box = input.parentElement;
    const trigger = tpTrigger(p);
    const popup = UI.h("div", "ui-timepicker-panel");
    popup.id = `ui-timepicker-${node.id}`;
    popup.setAttribute("popover", "auto");
    popup.setAttribute("role", "dialog");
    popup.setAttribute("aria-label", UI.t("time.pick"));
    trigger.setAttribute("aria-controls", popup.id);
    trigger.setAttribute("popovertarget", popup.id);
    const st = { v: tpSecs(p.value) };
    const panel = tpBuildPanel(cfg, st, (t) => tpCommit(wrap, t));
    popup.append(panel);
    const clear = UI.h("button", "ui-input-action");
    clear.type = "button";
    clear.setAttribute("aria-label", UI.t("common.clear"));
    clear.append(UI.icon(UI.ICONS.x, 14));
    clear.addEventListener("click", () => {
      tpCommit(wrap, null);
      input.focus();
    });
    if (p.clearable) box.append(clear);
    box.append(trigger, popup);
    wrap._tp = { input, trigger, popup, panel, cfg, st, clear };
    tpSync(wrap, p);
    input.addEventListener("input", () => input.removeAttribute("aria-invalid"));
    input.addEventListener("change", () => tpTyped(wrap));
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") tpTyped(wrap);
      else if (ev.key === "ArrowDown" && !popup.matches(":popover-open")) {
        ev.preventDefault();
        popup.showPopover();
      }
    });
    popup.addEventListener("toggle", (ev) => {
      const open = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(open));
      if (!open) return;
      panel.refresh();
      positionPanel(popup, box);
      panel.reveal();
      panel.firstItem()?.focus({ preventScroll: true });
    });
    popup.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape" && ev.key !== "Enter") return;
      ev.preventDefault();
      if (ev.key === "Enter") document.activeElement.closest?.(".ui-timepicker-item")?.click();
      popup.hidePopover();
      trigger.focus();
    });
    return wrap;
  },
  update(el, prop, _value, node) {
    const tp = el._tp;
    clearTimeout(el._settle);
    if (prop === "value") tp.st.v = tpSecs(node.p.value);
    if (["value", "placeholder"].includes(prop)) tpSync(el, node.p);
    else if (prop === "disabled") {
      tp.input.disabled = tp.trigger.disabled = !!node.p.disabled;
      tpSync(el, node.p);
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else if (prop !== "label") return false;
    return true;
  },
});
