// Moving an item between containers, nested ones included, by pointer and keyboard: used by Sortable and FlowSteps.
//
// A container is a `.ui-sort` with `_sort = { group, label, say(text), drop(id, target, place) }`; its items are its
// `.ui-sort-item` children, each with `data-item` and a grip from `sortGrip`. While something is held nothing changes
// place: a line shows where it would go. `drop` tells the owner, and the item moves when the new order arrives.

const SORT_SETTLE = 600; // ms to wait for the new order before saying that nothing moved
const SORT_ARROWS = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"];
const sortLine = UI.h("div", "ui-sort-line");
let sortHeld = null; // picked up by keyboard: { item, spot }

const sortHome = (item) => item.parentElement.closest(".ui-sort");
const sortItems = (list) => [...list.children].filter((c) => c.classList.contains("ui-sort-item"));

/** What to call an item: what its owner says, or the first text in it. */
function sortTitle(item) {
  if (item._title) return item._title;
  const texts = document.createTreeWalker(item, NodeFilter.SHOW_TEXT);
  while (texts.nextNode()) if (texts.currentNode.data.trim()) return texts.currentNode.data.trim().slice(0, 80);
  return item.dataset.item;
}

/** The containers that exchange items with `list`, in page order. */
function sortLists(list) {
  const { group } = list._sort;
  if (group == null) return [list];
  return [...document.querySelectorAll(".ui-sort")].filter((l) => l._sort.group === group && l.offsetParent);
}

/** A place: position `index` in `list`, among `items`, the ones there besides `item`. */
const sortSpot = (item, list, index) => ({ list, index, items: sortItems(list).filter((i) => i !== item) });

function sortOwn(item) {
  const list = sortHome(item);
  return sortSpot(item, list, sortItems(list).indexOf(item));
}

const sortSame = (a, b) => a.list === b.list && a.index === b.index;

/** Every place `item` may go, in reading order: before an item, inside it if it holds containers, then after it. */
function sortSpots(item) {
  const lists = sortLists(sortHome(item)).filter((l) => !item.contains(l));
  const spots = [];
  const visit = (within) => {
    const inside = lists.filter((l) => l !== within && within.contains(l));
    for (const list of inside.filter((l) => !inside.some((m) => m !== l && m.contains(l)))) {
      const { items } = sortSpot(item, list, 0);
      items.forEach((other, index) => {
        spots.push({ list, items, index });
        visit(other);
      });
      spots.push({ list, items, index: items.length });
    }
  };
  visit(document.body);
  return spots;
}

function sortShow(spot) {
  sortLine.remove();
  document.querySelector(".ui-sort.over")?.classList.remove("over");
  if (!spot) return;
  const { list, items, index } = spot;
  if (!items.length) return list.classList.add("over"); // an empty container lights up whole
  const half = (Number.parseFloat(getComputedStyle(list).rowGap) || 0) / 2;
  const next = items[index]?.getBoundingClientRect();
  const y = next ? next.top - half : items[index - 1].getBoundingClientRect().bottom + half;
  sortLine.style.top = `${y - list.getBoundingClientRect().top}px`;
  list.append(sortLine);
}

// ---------------------------------------------------------------- drop

function sortHolds(item, { list, items, index }) {
  const said = { title: sortTitle(item), at: index + 1, total: items.length + 1, list: list._sort.label };
  return UI.t(said.list ? "sortable.holds_in" : "sortable.holds", said);
}

/** Where item `id` is now, among the containers of `list`: the item and a text to compare. */
function sortFind(list, id) {
  const lists = sortLists(list);
  for (const [at, l] of lists.entries()) {
    const index = sortItems(l).findIndex((i) => i.dataset.item === id);
    if (index >= 0) return { item: sortItems(l)[index], where: `${at}:${index}` };
  }
  return {};
}

function sortDrop(item, { list, items, index }, byKey) {
  const id = item.dataset.item;
  const title = sortTitle(item);
  const { where } = sortFind(list, id);
  const until = performance.now() + SORT_SETTLE;
  // the item comes back as another element: the grip gets the focus again and the place it really has is said
  const settle = () => {
    const now = sortFind(list, id);
    const moved = now.item && now.where !== where;
    if (!moved && performance.now() < until) return requestAnimationFrame(settle);
    if (document.activeElement === document.body)
      now.item?.querySelector(".ui-sort-grip").focus({ preventScroll: !byKey });
    const text = moved ? UI.t("board.dropped", { holds: sortHolds(now.item, sortOwn(now.item)) }) : null;
    (now.item ? sortHome(now.item) : list)._sort.say(text ?? UI.t("board.not_moved", { title }));
  };
  const beside = items[index] || items[index - 1];
  list._sort.drop(id, beside?.dataset.item ?? null, beside ? (items[index] ? "before" : "after") : "into");
  settle();
}

