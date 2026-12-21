// Backlinks: the pages that link to the current one, each with the snippet around the link. Text only: the snippet
// goes in with `textContent`, the linked title in a <mark>.

function backlinksBuild(el) {
  const { items, label, empty } = el._node.p;
  el.setAttribute("aria-label", label);
  if (!items.length) {
    el.replaceChildren(UI.h("p", "ui-backlinks-empty", empty));
    return;
  }
  const list = UI.h("ul", "ui-backlinks-list");
  for (const { id, title, before, hit, after } of items) {
    const btn = UI.h("button", "ui-backlinks-item");
    btn.type = "button";
    btn.addEventListener("click", () => UI.emit(el._node.id, "open", id));
    const snippet = UI.h("span", "ui-backlinks-snippet", before);
    if (hit) snippet.append(UI.h("mark", "", hit), after);
    btn.append(UI.h("span", "ui-backlinks-title", title), snippet);
    const li = UI.h("li");
    li.append(btn);
    list.append(li);
  }
  el.replaceChildren(list);
}

UI.kind("backlinks", {
  leaf: true,
  create(node) {
    const el = UI.h("section", "ui-backlinks");
    el._node = node;
    backlinksBuild(el);
    return el;
  },
  update(el, prop) {
    if (prop !== "items" && prop !== "label" && prop !== "empty") return false;
    backlinksBuild(el);
    return true;
  },
});
