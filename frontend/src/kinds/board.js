// Boards: Kanban (draggable cards) and Tour (step by step over the page).

const KANBAN_START = 4; // px of drag before the card leaves its place
const KANBAN_SETTLE = 600; // ms until the board is rebuilt from Python's data, if it did not answer the move

const kanbanFind = (cols, id) => {
  for (const [ci, col] of cols.entries()) {
    const ki = col.cards.findIndex((card) => card.id === id);
    if (ki >= 0) return [ci, ki];
  }
  return [-1, -1];
};

const kanbanCopy = (cols) => cols.map((col) => ({ ...col, cards: col.cards.slice() }));

function kanbanSay(el, text) {
  el._live.textContent = "";
  // text equal to the previous one is only read again if the node changes
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

function kanbanCardEl(el, card) {
  const p = el._node.p;
  const box = UI.h("div", "ui-kanban-card");
  box.dataset.card = card.id;
  box.setAttribute("role", "listitem");
  box.tabIndex = 0;
  const head = UI.h("div", "ui-kanban-card-head");
  head.append(UI.h("span", "ui-kanban-card-title", card.title));
  if (p.movable) {
    const grip = UI.icon(p.grip_icon, 14);
    grip.classList.add("ui-kanban-grip");
    grip.setAttribute("aria-hidden", "true");
    head.append(grip);
  }
  box.append(head);
  if (card.description) box.append(UI.h("p", "ui-kanban-card-text", card.description));
  if (card.badge) box.append(UI.h("span", `ui-badge ${card.tone || "secondary"}`, card.badge));
  if (p.movable) {
    box.setAttribute("aria-roledescription", UI.t("board.draggable"));
    box.addEventListener("pointerdown", (ev) => kanbanPointer(el, box, ev));
  }
  if (p.openable) {
    box.classList.add("openable");
    // a drag also ends in a click: only a press that did not move opens
    box.addEventListener("click", () => !el._dragged && UI.emit(el._node.id, "open", card.id));
  }
  box.addEventListener("keydown", (ev) => kanbanKey(el, box, ev));
  return box;
}

function kanbanAddEl(el, col) {
  const add = UI.h("button", "ui-kanban-add");
  add.type = "button";
  add.append(UI.icon(el._node.p.add_icon, 14), UI.h("span", "", UI.t("common.new")));
  add.addEventListener("click", () => UI.emit(el._node.id, "add", col.id));
  return add;
}

function kanbanRender(el) {
  const grabbed = el._grab?.id;
  const focused = grabbed ?? document.activeElement?.closest?.(".ui-kanban-card")?.dataset.card;
  el._rendering = true;
  el.classList.remove("reordering");
  el._board.replaceChildren(
    ...el._cols.map((col) => {
      const sec = UI.h("section", "ui-kanban-col");
      sec.dataset.col = col.id;
      sec.setAttribute("aria-label", col.title);
      const head = UI.h("div", "ui-kanban-head");
      head.append(
        UI.h("h3", "ui-kanban-title", col.title),
        UI.h("span", "ui-badge secondary", String(col.cards.length)),
      );
      const list = UI.h("div", "ui-kanban-list");
      list.setAttribute("role", "list");
      list.setAttribute("aria-label", col.title);
      list.append(...col.cards.map((card) => kanbanCardEl(el, card)));
      if (!col.cards.length) list.append(UI.h("div", "ui-kanban-empty", UI.t("board.empty")));
      sec.append(head, list);
      if (el._node.p.addable) sec.append(kanbanAddEl(el, col));
      return sec;
    }),
  );
  for (const card of el._board.querySelectorAll(".ui-kanban-card")) {
    card.classList.toggle("grabbed", card.dataset.card === grabbed);
  }
  // dropped with the mouse: the card is already under the pointer, focusing must not scroll the page
  if (focused) el._board.querySelector(`[data-card="${CSS.escape(focused)}"]`)?.focus({ preventScroll: !grabbed });
  el._rendering = false;
}

// If Python did not answer the move (a handler that ignores it), go back to what it sent last.
function kanbanSettle(el) {
  clearTimeout(el._settle);
  el._settle = setTimeout(() => {
    el._cols = kanbanCopy(el._node.p.columns);
    kanbanRender(el);
  }, KANBAN_SETTLE);
}

function kanbanEmit(el, id, ci, ki) {
  UI.emit(el._node.id, "move", [id, el._cols[ci].id, ki]);
  kanbanSettle(el);
}

// ---- keyboard: Space picks up and drops, arrows move, Esc cancels

function kanbanHolds(el, card, [ci, ki]) {
  const col = el._cols[ci];
  return UI.t("board.holds", { title: card.title, at: ki + 1, total: col.cards.length, column: col.title });
}

function kanbanGrabMove(el, key) {
  const g = el._grab;
  const [ci, ki] = kanbanFind(el._cols, g.id);
  const vertical = key === "ArrowUp" || key === "ArrowDown";
  const dc = key === "ArrowLeft" ? -1 : key === "ArrowRight" ? 1 : 0;
  const nc = vertical ? ci : ci + dc;
  if (nc < 0 || nc >= el._cols.length) return;
  const room = el._cols[nc].cards.length - (nc === ci ? 1 : 0);
  const nk = Math.max(0, Math.min(vertical ? ki + (key === "ArrowUp" ? -1 : 1) : ki, room));
  if (nc === ci && nk === ki) return;
  const [card] = el._cols[ci].cards.splice(ki, 1);
  el._cols[nc].cards.splice(nk, 0, card);
  kanbanRender(el);
  kanbanSay(el, kanbanHolds(el, card, [nc, nk]));
}

function kanbanDrop(el, cancel) {
  const g = el._grab;
  el._grab = null;
  const [ci, ki] = kanbanFind(el._cols, g.id);
  const card = el._cols[ci].cards[ki];
  if (cancel || (ci === g.from[0] && ki === g.from[1])) {
    el._cols = kanbanCopy(el._node.p.columns);
    kanbanRender(el);
    kanbanSay(el, UI.t(cancel ? "board.move_cancelled" : "board.not_moved", { title: card.title }));
    return;
  }
  kanbanRender(el);
  kanbanSay(el, `${kanbanHolds(el, card, [ci, ki])} Dropped.`);
  kanbanEmit(el, g.id, ci, ki);
}

function kanbanFocusNear(el, card, key) {
  const cards = [...card.parentElement.querySelectorAll(".ui-kanban-card")];
  const at = cards.indexOf(card);
  if (key === "ArrowUp" || key === "ArrowDown") cards[at + (key === "ArrowUp" ? -1 : 1)]?.focus();
  else {
    const cols = [...el._board.querySelectorAll(".ui-kanban-col")];
    const next = cols[cols.indexOf(card.closest(".ui-kanban-col")) + (key === "ArrowLeft" ? -1 : 1)];
    const there = next?.querySelectorAll(".ui-kanban-card");
    there?.[Math.min(at, there.length - 1)]?.focus();
  }
}

function kanbanKey(el, card, ev) {
  if (ev.target !== card) return;
  const id = card.dataset.card;
  const arrow = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(ev.key);
  const movable = el._node.p.movable;
  if (!el._grab) {
    if (ev.key === "Enter" && el._node.p.openable) {
      ev.preventDefault();
      UI.emit(el._node.id, "open", id);
    } else if (movable && (ev.key === " " || ev.key === "Enter")) {
      ev.preventDefault();
      const at = kanbanFind(el._cols, id);
      el._grab = { id, from: at };
      card.classList.add("grabbed");
      kanbanSay(el, UI.t("board.picked_up", { holds: kanbanHolds(el, el._cols[at[0]].cards[at[1]], at) }));
    } else if (arrow) {
      ev.preventDefault();
      kanbanFocusNear(el, card, ev.key);
    }
    return;
  }
  if (arrow) kanbanGrabMove(el, ev.key);
  else if (ev.key === " " || ev.key === "Enter") kanbanDrop(el, false);
  else if (ev.key === "Escape") {
    ev.stopPropagation(); // does not close the surrounding dialog
    kanbanDrop(el, true);
  } else return;
  ev.preventDefault();
}

// ---- pointer: the card follows the mouse; the neighbors make room (without native drag, which freezes Qt)

function kanbanPointer(el, card, ev) {
  if (ev.button !== 0 || el._grab) return;
  const cols = [...el._board.querySelectorAll(".ui-kanban-col")];
  const lists = cols.map((c) => c.querySelector(".ui-kanban-list"));
  const rects = cols.map((c) => c.getBoundingClientRect());
  const items = lists.map((l) => [...l.querySelectorAll(".ui-kanban-card")]);
  const boxes = new Map(items.flat().map((c) => [c, c.getBoundingClientRect()]));
  const from = [lists.indexOf(card.parentElement), items[lists.indexOf(card.parentElement)].indexOf(card)];
  const me = boxes.get(card);
  const step = me.height + (Number.parseFloat(getComputedStyle(lists[0]).rowGap) || 0);
  const shifts = new Map();
  let to = from;
  let moving = false;
  el._dragged = false;
  let last = ev;
  const move = (e) => {
    if (e.type === "scroll") e = last;
    last = e;
    // the page scrolled mid-drag: boxes were measured at the start, so subtract how far the board moved
    const now = cols[0].getBoundingClientRect();
    const dx = e.clientX - ev.clientX - (now.left - rects[0].left);
    const dy = e.clientY - ev.clientY - (now.top - rects[0].top);
    if (!moving && Math.hypot(dx, dy) < KANBAN_START) return;
    if (!moving) {
      moving = true;
      el._dragged = true;
      el.classList.add("reordering");
      card.classList.add("dragging");
    }
    card.style.transform = `translate(${dx}px, ${dy}px) rotate(1.5deg)`;
    const cx = me.left + me.width / 2 + dx;
    const cy = me.top + me.height / 2 + dy;
    const over = rects.findIndex((r) => cx >= r.left && cx < r.right);
    const ci = over < 0 ? (cx < rects[0].left ? 0 : rects.length - 1) : over;
    const others = items[ci].filter((c) => c !== card);
    to = [ci, others.filter((c) => cy > boxes.get(c).top + boxes.get(c).height / 2).length];
    cols.forEach((col, k) => {
      col.classList.toggle("over", k === ci && k !== from[0]);
    });
    items.forEach((cards, k) => {
      cards.forEach((c, j) => {
        if (c === card) return;
        const kk = items[k].filter((x) => x !== card).indexOf(c);
        const shift = (k === from[0] && j > from[1] ? -step : 0) + (k === to[0] && kk >= to[1] ? step : 0);
        shifts.set(c, shift);
        c.style.transform = shift ? `translateY(${shift}px)` : "";
      });
    });
  };
  const stop = (e) => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("scroll", move, true);
    document.removeEventListener("pointerup", stop);
    document.removeEventListener("pointercancel", stop);
    if (!moving) return;
    for (const c of cols) c.classList.remove("over");
    const changed = e.type === "pointerup" && (to[0] !== from[0] || to[1] !== from[1]);
    if (!changed) {
      for (const c of items.flat()) c.style.transform = "";
      card.addEventListener("transitionend", () => el.classList.remove("reordering"), { once: true });
      card.classList.remove("dragging");
      return;
    }
    // snaps into the new place and waits for Python to send the board in the new order
    const others = items[to[0]].filter((c) => c !== card);
    const list = lists[to[0]].getBoundingClientRect();
    const now = cols[0].getBoundingClientRect(); // the boxes are the ones from the start: subtract what the page scrolled
    const left = list.left - (now.left - rects[0].left);
    const prev = others[to[1] - 1];
    const top = prev
      ? boxes.get(prev).bottom + (shifts.get(prev) || 0) + step - me.height
      : list.top - (now.top - rects[0].top);
    card.classList.add("settling");
    card.style.transform = `translate(${left - me.left}px, ${top - me.top}px)`;
    kanbanEmit(el, card.dataset.card, to[0], to[1]);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("scroll", move, true);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

UI.kind("kanban", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-kanban");
    const board = UI.h("div", "ui-kanban-board");
    board.setAttribute("role", "group");
    if (node.p.label) board.setAttribute("aria-label", node.p.label);
    const live = UI.h("div", "ui-kanban-live");
    live.setAttribute("aria-live", "assertive");
    live.setAttribute("aria-atomic", "true");
    el.append(board, live);
    Object.assign(el, { _board: board, _live: live, _cols: kanbanCopy(node.p.columns), _grab: null });
    el._node = node; // the first draw already needs the node (the core restores it later)
    kanbanRender(el);
    // focus leaves with a card picked up: drops it back in place
    el.addEventListener("focusout", (ev) => {
      if (el._grab && !el._rendering && ev.relatedTarget?.dataset?.card !== el._grab.id) kanbanDrop(el, true);
    });
    return el;
  },
  update(el, prop) {
    if (prop !== "columns") return false;
    clearTimeout(el._settle);
    el._grab = null;
    el._cols = kanbanCopy(el._node.p.columns);
    kanbanRender(el);
    return true;
  },
});

