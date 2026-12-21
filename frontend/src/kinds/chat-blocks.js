// Chat agent and answer blocks: thinking, tools (with approval), suggestions, sources, usage and message extras.

// ---------------------------------------------------------------- agent blocks

/** Collapsible `<details>` with title and body, the skeleton of ChatThinking and ChatTool. */
function chatBlock(kind) {
  const el = UI.h("details", `ui-chat-block ${kind}`);
  const summary = UI.h("summary", "ui-chat-block-summary");
  el._label = UI.h("span", "ui-chat-block-label");
  el._body = UI.h("div", "ui-chat-block-body");
  summary.append(el._label, UI.glyph("span", "ui-chat-chevron", "down", 14));
  el.append(summary, el._body);
  el._summary = summary;
  return el;
}

function paintThinking(el, p) {
  el._body.innerHTML = p.html || "";
  el._body.hidden = !p.html;
  el.classList.toggle("pending", !!p.pending);
  let label = UI.t("chat.thought");
  if (p.pending) label = UI.t("chat.thinking");
  else if (p.duration != null) label = UI.t("chat.thought_for", { seconds: Number(p.duration.toFixed(1)) });
  el._label.textContent = label;
  const want = !!p.pending || !!p.open; // thinking opens; once done, goes back to what `open` asks
  if (el._want !== want) el.open = want; // the text grows without closing what the person opened or closed
  el._want = want;
}

UI.kind("chat-thinking", {
  leaf: true,
  create(node) {
    const el = chatBlock("ui-chat-thinking");
    el._body.classList.add("ui-markdown");
    paintThinking(el, node.p);
    return el;
  },
  update(el, _prop, _value, node) {
    paintThinking(el, node.p);
    return true;
  },
});

const TOOL_GLYPH = { waiting: "info", done: "check", error: "destructive" };
const TOOL_STATE = UI.tmap({
  running: "chat.state.running",
  waiting: "chat.state.waiting",
  done: "chat.state.done",
  error: "chat.state.error",
});

function toolSection(title, code) {
  const box = UI.h("div", "ui-chat-tool-section");
  const pre = UI.h("pre", "ui-chat-tool-code");
  pre.tabIndex = 0; // the block scrolls: needs focus for keyboard users
  pre.append(UI.h("code", "", code));
  box.append(UI.h("div", "ui-chat-tool-title", title), pre);
  return box;
}

function paintTool(el, p) {
  const status = p.status || "running";
  const asking = status === "waiting" && el.dataset.status !== "waiting";
  el.dataset.status = status;
  const wrench = UI.h("span", "ui-chat-tool-icon");
  wrench.append(UI.icon(CHAT_ICONS.tool, 14));
  el._label.replaceChildren(
    status === "running" ? UI.h("span", "ui-spinner") : UI.glyph("span", "ui-chat-tool-state", TOOL_GLYPH[status], 14),
    wrench,
    UI.h("span", "ui-chat-tool-name", p.name || ""),
    UI.h("span", "ui-chat-tool-status", TOOL_STATE[status]),
  );
  el._body.replaceChildren();
  if (p.input != null) el._body.append(toolSection(UI.t("chat.tool_input"), p.input));
  if (p.output != null)
    el._body.append(toolSection(status === "error" ? UI.t("chat.tool_error") : UI.t("chat.tool_output"), p.output));
  if (status === "waiting" && (p.approve || p.deny)) el._body.append(toolApproval(el, p));
  el.classList.toggle("static", !el._body.firstChild); // with no input or output there is nothing to open
  if (!el._body.firstChild) el.open = false;
  if (asking) el.open = true; // asks for approval: the input is in view
}

/** The Allow and Deny buttons of a tool that waits for approval (Python only listens to the ones it handles). */
function toolApproval(el, p) {
  const row = UI.h("div", "ui-chat-tool-approval");
  row.setAttribute("role", "group");
  row.setAttribute("aria-label", UI.t("chat.approval"));
  for (const [event, label, variant] of [
    ["approve", UI.t("chat.allow"), "default"],
    ["deny", UI.t("chat.deny"), "outline"],
  ]) {
    if (!p[event]) continue;
    const btn = UI.h("button", `ui-button ${variant} sm`, label);
    btn.type = "button";
    btn.addEventListener("click", () => UI.emit(el._node.id, event));
    row.append(btn);
  }
  return row;
}

UI.kind("chat-tool", {
  leaf: true,
  create(node) {
    const el = chatBlock("ui-chat-tool");
    paintTool(el, node.p);
    return el;
  },
  update(el, _prop, _value, node) {
    paintTool(el, node.p);
    return true;
  },
});

UI.kind("chat-suggestions", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-chat-suggestions");
    el.setAttribute("role", "group");
    el.setAttribute("aria-label", UI.t("chat.suggestions"));
    paintSuggestions(el, node.p);
    return el;
  },
  update(el, _prop, _value, node) {
    paintSuggestions(el, node.p);
    return true;
  },
});

