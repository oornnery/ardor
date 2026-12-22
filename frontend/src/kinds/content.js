// Content: headings, cards, badges, icons, alerts, progress, lists and SVG charts.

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
  UI.rich(el._desc, p.description, p.description_html);
  el._desc.hidden = !p.description;
  el._header.hidden = el._titleRow.hidden && !p.description;
}

const CARD_HEADER_PROPS = ["title", "description", "description_html", "icon", "meta"];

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

// direct child of the card (the patcher counts children); the CSS puts it on the title line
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
  // dot=True uses the text color; dot="success" uses the tone color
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
    let el;
    if (p.src) {
      el = UI.h("img", "ui-avatar");
      el.referrerPolicy = "no-referrer";
      el.src = p.src;
      el.alt = p.name || p.initials || "";
      // broken image: swaps in the initials
      el.addEventListener("error", () => {
        const fb = UI.h("span", "ui-avatar ui-avatar-fallback", p.initials || "?");
        fb.setAttribute("role", "img");
        fb.setAttribute("aria-label", p.name || p.initials || UI.t("avatar.label"));
        fb.className = `${el.className} ui-avatar-fallback`;
        fb.style.cssText = el.style.cssText;
        el.replaceWith(fb);
      });
    } else {
      el = UI.h("span", "ui-avatar ui-avatar-fallback", p.initials || "?");
      el.setAttribute("role", "img");
      el.setAttribute("aria-label", p.name || p.initials || UI.t("avatar.label"));
    }
    // "sm"/"lg" are classes; a number (or CSS text) goes to --avatar-size, which the image and initials follow
    if (p.size === "sm" || p.size === "lg") el.classList.add(p.size);
    else if (p.size != null && p.size !== "md") el.style.setProperty("--avatar-size", UI.size(p.size));
    if (p.focusable) el.tabIndex = 0; // the AvatarGroup "+N": the tip with the names also opens on focus
    return el;
  },
});

UI.kind("avatar-group", {
  create: () => UI.h("div", "ui-avatar-group"),
});

UI.kind("image", {
  leaf: true,
  create(node) {
    const p = node.p;
    const img = UI.h("img", "ui-image");
    img.referrerPolicy = "no-referrer"; // a remote image does not carry the page address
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
  create: (node) => UI.kbd(node.p.text),
});

/** Wires up the copy button of the code blocks inside `el` (the HTML comes escaped from Python). */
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
    for (const [key, tag, cls] of [
      ["title", "h3", "ui-empty-title"],
      ["description", "p", "ui-empty-desc"],
    ]) {
      if (!p[key]) continue;
      const line = UI.h(tag, cls);
      UI.rich(line, p[key], p[`${key}_html`]);
      el.append(line);
    }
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
  leave: true,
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
    for (const [key, tag, cls] of [
      ["title", "div", "ui-alert-title"],
      ["text", "p", "ui-alert-text"],
    ]) {
      if (!p[key]) continue;
      const line = UI.h(tag, cls);
      UI.rich(line, p[key], p[`${key}_html`]);
      content.append(line);
    }
    el.append(content);
    if ((node.on || []).includes("close")) {
      const close = UI.h("button", "ui-alert-close");
      close.type = "button";
      close.setAttribute("aria-label", p.close_label || UI.t("alert.close"));
      close.append(UI.icon('<path d="M18 6 6 18"/><path d="m6 6 12 12"/>', 16));
      close.addEventListener("click", () => UI.emit(el._node.id, "close"));
      el.append(close);
    }
    return el;
  },
});

function progressLabel(el, p) {
  const bar = el._bar || el;
  if (p.label) bar.setAttribute("aria-label", p.label);
  else bar.removeAttribute("aria-label");
  if (el._label) el._label.textContent = p.label || "";
}

function syncProgress(box, p) {
  const el = box._bar || box;
  progressLabel(box, p);
  if (box._value) {
    box._value.textContent =
      p.value == null || p.indeterminate ? "" : `${Math.round((p.value / (Number(p.max) || 100)) * 100)}%`;
  }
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
    if (!node.p.show_value && !node.p.show_label) return el;
    const wrap = UI.h("div", "ui-progress-wrap");
    wrap._bar = el;
    if (node.p.show_label) wrap.append((wrap._label = UI.h("span", "ui-progress-label")));
    wrap.append(el);
    if (node.p.show_value) wrap.append((wrap._value = UI.h("span", "ui-progress-value")));
    syncProgress(wrap, node.p);
    return wrap;
  },
  update(el, prop, _value, node) {
    if (prop === "label") {
      progressLabel(el, node.p);
      return true;
    }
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
    el.setAttribute("aria-label", node.p.label || UI.t("common.loading"));
    return el;
  },
});

UI.kind("timeline", {
  leaf: true,
  create(node) {
    const el = UI.h("ol", "ui-timeline");
    for (const [title, text, time, opts] of node.p.items || []) {
      const item = UI.h("li", `ui-timeline-item${opts?.tone ? ` ${opts.tone}` : ""}${opts?.icon ? " has-icon" : ""}`);
      const dot = UI.h("span", "ui-timeline-dot");
      if (opts?.icon) {
        dot.append(UI.icon(opts.icon, 12));
        dot.setAttribute("aria-hidden", "true");
      }
      item.append(dot);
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

// State of each step (done, current, to do, error) without rebuilding the list.
function syncStepper(el, p) {
  const current = Number(p.current) || 0;
  const error = p.error ?? -1;
  el.querySelectorAll(":scope > .ui-step").forEach((item, index) => {
    const state = index < current ? "done" : index === current ? "current" : "upcoming";
    item.className = `ui-step ${state}${index === error ? " error" : ""}`;
    if (state === "current") item.setAttribute("aria-current", "step");
    else item.removeAttribute("aria-current");
    const marker = item.querySelector(".ui-step-marker");
    const icon = index === error ? "x" : state === "done" ? "check" : null;
    if (icon) marker.replaceChildren(UI.icon(UI.ICONS[icon], 14));
    else marker.textContent = String(index + 1);
  });
}

UI.kind("stepper", {
  leaf: true,
  create(node) {
    const el = UI.h("ol", "ui-stepper");
    el.classList.toggle("vertical", node.p.orientation === "vertical");
    (node.p.steps || []).forEach(([title, desc], index) => {
      const item = UI.h("li", "ui-step");
      const marker = UI.h("span", "ui-step-marker");
      marker.setAttribute("aria-hidden", "true");
      const text = UI.h("span", "ui-step-text");
      text.append(UI.h("span", "ui-step-title", title));
      if (desc) text.append(UI.h("span", "ui-step-desc", desc));
      if (node.p.clickable) {
        const btn = UI.h("button", "ui-step-btn");
        btn.type = "button";
        btn.addEventListener("click", () => UI.emit(el._node.id, "change", index));
        btn.append(marker, text);
        item.append(btn);
      } else item.append(marker, text);
      el.append(item);
    });
    syncStepper(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "current" || prop === "error") syncStepper(el, node.p);
    else return false;
    return true;
  },
});
