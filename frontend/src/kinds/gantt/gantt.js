// Gantt: bars over a time axis (components/gantt.py). Pointer and keys: edit.js.

const GANTT_ROW = 36; // px per row
const GANTT_BAR_PAD = 7; // px above and below a bar inside its row
const GANTT_DAY_PX = { day: 28, week: 14, month: 4 }; // px per day, by scale
const GANTT_MS = 86400000;
const GANTT_ELBOW = 8; // px a dependency runs straight out of a bar before it turns
const GANTT_SETTLE = 600; // ms until the chart is drawn again from Python's data, if it did not answer a change
const GANTT_PROPS = ["tasks", "start", "end", "scale", "first_day", "today", "editable", "openable"];

const ganttDay = (iso) => Math.round(Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) / GANTT_MS);
const ganttDate = (day) => new Date(day * GANTT_MS);
const ganttIso = (day) => ganttDate(day).toISOString().slice(0, 10);
const ganttFmt = (day, style) => UI.fmt.date(ganttIso(day), style); // days are UTC: the ISO text keeps them
const ganttMonthKey = (day) => ganttDate(day).getUTCFullYear() * 12 + ganttDate(day).getUTCMonth();
const ganttWeekend = (day) => [0, 6].includes(ganttDate(day).getUTCDay());

/** First and last day drawn: the range widened to whole weeks or months, as the scale asks. */
function ganttFrame(p) {
  let first = ganttDay(p.start);
  let last = ganttDay(p.end);
  const from = ganttDate(first);
  if (p.scale === "week") first -= (from.getUTCDay() - p.first_day + 7) % 7; // back to the start of the week
  if (p.scale === "month") first -= from.getUTCDate() - 1;
  if (p.scale === "week") last = first + Math.ceil((last - first + 1) / 7) * 7 - 1;
  if (p.scale === "month") {
    const to = ganttDate(last);
    last = ganttDay(new Date(Date.UTC(to.getUTCFullYear(), to.getUTCMonth() + 1, 0)).toISOString().slice(0, 10));
  }
  return { first, last, px: GANTT_DAY_PX[p.scale] };
}

// ---- header: two rows of cells, each as wide as the days it covers

function ganttSegments(frame, key, text) {
  const out = [];
  for (let day = frame.first; day <= frame.last; day++) {
    const k = key(day);
    if (out.at(-1)?.key === k) out.at(-1).days++;
    else out.push({ key: k, from: day, days: 1 });
  }
  return out.map((seg) => ({ ...seg, text: text(seg.from) }));
}

function ganttHeadRows(frame, scale) {
  const month = (day) => ganttFmt(day, "month_year");
  const week = (day) => Math.floor((day - frame.first) / 7);
  const rows = {
    day: [
      [ganttMonthKey, month],
      [(day) => day, (day) => String(ganttDate(day).getUTCDate())],
    ],
    week: [
      [ganttMonthKey, month],
      [week, (day) => ganttFmt(day, "day_month")],
    ],
    month: [
      [(day) => ganttDate(day).getUTCFullYear(), (day) => String(ganttDate(day).getUTCFullYear())],
      [ganttMonthKey, (day) => UI.locale.months_short[ganttDate(day).getUTCMonth()]],
    ],
  }[scale];
  return rows.map(([key, text]) => ganttSegments(frame, key, text));
}

function ganttHead(frame, scale) {
  return ganttHeadRows(frame, scale).map((segs, i) => {
    const row = UI.h("div", "ui-gantt-head-row");
    for (const seg of segs) {
      const cell = UI.h("div", "ui-gantt-cell", seg.text);
      cell.style.width = `${seg.days * frame.px}px`;
      if (scale === "day" && i === 1) cell.classList.add("day", ...(ganttWeekend(seg.from) ? ["weekend"] : []));
      row.append(cell);
    }
    return row;
  });
}

// ---- rows: group headers and the tasks of the groups that are open

function ganttRows(el) {
  const tasks = el._node.p.tasks;
  const rows = [];
  for (const group of new Set(tasks.map((t) => t.group ?? null))) {
    const own = tasks.filter((t) => (t.group ?? null) === group);
    if (group != null) rows.push({ group, count: own.length });
    if (!el._shut.has(group)) rows.push(...own.map((task) => ({ task })));
  }
  return rows;
}

