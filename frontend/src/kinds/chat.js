// Chat: the conversation (scrolls and sticks to the end), messages and the send field.
// Agent blocks are in chat-blocks.js, the composer triggers in chat-compose.js.
// `enableCopy` (content.js), `typing` (form.js) and `DROP_NATIVE` (extras.js) are top-level in the same bundle.

const CHAT_STICK_PX = 48; // how far from the end still counts as "at the end"
const CHAT_INPUT_MAX_PX = 192; // field height limit before it scrolls inside
const CHAT_MAX_FILES = 10; // Python refuses more than this at a time
const CHAT_COPIED_MS = 1500;

// Lucide: what the chat buttons use besides UI.ICONS
const CHAT_ICONS = {
  clip: '<path d="m16 6-8.414 8.586a2 2 0 0 0 2.829 2.829l8.414-8.586a4 4 0 1 0-5.657-5.657l-8.379 8.551a6 6 0 1 0 8.485 8.485l8.379-8.551"/>',
  file: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>',
  retry: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
  edit: '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/><path d="m15 5 4 4"/>',
  up: '<path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/>',
  down: '<path d="M17 14V2"/><path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"/>',
  tool: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
};

const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Small discreet button with an icon (copy, retry, thumbs, paperclip...). */
function chatButton(label, glyph, onClick, extra = "") {
  const btn = UI.h("button", `ui-button ghost icon-only sm ${extra}`.trim());
  btn.type = "button";
  btn.title = label;
  btn.setAttribute("aria-label", label);
  btn.append(UI.icon(glyph, 14));
  btn.addEventListener("click", onClick);
  return btn;
}

/** `ev.dataTransfer`/`clipboardData` becomes what Python accepts: only name, size and type. */
const chatFiles = (list) =>
  [...list].slice(0, CHAT_MAX_FILES).map((f) => ({ name: f.name || "file", size: f.size, type: f.type }));

UI.kind("chat", {
  create(node) {
    const el = UI.h("div", `ui-chat${node.p.variant === "flush" ? " flush" : ""}`);
    if (node.p.max_width) el.style.setProperty("--chat-max-width", node.p.max_width);
    el.setAttribute("role", "log");
    el.setAttribute("aria-live", "polite");
    el.tabIndex = 0;
    const list = UI.h("div", "ui-chat-list");
    el.append(list);
    el._slot = list;
    el._empty = UI.h("p", "ui-chat-empty", node.p.empty || "");
    el._empty.hidden = !node.p.empty;
    el.append(el._empty);
    // only follows if the user was at the end: scrolling up lets go; returning to the end sticks again
    let stuck = true;
    const jump = chatButton(UI.t("chat.go_to_end"), UI.ICONS.arrowDown, () => {
      el.scrollTo({ top: el.scrollHeight, behavior: reducedMotion() ? "auto" : "smooth" });
    });
    jump.classList.add("ui-chat-jump");
    jump.hidden = true;
    const wrap = UI.h("div", "ui-chat-jump-wrap");
    wrap.append(jump);
    el.append(wrap);
    el.addEventListener("scroll", () => {
      const away = el.scrollHeight - el.scrollTop - el.clientHeight > CHAT_STICK_PX;
      stuck = !away;
      jump.hidden = !away;
    });
    const follow = () => {
      if (stuck) el.scrollTop = el.scrollHeight;
    };
    // a new user message always goes to the end, even with the conversation scrolled up
    new MutationObserver((changes) => {
      const sent = changes.some((c) => [...c.addedNodes].some((n) => n.classList?.contains("user")));
      if (sent) stuck = true;
      follow();
    }).observe(list, { childList: true, subtree: true, characterData: true });
    queueMicrotask(follow);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "empty") return false;
    el._empty.textContent = value || "";
    el._empty.hidden = !value;
    return true;
  },
});

function chatAvatar(p) {
  if (p.avatar) {
    const img = UI.h("img", "ui-avatar ui-chat-avatar");
    img.src = p.avatar;
    img.alt = p.name || "";
    return img;
  }
  if (!p.initials) return null;
  const el = UI.h("span", "ui-avatar ui-avatar-fallback ui-chat-avatar", p.initials);
  el.setAttribute("role", "img");
  el.setAttribute("aria-label", p.name || p.initials);
  return el;
}