// ---------------------------------------------------------------- Tour

const TOUR_PAD = 6; // px of slack of the cutout around the target
const TOUR_GAP = 14; // px between the target and the bubble

function tourTarget(name) {
  return document.getElementById(name) || document.querySelector(`[data-key="${CSS.escape(name)}"]`);
}

function tourButton(label, variant, onClick) {
  const btn = UI.h("button", `ui-button ${variant} sm`, label);
  btn.type = "button";
  btn.addEventListener("click", onClick);
  return btn;
}

function tourPlace(el) {
  if (!el.isConnected || !el.matches(":popover-open")) return;
  const { _card: card, _spot: spot, _target: target } = el;
  const rect = target?.isConnected ? target.getBoundingClientRect() : null;
  el.classList.toggle("no-target", !rect);
  if (!rect) {
    card.style.left = `${Math.max(8, (window.innerWidth - card.offsetWidth) / 2)}px`;
    card.style.top = `${Math.max(8, (window.innerHeight - card.offsetHeight) / 3)}px`;
    return;
  }
  Object.assign(spot.style, {
    left: `${rect.left - TOUR_PAD}px`,
    top: `${rect.top - TOUR_PAD}px`,
    width: `${rect.width + 2 * TOUR_PAD}px`,
    height: `${rect.height + 2 * TOUR_PAD}px`,
  });
  positionPanel(card, target, { side: el._step.side, align: "center", gap: TOUR_GAP });
}

