// Gallery: cards with a cover image, a title and a few fields, in a responsive grid (the DataView gallery view).

function galleryCard(el, item) {
  const p = el._node.p;
  const card = UI.h("div", "ui-gallery-card");
  card.setAttribute("role", "listitem");
  card.dataset.id = item.id;
  if (item.cover) {
    const img = UI.h("img", "ui-gallery-cover");
    img.referrerPolicy = "no-referrer";
    img.loading = "lazy";
    img.alt = "";
    img.src = item.cover;
    card.append(img);
  } else card.append(UI.h("div", "ui-gallery-cover empty"));
  const body = UI.h("div", "ui-gallery-body");
  body.append(UI.h("h3", "ui-gallery-title", item.title));
  for (const [label, text] of item.fields) {
    const line = UI.h("p", "ui-gallery-field");
    line.append(UI.h("span", "ui-gallery-label", label), document.createTextNode(text));
    body.append(line);
  }
  card.append(body);
  if (p.openable) {
    card.classList.add("openable");
    card.tabIndex = 0;
    card.addEventListener("click", () => UI.emit(el._node.id, "open", item.id));
    card.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      ev.preventDefault();
      UI.emit(el._node.id, "open", item.id);
    });
  }
  return card;
}

function galleryRender(el) {
  const p = el._node.p;
  el.setAttribute("aria-label", p.label || UI.t("gallery.label"));
  el.replaceChildren(...p.items.map((item) => galleryCard(el, item)));
}

UI.kind("gallery", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-gallery");
    el.setAttribute("role", "list");
    el._node = node;
    galleryRender(el);
    return el;
  },
  update(el, prop) {
    if (!["items", "openable", "label"].includes(prop)) return false;
    galleryRender(el);
    return true;
  },
});
