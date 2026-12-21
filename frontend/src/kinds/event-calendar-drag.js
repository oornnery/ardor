// EventCalendar: dragging an event to another day with the pointer (the keyboard way is Alt+arrows, in event-calendar.js).

const EVC_DRAG_START = 4; // px of drag before the event leaves its place

const evcCellAt = (el, x, y) =>
  document.elementsFromPoint(x, y).find((n) => n.classList?.contains("ui-evcal-cell") && el.contains(n));

UI.evcPointer = (el, chip, down) => {
  if (down.button !== 0) return;
  el._dragged = false;
  let moving = false;
  let over = null;
  const move = (e) => {
    const dx = e.clientX - down.clientX;
    const dy = e.clientY - down.clientY;
    if (!moving && Math.hypot(dx, dy) < EVC_DRAG_START) return;
    if (!moving) {
      moving = el._dragged = true;
      chip.classList.add("dragging");
      el.classList.add("dragging-event");
    }
    chip.style.transform = `translate(${dx}px, ${dy}px)`;
    const cell = evcCellAt(el, e.clientX, e.clientY);
    if (cell === over) return;
    over?.classList.remove("drop");
    over = cell;
    over?.classList.add("drop");
  };
  const stop = (e) => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", stop);
    document.removeEventListener("pointercancel", stop);
    if (!moving) return;
    setTimeout(() => {
      el._dragged = false; // the click that ends the drag is ignored; a later Enter or click opens
    });
    over?.classList.remove("drop");
    chip.classList.remove("dragging");
    el.classList.remove("dragging-event");
    chip.style.transform = "";
    const to = e.type === "pointerup" && over?.dataset.iso;
    if (to && to !== chip.dataset.iso) {
      const days = Math.round((calParse(to) - calParse(chip.dataset.iso)) / 864e5);
      evcMoveBy(el, chip.dataset.id, chip.dataset.iso, days);
    }
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
};
