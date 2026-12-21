// Extras: Fieldset, Banner, DescriptionList, RelativeTime and FileDrop.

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
  leave: true,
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
      close.setAttribute("aria-label", p.close_label || UI.t("alert.close"));
      close.append(UI.icon('<path d="M18 6 6 18"/><path d="m6 6 12 12"/>', 16));
      close.addEventListener("click", () => UI.emit(el._node.id, "close"));
      el.append(close);
    }
    return el;
  },
});

// ---------------------------------------------------------------- DescriptionList

/** The component values (children, in order) go one to each row without text: `place` puts them there again. */
function dlSlot(holes) {
  const live = (kids) => kids.filter((k) => UI.els.get(Number(k.dataset.id)) === k);
  let kids = [];
  const place = (next) => {
    kids = next;
    for (const [i, dd] of holes.entries()) dd.replaceChildren(...(kids[i] ? [kids[i]] : []));
  };
  return {
    get children() {
      return live(kids);
    },
    append: (el) => place([...live(kids).filter((k) => k !== el), el]),
    insertBefore(el, ref) {
      const rest = live(kids).filter((k) => k !== el);
      const at = rest.indexOf(ref);
      rest.splice(at < 0 ? rest.length : at, 0, el);
      place(rest);
    },
  };
}

UI.kind("description-list", {
  create(node) {
    const el = UI.h("dl", `ui-dl ${node.p.orientation === "vertical" ? "vertical" : ""}`);
    const holes = [];
    for (const [term, value] of node.p.items || []) {
      const row = UI.h("div", "ui-dl-row");
      const desc = UI.h("dd", "ui-dl-desc", value);
      if (value == null) holes.push(desc);
      row.append(UI.h("dt", "ui-dl-term", term), desc);
      el.append(row);
    }
    el._slot = dlSlot(holes);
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

const DROP_NATIVE = location.protocol === "file:"; // only native receives the real path of the dropped file

function paintFileDrop(el, p) {
  const over = el.hasAttribute("data-over");
  el._title.textContent = over ? UI.t("upload.drop") : (p.title ?? "");
  el._desc.textContent = p.description ?? "";
  el._desc.hidden = over || !p.description;
  el.disabled = !!p.disabled;
}

// A file dropped outside a FileDrop area must not become navigation to the file (the browser default).
window.addEventListener("dragover", (ev) => {
  if (ev.defaultPrevented || !ev.dataTransfer?.types.includes("Files")) return;
  ev.preventDefault();
  ev.dataTransfer.dropEffect = "none";
});
window.addEventListener("drop", (ev) => ev.preventDefault());

/** Highlights the area while files are dragged over it. Python gets the path through the native transport (not here). */
function wireFileDrop(el) {
  const carriesFiles = (ev) => [...(ev.dataTransfer?.types || [])].includes("Files");
  const setOver = (on) => {
    el.toggleAttribute("data-over", on);
    paintFileDrop(el, el._node.p);
  };
  el.addEventListener("dragover", (ev) => {
    if (!carriesFiles(ev) || el.disabled) return;
    ev.preventDefault(); // without this the browser does not fire `drop`
    ev.dataTransfer.dropEffect = DROP_NATIVE || UI.webRead.on(el) ? "copy" : "none";
    if (!el.hasAttribute("data-over")) setOver(true);
  });
  el.addEventListener("dragleave", () => setOver(false));
  el.addEventListener("drop", (ev) => {
    if (!carriesFiles(ev)) return;
    ev.preventDefault();
    setOver(false);
    if (DROP_NATIVE || el.disabled) return;
    if (UI.webRead.on(el)) UI.webRead.send(el, [...ev.dataTransfer.files]);
    else UI.toast({ text: UI.t("upload.web_drop"), description: UI.t("upload.web_drop_hint") });
  });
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
    el.addEventListener("click", () => (UI.webRead.on(el) ? UI.webRead.pick(el) : UI.emit(el._node.id, "click")));
    wireFileDrop(el);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["title", "description", "disabled"].includes(prop)) return false;
    paintFileDrop(el, node.p);
    return true;
  },
});
