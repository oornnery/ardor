// EventCalendar: a month or a week of days with events that open, move to another day and add.
// The pointer drag is in drag.js.

const EVC_TITLE = (date) => UI.fmt.date(date, "month_year");
const EVC_SHORT = (date) => UI.fmt.date(date, "day_month");
const EVC_WEEKDAY = (date) => UI.locale.weekdays_short[(date.getDay() + 6) % 7];
const EVC_LONG = (date) => UI.fmt.date(date, "full");
const EVC_MAX_SPAN = 62; // days of a long event that are drawn
const EVC_SETTLE = 600; // ms until the calendar goes back to Python's events, if it did not answer a move
const EVC_STEPS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };

const evcDay = (text) => calParse(text.slice(0, 10));
const evcTime = (text) => (text.length > 10 ? UI.fmt.time(text) : "");
const evcShift = (text, days) => calIso(calAddDays(evcDay(text), days)) + text.slice(10);

// The first day drawn and how many weeks: the month with its edge days, or the week of the focus day.
function evcRange(st) {
  const f = st.focus;
  if (st.view === "week") return { start: calAddDays(f, -calOffset(f, st.first)), weeks: 1 };
  const first = new Date(f.getFullYear(), f.getMonth(), 1);
  const lead = calOffset(first, st.first);
  const days = new Date(f.getFullYear(), f.getMonth() + 1, 0).getDate();
  return { start: calAddDays(first, -lead), weeks: Math.ceil((lead + days) / 7) };
}

// Events by day (ISO) within the range; all-day ones first, then by time.
function evcByDay(events, range) {
  const map = new Map();
  const first = calIso(range.start);
  const last = calIso(calAddDays(range.start, range.weeks * 7 - 1));
  for (const ev of events) {
    const to = (ev.end || ev.start).slice(0, 10);
    for (let d = evcDay(ev.start), n = 0; calIso(d) <= to && n < EVC_MAX_SPAN; d = calAddDays(d, 1), n++) {
      const iso = calIso(d);
      if (iso >= first && iso <= last) map.set(iso, [...(map.get(iso) || []), ev]);
    }
  }
  const order = (ev) => `${ev.start.length > 10 ? `1${ev.start.slice(11, 16)}` : "0"}${ev.title}`;
  for (const list of map.values()) list.sort((a, b) => order(a).localeCompare(order(b)));
  return map;
}

function evcChip(el, ev, iso, plain = false) {
  const p = el._node.p;
  const chip = UI.h("button", `ui-evcal-event ${ev.color || "default"}`);
  chip.type = "button";
  chip.dataset.id = ev.id;
  chip.dataset.iso = iso;
  chip.tabIndex = iso === calIso(el._evc.focus) ? 0 : -1;
  const time = evcTime(ev.start);
  if (time) chip.append(UI.h("span", "ui-evcal-time", time));
  chip.append(UI.h("span", "ui-evcal-name", ev.title));
  chip.setAttribute("aria-label", `${ev.title}, ${EVC_LONG(calParse(iso))}${time ? `, ${time}` : ""}`);
  if (p.movable && !plain) {
    chip.setAttribute("aria-roledescription", UI.t("calendar.draggable"));
    chip.addEventListener("pointerdown", (down) => UI.evcPointer(el, chip, down));
  }
  chip.addEventListener("click", (e) => {
    e.stopPropagation(); // the day under it does not count a click
    if (p.openable && !el._dragged) UI.emit(el._node.id, "open", ev.id);
  });
  return chip;
}

// "+N more" opens a popover with all the events of the day, beside the button.
function evcMore(el, iso, text) {
  const btn = UI.h("button", "ui-evcal-more", text);
  btn.type = "button";
  btn.dataset.iso = iso;
  btn.setAttribute("aria-haspopup", "dialog");
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    evcPopover(el, btn, iso);
  });
  return btn;
}

function evcPopover(el, btn, iso) {
  const pop = el._pop;
  const date = calParse(iso);
  const list = UI.h("div", "ui-evcal-pop-list");
  for (const ev of el._evc.byDay.get(iso) || []) {
    const chip = evcChip(el, ev, iso, true);
    chip.tabIndex = 0;
    chip.addEventListener("click", () => pop.hidePopover());
    list.append(chip);
  }
  pop.setAttribute("aria-label", EVC_LONG(date));
  pop.replaceChildren(UI.h("div", "ui-evcal-pop-title", EVC_LONG(date)), list);
  pop._more = btn;
  pop.showPopover();
  btn.setAttribute("aria-expanded", "true");
  followTrigger(pop, btn, () => ({}));
  list.firstChild?.focus();
}

function evcPopoverKey(el, ev) {
  const pop = el._pop;
  if (ev.key === "Escape") {
    ev.preventDefault();
    pop.hidePopover();
    pop._more?.focus();
    return;
  }
  const step = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
  const chips = [...pop.querySelectorAll(".ui-evcal-event")];
  if (!step || !chips.length) return;
  ev.preventDefault();
  chips[(chips.indexOf(document.activeElement) + step + chips.length) % chips.length].focus();
}