function chatPaint(el, p) {
  const text = el._text;
  if (el._html !== (p.html || "")) {
    // only when the html changed: another prop (meta, name...) must not drop a selection inside the text
    el._html = p.html || "";
    text.innerHTML = el._html;
    chatTailClear(el); // the tail went with the old html
    enableCopy(text);
  }
  const shown = !!(p.text || el._tail);
  text.hidden = !shown || !!el._editing;
  const status = typeof p.pending === "string" ? p.pending : "";
  el._dots.hidden = !p.pending || !!status;
  el._status.hidden = !status;
  el._status.textContent = status;
  el.toggleAttribute("data-streaming", !!p.streaming);
  UI.chatExtras.paint(el, p);
  el.setAttribute("aria-busy", String(!!p.pending));
  el._bubble.hidden = !shown && !p.pending && !el._editing;
  if (el._by !== `${p.name}|${p.time}`) {
    el._by = `${p.name}|${p.time}`;
    el._meta.replaceChildren();
    if (p.name) el._meta.append(UI.h("span", "ui-chat-name", p.name));
    if (p.time) el._meta.append(UI.h("span", "ui-chat-time", p.time));
    el._meta.hidden = !el._meta.firstChild;
  }
}

/** The bubble becomes a field: Enter confirms (emits the new text), Esc cancels, Shift+Enter breaks the line. */
function chatEdit(el) {
  if (el._editing) return;
  const id = el._node.id;
  const ta = UI.h("textarea", "ui-input-control ui-chat-edit");
  ta.value = el._node.p.text || "";
  ta.setAttribute("aria-label", UI.t("chat.edit_message"));
  el._editing = ta;
  const close = () => {
    el._editing = null;
    ta.remove();
    chatPaint(el, el._node.p);
    el._bar.querySelector(".ui-chat-edit-btn")?.focus();
  };
  const grow = () => {
    ta.style.height = "auto";
    ta.style.height = `${Math.min(ta.scrollHeight, CHAT_INPUT_MAX_PX)}px`;
  };
  ta.addEventListener("input", grow);
  ta.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") return close();
    if (ev.key !== "Enter" || ev.shiftKey || ev.isComposing) return;
    ev.preventDefault();
    const next = ta.value;
    close();
    if (next.trim() && next !== el._node.p.text) UI.emit(id, "edit", next);
  });
  el._bubble.append(ta);
  chatPaint(el, el._node.p);
  grow();
  ta.focus();
}

/** The ready-made buttons (copy, retry, edit, thumbs): only rebuilt when these props change. */
function chatBar(el, node = el._node) {
  const p = node.p;
  const id = node.id;
  const bar = el._bar;
  bar.replaceChildren();
  if (p.version) UI.chatExtras.version(bar, p, id);
  if (p.copy) {
    const btn = chatButton(UI.t("common.copy"), UI.ICONS.copy, () => {
      navigator.clipboard?.writeText(el._node.p.text || "");
      btn.replaceChildren(UI.icon(UI.ICONS.check, 14));
      setTimeout(() => btn.replaceChildren(UI.icon(UI.ICONS.copy, 14)), CHAT_COPIED_MS);
    });
    bar.append(btn);
  }
  if (p.retry) bar.append(chatButton(UI.t("chat.retry"), CHAT_ICONS.retry, () => UI.emit(id, "retry")));
  if (p.edit) bar.append(chatButton(UI.t("common.edit"), CHAT_ICONS.edit, () => chatEdit(el), "ui-chat-edit-btn"));
  if (p.rate) {
    for (const way of ["up", "down"]) {
      const btn = chatButton(way === "up" ? UI.t("chat.good") : UI.t("chat.bad"), CHAT_ICONS[way], () =>
        UI.emit(id, "feedback", way),
      );
      btn.setAttribute("aria-pressed", String(p.feedback === way));
      bar.append(btn);
    }
  }
  bar.hidden = !bar.firstChild;
}

/** Children go to two places: agent blocks above the text, loose actions below (Python's order holds in each). */
function chatSlot(blocks, actions) {
  const pick = (el) => (el.classList.contains("ui-chat-block") ? blocks : actions);
  return {
    get children() {
      return [...blocks.children, ...actions.children];
    },
    append: (el) => pick(el).append(el),
    insertBefore(el, ref) {
      const to = pick(el);
      to.insertBefore(el, ref?.parentNode === to ? ref : null);
    },
  };
}