function ganttLabel(el, row) {
  if (row.group == null) {
    const label = UI.h("div", "ui-gantt-label", row.task.title);
    label.dataset.task = row.task.id;
    label.title = row.task.title;
    if (el._node.p.openable) {
      label.classList.add("openable");
      label.addEventListener("click", () => UI.emit(el._node.id, "open", row.task.id));
    }
    return label;
  }
  const open = !el._shut.has(row.group);
  const btn = UI.h("button", "ui-gantt-group");
  btn.type = "button";
  btn.dataset.group = row.group;
  btn.setAttribute("aria-expanded", String(open));
  btn.append(UI.icon(UI.ICONS[open ? "down" : "right"], 14), UI.h("span", "ui-gantt-group-name", row.group));
  btn.append(UI.h("span", "ui-badge secondary", String(row.count)));
  btn.addEventListener("click", () => {
    el._shut[open ? "add" : "delete"](row.group);
    ganttRender(el);
  });
  return btn;
}

// ---- bars

const ganttSpan = (el, task) =>
  el._over?.id === task.id ? [el._over.start, el._over.end] : [ganttDay(task.start), ganttDay(task.end)];

/** Puts the bar on its days and says them in its label. */
function ganttPlace(el, bar, task, [start, end]) {
  const { first, px } = el._frame;
  bar.style.left = `${(start - first) * px}px`;
  bar.style.width = `${(end - start + 1) * px}px`;
  const done = task.progress == null ? "" : `, ${UI.t("gantt.done", { percent: Math.round(task.progress) })}`;
  const dates = UI.t("gantt.range", { start: ganttFmt(start, "medium"), end: ganttFmt(end, "medium") });
  bar.setAttribute("aria-label", `${task.title}, ${dates}${done}`);
}

function ganttBar(el, task, row) {
  const bar = UI.h("div", "ui-gantt-bar");
  bar.dataset.task = task.id;
  bar.setAttribute("role", "listitem");
  bar.setAttribute("aria-roledescription", UI.t("gantt.bar"));
  bar.tabIndex = -1;
  bar.style.top = `${row * GANTT_ROW + GANTT_BAR_PAD}px`;
  if (task.color) bar.style.setProperty("--bar", task.color);
  if (task.progress != null) {
    const fill = UI.h("div", "ui-gantt-fill");
    fill.style.width = `${task.progress}%`;
    bar.append(fill);
  }
  bar.append(UI.h("span", "ui-gantt-bar-text", task.title));
  if (el._node.p.editable) {
    for (const side of ["start", "end"]) {
      const grip = UI.h("span", `ui-gantt-grip ${side}`);
      grip.dataset.grip = side;
      bar.append(grip);
    }
    bar.classList.add("editable");
  }
  if (el._node.p.openable) bar.classList.add("openable");
  ganttPlace(el, bar, task, ganttSpan(el, task));
  UI.ganttEdit.wire(el, bar, task);
  return bar;
}

// ---- dependency arrows: from the end of a task to the start of the next one, with elbows

function ganttArrow(from, to) {
  const [x1, y1] = from;
  const [x2, y2] = to;
  const xa = x1 + GANTT_ELBOW;
  const ym = y1 + (y2 > y1 ? GANTT_ROW : -GANTT_ROW) / 2;
  return x2 - x1 >= 2 * GANTT_ELBOW
    ? `M${x1} ${y1}H${xa}V${y2}H${x2}`
    : `M${x1} ${y1}H${xa}V${ym}H${x2 - GANTT_ELBOW}V${y2}H${x2}`;
}

function ganttArrows(el) {
  const { first, px } = el._frame;
  const at = new Map(el._rows.flatMap((row, i) => (row.task ? [[row.task.id, [row.task, i]]] : [])));
  const lines = [];
  const heads = [];
  for (const [task, row] of at.values()) {
    for (const dep of task.depends || []) {
      const pre = at.get(dep);
      if (!pre) continue;
      const from = [(ganttSpan(el, pre[0])[1] + 1 - first) * px, (pre[1] + 0.5) * GANTT_ROW];
      const to = [(ganttSpan(el, task)[0] - first) * px, (row + 0.5) * GANTT_ROW];
      lines.push(ganttArrow(from, to));
      heads.push(`M${to[0]} ${to[1]}l-5 -3.5v7z`);
    }
  }
  const [line, head] = el._arrows.querySelectorAll("path");
  line.setAttribute("d", lines.join(""));
  head.setAttribute("d", heads.join(""));
}

