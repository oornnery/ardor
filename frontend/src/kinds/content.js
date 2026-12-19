// Conteúdo: títulos, cartões, etiquetas, ícones, avisos, progresso, listas e gráficos SVG.

UI.kind("heading", {
  leaf: true,
  create(node) {
    return UI.h(`h${node.p.level || 1}`, "ui-heading", node.p.text);
  },
  update(el, prop, value) {
    if (prop !== "text") return false;
    el.textContent = value ?? "";
    return true;
  },
});

function cardHeader(el, p) {
  el._titleRow.replaceChildren();
  if (p.icon) el._titleRow.append(UI.icon(p.icon, 16));
  if (p.title) el._titleRow.append(UI.h("h3", "ui-card-title", p.title));
  if (p.meta) el._titleRow.append(UI.h("span", "ui-card-meta", p.meta));
  el._titleRow.hidden = !(p.icon || p.title || p.meta);
  el._desc.textContent = p.description || "";
  el._desc.hidden = !p.description;
  el._header.hidden = el._titleRow.hidden && !p.description;
}

const CARD_HEADER_PROPS = ["title", "description", "icon", "meta"];

UI.kind("card", {
  create(node) {
    const el = UI.h("section", "ui-card");
    const header = UI.h("div", "ui-card-header");
    const titleRow = UI.h("div", "ui-card-title-row");
    const desc = UI.h("p", "ui-card-desc");
    header.append(titleRow, desc);
    el.append(header);
    el._header = header;
    el._titleRow = titleRow;
    el._desc = desc;
    cardHeader(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (!CARD_HEADER_PROPS.includes(prop)) return false;
    cardHeader(el, node.p);
    return true;
  },
});

// filho direto do cartão (o patcher conta os filhos); o CSS o põe na linha do título
UI.kind("card-action", { create: () => UI.h("div", "ui-card-action") });

UI.kind("card-footer", { create: () => UI.h("div", "ui-card-footer") });

function renderStat(el, p) {
  el.className = `ui-stat${p.size === "sm" ? " sm" : ""}`;
  el.replaceChildren();
  el.append(UI.h("span", "ui-stat-label", p.label || ""));
  const value = UI.h("strong", "ui-stat-value");
  if (p.dot) value.append(UI.h("span", `ui-dot ${p.dot}`));
  value.append(p.value ?? "");
  el.append(value);
  if (p.delta) el.append(UI.h("span", `ui-stat-delta ${p.tone || "default"}`, p.delta));
}

UI.kind("stat", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-stat");
    renderStat(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["label", "value", "delta", "tone", "dot", "size"].includes(prop)) return false;
    renderStat(el, node.p);
    return true;
  },
});

function renderBadge(el, p) {
  el.className = `ui-badge ${p.tone || "default"}`;
  el.replaceChildren();
  // dot=True usa a cor do texto; dot="success" usa a cor do tom
  if (p.dot) el.append(UI.h("span", `ui-dot${p.dot === true ? "" : ` ${p.dot}`}`));
  el.append(p.text ?? "");
}

UI.kind("badge", {
  leaf: true,
  create(node) {
    const el = UI.h("span");
    renderBadge(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["text", "tone", "dot"].includes(prop)) return false;
    renderBadge(el, node.p);
    return true;
  },
});

UI.kind("icon", {
  leaf: true,
  create(node) {
    return UI.icon(node.p.svg, node.p.size || 16);
  },
  update(el, prop, value) {
    if (prop === "svg") {
      el.innerHTML = value;
      return true;
    }
    if (prop === "size") {
      el.setAttribute("width", value);
      el.setAttribute("height", value);
      return true;
    }
    return false;
  },
});

UI.kind("avatar", {
  leaf: true,
  create(node) {
    const p = node.p;
    if (p.src) {
      const img = UI.h("img", "ui-avatar");
      img.src = p.src;
      img.alt = p.name || p.initials || "";
      return img;
    }
    const el = UI.h("span", "ui-avatar ui-avatar-fallback", p.initials || "?");
    el.setAttribute("role", "img");
    el.setAttribute("aria-label", p.name || p.initials || "avatar");
    return el;
  },
});

UI.kind("image", {
  leaf: true,
  create(node) {
    const p = node.p;
    const img = UI.h("img", "ui-image");
    img.src = p.src;
    img.alt = p.alt ?? "";
    img.style.objectFit = p.fit || "cover";
    return img;
  },
});

UI.kind("link", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("a", "ui-link", p.text || "");
    if (p.href) {
      el.href = p.href;
      if (!p.href.startsWith("#")) {
        el.target = "_blank";
        el.rel = "noopener noreferrer";
      }
    } else {
      el.href = "#";
      el.setAttribute("role", "link");
      el.tabIndex = 0;
    }
    el.addEventListener("click", (ev) => {
      if (!el._node.p.href) ev.preventDefault();
      UI.emit(el._node.id, "click");
    });
    el.addEventListener("keydown", (ev) => {
      if (!el._node.p.href && (ev.key === "Enter" || ev.key === " ")) {
        ev.preventDefault();
        UI.emit(el._node.id, "click");
      }
    });
    return el;
  },
});

UI.kind("kbd", {
  leaf: true,
  create: (node) => UI.h("kbd", "ui-kbd", node.p.text),
  update(el, prop, value) {
    if (prop !== "text") return false;
    el.textContent = value ?? "";
    return true;
  },
});