UI.kind("chat-message", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", `ui-chat-message ${p.role}${p.actions_visible === "always" ? " actions-always" : ""}`);
    const avatar = chatAvatar(p);
    if (avatar) el.append(avatar);
    const body = UI.h("div", "ui-chat-body");
    el._meta = UI.h("div", "ui-chat-meta");
    const blocks = UI.h("div", "ui-chat-blocks");
    el._bubble = UI.h("div", "ui-chat-bubble");
    el._text = UI.h("div", "ui-markdown ui-chat-text");
    el._dots = UI.h("span", "ui-chat-dots");
    el._dots.setAttribute("role", "status");
    el._dots.setAttribute("aria-label", UI.t("chat.responding"));
    el._dots.append(UI.h("i"), UI.h("i"), UI.h("i"));
    el._status = UI.h("span", "ui-chat-status");
    el._status.setAttribute("role", "status");
    chatTailClear(el);
    el._bubble.append(el._text, el._dots, el._status);
    el._files = UI.h("div", "ui-chat-chips ui-chat-files");
    el._foot = UI.h("div", "ui-chat-foot");
    const actions = UI.h("div", "ui-chat-actions");
    el._bar = UI.h("div", "ui-chat-bar");
    actions.append(el._foot, el._bar);
    body.append(el._meta, blocks, el._files, el._bubble, actions);
    el.append(body);
    el._slot = chatSlot(blocks, actions);
    chatPaint(el, p);
    chatBar(el, node);
    return el;
  },
  receive: (el, name, data) => UI.chatReceive(el, name, data),
  mounted: (el) => UI.emit(el._node.id, "ready"), // a streaming message with a key asks for the text it missed
  update(el, prop, value, node) {
    if (["text", "html", "pending", "name", "time", "streaming", "meta", "attachments"].includes(prop)) {
      if (prop === "streaming" && !value) chatTailClear(el); // the stream is over: the final html is what stays
      chatPaint(el, node.p);
      return true;
    }
    if (["copy", "retry", "edit", "rate", "feedback", "version", "switch"].includes(prop)) {
      chatBar(el);
      return true;
    }
    return false; // role, avatar: the core rebuilds the element
  },
});

/** A file chip (icon, name, size); the field adds the remove button, the message leaves it read-only. */
function chatChip(file) {
  const chip = UI.h("span", "ui-chat-chip");
  chip.append(UI.icon(CHAT_ICONS.file, 14), UI.h("span", "ui-chat-chip-name", file.name));
  if (file.size) chip.append(UI.h("span", "ui-chat-chip-size", file.size));
  return chip;
}

function paintChips(el, p) {
  el._chips.replaceChildren();
  (p.attachments || []).forEach((file, index) => {
    const chip = chatChip(file);
    const remove = UI.h("button", "ui-chat-chip-remove");
    remove.type = "button";
    remove.setAttribute("aria-label", UI.t("common.remove_item", { label: file.name }));
    remove.append(UI.icon(UI.ICONS.x, 12));
    remove.addEventListener("click", () => {
      UI.emit(el._node.id, "remove", index);
      el._ta.focus();
    });
    chip.append(remove);
    el._chips.append(chip);
  });
  el._chips.hidden = !el._chips.firstChild;
  el._clip.hidden = !p.attachable;
  el._clip.disabled = !!p.disabled;
}

/** Paste image and drop file on the field. On native the drag reaches Python with the real path (`drop`). */
function wireAttach(el) {
  const send = (files) => {
    if (!files.length) return;
    if (UI.webRead.on(el)) UI.webRead.send(el, [...files]);
    else UI.emit(el._node.id, "attach", chatFiles(files));
  };
  const carries = (ev) => el._node.p.attachable && [...(ev.dataTransfer?.types || [])].includes("Files");
  el._ta.addEventListener("paste", (ev) => {
    const files = [...(ev.clipboardData?.files || [])];
    if (!files.length || !el._node.p.attachable) return;
    ev.preventDefault();
    send(files);
  });
  const over = (on) => el.toggleAttribute("data-over", on);
  el.addEventListener("dragover", (ev) => {
    if (!carries(ev) || el._node.p.disabled) return;
    ev.preventDefault();
    ev.dataTransfer.dropEffect = "copy";
    over(true);
  });
  el.addEventListener("dragleave", (ev) => {
    if (!el.contains(ev.relatedTarget)) over(false);
  });
  el.addEventListener("drop", (ev) => {
    if (!carries(ev)) return;
    ev.preventDefault();
    over(false);
    if (!DROP_NATIVE && !el._node.p.disabled) send(ev.dataTransfer.files);
  });
}