// ---- drawing

function ganttShade(el, frame) {
  const box = document.createDocumentFragment();
  if (el._node.p.scale === "day") {
    for (let day = frame.first; day <= frame.last; day++) {
      if (!ganttWeekend(day)) continue;
      const band = UI.h("div", "ui-gantt-weekend");
      band.style.cssText = `left:${(day - frame.first) * frame.px}px;width:${frame.px}px`;
      box.append(band);
    }
  }
  const today = el._node.p.today ? ganttDay(el._node.p.today) : null;
  if (today != null && today >= frame.first && today <= frame.last) {
    const line = UI.h("div", "ui-gantt-today");
    line.style.left = `${(today - frame.first + 0.5) * frame.px}px`;
    box.append(line);
  }
  return box;
}

function ganttRender(el) {
  const p = el._node.p;
  const active = document.activeElement;
  const focused = el.contains(active) ? [active.closest("[data-task]")?.dataset.task, active.dataset.group] : [];
  const old = el._frame;
  el._frame = ganttFrame(p);
  el._rows = ganttRows(el);
  el._over = null;
  clearTimeout(el._settle);
  const { first, last, px } = el._frame;
  const width = (last - first + 1) * px;
  el._grid.style.setProperty("--gantt-width", `${width}px`);
  el._head.replaceChildren(...ganttHead(el._frame, p.scale));
  el._labels.replaceChildren(...el._rows.map((row) => ganttLabel(el, row)));
  el._chart.style.height = `${el._rows.length * GANTT_ROW}px`;
  const bars = el._rows.flatMap((row, i) => (row.task ? [ganttBar(el, row.task, i)] : []));
  el._chart.replaceChildren(ganttShade(el, el._frame), el._arrows, ...bars);
  el._arrows.setAttribute("width", width);
  el._arrows.setAttribute("height", el._rows.length * GANTT_ROW);
  ganttArrows(el);
  // a new scale keeps the day at the left edge where it was
  if (old && old.px !== px) el._scroll.scrollLeft = (old.first - first) * px + (el._scroll.scrollLeft * px) / old.px;
  const keep = bars.find((b) => b.dataset.task === focused[0]) ?? bars[0];
  if (keep) keep.tabIndex = 0;
  if (focused[0]) keep?.focus({ preventScroll: true });
  else if (focused[1]) el._labels.querySelector(`[data-group="${CSS.escape(focused[1])}"]`)?.focus();
}

function ganttSkeleton(node) {
  const el = UI.h("div", "ui-gantt");
  el._shut = new Set();
  el._node = node;
  const scroll = UI.h("div", "ui-gantt-scroll");
  const grid = UI.h("div", "ui-gantt-grid");
  const corner = UI.h("div", "ui-gantt-corner");
  const head = UI.h("div", "ui-gantt-head");
  const labels = UI.h("div", "ui-gantt-labels");
  const chart = UI.h("div", "ui-gantt-chart");
  const arrows = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  arrows.setAttribute("class", "ui-gantt-arrows");
  arrows.setAttribute("aria-hidden", "true");
  for (const part of ["line", "head"]) {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("class", part);
    arrows.append(path);
  }
  chart.setAttribute("role", "list");
  corner.textContent = UI.t("gantt.task");
  grid.append(corner, head, labels, chart);
  scroll.append(grid);
  el.append(scroll);
  grid.style.setProperty("--gantt-row", `${GANTT_ROW}px`);
  Object.assign(el, { _scroll: scroll, _grid: grid, _head: head, _labels: labels, _chart: chart, _arrows: arrows });
  return el;
}

UI.kind("gantt", {
  leaf: true,
  create(node) {
    const el = ganttSkeleton(node);
    el._chart.setAttribute("aria-label", node.p.label || UI.t("gantt.label"));
    ganttRender(el);
    return el;
  },
  update(el, prop) {
    if (prop === "label") el._chart.setAttribute("aria-label", el._node.p.label || UI.t("gantt.label"));
    else if (GANTT_PROPS.includes(prop)) ganttRender(el);
    else return false;
    return true;
  },
});

UI.gantt = {
  iso: ganttIso,
  day: ganttDay,
  span: ganttSpan,
  place: ganttPlace,
  arrows: ganttArrows,
  render: ganttRender,
  settle: GANTT_SETTLE,
};
