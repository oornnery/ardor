// Calendário (o mês em grade, como o do shadcn) e o DatePicker que o abre num popover.

const CAL_WEEKDAYS = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];
const CAL_MONTH = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric" });
const CAL_LONG = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "long", year: "numeric" });
const CAL_SHORT = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "short", year: "numeric" });

function calIso(d) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function calParse(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : null;
}

function calAddDays(d, n) {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
}

function calAddMonths(d, n) {
  // dia 31 + 1 mês cai no último dia do mês seguinte, não no dia 3 do outro
  const last = new Date(d.getFullYear(), d.getMonth() + n + 1, 0).getDate();
  return new Date(d.getFullYear(), d.getMonth() + n, Math.min(d.getDate(), last));
}

function calCapital(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** Monta o calendário. `onPick(iso)` recebe o dia escolhido; `el._cal` troca valor, limites e foco. */
function buildCalendar({ value, min, max, disabled, onPick }) {
  const st = { value: value || "", min: min || "", max: max || "", disabled: !!disabled };
  st.focus = calParse(st.value) || new Date();
  const el = UI.h("div", "ui-calendar");
  const head = UI.h("div", "ui-calendar-head");
  const prev = UI.glyph("button", "ui-calendar-nav", "left");
  const next = UI.glyph("button", "ui-calendar-nav", "right");
  const caption = UI.h("div", "ui-calendar-caption");
  caption.setAttribute("aria-live", "polite");
  prev.type = next.type = "button";
  prev.setAttribute("aria-label", "Mês anterior");
  next.setAttribute("aria-label", "Próximo mês");
  head.append(prev, caption, next);
  const grid = UI.h("table", "ui-calendar-grid");
  grid.setAttribute("role", "grid");
  el.append(head, grid);

  const outOfRange = (iso) => st.disabled || (st.min && iso < st.min) || (st.max && iso > st.max);
  const render = () => {
    const first = new Date(st.focus.getFullYear(), st.focus.getMonth(), 1);
    caption.textContent = calCapital(CAL_MONTH.format(first));
    grid.setAttribute("aria-label", caption.textContent);
    grid.replaceChildren(calHead(), calBody(first, st, outOfRange, onPick));
  };
  const move = (date) => {
    st.focus = date;
    render();
    grid.querySelector("[tabindex='0']")?.focus();
  };
  prev.addEventListener("click", () => {
    st.focus = calAddMonths(st.focus, -1);
    render();
  });
  next.addEventListener("click", () => {
    st.focus = calAddMonths(st.focus, 1);
    render();
  });
  grid.addEventListener("keydown", (ev) => calKey(ev, st, move, outOfRange, onPick));
  el._cal = {
    set(v) {
      st.value = v || "";
      st.focus = calParse(st.value) || st.focus;
      render();
    },
    setLimits(lo, hi, off) {
      Object.assign(st, { min: lo || "", max: hi || "", disabled: !!off });
      render();
    },
    focus: () => grid.querySelector("[tabindex='0']")?.focus(),
  };
  render();
  return el;
}

function calHead() {
  const thead = UI.h("thead");
  const row = UI.h("tr");
  for (const day of CAL_WEEKDAYS) {
    const th = UI.h("th", "ui-calendar-weekday", day);
    th.scope = "col";
    row.append(th);
  }
  thead.append(row);
  return thead;
}

function calBody(first, st, outOfRange, onPick) {
  const tbody = UI.h("tbody");
  const today = calIso(new Date());
  const focus = calIso(st.focus);
  const start = calAddDays(first, -first.getDay());
  const weeks = Math.ceil((first.getDay() + new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()) / 7);
  for (let w = 0; w < weeks; w++) {
    const row = UI.h("tr");
    for (let d = 0; d < 7; d++) {
      const date = calAddDays(start, w * 7 + d);
      const iso = calIso(date);
      const cell = UI.h("td");
      cell.setAttribute("role", "gridcell");
      const btn = UI.h("button", "ui-calendar-day", String(date.getDate()));
      btn.type = "button";
      btn.dataset.iso = iso;
      btn.tabIndex = iso === focus ? 0 : -1;
      btn.disabled = !!outOfRange(iso);
      btn.setAttribute("aria-label", CAL_LONG.format(date));
      btn.classList.toggle("outside", date.getMonth() !== first.getMonth());
      btn.classList.toggle("today", iso === today);
      btn.classList.toggle("selected", iso === st.value);
      cell.setAttribute("aria-selected", String(iso === st.value));
      if (iso === today) btn.setAttribute("aria-current", "date");
      btn.addEventListener("click", () => {
        st.value = iso;
        st.focus = date;
        onPick(iso);
      });
      cell.append(btn);
      row.append(cell);
    }
    tbody.append(row);
  }
  return tbody;
}

const CAL_STEPS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };

function calKey(ev, st, move, outOfRange, onPick) {
  const f = st.focus;
  let date = null;
  if (ev.key in CAL_STEPS) date = calAddDays(f, CAL_STEPS[ev.key]);
  else if (ev.key === "PageUp") date = calAddMonths(f, ev.shiftKey ? -12 : -1);
  else if (ev.key === "PageDown") date = calAddMonths(f, ev.shiftKey ? 12 : 1);
  else if (ev.key === "Home") date = calAddDays(f, -f.getDay());
  else if (ev.key === "End") date = calAddDays(f, 6 - f.getDay());
  else if (ev.key === "Enter" || ev.key === " ") {
    ev.preventDefault();
    const iso = calIso(f);
    if (outOfRange(iso)) return;
    st.value = iso;
    onPick(iso);
    return;
  } else return;
  ev.preventDefault();
  move(date);
}

UI.kind("calendar", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = buildCalendar({
      value: p.value,
      min: p.min,
      max: p.max,
      disabled: p.disabled,
      onPick: (iso) => {
        el._cal.set(iso);
        el._cal.focus();
        UI.emit(el._node.id, "change", iso);
      },
    });
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "value") el._cal.set(node.p.value);
    else if (["min", "max", "disabled"].includes(prop)) el._cal.setLimits(node.p.min, node.p.max, node.p.disabled);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- DatePicker

function datepickerLabel(dp, p) {
  const date = calParse(p.value);
  const text = date ? CAL_SHORT.format(date) : p.placeholder || "Escolha uma data";
  dp.text.textContent = text;
  dp.trigger.classList.toggle("empty", !date);
  dp.trigger.setAttribute("aria-label", p.label ? `${p.label}: ${text}` : text);
}

UI.kind("datepicker", {
  leaf: true,
  create(node) {
    const p = node.p;
    const trigger = UI.h("button", "ui-button outline md ui-datepicker-trigger");
    trigger.type = "button";
    trigger.disabled = !!p.disabled;
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-expanded", "false");
    const text = UI.h("span", "ui-datepicker-value");
    if (p.calendar_icon) trigger.append(UI.icon(p.calendar_icon, 16));
    trigger.append(text);
    const panel = UI.h("div", "ui-datepicker-panel");
    panel.id = `ui-datepicker-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "Escolher data");
    trigger.setAttribute("aria-controls", panel.id);
    trigger.setAttribute("popovertarget", panel.id);
    const box = UI.h("div", "ui-datepicker");
    const wrap = UI.field(node, trigger);
    wrap.replaceChild(box, trigger);
    const cal = buildCalendar({
      value: p.value,
      min: p.min,
      max: p.max,
      onPick: (iso) => {
        panel.hidePopover();
        trigger.focus();
        datepickerLabel(wrap._dp, { ...wrap._node.p, value: iso });
        UI.emit(wrap._node.id, "change", iso);
      },
    });
    panel.append(cal);
    box.append(trigger, panel);
    wrap._dp = { trigger, text, cal };
    datepickerLabel(wrap._dp, p);
    panel.addEventListener("toggle", (ev) => {
      const isOpen = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(isOpen));
      if (!isOpen) return;
      cal._cal.set(wrap._node.p.value);
      positionPanel(panel, trigger);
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
    if (prop === "value" || prop === "placeholder" || prop === "label") datepickerLabel(el._dp, p);
    else if (prop === "min" || prop === "max") el._dp.cal._cal.setLimits(p.min, p.max, false);
    else if (prop === "disabled") el._dp.trigger.disabled = !!p.disabled;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, p);
    else return false;
    return true;
  },
});
