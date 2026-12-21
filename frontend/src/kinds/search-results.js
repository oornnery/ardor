// SearchResults: a list of pages with the matched words marked. Every text goes in with `textContent`; a hit is a
// <mark>. The arrows move between the results (roving tab stop), Enter or a click opens one.

function searchText(parent, segments) {
  for (const [text, hit] of segments) parent.append(hit ? UI.h("mark", "", text) : document.createTextNode(text));
}

function searchBuild(el) {
  const { items, label, empty } = el._node.p;
  el.setAttribute("aria-label", label);
  const count = UI.h("p", "ui-search-count", `${items.length} ${items.length === 1 ? "result" : "results"}`);
  count.setAttribute("role", "status");
  if (!items.length) {
    el.replaceChildren(count, UI.h("p", "ui-search-empty", empty));
    return;
  }
  const list = UI.h("ul", "ui-search-list");
  items.forEach(({ id, title, snippets }, i) => {
    const btn = UI.h("button", "ui-search-item");
    btn.type = "button";
    btn.tabIndex = i === 0 ? 0 : -1;
    btn.addEventListener("click", () => UI.emit(el._node.id, "open", id));
    const head = UI.h("span", "ui-search-title");
    searchText(head, title);
    btn.append(head);
    for (const snippet of snippets) {
      const line = UI.h("span", "ui-search-snippet");
      searchText(line, snippet);
      btn.append(line);
    }
    const li = UI.h("li");
    li.append(btn);
    list.append(li);
  });
  el.replaceChildren(count, list);
}

function searchKey(el, ev) {
  const buttons = [...el.querySelectorAll(".ui-search-item")];
  const at = buttons.indexOf(document.activeElement);
  const next = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: buttons.length - 1 }[ev.key];
  if (at < 0 || next == null || next < 0 || next >= buttons.length) return;
  ev.preventDefault();
  for (const [i, btn] of buttons.entries()) btn.tabIndex = i === next ? 0 : -1;
  buttons[next].focus();
}

UI.kind("search-results", {
  leaf: true,
  create(node) {
    const el = UI.h("section", "ui-search");
    el._node = node;
    el.addEventListener("keydown", (ev) => searchKey(el, ev));
    searchBuild(el);
    return el;
  },
  update(el, prop) {
    if (!["items", "label", "empty"].includes(prop)) return false;
    searchBuild(el);
    return true;
  },
});
