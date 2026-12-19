// Chat: a conversa (rola e gruda no fim), as mensagens, o campo de envio e os blocos de agente.
// `enableCopy` (content.js), `typing` (form.js) e `DROP_NATIVE` (extras.js) são de topo do mesmo bundle.

const CHAT_STICK_PX = 48; // a que distância do fim ainda conta como "no fim"
const CHAT_INPUT_MAX_PX = 192; // limite de altura do campo antes de rolar por dentro
const CHAT_MAX_FILES = 10; // o Python recusa mais que isto por vez
const CHAT_COPIED_MS = 1500;

// Lucide: o que os botões do chat usam além de UI.ICONS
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

/** Botão pequeno e discreto com ícone (cópia, tentar de novo, polegares, clipe...). */
function chatButton(label, glyph, onClick, extra = "") {
  const btn = UI.h("button", `ui-button ghost icon-only sm ${extra}`.trim());
  btn.type = "button";
  btn.title = label;
  btn.setAttribute("aria-label", label);
  btn.append(UI.icon(glyph, 14));
  btn.addEventListener("click", onClick);
  return btn;
}

/** O `ev.dataTransfer`/`clipboardData` vira o que o Python aceita: só nome, tamanho e tipo. */
const chatFiles = (list) =>
  [...list].slice(0, CHAT_MAX_FILES).map((f) => ({ name: f.name || "arquivo", size: f.size, type: f.type }));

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
    const jump = chatButton("Ir para o fim", UI.ICONS.arrowDown, () => {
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
    // uma mensagem nova do usuário sempre leva ao fim, mesmo com a conversa rolada para cima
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
  text.innerHTML = p.html || "";
  text.hidden = !p.text || !!el._editing;
  enableCopy(text);
  el._dots.hidden = !p.pending;
  el.setAttribute("aria-busy", String(!!p.pending));
  el._bubble.hidden = !p.text && !p.pending && !el._editing;
  el._meta.replaceChildren();
  if (p.name) el._meta.append(UI.h("span", "ui-chat-name", p.name));
  if (p.time) el._meta.append(UI.h("span", "ui-chat-time", p.time));
  el._meta.hidden = !el._meta.firstChild;
}

/** A bolha vira um campo: Enter confirma (emite o texto novo), Esc cancela, Shift+Enter quebra a linha. */
function chatEdit(el) {
  if (el._editing) return;
  const id = el._node.id;
  const ta = UI.h("textarea", "ui-input-control ui-chat-edit");
  ta.value = el._node.p.text || "";
  ta.setAttribute("aria-label", "Editar mensagem");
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

/** Os botões prontos (copiar, tentar de novo, editar, polegares): só se refaz quando essas props mudam. */
function chatBar(el, node = el._node) {
  const p = node.p;
  const id = node.id;
  const bar = el._bar;
  bar.replaceChildren();
  if (p.copy) {
    const btn = chatButton("Copiar", UI.ICONS.copy, () => {
      navigator.clipboard?.writeText(el._node.p.text || "");
      btn.replaceChildren(UI.icon(UI.ICONS.check, 14));
      setTimeout(() => btn.replaceChildren(UI.icon(UI.ICONS.copy, 14)), CHAT_COPIED_MS);
    });
    bar.append(btn);
  }
  if (p.retry) bar.append(chatButton("Tentar de novo", CHAT_ICONS.retry, () => UI.emit(id, "retry")));
  if (p.edit) bar.append(chatButton("Editar", CHAT_ICONS.edit, () => chatEdit(el), "ui-chat-edit-btn"));
  if (p.rate) {
    for (const way of ["up", "down"]) {
      const btn = chatButton(way === "up" ? "Gostei" : "Não gostei", CHAT_ICONS[way], () =>
        UI.emit(id, "feedback", way),
      );
      btn.setAttribute("aria-pressed", String(p.feedback === way));
      bar.append(btn);
    }
  }
  bar.hidden = !bar.firstChild;
}

/** Os filhos vão para dois lugares: blocos de agente acima do texto, ações soltas abaixo (a ordem do Python vale em cada um). */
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
    const el = UI.h("div", `ui-chat-message ${p.role}`);
    const avatar = chatAvatar(p);
    if (avatar) el.append(avatar);
    const body = UI.h("div", "ui-chat-body");
    el._meta = UI.h("div", "ui-chat-meta");
    const blocks = UI.h("div", "ui-chat-blocks");
    el._bubble = UI.h("div", "ui-chat-bubble");
    el._text = UI.h("div", "ui-markdown ui-chat-text");
    el._dots = UI.h("span", "ui-chat-dots");
    el._dots.setAttribute("role", "status");
    el._dots.setAttribute("aria-label", "Respondendo");
    el._dots.append(UI.h("i"), UI.h("i"), UI.h("i"));
    el._bubble.append(el._text, el._dots);
    const actions = UI.h("div", "ui-chat-actions");
    el._bar = UI.h("div", "ui-chat-bar");
    actions.append(el._bar);
    body.append(el._meta, blocks, el._bubble, actions);
    el.append(body);
    el._slot = chatSlot(blocks, actions);
    chatPaint(el, p);
    chatBar(el, node);
    return el;
  },
  update(el, prop, _value, node) {
    if (["text", "html", "pending", "name", "time"].includes(prop)) {
      chatPaint(el, node.p);
      return true;
    }
    if (["copy", "retry", "edit", "rate", "feedback"].includes(prop)) {
      chatBar(el);
      return true;
    }
    return false; // role, avatar: o núcleo refaz o elemento
  },
});

