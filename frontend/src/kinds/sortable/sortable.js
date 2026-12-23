// Sortable: a column of any children, each in an item with its grip. The moving itself is in drag.js.

/** The region of the outermost container: it stays in the page when an item with a container inside moves. */
function sortableSay(el, text) {
  for (let up = el; up; up = up.parentElement.closest(".ui-sort")) if (up._live) el = up;
  UI.drag.say(el, text);
}

UI.kind("sortable", {
  create(node) {
    const el = UI.h("div", "ui-sort");
    el.setAttribute("role", "list");
    el._live = UI.drag.region("assertive");
    el.append(el._live);
    el.dataset.empty = UI.t("sortable.empty");
    if (node.p.label) el.setAttribute("aria-label", node.p.label);
    el._sort = {
      group: node.p.group,
      label: node.p.label,
      say: (text) => sortableSay(el, text),
      drop: (id, target, place) => UI.emit(el._node.id, "move", [id, target, place]),
    };
    return el;
  },
});

UI.kind("sortable-item", {
  create(node) {
    const el = UI.h("div", "ui-sort-item ui-sort-row");
    el.setAttribute("role", "listitem");
    el.dataset.item = node.p.item;
    el._slot = UI.h("div", "ui-sort-body");
    el.append(UI.sort.grip(el, node.p.grip_icon), el._slot);
    return el;
  },
});