UI.kind("chat-input", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-chat-input");
    el._chips = UI.h("div", "ui-chat-chips");
    el._clip = chatButton(
      UI.t("chat.attach"),
      CHAT_ICONS.clip,
      () => (UI.webRead.on(el) ? UI.webRead.pick(el) : UI.emit(el._node.id, "pick")),
      "ui-chat-clip",
    );
    const ta = UI.h("textarea", "ui-input-control ui-chat-textarea");
    ta.rows = 1;
    ta.value = p.value ?? "";
    ta.placeholder = p.placeholder || "";
    ta.disabled = !!p.disabled;
    ta.setAttribute("aria-label", p.placeholder || UI.t("chat.message"));
    const send = UI.h("button", "ui-button default icon-only md ui-chat-send");
    send.type = "button";
    send.append(UI.icon(UI.ICONS.arrowUp, 16));
    send.setAttribute("aria-label", UI.t("chat.send"));
    const stop = UI.h("button", "ui-button default icon-only md ui-chat-send");
    stop.type = "button";
    stop.append(UI.icon('<rect width="14" height="14" x="5" y="5" rx="2"/>', 16));
    stop.setAttribute("aria-label", UI.t("chat.stop"));
    el._slot = UI.h("div", "ui-chat-controls"); // the children: model picker, toggles...
    el.append(el._chips, el._clip, ta, el._slot, send, stop);
    Object.assign(el, { _ta: ta, _send: send, _stop: stop });
    paintChips(el, p);
    wireAttach(el);
    const out = typing(ta, node, (v) => UI.emit(el._node.id, "change", v));
    ta._typing = out;
    const sync = () => {
      const loading = !!el._node.p.loading;
      send.hidden = loading && !el._node.p.queue; // `queue`: the stop button joins send, it does not replace it
      stop.hidden = !loading;
      send.disabled = (!ta.value.trim() && !el._node.p.attachments?.length) || !!el._node.p.disabled;
    };
    el._sync = sync;
    const grow = () => {
      ta.style.height = "auto";
      ta.style.height = `${Math.min(ta.scrollHeight, CHAT_INPUT_MAX_PX)}px`;
      ta.style.overflowY = ta.scrollHeight > CHAT_INPUT_MAX_PX ? "auto" : "hidden";
    };
    el._grow = grow;
    const submit = () => {
      const text = ta.value;
      const p = el._node.p;
      if ((!text.trim() && !p.attachments?.length) || (p.loading && !p.queue) || p.disabled) return;
      out.flush();
      UI.emit(el._node.id, "submit", text);
      ta.value = "";
      out.schedule(); // the state also empties (and the "" echo does not rewrite the field)
      grow();
      sync();
      UI.chatCompose.refresh(el);
    };
    ta.addEventListener("input", () => {
      grow();
      sync();
      out.schedule();
    });
    ta.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter" || ev.shiftKey || ev.isComposing) return;
      ev.preventDefault();
      submit();
    });
    send.addEventListener("click", () => {
      submit();
      ta.focus();
    });
    stop.addEventListener("click", () => UI.emit(el._node.id, "stop"));
    UI.chatCompose.wire(el, node);
    queueMicrotask(() => {
      grow();
      sync();
    });
    return el;
  },
  update(el, prop, value) {
    const ta = el._ta;
    if (UI.chatCompose.update(el, prop)) return true;
    if (prop === "value") {
      if (ta._typing.pending() || ta._typing.isEcho(value ?? "")) return true;
      if (ta.value !== (value ?? "") && value !== ta._sent) ta.value = value ?? "";
      ta._sent = undefined;
      el._grow();
    } else if (prop === "placeholder") ta.placeholder = value || "";
    else if (prop === "disabled") {
      ta.disabled = !!value;
      paintChips(el, el._node.p);
    } else if (prop === "attachments" || prop === "attachable") paintChips(el, el._node.p);
    else if (prop !== "loading" && prop !== "queue") return false;
    el._sync();
    return true;
  },
});