function evcCell(el, date, evs) {
  const st = el._evc;
  const p = el._node.p;
  const iso = calIso(date);
  const cell = UI.h("div", "ui-evcal-cell");
  cell.setAttribute("role", "gridcell");
  cell.dataset.iso = iso;
  cell.tabIndex = iso === calIso(st.focus) ? 0 : -1;
  cell.classList.toggle("outside", st.view === "month" && date.getMonth() !== st.focus.getMonth());
  cell.setAttribute(
    "aria-label",
    `${EVC_LONG(date)}${evs.length ? `, ${UI.t("calendar.events", { count: evs.length })}` : ""}`,
  );
  const num = UI.h("span", "ui-evcal-num", date.getDate() === 1 ? EVC_SHORT(date) : String(date.getDate()));
  if (iso === calIso(calNow(p.today))) {
    num.classList.add("today");
    cell.setAttribute("aria-current", "date");
  }
  const shown = st.view === "week" ? evs : evs.slice(0, p.max_events);
  const list = UI.h("div", "ui-evcal-events");
  list.append(...shown.map((ev) => evcChip(el, ev, iso)));
  if (evs.length > shown.length)
    list.append(evcMore(el, iso, UI.t("calendar.more", { count: evs.length - shown.length })));
  cell.append(num, list);
  cell.addEventListener("click", () => {
    st.focus = date;
    evcRender(el, { iso });
    if (p.creatable) UI.emit(el._node.id, "create", iso);
  });
  return cell;
}

function evcTitle(st, range) {
  if (st.view === "month") return EVC_TITLE(st.focus);
  const end = calAddDays(range.start, 6);
  return `${EVC_SHORT(range.start)} – ${EVC_SHORT(end)} ${end.getFullYear()}`;
}

function evcFocused(el) {
  const at = document.activeElement;
  if (!at || !el.contains(at)) return null;
  const chip = at.closest(".ui-evcal-event");
  if (chip) return { id: chip.dataset.id, iso: chip.dataset.iso };
  const more = at.closest(".ui-evcal-more");
  return more ? { more: more.dataset.iso } : { iso: at.closest(".ui-evcal-cell")?.dataset.iso };
}

// Rebuilds the days; `want` says what gets the focus after (default: what had it before).
function evcRender(el, want = evcFocused(el)) {
  const st = el._evc;
  if (el._pop.matches(":popover-open")) el._pop.hidePopover(); // its day is about to be drawn again
  const range = evcRange(st);
  const byDay = evcByDay(st.events, range);
  el._title.textContent = evcTitle(st, range);
  for (const btn of el._views) btn.setAttribute("aria-pressed", String(btn.dataset.view === st.view));
  el._body.dataset.view = st.view;
  const heads = Array.from({ length: 7 }, (_, i) => {
    const th = UI.h("div", "ui-evcal-weekday", EVC_WEEKDAY(calAddDays(range.start, i)));
    th.setAttribute("role", "columnheader");
    return th;
  });
  const rows = Array.from({ length: range.weeks }, (_, w) => {
    const row = UI.h("div", "ui-evcal-week");
    row.setAttribute("role", "row");
    for (let d = 0; d < 7; d++) {
      const date = calAddDays(range.start, w * 7 + d);
      row.append(evcCell(el, date, byDay.get(calIso(date)) || []));
    }
    return row;
  });
  const head = UI.h("div", "ui-evcal-week");
  head.setAttribute("role", "row");
  head.append(...heads);
  el._body.replaceChildren(head, ...rows);
  st.byDay = byDay;
  if (!want) return;
  const q = want.more
    ? `.ui-evcal-more[data-iso="${want.more}"]`
    : want.id
      ? `.ui-evcal-event[data-id="${CSS.escape(want.id)}"][data-iso="${want.iso}"]`
      : `.ui-evcal-cell[data-iso="${want.iso}"]`;
  (el._body.querySelector(q) || el._body.querySelector(`.ui-evcal-cell[data-iso="${calIso(st.focus)}"]`))?.focus();
}

// Moves the focus day (arrows, Home/End, PageUp/PageDown); the days redraw if it leaves what is shown.
function evcGo(el, date) {
  el._evc.focus = date;
  evcRender(el, { iso: calIso(date) });
}

function evcNav(el, dir) {
  const st = el._evc;
  evcGo(el, st.view === "week" ? calAddDays(st.focus, 7 * dir) : calAddMonths(st.focus, dir));
}

function evcActivate(el, iso) {
  const p = el._node.p;
  const first = el._evc.byDay.get(iso)?.[0];
  if (first && p.openable) UI.emit(el._node.id, "open", first.id);
  else if (p.creatable) UI.emit(el._node.id, "create", iso);
}