function paintSuggestions(el, p) {
  el.replaceChildren(
    ...(p.items || []).map((text) => {
      const btn = UI.h("button", "ui-button outline sm ui-chat-suggestion", text);
      btn.type = "button";
      btn.addEventListener("click", () => UI.emit(el._node.id, "pick", text));
      return btn;
    }),
  );
}

// ---------------------------------------------------------------- sources and usage

UI.kind("chat-sources", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-chat-sources");
    el.setAttribute("role", "list");
    el.setAttribute("aria-label", UI.t("chat.sources"));
    paintSources(el, node.p);
    return el;
  },
  update(el, _prop, _value, node) {
    paintSources(el, node.p);
    return true;
  },
});

function paintSources(el, p) {
  el.replaceChildren();
  (p.items || []).forEach((source, i) => {
    if (!/^https?:\/\//i.test(source.url)) return; // Python already refused it; the same rule as Link
    const link = UI.h("a", "ui-chat-source");
    link.href = source.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.title = source.url;
    link.setAttribute("role", "listitem");
    link.append(
      UI.h("span", "ui-chat-source-n", String(i + 1)),
      UI.h("span", "ui-chat-source-title", source.title),
      UI.h("span", "ui-chat-source-host", source.host),
    );
    el.append(link);
  });
  el.hidden = !el.firstChild;
}

const USAGE_RING =
  '<circle class="ui-chat-usage-track" cx="12" cy="12" r="9"/><circle class="ui-chat-usage-fill" cx="12" cy="12" r="9" pathLength="100" stroke-dasharray="{pct} 100" transform="rotate(-90 12 12)"/>';

/** The popover of the ring: the numbers (`rows`), then what is in the context (`items`). */
function usagePanel(d) {
  const panel = UI.h("div", "ui-popover-panel ui-chat-usage-panel");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", d.title);
  const rows = UI.h("dl", "ui-chat-usage-rows");
  for (const [name, value] of d.rows) rows.append(UI.h("dt", "", name), UI.h("dd", "", value));
  panel.append(UI.h("strong", "ui-chat-usage-title", d.title), rows);
  if (!d.items.length) return panel;
  const list = UI.h("ul", "ui-chat-usage-items");
  for (const item of d.items) {
    const row = UI.h("li", "ui-chat-usage-item");
    if (item.icon) row.append(UI.icon(item.icon, 14));
    row.append(UI.h("span", "ui-chat-usage-name", item.name));
    if (item.detail) row.append(UI.h("span", "ui-chat-usage-detail", item.detail));
    list.append(row);
  }
  panel.append(UI.h("strong", "ui-chat-usage-title", d.items_title), list);
  return panel;
}

UI.kind("chat-usage", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("span", `ui-chat-usage${p.tone ? ` ${p.tone}` : ""}`);
    const ring = UI.icon(USAGE_RING.replace("{pct}", Number(p.pct) || 0), 18);
    if (!p.details) {
      el.setAttribute("role", "img");
      el.setAttribute("aria-label", p.text || "");
      el.append(ring);
      return el;
    }
    const button = UI.h("button", "ui-chat-usage-button");
    button.type = "button";
    button.setAttribute("aria-label", p.text || "");
    button.setAttribute("aria-haspopup", "dialog");
    button.append(ring);
    const panel = usagePanel(p.details);
    button.addEventListener("click", () => {
      if (panel.matches(":popover-open")) return panel.hidePopover();
      panel.showPopover();
      positionPanel(panel, button, { side: "top", align: "end" });
    });
    el.append(button, panel);
    return el;
  },
});

// ---------------------------------------------------------------- message extras: meta line, files and versions

UI.chatExtras = {
  /** The muted meta line and the read-only attachment chips of a message. */
  paint(el, p) {
    const key = JSON.stringify([p.meta, p.attachments]);
    if (el._extraKey === key) return; // a growing text does not redraw the chips
    el._extraKey = key;
    el._foot.replaceChildren(
      ...(p.meta || []).map((item) => {
        const span = UI.h("span", "ui-chat-foot-item");
        if (item.icon) span.append(UI.icon(item.icon, 12));
        span.append(item.text);
        return span;
      }),
    );
    el._foot.hidden = !el._foot.firstChild;
    el._files.replaceChildren(...(p.attachments || []).map(chatChip));
    el._files.hidden = !el._files.firstChild;
  },
  /** "‹ 2/3 ›" in the action bar; the arrows only work with `on_version`. */
  version(bar, p, id) {
    const [current, total] = p.version;
    const box = UI.h("span", "ui-chat-version");
    box.setAttribute("role", "group");
    box.setAttribute("aria-label", UI.t("chat.versions"));
    const step = (label, glyph, to) => {
      const btn = chatButton(label, UI.ICONS[glyph], () => UI.emit(id, "version", to));
      btn.disabled = !p.switch || to < 1 || to > total;
      return btn;
    };
    box.append(
      step(UI.t("chat.previous_version"), "left", current - 1),
      UI.h("span", "ui-chat-version-count", `${current}/${total}`),
      step(UI.t("chat.next_version"), "right", current + 1),
    );
    bar.append(box);
  },
};