function tourCard(el, step, at, total) {
  const id = el._node.id;
  const title = UI.h("h2", "ui-tour-title", step.title);
  title.id = `ui-tour-${id}-title`;
  const text = UI.h("p", "ui-tour-text", step.text);
  text.id = `ui-tour-${id}-text`;
  text.hidden = !step.text;
  const last = at === total - 1;
  const skip = tourButton(UI.t("tour.skip"), "ghost", () => UI.emit(id, "close"));
  skip.hidden = last;
  const back = tourButton(UI.t("tour.back"), "outline", () => UI.emit(id, "step", at - 1));
  back.hidden = at === 0;
  const next = tourButton(last ? UI.t("tour.finish") : UI.t("common.next"), "default", () =>
    last ? UI.emit(id, "close") : UI.emit(id, "step", at + 1),
  );
  next.dataset.primary = "";
  const foot = UI.h("div", "ui-tour-foot");
  foot.append(UI.h("span", "ui-tour-count", UI.t("common.n_of", { n: at + 1, total })), UI.h("div", "ui-tour-actions"));
  foot.lastChild.append(skip, back, next);
  el._card.replaceChildren(title, text, foot);
  el._card.setAttribute("aria-labelledby", title.id);
  el._card.setAttribute("aria-describedby", text.id);
  return next;
}