/** Liga o botão de copiar dos blocos de código dentro de `el` (o HTML vem escapado do Python). */
function enableCopy(el) {
  for (const btn of el.querySelectorAll(".ui-code-copy")) {
    btn.append(UI.icon(UI.ICONS.copy, 14));
    btn.addEventListener("click", () => {
      navigator.clipboard?.writeText(btn.parentElement.querySelector("code").textContent);
      btn.replaceChildren(UI.icon(UI.ICONS.check, 14));
      setTimeout(() => btn.replaceChildren(UI.icon(UI.ICONS.copy, 14)), 1500);
    });
  }
}

for (const [kind, cls] of [
  ["code", "ui-code-wrap"],
  ["markdown", "ui-markdown"],
]) {
  UI.kind(kind, {
    leaf: true,
    create(node) {
      const el = UI.h("div", cls);
      el.innerHTML = node.p.html;
      enableCopy(el);
      return el;
    },
    update(el, prop, value) {
      if (prop === "html") {
        el.innerHTML = value;
        enableCopy(el);
      }
      return prop === "html" || prop === "text" || prop === "lang";
    },
  });
}

UI.kind("empty", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-empty");
    if (p.icon) {
      const icon = UI.h("div", "ui-empty-icon");
      icon.append(UI.icon(p.icon, 40));
      el.append(icon);
    }
    if (p.title) el.append(UI.h("h3", "ui-empty-title", p.title));
    if (p.description) el.append(UI.h("p", "ui-empty-desc", p.description));
    const actions = UI.h("div", "ui-empty-actions");
    el.append(actions);
    el._slot = actions;
    return el;
  },
});

UI.kind("skeleton", {
  leaf: true,
  create() {
    const el = UI.h("div", "ui-skeleton");
    el.setAttribute("aria-hidden", "true");
    return el;
  },
});

UI.kind("alert", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", `ui-alert ${p.tone || "default"}`);
    el.setAttribute("role", "alert");
    if (p.icon) {
      const icon = UI.h("span", "ui-alert-icon");
      icon.append(UI.icon(p.icon, 18));
      el.append(icon);
    }
    const content = UI.h("div", "ui-alert-content");
    if (p.title) content.append(UI.h("div", "ui-alert-title", p.title));
    if (p.text) content.append(UI.h("p", "ui-alert-text", p.text));
    el.append(content);
    return el;
  },
});

function syncProgress(el, p) {
  el.max = Number(p.max ?? 100) || 100;
  const indeterminate = !!p.indeterminate || p.value == null;
  el.classList.toggle("indeterminate", indeterminate);
  if (indeterminate) el.removeAttribute("value");
  else el.value = Number(p.value);
}

UI.kind("progress", {
  leaf: true,
  create(node) {
    const el = UI.h("progress", "ui-progress");
    syncProgress(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["value", "indeterminate", "max"].includes(prop)) return false;
    syncProgress(el, node.p);
    return true;
  },
});

UI.kind("spinner", {
  leaf: true,
  create(node) {
    const el = UI.h("span", "ui-spinner");
    el.setAttribute("role", "status");
    el.setAttribute("aria-label", node.p.label || "Carregando");
    return el;
  },
});

UI.kind("timeline", {
  leaf: true,
  create(node) {
    const el = UI.h("ol", "ui-timeline");
    for (const [title, text, time] of node.p.items || []) {
      const item = UI.h("li", "ui-timeline-item");
      item.append(UI.h("span", "ui-timeline-dot"));
      const content = UI.h("div", "ui-timeline-content");
      const head = UI.h("div", "ui-timeline-head");
      if (title) head.append(UI.h("span", "ui-timeline-title", title));
      if (time) head.append(UI.h("span", "ui-timeline-time", time));
      content.append(head);
      if (text) content.append(UI.h("p", "ui-timeline-text", text));
      item.append(content);
      el.append(item);
    }
    return el;
  },
});

UI.kind("stepper", {
  leaf: true,
  create(node) {
    const el = UI.h("ol", "ui-stepper");
    const current = Number(node.p.current) || 0;
    (node.p.steps || []).forEach(([title, desc], index) => {
      const state = index < current ? "done" : index === current ? "current" : "upcoming";
      const item = UI.h("li", `ui-step ${state}`);
      if (state === "current") item.setAttribute("aria-current", "step");
      const marker =
        state === "done"
          ? UI.glyph("span", "ui-step-marker", "check", 14)
          : UI.h("span", "ui-step-marker", String(index + 1));
      marker.setAttribute("aria-hidden", "true");
      const text = UI.h("span", "ui-step-text");
      text.append(UI.h("span", "ui-step-title", title));
      if (desc) text.append(UI.h("span", "ui-step-desc", desc));
      item.append(marker, text);
      el.append(item);
    });
    return el;
  },
});

// O Python manda o SVG pronto; só o SVG gerado pela lib usa innerHTML aqui (rótulos já escapados).
UI.kind("chart", {
  leaf: true,
  create(node) {
    const el = UI.h("div", `ui-chart ${node.p.chart || ""}`);
    el.innerHTML = node.p.svg || "";
    return el;
  },
  update(el, prop, value) {
    if (prop !== "svg") return false;
    el.innerHTML = value;
    return true;
  },
});
