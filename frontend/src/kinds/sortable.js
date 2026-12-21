// SortableList: dragging reorders (by pointer: native drag freezes Qt); on the keyboard, ↑/↓ on the handle move the item.

const SORT_SLOP = 4; // px before it becomes a drag

// The row follows the pointer and the neighbors make room; on release, the item goes where its middle stopped.
function sortableDrag(el, row, index, ev) {
  if (ev.button !== 0 || el._props.disabled || ev.target.closest(".ui-sortable-remove")) return;
  const rows = [...el._list.children];
  const boxes = rows.map((r) => r.getBoundingClientRect());
  const height = boxes[index].height;
  let to = index;
  let moved = false;
  const move = (e) => {
    const dy = e.clientY - ev.clientY;
    if (!moved && Math.abs(dy) < SORT_SLOP) return;
    if (!moved) {
      moved = true;
      row.setPointerCapture(ev.pointerId);
      row.classList.add("dragging");
      el._list.classList.add("reordering");
    }
    const mid = boxes[index].top + height / 2 + dy;
    to = boxes.filter((b, i) => i !== index && b.top + b.height / 2 < mid).length;
    row.style.transform = `translateY(${dy}px)`;
    rows.forEach((r, i) => {
      if (i === index) return;
      const shift = index < to && i > index && i <= to ? -height : to < index && i >= to && i < index ? height : 0;
      r.style.transform = shift ? `translateY(${shift}px)` : "";
    });
  };
  const end = (e) => {
    row.removeEventListener("pointermove", move);
    row.removeEventListener("pointerup", end);
    row.removeEventListener("pointercancel", end);
    el._list.classList.remove("reordering");
    row.classList.remove("dragging");
    for (const r of rows) r.style.transform = "";
    el._byPointer = true; // the row is under the pointer: giving the focus back must not scroll the page
    if (moved && e.type === "pointerup") sortableMove(el, index, to);
  };
  row.addEventListener("pointermove", move);
  row.addEventListener("pointerup", end);
  row.addEventListener("pointercancel", end);
}

function sortableLabel(el, value) {
  const opt = (el._props.options || []).find((o) => formSame(o.value, value));
  return opt ? opt.label : String(value);
}

function sortableEmit(el, next) {
  el._value = next;
  sortableRender(el);
  UI.emit(el._node.id, "change", next);
}

function sortableMove(el, from, to) {
  if (to < 0 || to >= el._value.length || from === to) return;
  const next = el._value.slice();
  next.splice(to, 0, next.splice(from, 1)[0]);
  sortableEmit(el, next);
}

function sortableRow(el, value, index) {
  const p = el._props;
  const label = sortableLabel(el, value);
  const row = UI.h("li", "ui-sortable-item");
  const grip = UI.h("button", "ui-sortable-grip");
  grip.type = "button";
  grip.disabled = !!p.disabled;
  grip._value = value;
  grip.setAttribute("aria-label", UI.t("sortable.grip", { label, at: index + 1, total: el._value.length }));
  grip.append(UI.icon(p.grip_icon, 14));
  grip.addEventListener("keydown", (ev) => {
    if (ev.key !== "ArrowUp" && ev.key !== "ArrowDown") return;
    ev.preventDefault();
    el._byPointer = false; // by keyboard the page follows the item
    sortableMove(el, index, index + (ev.key === "ArrowUp" ? -1 : 1));
  });
  const remove = UI.glyph("button", "ui-sortable-remove", "x", 14);
  remove.type = "button";
  remove.disabled = !!p.disabled;
  remove.setAttribute("aria-label", UI.t("common.remove_item", { label }));
  remove.addEventListener("click", () =>
    sortableEmit(
      el,
      el._value.filter((_, i) => i !== index),
    ),
  );
  row.append(grip, UI.h("span", "ui-sortable-index", String(index + 1)), UI.h("span", "ui-sortable-text", label));
  row.append(remove);
  row.addEventListener("pointerdown", (ev) => sortableDrag(el, row, index, ev));
  return row;
}

function sortableRender(el) {
  const p = el._props;
  // redrawing swaps the buttons: the focused handle regains focus on the same item, wherever it is now
  const grip = document.activeElement?.closest(".ui-sortable-grip");
  const held = grip && el._list.contains(grip) ? grip._value : undefined;
  el._list.replaceChildren(...el._value.map((value, i) => sortableRow(el, value, i)));
  if (held !== undefined) {
    const at = el._value.findIndex((v) => formSame(v, held));
    el._list.children[at]?.querySelector(".ui-sortable-grip")?.focus({ preventScroll: !!el._byPointer });
  }
  const rest = (p.options || []).filter((o) => !el._value.some((v) => formSame(v, o.value)));
  el._extra.replaceChildren();
  el._extra.hidden = !rest.length;
  if (rest.length) el._extra.append(UI.h("span", "ui-sortable-extra-label", UI.t("sortable.not_in_list")));
  for (const opt of rest) {
    const add = UI.h("button", "ui-sortable-add");
    add.type = "button";
    add.disabled = !!p.disabled;
    add.setAttribute("aria-label", UI.t("common.add_item", { label: opt.label }));
    add.append(UI.icon(p.plus_icon, 12), opt.label);
    add.addEventListener("click", () => sortableEmit(el, [...el._value, opt.value]));
    el._extra.append(add);
  }
}

UI.kind("sortable-list", {
  leaf: true,
  create(node) {
    const p = node.p;
    const box = UI.h("div", "ui-sortable");
    const list = UI.h("ol", "ui-sortable-list");
    if (p.label) list.setAttribute("aria-label", p.label);
    const extra = UI.h("div", "ui-sortable-extra");
    box.append(list, extra);
    const wrap = UI.field(node, box);
    Object.assign(wrap, { _list: list, _extra: extra, _props: p, _value: (p.value || []).slice() });
    sortableRender(wrap);
    return wrap;
  },
  update(el, prop, _value, node) {
    if (prop !== "value" && prop !== "options") return false;
    el._props = node.p;
    el._value = (node.p.value || []).slice();
    sortableRender(el);
    return true;
  },
});