function tourKey(el, ev) {
  const id = el._node.id;
  const at = el._node.p.step;
  if (ev.key === "Escape") UI.emit(id, "close");
  else if (ev.key === "ArrowRight" && at < el._node.p.steps.length - 1) UI.emit(id, "step", at + 1);
  else if (ev.key === "ArrowLeft" && at > 0) UI.emit(id, "step", at - 1);
  else if (ev.key === "Tab") {
    const btns = [...el._card.querySelectorAll("button:not([hidden])")];
    const edge = ev.shiftKey ? btns[0] : btns.at(-1);
    if (document.activeElement === edge || !el._card.contains(document.activeElement)) {
      btns[ev.shiftKey ? btns.length - 1 : 0].focus();
    } else return;
  } else return;
  ev.preventDefault();
  ev.stopPropagation();
}

function tourOpen(el) {
  const p = el._node.p;
  const step = p.steps[p.step];
  el._step = step;
  el._target = tourTarget(step.target);
  const next = tourCard(el, step, p.step, p.steps.length);
  if (!el.matches(":popover-open")) {
    el._prev = document.activeElement;
    el.showPopover();
    // removed from the tree with the tour open: the first resize/scroll/focus drops the listeners
    el._watch = () => (el.isConnected ? requestAnimationFrame(() => tourPlace(el)) : tourClose(el));
    window.addEventListener("resize", el._watch);
    window.addEventListener("scroll", el._watch, true);
    document.addEventListener("focusin", el._trap);
    document.addEventListener("keydown", el._key); // a click on the backdrop moves focus to body: the keyboard still works
  }
  el._target?.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
  tourPlace(el);
  next.focus();
}

function tourClose(el) {
  if (!el.matches(":popover-open") && el._watch === undefined) return;
  if (el.matches(":popover-open")) el.hidePopover();
  window.removeEventListener("resize", el._watch);
  window.removeEventListener("scroll", el._watch, true);
  document.removeEventListener("focusin", el._trap);
  document.removeEventListener("keydown", el._key);
  el._watch = undefined;
  if (el._prev?.isConnected) el._prev.focus();
}

function tourSync(el) {
  if (Number.isInteger(el._node.p.step)) tourOpen(el);
  else tourClose(el);
}

UI.kind("tour", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-tour");
    el.setAttribute("popover", "manual");
    const spot = UI.h("div", "ui-tour-spot");
    const card = UI.h("div", "ui-tour-card");
    card.setAttribute("role", "dialog");
    card.setAttribute("aria-modal", "true");
    el.append(spot, card);
    el._node = node;
    Object.assign(el, { _spot: spot, _card: card });
    // focus that escapes the bubble (click on the backdrop, Tab) returns to it
    el._trap = (ev) => {
      if (!el.isConnected) tourClose(el);
      else if (!card.contains(ev.target)) card.querySelector("[data-primary]")?.focus();
    };
    el._key = (ev) => (el.isConnected ? tourKey(el, ev) : tourClose(el));
    // opened by the app: waits to enter the page (showPopover needs a connected element)
    requestAnimationFrame(() => el.isConnected && tourSync(el));
    return el;
  },
  update(el, prop) {
    if (prop !== "step" && prop !== "steps") return false;
    tourSync(el);
    return true;
  },
});
