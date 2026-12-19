// Chat: a conversa (rola e gruda no fim), as mensagens e o campo de envio.
// `enableCopy` (content.js) e `typing` (form.js) são funções de topo do mesmo bundle.

const CHAT_STICK_PX = 48; // a que distância do fim ainda conta como "no fim"
const CHAT_INPUT_MAX_PX = 192; // limite de altura do campo antes de rolar por dentro

UI.kind("chat", {
  create(node) {
    const el = UI.h("div", "ui-chat");
    el.setAttribute("role", "log");
    el.setAttribute("aria-live", "polite");
    el.tabIndex = 0;
    const list = UI.h("div", "ui-chat-list");
    el.append(list);
    el._slot = list;
    el._empty = UI.h("p", "ui-chat-empty", node.p.empty || "");
    el._empty.hidden = !node.p.empty;
    el.append(el._empty);
    // só segue se o usuário estava no fim: rolar para cima solta; voltar ao fim gruda de novo
    let stuck = true;
    el.addEventListener("scroll", () => {
      stuck = el.scrollHeight - el.scrollTop - el.clientHeight <= CHAT_STICK_PX;
    });
    const follow = () => {
      if (stuck) el.scrollTop = el.scrollHeight;
    };
    new MutationObserver(follow).observe(list, { childList: true, subtree: true, characterData: true });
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
  text.innerHTML = p.html || "";
  text.hidden = !p.text;
  enableCopy(text);
  el._dots.hidden = !p.pending;
  el.setAttribute("aria-busy", String(!!p.pending));
  el._bubble.hidden = !p.text && !p.pending;
  el._meta.replaceChildren();
  if (p.name) el._meta.append(UI.h("span", "ui-chat-name", p.name));
  if (p.time) el._meta.append(UI.h("span", "ui-chat-time", p.time));
  el._meta.hidden = !el._meta.firstChild;
}

UI.kind("chat-message", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", `ui-chat-message ${p.role}`);
    const avatar = chatAvatar(p);
    if (avatar) el.append(avatar);
    const body = UI.h("div", "ui-chat-body");
    el._meta = UI.h("div", "ui-chat-meta");
    el._bubble = UI.h("div", "ui-chat-bubble");
    el._text = UI.h("div", "ui-markdown ui-chat-text");
    el._dots = UI.h("span", "ui-chat-dots");
    el._dots.setAttribute("role", "status");
    el._dots.setAttribute("aria-label", "Respondendo");
    el._dots.append(UI.h("i"), UI.h("i"), UI.h("i"));
    el._bubble.append(el._text, el._dots);
    const actions = UI.h("div", "ui-chat-actions");
    body.append(el._meta, el._bubble, actions);
    el.append(body);
    el._slot = actions;
    chatPaint(el, p);
    return el;
  },
  update(el, prop, _value, node) {
    if (["text", "html", "pending", "name", "time"].includes(prop)) {
      chatPaint(el, node.p);
      return true;
    }
    return false; // role, avatar: o núcleo refaz o elemento
  },
});

UI.kind("chat-input", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-chat-input");
    const ta = UI.h("textarea", "ui-input-control ui-chat-textarea");
    ta.rows = 1;
    ta.value = p.value ?? "";
    ta.placeholder = p.placeholder || "";
    ta.disabled = !!p.disabled;
    ta.setAttribute("aria-label", p.placeholder || "Mensagem");
    const send = UI.h("button", "ui-button default icon-only md ui-chat-send");
    send.type = "button";
    send.append(UI.icon(UI.ICONS.arrowUp, 16));
    send.setAttribute("aria-label", "Enviar");
    const stop = UI.h("button", "ui-button default icon-only md ui-chat-send");
    stop.type = "button";
    stop.append(UI.icon('<rect width="14" height="14" x="5" y="5" rx="2"/>', 16));
    stop.setAttribute("aria-label", "Parar");
    el.append(ta, send, stop);
    Object.assign(el, { _ta: ta, _send: send, _stop: stop });
    const out = typing(ta, node, (v) => UI.emit(el._node.id, "change", v));
    ta._typing = out;
    const sync = () => {
      const loading = !!el._node.p.loading;
      send.hidden = loading;
      stop.hidden = !loading;
      send.disabled = !ta.value.trim() || !!el._node.p.disabled;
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
      if (!text.trim() || el._node.p.loading || el._node.p.disabled) return;
      out.flush();
      UI.emit(el._node.id, "submit", text);
      ta.value = "";
      out.schedule(); // o estado também esvazia (e o eco "" não reescreve o campo)
      grow();
      sync();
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
    queueMicrotask(() => {
      grow();
      sync();
    });
    return el;
  },
  update(el, prop, value) {
    const ta = el._ta;
    if (prop === "value") {
      if (ta._typing.pending() || ta._typing.isEcho(value ?? "")) return true;
      if (ta.value !== (value ?? "") && value !== ta._sent) ta.value = value ?? "";
      ta._sent = undefined;
      el._grow();
    } else if (prop === "placeholder") ta.placeholder = value || "";
    else if (prop === "disabled") ta.disabled = !!value;
    else if (prop !== "loading") return false;
    el._sync();
    return true;
  },
});
