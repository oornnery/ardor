// Extras: Fieldset, Banner, DescriptionList, RelativeTime e FileDrop.

// ---------------------------------------------------------------- Fieldset

function paintFieldset(el, p) {
  el._legend.textContent = p.legend ?? "";
  el._legend.hidden = !p.legend;
  UI.rich(el._desc, p.description, p.description_html);
  el._desc.hidden = !p.description;
  el.disabled = !!p.disabled;
}

UI.kind("fieldset", {
  create(node) {
    const el = UI.h("fieldset", "ui-fieldset");
    el._legend = UI.h("legend", "ui-fieldset-legend");
    el._desc = UI.h("p", "ui-fieldset-desc");
    el._desc.id = `fs-${node.id}`;
    el.setAttribute("aria-describedby", el._desc.id);
    el.append(el._legend, el._desc);
    paintFieldset(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["legend", "description", "description_html", "disabled"].includes(prop)) return false;
    paintFieldset(el, node.p);
    return true;
  },
});

// ---------------------------------------------------------------- Banner

UI.kind("banner", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", `ui-banner ${p.tone || "default"}`);
    el.setAttribute("role", p.tone === "destructive" ? "alert" : "status");
    if (p.icon) {
      const icon = UI.h("span", "ui-banner-icon");
      icon.append(UI.icon(p.icon, 16));
      el.append(icon);
    }
    el.append(UI.h("p", "ui-banner-text", p.text));
    if ((node.on || []).includes("close")) {
      const close = UI.h("button", "ui-banner-close");
      close.type = "button";
      close.setAttribute("aria-label", p.close_label || "Fechar aviso");
      close.append(UI.icon('<path d="M18 6 6 18"/><path d="m6 6 12 12"/>', 16));
      close.addEventListener("click", () => UI.emit(el._node.id, "close"));
      el.append(close);
    }
    return el;
  },
});

// ---------------------------------------------------------------- DescriptionList

UI.kind("description-list", {
  leaf: true,
  create(node) {
    const el = UI.h("dl", `ui-dl ${node.p.orientation === "vertical" ? "vertical" : ""}`);
    for (const [term, value] of node.p.items || []) {
      const row = UI.h("div", "ui-dl-row");
      row.append(UI.h("dt", "ui-dl-term", term), UI.h("dd", "ui-dl-desc", value));
      el.append(row);
    }
    return el;
  },
});

// ---------------------------------------------------------------- RelativeTime

UI.kind("relative-time", {
  leaf: true,
  create(node) {
    const el = UI.h("time", "ui-relative-time", node.p.text);
    el.dateTime = node.p.datetime;
    el.title = node.p.full;
    return el;
  },
  update(el, prop, value) {
    if (prop === "text") el.textContent = value ?? "";
    else if (prop === "datetime") el.dateTime = value;
    else if (prop === "full") el.title = value;
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- FileDrop

function paintFileDrop(el, p) {
  el._title.textContent = p.title ?? "";
  el._desc.textContent = p.description ?? "";
  el._desc.hidden = !p.description;
  el.disabled = !!p.disabled;
}

UI.kind("file-drop", {
  leaf: true,
  create(node) {
    const el = UI.h("button", "ui-file-drop");
    el.type = "button";
    const icon = UI.h("span", "ui-file-drop-icon");
    if (node.p.icon) icon.append(UI.icon(node.p.icon, 20));
    el._title = UI.h("span", "ui-file-drop-title");
    el._desc = UI.h("span", "ui-file-drop-desc");
    el.append(icon, el._title, el._desc);
    paintFileDrop(el, node.p);
    el.addEventListener("click", () => UI.emit(el._node.id, "click"));
    return el;
  },
  update(el, prop, _value, node) {
    if (!["title", "description", "disabled"].includes(prop)) return false;
    paintFileDrop(el, node.p);
    return true;
  },
});