function evcKey(el, ev) {
  const st = el._evc;
  const chip = ev.target.closest(".ui-evcal-event");
  const step = EVC_STEPS[ev.key];
  if (chip && ev.altKey && step && el._node.p.movable) {
    ev.preventDefault();
    evcMoveBy(el, chip.dataset.id, chip.dataset.iso, step);
    return;
  }
  if (chip || ev.target.closest(".ui-evcal-more") || ev.altKey || ev.ctrlKey || ev.metaKey) return;
  const f = st.focus;
  const page = st.view === "week" ? 7 : 0;
  if (step) evcGo(el, calAddDays(f, step));
  else if (ev.key === "PageUp" || ev.key === "PageDown") {
    const dir = ev.key === "PageUp" ? -1 : 1;
    evcGo(el, page ? calAddDays(f, page * dir) : calAddMonths(f, dir));
  } else if (ev.key === "Home") evcGo(el, calAddDays(f, -calOffset(f, st.first)));
  else if (ev.key === "End") evcGo(el, calAddDays(f, 6 - calOffset(f, st.first)));
  else if (ev.key === "Enter" || ev.key === " ") evcActivate(el, calIso(f));
  else return;
  ev.preventDefault();
}

// An event moved by `days`: it shows in its new place at once and Python's answer replaces it.
function evcMoveBy(el, id, fromIso, days) {
  const st = el._evc;
  const ev = st.events.find((e) => e.id === id);
  if (!ev) return;
  const toIso = calIso(calAddDays(calParse(fromIso), days));
  UI.emit(el._node.id, "move", [id, evcShift(ev.start, days)]);
  st.events = st.events.map((e) =>
    e.id === id ? { ...e, start: evcShift(e.start, days), end: e.end && evcShift(e.end, days) } : e,
  );
  st.focus = calParse(toIso);
  evcRender(el, { id, iso: toIso });
  el._live.textContent = UI.t("calendar.event_moved", { title: ev.title, date: UI.fmt.date(toIso, "full") });
  clearTimeout(el._settle);
  el._settle = setTimeout(() => {
    st.events = el._node.p.events;
    evcRender(el);
  }, EVC_SETTLE);
}

function evcHead(el) {
  const head = UI.h("div", "ui-evcal-head");
  const prev = UI.glyph("button", "ui-calendar-nav", "left");
  const next = UI.glyph("button", "ui-calendar-nav", "right");
  prev.type = next.type = "button";
  prev.setAttribute("aria-label", UI.t("common.previous"));
  next.setAttribute("aria-label", UI.t("common.next"));
  prev.addEventListener("click", () => evcNav(el, -1));
  next.addEventListener("click", () => evcNav(el, 1));
  const today = UI.h("button", "ui-button outline sm", UI.t("calendar.today"));
  today.type = "button";
  today.addEventListener("click", () => evcGo(el, calNow(el._node.p.today)));
  el._title = UI.h("h2", "ui-evcal-heading");
  el._title.setAttribute("aria-live", "polite");
  const views = UI.h("div", "ui-evcal-views");
  views.setAttribute("role", "group");
  views.setAttribute("aria-label", UI.t("calendar.view"));
  el._views = ["month", "week"].map((view) => {
    const btn = UI.h(
      "button",
      "ui-button outline sm",
      view === "month" ? UI.t("calendar.month_view") : UI.t("calendar.week_view"),
    );
    btn.type = "button";
    btn.dataset.view = view;
    btn.addEventListener("click", () => {
      el._evc.view = view;
      evcRender(el, { iso: calIso(el._evc.focus) });
    });
    return btn;
  });
  views.append(...el._views);
  head.append(prev, next, today, el._title, views);
  return head;
}

UI.kind("eventcalendar", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-evcal");
    el._node = node;
    el._evc = {
      events: p.events,
      view: p.view,
      first: p.first_day ?? 0,
      focus: calParse(p.day) || calNow(p.today),
      byDay: new Map(),
    };
    el._body = UI.h("div", "ui-evcal-grid");
    el._body.setAttribute("role", "grid");
    el._body.setAttribute("aria-label", p.label || UI.t("calendar.label"));
    el._live = UI.h("div", "ui-evcal-live");
    el._live.setAttribute("aria-live", "assertive");
    el._pop = UI.h("div", "ui-evcal-pop");
    el._pop.setAttribute("popover", "auto");
    el._pop.setAttribute("role", "dialog");
    el._pop.addEventListener("keydown", (ev) => evcPopoverKey(el, ev));
    el._pop.addEventListener("toggle", (ev) => {
      if (ev.newState === "closed") el._pop._more?.setAttribute("aria-expanded", "false");
    });
    el.append(evcHead(el), el._body, el._live, el._pop);
    el._body.addEventListener("keydown", (ev) => evcKey(el, ev));
    evcRender(el, null);
    return el;
  },
  update(el, prop, value, node) {
    const st = el._evc;
    if (prop === "events") {
      clearTimeout(el._settle);
      st.events = value;
    } else if (prop === "view") st.view = value;
    else if (prop === "day") st.focus = (value && calParse(value)) || st.focus;
    else if (prop === "first_day") st.first = value ?? 0;
    else if (!["max_events", "movable", "openable", "creatable", "label", "today"].includes(prop)) return false;
    el._body.setAttribute("aria-label", node.p.label || UI.t("calendar.label"));
    evcRender(el);
    return true;
  },
});
