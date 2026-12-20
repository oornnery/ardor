// Basic kinds: the root, unstyled boxes, text, t-string HTML and the generic element.

UI.kind("view", { create: () => UI.h("div", "ui-view") });
UI.kind("box", { create: () => UI.h("div", "ui-box") });
UI.kind("fragment", { create: () => UI.h("div", "ui-fragment") });

const TEXT_CLASSES = ["muted", "truncate", "mono"];
function textClasses(el, p) {
  for (const c of TEXT_CLASSES) el.classList.toggle(c, !!p[c]);
  el.dataset.size = p.size || "";
  el.dataset.weight = p.weight || "";
  if (p.truncate || el._cut) UI.cutTip(el);
}

UI.kind("text", {
  leaf: true,
  create(node) {
    const el = UI.h("p", "ui-text", node.p.text);
    textClasses(el, node.p);
    return el;
  },
  update(el, prop, value, node) {
    if (prop === "text") {
      el.textContent = value ?? "";
      if (node.p.truncate) UI.cutTip(el);
    } else if (["muted", "truncate", "size", "weight", "mono"].includes(prop)) textClasses(el, node.p);
    else return false;
    return true;
  },
});

// HTML from a t-string: Python already escaped the values; clicks on data-on-* become events.
const HTML_EVENTS = ["click", "input", "change", "submit", "keydown", "dblclick"];
UI.kind("html", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-html");
    el.innerHTML = node.p.html;
    for (const type of HTML_EVENTS) {
      el.addEventListener(type, (ev) => {
        const target = ev.target.closest(`[data-on-${type}]`);
        if (!target || !el.contains(target)) return;
        if (type === "submit") ev.preventDefault();
        const value = "value" in target ? target.value : null;
        UI.emit(el._node.id, target.getAttribute(`data-on-${type}`), value);
      });
    }
    return el;
  },
  update(el, prop, value) {
    if (prop !== "html") return false;
    el.innerHTML = value;
    return true;
  },
});

UI.kind("element", {
  create(node) {
    const p = node.p;
    const el = document.createElement(p.tag || "div");
    if (p.text != null) el.textContent = p.text;
    for (const [k, v] of Object.entries(p.attrs || {})) el.setAttribute(k, v);
    el.addEventListener("click", () => UI.emit(el._node.id, "click"));
    return el;
  },
});