// ---------------------------------------------------------------- pointer

/** The place under the pointer: the innermost container that takes the item, by the middle of each item in it. */
function sortAt(item, e) {
  const lists = sortLists(sortHome(item)).filter((l) => !item.contains(l));
  let list = document.elementFromPoint(e.clientX, e.clientY)?.closest(".ui-sort");
  while (list && !lists.includes(list)) list = list.parentElement.closest(".ui-sort");
  if (!list) return null;
  const { items } = sortSpot(item, list, 0);
  const above = (i) => {
    const r = i.getBoundingClientRect();
    return e.clientY > r.top + r.height / 2;
  };
  return { list, items, index: items.filter(above).length };
}

function sortPointer(item, ev) {
  if (ev.button !== 0) return;
  let spot = null;
  UI.drag.track(ev, {
    start() {
      item.classList.add("dragging");
      document.body.classList.add("ui-sorting");
    },
    move(e) {
      spot = item.isConnected ? sortAt(item, e) : null;
      if (spot && sortSame(spot, sortOwn(item))) spot = null;
      sortShow(spot);
    },
    end(dropped) {
      item.classList.remove("dragging");
      document.body.classList.remove("ui-sorting");
      sortShow(null);
      if (dropped && spot?.list.isConnected && item.isConnected) sortDrop(item, spot, false);
    },
  });
}

// ---------------------------------------------------------------- keyboard: Space picks up and drops, arrows, Esc

function sortRelease(drop) {
  const { item, spot } = sortHeld;
  sortHeld = null;
  item.classList.remove("grabbed");
  sortShow(null);
  if (!item.isConnected) return;
  if (drop && !sortSame(spot, sortOwn(item))) return sortDrop(item, spot, true);
  sortHome(item)._sort.say(UI.t(drop ? "board.not_moved" : "board.move_cancelled", { title: sortTitle(item) }));
}

function sortStep(key) {
  const { item, spot } = sortHeld;
  const spots = sortSpots(item);
  // the app may have redrawn since the last key: a place that is gone starts again from the item
  const find = (place) => spots.findIndex((s) => sortSame(s, place));
  const from = find(spot) < 0 ? find(sortOwn(item)) : find(spot);
  let next = spots[from + (key === "ArrowUp" ? -1 : 1)];
  if (key === "ArrowLeft" || key === "ArrowRight") {
    const lists = [...new Set(spots.map((s) => s.list))];
    const list = lists[lists.indexOf(spots[from].list) + (key === "ArrowLeft" ? -1 : 1)];
    const there = spots.filter((s) => s.list === list);
    next = there[Math.min(spots[from].index, there.length - 1)];
  }
  if (!next) return;
  sortHeld.spot = next;
  sortShow(sortSame(next, sortOwn(item)) ? null : next);
  (sortLine.isConnected ? sortLine : next.items.length ? item : next.list).scrollIntoView({ block: "nearest" });
  sortHome(item)._sort.say(sortHolds(item, next));
}

function sortKey(item, ev) {
  const pick = ev.key === " " || ev.key === "Enter";
  if (sortHeld?.item !== item) {
    if (!pick) return;
    sortHeld = { item, spot: sortOwn(item) };
    item.classList.add("grabbed");
    sortHome(item)._sort.say(UI.t("board.picked_up", { holds: sortHolds(item, sortHeld.spot) }));
  } else if (SORT_ARROWS.includes(ev.key)) sortStep(ev.key);
  else if (pick) sortRelease(true);
  else if (ev.key === "Escape") sortRelease(false);
  else return;
  ev.preventDefault();
  ev.stopPropagation(); // Esc does not close the surrounding dialog
}

/** The handle that moves `item`: the rest of the item stays free for clicks, typing and text selection. */
function sortGrip(item, icon) {
  const grip = UI.h("button", "ui-sort-grip");
  grip.type = "button";
  grip.append(UI.icon(icon, 14));
  const name = () => grip.setAttribute("aria-label", UI.t("sortable.move", { title: sortTitle(item) }));
  grip.addEventListener("pointerdown", (ev) => sortPointer(item, ev));
  grip.addEventListener("keydown", (ev) => sortKey(item, ev));
  grip.addEventListener("focus", name);
  grip.addEventListener("blur", () => sortHeld?.item === item && sortRelease(false));
  requestAnimationFrame(name); // the text it is named after is only there once the item is in the page
  return grip;
}

UI.sort = { grip: sortGrip, holding: () => sortHeld != null };
