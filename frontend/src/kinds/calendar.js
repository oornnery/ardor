// Calendar (the month as a grid, like shadcn's) and the DatePicker that opens it in a popover.

const calWeekday = (day) => UI.locale.weekdays_short[(day + 6) % 7].toLowerCase(); // `day`: 0 is Sunday, like `Date.getDay()`

function calIso(d) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function calParse(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : null;
}

/** The day "today" is: the app's `today=` (ISO), else the browser clock. */
const calNow = (iso) => calParse(iso) || new Date();

function calAddDays(d, n) {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
}

function calAddMonths(d, n) {
  // day 31 + 1 month lands on the last day of the next month, not on the 3rd of the one after
  const last = new Date(d.getFullYear(), d.getMonth() + n + 1, 0).getDate();
  return new Date(d.getFullYear(), d.getMonth() + n, Math.min(d.getDate(), last));
}

function calCapital(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

// The calendar value: ISO text ("" without a date) or, for a range, `[start, end]`.
function calValue(v, range) {
  if (!range) return typeof v === "string" ? v : "";
  return Array.isArray(v) && v.length === 2 ? [v[0] || "", v[1] || ""] : ["", ""];
}

let calSelectSeq = 0;

// Month and year use the lib's Select (list in the theme), not the system <select>.
function calSelect(label, options, onChoose) {
  const box = UI.h("div", "ui-select ui-calendar-select");
  const trigger = UI.h("button", "ui-select-trigger sm");
  trigger.type = "button";
  trigger.setAttribute("role", "combobox");
  trigger.setAttribute("aria-haspopup", "listbox");
  trigger.setAttribute("aria-expanded", "false");
  trigger.setAttribute("aria-label", label);
  const text = UI.h("span", "ui-select-label");
  const caret = UI.glyph("span", "ui-select-caret", "down");
  caret.setAttribute("aria-hidden", "true");
  trigger.append(text, caret);
  const popup = UI.h("div", "ui-select-popup");
  popup.id = `ui-calendar-list-${++calSelectSeq}`;
  popup.setAttribute("role", "listbox");
  popup.setAttribute("aria-label", label);
  popup.hidden = true;
  trigger.setAttribute("aria-controls", popup.id);
  box.append(trigger, popup);
  const p = { value: "", options: options.map(([value, label]) => ({ value, label })), onChoose };
  box._select = formSelectController(box, trigger, popup, p, text);
  box._trigger = trigger;
  return box;
}

function calSelectSet(box, value, disabled) {
  box._select.state.value = value;
  box._select.sync();
  box._trigger.disabled = disabled;
}

// Puts the focus month and year in the selectors; the year goes from `min` to `max`, or from 100 back to 20 ahead.
function calSyncCaption(st, month, year) {
  const y = st.focus.getFullYear();
  const lo = Math.min(y, st.min ? Number(st.min.slice(0, 4)) : y - 100);
  const hi = Math.max(y, st.max ? Number(st.max.slice(0, 4)) : y + 20);
  if (year.dataset.span !== `${lo}-${hi}`) {
    year.dataset.span = `${lo}-${hi}`;
    year._select.state.options = Array.from({ length: hi - lo + 1 }, (_, k) => {
      const value = String(lo + k);
      return { value, label: value };
    });
  }
  calSelectSet(month, String(st.focus.getMonth()), st.disabled);
  calSelectSet(year, String(y), st.disabled);
}

/** Builds the calendar. `onPick(value)` receives the day (or `[start, end]`); `el._cal` swaps value, options and focus. */
function buildCalendar({ value, min, max, disabled, mode, first_day: first, today: now, onPick }) {
  const st = {
    min: min || "",
    max: max || "",
    disabled: !!disabled,
    range: mode === "range",
    first: first ?? 0,
    now,
    pending: "",
  };
  st.value = calValue(value, st.range);
  st.focus = calParse(st.range ? st.value[0] : st.value) || calNow(st.now);
  const el = UI.h("div", "ui-calendar");
  const head = UI.h("div", "ui-calendar-head");
  const prev = UI.glyph("button", "ui-calendar-nav", "left");
  const next = UI.glyph("button", "ui-calendar-nav", "right");
  const caption = UI.h("div", "ui-calendar-caption");
  const months = Array.from({ length: 12 }, (_, m) => [String(m), calCapital(UI.locale.months[m])]);
  // jumps to another month keeping the focus day (the last day, if the month is shorter)
  const jump = (y, m) => {
    st.focus = new Date(y, m, Math.min(st.focus.getDate(), new Date(y, m + 1, 0).getDate()));
    render();
  };
  const month = calSelect(UI.t("calendar.month"), months, (m) => jump(st.focus.getFullYear(), Number(m)));
  const year = calSelect(UI.t("calendar.year"), [], (y) => jump(Number(y), st.focus.getMonth()));
  caption.append(month, year);
  prev.type = next.type = "button";
  prev.setAttribute("aria-label", UI.t("calendar.previous_month"));
  next.setAttribute("aria-label", UI.t("calendar.next_month"));
  head.append(prev, caption, next);
  const grid = UI.h("table", "ui-calendar-grid");
  grid.setAttribute("role", "grid");
  const today = UI.h("button", "ui-button ghost sm ui-calendar-today", UI.t("calendar.today"));
  today.type = "button";
  el.append(head, grid, today);

  const outOfRange = (iso) => st.disabled || (st.min && iso < st.min) || (st.max && iso > st.max);
  const focusDay = () => grid.querySelector("[tabindex='0']")?.focus();
  const render = () => {
    const first = new Date(st.focus.getFullYear(), st.focus.getMonth(), 1);
    calSyncCaption(st, month, year);
    grid.setAttribute("aria-label", calCapital(UI.fmt.date(first, "month_year")));
    grid.replaceChildren(calHead(st.first), calBody(first, st, outOfRange, pick));
    today.disabled = st.disabled;
  };
  const move = (date) => {
    st.focus = date;
    render();
    focusDay();
  };
  function pick(date) {
    const iso = calIso(date);
    st.focus = date;
    if (!st.range) {
      st.value = iso;
      onPick(iso);
    } else if (!st.pending) {
      st.pending = iso;
      st.value = [iso, ""];
      render();
      focusDay();
    } else {
      const done = iso < st.pending ? [iso, st.pending] : [st.pending, iso];
      st.pending = "";
      st.value = done;
      onPick(done);
    }
  }
  prev.addEventListener("click", () => move(calAddMonths(st.focus, -1)));
  next.addEventListener("click", () => move(calAddMonths(st.focus, 1)));
  today.addEventListener("click", () => {
    const now = calNow(st.now);
    if (outOfRange(calIso(now))) move(now);
    else pick(now);
  });
  grid.addEventListener("keydown", (ev) => calKey(ev, st, move, outOfRange, pick));
  el._cal = {
    set(v) {
      st.value = calValue(v, st.range);
      st.pending = "";
      st.focus = calParse(st.range ? st.value[0] : st.value) || st.focus;
      render();
    },
    setOptions(p) {
      const range = p.mode === "range";
      if (range !== st.range) st.value = calValue(st.value, range);
      Object.assign(st, {
        min: p.min || "",
        max: p.max || "",
        disabled: !!p.disabled,
        range,
        first: p.first_day ?? 0,
        now: p.today,
      });
      render();
    },
    focus: focusDay,
  };
  render();
  return el;
}

function calHead(first) {
  const thead = UI.h("thead");
  const row = UI.h("tr");
  for (let i = 0; i < 7; i++) {
    const th = UI.h("th", "ui-calendar-weekday", calWeekday((i + first) % 7));
    th.scope = "col";
    row.append(th);
  }
  thead.append(row);
  return thead;
}

// How many days the weekday of `date` is after the first day of the week.
const calOffset = (date, first) => (date.getDay() - first + 7) % 7;

function calMarks(iso, st) {
  if (!st.range) return { on: iso === st.value, start: false, end: false, between: false };
  const [a, b] = st.value;
  return { on: iso === a || iso === b, start: iso === a, end: iso === b, between: !!(a && b && iso > a && iso < b) };
}

function calBody(first, st, outOfRange, pick) {
  const tbody = UI.h("tbody");
  const today = calIso(calNow(st.now));
  const focus = calIso(st.focus);
  const lead = calOffset(first, st.first);
  const start = calAddDays(first, -lead);
  const weeks = Math.ceil((lead + new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()) / 7);
  for (let w = 0; w < weeks; w++) {
    const row = UI.h("tr");
    for (let d = 0; d < 7; d++) {
      const date = calAddDays(start, w * 7 + d);
      const iso = calIso(date);
      const mark = calMarks(iso, st);
      const cell = UI.h("td");
      cell.setAttribute("role", "gridcell");
      const btn = UI.h("button", "ui-calendar-day", String(date.getDate()));
      btn.type = "button";
      btn.dataset.iso = iso;
      btn.tabIndex = iso === focus ? 0 : -1;
      btn.disabled = !!outOfRange(iso);
      btn.setAttribute("aria-label", UI.fmt.date(date, "long"));
      btn.classList.toggle("outside", date.getMonth() !== first.getMonth());
      btn.classList.toggle("today", iso === today);
      btn.classList.toggle("selected", mark.on);
      cell.classList.toggle("range-start", mark.start);
      cell.classList.toggle("range-end", mark.end);
      cell.classList.toggle("in-range", mark.between);
      cell.setAttribute("aria-selected", String(mark.on || mark.between));
      if (iso === today) btn.setAttribute("aria-current", "date");
      btn.addEventListener("click", () => pick(date));
      cell.append(btn);
      row.append(cell);
    }
    tbody.append(row);
  }
  return tbody;
}

const CAL_STEPS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };

function calKey(ev, st, move, outOfRange, pick) {
  const f = st.focus;
  let date = null;
  if (ev.key in CAL_STEPS) date = calAddDays(f, CAL_STEPS[ev.key]);
  else if (ev.key === "PageUp") date = calAddMonths(f, ev.shiftKey ? -12 : -1);
  else if (ev.key === "PageDown") date = calAddMonths(f, ev.shiftKey ? 12 : 1);
  else if (ev.key === "Home") date = calAddDays(f, -calOffset(f, st.first));
  else if (ev.key === "End") date = calAddDays(f, 6 - calOffset(f, st.first));
  else if (ev.key === "Enter" || ev.key === " ") {
    ev.preventDefault();
    if (!outOfRange(calIso(f))) pick(f);
    return;
  } else return;
  ev.preventDefault();
  move(date);
}

UI.kind("calendar", {
  leaf: true,
  create(node) {
    const el = buildCalendar({
      ...node.p,
      onPick: (picked) => {
        el._cal.set(picked);
        el._cal.focus();
        UI.emit(el._node.id, "change", picked);
      },
    });
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "value") el._cal.set(node.p.value);
    else if (["min", "max", "disabled", "mode", "first_day", "today"].includes(prop)) el._cal.setOptions(node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- DatePicker

const calBr = (iso) => (calParse(iso) ? UI.fmt.dateInput(iso) : "");
const calFromBr = (text) => UI.fmt.dateParse(text) || UI.fmt.isoParse(text);

// Typing only digits: the separators and the " - " of the range come in on their own.
const calMask = (text, range) => UI.fmt.dateMask(text, range);

function datepickerText(p) {
  const range = p.mode === "range";
  const v = calValue(p.value, range);
  return range ? (v[0] && v[1] ? `${calBr(v[0])} - ${calBr(v[1])}` : "") : calBr(v);
}

// What the person typed → new value (ISO or `[start, end]`), or null if invalid or outside min/max.
function datepickerParse(text, p) {
  const range = p.mode === "range";
  const parts = text.split("-").map((t) => t.trim());
  const isos = parts.map(calFromBr);
  if (isos.length !== (range ? 2 : 1) || isos.some((iso) => !iso)) return null;
  isos.sort();
  if (isos.some((iso) => (p.min && iso < p.min) || (p.max && iso > p.max))) return null;
  return range ? isos : isos[0];
}

function datepickerSync(dp, p) {
  const text = datepickerText(p);
  dp.input.value = text;
  dp.input.removeAttribute("aria-invalid");
  dp.input.placeholder =
    p.placeholder ||
    (p.mode === "range" ? `${UI.fmt.datePlaceholder()} - ${UI.fmt.datePlaceholder()}` : UI.fmt.datePlaceholder());
}

function datepickerCommit(wrap) {
  const dp = wrap._dp;
  dp.typed = false;
  const p = wrap._node.p;
  const text = dp.input.value.trim();
  const empty = p.mode === "range" ? ["", ""] : "";
  const next = text ? datepickerParse(text, p) : empty;
  if (next === null) {
    dp.input.setAttribute("aria-invalid", "true");
    return;
  }
  dp.input.removeAttribute("aria-invalid");
  if (JSON.stringify(next) === JSON.stringify(calValue(p.value, p.mode === "range"))) {
    datepickerSync(dp, p);
    return;
  }
  dp.cal._cal.set(next);
  datepickerSync(dp, { ...p, value: next });
  UI.emit(wrap._node.id, "change", next);
}

UI.kind("datepicker", {
  leaf: true,
  create(node) {
    const p = node.p;
    const input = UI.h("input", "ui-input-control ui-datepicker-input");
    input.type = "text";
    input.autocomplete = "off";
    input.disabled = !!p.disabled;
    const wrap = formBox(node, input, `ui-datepicker${p.mode === "range" ? " range" : ""}`);
    const box = input.parentElement;
    const trigger = UI.h("button", "ui-input-action ui-datepicker-trigger");
    trigger.type = "button";
    trigger.disabled = !!p.disabled;
    trigger.setAttribute("aria-label", UI.t("calendar.open"));
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-expanded", "false");
    if (p.calendar_icon) trigger.append(UI.icon(p.calendar_icon, 16));
    const panel = UI.h("div", "ui-datepicker-panel");
    panel.id = `ui-datepicker-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", UI.t("calendar.pick_date"));
    trigger.setAttribute("aria-controls", panel.id);
    trigger.setAttribute("popovertarget", panel.id);
    const cal = buildCalendar({
      ...p,
      disabled: false,
      onPick: (picked) => {
        panel.hidePopover();
        trigger.focus();
        datepickerSync(wrap._dp, { ...wrap._node.p, value: picked });
        UI.emit(wrap._node.id, "change", picked);
      },
    });
    panel.append(cal);
    box.append(trigger, panel);
    wrap._dp = { input, trigger, cal, box };
    datepickerSync(wrap._dp, p);
    input.addEventListener("input", () => {
      wrap._dp.typed = true;
      input.value = calMask(input.value, wrap._node.p.mode === "range");
      input.removeAttribute("aria-invalid");
    });
    input.addEventListener("change", () => datepickerCommit(wrap));
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") datepickerCommit(wrap);
      else if (ev.key === "ArrowDown" && !panel.matches(":popover-open")) {
        ev.preventDefault();
        panel.showPopover();
      }
    });
    panel.addEventListener("toggle", (ev) => {
      const isOpen = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(isOpen));
      if (!isOpen) return;
      cal._cal.set(wrap._node.p.value);
      positionPanel(panel, box);
      cal._cal.focus();
    });
    panel.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape") return;
      ev.preventDefault();
      panel.hidePopover();
      trigger.focus();
    });
    return wrap;
  },
  update(el, prop, _value, node) {
    const p = node.p;
    const dp = el._dp;
    const typing = prop === "value" && dp.typed && document.activeElement === dp.input; // a date half typed stays
    if (["value", "placeholder", "mode"].includes(prop) && !typing) datepickerSync(dp, p);
    if (prop === "mode") dp.box.classList.toggle("range", p.mode === "range");
    if (["min", "max", "mode", "first_day", "today"].includes(prop)) dp.cal._cal.setOptions({ ...p, disabled: false });
    else if (prop === "disabled") dp.input.disabled = dp.trigger.disabled = !!p.disabled;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, p);
    else if (!["value", "placeholder", "label"].includes(prop)) return false;
    return true;
  },
});
