// Gantt editing: drag a bar or its edges, keys, click to open. Snaps to whole days.

const GANTT_DRAG_START = 3; // px of movement before a press becomes a drag

/** The new [start, end] when `mode` ("move", "start" or "end") changes by `days`; never outside the drawn range
 *  and never with the start after the end. */
function ganttShift(el, mode, [start, end], days) {
  const { first, last } = el._frame;
  if (mode === "move") {
    const by = Math.max(first - start, Math.min(last - end, days));
    return [start + by, end + by];
  }
  if (mode === "start") return [Math.max(first, Math.min(end, start + days)), end];
  return [start, Math.max(start, Math.min(last, end + days))];
}

function ganttCommit(el, id, [start, end]) {
  UI.emit(el._node.id, "change", [id, UI.gantt.iso(start), UI.gantt.iso(end)]);
  clearTimeout(el._settle);
  // if Python does not answer (a handler that refuses the change), draw what it sent last
  el._settle = setTimeout(() => UI.gantt.render(el), UI.gantt.settle);
}

function ganttPreview(el, bar, task, span) {
  el._over = { id: task.id, start: span[0], end: span[1] };
  UI.gantt.place(el, bar, task, span);
  UI.gantt.arrows(el);
}

function ganttPointer(el, bar, task, ev) {
  if (ev.button !== 0 || !el._node.p.editable) return;
  const from = [UI.gantt.day(task.start), UI.gantt.day(task.end)];
  const mode = ev.target.dataset.grip || "move";
  const drag = { x: ev.clientX, moved: false, span: from };
  bar.classList.add("dragging");
  const move = (e) => {
    const dx = e.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) < GANTT_DRAG_START) return;
    drag.moved = el._dragged = true;
    drag.span = ganttShift(el, mode, from, Math.round(dx / el._frame.px));
    ganttPreview(el, bar, task, drag.span);
  };
  const end = (e) => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", end);
    document.removeEventListener("pointercancel", end);
    bar.classList.remove("dragging");
    setTimeout(() => {
      el._dragged = false; // a drag also ends in a click: only a press that did not move opens
    });
    if (!drag.moved) return;
    if (e.type === "pointerup" && drag.span.some((day, i) => day !== from[i])) ganttCommit(el, task.id, drag.span);
    else UI.gantt.render(el);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", end);
  document.addEventListener("pointercancel", end);
}

function ganttKey(el, bar, task, ev) {
  const bars = [...el._chart.querySelectorAll(".ui-gantt-bar")];
  const at = bars.indexOf(bar);
  const arrow = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
  const go = { ArrowUp: at - 1, ArrowDown: at + 1, Home: 0, End: bars.length - 1 }[ev.key];
  if (ev.altKey && arrow && el._node.p.editable) {
    const from = [UI.gantt.day(task.start), UI.gantt.day(task.end)];
    const span = ganttShift(el, ev.shiftKey ? "end" : "move", from, arrow);
    if (span.some((day, i) => day !== from[i])) ganttCommit(el, task.id, span);
  } else if (go !== undefined) bars[Math.max(0, Math.min(bars.length - 1, go))].focus();
  else if (ev.key === "Escape" && el._over) UI.gantt.render(el);
  else if ((ev.key === "Enter" || ev.key === " ") && el._node.p.openable) UI.emit(el._node.id, "open", task.id);
  else return;
  ev.preventDefault();
}

/** Connects a bar: pointer drag, keys, click and the roving tab stop. */
function ganttWire(el, bar, task) {
  bar.addEventListener("pointerdown", (ev) => ganttPointer(el, bar, task, ev));
  bar.addEventListener("keydown", (ev) => ev.target === bar && ganttKey(el, bar, task, ev));
  bar.addEventListener("click", () => el._node.p.openable && !el._dragged && UI.emit(el._node.id, "open", task.id));
  bar.addEventListener("focus", () => {
    for (const b of el._chart.querySelectorAll(".ui-gantt-bar")) b.tabIndex = b === bar ? 0 : -1;
  });
}

UI.ganttEdit = { wire: ganttWire };