// ---------------------------------------------------------------- blocos de agente

/** `<details>` recolhível com título e corpo, o esqueleto de ChatThinking e ChatTool. */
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
  let label = "Pensamento";
  if (p.pending) label = "Pensando…";
  else if (p.duration != null) label = `Pensou por ${Number(p.duration.toFixed(1))}s`;
  el._label.textContent = label;
  const want = !!p.pending || !!p.open; // pensando abre; terminou, volta ao que `open` pede
  if (el._want !== want) el.open = want; // o texto cresce sem fechar o que a pessoa abriu ou fechou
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

const TOOL_STATE = { running: "Executando", done: "Concluído", error: "Erro" };

function toolSection(title, code) {
  const box = UI.h("div", "ui-chat-tool-section");
  const pre = UI.h("pre", "ui-chat-tool-code");
  pre.tabIndex = 0; // o bloco rola: precisa de foco para quem usa teclado
  pre.append(UI.h("code", "", code));
  box.append(UI.h("div", "ui-chat-tool-title", title), pre);
  return box;
}

function paintTool(el, p) {
  const status = p.status || "running";
  el.dataset.status = status;
  const wrench = UI.h("span", "ui-chat-tool-icon");
  wrench.append(UI.icon(CHAT_ICONS.tool, 14));
  el._label.replaceChildren(
    status === "running"
      ? UI.h("span", "ui-spinner")
      : UI.glyph("span", "ui-chat-tool-state", status === "done" ? "check" : "destructive", 14),
    wrench,
    UI.h("span", "ui-chat-tool-name", p.name || ""),
    UI.h("span", "ui-chat-tool-status", TOOL_STATE[status]),
  );
  el._body.replaceChildren();
  if (p.input != null) el._body.append(toolSection("Entrada", p.input));
  if (p.output != null) el._body.append(toolSection(status === "error" ? "Erro" : "Saída", p.output));
  el.classList.toggle("static", !el._body.firstChild); // sem entrada nem saída não há o que abrir
  if (!el._body.firstChild) el.open = false;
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
    el.setAttribute("aria-label", "Sugestões");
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

function paintChips(el, p) {
  el._chips.replaceChildren();
  (p.attachments || []).forEach((file, index) => {
    const chip = UI.h("span", "ui-chat-chip");
    const remove = UI.h("button", "ui-chat-chip-remove");
    remove.type = "button";
    remove.setAttribute("aria-label", `Remover ${file.name}`);
    remove.append(UI.icon(UI.ICONS.x, 12));
    remove.addEventListener("click", () => {
      UI.emit(el._node.id, "remove", index);
      el._ta.focus();
    });
    chip.append(UI.icon(CHAT_ICONS.file, 14), UI.h("span", "ui-chat-chip-name", file.name));
    if (file.size) chip.append(UI.h("span", "ui-chat-chip-size", file.size));
    chip.append(remove);
    el._chips.append(chip);
  });
  el._chips.hidden = !el._chips.firstChild;
  el._clip.hidden = !p.attachable;
  el._clip.disabled = !!p.disabled;
}

/** Colar imagem e soltar arquivo no campo. No nativo o arrasto chega ao Python com o caminho real (`drop`). */
function wireAttach(el) {
  const send = (files) => files.length && UI.emit(el._node.id, "attach", chatFiles(files));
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
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-chat-input");
    el._chips = UI.h("div", "ui-chat-chips");
    el._clip = chatButton("Anexar arquivo", CHAT_ICONS.clip, () => UI.emit(el._node.id, "pick"), "ui-chat-clip");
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
    el.append(el._chips, el._clip, ta, send, stop);
    Object.assign(el, { _ta: ta, _send: send, _stop: stop });
    paintChips(el, p);
    wireAttach(el);
    const out = typing(ta, node, (v) => UI.emit(el._node.id, "change", v));
    ta._typing = out;
    const sync = () => {
      const loading = !!el._node.p.loading;
      send.hidden = loading;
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
      if ((!text.trim() && !p.attachments?.length) || p.loading || p.disabled) return;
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
    else if (prop === "disabled") {
      ta.disabled = !!value;
      paintChips(el, el._node.p);
    } else if (prop === "attachments" || prop === "attachable") paintChips(el, el._node.p);
    else if (prop !== "loading") return false;
    el._sync();
    return true;
  },
});
