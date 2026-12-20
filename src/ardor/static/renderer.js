// Gerado por tools/build.py a partir de frontend/src. Não edite aqui.
// ---- src/00-core.js
// Núcleo do renderizador: recebe a árvore e os patches do Python e aplica no DOM.
// Não guarda estado de app: quem decide o que mudou é o Python. Os componentes se registram com UI.kind().

const UI = {
  kinds: Object.create(null),
  els: new Map(), // id -> elemento: os patches chegam por id, sem procurar no DOM
  transport: null,
  keys: new Set(),
  theme: "system",
  vendor: {},
};
window.UI = UI;

const SPACING_REM = 0.25; // escala do Tailwind: gap=4 → 1rem

/**
 * Registra um tipo: { create(node, ui) -> el, update?(el, prop, value, node) -> true, leaf?, leave? (sai animado),
 * removed?(el) (roda antes de o nó sair do DOM: solta ouvintes de document e manda o que ficou pendente) }
 */
UI.kind = (name, spec) => {
  UI.kinds[name] = spec;
};

/** Manda um evento ao Python, se o nó tiver handler para ele (o que ninguém escuta não atravessa a ponte). */
UI.emit = (id, name, data = null) => {
  const el = UI.els.get(id);
  if (el && !(el._node.on || []).includes(name)) return;
  UI.transport.event(id, name, data);
};

const SCROLL_THROTTLE_MS = 100; // `on_scroll`: o intervalo entre eventos enquanto se rola
const SCROLL_EDGE_PX = 8; // a que distância da borda ainda conta como "no começo" / "no fim"

/** `on_scroll`: manda {top, at_top, at_bottom} no máximo a cada SCROLL_THROTTLE_MS, e na hora quando a área
 *  chega a uma borda ou sai dela. */
UI.watchScroll = (el, id) => {
  let last = null;
  let timer = 0;
  const read = () => ({
    top: Math.max(0, Math.round(el.scrollTop)),
    at_top: el.scrollTop <= SCROLL_EDGE_PX,
    at_bottom: el.scrollHeight - el.scrollTop - el.clientHeight <= SCROLL_EDGE_PX,
  });
  const send = () => {
    timer = 0;
    last = read();
    UI.emit(id, "scroll", last);
  };
  el.addEventListener(
    "scroll",
    () => {
      const now = read();
      if (last && (last.at_top !== now.at_top || last.at_bottom !== now.at_bottom)) {
        clearTimeout(timer);
        send();
      } else if (!timer) timer = setTimeout(send, SCROLL_THROTTLE_MS);
    },
    { passive: true },
  );
};

/** Texto com marcação em linha: `html` vem só do `inline` do Python (já escapado); sem ele, texto puro. */
UI.rich = (el, text, html) => {
  el.classList.toggle("ui-rich", html != null);
  if (html != null) el.innerHTML = html;
  else el.textContent = text ?? "";
};

/** Converte um tamanho: número (ou texto só de dígitos, "18") = escala do Tailwind; outro texto = CSS como veio. */
UI.size = (v) => (typeof v === "number" || /^\d+(\.\d+)?$/.test(v) ? `${Number(v) * SPACING_REM}rem` : v);

UI.h = (tag, cls, text) => {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text != null) el.textContent = text;
  return el;
};

const KEY_NAMES = { ctrl: "Ctrl", alt: "Alt", shift: "Shift", meta: "⌘", up: "↑", down: "↓", left: "←", right: "→" };

/** Atalho como teclas separadas com "+" entre elas: "ctrl+k" → [Ctrl] + [K]. Uma tecla só vira um chip. */
UI.kbd = (keys) => {
  const names = String(keys)
    .split(/\+(?=.)/)
    .map((key) => KEY_NAMES[key.toLowerCase()] || key.charAt(0).toUpperCase() + key.slice(1));
  const chips = names.map((name) => UI.h("kbd", "ui-kbd", name));
  if (chips.length === 1) return chips[0];
  const box = UI.h("span", "ui-kbd-group");
  box.setAttribute("role", "img");
  box.setAttribute("aria-label", names.join("+"));
  chips.forEach((chip, i) => {
    if (i) {
      const plus = UI.h("span", "ui-kbd-plus", "+");
      plus.setAttribute("aria-hidden", "true");
      box.append(plus);
    }
    box.append(chip);
  });
  return box;
};

// Libs de terceiros dos extras (ardor[mermaid], ardor[map]), carregadas só quando um componente pede.
// `UI.vendor[nome]` é a URL da pasta da lib; quem sabe é o transporte (mensagem de montagem).
const VENDOR = { mermaid: ["mermaid.min.js"], leaflet: ["leaflet.css", "leaflet.js"] };
const vendorLoads = new Map();

/** Injeta os arquivos de `vendor/` de uma lib uma vez só; devolve a Promise (a mesma nas próximas chamadas). */
UI.load = (name) => {
  if (!vendorLoads.has(name)) {
    const load = (file) =>
      new Promise((resolve, reject) => {
        const css = file.endsWith(".css");
        const el = document.createElement(css ? "link" : "script");
        if (css) el.rel = "stylesheet";
        el[css ? "href" : "src"] = `${UI.vendor[name]}/${file}`;
        el.onload = resolve;
        el.onerror = () => reject(new Error(`ardor: ${file} não carregou`));
        document.head.append(el);
      });
    const all = UI.vendor[name]
      ? Promise.all(VENDOR[name].map(load))
      : Promise.reject(new Error(`ardor: ${name} não instalado`));
    all.catch(() => vendorLoads.delete(name)); // tenta de novo na próxima vez
    vendorLoads.set(name, all);
  }
  return vendorLoads.get(name);
};

/** Ícone Lucide: o Python manda o conteúdo interno do SVG (dado da própria lib, não do usuário). */
UI.icon = (inner, size = 16) => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [k, v] of Object.entries({
    viewBox: "0 0 24 24",
    width: size,
    height: size,
    fill: "none",
    stroke: "currentColor",
    "stroke-width": 2,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    "aria-hidden": "true",
  }))
    svg.setAttribute(k, v);
  svg.classList.add("ui-icon");
  svg.innerHTML = inner;
  return svg;
};

/** Ícones Lucide que o próprio renderizador usa (setas, fechar, marcar). */
UI.ICONS = {
  check: '<path d="M20 6 9 17l-5-5"/>',
  copy: '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 18 6-6-6-6"/>',
  left: '<path d="m15 18-6-6 6-6"/>',
  up: '<path d="m18 15-6-6-6 6"/>',
  updown: '<path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/>',
  arrowUp: '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
  arrowDown: '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  success: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  warning:
    '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  destructive: '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
  star: '<path d="M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z"/>',
};

/** Botão ou span com um ícone de UI.ICONS dentro. */
UI.glyph = (tag, cls, name, size = 16) => {
  const el = UI.h(tag, cls);
  el.append(UI.icon(UI.ICONS[name], size));
  return el;
};

/** Rótulo de campo; `p.info` põe um ⓘ com a dica numa bolha (hover ou foco). */
UI.label = (p, tag = "span") => {
  const label = UI.h(tag, "ui-label", p.label);
  if (!p.info) return label;
  const tip = UI.h("span", "ui-tooltip-wrap ui-label-info");
  const btn = UI.glyph("button", "ui-label-info-btn", "info", 13);
  btn.type = "button";
  btn.setAttribute("aria-label", p.info);
  const bubble = UI.h("span", "ui-tooltip-bubble", p.info);
  bubble.setAttribute("role", "tooltip");
  bubble.setAttribute("aria-hidden", "true");
  tip.append(btn, bubble);
  label.append(tip);
  return label;
};

// ---------------------------------------------------------------- props comuns a todo componente

const ALIGN = { start: "flex-start", end: "flex-end", center: "center", stretch: "stretch", baseline: "baseline" };
const JUSTIFY = { ...ALIGN, between: "space-between", around: "space-around", evenly: "space-evenly" };

const common = {
  gap: (el, v) => el.style.setProperty("--gap", v == null ? "" : UI.size(v)),
  pad: (el, v) => {
    el.style.padding = v == null ? "" : UI.size(v);
  },
  grow: (el, v) => el.classList.toggle("ui-grow", !!v),
  width: (el, v) => {
    el.style.width = v == null ? "" : UI.size(v);
  },
  height: (el, v) => {
    el.style.height = v == null ? "" : UI.size(v);
  },
  align: (el, v) => {
    el.style.alignItems = v == null ? "" : ALIGN[v] || v;
  },
  justify: (el, v) => {
    el.style.justifyContent = v == null ? "" : JUSTIFY[v] || v;
  },
  hidden: (el, v) => {
    el.hidden = !!v;
  },
  tooltip: (el, v) => {
    if (v == null) el.removeAttribute("title");
    else el.title = v;
  },
  cls: (el, v) => {
    for (const c of el._extra || []) el.classList.remove(c);
    el._extra = v ? String(v).split(/\s+/).filter(Boolean) : [];
    for (const c of el._extra) el.classList.add(c);
  },
  css: (el, v) => {
    for (const k of el._css || []) el.style.removeProperty(k);
    el._css = [];
    for (const [k, val] of Object.entries(v || {})) {
      const name = k.replace(/_/g, "-");
      el.style.setProperty(name, typeof val === "number" ? `${val}px` : val);
      el._css.push(name);
    }
  },
};

function applyCommon(el, name, value, node) {
  const fn = common[name];
  if (!fn) return false;
  fn(el, value, node);
  return true;
}

// ---------------------------------------------------------------- montar

UI.slot = (el) => el._slot || el;

UI.build = (node) => {
  const spec = UI.kinds[node.t] || UI.kinds.box;
  const el = spec.create(node, UI);
  el.dataset.id = node.id;
  if (node.k != null) el.dataset.key = node.k;
  el._node = node;
  el._spec = spec;
  UI.els.set(node.id, el);
  for (const [name, value] of Object.entries(node.p || {})) applyCommon(el, name, value, node);
  if (!spec.leaf) for (const child of node.c || []) UI.slot(el).append(UI.build(child));
  spec.mounted?.(el, node);
  return el;
};

/** Tira do mapa o elemento e os de dentro; só os que o mapa ainda aponta (um nó reinserido com o mesmo id fica). */
function forget(el) {
  for (const e of [el, ...el.querySelectorAll("[data-id]")]) {
    e._spec?.removed?.(e); // ainda no DOM e no mapa: pode mandar o último evento
    const id = Number(e.dataset.id);
    if (UI.els.get(id) === e) UI.els.delete(id);
  }
}

// ---------------------------------------------------------------- saída animada

const EXIT_TIMEOUT_MS = 500; // rede de segurança: uma animação que nunca termina não segura o nó para sempre

/**
 * Saída animada, o mecanismo único: marca `data-state="closed"` (o CSS da saída liga nisso) e chama `done` quando
 * as animações do nó terminarem. Sem animação (desligadas, ou o CSS não tem saída) `done` roda na hora.
 * Animação infinita (spinner) não conta: nunca terminaria.
 */
UI.exit = (el, done) => {
  el.dataset.state = "closed";
  const running = el
    .getAnimations({ subtree: true })
    .filter((a) => a.effect.getComputedTiming().iterations !== Infinity);
  if (!running.length) return done();
  const timeout = new Promise((resolve) => setTimeout(resolve, EXIT_TIMEOUT_MS));
  Promise.race([Promise.allSettled(running.map((a) => a.finished)), timeout]).then(done);
};

/** Mostra ou esconde (`hidden`) um elemento com entrada e saída; o CSS anima `data-state="open"` e `"closed"`. */
UI.setOpen = (el, open) => {
  el.dataset.state = open ? "open" : "closed";
  if (open) el.hidden = false;
  else
    UI.exit(el, () => {
      if (el.dataset.state === "closed") el.hidden = true; // reaberto durante a saída: fica
    });
};

/** Roda de novo a animação de entrada do elemento (a mesma CSS, sem criar outro nó). */
UI.replay = (el) => {
  el.style.animation = "none";
  void el.offsetWidth; // força o recálculo de estilo: sem isso o navegador junta as duas mudanças
  el.style.animation = "";
};

/** Reconstrói um elemento com as props novas, levando junto os filhos que já existem. */
function rebuild(el) {
  const node = el._node;
  const kids = [...UI.slot(el).children].filter((c) => c.dataset?.id);
  el._spec.removed?.(el); // só ele: os filhos passam ao novo
  const fresh = UI.build({ ...node, c: [] });
  for (const kid of kids) UI.slot(fresh).append(kid);
  el.replaceWith(fresh);
  UI.els.set(node.id, fresh);
}

// ---------------------------------------------------------------- patches

/** No modo dev, um patch para um nó que não existe avisa (um bug já ficou escondido por esse silêncio). */
function missing(op, id) {
  if (UI.dev) console.warn(`ardor: patch ${op} para o nó ${id}, que não existe`);
}

const ops = {
  set(id, prop, value) {
    const el = UI.els.get(id);
    if (!el) return missing("set", id);
    const node = el._node;
    if (prop === "$on") {
      node.on = value;
      return;
    }
    if (value == null) delete node.p[prop];
    else node.p[prop] = value;
    if (el._spec.update?.(el, prop, value, node) === true) return;
    if (applyCommon(el, prop, value, node)) return;
    rebuild(el); // o componente não sabe atualizar essa prop: refaz o elemento, mantendo os filhos
  },
  insert(parentId, index, node) {
    const parent = UI.els.get(parentId);
    if (!parent) return missing("insert", parentId);
    const slot = UI.slot(parent);
    const kids = [...slot.children].filter((c) => c.dataset?.id);
    slot.insertBefore(UI.build(node), kids[index] || null);
  },
  remove(id) {
    const el = UI.els.get(id);
    if (!el) return missing("remove", id);
    forget(el);
    if (!el._spec.leave) return el.remove();
    // sai animado: deixa de ser um nó (sem data-id nem key, ninguém o acha nem o conta no índice) e some no fim
    el.removeAttribute("data-id");
    el.removeAttribute("data-key");
    if (el instanceof HTMLDialogElement && el.open) {
      el._syncing = true; // <dialog> aberto: fecha sem avisar o Python (foi ele que mandou remover)
      el.close();
    }
    UI.exit(el, () => el.remove());
  },
  replace(id, node) {
    const el = UI.els.get(id);
    if (!el) return missing("replace", id);
    forget(el);
    el.replaceWith(UI.build(node));
  },
  order(parentId, ids) {
    const parent = UI.els.get(parentId);
    if (!parent) return;
    const slot = UI.slot(parent);
    for (const id of ids) {
      const el = UI.els.get(id);
      if (el) slot.append(el); // append move o elemento para o fim, na ordem nova
    }
  },
  theme: (mode) => UI.setTheme(mode),
  title: (text) => {
    document.title = text;
  },
  toast: (props) => UI.toast(props),
  dialog: (props) => UI.dialog(props),
  copy: (text) => navigator.clipboard?.writeText(text),
  focus(key) {
    const el = byKey(key);
    const target = el?.matches("input,textarea,select,button")
      ? el
      : el?.querySelector("input,textarea,select,button,[tabindex]");
    (target || el)?.focus();
  },
  scroll: (key) => byKey(key)?.scrollIntoView({ behavior: "smooth", block: "nearest" }),
};

function byKey(key) {
  return document.querySelector(`[data-key="${CSS.escape(String(key))}"]`);
}

// ---------------------------------------------------------------- mensagens do Python

UI.receive = (msg) => {
  if (msg.op === "mount") return mount(msg);
  if (msg.op === "patch") {
    for (const [op, ...args] of msg.patches) {
      try {
        ops[op]?.(...args);
      } catch (err) {
        console.error("ardor: patch falhou", op, args, err);
      }
    }
  }
};

function mount(msg) {
  document.title = msg.title || document.title;
  setStyle("ardor-tokens", msg.tokens);
  setStyle("ardor-user", `@layer user{${(msg.css || []).join("\n")}}`);
  UI.keys = new Set(msg.keys || []);
  UI.dev = !!msg.dev;
  UI.vendor = msg.vendor || {};
  UI.setTheme(msg.theme);
  document.documentElement.classList.toggle("compact", msg.density === "compact");
  UI.toastPosition = msg.toast_position || "bottom-right";
  document.getElementById("ui-toasts")?.setAttribute("data-position", UI.toastPosition);
  // o JS do usuário roda antes de montar: os tipos que ele registra (UI.kind) já valem na 1ª montagem
  for (const code of msg.js || []) {
    if (UI._loaded?.has(code)) continue;
    const script = document.createElement("script");
    script.textContent = code;
    document.head.append(script);
    UI._loaded = (UI._loaded || new Set()).add(code);
  }
  for (const el of UI.els.values()) el._spec?.removed?.(el);
  UI.els.clear();
  document.getElementById("root").replaceChildren(UI.build(msg.tree));
}

function setStyle(id, css) {
  let el = document.getElementById(id);
  if (!el) {
    el = document.createElement("style");
    el.id = id;
    document.head.append(el);
  }
  el.textContent = css || "";
}

// ---------------------------------------------------------------- tema

const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
UI.setTheme = (mode) => {
  UI.theme = mode || "system";
  const dark = UI.theme === "dark" || (UI.theme === "system" && darkQuery.matches);
  document.documentElement.classList.toggle("dark", dark);
  document.documentElement.style.colorScheme = dark ? "dark" : "light";
};
darkQuery.addEventListener("change", () => UI.theme === "system" && UI.setTheme("system"));

// ---------------------------------------------------------------- atalhos da app

// Link para fora nunca navega dentro da janela da app: lá a página de destino receberia a ponte com o Python.
// Abre em outra janela, que o pywebview entrega ao navegador do sistema.
document.addEventListener(
  "click",
  (ev) => {
    const a = ev.target.closest?.("a[href]");
    if (!a || a.target === "_blank" || a.protocol === "javascript:" || a.origin === location.origin) return;
    ev.preventDefault();
    window.open(a.href, "_blank", "noopener");
  },
  true,
);
document.addEventListener("submit", (ev) => ev.target.getAttribute("action") && ev.preventDefault(), true); // idem: <form action>

// botões laterais do mouse: 3 volta, 4 avança no histórico de páginas
document.addEventListener("mouseup", (ev) => {
  if (ev.button !== 3 && ev.button !== 4) return;
  ev.preventDefault();
  UI.transport.event("app", "nav", ev.button === 3 ? -1 : 1);
});

const MODS = ["ctrl", "alt", "shift", "meta"];
document.addEventListener("keydown", (ev) => {
  if (!UI.keys.size || ev.repeat) return;
  const key = ev.key.length === 1 ? ev.key.toLowerCase() : ev.key.toLowerCase();
  if (MODS.includes(key)) return;
  const combo = [...MODS.filter((m) => ev[`${m}Key`]), key].join("+");
  // tecla sem Ctrl/Alt/Meta é do campo, do diálogo ou do popup em foco (Esc fecha a paleta, não limpa a seleção da app)
  const plain = !ev.ctrlKey && !ev.altKey && !ev.metaKey;
  const local =
    ev.target instanceof Element &&
    ev.target.closest("input, textarea, select, [contenteditable], dialog[open], :popover-open");
  if (ev.defaultPrevented || (plain && local)) return;
  if (UI.keys.has(combo)) {
    ev.preventDefault();
    UI.transport.event("app", "key", combo);
  }
});

// ---- src/10-effects.js
// Efeitos de tela pedidos pelo Python: toasts e diálogos prontos (confirm, prompt, choose, alert).

const TOAST_MAX = 4;

/** Fecha o toast com a saída em fade (de novo não faz nada). */
function dismiss(toast) {
  if (toast.dataset.state !== "closed") UI.exit(toast, () => toast.remove());
}

UI.toast = ({ text, tone = "default", description, duration = 4 }) => {
  let region = document.getElementById("ui-toasts");
  if (!region) {
    region = UI.h("section", "ui-toasts");
    region.id = "ui-toasts";
    region.setAttribute("aria-live", "polite");
    region.setAttribute("aria-label", "Avisos");
    region.dataset.position = UI.toastPosition || "bottom-right";
    document.body.append(region);
  }
  const toast = UI.h("div", `ui-toast ${tone}`);
  toast.setAttribute("role", tone === "destructive" ? "alert" : "status");
  if (UI.ICONS[tone]) toast.append(UI.glyph("span", "ui-toast-icon", tone));
  toast.append(UI.h("div", "ui-toast-title", text));
  if (description) toast.append(UI.h("div", "ui-toast-description", description));
  const close = UI.glyph("button", "ui-toast-close", "x", 14);
  close.type = "button";
  close.setAttribute("aria-label", "Fechar aviso");
  close.addEventListener("click", () => dismiss(toast));
  toast.append(close);
  region.append(toast);
  while (region.children.length > TOAST_MAX) region.firstElementChild.remove();
  if (duration > 0) setTimeout(() => dismiss(toast), duration * 1000);
};

/** Diálogo pronto sobre <dialog>: foco preso, Esc e fundo inerte vêm do navegador. */
UI.dialog = ({
  id,
  kind,
  title,
  message,
  yes = "OK",
  no = "Cancelar",
  destructive,
  initial = "",
  placeholder = "",
  options = [],
}) => {
  const dlg = UI.h("dialog", "ui-dialog ui-dialog-small");
  const form = UI.h("form", "ui-dialog-body");
  form.method = "dialog";
  if (title) form.append(UI.h("h2", "ui-dialog-title", title));
  form.append(UI.h("p", "ui-dialog-description", message));
  let input = null;
  if (kind === "prompt") {
    input = UI.h("input", "ui-input-control");
    input.value = initial;
    input.placeholder = placeholder;
    input.setAttribute("aria-label", title || message);
    const box = UI.h("div", "ui-input");
    box.append(input);
    form.append(box);
  }
  let picked = null;
  for (const option of options) {
    const pick = UI.h("button", "ui-button outline md", option);
    pick.value = "yes";
    pick.addEventListener("click", () => (picked = option));
    form.append(pick);
  }
  const footer = UI.h("div", "ui-dialog-footer");
  if (kind !== "alert") {
    const cancel = UI.h("button", "ui-button outline md", no);
    cancel.value = "no";
    footer.append(cancel);
  }
  const ok = UI.h("button", `ui-button ${destructive ? "destructive" : "primary"} md`, yes);
  ok.value = "yes";
  if (kind !== "choose") footer.append(ok);
  form.append(footer);
  dlg.append(form);
  document.body.append(dlg);
  dlg.addEventListener("close", () => {
    const reply = dlg.returnValue === "yes" ? "yes" : "no";
    if (kind !== "alert") UI.transport.event(id, reply, input ? input.value : picked);
    UI.exit(dlg, () => dlg.remove()); // o <dialog> fecha com a transição; sai do DOM no fim
  });
  dlg.showModal();
  (input || (kind === "choose" ? form.querySelector("button") : ok)).focus();
};

// ---- src/kinds/base.js
// Tipos básicos: a raiz, caixas sem estilo, texto, HTML de t-string e elemento genérico.

UI.kind("view", { create: () => UI.h("div", "ui-view") });
UI.kind("box", { create: () => UI.h("div", "ui-box") });
UI.kind("fragment", { create: () => UI.h("div", "ui-fragment") });

const TEXT_CLASSES = ["muted", "truncate", "mono"];
function textClasses(el, p) {
  for (const c of TEXT_CLASSES) el.classList.toggle(c, !!p[c]);
  el.dataset.size = p.size || "";
  el.dataset.weight = p.weight || "";
}

UI.kind("text", {
  leaf: true,
  create(node) {
    const el = UI.h("p", "ui-text", node.p.text);
    textClasses(el, node.p);
    return el;
  },
  update(el, prop, value, node) {
    if (prop === "text") el.textContent = value ?? "";
    else if (["muted", "truncate", "size", "weight", "mono"].includes(prop)) textClasses(el, node.p);
    else return false;
    return true;
  },
});

// HTML vindo de uma t-string: o Python já escapou os valores; cliques em data-on-* viram eventos.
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

// ---- src/kinds/blocks-menu.js
// BlockEditor, parte 2: o menu "/" de tipos (listbox, teclado e busca) e a barra flutuante de formatação.
// Os dois painéis são `popover="manual"` (o foco fica no texto) e usam o posicionamento de popover.js.

const BLOCKS_MENU_MAX_QUERY = 30; // caracteres depois da "/" em que o menu ainda acompanha a busca
// [tipo, atalho de markdown mostrado à direita, glifo, palavras extras da busca]
const BLOCKS_MENU = [
  ["paragraph", "", "Aa", "texto paragrafo normal"],
  ["h1", "#", "H1", "titulo heading grande"],
  ["h2", "##", "H2", "titulo heading medio"],
  ["h3", "###", "H3", "titulo heading pequeno"],
  ["bullet", "-", "•", "lista marcadores bullet"],
  ["number", "1.", "1.", "lista numerada ordenada"],
  ["todo", "[]", "☐", "tarefa checkbox todo"],
  ["quote", ">", "❝", "citacao quote"],
  ["code", "```", "</>", "codigo code"],
  ["callout", "", "i", "aviso callout destaque"],
  ["divider", "---", "—", "divisor linha separador"],
];
const BLOCKS_BAR_GAP = 8; // px entre a barra e a seleção
const BLOCKS_BAR_ACTIONS = [
  ["bold", "B", "Negrito (Ctrl+B)"],
  ["italic", "I", "Itálico (Ctrl+I)"],
  ["code", "</>", "Código (Ctrl+E)"],
  ["link", "Link", "Link (Ctrl+K)"],
];

const blocksPlain = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

// ---------------------------------------------------------------- menu "/"

function blocksMenuItems(query) {
  const q = blocksPlain(query.trim());
  return BLOCKS_MENU.filter(([type, , , words]) => blocksPlain(`${BLOCK_LABELS[type]} ${words}`).includes(q));
}

/** Abre, atualiza ou fecha o menu conforme o texto antes do cursor: "/" no começo do bloco e a busca depois dela. */
function blocksMenuCheck(el, t, b) {
  const sel = getSelection();
  if (b.type === "code" || !sel.rangeCount || !t.contains(sel.anchorNode)) return blocksMenuClose(el);
  const [head] = blocksSplit(t, b.type);
  if (el._quiet === b.id && head.startsWith("/")) return blocksMenuClose(el);
  el._quiet = null;
  const items = head.startsWith("/") && head.length <= BLOCKS_MENU_MAX_QUERY + 1 ? blocksMenuItems(head.slice(1)) : [];
  if (!items.length) return blocksMenuClose(el);
  if (!el._panel) {
    const panel = UI.h("div", "ui-menu ui-blocks-menu");
    panel.setAttribute("popover", "manual");
    panel.setAttribute("role", "listbox");
    panel.setAttribute("aria-label", "Tipos de bloco");
    panel.id = `ui-blocks-menu-${el._node.id}`;
    el.append(panel);
    el._panel = panel;
  }
  el._menu = { id: b.id, t, items, active: 0 };
  blocksMenuDraw(el);
  if (!el._panel.matches(":popover-open")) el._panel.showPopover();
  positionPanel(el._panel, t, { side: "bottom", align: "start" });
  t.setAttribute("aria-haspopup", "listbox");
  t.setAttribute("aria-expanded", "true");
  t.setAttribute("aria-controls", el._panel.id);
}

function blocksMenuDraw(el) {
  const m = el._menu;
  el._panel.replaceChildren(
    ...m.items.map(([type, hint, glyph], k) => {
      const item = UI.h("button", "ui-menu-item");
      item.type = "button";
      item.id = `${el._panel.id}-${type}`;
      item.tabIndex = -1;
      item.setAttribute("role", "option");
      item.append(UI.h("span", "ui-blocks-glyph", glyph), UI.h("span", "ui-menu-text", BLOCK_LABELS[type]));
      if (hint) item.append(UI.h("span", "ui-menu-shortcut", hint));
      item.addEventListener("pointerdown", (ev) => ev.preventDefault()); // o foco fica no texto
      item.addEventListener("pointerenter", () => {
        m.active = k;
        blocksMenuPaint(el);
      });
      item.addEventListener("click", () => blocksMenuPick(el, type));
      return item;
    }),
  );
  blocksMenuPaint(el);
}

function blocksMenuPaint(el) {
  const m = el._menu;
  [...el._panel.children].forEach((item, k) => {
    item.setAttribute("aria-selected", String(k === m.active));
    if (k === m.active) {
      m.t.setAttribute("aria-activedescendant", item.id);
      item.scrollIntoView({ block: "nearest" });
    }
  });
}

function blocksMenuPick(el, type) {
  const m = el._menu;
  const b = el._blocks[blocksFind(el, m.id)];
  const [, tail] = blocksSplit(m.t, b.type); // o que vem depois do cursor fica no bloco; a "/busca" some
  blocksMenuClose(el);
  blocksRetype(el, b, type, tail);
}

function blocksMenuClose(el) {
  if (!el._menu) return;
  const t = el._menu.t;
  el._menu = null;
  if (el._panel.matches(":popover-open")) el._panel.hidePopover();
  for (const a of ["aria-haspopup", "aria-expanded", "aria-controls", "aria-activedescendant"]) t.removeAttribute(a);
}

function blocksMenuKey(el, ev) {
  const m = el._menu;
  const step = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
  if (step) {
    m.active = (m.active + step + m.items.length) % m.items.length;
    blocksMenuPaint(el);
  } else if (ev.key === "Enter" || ev.key === "Tab") blocksMenuPick(el, m.items[m.active][0]);
  else if (ev.key === "Escape") {
    el._quiet = m.id;
    blocksMenuClose(el);
    ev.stopPropagation(); // não fecha o diálogo em volta
  } else return false;
  ev.preventDefault();
  return true;
}

// Setas e Home/End mexem no cursor sem digitar: confere de novo se ele ainda está depois da "/".
function blocksMenuKeyup(el, t, ev) {
  if (!el._menu || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(ev.key)) return;
  blocksMenuCheck(el, t, el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)]);
}

// ---------------------------------------------------------------- barra flutuante

function blocksBarInit(el) {
  const panel = UI.h("div", "ui-menu ui-blocks-bar");
  panel.setAttribute("popover", "manual");
  panel.setAttribute("role", "toolbar");
  panel.setAttribute("aria-label", "Formatação do texto");
  const buttons = BLOCKS_BAR_ACTIONS.map(([name, label, tip]) => {
    const btn = UI.h("button", `ui-button ghost sm ui-blocks-bar-${name}`, label);
    btn.type = "button";
    btn.title = tip;
    btn.setAttribute("aria-label", tip);
    btn.addEventListener("pointerdown", (ev) => ev.preventDefault()); // não tira a seleção do texto
    btn.addEventListener("click", () => blocksBarAct(el, name));
    return btn;
  });
  const input = UI.h("input", "ui-blocks-bar-url");
  input.placeholder = "https://";
  input.setAttribute("aria-label", "Endereço do link");
  input.addEventListener("keydown", (ev) => blocksLinkKey(el, ev));
  panel.append(...buttons, input);
  el._bar = { panel, buttons, input, t: null, range: null, linking: false };
  el.append(panel);
  el._onSel = () => el.isConnected && blocksBarSync(el); // `removed` do kind solta o ouvinte
  document.addEventListener("selectionchange", el._onSel);
}

function blocksBarText(el) {
  const sel = getSelection();
  const node = sel.anchorNode?.nodeType === Node.ELEMENT_NODE ? sel.anchorNode : sel.anchorNode?.parentElement;
  const t = node?.closest(".ui-block-text");
  const ok = t && el.contains(t) && t.contentEditable === "true" && !sel.isCollapsed && t.contains(sel.focusNode);
  return ok ? t : null;
}

/** Mostra a barra sobre o texto selecionado (só em bloco de texto) e marca o que já está aplicado. */
function blocksBarSync(el) {
  const bar = el._bar;
  if (bar.linking) return;
  const t = blocksBarText(el);
  if (!t) return bar.panel.matches(":popover-open") && bar.panel.hidePopover();
  bar.t = t;
  bar.panel.classList.remove("linking");
  if (!bar.panel.matches(":popover-open")) bar.panel.showPopover();
  const rect = getSelection().getRangeAt(0).getBoundingClientRect();
  positionPanel(bar.panel, null, { point: { x: rect.left, y: rect.top - bar.panel.offsetHeight - BLOCKS_BAR_GAP } });
  const anchor = getSelection().anchorNode;
  const within = (tag) => (anchor.nodeType === Node.ELEMENT_NODE ? anchor : anchor.parentElement).closest(tag);
  const on = {
    bold: document.queryCommandState("bold"),
    italic: document.queryCommandState("italic"),
    code: !!within("code"),
    link: !!within("a"),
  };
  for (const [k, [name]] of BLOCKS_BAR_ACTIONS.entries()) bar.buttons[k].setAttribute("aria-pressed", String(on[name]));
}

function blocksBarAct(el, name) {
  const t = el._bar.t;
  if (!t) return;
  if (name === "link") blocksLinkOpen(el, t);
  else blocksApply(el, t, { bold: "b", italic: "i", code: "e" }[name]);
}

function blocksLinkOpen(el, t) {
  const sel = getSelection();
  const bar = el._bar;
  if (!sel.rangeCount || sel.isCollapsed || !t.contains(sel.anchorNode)) return;
  blocksBarSync(el);
  const node = sel.anchorNode.nodeType === Node.ELEMENT_NODE ? sel.anchorNode : sel.anchorNode.parentElement;
  bar.range = sel.getRangeAt(0).cloneRange();
  bar.linking = true;
  bar.panel.classList.add("linking");
  bar.input.value = node.closest("a")?.getAttribute("href") || "";
  bar.input.removeAttribute("aria-invalid");
  bar.input.focus();
}

function blocksLinkKey(el, ev) {
  const bar = el._bar;
  if (ev.key !== "Enter" && ev.key !== "Escape") return;
  ev.preventDefault();
  ev.stopPropagation();
  let url = bar.input.value.trim();
  if (ev.key === "Enter" && url && !/^[a-z][a-z0-9+.-]*:/i.test(url)) url = `https://${url}`;
  if (ev.key === "Enter" && url && (!BLOCKS_SAFE_LINK.test(url) || /[\s()]/.test(url))) {
    bar.input.setAttribute("aria-invalid", "true"); // só http, https e mailto, sem espaço nem parêntese
    return;
  }
  bar.linking = false;
  bar.t.focus();
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(bar.range);
  if (ev.key === "Enter") {
    if (url) document.execCommand("createLink", false, url);
    else document.execCommand("unlink");
    blocksInput(el, bar.t);
  }
  blocksBarSync(el);
}

// usadas por blocks.js: o Biome olha um arquivo por vez e as daria como sem uso
UI.blocksMenu = { blocksMenuKey, blocksMenuKeyup, blocksBarInit };

// ---- src/kinds/blocks.js
// BlockEditor: editor de texto em blocos. Cada bloco é um `contenteditable`; o texto vai e volta ao Python como
// markdown de linha (negrito, itálico, código e link), nunca HTML. O menu "/" e a barra de formatação ficam em blocks-menu.js.

const BLOCKS_DEBOUNCE_MS = 300; // ms de pausa na digitação antes de mandar os blocos ao Python
const BLOCKS_DRAG_START = 4; // px de arrasto antes de o bloco sair do lugar
const BLOCKS_INFLIGHT_MAX = 20; // envios sem eco guardados (o Python recusando não faz a lista crescer sem fim)
const BLOCKS_FOCUSABLE = 'a[href],button,input,select,textarea,[tabindex],[contenteditable="true"]';
const BLOCK_LABELS = {
  paragraph: "Texto",
  h1: "Título 1",
  h2: "Título 2",
  h3: "Título 3",
  bullet: "Lista com marcadores",
  number: "Lista numerada",
  todo: "Tarefa",
  quote: "Citação",
  code: "Código",
  callout: "Aviso",
  divider: "Divisor",
};
const BLOCK_LISTS = ["bullet", "number", "todo"];
// atalhos de markdown: o que está no bloco (e só isso) vira o tipo
const BLOCKS_SHORTCUTS = {
  "# ": "h1",
  "## ": "h2",
  "### ": "h3",
  "- ": "bullet",
  "* ": "bullet",
  "1. ": "number",
  "[] ": "todo",
  "[ ] ": "todo",
  "> ": "quote",
  "```": "code",
  "---": "divider",
};
const BLOCKS_INLINE = /`([^`]+)`|\*\*(.+?)\*\*|\*([^*\s](?:[^*]*[^*\s])?)\*|\[([^\][]{1,500})\]\(([^)\s(]{1,2048})\)/g;
const BLOCKS_SAFE_LINK = /^(?:https?:|mailto:)/i;

// ---------------------------------------------------------------- markdown de linha <-> DOM

function blocksInline(parent, text) {
  let last = 0;
  for (const m of text.matchAll(BLOCKS_INLINE)) {
    parent.append(text.slice(last, m.index));
    const [all, code, bold, italic, label, url] = m;
    if (code) parent.append(UI.h("code", "", code));
    else if (bold || italic) {
      const tag = UI.h(bold ? "strong" : "em");
      blocksInline(tag, bold || italic);
      parent.append(tag);
    } else if (BLOCKS_SAFE_LINK.test(url)) {
      const a = UI.h("a");
      a.href = url;
      a.rel = "noopener noreferrer";
      blocksInline(a, label);
      parent.append(a);
    } else parent.append(all);
    last = m.index + all.length;
  }
  parent.append(text.slice(last));
}

const BLOCKS_WRAP = { B: "**", STRONG: "**", I: "*", EM: "*", CODE: "`" };

/** O markdown de linha do que está dentro de `node` (texto puro, negrito, itálico, código e link seguro). */
function blocksMd(node) {
  let out = "";
  for (const n of node.childNodes) {
    if (n.nodeType === Node.TEXT_NODE) out += n.nodeValue.replaceAll(" ", " ");
    else if (n.nodeType === Node.ELEMENT_NODE) {
      const inner = blocksMd(n);
      const mark = BLOCKS_WRAP[n.tagName];
      const href = n.tagName === "A" ? n.getAttribute("href") || "" : "";
      if (!inner || n.tagName === "BR") continue;
      if (mark) out += mark + inner + mark;
      else if (BLOCKS_SAFE_LINK.test(href) && !/[\s()]/.test(href)) out += `[${inner}](${href})`;
      else out += inner;
    }
  }
  return out;
}

// Em código o navegador põe um "\n" a mais no fim, para a última linha vazia aparecer: não é do texto.
const blocksRead = (t, type) => (type === "code" ? t.textContent.replace(/\n$/, "") : blocksMd(t));

function blocksFill(t, b) {
  t.replaceChildren();
  if (b.type === "code") t.textContent = b.text.endsWith("\n") ? `${b.text}\n` : b.text;
  else blocksInline(t, b.text);
}

// ---------------------------------------------------------------- cursor

function blocksRangeAt(t, offset) {
  const r = document.createRange();
  let left = offset ?? Number.POSITIVE_INFINITY;
  const walk = document.createTreeWalker(t, NodeFilter.SHOW_TEXT);
  let last = null;
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    last = n;
    if (left <= n.length) {
      r.setStart(n, left);
      r.collapse(true);
      return r;
    }
    left -= n.length;
  }
  r.setStart(last || t, last ? last.length : 0);
  r.collapse(true);
  return r;
}

function blocksPlace(t, offset) {
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(blocksRangeAt(t, offset));
}

function blocksCaret(t) {
  const sel = getSelection();
  if (!sel.rangeCount || !t.contains(sel.anchorNode)) return null;
  const r = document.createRange();
  r.selectNodeContents(t);
  r.setEnd(sel.anchorNode, sel.anchorOffset);
  return r.toString().length;
}

function blocksRect(range, t) {
  return range.getClientRects()[0] || t.getBoundingClientRect();
}

/** O texto do bloco antes e depois da seleção, como markdown (a seleção em si some, como ao digitar). */
function blocksSplit(t, type) {
  const r = getSelection().getRangeAt(0);
  const head = document.createRange();
  head.selectNodeContents(t);
  head.setEnd(r.startContainer, r.startOffset);
  const tail = document.createRange();
  tail.selectNodeContents(t);
  tail.setStart(r.endContainer, r.endOffset);
  const read = (range) => {
    const box = document.createElement("div");
    box.append(range.cloneContents());
    return blocksRead(box, type);
  };
  return [read(head), read(tail)];
}

// ---------------------------------------------------------------- estado local

const blocksFind = (el, id) => el._blocks.findIndex((b) => b.id === id);
const blocksFocusable = (dom) => dom?.querySelector(".ui-block-text, .ui-block-divider");
const blocksKey = (list) => JSON.stringify(list.map((b) => [b.id, b.type, b.text, b.checked, b.language, b.indent]));
const blocksFrom = (list) =>
  list.map((b) => ({
    id: b.id,
    type: b.type,
    text: b.text || "",
    checked: !!b.checked,
    language: b.language || "",
    indent: b.indent || 0,
  }));
const blocksSig = (b) => `${b.type}|${b.indent}`;

function blocksNewId(el) {
  let id;
  do id = `b${Math.random().toString(36).slice(2, 9)}`;
  while (blocksFind(el, id) >= 0);
  return id;
}

function blocksNew(el, type = "paragraph", text = "", indent = 0) {
  return { id: blocksNewId(el), type, text, checked: false, language: "", indent };
}

function blocksSay(el, text) {
  el._live.textContent = "";
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

/** Chegou ao `max_blocks`? Avisa pela região aria-live (quem insere bloco confere antes de mexer em qualquer coisa). */
function blocksFull(el) {
  const full = el._blocks.length >= el._node.p.max_blocks;
  if (full) blocksSay(el, `Limite de ${el._node.p.max_blocks} blocos atingido.`);
  return full;
}

/** Manda a lista inteira ao Python; `now` ignora a pausa (mudança de estrutura, sair do foco). */
function blocksCommit(el, now = false) {
  clearTimeout(el._timer);
  const send = () => {
    el._timer = 0;
    const key = blocksKey(el._blocks);
    if (key === el._sent) return; // o mesmo conteúdo que já foi (e talvez recusado): não manda de novo
    el._sent = key;
    if (el._inflight.at(-1) !== key) el._inflight.push(key);
    if (el._inflight.length > BLOCKS_INFLIGHT_MAX) el._inflight.shift();
    UI.emit(
      el._node.id,
      "change",
      el._blocks.map((b) => ({ ...b })),
    );
  };
  if (now) send();
  else el._timer = setTimeout(send, BLOCKS_DEBOUNCE_MS);
}

// ---------------------------------------------------------------- desenho

function blocksMarker(el, b) {
  if (b.type === "bullet") return UI.h("span", "ui-block-marker", "•");
  if (b.type === "number") return UI.h("span", "ui-block-marker");
  if (b.type === "callout") return UI.glyph("span", "ui-block-marker", "info", 16);
  if (b.type !== "todo") return null;
  const box = UI.h("button", "ui-block-check");
  box.type = "button";
  box.setAttribute("role", "checkbox");
  box.setAttribute("aria-label", "Concluída");
  box.append(UI.icon(UI.ICONS.check, 12));
  box.disabled = !!el._node.p.readonly;
  box.addEventListener("click", () => {
    const cur = el._blocks[blocksFind(el, box.closest(".ui-block").dataset.id)];
    cur.checked = !cur.checked;
    blocksRefresh(el, box.closest(".ui-block"), cur);
    blocksCommit(el, true);
  });
  return box;
}

function blocksTextEl(el, b) {
  const p = el._node.p;
  const t = UI.h("div", `ui-block-text${b.type === "code" ? " ui-code" : ""}`);
  t.contentEditable = p.readonly ? "false" : b.type === "code" ? "plaintext-only" : "true";
  t.setAttribute("role", "textbox");
  t.setAttribute("aria-label", BLOCK_LABELS[b.type]);
  if (b.type === "code") t.setAttribute("aria-multiline", "true");
  if (p.readonly) t.setAttribute("aria-readonly", "true");
  t.spellcheck = b.type !== "code";
  t.dataset.ph = b.type === "paragraph" ? p.placeholder : BLOCK_LABELS[b.type];
  blocksFill(t, b);
  t.addEventListener("input", () => blocksInput(el, t));
  t.addEventListener("keydown", (ev) => blocksKeydown(el, t, ev));
  t.addEventListener("keyup", (ev) => blocksMenuKeyup(el, t, ev));
  t.addEventListener("paste", (ev) => blocksPaste(el, t, ev));
  t.addEventListener("blur", () => {
    const cur = el._blocks[blocksFind(el, b.id)];
    if (cur && t.isConnected) blocksHighlight(el, t.closest(".ui-block"), cur);
  });
  return t;
}

function blocksHandles(el, root) {
  const add = UI.h("button", "ui-block-add");
  add.type = "button";
  add.setAttribute("aria-label", "Inserir bloco abaixo");
  add.append(UI.icon(el._node.p.plus_icon, 16));
  add.addEventListener("click", () => {
    if (blocksFull(el)) return;
    const i = blocksFind(el, root.dataset.id);
    const nb = blocksNew(el, "paragraph", "/");
    el._blocks.splice(i + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    blocksMenuCheck(el, blocksFocusable(el._doms.get(nb.id)), nb);
  });
  const grip = UI.h("button", "ui-block-grip");
  grip.type = "button";
  grip.setAttribute("aria-label", "Mover bloco (arraste, ou use as setas)");
  grip.append(UI.icon(el._node.p.grip_icon, 16));
  grip.addEventListener("pointerdown", (ev) => blocksDrag(el, root, ev));
  grip.addEventListener("keydown", (ev) => {
    const to = blocksFind(el, root.dataset.id) + (ev.key === "ArrowUp" ? -1 : ev.key === "ArrowDown" ? 1 : 0);
    if (to === blocksFind(el, root.dataset.id) || !el._blocks[to]) return;
    ev.preventDefault();
    blocksMove(el, blocksFind(el, root.dataset.id), to);
    el._doms.get(root.dataset.id).querySelector(".ui-block-grip").focus();
  });
  return [add, grip];
}

function blocksBuild(el, b) {
  const ro = !!el._node.p.readonly;
  const root = UI.h("div", `ui-block t-${b.type}`);
  root.dataset.id = b.id;
  root.dataset.type = b.type;
  root.style.setProperty("--indent", b.indent);
  root.setAttribute("role", "group");
  root.setAttribute("aria-label", BLOCK_LABELS[b.type]);
  root._sig = blocksSig(b);
  if (!ro) root.append(...blocksHandles(el, root));
  const body = UI.h("div", "ui-block-body");
  const mark = blocksMarker(el, b);
  if (mark) body.append(mark);
  if (b.type === "divider") {
    const hr = UI.h("div", "ui-block-divider");
    hr.tabIndex = 0;
    hr.setAttribute("role", "separator");
    hr.addEventListener("keydown", (ev) => blocksDividerKey(el, root, ev));
    body.append(hr);
  } else {
    body.append(blocksTextEl(el, b));
    if (b.type === "code") body.append(blocksLangInput(el, root, b));
  }
  root.append(body);
  blocksRefresh(el, root, b);
  return root;
}

function blocksLangInput(el, root, b) {
  const input = UI.h("input", "ui-block-lang");
  input.placeholder = "linguagem";
  input.maxLength = 32;
  input.setAttribute("aria-label", "Linguagem do código");
  input.readOnly = !!el._node.p.readonly;
  input.value = b.language;
  input.addEventListener("input", () => {
    el._blocks[blocksFind(el, root.dataset.id)].language = input.value.replace(/[^\w+#.-]/g, "");
    blocksCommit(el);
  });
  return input;
}

/** Põe no DOM de um bloco que já existe o que mudou nos dados: marcação de tarefa, texto, realce. */
function blocksRefresh(el, dom, b) {
  const t = dom.querySelector(".ui-block-text");
  dom.classList.toggle("checked", b.checked);
  dom.querySelector(".ui-block-check")?.setAttribute("aria-checked", String(b.checked));
  const lang = dom.querySelector(".ui-block-lang");
  if (lang && lang.value !== b.language) lang.value = b.language;
  if (t && blocksRead(t, b.type) !== b.text) blocksFill(t, b);
  blocksHighlight(el, dom, b);
}

// O realce vem do Python (`hl`: id -> [texto, html]); só vale se o texto ainda for o mesmo e o bloco não estiver em foco.
function blocksHighlight(el, dom, b) {
  const t = dom.querySelector(".ui-block-text");
  const hl = el._hl[b.id];
  if (b.type !== "code" || !hl || hl[0] !== b.text || t === document.activeElement || t.dataset.hl === hl[1]) return;
  t.innerHTML = hl[1]; // html de `highlight` (já escapado pelo Python)
  t.dataset.hl = hl[1];
}

function blocksNumbers(el) {
  const counts = [];
  for (const b of el._blocks) {
    if (b.type !== "number") {
      counts.length = 0;
      continue;
    }
    counts.length = b.indent + 1;
    counts[b.indent] = (counts[b.indent] || 0) + 1;
    const mark = el._doms.get(b.id).querySelector(".ui-block-marker");
    mark.textContent = `${counts[b.indent]}.`;
  }
}

/** Acerta o DOM com `_blocks`: cria, troca, move e tira blocos; o foco volta ao mesmo bloco e posição. */
function blocksSync(el) {
  if (!el._blocks.length && !el._node.p.readonly) el._blocks.push(blocksNew(el));
  const active = document.activeElement;
  const own = el.contains(active) ? active.closest(".ui-block") : null;
  const at = own?.contains(active) && active.classList.contains("ui-block-text") ? blocksCaret(active) : null;
  const keep = new Map();
  for (const b of el._blocks) {
    let dom = el._doms.get(b.id);
    if (!dom || dom._sig !== blocksSig(b)) dom = blocksBuild(el, b);
    else blocksRefresh(el, dom, b);
    keep.set(b.id, dom);
  }
  el._doms = keep;
  let ref = el._list.firstChild;
  for (const dom of keep.values()) {
    if (dom === ref) ref = ref.nextSibling;
    else el._list.insertBefore(dom, ref);
  }
  for (const dom of [...el._list.children]) if (!new Set(keep.values()).has(dom)) dom.remove();
  blocksNumbers(el);
  if (own && !el.contains(document.activeElement) && keep.has(own.dataset.id)) blocksFocus(el, own.dataset.id, at);
}

/** Foco no bloco `id`; em bloco de texto, o cursor vai para `offset` (`null` = fim). */
function blocksFocus(el, id, offset = null) {
  const f = blocksFocusable(el._doms.get(id));
  if (!f) return;
  f.focus();
  if (f.classList.contains("ui-block-text")) blocksPlace(f, offset);
}

function blocksRetype(el, b, type, text = b.text) {
  if (type === "divider" && blocksFull(el)) return;
  b.type = type;
  b.text = type === "divider" ? "" : text;
  if (type !== "todo") b.checked = false;
  if (type !== "code") b.language = "";
  if (!BLOCK_LISTS.includes(type)) b.indent = 0;
  const i = blocksFind(el, b.id);
  if (type === "divider") {
    const nb = blocksNew(el);
    el._blocks.splice(i + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
  } else {
    blocksSync(el);
    blocksFocus(el, b.id, type === "code" || !text ? 0 : null);
  }
  blocksSay(el, BLOCK_LABELS[type]);
  blocksCommit(el, true);
}

// ---------------------------------------------------------------- edição

function blocksInput(el, t) {
  const b = el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)];
  if (!t.textContent) t.replaceChildren(); // tira o <br> que o navegador deixa
  const shortcut = b.type === "paragraph" && BLOCKS_SHORTCUTS[t.textContent.replaceAll(" ", " ")];
  if (shortcut) {
    blocksRetype(el, b, shortcut, "");
    return;
  }
  const text = blocksRead(t, b.type);
  if (text.length > el._node.p.max_text) {
    blocksFill(t, b); // passou do limite: fica o que já valia
    blocksPlace(t, null);
    return blocksSay(el, `Limite de ${el._node.p.max_text} caracteres por bloco atingido.`);
  }
  b.text = text;
  blocksMenuCheck(el, t, b);
  blocksCommit(el);
}

function blocksPaste(el, t, ev) {
  ev.preventDefault();
  const code = t.classList.contains("ui-code");
  const raw = ev.clipboardData.getData("text/plain");
  const text = code ? raw : raw.replace(/\s*\n\s*/g, " ");
  const room =
    el._node.p.max_text - blocksRead(t, code ? "code" : "paragraph").length + getSelection().toString().length;
  if (text.length > room) blocksSay(el, `Colagem cortada no limite de ${el._node.p.max_text} caracteres por bloco.`);
  document.execCommand("insertText", false, text.slice(0, Math.max(room, 0)));
}

function blocksEnter(el, t, b) {
  if (b.type === "code") return blocksCodeEnter(el, t, b);
  if (!b.text && b.type !== "paragraph") {
    if (b.indent) b.indent -= 1;
    else b.type = "paragraph";
    b.checked = false;
    blocksSync(el);
    blocksFocus(el, b.id);
    return blocksCommit(el, true);
  }
  if (blocksFull(el)) return;
  const [head, tail] = blocksSplit(t, b.type);
  const list = BLOCK_LISTS.includes(b.type);
  b.text = head;
  const nb = blocksNew(el, list ? b.type : "paragraph", tail, list ? b.indent : 0);
  el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
  blocksSync(el);
  blocksFocus(el, nb.id, 0);
  blocksCommit(el, true);
}

// Em código, Enter quebra a linha; Enter numa linha final vazia sai do bloco, para um parágrafo novo.
function blocksCodeEnter(el, t, b) {
  const text = blocksRead(t, "code");
  if (text.endsWith("\n") && blocksCaret(t) === text.length) {
    if (blocksFull(el)) return;
    b.text = text.slice(0, -1);
    const nb = blocksNew(el);
    el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    return blocksCommit(el, true);
  }
  document.execCommand("insertLineBreak");
}

function blocksBackspace(el, b) {
  if (b.type !== "paragraph") {
    if (b.indent) b.indent -= 1;
    else {
      b.type = "paragraph";
      b.language = "";
    }
    b.checked = false;
    blocksSync(el);
    blocksFocus(el, b.id, 0);
    return blocksCommit(el, true);
  }
  const i = blocksFind(el, b.id);
  const prev = el._blocks[i - 1];
  if (!prev) return;
  if (prev.type === "divider") el._blocks.splice(i - 1, 1);
  else {
    const at = blocksFocusable(el._doms.get(prev.id)).textContent.length;
    prev.text += b.text;
    el._blocks.splice(i, 1);
    blocksSync(el);
    blocksFocus(el, prev.id, at);
    return blocksCommit(el, true);
  }
  blocksSync(el);
  blocksFocus(el, b.id, 0);
  blocksCommit(el, true);
}

/** Tira até dois espaços do começo da linha do cursor, em código; `false` se não havia o que tirar. */
function blocksOutdent(t) {
  const at = blocksCaret(t);
  const text = blocksRead(t, "code");
  if (at === null) return false;
  const start = at ? text.lastIndexOf("\n", at - 1) + 1 : 0;
  const n = /^ {1,2}/.exec(text.slice(start))?.[0].length;
  if (!n) return false;
  const r = blocksRangeAt(t, start);
  const end = blocksRangeAt(t, start + n);
  r.setEnd(end.startContainer, end.startOffset);
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(r);
  document.execCommand("delete");
  return true;
}

/** Tab no bloco: recua em lista e em código; só devolve `true` (e o navegador não move o foco) se mudou algo. */
function blocksTab(el, t, b, ev) {
  if (b.type === "code") {
    if (!ev.shiftKey) return document.execCommand("insertText", false, "  ");
    return blocksOutdent(t);
  }
  if (!BLOCK_LISTS.includes(b.type)) return false;
  const indent = Math.max(0, Math.min(el._node.p.max_indent, b.indent + (ev.shiftKey ? -1 : 1)));
  if (indent === b.indent) return false;
  b.indent = indent;
  blocksSync(el);
  blocksCommit(el, true);
  return true;
}

/** Depois de Esc, Tab sai do editor: foco no próximo (ou anterior, com Shift) elemento focável fora dele. */
function blocksLeave(el, ev) {
  const pos = ev.shiftKey ? Node.DOCUMENT_POSITION_PRECEDING : Node.DOCUMENT_POSITION_FOLLOWING;
  const out = [...document.querySelectorAll(BLOCKS_FOCUSABLE)].filter(
    (x) => !el.contains(x) && !x.closest("[inert],[hidden]") && x.tabIndex >= 0 && el.compareDocumentPosition(x) & pos,
  );
  const target = ev.shiftKey ? out.at(-1) : out[0];
  if (target) target.focus();
  else document.activeElement.blur();
}

/** Ctrl+B, Ctrl+I, Ctrl+E (código) e Ctrl+K (link): só em bloco de texto, sobre a seleção. */
function blocksFormat(el, t, b, ev) {
  const key = ev.key.toLowerCase();
  if (!(ev.ctrlKey || ev.metaKey) || ev.altKey || !["b", "i", "e", "k"].includes(key)) return false;
  ev.preventDefault();
  if (b.type === "code") return true;
  if (key === "k") blocksLinkOpen(el, t);
  else blocksApply(el, t, key);
  return true;
}

function blocksApply(el, t, key) {
  if (key === "e") blocksToggleCode(t);
  else document.execCommand(key === "b" ? "bold" : "italic");
  blocksInput(el, t);
  blocksBarSync(el);
}

function blocksToggleCode(t) {
  const sel = getSelection();
  if (!sel.rangeCount || sel.isCollapsed || !t.contains(sel.anchorNode)) return;
  const r = sel.getRangeAt(0);
  const node = r.commonAncestorContainer;
  const open = (node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement).closest("code");
  if (open && t.contains(open)) {
    open.replaceWith(...open.childNodes);
    t.normalize();
    return;
  }
  const code = document.createElement("code");
  code.append(r.extractContents());
  r.insertNode(code);
  sel.selectAllChildren(code);
}

function blocksKeydown(el, t, ev) {
  const b = el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)];
  if (el._menu && blocksMenuKey(el, ev)) return;
  if (blocksFormat(el, t, b, ev)) return;
  const sel = getSelection();
  const edge = sel.isCollapsed && !ev.shiftKey;
  const plain = !ev.ctrlKey && !ev.metaKey && !ev.altKey;
  const leaving = el._leave;
  if (ev.key !== "Tab" && ev.key !== "Shift") el._leave = false;
  if (ev.key === "Escape" && plain) {
    el._leave = true;
    return blocksSay(el, "Editor em pausa: Tab ou Shift+Tab saem dele.");
  }
  if (ev.key === "Tab" && plain && leaving) {
    ev.preventDefault();
    el._leave = false;
    return blocksLeave(el, ev);
  }
  let handled = true;
  if (ev.key === "Enter" && plain && !ev.isComposing) blocksEnter(el, t, b);
  else if (ev.key === "Backspace" && plain && edge && blocksCaret(t) === 0) blocksBackspace(el, b);
  else if (ev.key === "Tab" && plain) handled = blocksTab(el, t, b, ev);
  else if (ev.altKey && (ev.key === "ArrowUp" || ev.key === "ArrowDown")) blocksAltMove(el, b, ev.key);
  else if ((ev.key === "ArrowUp" || ev.key === "ArrowDown") && plain && edge) handled = blocksArrow(el, t, b, ev.key);
  else handled = false;
  if (handled) ev.preventDefault();
}

// ---------------------------------------------------------------- setas entre blocos

/** O cursor está na primeira (`up`) ou na última linha visual do bloco? */
function blocksAtEdge(t, up) {
  const r = getSelection().getRangeAt(0).cloneRange();
  r.collapse(true);
  return Math.abs(blocksRect(r, t).top - blocksRect(blocksRangeAt(t, up ? 0 : null), t).top) < 2;
}

function blocksArrow(el, t, b, key) {
  const up = key === "ArrowUp";
  if (!blocksAtEdge(t, up)) return false;
  const next = el._blocks[blocksFind(el, b.id) + (up ? -1 : 1)];
  if (!next) return false;
  const r = getSelection().getRangeAt(0).cloneRange();
  r.collapse(true);
  blocksGoto(el, next.id, up, blocksRect(r, t).left);
  return true;
}

// Foco no bloco vizinho, na linha de entrada (a última subindo, a primeira descendo) e perto da coluna `x`.
function blocksGoto(el, id, up, x) {
  const f = blocksFocusable(el._doms.get(id));
  f.focus();
  if (!f.classList.contains("ui-block-text")) return;
  const edge = blocksRect(blocksRangeAt(f, up ? null : 0), f);
  const at = document.caretRangeFromPoint?.(x, edge.top + edge.height / 2);
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(at && f.contains(at.startContainer) ? at : blocksRangeAt(f, up ? null : 0));
}

function blocksDividerKey(el, root, ev) {
  const i = blocksFind(el, root.dataset.id);
  if (ev.key === "ArrowUp" || ev.key === "ArrowDown") {
    const next = el._blocks[i + (ev.key === "ArrowUp" ? -1 : 1)];
    if (next) blocksFocus(el, next.id, ev.key === "ArrowUp" ? null : 0);
  } else if (ev.key === "Enter") {
    if (blocksFull(el)) return ev.preventDefault();
    const nb = blocksNew(el);
    el._blocks.splice(i + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    blocksCommit(el, true);
  } else if (ev.key === "Backspace" || ev.key === "Delete") {
    const near = el._blocks[i - 1] || el._blocks[i + 1];
    el._blocks.splice(i, 1);
    blocksSync(el);
    if (near) blocksFocus(el, near.id);
    blocksCommit(el, true);
  } else return;
  ev.preventDefault();
}

// ---------------------------------------------------------------- mover e arrastar

function blocksMove(el, from, to) {
  const [b] = el._blocks.splice(from, 1);
  el._blocks.splice(to, 0, b);
  blocksSync(el);
  blocksSay(el, `${BLOCK_LABELS[b.type]} movido para a posição ${to + 1} de ${el._blocks.length}.`);
  blocksCommit(el, true);
}

function blocksAltMove(el, b, key) {
  const i = blocksFind(el, b.id);
  const to = i + (key === "ArrowUp" ? -1 : 1);
  if (el._blocks[to]) blocksMove(el, i, to);
}

// Arrasto por ponteiro (sem o arrastar nativo, que trava o Qt): o bloco segue o mouse e os vizinhos abrem espaço.
function blocksDrag(el, dom, ev) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  const doms = [...el._list.children];
  const rects = doms.map((d) => d.getBoundingClientRect());
  const from = doms.indexOf(dom);
  const step = rects[from].height + (Number.parseFloat(getComputedStyle(el._list).rowGap) || 0);
  let to = from;
  let moving = false;
  const move = (e) => {
    const dy = e.clientY - ev.clientY;
    if (!moving && Math.abs(dy) < BLOCKS_DRAG_START) return;
    moving = true;
    el.classList.add("reordering");
    dom.classList.add("dragging");
    dom.style.transform = `translateY(${dy}px)`;
    const mid = rects[from].top + rects[from].height / 2 + dy;
    to = rects.filter((r, k) => k !== from && r.top + r.height / 2 < mid).length;
    doms.forEach((d, k) => {
      if (k === from) return;
      const at = k < from ? k : k - 1; // posição entre os outros
      const shift = k < from ? (at >= to ? step : 0) : at < to ? -step : 0;
      d.style.transform = shift ? `translateY(${shift}px)` : "";
    });
  };
  const stop = (e) => {
    for (const type of ["pointermove", "pointerup", "pointercancel"])
      document.removeEventListener(type, type === "pointermove" ? move : stop);
    for (const d of doms) d.style.transform = "";
    dom.classList.remove("dragging");
    el.classList.remove("reordering");
    if (moving && e.type === "pointerup" && to !== from) blocksMove(el, from, to);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

// ---------------------------------------------------------------- o componente

UI.kind("block_editor", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-blocks");
    const list = UI.h("div", "ui-blocks-list");
    list.setAttribute("role", "group");
    list.setAttribute("aria-label", "Documento (Esc e depois Tab saem do editor)");
    const tail = UI.h("div", "ui-blocks-tail");
    const live = UI.h("div", "ui-blocks-live");
    live.setAttribute("aria-live", "polite");
    el.append(list, tail, live);
    Object.assign(el, {
      _list: list,
      _live: live,
      _doms: new Map(),
      _hl: node.p.hl,
      _inflight: [],
      _sent: null,
      _leave: false,
      _timer: 0,
      _menu: null,
    });
    el._node = node; // o primeiro desenho já precisa do nó (o núcleo o repõe depois)
    el._blocks = blocksFrom(node.p.blocks);
    blocksSync(el);
    tail.addEventListener("click", () => blocksTailClick(el));
    el.addEventListener("focusout", (ev) => blocksFocusOut(el, ev));
    blocksBarInit(el);
    return el;
  },
  removed(el) {
    document.removeEventListener("selectionchange", el._onSel);
    if (el._timer) blocksCommit(el, true); // a última mudança não se perde com o nó saindo
  },
  update(el, prop, value) {
    if (prop === "hl") {
      el._hl = value;
      for (const b of el._blocks) blocksHighlight(el, el._doms.get(b.id), b);
      return true;
    }
    if (prop !== "blocks") return false;
    const key = blocksKey(blocksFrom(value));
    const at = el._inflight.indexOf(key);
    if (at >= 0)
      el._inflight.splice(0, at + 1); // o eco do que a página mandou: nada a repintar
    else if (key !== blocksKey(el._blocks)) {
      el._inflight = [];
      el._sent = null;
      el._blocks = blocksFrom(value);
      blocksSync(el);
    }
    return true;
  },
});

function blocksTailClick(el) {
  if (el._node.p.readonly) return;
  const last = el._blocks[el._blocks.length - 1];
  if (last?.type !== "paragraph" || last.text) {
    if (blocksFull(el)) return;
    el._blocks.push(blocksNew(el));
    blocksSync(el);
    blocksCommit(el, true);
  }
  blocksFocus(el, el._blocks[el._blocks.length - 1].id);
}

function blocksFocusOut(el, ev) {
  if (!el.contains(ev.relatedTarget)) {
    blocksMenuClose(el);
    el._leave = false;
    if (el._timer) blocksCommit(el, true);
  }
}

// ---- src/kinds/board.js
// Quadros: Kanban (cartões arrastáveis) e Tour (passo a passo sobre a página).

const KANBAN_START = 4; // px de arrasto antes de o cartão sair do lugar
const KANBAN_SETTLE = 600; // ms até refazer o quadro com os dados do Python, se ele não respondeu ao movimento

const kanbanFind = (cols, id) => {
  for (const [ci, col] of cols.entries()) {
    const ki = col.cards.findIndex((card) => card.id === id);
    if (ki >= 0) return [ci, ki];
  }
  return [-1, -1];
};

const kanbanCopy = (cols) => cols.map((col) => ({ ...col, cards: col.cards.slice() }));

function kanbanSay(el, text) {
  el._live.textContent = "";
  // o texto igual ao anterior só é lido de novo se o nó mudar
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

function kanbanCardEl(el, card) {
  const p = el._node.p;
  const box = UI.h("div", "ui-kanban-card");
  box.dataset.card = card.id;
  box.setAttribute("role", "listitem");
  box.tabIndex = 0;
  const head = UI.h("div", "ui-kanban-card-head");
  head.append(UI.h("span", "ui-kanban-card-title", card.title));
  if (p.movable) {
    const grip = UI.icon(p.grip_icon, 14);
    grip.classList.add("ui-kanban-grip");
    grip.setAttribute("aria-hidden", "true");
    head.append(grip);
  }
  box.append(head);
  if (card.description) box.append(UI.h("p", "ui-kanban-card-text", card.description));
  if (card.badge) box.append(UI.h("span", `ui-badge ${card.tone || "secondary"}`, card.badge));
  if (p.movable) {
    box.setAttribute("aria-roledescription", "cartão arrastável");
    box.addEventListener("pointerdown", (ev) => kanbanPointer(el, box, ev));
  }
  box.addEventListener("keydown", (ev) => kanbanKey(el, box, ev));
  return box;
}

function kanbanRender(el) {
  const grabbed = el._grab?.id;
  const focused = grabbed ?? document.activeElement?.closest?.(".ui-kanban-card")?.dataset.card;
  el._rendering = true;
  el.classList.remove("reordering");
  el._board.replaceChildren(
    ...el._cols.map((col) => {
      const sec = UI.h("section", "ui-kanban-col");
      sec.dataset.col = col.id;
      sec.setAttribute("aria-label", col.title);
      const head = UI.h("div", "ui-kanban-head");
      head.append(
        UI.h("h3", "ui-kanban-title", col.title),
        UI.h("span", "ui-badge secondary", String(col.cards.length)),
      );
      const list = UI.h("div", "ui-kanban-list");
      list.setAttribute("role", "list");
      list.setAttribute("aria-label", col.title);
      list.append(...col.cards.map((card) => kanbanCardEl(el, card)));
      if (!col.cards.length) list.append(UI.h("div", "ui-kanban-empty", "Sem cartões"));
      sec.append(head, list);
      return sec;
    }),
  );
  for (const card of el._board.querySelectorAll(".ui-kanban-card")) {
    card.classList.toggle("grabbed", card.dataset.card === grabbed);
  }
  if (focused) el._board.querySelector(`[data-card="${CSS.escape(focused)}"]`)?.focus();
  el._rendering = false;
}

// Se o Python não respondeu ao movimento (handler que ignora), volta ao que ele mandou por último.
function kanbanSettle(el) {
  clearTimeout(el._settle);
  el._settle = setTimeout(() => {
    el._cols = kanbanCopy(el._node.p.columns);
    kanbanRender(el);
  }, KANBAN_SETTLE);
}

function kanbanEmit(el, id, ci, ki) {
  UI.emit(el._node.id, "move", [id, el._cols[ci].id, ki]);
  kanbanSettle(el);
}

// ---- teclado: Espaço pega e solta, setas movem, Esc cancela

function kanbanHolds(el, card, [ci, ki]) {
  const col = el._cols[ci];
  return `Cartão ${card.title}, posição ${ki + 1} de ${col.cards.length} em ${col.title}.`;
}

function kanbanGrabMove(el, key) {
  const g = el._grab;
  const [ci, ki] = kanbanFind(el._cols, g.id);
  const vertical = key === "ArrowUp" || key === "ArrowDown";
  const dc = key === "ArrowLeft" ? -1 : key === "ArrowRight" ? 1 : 0;
  const nc = vertical ? ci : ci + dc;
  if (nc < 0 || nc >= el._cols.length) return;
  const room = el._cols[nc].cards.length - (nc === ci ? 1 : 0);
  const nk = Math.max(0, Math.min(vertical ? ki + (key === "ArrowUp" ? -1 : 1) : ki, room));
  if (nc === ci && nk === ki) return;
  const [card] = el._cols[ci].cards.splice(ki, 1);
  el._cols[nc].cards.splice(nk, 0, card);
  kanbanRender(el);
  kanbanSay(el, kanbanHolds(el, card, [nc, nk]));
}

function kanbanDrop(el, cancel) {
  const g = el._grab;
  el._grab = null;
  const [ci, ki] = kanbanFind(el._cols, g.id);
  const card = el._cols[ci].cards[ki];
  if (cancel || (ci === g.from[0] && ki === g.from[1])) {
    el._cols = kanbanCopy(el._node.p.columns);
    kanbanRender(el);
    kanbanSay(el, cancel ? `Movimento cancelado. ${card.title} voltou ao lugar.` : `${card.title} não mudou de lugar.`);
    return;
  }
  kanbanRender(el);
  kanbanSay(el, `${kanbanHolds(el, card, [ci, ki])} Solto.`);
  kanbanEmit(el, g.id, ci, ki);
}

function kanbanFocusNear(el, card, key) {
  const cards = [...card.parentElement.querySelectorAll(".ui-kanban-card")];
  const at = cards.indexOf(card);
  if (key === "ArrowUp" || key === "ArrowDown") cards[at + (key === "ArrowUp" ? -1 : 1)]?.focus();
  else {
    const cols = [...el._board.querySelectorAll(".ui-kanban-col")];
    const next = cols[cols.indexOf(card.closest(".ui-kanban-col")) + (key === "ArrowLeft" ? -1 : 1)];
    const there = next?.querySelectorAll(".ui-kanban-card");
    there?.[Math.min(at, there.length - 1)]?.focus();
  }
}

function kanbanKey(el, card, ev) {
  if (ev.target !== card) return;
  const id = card.dataset.card;
  const arrow = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(ev.key);
  const movable = el._node.p.movable;
  if (!el._grab) {
    if (movable && (ev.key === " " || ev.key === "Enter")) {
      ev.preventDefault();
      const at = kanbanFind(el._cols, id);
      el._grab = { id, from: at };
      card.classList.add("grabbed");
      kanbanSay(
        el,
        `${kanbanHolds(el, el._cols[at[0]].cards[at[1]], at)} Pego. Setas movem, espaço solta, Esc cancela.`,
      );
    } else if (arrow) {
      ev.preventDefault();
      kanbanFocusNear(el, card, ev.key);
    }
    return;
  }
  if (arrow) kanbanGrabMove(el, ev.key);
  else if (ev.key === " " || ev.key === "Enter") kanbanDrop(el, false);
  else if (ev.key === "Escape") {
    ev.stopPropagation(); // não fecha o diálogo em volta
    kanbanDrop(el, true);
  } else return;
  ev.preventDefault();
}

// ---- ponteiro: o cartão segue o mouse; os vizinhos abrem espaço (sem o arrastar nativo, que trava o Qt)

function kanbanPointer(el, card, ev) {
  if (ev.button !== 0 || el._grab) return;
  const cols = [...el._board.querySelectorAll(".ui-kanban-col")];
  const lists = cols.map((c) => c.querySelector(".ui-kanban-list"));
  const rects = cols.map((c) => c.getBoundingClientRect());
  const items = lists.map((l) => [...l.querySelectorAll(".ui-kanban-card")]);
  const boxes = new Map(items.flat().map((c) => [c, c.getBoundingClientRect()]));
  const from = [lists.indexOf(card.parentElement), items[lists.indexOf(card.parentElement)].indexOf(card)];
  const me = boxes.get(card);
  const step = me.height + (Number.parseFloat(getComputedStyle(lists[0]).rowGap) || 0);
  const shifts = new Map();
  let to = from;
  let moving = false;
  let last = ev;
  const move = (e) => {
    if (e.type === "scroll") e = last;
    last = e;
    // a página rolou no meio do arrasto: as caixas foram medidas no início, então desconta o quanto o quadro andou
    const now = cols[0].getBoundingClientRect();
    const dx = e.clientX - ev.clientX - (now.left - rects[0].left);
    const dy = e.clientY - ev.clientY - (now.top - rects[0].top);
    if (!moving && Math.hypot(dx, dy) < KANBAN_START) return;
    if (!moving) {
      moving = true;
      el.classList.add("reordering");
      card.classList.add("dragging");
    }
    card.style.transform = `translate(${dx}px, ${dy}px) rotate(1.5deg)`;
    const cx = me.left + me.width / 2 + dx;
    const cy = me.top + me.height / 2 + dy;
    const over = rects.findIndex((r) => cx >= r.left && cx < r.right);
    const ci = over < 0 ? (cx < rects[0].left ? 0 : rects.length - 1) : over;
    const others = items[ci].filter((c) => c !== card);
    to = [ci, others.filter((c) => cy > boxes.get(c).top + boxes.get(c).height / 2).length];
    cols.forEach((col, k) => {
      col.classList.toggle("over", k === ci && k !== from[0]);
    });
    items.forEach((cards, k) => {
      cards.forEach((c, j) => {
        if (c === card) return;
        const kk = items[k].filter((x) => x !== card).indexOf(c);
        const shift = (k === from[0] && j > from[1] ? -step : 0) + (k === to[0] && kk >= to[1] ? step : 0);
        shifts.set(c, shift);
        c.style.transform = shift ? `translateY(${shift}px)` : "";
      });
    });
  };
  const stop = (e) => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("scroll", move, true);
    document.removeEventListener("pointerup", stop);
    document.removeEventListener("pointercancel", stop);
    if (!moving) return;
    for (const c of cols) c.classList.remove("over");
    const changed = e.type === "pointerup" && (to[0] !== from[0] || to[1] !== from[1]);
    if (!changed) {
      for (const c of items.flat()) c.style.transform = "";
      card.addEventListener("transitionend", () => el.classList.remove("reordering"), { once: true });
      card.classList.remove("dragging");
      return;
    }
    // encaixa no lugar novo e espera o Python mandar o quadro na ordem nova
    const others = items[to[0]].filter((c) => c !== card);
    const list = lists[to[0]].getBoundingClientRect();
    const now = cols[0].getBoundingClientRect(); // as caixas são as do início: tira o que a página rolou
    const left = list.left - (now.left - rects[0].left);
    const prev = others[to[1] - 1];
    const top = prev
      ? boxes.get(prev).bottom + (shifts.get(prev) || 0) + step - me.height
      : list.top - (now.top - rects[0].top);
    card.classList.add("settling");
    card.style.transform = `translate(${left - me.left}px, ${top - me.top}px)`;
    kanbanEmit(el, card.dataset.card, to[0], to[1]);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("scroll", move, true);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

UI.kind("kanban", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-kanban");
    const board = UI.h("div", "ui-kanban-board");
    board.setAttribute("role", "group");
    if (node.p.label) board.setAttribute("aria-label", node.p.label);
    const live = UI.h("div", "ui-kanban-live");
    live.setAttribute("aria-live", "assertive");
    live.setAttribute("aria-atomic", "true");
    el.append(board, live);
    Object.assign(el, { _board: board, _live: live, _cols: kanbanCopy(node.p.columns), _grab: null });
    el._node = node; // o primeiro desenho já precisa do nó (o núcleo o repõe depois)
    kanbanRender(el);
    // sai do foco com um cartão pego: solta de volta ao lugar
    el.addEventListener("focusout", (ev) => {
      if (el._grab && !el._rendering && ev.relatedTarget?.dataset?.card !== el._grab.id) kanbanDrop(el, true);
    });
    return el;
  },
  update(el, prop) {
    if (prop !== "columns") return false;
    clearTimeout(el._settle);
    el._grab = null;
    el._cols = kanbanCopy(el._node.p.columns);
    kanbanRender(el);
    return true;
  },
});

// ---------------------------------------------------------------- Tour

const TOUR_PAD = 6; // px de folga do recorte em volta do alvo
const TOUR_GAP = 14; // px entre o alvo e o balão

function tourTarget(name) {
  return document.getElementById(name) || document.querySelector(`[data-key="${CSS.escape(name)}"]`);
}

function tourButton(label, variant, onClick) {
  const btn = UI.h("button", `ui-button ${variant} sm`, label);
  btn.type = "button";
  btn.addEventListener("click", onClick);
  return btn;
}

function tourPlace(el) {
  if (!el.isConnected || !el.matches(":popover-open")) return;
  const { _card: card, _spot: spot, _target: target } = el;
  const rect = target?.isConnected ? target.getBoundingClientRect() : null;
  el.classList.toggle("no-target", !rect);
  if (!rect) {
    card.style.left = `${Math.max(8, (window.innerWidth - card.offsetWidth) / 2)}px`;
    card.style.top = `${Math.max(8, (window.innerHeight - card.offsetHeight) / 3)}px`;
    return;
  }
  Object.assign(spot.style, {
    left: `${rect.left - TOUR_PAD}px`,
    top: `${rect.top - TOUR_PAD}px`,
    width: `${rect.width + 2 * TOUR_PAD}px`,
    height: `${rect.height + 2 * TOUR_PAD}px`,
  });
  positionPanel(card, target, { side: el._step.side, align: "center", gap: TOUR_GAP });
}

function tourCard(el, step, at, total) {
  const id = el._node.id;
  const title = UI.h("h2", "ui-tour-title", step.title);
  title.id = `ui-tour-${id}-title`;
  const text = UI.h("p", "ui-tour-text", step.text);
  text.id = `ui-tour-${id}-text`;
  text.hidden = !step.text;
  const last = at === total - 1;
  const skip = tourButton("Pular", "ghost", () => UI.emit(id, "close"));
  skip.hidden = last;
  const back = tourButton("Voltar", "outline", () => UI.emit(id, "step", at - 1));
  back.hidden = at === 0;
  const next = tourButton(last ? "Concluir" : "Próximo", "default", () =>
    last ? UI.emit(id, "close") : UI.emit(id, "step", at + 1),
  );
  next.dataset.primary = "";
  const foot = UI.h("div", "ui-tour-foot");
  foot.append(UI.h("span", "ui-tour-count", `${at + 1} de ${total}`), UI.h("div", "ui-tour-actions"));
  foot.lastChild.append(skip, back, next);
  el._card.replaceChildren(title, text, foot);
  el._card.setAttribute("aria-labelledby", title.id);
  el._card.setAttribute("aria-describedby", text.id);
  return next;
}

function tourKey(el, ev) {
  const id = el._node.id;
  const at = el._node.p.step;
  if (ev.key === "Escape") UI.emit(id, "close");
  else if (ev.key === "ArrowRight" && at < el._node.p.steps.length - 1) UI.emit(id, "step", at + 1);
  else if (ev.key === "ArrowLeft" && at > 0) UI.emit(id, "step", at - 1);
  else if (ev.key === "Tab") {
    const btns = [...el._card.querySelectorAll("button:not([hidden])")];
    const edge = ev.shiftKey ? btns[0] : btns.at(-1);
    if (document.activeElement === edge || !el._card.contains(document.activeElement)) {
      btns[ev.shiftKey ? btns.length - 1 : 0].focus();
    } else return;
  } else return;
  ev.preventDefault();
  ev.stopPropagation();
}

function tourOpen(el) {
  const p = el._node.p;
  const step = p.steps[p.step];
  el._step = step;
  el._target = tourTarget(step.target);
  const next = tourCard(el, step, p.step, p.steps.length);
  if (!el.matches(":popover-open")) {
    el._prev = document.activeElement;
    el.showPopover();
    // removido da árvore com o tour aberto: o primeiro resize/scroll/foco solta os ouvintes
    el._watch = () => (el.isConnected ? requestAnimationFrame(() => tourPlace(el)) : tourClose(el));
    window.addEventListener("resize", el._watch);
    window.addEventListener("scroll", el._watch, true);
    document.addEventListener("focusin", el._trap);
    document.addEventListener("keydown", el._key); // clique no fundo leva o foco ao body: o teclado segue valendo
  }
  el._target?.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
  tourPlace(el);
  next.focus();
}

function tourClose(el) {
  if (!el.matches(":popover-open") && el._watch === undefined) return;
  if (el.matches(":popover-open")) el.hidePopover();
  window.removeEventListener("resize", el._watch);
  window.removeEventListener("scroll", el._watch, true);
  document.removeEventListener("focusin", el._trap);
  document.removeEventListener("keydown", el._key);
  el._watch = undefined;
  if (el._prev?.isConnected) el._prev.focus();
}

function tourSync(el) {
  if (Number.isInteger(el._node.p.step)) tourOpen(el);
  else tourClose(el);
}

UI.kind("tour", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-tour");
    el.setAttribute("popover", "manual");
    const spot = UI.h("div", "ui-tour-spot");
    const card = UI.h("div", "ui-tour-card");
    card.setAttribute("role", "dialog");
    card.setAttribute("aria-modal", "true");
    el.append(spot, card);
    el._node = node;
    Object.assign(el, { _spot: spot, _card: card });
    // o foco que escapar do balão (clique no fundo, Tab) volta para ele
    el._trap = (ev) => {
      if (!el.isConnected) tourClose(el);
      else if (!card.contains(ev.target)) card.querySelector("[data-primary]")?.focus();
    };
    el._key = (ev) => (el.isConnected ? tourKey(el, ev) : tourClose(el));
    // aberto pela app: espera entrar na página (showPopover pede um elemento conectado)
    requestAnimationFrame(() => el.isConnected && tourSync(el));
    return el;
  },
  update(el, prop) {
    if (prop !== "step" && prop !== "steps") return false;
    tourSync(el);
    return true;
  },
});

// ---- src/kinds/calendar.js
// Calendário (o mês em grade, como o do shadcn) e o DatePicker que o abre num popover.

const CAL_WEEKDAYS = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];
const CAL_MONTH = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric" });
const CAL_MONTH_NAME = new Intl.DateTimeFormat("pt-BR", { month: "long" });
const CAL_LONG = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "long", year: "numeric" });

function calIso(d) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function calParse(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : null;
}

function calAddDays(d, n) {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
}

function calAddMonths(d, n) {
  // dia 31 + 1 mês cai no último dia do mês seguinte, não no dia 3 do outro
  const last = new Date(d.getFullYear(), d.getMonth() + n + 1, 0).getDate();
  return new Date(d.getFullYear(), d.getMonth() + n, Math.min(d.getDate(), last));
}

function calCapital(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

// O valor do calendário: texto ISO ("" sem data) ou, no intervalo, `[início, fim]`.
function calValue(v, range) {
  if (!range) return typeof v === "string" ? v : "";
  return Array.isArray(v) && v.length === 2 ? [v[0] || "", v[1] || ""] : ["", ""];
}

let calSelectSeq = 0;

// Mês e ano usam o Select da lib (lista no tema), não o <select> do sistema.
function calSelect(label, options, onChoose) {
  const box = UI.h("div", "ui-select ui-calendar-select");
  const trigger = UI.h("button", "ui-select-trigger sm");
  trigger.type = "button";
  trigger.setAttribute("role", "combobox");
  trigger.setAttribute("aria-haspopup", "listbox");
  trigger.setAttribute("aria-expanded", "false");
  trigger.setAttribute("aria-label", label);
  const text = UI.h("span", "ui-select-label");
  const caret = UI.glyph("span", "ui-select-caret", "down");
  caret.setAttribute("aria-hidden", "true");
  trigger.append(text, caret);
  const popup = UI.h("div", "ui-select-popup");
  popup.id = `ui-calendar-list-${++calSelectSeq}`;
  popup.setAttribute("role", "listbox");
  popup.setAttribute("aria-label", label);
  popup.hidden = true;
  trigger.setAttribute("aria-controls", popup.id);
  box.append(trigger, popup);
  const p = { value: "", options: options.map(([value, label]) => ({ value, label })), onChoose };
  box._select = formSelectController(box, trigger, popup, p, text);
  box._trigger = trigger;
  return box;
}

function calSelectSet(box, value, disabled) {
  box._select.state.value = value;
  box._select.sync();
  box._trigger.disabled = disabled;
}

// Põe nos seletores o mês e o ano do foco; o ano vai de `min` a `max`, ou de 100 atrás a 20 adiante.
function calSyncCaption(st, month, year) {
  const y = st.focus.getFullYear();
  const lo = Math.min(y, st.min ? Number(st.min.slice(0, 4)) : y - 100);
  const hi = Math.max(y, st.max ? Number(st.max.slice(0, 4)) : y + 20);
  if (year.dataset.span !== `${lo}-${hi}`) {
    year.dataset.span = `${lo}-${hi}`;
    year._select.state.options = Array.from({ length: hi - lo + 1 }, (_, k) => {
      const value = String(lo + k);
      return { value, label: value };
    });
  }
  calSelectSet(month, String(st.focus.getMonth()), st.disabled);
  calSelectSet(year, String(y), st.disabled);
}

/** Monta o calendário. `onPick(valor)` recebe o dia (ou `[início, fim]`); `el._cal` troca valor, opções e foco. */
function buildCalendar({ value, min, max, disabled, mode, first_day: first, onPick }) {
  const st = {
    min: min || "",
    max: max || "",
    disabled: !!disabled,
    range: mode === "range",
    first: first || 0,
    pending: "",
  };
  st.value = calValue(value, st.range);
  st.focus = calParse(st.range ? st.value[0] : st.value) || new Date();
  const el = UI.h("div", "ui-calendar");
  const head = UI.h("div", "ui-calendar-head");
  const prev = UI.glyph("button", "ui-calendar-nav", "left");
  const next = UI.glyph("button", "ui-calendar-nav", "right");
  const caption = UI.h("div", "ui-calendar-caption");
  const months = Array.from({ length: 12 }, (_, m) => [
    String(m),
    calCapital(CAL_MONTH_NAME.format(new Date(2000, m, 1))),
  ]);
  // vai para outro mês mantendo o dia do foco (no último dia, se o mês for menor)
  const jump = (y, m) => {
    st.focus = new Date(y, m, Math.min(st.focus.getDate(), new Date(y, m + 1, 0).getDate()));
    render();
  };
  const month = calSelect("Mês", months, (m) => jump(st.focus.getFullYear(), Number(m)));
  const year = calSelect("Ano", [], (y) => jump(Number(y), st.focus.getMonth()));
  caption.append(month, year);
  prev.type = next.type = "button";
  prev.setAttribute("aria-label", "Mês anterior");
  next.setAttribute("aria-label", "Próximo mês");
  head.append(prev, caption, next);
  const grid = UI.h("table", "ui-calendar-grid");
  grid.setAttribute("role", "grid");
  const today = UI.h("button", "ui-button ghost sm ui-calendar-today", "Hoje");
  today.type = "button";
  el.append(head, grid, today);

  const outOfRange = (iso) => st.disabled || (st.min && iso < st.min) || (st.max && iso > st.max);
  const focusDay = () => grid.querySelector("[tabindex='0']")?.focus();
  const render = () => {
    const first = new Date(st.focus.getFullYear(), st.focus.getMonth(), 1);
    calSyncCaption(st, month, year);
    grid.setAttribute("aria-label", calCapital(CAL_MONTH.format(first)));
    grid.replaceChildren(calHead(st.first), calBody(first, st, outOfRange, pick));
    today.disabled = st.disabled;
  };
  const move = (date) => {
    st.focus = date;
    render();
    focusDay();
  };
  function pick(date) {
    const iso = calIso(date);
    st.focus = date;
    if (!st.range) {
      st.value = iso;
      onPick(iso);
    } else if (!st.pending) {
      st.pending = iso;
      st.value = [iso, ""];
      render();
      focusDay();
    } else {
      const done = iso < st.pending ? [iso, st.pending] : [st.pending, iso];
      st.pending = "";
      st.value = done;
      onPick(done);
    }
  }
  prev.addEventListener("click", () => move(calAddMonths(st.focus, -1)));
  next.addEventListener("click", () => move(calAddMonths(st.focus, 1)));
  today.addEventListener("click", () => {
    const now = new Date();
    if (outOfRange(calIso(now))) move(now);
    else pick(now);
  });
  grid.addEventListener("keydown", (ev) => calKey(ev, st, move, outOfRange, pick));
  el._cal = {
    set(v) {
      st.value = calValue(v, st.range);
      st.pending = "";
      st.focus = calParse(st.range ? st.value[0] : st.value) || st.focus;
      render();
    },
    setOptions(p) {
      const range = p.mode === "range";
      if (range !== st.range) st.value = calValue(st.value, range);
      Object.assign(st, { min: p.min || "", max: p.max || "", disabled: !!p.disabled, range, first: p.first_day || 0 });
      render();
    },
    focus: focusDay,
  };
  render();
  return el;
}

function calHead(first) {
  const thead = UI.h("thead");
  const row = UI.h("tr");
  for (let i = 0; i < 7; i++) {
    const th = UI.h("th", "ui-calendar-weekday", CAL_WEEKDAYS[(i + first) % 7]);
    th.scope = "col";
    row.append(th);
  }
  thead.append(row);
  return thead;
}

// Quantos dias o dia da semana de `date` está depois do primeiro dia da semana.
const calOffset = (date, first) => (date.getDay() - first + 7) % 7;

function calMarks(iso, st) {
  if (!st.range) return { on: iso === st.value, start: false, end: false, between: false };
  const [a, b] = st.value;
  return { on: iso === a || iso === b, start: iso === a, end: iso === b, between: !!(a && b && iso > a && iso < b) };
}

function calBody(first, st, outOfRange, pick) {
  const tbody = UI.h("tbody");
  const today = calIso(new Date());
  const focus = calIso(st.focus);
  const lead = calOffset(first, st.first);
  const start = calAddDays(first, -lead);
  const weeks = Math.ceil((lead + new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()) / 7);
  for (let w = 0; w < weeks; w++) {
    const row = UI.h("tr");
    for (let d = 0; d < 7; d++) {
      const date = calAddDays(start, w * 7 + d);
      const iso = calIso(date);
      const mark = calMarks(iso, st);
      const cell = UI.h("td");
      cell.setAttribute("role", "gridcell");
      const btn = UI.h("button", "ui-calendar-day", String(date.getDate()));
      btn.type = "button";
      btn.dataset.iso = iso;
      btn.tabIndex = iso === focus ? 0 : -1;
      btn.disabled = !!outOfRange(iso);
      btn.setAttribute("aria-label", CAL_LONG.format(date));
      btn.classList.toggle("outside", date.getMonth() !== first.getMonth());
      btn.classList.toggle("today", iso === today);
      btn.classList.toggle("selected", mark.on);
      cell.classList.toggle("range-start", mark.start);
      cell.classList.toggle("range-end", mark.end);
      cell.classList.toggle("in-range", mark.between);
      cell.setAttribute("aria-selected", String(mark.on || mark.between));
      if (iso === today) btn.setAttribute("aria-current", "date");
      btn.addEventListener("click", () => pick(date));
      cell.append(btn);
      row.append(cell);
    }
    tbody.append(row);
  }
  return tbody;
}

const CAL_STEPS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };

function calKey(ev, st, move, outOfRange, pick) {
  const f = st.focus;
  let date = null;
  if (ev.key in CAL_STEPS) date = calAddDays(f, CAL_STEPS[ev.key]);
  else if (ev.key === "PageUp") date = calAddMonths(f, ev.shiftKey ? -12 : -1);
  else if (ev.key === "PageDown") date = calAddMonths(f, ev.shiftKey ? 12 : 1);
  else if (ev.key === "Home") date = calAddDays(f, -calOffset(f, st.first));
  else if (ev.key === "End") date = calAddDays(f, 6 - calOffset(f, st.first));
  else if (ev.key === "Enter" || ev.key === " ") {
    ev.preventDefault();
    if (!outOfRange(calIso(f))) pick(f);
    return;
  } else return;
  ev.preventDefault();
  move(date);
}

UI.kind("calendar", {
  leaf: true,
  create(node) {
    const el = buildCalendar({
      ...node.p,
      onPick: (picked) => {
        el._cal.set(picked);
        el._cal.focus();
        UI.emit(el._node.id, "change", picked);
      },
    });
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "value") el._cal.set(node.p.value);
    else if (["min", "max", "disabled", "mode", "first_day"].includes(prop)) el._cal.setOptions(node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- DatePicker

const CAL_BR = /^(\d{2})\/(\d{2})\/(\d{4})$/;

function calBr(iso) {
  const d = calParse(iso);
  return d ? `${iso.slice(8)}/${iso.slice(5, 7)}/${d.getFullYear()}` : "";
}

// "dd/mm/aaaa" → ISO, ou "" se não for uma data de verdade
function calFromBr(text) {
  const m = CAL_BR.exec(text.trim());
  if (!m) return "";
  const iso = `${m[3]}-${m[2]}-${m[1]}`;
  const d = calParse(iso);
  return d && calIso(d) === iso ? iso : "";
}

// Digitar só números: as barras e o " - " do intervalo entram sozinhos.
function calMask(text, range) {
  const digits = text.replace(/\D/g, "").slice(0, range ? 16 : 8);
  const one = (d) => [d.slice(0, 2), d.slice(2, 4), d.slice(4)].filter(Boolean).join("/");
  return range && digits.length > 8 ? `${one(digits.slice(0, 8))} - ${one(digits.slice(8))}` : one(digits);
}

function datepickerText(p) {
  const range = p.mode === "range";
  const v = calValue(p.value, range);
  return range ? (v[0] && v[1] ? `${calBr(v[0])} - ${calBr(v[1])}` : "") : calBr(v);
}

// O que a pessoa digitou → valor novo (ISO ou `[início, fim]`), ou null se for inválido ou fora de min/max.
function datepickerParse(text, p) {
  const range = p.mode === "range";
  const parts = text.split("-").map((t) => t.trim());
  const isos = parts.map(calFromBr);
  if (isos.length !== (range ? 2 : 1) || isos.some((iso) => !iso)) return null;
  isos.sort();
  if (isos.some((iso) => (p.min && iso < p.min) || (p.max && iso > p.max))) return null;
  return range ? isos : isos[0];
}

function datepickerSync(dp, p) {
  const text = datepickerText(p);
  dp.input.value = text;
  dp.input.removeAttribute("aria-invalid");
  dp.input.placeholder = p.placeholder || (p.mode === "range" ? "dd/mm/aaaa - dd/mm/aaaa" : "dd/mm/aaaa");
}

function datepickerCommit(wrap) {
  const dp = wrap._dp;
  const p = wrap._node.p;
  const text = dp.input.value.trim();
  const empty = p.mode === "range" ? ["", ""] : "";
  const next = text ? datepickerParse(text, p) : empty;
  if (next === null) {
    dp.input.setAttribute("aria-invalid", "true");
    return;
  }
  dp.input.removeAttribute("aria-invalid");
  if (JSON.stringify(next) === JSON.stringify(calValue(p.value, p.mode === "range"))) {
    datepickerSync(dp, p);
    return;
  }
  dp.cal._cal.set(next);
  datepickerSync(dp, { ...p, value: next });
  UI.emit(wrap._node.id, "change", next);
}

UI.kind("datepicker", {
  leaf: true,
  create(node) {
    const p = node.p;
    const input = UI.h("input", "ui-input-control ui-datepicker-input");
    input.type = "text";
    input.autocomplete = "off";
    input.disabled = !!p.disabled;
    const wrap = formBox(node, input, `ui-datepicker${p.mode === "range" ? " range" : ""}`);
    const box = input.parentElement;
    const trigger = UI.h("button", "ui-input-action ui-datepicker-trigger");
    trigger.type = "button";
    trigger.disabled = !!p.disabled;
    trigger.setAttribute("aria-label", "Abrir calendário");
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-expanded", "false");
    if (p.calendar_icon) trigger.append(UI.icon(p.calendar_icon, 16));
    const panel = UI.h("div", "ui-datepicker-panel");
    panel.id = `ui-datepicker-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "Escolher data");
    trigger.setAttribute("aria-controls", panel.id);
    trigger.setAttribute("popovertarget", panel.id);
    const cal = buildCalendar({
      ...p,
      disabled: false,
      onPick: (picked) => {
        panel.hidePopover();
        trigger.focus();
        datepickerSync(wrap._dp, { ...wrap._node.p, value: picked });
        UI.emit(wrap._node.id, "change", picked);
      },
    });
    panel.append(cal);
    box.append(trigger, panel);
    wrap._dp = { input, trigger, cal, box };
    datepickerSync(wrap._dp, p);
    input.addEventListener("input", () => {
      input.value = calMask(input.value, wrap._node.p.mode === "range");
      input.removeAttribute("aria-invalid");
    });
    input.addEventListener("change", () => datepickerCommit(wrap));
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") datepickerCommit(wrap);
      else if (ev.key === "ArrowDown" && !panel.matches(":popover-open")) {
        ev.preventDefault();
        panel.showPopover();
      }
    });
    panel.addEventListener("toggle", (ev) => {
      const isOpen = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(isOpen));
      if (!isOpen) return;
      cal._cal.set(wrap._node.p.value);
      positionPanel(panel, box);
      cal._cal.focus();
    });
    panel.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape") return;
      ev.preventDefault();
      panel.hidePopover();
      trigger.focus();
    });
    return wrap;
  },
  update(el, prop, _value, node) {
    const p = node.p;
    const dp = el._dp;
    if (["value", "placeholder", "mode"].includes(prop)) datepickerSync(dp, p);
    if (prop === "mode") dp.box.classList.toggle("range", p.mode === "range");
    if (["min", "max", "mode", "first_day"].includes(prop)) dp.cal._cal.setOptions({ ...p, disabled: false });
    else if (prop === "disabled") dp.input.disabled = dp.trigger.disabled = !!p.disabled;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, p);
    else if (!["value", "placeholder", "label"].includes(prop)) return false;
    return true;
  },
});

// ---- src/kinds/canvas-view.js
// Tela com pan e zoom, em comum entre FlowEditor e Graph: a vista é { x, y, k } (translação em px e escala).
// Funções puras e o rastreio do ponteiro; cada componente decide o que desenhar.

const VIEW_MIN_K = 0.2;
const VIEW_MAX_K = 2.5;
const VIEW_WHEEL_STEP = 1.0015; // fator por unidade de deltaY da roda
const VIEW_FIT_PAD = 64; // px de folga ao ajustar à tela

UI.viewport = {
  make: () => ({ x: 0, y: 0, k: 1 }),

  clamp: (k) => Math.max(VIEW_MIN_K, Math.min(VIEW_MAX_K, k)),

  /** Muda a escala mantendo parado o ponto (px, py) da tela (coordenadas locais à caixa). */
  zoomAt(v, px, py, factor) {
    const k = UI.viewport.clamp(v.k * factor);
    const f = k / v.k;
    v.x = px - (px - v.x) * f;
    v.y = py - (py - v.y) * f;
    v.k = k;
  },

  /** Roda: com Ctrl (ou `always`) dá zoom no cursor; sem, anda com a vista. Devolve true se mexeu. */
  wheel(ev, v, rect, always = false) {
    if (!ev.deltaY && !ev.deltaX) return false;
    if (ev.ctrlKey || always) {
      UI.viewport.zoomAt(v, ev.clientX - rect.left, ev.clientY - rect.top, VIEW_WHEEL_STEP ** -ev.deltaY);
    } else {
      v.x -= ev.deltaX;
      v.y -= ev.deltaY;
    }
    return true;
  },

  /** Ajusta a vista para a caixa do mundo { x0, y0, x1, y1 } caber numa tela de w × h (sem passar de `maxK`). */
  fit(v, box, w, h, maxK = 1) {
    const bw = Math.max(box.x1 - box.x0, 1);
    const bh = Math.max(box.y1 - box.y0, 1);
    const k = UI.viewport.clamp(Math.min((w - 2 * VIEW_FIT_PAD) / bw, (h - 2 * VIEW_FIT_PAD) / bh, maxK));
    v.k = k;
    v.x = (w - bw * k) / 2 - box.x0 * k;
    v.y = (h - bh * k) / 2 - box.y0 * k;
  },

  /** Rastreia o ponteiro no documento (não precisa de captura): move(e, dx, dy) e end(e, cancelado). */
  track(ev, move, end) {
    const id = ev.pointerId;
    const x0 = ev.clientX;
    const y0 = ev.clientY;
    const onMove = (e) => e.pointerId === id && move(e, e.clientX - x0, e.clientY - y0);
    const stop = (cancelled) => (e) => {
      if (e.pointerId !== id) return;
      document.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerup", up);
      document.removeEventListener("pointercancel", cancel);
      end?.(e, cancelled);
    };
    const up = stop(false);
    const cancel = stop(true);
    document.addEventListener("pointermove", onMove);
    document.addEventListener("pointerup", up);
    document.addEventListener("pointercancel", cancel);
  },
};

// ---- src/kinds/charts.js
// O Python manda o SVG pronto; só o SVG gerado pela lib usa innerHTML aqui (rótulos já escapados).
// O tooltip é o único JS do gráfico: lê `data-tip` = [título, [[nome, valor, cor 1..5], ...]] do alvo
// sob o mouse ou com foco e monta a caixa com textContent.
UI.kind("chart", {
  leaf: true,
  create(node) {
    const el = UI.h("div", `ui-chart ${node.p.chart || ""} enter`);
    el.innerHTML = node.p.svg || "";
    UI.chartTips(el);
    // o SVG escala com a largura: acima da largura do viewBox, o texto encolhe na mesma proporção e fica do tamanho de sempre
    new ResizeObserver(() => {
      const box = el.querySelector("svg")?.viewBox.baseVal.width;
      if (box && el.clientWidth) el.style.setProperty("--chart-zoom", Math.min(1, box / el.clientWidth));
    }).observe(el);
    setTimeout(() => el.classList.remove("enter"), 600);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "svg") return false;
    const tip = el._tip;
    el.innerHTML = value;
    if (tip) {
      tip.hidden = true;
      el.append(tip);
    }
    return true;
  },
});

UI.chartTips = (el) => {
  const show = (target, x, y) => {
    const [title, rows] = JSON.parse(target.dataset.tip);
    const tip = el._tip || (el._tip = el.appendChild(UI.h("div", "ui-chart-tip")));
    tip.setAttribute("aria-hidden", "true");
    tip.replaceChildren();
    if (title) tip.append(UI.h("div", "ui-chart-tip-title", title));
    for (const [name, value, color] of rows) {
      const row = UI.h("div", "ui-chart-tip-row");
      const dot = UI.h("span", "ui-chart-tip-dot");
      dot.style.background = `var(--chart-${color})`;
      row.append(dot);
      if (name) row.append(UI.h("span", "ui-chart-tip-name", name));
      row.append(UI.h("span", "ui-chart-tip-value", value));
      tip.append(row);
    }
    tip.hidden = false;
    const box = el.getBoundingClientRect();
    const left = x - box.left + 12;
    const fits = left + tip.offsetWidth <= box.width;
    tip.style.left = `${Math.max(0, fits ? left : x - box.left - tip.offsetWidth - 12)}px`;
    tip.style.top = `${Math.max(0, y - box.top - tip.offsetHeight - 8)}px`;
  };
  const hide = () => {
    if (el._tip) el._tip.hidden = true;
  };
  const target = (event) => event.target.closest?.("[data-tip]");
  el.addEventListener("pointermove", (event) => {
    const t = target(event);
    if (t) show(t, event.clientX, event.clientY);
    else hide();
  });
  el.addEventListener("pointerleave", hide);
  el.addEventListener("focusin", (event) => {
    const t = target(event);
    if (!t) return;
    const r = t.getBoundingClientRect();
    show(t, r.left + r.width / 2, r.top + r.height / 2);
  });
  el.addEventListener("focusout", hide);
  el.addEventListener("keydown", (event) => {
    if (event.key === "Escape") hide();
  });
};

// ---- src/kinds/chat.js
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

// ---- src/kinds/chrome.js
// Moldura do app: busca do cabeçalho, botão flutuante, lista de atalhos e painel de aparência.

UI.kind("theme-toggle", {
  leaf: true,
  create(node) {
    const el = UI.h("button", "ui-button ghost md icon-only ui-theme-toggle");
    el.type = "button";
    el.setAttribute("aria-label", "Trocar tema claro e escuro");
    el.title = "Trocar tema";
    // os dois ícones ficam no botão; o CSS mostra o certo para o tema atual
    const moon = UI.h("span", "ui-theme-moon");
    moon.append(UI.icon(node.p.moon, 16));
    const sun = UI.h("span", "ui-theme-sun");
    sun.append(UI.icon(node.p.sun, 16));
    el.append(moon, sun);
    el.addEventListener("click", () => {
      const mode = document.documentElement.classList.contains("dark") ? "light" : "dark";
      UI.setTheme(mode);
      UI.emit(el._node.id, "change", mode);
    });
    return el;
  },
});

UI.kind("search-button", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("button", "ui-search-button");
    el.type = "button";
    el.setAttribute("aria-label", `${p.text} (${p.shortcut})`);
    if (p.search_icon) el.append(UI.icon(p.search_icon, 14));
    el.append(UI.h("span", "ui-search-button-text", p.text), UI.kbd(p.shortcut));
    el.addEventListener("click", () => {
      if ((el._node.on || []).includes("click")) return UI.emit(el._node.id, "click");
      // sem handler: abre a CommandPalette montada, como o Ctrl+K
      const palette = document.querySelector("dialog.ui-palette");
      if (palette && !palette.open) UI.emit(palette._node.id, "change", true);
    });
    return el;
  },
});

UI.kind("fab", {
  leaf: true,
  create(node) {
    const el = UI.h("button", "ui-fab");
    el.type = "button";
    el.setAttribute("aria-label", node.p.label);
    el.title = node.p.label;
    el.append(UI.icon(node.p.icon, 18));
    el.addEventListener("click", () => UI.emit(el._node.id, "click"));
    return el;
  },
});

UI.kind("shortcuts", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-shortcuts");
    for (const group of node.p.groups || []) {
      const box = UI.h("section", "ui-shortcuts-group");
      box.append(UI.h("h3", "ui-shortcuts-title", group.title));
      const list = UI.h("dl", "ui-shortcuts-list");
      for (const [keys, text] of group.keys) {
        const row = UI.h("div", "ui-shortcuts-row");
        const term = UI.h("dt");
        term.append(UI.kbd(keys));
        row.append(term, UI.h("dd", "", text));
        list.append(row);
      }
      box.append(list);
      el.append(box);
    }
    return el;
  },
});

// ---------------------------------------------------------------- Appearance

const LOOK_FIELDS = ["mode", "base", "accent", "radius", "scale", "motion"];

function lookSection(el, title, field, options) {
  const box = UI.h("div", "ui-look-section");
  const label = UI.h("div", "ui-look-label", title);
  label.id = `ui-look-${el._id}-${field}`;
  const grid = UI.h("div", `ui-look-grid ${field}`);
  grid.setAttribute("role", "group");
  grid.setAttribute("aria-labelledby", label.id);
  for (const [value, text, extra] of options) {
    const btn = UI.h("button", "ui-look-option");
    btn.type = "button";
    btn.dataset.field = field;
    btn._value = value;
    if (field === "mode") btn.append(UI.icon(extra, 14));
    else if (extra) {
      const dot = UI.h("span", "ui-look-swatch");
      dot.style.background = extra;
      btn.append(dot);
    }
    btn.append(String(text));
    btn.addEventListener("click", () => lookPick(el, field, value));
    grid.append(btn);
  }
  box.append(label, grid);
  return box;
}

function lookPick(el, field, value) {
  const p = el._node.p;
  const next = Object.fromEntries(LOOK_FIELDS.map((name) => [name, p[name]]));
  next[field] = value;
  UI.emit(el._node.id, "change", next);
}

function lookPaint(el, p) {
  for (const btn of el.querySelectorAll(".ui-look-option")) {
    btn.setAttribute("aria-pressed", String(p[btn.dataset.field] === btn._value));
  }
  el._motion.setAttribute("aria-checked", String(!!p.motion));
  setStyle("ardor-look", p.css);
  // escala e raio mudam o tamanho do painel aberto: reposiciona para não vazar da tela
  const panel = el.closest(".ui-popover-panel:popover-open");
  if (panel) positionPanel(panel, panel.previousElementSibling);
  UI.setTheme(p.mode);
}

UI.kind("appearance", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-appearance");
    el._id = node.id; // el._node só existe depois do create
    const t = p.labels;
    if (p.heading !== false) el.append(UI.h("div", "ui-look-title", t.title), UI.h("p", "ui-look-desc", t.description));
    el.append(lookSection(el, t.mode, "mode", p.modes));
    el.append(lookSection(el, t.base, "base", p.bases));
    el.append(lookSection(el, t.accent, "accent", p.accents));
    el.append(
      lookSection(
        el,
        t.radius,
        "radius",
        p.radii.map((r) => [r, r]),
      ),
    );
    el.append(
      lookSection(
        el,
        t.scale,
        "scale",
        p.scales.map((s) => [s, `${s}%`]),
      ),
    );
    const row = UI.h("label", "ui-switch-row setting");
    const text = UI.h("span", "ui-switch-text");
    text.append(UI.h("span", "ui-switch-label", t.motion), UI.h("span", "ui-switch-desc", t.motion_description));
    const motion = UI.h("button", "ui-switch");
    motion.type = "button";
    motion.setAttribute("role", "switch");
    motion.append(UI.h("span", "ui-switch-thumb"));
    motion.addEventListener("click", () => lookPick(el, "motion", !el._node.p.motion));
    row.append(text, motion);
    el.append(row);
    el._motion = motion;
    lookPaint(el, p);
    return el;
  },
  update(el, prop, _value, node) {
    if (![...LOOK_FIELDS, "css"].includes(prop)) return false;
    lookPaint(el, node.p);
    return true;
  },
});

// ---- src/kinds/content.js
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
    let el;
    if (p.src) {
      el = UI.h("img", "ui-avatar");
      el.referrerPolicy = "no-referrer";
      el.src = p.src;
      el.alt = p.name || p.initials || "";
      // imagem quebrada: troca pelas iniciais
      el.addEventListener("error", () => {
        const fb = UI.h("span", "ui-avatar ui-avatar-fallback", p.initials || "?");
        fb.setAttribute("role", "img");
        fb.setAttribute("aria-label", p.name || p.initials || "avatar");
        fb.className = `${el.className} ui-avatar-fallback`;
        fb.style.cssText = el.style.cssText;
        el.replaceWith(fb);
      });
    } else {
      el = UI.h("span", "ui-avatar ui-avatar-fallback", p.initials || "?");
      el.setAttribute("role", "img");
      el.setAttribute("aria-label", p.name || p.initials || "avatar");
    }
    // "sm"/"lg" são classes; um número (ou texto CSS) vai para --avatar-size, que a imagem e as iniciais seguem
    if (p.size === "sm" || p.size === "lg") el.classList.add(p.size);
    else if (p.size != null && p.size !== "md") el.style.setProperty("--avatar-size", UI.size(p.size));
    if (p.focusable) el.tabIndex = 0; // o "+N" do AvatarGroup: a dica com os nomes abre também no foco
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
    img.referrerPolicy = "no-referrer"; // imagem remota não leva o endereço da página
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
      close.setAttribute("aria-label", p.close_label || "Fechar aviso");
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
    if (!node.p.show_value) return el;
    const wrap = UI.h("div", "ui-progress-wrap");
    const value = UI.h("span", "ui-progress-value");
    wrap.append(el, value);
    wrap._bar = el;
    wrap._value = value;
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
    el.setAttribute("aria-label", node.p.label || "Carregando");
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

// Estado de cada passo (feito, atual, a fazer, erro) sem refazer a lista.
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

// ---- src/kinds/data.js
// Tabela virtual: só as linhas visíveis, fatias pedidas ao Python.

const DATA_OVERSCAN = 8;
const DATA_MIN_COL = 56; // menor largura (px) ao arrastar a borda de uma coluna

// ---------------------------------------------------------------- tabela virtual

// Colunas do grid: [caixa de marcar] + colunas + [menu de ações]. `widths` vem do arrasto da borda.
function dataCols(p, widths) {
  const columns = p.columns || [];
  const parts = columns.map((col, i) => {
    const w = widths?.[i];
    if (w != null) return i === columns.length - 1 ? `minmax(${w}px, 1fr)` : `${w}px`;
    if (col.width == null) return "1fr";
    return typeof col.width === "number" ? `${col.width}px` : String(col.width);
  });
  if (p.checked != null) parts.unshift("2.5rem");
  if (p.actions) parts.push("3rem");
  return parts.join(" ") || "1fr";
}

function dataCheckbox(label) {
  const box = UI.h("input", "ui-checkbox");
  box.type = "checkbox";
  box.setAttribute("aria-label", label);
  return box;
}

function dataSortHead(el, cell, col) {
  const sort = el._table.st.sort;
  const dir = sort && sort[0] === col.name ? (sort[1] ? "descending" : "ascending") : "none";
  cell.setAttribute("aria-sort", dir);
  const btn = UI.h("button", "ui-table-sort");
  btn.type = "button";
  btn.append(UI.h("span", "", col.label));
  const icon = dir === "ascending" ? "arrowUp" : dir === "descending" ? "arrowDown" : "updown";
  const arrow = UI.glyph("span", "ui-table-arrow", icon, 14);
  arrow.setAttribute("aria-hidden", "true");
  btn.append(arrow);
  btn.addEventListener("click", () => {
    const now = el._table.st.sort;
    UI.emit(el._node.id, "sort", [col.name, now && now[0] === col.name ? !now[1] : false]);
  });
  cell.append(btn);
}

// Cabeçalho com menu (a tabela tem `filters`): o botão abre ordem, busca na coluna, mover e ocultar.
function dataMenuHead(el, cell, col) {
  const st = el._table.st;
  const sorted = st.sort && st.sort[0] === col.name;
  if (col.sortable) cell.setAttribute("aria-sort", sorted ? (st.sort[1] ? "descending" : "ascending") : "none");
  const btn = UI.h("button", "ui-table-sort");
  btn.type = "button";
  btn.dataset.menuCol = col.name;
  btn.setAttribute("aria-haspopup", "menu");
  btn.setAttribute("aria-expanded", "false");
  btn.append(UI.h("span", "", col.label));
  const marks = [];
  if (col.sortable) marks.push(UI.ICONS[sorted ? (st.sort[1] ? "arrowDown" : "arrowUp") : "updown"]);
  const filtered = !!st.filters[col.name] || !!st.picks[col.name]?.length;
  if (filtered) marks.push(el._node.p.menu_icons.filter);
  for (const inner of marks) {
    const mark = UI.h("span", `ui-table-arrow${inner === marks[0] && col.sortable && !sorted ? "" : " active"}`);
    mark.setAttribute("aria-hidden", "true");
    mark.append(UI.icon(inner, 14));
    btn.append(mark);
  }
  if (filtered) btn.setAttribute("aria-description", "Coluna filtrada");
  btn.addEventListener("click", () => dataColMenuOpen(el, col, btn));
  cell.append(btn);
}

function dataColMenu() {
  const panel = UI.h("div", "ui-menu ui-table-colmenu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.addEventListener("keydown", (ev) => {
    if (ev.target === panel._input && (ev.key === "Home" || ev.key === "End")) return; // são do campo
    if (ev.target === panel._input && ev.key === "Enter") panel.hidePopover();
    else menuKeydown(panel, ev);
  });
  panel.addEventListener("toggle", (ev) => {
    const open = ev.newState === "open";
    panel._trigger?.setAttribute("aria-expanded", String(open));
    if (!open) return;
    positionPanel(panel, panel._trigger);
    (panel._input || panel._items[0])?.focus();
  });
  return panel;
}

// Os valores da coluna, com caixa de marcar e a contagem de linhas; a busca do menu também estreita esta lista.
function dataColOptions(el, col, options, input) {
  const st = el._table.st;
  const panel = el._table.colmenu;
  const list = UI.h("div", "ui-table-colopts");
  list.setAttribute("role", "group");
  list.setAttribute("aria-label", `Valores de ${col.label}`);
  const picked = new Set(st.picks[col.name] || []);
  const rows = options.map(([text, count]) => {
    const btn = UI.h("button", "ui-menu-item");
    btn.type = "button";
    btn.setAttribute("role", "menuitemcheckbox");
    btn.setAttribute("aria-checked", String(picked.has(text)));
    btn.tabIndex = -1;
    const box = UI.glyph("span", "ui-table-colbox", "check", 12);
    box.setAttribute("aria-hidden", "true");
    btn.append(box, UI.h("span", "ui-menu-text", text || "(vazio)"), UI.h("span", "ui-menu-shortcut", String(count)));
    btn.addEventListener("click", () => {
      if (picked.has(text)) picked.delete(text);
      else picked.add(text);
      btn.setAttribute("aria-checked", String(picked.has(text)));
      UI.emit(el._node.id, "picks", [col.name, [...picked]]); // o menu fica aberto: dá para marcar várias
    });
    list.append(btn);
    panel._items.push(btn);
    return [btn, text.toLowerCase()];
  });
  const narrow = () => {
    const needle = input.value.trim().toLowerCase();
    for (const [btn, text] of rows) {
      btn.hidden = !!needle && !text.includes(needle);
      btn.disabled = btn.hidden; // fora da navegação por setas
    }
  };
  input.addEventListener("input", narrow);
  narrow();
  return list;
}

const DATA_FILTER_DELAY = 200; // ms sem digitar antes de mandar o filtro da coluna

function dataColMenuOpen(el, col, trigger) {
  const p = el._node.p;
  const st = el._table.st;
  const panel = el._table.colmenu;
  const names = (p.columns || []).map((c) => c.name);
  Object.assign(panel, { _trigger: trigger, _col: col.name, _items: [], _input: null });
  panel.replaceChildren();
  const item = (text, inner, event, data, { active = false, disabled = false } = {}) => {
    const btn = UI.h("button", "ui-menu-item");
    btn.type = "button";
    btn.setAttribute("role", "menuitem");
    btn.tabIndex = -1;
    btn.disabled = disabled;
    btn.append(UI.icon(inner, 14), UI.h("span", "ui-menu-text", text));
    if (active) btn.append(UI.glyph("span", "ui-menu-shortcut", "check", 14));
    btn.addEventListener("click", () => {
      panel.hidePopover();
      UI.emit(el._node.id, event, data);
    });
    panel.append(btn);
    panel._items.push(btn);
    return btn;
  };
  // uma linha só: a busca da coluna e, ao lado, os dois botões de ordem (só o ícone)
  const bar = UI.h("div", "ui-table-colbar");
  const box = UI.h("label", "ui-table-colsearch");
  const input = UI.h("input", "ui-input-control");
  input.placeholder = `Filtrar ${col.label}...`;
  input.setAttribute("aria-label", `Filtrar ${col.label}`);
  input.value = st.filters[col.name] || "";
  let timer = null;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => UI.emit(el._node.id, "filter", [col.name, input.value]), DATA_FILTER_DELAY);
  });
  box.append(UI.icon(p.menu_icons.search, 14), input);
  bar.append(box);
  panel.append(bar);
  panel._items.push(input);
  panel._input = input;
  if (col.sortable) {
    const now = st.sort && st.sort[0] === col.name ? st.sort[1] : null;
    for (const [label, icon, desc] of [
      ["Ordem crescente", "arrowUp", false],
      ["Ordem decrescente", "arrowDown", true],
    ]) {
      const btn = UI.glyph("button", `ui-table-colsort${now === desc ? " active" : ""}`, icon, 14);
      btn.type = "button";
      btn.title = label;
      btn.setAttribute("aria-label", label);
      btn.setAttribute("aria-pressed", String(now === desc));
      btn.addEventListener("click", () => {
        panel.hidePopover();
        UI.emit(el._node.id, "sort", [col.name, desc]);
      });
      bar.append(btn);
      panel._items.push(btn);
    }
  }
  const options = p.facets?.[col.name] || [];
  if (options.length) panel.append(dataColOptions(el, col, options, input));
  if (st.filters[col.name] || st.picks[col.name]?.length) {
    const clear = item("Limpar filtro", UI.ICONS.x, "filter", [col.name, ""]);
    clear.addEventListener("click", () => UI.emit(el._node.id, "picks", [col.name, []]));
  }
  if (p.hide) {
    panel.append(UI.h("div", "ui-menu-sep"));
    item("Ocultar coluna", p.menu_icons.hide, "hide", col.name, { disabled: names.length < 2 });
  }
  panel.showPopover();
}

const DATA_DRAG_START = 5; // px que o ponteiro anda antes de o clique virar arrasto

// Segurar e arrastar o cabeçalho troca a coluna de lugar. A coluna acompanha o ponteiro e as vizinhas abrem
// espaço deslizando. Com eventos de ponteiro, não o arrastar-e-soltar nativo, que trava a janela do Qt no Wayland.
function dataHeadDrag(el, cell, col) {
  const t = el._table;
  cell.classList.add("draggable");
  const grip = UI.h("span", "ui-table-grip");
  grip.setAttribute("aria-hidden", "true");
  grip.append(UI.icon(el._node.p.menu_icons.grip, 14));
  cell.prepend(grip);
  cell.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0 || ev.target.closest(".ui-table-resize")) return;
    const cells = [...t.head.querySelectorAll("[data-col]")];
    const boxes = cells.map((c) => c.getBoundingClientRect());
    const from = cells.indexOf(cell);
    const x0 = ev.clientX;
    let to = from;
    let moving = false;
    const move = (e) => {
      const dx = e.clientX - x0;
      if (!moving && Math.abs(dx) < DATA_DRAG_START) return;
      moving = true;
      cell.classList.add("dragging");
      t.head.classList.add("reordering");
      cell.style.transform = `translateX(${dx}px)`;
      const center = boxes[from].left + boxes[from].width / 2 + dx;
      const over = boxes.findIndex((r) => center >= r.left && center < r.right);
      to = over < 0 ? (center < boxes[0].left ? 0 : cells.length - 1) : over;
      cells.forEach((other, i) => {
        if (other === cell) return;
        const shift = from < to && i > from && i <= to ? -1 : to < from && i >= to && i < from ? 1 : 0;
        other.style.transform = shift ? `translateX(${shift * boxes[from].width}px)` : "";
      });
    };
    const stop = (e) => {
      document.removeEventListener("pointermove", move);
      document.removeEventListener("pointerup", stop);
      document.removeEventListener("pointercancel", stop);
      if (!moving) return;
      t.dragged = true; // o clique que vem depois de soltar não abre o menu nem ordena
      setTimeout(() => (t.dragged = false));
      const name = e.type === "pointerup" && to !== from ? el._node.p.columns[to]?.name : null;
      if (name != null) {
        // encaixa no lugar novo e espera o Python mandar as colunas na ordem nova (o cabeçalho é refeito)
        cell.style.transform = `translateX(${boxes[to].left - boxes[from].left + (to > from ? boxes[to].width - boxes[from].width : 0)}px)`;
        UI.emit(el._node.id, "reorder", [col.name, name]);
        return;
      }
      for (const other of cells) other.style.transform = "";
      cell.addEventListener("transitionend", () => t.head.classList.remove("reordering"), { once: true });
      cell.classList.remove("dragging");
    };
    document.addEventListener("pointermove", move);
    document.addEventListener("pointerup", stop);
    document.addEventListener("pointercancel", stop);
  });
  // capture: chega antes do botão do cabeçalho
  cell.addEventListener("click", (ev) => t.dragged && ev.stopPropagation(), true);
}

function dataResizeStart(el, index, ev) {
  const st = el._table.st;
  const cells = el._table.head.querySelectorAll("[data-col]");
  if (!st.widths) st.widths = [...cells].map((cell) => cell.getBoundingClientRect().width);
  const x0 = ev.clientX;
  const w0 = st.widths[index];
  const handle = ev.currentTarget;
  handle.setPointerCapture(ev.pointerId);
  const move = (e) => {
    st.widths[index] = Math.max(DATA_MIN_COL, w0 + e.clientX - x0);
    el.style.setProperty("--tcols", dataCols(el._node.p, st.widths));
  };
  const stop = () => {
    handle.removeEventListener("pointermove", move);
    handle.removeEventListener("pointerup", stop);
    handle.removeEventListener("pointercancel", stop);
  };
  handle.addEventListener("pointermove", move);
  handle.addEventListener("pointerup", stop);
  handle.addEventListener("pointercancel", stop);
}

function dataHeadCell(el, col, index, last) {
  const cell = UI.h("div", `ui-table-head-cell align-${col.align || "left"}`);
  cell.setAttribute("role", "columnheader");
  cell.dataset.col = String(index);
  if (el._node.p.filters != null) dataMenuHead(el, cell, col);
  else if (col.sortable) dataSortHead(el, cell, col);
  else cell.append(UI.h("span", "", col.label));
  if (el._node.p.reorder) dataHeadDrag(el, cell, col);
  if (!last) {
    const grip = UI.h("span", "ui-table-resize");
    grip.setAttribute("aria-hidden", "true");
    grip.addEventListener("pointerdown", (ev) => dataResizeStart(el, index, ev));
    cell.append(grip);
  }
  return cell;
}

function dataTableHead(el) {
  const t = el._table;
  const p = el._node.p;
  const columns = p.columns || [];
  t.head.replaceChildren();
  t.all = null;
  if (p.checked != null) {
    const cell = UI.h("div", "ui-table-head-cell ui-table-check");
    cell.setAttribute("role", "columnheader");
    t.all = dataCheckbox("Selecionar todas as linhas");
    t.all.addEventListener("change", () => UI.emit(el._node.id, "check_all", t.all.checked));
    cell.append(t.all);
    t.head.append(cell);
  }
  columns.forEach((col, i) => {
    t.head.append(dataHeadCell(el, col, i, i === columns.length - 1));
  });
  if (p.actions) {
    const cell = UI.h("div", "ui-table-head-cell");
    cell.setAttribute("role", "columnheader");
    cell.setAttribute("aria-label", "Ações");
    t.head.append(cell);
  }
  // o menu de coluna aberto continua preso ao botão novo do mesmo nome
  if (t.colmenu?._col != null) {
    t.colmenu._trigger = [...t.head.querySelectorAll("[data-menu-col]")].find(
      (btn) => btn.dataset.menuCol === t.colmenu._col,
    );
  }
  dataTableSyncAll(el);
}

// A caixa do cabeçalho: marcada se todas as linhas da tabela estão marcadas, mista se só algumas.
function dataTableSyncAll(el) {
  const box = el._table.all;
  if (!box) return;
  const p = el._node.p;
  const n = (p.checked || []).length;
  const count = Number(p.count) || 0;
  box.checked = count > 0 && n === count;
  box.indeterminate = n > 0 && n < count;
  if (box.indeterminate) box.setAttribute("aria-checked", "mixed");
  else box.removeAttribute("aria-checked");
}

function dataTableSync(el) {
  const t = el._table;
  const p = el._node.p;
  const count = Math.max(0, Number(p.count) || 0);
  const rowh = Number(p.row_height) || 40;
  t.st.count = count;
  t.spacer.style.height = `${count * rowh}px`;
  t.empty.hidden = count > 0;
  t.empty.textContent = p.empty || "";
  el.setAttribute("aria-rowcount", String(count + 1));
  if (t.st.selected != null && t.st.selected < count) {
    t.body.setAttribute("aria-activedescendant", `ui-tr-${el._node.id}-${t.st.selected}`);
  } else t.body.removeAttribute("aria-activedescendant");
}

// Linha escolhida (clique/Enter) e linha marcada (caixa) têm aparência própria; as duas valem aria-selected.
function dataRowFlags(el, row) {
  const st = el._table.st;
  const picked = st.selected === Number(row.dataset.index);
  const checked = st.checked.has(Number(row.dataset.row));
  row.classList.toggle("selected", picked);
  row.classList.toggle("checked", checked);
  row.setAttribute("aria-selected", String(picked || checked));
  const box = row.querySelector(".ui-table-check input");
  if (box) box.checked = checked;
}

function dataTableCell(col, value) {
  const cell = UI.h("div", `ui-table-cell align-${col.align || "left"}`);
  cell.setAttribute("role", "gridcell");
  if (value && typeof value === "object") cell.append(UI.h("span", `ui-badge ${value.tone || "default"}`, value.t));
  else cell.textContent = value ?? "";
  return cell;
}

function dataTableRow(el, index, cells) {
  const p = el._node.p;
  const rowh = Number(p.row_height) || 40;
  const data = cells && typeof cells === "object" ? cells : {};
  const row = UI.h("div", "ui-table-row");
  row.id = `ui-tr-${el._node.id}-${index}`;
  row.dataset.index = String(index);
  row.dataset.row = String(data._id ?? index);
  row.setAttribute("role", "row");
  row.setAttribute("aria-rowindex", String(index + 2));
  row.style.top = `${index * rowh}px`;
  row.style.height = `${rowh}px`;
  if (p.checked != null) {
    const cell = UI.h("div", "ui-table-cell ui-table-check");
    cell.setAttribute("role", "gridcell");
    cell.append(dataCheckbox(`Selecionar linha ${index + 1}`));
    row.append(cell);
  }
  for (const col of p.columns || []) row.append(dataTableCell(col, data[col.name]));
  if (p.actions) {
    const cell = UI.h("div", "ui-table-cell ui-table-actions");
    cell.setAttribute("role", "gridcell");
    const btn = UI.h("button", "ui-button ghost icon-only sm ui-table-actions-btn");
    btn.type = "button";
    btn.setAttribute("aria-label", `Ações da linha ${index + 1}`);
    btn.setAttribute("aria-haspopup", "menu");
    if (p.actions_icon) btn.append(UI.icon(p.actions_icon, 16));
    cell.append(btn);
    row.append(cell);
  }
  dataRowFlags(el, row);
  return row;
}

// Um menu só por tabela: o ⋯ de cada linha o abre e guarda a linha em `panel._row`.
function dataActionsMenu(el, items) {
  const panel = UI.h("div", "ui-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel._items = [];
  for (const item of items) {
    if (item.sep || item.label != null) continue;
    const btn = UI.h("button", `ui-menu-item${item.destructive ? " destructive" : ""}`);
    btn.type = "button";
    btn.setAttribute("role", "menuitem");
    btn.tabIndex = -1;
    btn.disabled = !!item.disabled;
    if (item.icon) btn.append(UI.icon(item.icon, 14));
    btn.append(UI.h("span", "ui-menu-text", item.text));
    btn.addEventListener("click", () => {
      panel.hidePopover();
      panel._trigger?.focus();
      UI.emit(el._node.id, "action", [panel._row, item.i]);
    });
    panel.append(btn);
    panel._items.push(btn);
  }
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
  panel.addEventListener("toggle", (ev) => {
    const open = ev.newState === "open";
    panel._trigger?.setAttribute("aria-expanded", String(open));
    if (!open) return;
    positionPanel(panel, panel._trigger);
    focusFirstItem(panel);
  });
  return panel;
}

function dataTableReset(el) {
  const t = el._table;
  t.st.gen += 1;
  t.st.fetching = false;
  for (const row of t.st.rows.values()) row.remove();
  t.st.rows.clear();
  t.layer.replaceChildren();
  UI.replay(t.layer);
}

// O cabeçalho só reserva o espaço da barra de rolagem quando o corpo tem uma.
function dataTableGutter(t) {
  t.head.style.paddingRight = `${t.body.offsetWidth - t.body.clientWidth}px`;
}

function dataTableFill(el) {
  if (!el._node || !el.isConnected) return;
  const t = el._table;
  dataTableGutter(t);
  const st = t.st;
  const p = el._node.p;
  const rowh = Number(p.row_height) || 40;
  const count = Math.max(0, Number(p.count) || 0);
  t.spacer.style.height = `${count * rowh}px`;
  const viewTop = t.body.scrollTop;
  const viewH = t.body.clientHeight || 480;
  const first = Math.max(0, Math.floor(viewTop / rowh) - DATA_OVERSCAN);
  const last = Math.min(count, Math.ceil((viewTop + viewH) / rowh) + DATA_OVERSCAN);
  for (const [i, row] of st.rows) {
    if (i < first || i >= last) {
      row.remove();
      st.rows.delete(i);
    }
  }
  const missing = [];
  for (let i = first; i < last; i++) if (!st.rows.has(i)) missing.push(i);
  if (!missing.length || st.fetching) return;
  st.fetching = true;
  const gen = st.gen;
  const start = missing[0];
  const end = missing[missing.length - 1] + 1;
  Promise.resolve(UI.transport.rows(el._node.id, start, end))
    .then((data) => {
      if (gen !== st.gen || !el.isConnected) return;
      st.fetching = false;
      if (data && Number.isInteger(data.count) && data.count !== Number(el._node.p.count)) {
        // o servidor corrigiu a contagem: espera o próximo patch ou pede de novo com o total certo
        st.count = data.count;
      }
      if (data && Array.isArray(data.rows)) {
        data.rows.forEach((cells, k) => {
          const index = start + k;
          if (index >= count || st.rows.has(index)) return;
          const row = dataTableRow(el, index, cells);
          t.layer.append(row);
          st.rows.set(index, row);
        });
      }
      dataTableFill(el);
    })
    .catch(() => {
      st.fetching = false;
    });
}

function dataTableSelect(el, index, emitPick, scroll) {
  const t = el._table;
  const st = t.st;
  const count = Math.max(0, Number(el._node.p.count) || 0);
  if (!Number.isInteger(index) || index < 0 || index >= count) return;
  st.selected = index;
  for (const row of st.rows.values()) dataRowFlags(el, row);
  if (scroll) {
    const rowh = Number(el._node.p.row_height) || 40;
    const top = index * rowh;
    const bottom = top + rowh;
    if (top < t.body.scrollTop) t.body.scrollTop = top;
    else if (bottom > t.body.scrollTop + t.body.clientHeight) t.body.scrollTop = bottom - t.body.clientHeight;
  }
  if (emitPick) {
    // espera o patch de seleção? não: o índice é válido agora; a seleção visual já foi feita
    dataTableSync(el);
    UI.emit(el._node.id, "pick", index);
  } else dataTableFill(el);
}

function dataTableKey(el, ev) {
  const t = el._table;
  const st = t.st;
  if (ev.target !== t.body) return; // teclas dos botões e caixas dentro das linhas são deles
  const count = Math.max(0, Number(el._node.p.count) || 0);
  if (!count) return;
  const page = Math.max(1, Math.floor((t.body.clientHeight || 400) / (Number(el._node.p.row_height) || 40)));
  const cur = st.selected == null ? null : st.selected;
  let next = null;
  if (ev.key === "ArrowDown") next = cur == null ? 0 : Math.min(count - 1, cur + 1);
  else if (ev.key === "ArrowUp") next = cur == null ? count - 1 : Math.max(0, cur - 1);
  else if (ev.key === "Home") next = 0;
  else if (ev.key === "End") next = count - 1;
  else if (ev.key === "PageDown") next = Math.min(count - 1, (cur ?? 0) + page);
  else if (ev.key === "PageUp") next = Math.max(0, (cur ?? 0) - page);
  else if (ev.key === "Enter") {
    if (cur == null) return;
    ev.preventDefault();
    UI.emit(el._node.id, "pick", cur);
    return;
  } else if (ev.key === " " && cur != null && el._node.p.checked != null) {
    const id = Number(st.rows.get(cur)?.dataset.row);
    ev.preventDefault();
    if (Number.isInteger(id)) UI.emit(el._node.id, "check", [id, !st.checked.has(id)]);
    return;
  } else return;
  ev.preventDefault();
  dataTableSelect(el, next, false, true);
}

function dataTableListen(el) {
  const t = el._table;
  t.body.addEventListener("scroll", () => {
    t.head.scrollLeft = t.body.scrollLeft;
    if (el._raf) return;
    el._raf = requestAnimationFrame(() => {
      el._raf = null;
      dataTableFill(el);
    });
  });
  new ResizeObserver(() => dataTableGutter(t)).observe(t.body);
  t.body.addEventListener("keydown", (ev) => dataTableKey(el, ev));
  t.layer.addEventListener("change", (ev) => {
    const row = ev.target.closest(".ui-table-row");
    if (!row || !ev.target.closest(".ui-table-check")) return;
    UI.emit(el._node.id, "check", [Number(row.dataset.row), ev.target.checked]);
  });
  t.layer.addEventListener("click", (ev) => {
    const row = ev.target.closest(".ui-table-row");
    if (!row || row.parentElement !== t.layer) return;
    const more = ev.target.closest(".ui-table-actions-btn");
    if (more && t.menu) {
      t.menu._trigger = more;
      t.menu._row = Number(row.dataset.index);
      t.menu.showPopover();
    } else if (!ev.target.closest(".ui-table-check")) {
      t.body.focus({ preventScroll: true });
      dataTableSelect(el, Number(row.dataset.index), true, false);
    }
  });
}

UI.kind("table", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", `ui-table${p.fit ? " fit" : ""}`);
    el.setAttribute("role", "grid");
    if (p.label) el.setAttribute("aria-label", p.label);
    if (p.checked != null) el.setAttribute("aria-multiselectable", "true");
    el.setAttribute("aria-colcount", String((p.columns || []).length + (p.checked != null) + !!p.actions));
    el.style.setProperty("--tcols", dataCols(p, null));
    el.style.setProperty("--rowh", `${p.row_height || 40}px`);
    const head = UI.h("div", "ui-table-head");
    head.setAttribute("role", "row");
    head.setAttribute("aria-rowindex", "1");
    const body = UI.h("div", "ui-table-body");
    body.setAttribute("role", "rowgroup");
    body.tabIndex = 0;
    const spacer = UI.h("div", "ui-table-spacer");
    const layer = UI.h("div", "ui-table-layer");
    body.append(spacer, layer);
    const empty = UI.h("div", "ui-table-empty", p.empty || "");
    el.append(head, body, empty);
    el._table = {
      head,
      body,
      spacer,
      layer,
      empty,
      all: null,
      menu: p.actions ? dataActionsMenu(el, p.actions) : null,
      colmenu: p.filters != null ? dataColMenu() : null,
      dragged: false,
      st: {
        rows: new Map(),
        version: p.version,
        fetching: false,
        gen: 0,
        count: p.count ?? 0,
        selected: p.selected ?? null,
        sort: p.sort || null,
        filters: p.filters || {},
        picks: p.picks || {},
        checked: new Set(p.checked || []),
        widths: null,
      },
    };
    if (el._table.menu) el.append(el._table.menu);
    if (el._table.colmenu) el.append(el._table.colmenu);
    dataTableListen(el);
    el._fill = () => dataTableFill(el);
    return el;
  },
  mounted(el) {
    dataTableHead(el);
    dataTableSync(el);
    // a montagem ainda não ligou o elemento ao documento: mede e pede a fatia no próximo microtask
    queueMicrotask(() => dataTableFill(el));
  },
  update(el, prop, value, _node) {
    const t = el._table;
    if (prop === "version" || prop === "count") {
      if (prop === "version") t.st.version = value;
      dataTableReset(el);
      dataTableSync(el);
      dataTableSyncAll(el);
      dataTableFill(el);
    } else if (prop === "row_height") {
      el.style.setProperty("--rowh", `${value || 40}px`);
      dataTableReset(el);
      dataTableSync(el);
      dataTableFill(el);
    } else if (prop === "selected") {
      t.st.selected = value ?? null;
      for (const row of t.st.rows.values()) dataRowFlags(el, row);
      dataTableSync(el);
    } else if (prop === "checked" && value != null && t.all) {
      t.st.checked = new Set(value);
      for (const row of t.st.rows.values()) dataRowFlags(el, row);
      dataTableSyncAll(el);
    } else if (prop === "sort") {
      t.st.sort = value || null;
      dataTableHead(el);
    } else if ((prop === "filters" || prop === "picks") && t.colmenu) {
      t.st[prop] = value || {};
      dataTableHead(el);
    } else if (prop === "empty") {
      t.empty.textContent = value || "";
    } else return false;
    return true;
  },
});

// ---- src/kinds/datalist.js
// Dados: lista, paginação, log e árvore.

// ---------------------------------------------------------------- lista, paginação e log

const TYPEAHEAD_MS = 700; // pausa que zera o que foi digitado

// Procura o item habilitado que começa com o que foi digitado; a mesma letra repetida anda de item em item.
function listTypeahead(el, all, key, at) {
  const st = el._list;
  clearTimeout(st.typedTimer);
  st.typed = (st.typed || "") + key.toLowerCase();
  st.typedTimer = setTimeout(() => {
    st.typed = "";
  }, TYPEAHEAD_MS);
  const word = [...st.typed].every((c) => c === st.typed[0]) ? st.typed[0] : st.typed;
  const from = word.length === 1 ? at + 1 : Math.max(at, 0);
  for (let i = 0; i < all.length; i++) {
    const pos = (from + i) % all.length;
    if (all[pos].textContent.trim().toLowerCase().startsWith(word)) return pos;
  }
  return -1;
}

UI.kind("list", {
  create(node) {
    const el = UI.h("div", "ui-list");
    el.setAttribute("role", "listbox");
    el.tabIndex = 0;
    if (node.p.label) el.setAttribute("aria-label", node.p.label);
    el._list = { selected: node.p.selected ?? null };
    const items = () => [...el.querySelectorAll(":scope > .ui-list-item")];
    const sync = () => {
      const sel = el._list.selected;
      let current = null;
      for (const item of items()) {
        const on = sel != null && Number(item.dataset.index) === sel;
        item.classList.toggle("selected", on);
        item.setAttribute("aria-selected", String(on));
        if (on) current = item;
      }
      if (current) el.setAttribute("aria-activedescendant", current.id);
      else el.removeAttribute("aria-activedescendant");
    };
    const pick = (index, emit) => {
      el._list.selected = index;
      sync();
      const cur = items().find((item) => Number(item.dataset.index) === index);
      cur?.scrollIntoView({ block: "nearest" });
      if (emit) UI.emit(el._node.id, "pick", index);
    };
    el._list.sync = sync;
    el.addEventListener("click", (ev) => {
      const item = ev.target.closest(".ui-list-item");
      if (!item || item.parentElement !== el || item.classList.contains("disabled")) return;
      pick(Number(item.dataset.index), true);
    });
    el.addEventListener("keydown", (ev) => {
      const all = items().filter((item) => !item.classList.contains("disabled"));
      if (!all.length) return;
      const indices = all.map((item) => Number(item.dataset.index));
      const at = indices.indexOf(el._list.selected);
      const last = indices.length - 1;
      const page = Math.max(1, Math.floor(el.clientHeight / (all[0].offsetHeight || 1)) - 1);
      const move = (from, delta) => pick(indices[Math.max(0, Math.min(last, from + delta))], false);
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        const delta = ev.key === "ArrowDown" ? 1 : -1;
        move(at < 0 ? (delta > 0 ? -1 : last + 1) : at, delta);
      } else if (ev.key === "PageDown" || ev.key === "PageUp") {
        ev.preventDefault();
        const delta = ev.key === "PageDown" ? page : -page;
        move(at < 0 ? (delta > 0 ? -1 : last + 1) : at, delta);
      } else if (ev.key === "Home" || ev.key === "End") {
        ev.preventDefault();
        pick(indices[ev.key === "Home" ? 0 : last], false);
      } else if ((ev.key === "Enter" || ev.key === " ") && !el._list.typed && at >= 0) {
        ev.preventDefault();
        UI.emit(el._node.id, "pick", el._list.selected);
      } else if (ev.key.length === 1 && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
        ev.preventDefault();
        const found = listTypeahead(el, all, ev.key, at);
        if (found >= 0) pick(indices[found], false);
      }
    });
    return el;
  },
  mounted(el) {
    el._list.sync();
  },
  update(el, prop, value) {
    if (prop !== "selected") return false;
    el._list.selected = value ?? null;
    el._list.sync();
    return true;
  },
});

UI.kind("listitem", {
  create(node) {
    const el = UI.h("div", "ui-list-item");
    el.id = `ui-li-${node.id}`;
    el.dataset.index = String(node.p.index ?? 0);
    el.setAttribute("role", "option");
    el.setAttribute("aria-selected", "false");
    if (node.p.disabled) {
      el.classList.add("disabled");
      el.setAttribute("aria-disabled", "true");
    }
    return el;
  },
});

// ícone ellipsis do Lucide: um "…" de fonte cai na linha de base e não centraliza
const PAGE_DOTS = '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>';

function dataPageList(page, pages) {
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1);
  const out = [1];
  const start = Math.max(2, page - 1);
  const end = Math.min(pages - 1, page + 1);
  if (start > 2) out.push("…");
  for (let p = start; p <= end; p++) out.push(p);
  if (end < pages - 1) out.push("…");
  out.push(pages);
  return out;
}

function dataPaginationRender(el) {
  const p = el._node.p;
  const page = Number(p.page) || 1;
  const pages = Math.max(1, Number(p.pages) || 1);
  el.replaceChildren();
  const add = (text, target, aria, disabled, current) => {
    const cls = `ui-pagination-item${current ? " active" : ""}${aria ? " nav" : ""}`;
    const btn = aria ? UI.glyph("button", cls, text) : UI.h("button", cls, text);
    btn.type = "button";
    if (aria) btn.setAttribute("aria-label", aria);
    if (current) btn.setAttribute("aria-current", "page");
    btn.disabled = !!disabled;
    btn.dataset.page = String(target);
    el.append(btn);
  };
  add("left", page - 1, "Página anterior", page <= 1, false);
  for (const item of dataPageList(page, pages)) {
    if (item === "…") {
      const dots = UI.h("span", "ui-page-dots");
      dots.setAttribute("aria-hidden", "true");
      dots.append(UI.icon(PAGE_DOTS, 16));
      el.append(dots);
    } else add(String(item), item, null, false, item === page);
  }
  add("right", page + 1, "Próxima página", page >= pages, false);
}

UI.kind("pagination", {
  leaf: true,
  create(_node) {
    const el = UI.h("nav", "ui-pagination");
    el.setAttribute("aria-label", "Paginação");
    el.addEventListener("click", (ev) => {
      const btn = ev.target.closest("button[data-page]");
      if (!btn || btn.disabled) return;
      const page = Number(btn.dataset.page);
      if (page === el._node.p.page) return;
      UI.emit(el._node.id, "change", page);
    });
    return el;
  },
  mounted(el) {
    dataPaginationRender(el);
  },
  update(el, prop) {
    if (prop !== "page" && prop !== "pages") return false;
    dataPaginationRender(el);
    return true;
  },
});

const LOG_END_SLACK_PX = 24;

UI.kind("log", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-log");
    el.setAttribute("role", "log");
    el.setAttribute("aria-live", "polite");
    el.tabIndex = 0;
    el._paint = (lines) => {
      // só segue se já estava no fim (ou é a primeira pintura); quem subiu para ler não é puxado
      const atEnd = el._painted !== true || el.scrollHeight - el.scrollTop - el.clientHeight < LOG_END_SLACK_PX;
      el._painted = true;
      el.replaceChildren();
      for (const line of lines || []) el.append(UI.h("div", "ui-log-line", line));
      if (node.p.follow !== false && atEnd) {
        queueMicrotask(() => {
          el.scrollTop = el.scrollHeight;
        });
      }
    };
    el._paint(node.p.lines || []);
    UI.watchScroll(el, node.id);
    return el;
  },
  update(el, prop, value, node) {
    if (prop === "lines") el._paint(value || []);
    else if (prop === "follow") {
      if (node.p.follow !== false) {
        queueMicrotask(() => {
          el.scrollTop = el.scrollHeight;
        });
      }
    } else return false;
    return true;
  },
});

// ---------------------------------------------------------------- árvore (ARIA tree)

function dataTreeIndex(nodes) {
  const map = new Map();
  const walk = (items, parent, level) => {
    for (const item of items || []) {
      const key = String(item.id);
      map.set(key, { item, parent, level });
      walk(item.children, key, level + 1);
    }
  };
  walk(nodes, null, 1);
  return map;
}

function dataTreeVisible(st) {
  const out = [];
  const roots = [];
  for (const [key, entry] of st.index) if (entry.parent == null) roots.push(key);
  const walk = (key) => {
    const entry = st.index.get(key);
    out.push(key);
    const kids = entry.item.children || [];
    if (kids.length && st.expanded.has(key)) for (const kid of kids) walk(String(kid.id));
  };
  for (const key of roots) walk(key);
  return out;
}

function dataTreeRow(_el, st, key, entry) {
  const item = entry.item;
  const hasKids = (item.children || []).length > 0;
  const open = st.expanded.has(key);
  const row = UI.h("div", "ui-tree-item");
  row.dataset.key = key;
  row.setAttribute("role", "treeitem");
  row.setAttribute("aria-level", String(entry.level));
  row.setAttribute("aria-selected", String(st.selected === key));
  row.classList.toggle("selected", st.selected === key);
  row.tabIndex = key === st.active ? 0 : -1;
  row.style.setProperty("--level", String(entry.level - 1));
  if (hasKids) row.setAttribute("aria-expanded", String(open));
  const caret = hasKids
    ? UI.glyph("span", "ui-tree-caret", open ? "down" : "right", 14)
    : UI.h("span", "ui-tree-caret");
  caret.setAttribute("aria-hidden", "true");
  row.append(caret, UI.h("span", "ui-tree-label", item.label || ""));
  return row;
}

function dataTreeRender(el, st) {
  const hadFocus = el.contains(document.activeElement);
  const visible = dataTreeVisible(st);
  if (st.active == null || !visible.includes(st.active)) st.active = visible[0] || null;
  el.replaceChildren();
  for (const key of visible) el.append(dataTreeRow(el, st, key, st.index.get(key)));
  if (hadFocus && st.active) {
    const cur = [...el.children].find((row) => row.dataset.key === st.active);
    cur?.focus();
  }
}

function dataTreeMove(el, st, key) {
  if (!key) return;
  st.active = key;
  for (const row of el.children) row.tabIndex = row.dataset.key === key ? 0 : -1;
  const cur = [...el.children].find((row) => row.dataset.key === key);
  cur?.focus();
}

function dataTreeSelect(el, st, key) {
  st.selected = key;
  st.active = key;
  for (const row of el.children) {
    const on = row.dataset.key === key;
    row.classList.toggle("selected", on);
    row.setAttribute("aria-selected", String(on));
    row.tabIndex = on ? 0 : -1;
  }
  UI.emit(el._node.id, "pick", key);
}

function dataTreeToggle(el, st, key, open) {
  if (open) st.expanded.add(key);
  else st.expanded.delete(key);
  st.active = key;
  dataTreeRender(el, st);
  const cur = [...el.children].find((row) => row.dataset.key === key);
  cur?.focus();
  UI.emit(el._node.id, "toggle", [key, open]);
}

UI.kind("tree", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-tree");
    el.setAttribute("role", "tree");
    el.tabIndex = -1;
    if (p.label) el.setAttribute("aria-label", p.label);
    const st = {
      index: dataTreeIndex(p.nodes || []),
      expanded: new Set((p.expanded || []).map(String)),
      selected: p.selected != null ? String(p.selected) : null,
      active: p.selected != null ? String(p.selected) : null,
    };
    el._tree = st;
    el.addEventListener("click", (ev) => {
      const row = ev.target.closest(".ui-tree-item");
      if (!row || row.parentElement !== el) return;
      const key = row.dataset.key;
      const entry = st.index.get(key);
      if (!entry) return;
      const hasKids = (entry.item.children || []).length > 0;
      if (ev.target.closest(".ui-tree-caret") && hasKids) dataTreeToggle(el, st, key, !st.expanded.has(key));
      else dataTreeSelect(el, st, key);
      const cur = [...el.children].find((item) => item.dataset.key === key);
      cur?.focus();
    });
    el.addEventListener("keydown", (ev) => {
      const row = ev.target.closest(".ui-tree-item");
      if (!row) return;
      const key = row.dataset.key;
      const entry = st.index.get(key);
      if (!entry) return;
      const visible = dataTreeVisible(st);
      const at = visible.indexOf(key);
      const hasKids = (entry.item.children || []).length > 0;
      const open = st.expanded.has(key);
      let handled = true;
      if (ev.key === "ArrowDown") dataTreeMove(el, st, visible[Math.min(visible.length - 1, at + 1)]);
      else if (ev.key === "ArrowUp") dataTreeMove(el, st, visible[Math.max(0, at - 1)]);
      else if (ev.key === "Home") dataTreeMove(el, st, visible[0]);
      else if (ev.key === "End") dataTreeMove(el, st, visible[visible.length - 1]);
      else if (ev.key === "ArrowRight") {
        if (hasKids && !open) dataTreeToggle(el, st, key, true);
        else if (hasKids && open) dataTreeMove(el, st, visible[at + 1]);
        else handled = false;
      } else if (ev.key === "ArrowLeft") {
        if (hasKids && open) dataTreeToggle(el, st, key, false);
        else if (entry.parent) dataTreeMove(el, st, entry.parent);
        else handled = false;
      } else if (ev.key === "Enter" || ev.key === " ") dataTreeSelect(el, st, key);
      else handled = false;
      if (handled) ev.preventDefault();
    });
    dataTreeRender(el, st);
    return el;
  },
  update(el, prop, value) {
    const st = el._tree;
    if (prop === "expanded") {
      st.expanded = new Set((value || []).map(String));
      dataTreeRender(el, st);
    } else if (prop === "selected") {
      st.selected = value != null ? String(value) : null;
      if (st.selected) st.active = st.selected;
      for (const row of el.children) {
        const on = row.dataset.key === st.selected;
        row.classList.toggle("selected", on);
        row.setAttribute("aria-selected", String(on));
        row.tabIndex = row.dataset.key === st.active ? 0 : -1;
      }
    } else return false;
    return true;
  },
});

// ---- src/kinds/diff.js
// Diff: o Python calcula as linhas (ctx, del, add, fold) com o código já escapado e destacado; aqui só se desenha.

const DIFF_SIGN = { add: "+", del: "−", ctx: "" };

function diffNum(n, cls) {
  return UI.h("td", `ui-diff-num ${cls}`, n == null ? "" : String(n));
}

function diffCode(row, cls) {
  const td = UI.h("td", `ui-diff-code ${cls}`);
  td.innerHTML = row.h; // escapado (e só <span>/<mark> da lib) no Python, como o Code
  return td;
}

/** Uma linha do modo unificado: número antigo, número novo, sinal e código. */
function unifiedRow(row) {
  const tr = UI.h("tr", `ui-diff-row ${row.k}`);
  const code = diffCode(row, row.k);
  code.dataset.sign = DIFF_SIGN[row.k];
  tr.append(diffNum(row.a, row.k), diffNum(row.b, row.k), code);
  return tr;
}

/** Lado a lado: cada bloco de remoções é pareado, linha a linha, com as adições que vêm logo depois. */
function splitRows(rows) {
  const out = [];
  for (let i = 0; i < rows.length; ) {
    const row = rows[i];
    if (row.k === "ctx") {
      out.push([row, row]);
      i++;
      continue;
    }
    const dels = [];
    const adds = [];
    for (; rows[i]?.k === "del"; i++) dels.push(rows[i]);
    for (; rows[i]?.k === "add"; i++) adds.push(rows[i]);
    for (let n = 0; n < Math.max(dels.length, adds.length); n++) out.push([dels[n], adds[n]]);
  }
  return out;
}

function splitCell(row, side) {
  const kind = row ? (row.k === "ctx" ? "ctx" : row.k) : "empty";
  const cells = [diffNum(row && (side === 0 ? row.a : row.b), kind), diffCode(row ?? { h: "" }, kind)];
  if (row) cells[1].dataset.sign = DIFF_SIGN[row.k];
  return cells;
}

function splitRow([left, right]) {
  const tr = UI.h("tr", "ui-diff-row");
  tr.append(...splitCell(left, 0), ...splitCell(right, 1));
  return tr;
}

/** Linhas <tr> de uma sequência (sem dobras): unificado ou lado a lado. */
function diffLines(rows, split) {
  return split ? splitRows(rows).map(splitRow) : rows.map(unifiedRow);
}

/** A dobra "N linhas iguais": ao clicar vira as próprias linhas. */
function foldRow(row, split) {
  const tr = UI.h("tr", "ui-diff-fold");
  const td = UI.h("td");
  td.colSpan = split ? 4 : 3;
  const btn = UI.h("button", "ui-diff-fold-btn");
  btn.type = "button";
  btn.append(
    UI.icon(UI.ICONS.updown, 14),
    UI.h("span", "", `${row.n} ${row.n === 1 ? "linha igual" : "linhas iguais"}`),
  );
  btn.setAttribute("aria-expanded", "false");
  btn.addEventListener("click", () => {
    const lines = diffLines(row.rows, split);
    tr.replaceWith(...lines);
    lines[0]?.setAttribute("tabindex", "-1");
    lines[0]?.focus(); // o botão some: o foco vai para a primeira linha revelada
  });
  td.append(btn);
  tr.append(td);
  return tr;
}

function diffHeader(p) {
  const head = UI.h("div", "ui-diff-head");
  head.append(UI.h("span", "ui-diff-name", p.filename ?? ""));
  if (p.note) head.append(UI.h("span", "ui-diff-note", p.note)); // linhas iguais, mas o fim de linha mudou
  head.append(UI.h("span", "ui-diff-add", `+${p.added}`), UI.h("span", "ui-diff-del", `−${p.removed}`));
  const btn = UI.glyph("button", "ui-diff-copy", "copy", 14);
  btn.type = "button";
  btn.setAttribute("aria-label", "Copiar o texto novo");
  btn.addEventListener("click", () => {
    navigator.clipboard?.writeText(p.copy);
    btn.replaceChildren(UI.icon(UI.ICONS.check, 14));
    setTimeout(() => btn.replaceChildren(UI.icon(UI.ICONS.copy, 14)), 1500);
  });
  head.append(btn);
  return head;
}

UI.kind("diff", {
  leaf: true,
  create(node) {
    const p = node.p;
    const split = p.mode === "split";
    const el = UI.h("div", "ui-diff");
    if (p.wrap) el.classList.add("wrap");
    if (split) el.classList.add("split");
    const table = UI.h("table", "ui-diff-table");
    const body = UI.h("tbody");
    let run = []; // linhas seguidas entre dobras: o par remoção/adição do lado a lado precisa vê-las juntas
    for (const row of [...p.rows, null]) {
      if (row && row.k !== "fold") {
        run.push(row);
        continue;
      }
      body.append(...diffLines(run, split));
      run = [];
      if (row) body.append(foldRow(row, split));
    }
    table.append(body);
    const scroll = UI.h("div", "ui-diff-scroll");
    scroll.append(table);
    el.append(diffHeader(p), scroll);
    return el;
  },
  update: () => false,
});

// ---- src/kinds/disclosure.js
// Layout: tabs, collapsible, accordion e separator.

// ---------------------------------------------------------------- Tabs

function renderTabButtons(el, node) {
  const p = node.p;
  const tabs = p.tabs || [];
  el._tablist.replaceChildren();
  el._tablist.setAttribute("aria-label", p.label || "Abas");
  tabs.forEach(([id, label, opts], index) => {
    const btn = UI.h("button", "ui-tab");
    if (opts?.icon) btn.append(UI.icon(opts.icon, 16));
    btn.append(label);
    btn.disabled = !!opts?.disabled;
    btn.type = "button";
    btn.id = `ui-tab-${node.id}-${index}`;
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-controls", `ui-tabpanel-${node.id}`);
    btn.addEventListener("click", () => {
      if (btn.getAttribute("aria-selected") !== "true") UI.emit(el._node.id, "change", id);
    });
    el._tablist.append(btn);
  });
  el._tabIds = tabs.map(([id]) => id);
  syncTabs(el, node);
}

function syncTabs(el, node) {
  const value = String(node.p.value ?? "");
  if (el._value !== undefined && el._value !== value) UI.replay(el._panel); // troca de aba: o conteúdo entra em fade
  el._value = value;
  const buttons = [...el._tablist.querySelectorAll('[role="tab"]')];
  let active = null;
  buttons.forEach((btn, index) => {
    const selected = String((el._tabIds || [])[index] ?? "") === value;
    btn.setAttribute("aria-selected", String(selected));
    btn.tabIndex = selected ? 0 : -1;
    if (selected) active = btn;
  });
  const first = buttons.find((b) => !b.disabled);
  if (!active && first) {
    first.tabIndex = 0;
    active = first;
  }
  if (active) el._panel.setAttribute("aria-labelledby", active.id);
  else el._panel.removeAttribute("aria-labelledby");
}

// A aba habilitada mais próxima de `from` na direção `step` (dá a volta); -1 se não houver.
function nextEnabledTab(buttons, from, step) {
  for (let i = 1; i <= buttons.length; i++) {
    const at = (from + step * i + buttons.length * i) % buttons.length;
    if (!buttons[at].disabled) return at;
  }
  return -1;
}

function tabsKeys(el, ev) {
  const vertical = el._node.p.orientation === "vertical";
  const [back, forward] = vertical ? ["ArrowUp", "ArrowDown"] : ["ArrowLeft", "ArrowRight"];
  if (![back, forward, "Home", "End"].includes(ev.key)) return;
  const buttons = [...el._tablist.querySelectorAll('[role="tab"]')];
  if (!buttons.length) return;
  const current = Math.max(
    buttons.indexOf(document.activeElement),
    buttons.findIndex((b) => b.tabIndex === 0),
  );
  let next = current;
  if (ev.key === forward) next = nextEnabledTab(buttons, current, 1);
  else if (ev.key === back) next = nextEnabledTab(buttons, current, -1);
  else if (ev.key === "Home") next = nextEnabledTab(buttons, -1, 1);
  else if (ev.key === "End") next = nextEnabledTab(buttons, buttons.length, -1);
  ev.preventDefault();
  if (next < 0) return;
  buttons[next].focus();
  if (buttons[next].getAttribute("aria-selected") !== "true") UI.emit(el._node.id, "change", el._tabIds[next]);
}

function tabsLook(el, p) {
  el.classList.toggle("vertical", p.orientation === "vertical");
  el.classList.toggle("line", p.variant === "line");
  el._tablist.setAttribute("aria-orientation", p.orientation === "vertical" ? "vertical" : "horizontal");
}

UI.kind("tabs", {
  create(node) {
    const el = UI.h("div", "ui-tabs");
    const list = UI.h("div", "ui-tablist");
    list.setAttribute("role", "tablist");
    const panel = UI.h("div", "ui-tabpanel");
    panel.id = `ui-tabpanel-${node.id}`;
    panel.setAttribute("role", "tabpanel");
    panel.tabIndex = 0;
    el.append(list, panel);
    el._tablist = list;
    el._panel = panel;
    el._slot = panel;
    list.addEventListener("keydown", (ev) => tabsKeys(el, ev));
    tabsLook(el, node.p);
    renderTabButtons(el, node);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "value") {
      syncTabs(el, node);
      return true;
    }
    if (prop === "orientation" || prop === "variant") {
      tabsLook(el, node.p);
      return true;
    }
    if (prop === "tabs" || prop === "label") {
      const hadFocus = el._tablist.contains(document.activeElement);
      renderTabButtons(el, node);
      if (hadFocus) el._tablist.querySelector('[aria-selected="true"]')?.focus();
      return true;
    }
    return false;
  },
});

// ---------------------------------------------------------------- Collapsible / Accordion

UI.kind("collapsible", {
  create(node) {
    const p = node.p;
    const el = UI.h("details", "ui-collapsible");
    const summary = UI.h("summary", "ui-collapsible-summary");
    summary.append(UI.h("span", "ui-collapsible-chevron"), UI.h("span", "ui-collapsible-title", p.title || ""));
    const body = UI.h("div", "ui-collapsible-body");
    el.append(summary, body);
    el._slot = body;
    el.open = !!p.open;
    el.addEventListener("toggle", () => {
      if (el._syncing) {
        el._syncing = false;
        return;
      }
      UI.emit(el._node.id, "change", el.open);
    });
    return el;
  },
  update(el, prop, value) {
    if (prop === "open") {
      if (el.open !== !!value) {
        el._syncing = true;
        el.open = !!value;
      }
      return true;
    }
    if (prop === "title") {
      el.querySelector(".ui-collapsible-title").textContent = value ?? "";
      return true;
    }
    return false;
  },
});

UI.kind("accordion", {
  create() {
    const el = UI.h("div", "ui-accordion");
    // `single`: ao abrir uma seção, fecha as outras (toggle não borbulha: captura)
    el.addEventListener(
      "toggle",
      (ev) => {
        if (!el._node?.p.single || !ev.target.open || ev.target.parentElement !== el) return;
        for (const d of el.querySelectorAll(":scope > details[open]")) if (d !== ev.target) d.open = false;
      },
      true,
    );
    return el;
  },
  update: (_el, prop) => prop === "single",
});

// ---------------------------------------------------------------- Separator

UI.kind("separator", {
  leaf: true,
  create(node) {
    if (node.p.orientation === "vertical") {
      const hr = UI.h("hr", "ui-separator vertical");
      hr.setAttribute("aria-orientation", "vertical");
      return hr;
    }
    if (node.p.label) {
      const el = UI.h("div", "ui-separator with-label");
      el.setAttribute("role", "separator");
      el.append(UI.h("span", "ui-separator-label", node.p.label));
      return el;
    }
    return UI.h("hr", "ui-separator");
  },
  update(el, prop, value) {
    if (prop !== "label") return false;
    const labeled = el.classList.contains("with-label");
    if (!!value !== labeled) return false; // troca <hr> por <div> (ou vice-versa)
    const span = el.querySelector(".ui-separator-label");
    if (span) span.textContent = value ?? "";
    return true;
  },
});

// ---- src/kinds/embeds.js
// Componentes que usam lib JS de terceiros (mermaid, leaflet), carregada dos pacotes extras só quando aparecem na tela.
// O texto do usuário entra só por textContent; o único innerHTML é o SVG que o mermaid gera em modo "strict".

// ---------------------------------------------------------------- mermaid

const diagrams = new Set(); // elementos já desenhados: o tema muda e eles refazem
let mermaidQueue = Promise.resolve(); // o mermaid.render não é reentrante: um por vez
let mermaidSeq = 0;

/** Desenha `code` dentro de `el`; erro de sintaxe vira uma linha discreta no lugar do diagrama. */
// O mermaid não entende oklch: pinta 1 pixel com a variável do tema e lê a cor de volta em hex.
const pixel = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
function themeHex(name) {
  pixel.clearRect(0, 0, 1, 1);
  pixel.fillStyle = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  pixel.fillRect(0, 0, 1, 1);
  const [r, g, b] = pixel.getImageData(0, 0, 1, 1).data;
  return `#${[r, g, b].map((c) => c.toString(16).padStart(2, "0")).join("")}`;
}
function mermaidTheme(dark) {
  return {
    darkMode: dark,
    background: themeHex("--background"),
    primaryColor: themeHex("--muted"),
    primaryTextColor: themeHex("--foreground"),
    primaryBorderColor: themeHex("--border"),
    nodeBorder: themeHex("--border"),
    secondaryColor: themeHex("--accent"),
    tertiaryColor: themeHex("--card"),
    lineColor: themeHex("--muted-foreground"),
    textColor: themeHex("--foreground"),
    fontFamily: getComputedStyle(document.body).fontFamily,
  };
}

UI.mermaid = (el, code) => {
  const run = (el._run = (el._run || 0) + 1); // um código novo invalida o desenho que ainda está na fila
  el._code = code;
  diagrams.add(el);
  mermaidQueue = mermaidQueue.then(async () => {
    const id = `ui-mermaid-${++mermaidSeq}`;
    try {
      await UI.load("mermaid");
      const dark = document.documentElement.classList.contains("dark");
      mermaid.initialize({
        startOnLoad: false,
        securityLevel: "strict",
        theme: "base",
        themeVariables: mermaidTheme(dark),
        suppressErrorRendering: true,
      });
      const { svg } = await mermaid.render(id, code);
      if (el._run !== run) return;
      el.classList.remove("error");
      el.innerHTML = svg;
    } catch (err) {
      document.getElementById(`d${id}`)?.remove(); // o mermaid deixa um nó de apoio no body quando falha
      if (el._run !== run) return;
      el.classList.add("error");
      el.replaceChildren(
        UI.h("p", "ui-mermaid-error", `Diagrama inválido: ${String(err.message || err).split("\n")[0]}`),
      );
    }
  });
};

const setTheme = UI.setTheme;
UI.setTheme = (mode) => {
  setTheme(mode);
  for (const el of diagrams) {
    if (el.isConnected) UI.mermaid(el, el._code);
    else diagrams.delete(el);
  }
};

UI.kind("mermaid", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-mermaid");
    el.setAttribute("role", "img");
    if (node.p.label) el.setAttribute("aria-label", node.p.label);
    UI.mermaid(el, node.p.code);
    return el;
  },
  update(el, prop, value) {
    if (prop === "code") UI.mermaid(el, value);
    else if (prop === "label") el.setAttribute("aria-label", value ?? "");
    else return false;
    return true;
  },
});

// O Markdown manda ```mermaid como <div class="ui-mermaid" data-mermaid="...">: aqui vira diagrama.
const markdown = UI.kinds.markdown;
const mdCreate = markdown.create;
const mdUpdate = markdown.update;
const drawMermaid = (el) => {
  for (const box of el.querySelectorAll(".ui-mermaid[data-mermaid]")) UI.mermaid(box, box.dataset.mermaid);
};
markdown.create = (node, ui) => {
  const el = mdCreate(node, ui);
  drawMermaid(el);
  return el;
};
markdown.update = (el, prop, value, node) => {
  const handled = mdUpdate(el, prop, value, node);
  if (prop === "html") drawMermaid(el);
  return handled;
};

// ---------------------------------------------------------------- mapa (leaflet)

const TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors';

/** Põe os marcadores de `el._view.markers` no mapa. Cada um: [lat, lon, rótulo]. */
function drawMarkers(el) {
  el._layer.clearLayers();
  el._view.markers.forEach(([lat, lon, label], index) => {
    const marker = L.marker([lat, lon], { title: label || undefined, alt: label || "Marcador" });
    if (label) marker.bindPopup(UI.h("span", "", label)); // elemento, não string: o texto não vira HTML
    marker.on("click", () => UI.emit(el._node.id, "marker", index));
    el._layer.addLayer(marker);
  });
}

function startMap(el) {
  L.Icon.Default.prototype.options.imagePath = `${UI.vendor.leaflet}/images/`;
  const view = el._view;
  const map = L.map(el, { center: view.center, zoom: view.zoom });
  map.attributionControl.setPrefix("Leaflet");
  L.tileLayer(TILES, { maxZoom: 19, attribution: ATTRIBUTION }).addTo(map);
  el._map = map;
  el._layer = L.layerGroup().addTo(map);
  map.on("click", (ev) => UI.emit(el._node.id, "click", [ev.latlng.lat, ev.latlng.lng]));
  new ResizeObserver(() => map.invalidateSize()).observe(el);
  drawMarkers(el);
}

UI.kind("map", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-map");
    el.setAttribute("role", "region");
    el.setAttribute("aria-label", node.p.label || "Mapa");
    el._view = { center: node.p.center, zoom: node.p.zoom, markers: node.p.markers || [] };
    UI.load("leaflet")
      .then(() => startMap(el))
      .catch((err) => el.append(UI.h("p", "ui-map-error", err.message)));
    return el;
  },
  update(el, prop, value) {
    if (prop === "label") {
      el.setAttribute("aria-label", value || "Mapa");
      return true;
    }
    if (!["center", "zoom", "markers"].includes(prop)) return false;
    el._view[prop] = prop === "markers" ? value || [] : value;
    if (!el._map) return true; // a lib ainda carrega: startMap lê o _view atual
    if (prop === "markers") drawMarkers(el);
    else el._map.setView(el._view.center, el._view.zoom, { animate: false });
    return true;
  },
});

// ---- src/kinds/extras.js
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

const DROP_NATIVE = location.protocol === "file:"; // só o nativo recebe o caminho real do arquivo solto

function paintFileDrop(el, p) {
  const over = el.hasAttribute("data-over");
  el._title.textContent = over ? "Solte para enviar" : (p.title ?? "");
  el._desc.textContent = p.description ?? "";
  el._desc.hidden = over || !p.description;
  el.disabled = !!p.disabled;
}

// Arquivo solto fora de uma área FileDrop não pode virar navegação para o arquivo (o padrão do navegador).
window.addEventListener("dragover", (ev) => {
  if (ev.defaultPrevented || !ev.dataTransfer?.types.includes("Files")) return;
  ev.preventDefault();
  ev.dataTransfer.dropEffect = "none";
});
window.addEventListener("drop", (ev) => ev.preventDefault());

/** Realça a área enquanto arrastam arquivos por cima. O Python recebe o caminho pelo transporte nativo (não por aqui). */
function wireFileDrop(el) {
  const carriesFiles = (ev) => [...(ev.dataTransfer?.types || [])].includes("Files");
  const setOver = (on) => {
    el.toggleAttribute("data-over", on);
    paintFileDrop(el, el._node.p);
  };
  el.addEventListener("dragover", (ev) => {
    if (!carriesFiles(ev) || el.disabled) return;
    ev.preventDefault(); // sem isso o navegador não dispara o `drop`
    ev.dataTransfer.dropEffect = DROP_NATIVE ? "copy" : "none";
    if (!el.hasAttribute("data-over")) setOver(true);
  });
  el.addEventListener("dragleave", () => setOver(false));
  el.addEventListener("drop", (ev) => {
    if (!carriesFiles(ev)) return;
    ev.preventDefault();
    setOver(false);
    if (!DROP_NATIVE)
      UI.toast({ text: "Soltar arquivo só funciona no app nativo", description: "Clique para escolher." });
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
    el.addEventListener("click", () => UI.emit(el._node.id, "click"));
    wireFileDrop(el);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["title", "description", "disabled"].includes(prop)) return false;
    paintFileDrop(el, node.p);
    return true;
  },
});

// ---- src/kinds/flow-edit.js
// FlowEditor, parte 3: criar nó (menu "Adicionar"), renomear nó, editar o rótulo do cabo e voltar ao que o Python
// tem quando ele recusa a mudança. O resto do editor está em flow.js.

const FLOW_SETTLE = 600; // ms até refazer o fluxo com os dados do Python, se ele não confirmou a mudança
const FLOW_MAX_TEXT = 200; // caracteres de título e de rótulo; o Python recusa mais (MAX_TEXT em components/flow.py)
const FLOW_NEW_H = 64; // px de altura contada para centrar o nó novo antes de ele ser medido

/** O JSON com as chaves em ordem fixa: nó criado pela página e o mesmo nó vindo do Python comparam iguais. */
function flowCanon(m) {
  const sort = (_k, v) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1)))
      : v;
  return JSON.stringify(m, sort);
}

/** O fluxo como o Python mandou por último. Os patches chegam um prop por vez: cabo para nó que saiu fica de fora. */
function flowServer(el) {
  const p = el._node.p;
  const ids = new Set(p.nodes.map((n) => n.id));
  const edges = p.edges.filter((e) => ids.has(e.source) && ids.has(e.target));
  return { nodes: structuredClone(p.nodes), edges: structuredClone(edges) };
}

// Se o Python não confirmou a mudança (handler que ignora, ou `ValueError`), volta ao que ele tem e avisa.
function flowSettle(el) {
  clearTimeout(el._settle);
  el._settle = setTimeout(() => {
    const kept = el._pend;
    el._pend = null;
    if (!el.isConnected || flowCanon(el._m) === flowCanon(flowServer(el))) return;
    el._m = flowServer(el);
    if (kept != null) el._undo.length = Math.min(el._undo.length, kept);
    el._selN = new Set([...el._selN].filter((id) => el._m.nodes.some((n) => n.id === id)));
    el._selE = new Set([...el._selE].filter((id) => el._m.edges.some((e) => e.id === id)));
    flowRender(el);
    flowSay(el, "Mudança recusada: o fluxo voltou ao que o Python tem.");
  }, FLOW_SETTLE);
}

// ---------------------------------------------------------------- criar nó

function flowNewId(el) {
  const used = new Set([...el._m.nodes, ...el._node.p.nodes].map((n) => n.id));
  let n = el._m.nodes.length + 1;
  while (used.has(`n${n}`)) n++;
  return `n${n}`;
}

/** Cria um nó do modelo `model` com o canto em `at` (mundo); entra no desfazer e é validado no Python. */
function flowAddNode(el, model, at) {
  const before = flowSnapshot(el);
  const id = flowNewId(el);
  const { title, kind, icon, icon_name, description, inputs, outputs } = model;
  const x = flowSnapTo(at.x);
  const y = flowSnapTo(at.y);
  el._m.nodes.push({ id, title, x, y, kind, icon, icon_name, description, inputs: [...inputs], outputs: [...outputs] });
  flowRender(el);
  flowCommit(el, before);
  flowSelect(el, [id]);
  el._cards.get(id)?.focus({ preventScroll: true });
  flowSay(el, `Nó adicionado: ${title}`);
}

/** O centro da vista, no mundo, menos meio cartão: onde nasce o nó do botão "Adicionar". */
function flowCenterAt(el) {
  const v = el._v;
  return {
    x: (el._box.width / 2 - v.x) / v.k - UI.flow.width / 2,
    y: (el._box.height / 2 - v.y) / v.k - FLOW_NEW_H / 2,
  };
}

/** Menu de modelos. `at` é o ponto do mundo do nó novo; `point` (tela) abre o menu no clique, senão sob o botão. */
function flowAddMenu(el, at, point) {
  const models = el._node.p.palette;
  if (!models?.length || !el._node.p.editable) return;
  const panel = UI.h("div", "ui-menu ui-flow-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.setAttribute("aria-label", "Adicionar nó");
  panel._trigger = el._addBtn;
  panel._items = models.map((model) => {
    const item = UI.h("button", "ui-menu-item");
    item.type = "button";
    item.setAttribute("role", "menuitem");
    item.append(UI.icon(model.icon, 14), UI.h("span", "ui-menu-text", model.title));
    item.addEventListener("click", () => {
      panel.hidePopover();
      flowAddNode(el, model, at || flowCenterAt(el));
    });
    return item;
  });
  panel.append(...panel._items);
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
  panel.addEventListener("toggle", (ev) => ev.newState === "closed" && panel.remove());
  el.append(panel);
  panel.showPopover();
  positionPanel(panel, el._addBtn, point ? { point } : { side: "bottom", align: "start" });
  focusFirstItem(panel);
}

// ---------------------------------------------------------------- renomear

/** Campo de texto que Enter confirma e Esc cancela; `done(valor)` recebe o texto (ou `null` se cancelou). */
function flowField(label, value, done) {
  const input = UI.h("input", "ui-flow-input");
  input.type = "text";
  input.value = value;
  input.maxLength = FLOW_MAX_TEXT;
  input.setAttribute("aria-label", label);
  let over = false;
  const end = (save, keys) => {
    if (over) return;
    over = true;
    done(save ? input.value.trim() : null, keys);
  };
  input.addEventListener("keydown", (ev) => {
    ev.stopPropagation();
    if (ev.key === "Enter") end(true, true);
    else if (ev.key === "Escape") end(false, true);
    else return;
    ev.preventDefault();
  });
  input.addEventListener("blur", () => end(true, false));
  return input;
}

function flowRename(el, id) {
  const title = el._cards.get(id)?.querySelector(".ui-flow-title");
  const node = el._by.get(id);
  if (!el._node.p.editable || !title) return;
  const input = flowField(`Título de ${node.title}`, node.title, (value, keys) => {
    const before = flowSnapshot(el);
    if (value) node.title = value;
    flowRender(el);
    if (value && flowCommit(el, before)) flowSay(el, `Nó renomeado: ${value}`);
    if (keys) el._cards.get(id)?.focus({ preventScroll: true });
  });
  title.replaceWith(input);
  input.focus();
  input.select();
}

function flowEditLabel(el, edgeId) {
  const edge = el._m.edges.find((e) => e.id === edgeId);
  if (!el._node.p.editable || !edge) return;
  const [a, b] = flowEdgePoints(el, edge);
  const { mid } = flowCurve(a, b);
  const input = flowField("Rótulo do cabo", edge.label, (value, keys) => {
    const before = flowSnapshot(el);
    input.remove();
    if (value !== null) edge.label = value;
    flowPaint(el, keys && edgeId);
    if (value !== null && flowCommit(el, before)) flowSay(el, value ? `Rótulo do cabo: ${value}` : "Rótulo removido");
  });
  input.classList.add("ui-flow-label-input");
  input.style.left = `${mid.x}px`;
  input.style.top = `${mid.y}px`;
  el._stage.append(input);
  input.focus();
  input.select();
}

function flowDblClick(el, ev) {
  if (!el._node.p.editable || ev.target.closest("button, input")) return;
  const card = ev.target.closest(".ui-flow-node");
  const hit = ev.target.closest(".ui-flow-hit");
  if (ev.target.closest(".ui-flow-title")) return flowRename(el, card.dataset.node);
  if (hit) return flowEditLabel(el, hit.closest(".ui-flow-wire").dataset.edge);
  if (card) return;
  const p = flowPoint(el, ev);
  flowAddMenu(el, { x: p.wx, y: p.wy }, { x: ev.clientX, y: ev.clientY });
}

UI.flow = Object.assign(UI.flow || {}, {
  settle: flowSettle,
  canon: flowCanon,
  server: flowServer,
  addMenu: flowAddMenu,
  rename: flowRename,
  editLabel: flowEditLabel,
  dblclick: flowDblClick,
});

// ---- src/kinds/flow-keys.js
// FlowEditor, parte 2: teclado (Tab entre nós, setas movem, Delete, desfazer) e ligar por teclado (tecla C).

const FLOW_BIG_STEP = 5; // quantas casas da grade uma seta com Shift anda
const FLOW_ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

function flowPortEl(el, id, port) {
  return el._stage.querySelector(`.ui-flow-port.in[data-node="${CSS.escape(id)}"][data-port="${CSS.escape(port)}"]`);
}

function flowNudge(el, card, ev) {
  if (!el._node.p.editable) return;
  const [dx, dy] = FLOW_ARROWS[ev.key];
  const id = card.dataset.node;
  const ids = el._selN.has(id) ? [...el._selN] : [id];
  const step = UI.flow.snap * (ev.shiftKey ? FLOW_BIG_STEP : 1);
  const before = UI.flow.snapshot(el);
  for (const i of ids) {
    const n = el._by.get(i);
    n.x += dx * step;
    n.y += dy * step;
    el._cards.get(i).style.transform = `translate(${n.x}px, ${n.y}px)`;
  }
  UI.flow.paint(el);
  UI.flow.commit(el, before);
}

// ---------------------------------------------------------------- ligar por teclado

function flowLinkShow(el) {
  const { id, sp, cands, i } = el._link;
  for (const p of el._stage.querySelectorAll(".ui-flow-port.hot")) p.classList.remove("hot");
  const to = cands[i];
  const src = el._by.get(id);
  const dst = el._by.get(to.id);
  flowPortEl(el, to.id, to.port)?.classList.add("hot");
  const from = UI.flow.portAt(el, src, src.outputs.indexOf(sp), src.outputs.length, true);
  UI.flow.ghost(el, from, UI.flow.portAt(el, dst, dst.inputs.indexOf(to.port), dst.inputs.length, false));
  UI.flow.say(el, `Destino ${i + 1} de ${cands.length}: ${dst.title}. Enter liga, Tab troca, Esc cancela`);
}

function flowLinkStart(el, id) {
  if (!el._node.p.editable) return;
  const src = el._by.get(id);
  const sp = src.outputs[0];
  const cands = [];
  for (const n of el._m.nodes)
    for (const port of n.inputs) {
      const edge = { source: id, source_port: sp, target: n.id, target_port: port };
      if (sp && !UI.flow.linkError(el._m, edge)) cands.push({ id: n.id, port });
    }
  if (!cands.length) return UI.flow.say(el, `${src.title} não tem destino possível`);
  el._link = { id, sp, cands, i: 0 };
  flowLinkShow(el);
}

function flowLinkEnd(el, confirm) {
  const { id, sp, cands, i } = el._link;
  el._link = null;
  for (const p of el._stage.querySelectorAll(".ui-flow-port.hot")) p.classList.remove("hot");
  UI.flow.ghost(el);
  if (confirm) UI.flow.addEdge(el, id, sp, cands[i].id, cands[i].port);
  else UI.flow.say(el, "Ligação cancelada");
  el._cards.get(id)?.focus({ preventScroll: true });
}

function flowLinkKey(el, ev) {
  const link = el._link;
  if (ev.key === "Tab") {
    link.i = (link.i + (ev.shiftKey ? -1 : 1) + link.cands.length) % link.cands.length;
    flowLinkShow(el);
  } else if (ev.key === "Enter") flowLinkEnd(el, true);
  else if (ev.key === "Escape") flowLinkEnd(el, false);
  else return;
  ev.preventDefault();
}

// ---------------------------------------------------------------- teclas

function flowCardKey(el, card, ev) {
  const id = card.dataset.node;
  if (ev.key === "Enter") UI.flow.select(el, [id]);
  else if (ev.key === "F2") UI.flow.rename(el, id);
  else if (ev.key in FLOW_ARROWS) flowNudge(el, card, ev);
  else if (ev.key.toLowerCase() === "c" && !ev.ctrlKey && !ev.metaKey) flowLinkStart(el, id);
  else return;
  ev.preventDefault();
}

function flowKey(el, ev) {
  if (el._link) return flowLinkKey(el, ev);
  const mod = ev.ctrlKey || ev.metaKey;
  const key = ev.key.toLowerCase();
  const card = ev.target.closest?.(".ui-flow-node");
  const hit = ev.target.closest?.(".ui-flow-hit");
  if (ev.target.closest?.("input")) return;
  if (ev.target.closest?.("button") && key !== "delete") return;
  if (key === " ") el._space = true;
  else if (mod && (key === "z" || key === "y")) {
    const redo = key === "y" || ev.shiftKey;
    UI.flow.restore(el, redo ? el._redo : el._undo, redo ? el._undo : el._redo);
  } else if (key === "delete" || key === "backspace") {
    if (card && !el._selN.has(card.dataset.node)) UI.flow.select(el, [card.dataset.node]);
    if (hit) UI.flow.select(el, [], [hit.closest(".ui-flow-wire").dataset.edge]);
    UI.flow.remove(el);
  } else if (key === "+" || key === "=") UI.flow.zoomBy(el, 1.2);
  else if (key === "-") UI.flow.zoomBy(el, 1 / 1.2);
  else if (key === "0") UI.flow.fit(el);
  else if (hit && key === "enter") UI.flow.select(el, [], [hit.closest(".ui-flow-wire").dataset.edge]);
  else if (hit && key === "f2") UI.flow.editLabel(el, hit.closest(".ui-flow-wire").dataset.edge);
  else if (card) return flowCardKey(el, card, ev);
  else return;
  ev.preventDefault();
}

UI.flow = Object.assign(UI.flow || {}, { key: flowKey });

// ---- src/kinds/flow-wires.js
// FlowEditor, parte 1: regra de ligação, geometria dos cabos e minimapa. Compartilhado por UI.flow (flow.js).
// A regra é a mesma do Python (`link_error` em components/flow.py).

const FLOW_NODE_W = 224; // px de um cartão (o CSS usa a mesma largura via --flow-w)
const FLOW_ARROW = 8; // px do comprimento da seta
const FLOW_PORT_R = 6; // px do raio da porta
const FLOW_BEND_MIN = 40; // px mínimos de curvatura do cabo
const FLOW_MINI = [132, 84]; // px do minimapa
const FLOW_MINI_PAD = 80; // px do mundo de folga em volta do minimapa
const SVG_NS = "http://www.w3.org/2000/svg";

function flowSvg(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}

/** Por que a ligação `edge` não cabe em `m` ("" se cabe): nó ou porta que não existem, a si mesmo, duplicata, ciclo. */
function flowLinkError(m, edge) {
  const src = m.nodes.find((n) => n.id === edge.source);
  const dst = m.nodes.find((n) => n.id === edge.target);
  if (!src || !dst) return "o cabo liga um nó que não existe";
  if (!src.outputs.includes(edge.source_port) || !dst.inputs.includes(edge.target_port)) return "porta inexistente";
  if (edge.source === edge.target) return "um nó não liga a si mesmo";
  const same = (e) =>
    e.source === edge.source &&
    e.source_port === edge.source_port &&
    e.target === edge.target &&
    e.target_port === edge.target_port;
  if (m.edges.some(same)) return "essa ligação já existe";
  const seen = new Set();
  const todo = [edge.target];
  while (todo.length) {
    const here = todo.pop();
    if (here === edge.source) return "essa ligação fecharia um ciclo";
    if (seen.has(here)) continue;
    seen.add(here);
    for (const e of m.edges) if (e.source === here) todo.push(e.target);
  }
  return "";
}

/** Posição (no mundo) da porta `i` de `n` do nó, de entrada (`out` falso) ou de saída. */
function flowPortAt(el, node, i, n, out) {
  const size = el._size.get(node.id) || { w: FLOW_NODE_W, h: 64 };
  return { x: node.x + (out ? size.w : 0), y: node.y + (size.h * (i + 1)) / (n + 1) };
}

/** Curva de Bézier de a até b com a ponta da seta chegando na horizontal; `mid` é o ponto do rótulo. */
function flowCurve(a, b) {
  const bend = Math.max(FLOW_BEND_MIN, Math.abs(b.x - a.x) / 2);
  const tipX = b.x - FLOW_PORT_R - 1;
  const endX = tipX - FLOW_ARROW;
  const d = `M${a.x} ${a.y}C${a.x + bend} ${a.y} ${endX - bend} ${b.y} ${endX} ${b.y}`;
  const arrow = `M${endX} ${b.y - 4}L${tipX} ${b.y}L${endX} ${b.y + 4}z`;
  return { d, arrow, mid: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 } };
}

function flowEdgePoints(el, edge) {
  const by = el._by;
  const src = by.get(edge.source);
  const dst = by.get(edge.target);
  const oi = src.outputs.indexOf(edge.source_port);
  const ii = dst.inputs.indexOf(edge.target_port);
  return [flowPortAt(el, src, oi, src.outputs.length, true), flowPortAt(el, dst, ii, dst.inputs.length, false)];
}

function flowDrawWires(el) {
  const g = el._wires;
  g.replaceChildren();
  for (const edge of el._m.edges) {
    const [a, b] = flowEdgePoints(el, edge);
    const { d, arrow, mid } = flowCurve(a, b);
    const wire = flowSvg("g", { class: "ui-flow-wire", "data-edge": edge.id });
    wire.classList.toggle("selected", el._selE.has(edge.id));
    const title = `${el._by.get(edge.source).title} → ${el._by.get(edge.target).title}`;
    const hit = flowSvg("path", { d, class: "ui-flow-hit", tabindex: 0, role: "button" });
    hit.setAttribute("aria-label", `Ligação de ${title}${edge.label ? `: ${edge.label}` : ""}`);
    wire.append(
      flowSvg("path", { d, class: "ui-flow-line" }),
      flowSvg("path", { d: arrow, class: "ui-flow-tip" }),
      hit,
    );
    if (edge.label) {
      const text = flowSvg("text", { x: mid.x, y: mid.y, class: "ui-flow-label" });
      text.textContent = edge.label;
      wire.append(text);
    }
    g.append(wire);
  }
}

/** Caixa do mundo que cobre todos os nós (ou nada: null). */
function flowBounds(el) {
  const nodes = el._m.nodes;
  if (!nodes.length) return null;
  const box = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  for (const n of nodes) {
    const size = el._size.get(n.id) || { w: FLOW_NODE_W, h: 64 };
    box.x0 = Math.min(box.x0, n.x);
    box.y0 = Math.min(box.y0, n.y);
    box.x1 = Math.max(box.x1, n.x + size.w);
    box.y1 = Math.max(box.y1, n.y + size.h);
  }
  return box;
}

/** O que o minimapa mostra: os nós mais a janela atual, com folga. Guarda a escala em `el._mini` para os cliques. */
function flowDrawMini(el) {
  const box = flowBounds(el) || { x0: 0, y0: 0, x1: 1, y1: 1 };
  const v = el._v;
  const view = { x0: -v.x / v.k, y0: -v.y / v.k, x1: (el._box.width - v.x) / v.k, y1: (el._box.height - v.y) / v.k };
  const x0 = Math.min(box.x0, view.x0) - FLOW_MINI_PAD;
  const y0 = Math.min(box.y0, view.y0) - FLOW_MINI_PAD;
  const w = Math.max(box.x1, view.x1) + FLOW_MINI_PAD - x0;
  const h = Math.max(box.y1, view.y1) + FLOW_MINI_PAD - y0;
  const s = Math.min(FLOW_MINI[0] / w, FLOW_MINI[1] / h);
  el._mini = { x0, y0, s, ox: (FLOW_MINI[0] - w * s) / 2, oy: (FLOW_MINI[1] - h * s) / 2 };
  const g = el._miniSvg;
  g.replaceChildren();
  for (const n of el._m.nodes) {
    const size = el._size.get(n.id) || { w: FLOW_NODE_W, h: 64 };
    const r = flowSvg("rect", { class: `ui-flow-mini-node ${n.kind}`, rx: 2 });
    flowPlace(r, el._mini, n.x, n.y, size.w, size.h);
    g.append(r);
  }
  const win = flowSvg("rect", { class: "ui-flow-mini-view", rx: 2 });
  flowPlace(win, el._mini, view.x0, view.y0, view.x1 - view.x0, view.y1 - view.y0);
  g.append(win);
}

function flowPlace(rect, mini, x, y, w, h) {
  rect.setAttribute("x", mini.ox + (x - mini.x0) * mini.s);
  rect.setAttribute("y", mini.oy + (y - mini.y0) * mini.s);
  rect.setAttribute("width", Math.max(w * mini.s, 1));
  rect.setAttribute("height", Math.max(h * mini.s, 1));
}

UI.flow = Object.assign(UI.flow || {}, {
  svg: flowSvg,
  linkError: flowLinkError,
  portAt: flowPortAt,
  curve: flowCurve,
  drawWires: flowDrawWires,
  drawMini: flowDrawMini,
  bounds: flowBounds,
  width: FLOW_NODE_W,
  mini: FLOW_MINI,
});

// ---- src/kinds/flow.js
// FlowEditor: tela com pan e zoom, cartões de nós, cabos, seleção, arrasto, ligação e desfazer.
// Regra de ligação, geometria e minimapa: flow-wires.js. Teclado: flow-keys.js. Pan e zoom: canvas-view.js.

const FLOW_SNAP = 20; // px da grade de encaixe ao mover nós
const FLOW_DRAG_MIN = 3; // px que o ponteiro anda antes de um clique virar arrasto
const FLOW_HISTORY = 50; // quantos passos o Ctrl+Z guarda
const FLOW_ZOOM_STEP = 1.2;
const FLOW_STATUS_ICON = { success: "success", error: "destructive" };
const flowSnapTo = (n) => Math.round(n / FLOW_SNAP) * FLOW_SNAP;
const flowSnapshot = (el) => JSON.stringify(el._m);

function flowSay(el, text) {
  el._live.textContent = "";
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

/** O ponto do ponteiro na tela do editor e no mundo. */
function flowPoint(el, ev) {
  const r = el._view.getBoundingClientRect();
  const x = ev.clientX - r.left;
  const y = ev.clientY - r.top;
  return { x, y, wx: (x - el._v.x) / el._v.k, wy: (y - el._v.y) / el._v.k };
}

// ---------------------------------------------------------------- vista

function flowApplyView(el) {
  const v = el._v;
  el._stage.style.transform = `translate(${v.x}px, ${v.y}px) scale(${v.k})`;
  el._view.style.backgroundSize = `${FLOW_SNAP * v.k}px ${FLOW_SNAP * v.k}px`;
  el._view.style.backgroundPosition = `${v.x}px ${v.y}px`;
  el._pct.textContent = `${Math.round(v.k * 100)}%`;
  UI.flow.drawMini(el);
}

function flowFit(el) {
  el._touched = false;
  const box = UI.flow.bounds(el);
  if (box) UI.viewport.fit(el._v, box, el._box.width, el._box.height);
  flowApplyView(el);
}

function flowZoomBy(el, factor) {
  el._touched = true;
  UI.viewport.zoomAt(el._v, el._box.width / 2, el._box.height / 2, factor);
  flowApplyView(el);
}

// ---------------------------------------------------------------- cartões

function flowStatusIcon(el, n) {
  const icons = el._node.p.icons;
  if (n.status === "running") {
    const spin = UI.icon(icons["loader-circle"], 14);
    spin.classList.add("ui-flow-spin");
    return spin;
  }
  return UI.icon(UI.ICONS[FLOW_STATUS_ICON[n.status]], 14);
}

function flowPorts(card, n) {
  for (const [dir, names] of [
    ["in", n.inputs],
    ["out", n.outputs],
  ]) {
    names.forEach((name, i) => {
      const port = UI.h("span", `ui-flow-port ${dir}`);
      port.dataset.port = name;
      port.dataset.node = n.id;
      port.style.top = `${((i + 1) / (names.length + 1)) * 100}%`;
      port.title = name;
      card.append(port);
    });
  }
}

function flowCard(el, n) {
  const card = UI.h("div", `ui-flow-node ${n.kind}`);
  card.dataset.node = n.id;
  card.tabIndex = 0;
  card.setAttribute("role", "group");
  card.setAttribute("aria-label", `${n.title}${n.status ? `, ${n.status}` : ""}`);
  card.style.transform = `translate(${n.x}px, ${n.y}px)`;
  if (n.status) card.dataset.status = n.status;
  const head = UI.h("div", "ui-flow-head");
  const icon = UI.h("span", "ui-flow-icon");
  icon.append(UI.icon(n.icon, 14));
  head.append(icon, UI.h("span", "ui-flow-title", n.title));
  if (n.status) head.append(flowStatusIcon(el, n));
  if (el._node.p.runnable) {
    const run = UI.h("button", "ui-flow-run");
    run.type = "button";
    run.setAttribute("aria-label", `Executar ${n.title}`);
    run.append(UI.icon(el._node.p.icons.play, 12));
    run.addEventListener("click", () => UI.emit(el._node.id, "run", n.id));
    head.append(run);
  }
  card.append(head);
  if (n.description) card.append(UI.h("p", "ui-flow-desc", n.description));
  flowPorts(card, n);
  return card;
}

/** Tamanho real dos cartões (só existe depois de o editor entrar na página); os cabos dependem dele. */
function flowMeasure(el) {
  for (const [id, card] of el._cards) el._size.set(id, { w: card.offsetWidth, h: card.offsetHeight });
}

function flowRender(el) {
  const focus = document.activeElement?.closest?.(".ui-flow-node")?.dataset.node;
  el._by = new Map(el._m.nodes.map((n) => [n.id, n]));
  for (const old of el._stage.querySelectorAll(".ui-flow-node")) old.remove();
  el._cards = new Map();
  for (const n of el._m.nodes) {
    const card = flowCard(el, n);
    el._cards.set(n.id, card);
    el._stage.append(card);
  }
  flowMeasure(el);
  if (focus) el._cards.get(focus)?.focus({ preventScroll: true });
  flowPaint(el);
}

/** Cabos, classes de seleção e minimapa (o que muda quando um nó anda ou a seleção troca). */
function flowPaint(el, focusEdge) {
  const edge = focusEdge ?? document.activeElement?.closest?.(".ui-flow-wire")?.dataset.edge;
  for (const [id, card] of el._cards) card.classList.toggle("selected", el._selN.has(id));
  UI.flow.drawWires(el);
  UI.flow.drawMini(el);
  // os cabos são redesenhados: o foco que estava num deles volta para o novo
  if (edge) el._wires.querySelector(`[data-edge="${CSS.escape(edge)}"] .ui-flow-hit`)?.focus({ preventScroll: true });
}

// ---------------------------------------------------------------- seleção e histórico

function flowSelect(el, nodes, edges = [], focusEdge) {
  el._selN = new Set(nodes);
  el._selE = new Set(edges);
  flowPaint(el, focusEdge);
  const one = el._selN.size === 1 && !el._selE.size ? [...el._selN][0] : null;
  if (one !== el._lastSel) {
    el._lastSel = one;
    UI.emit(el._node.id, "select", one);
  }
}

function flowEmit(el) {
  const known = new Map(el._node.p.nodes.map((n) => [n.id, n]));
  const nodes = el._m.nodes.map((n) => {
    if (known.has(n.id))
      return known.get(n.id).title === n.title ? [n.id, n.x, n.y] : [n.id, n.x, n.y, { title: n.title }];
    const { title, kind, icon_name, description, inputs, outputs } = n;
    return [n.id, n.x, n.y, { title, kind, icon_name, description, inputs, outputs }];
  });
  const edges = el._m.edges.map((e) => [e.id, e.source, e.target, e.source_port, e.target_port, e.label]);
  UI.emit(el._node.id, "change", { nodes, edges });
  flowSettle(el);
}

/** Registra `before` no histórico e avisa o Python, se o modelo mudou desde então. */
function flowCommit(el, before) {
  if (flowSnapshot(el) === before) return false;
  el._pend ??= el._undo.length;
  el._undo.push(before);
  if (el._undo.length > FLOW_HISTORY) el._undo.shift();
  el._redo = [];
  flowEmit(el);
  return true;
}

function flowRestore(el, from, to) {
  const snap = from.pop();
  if (snap === undefined) return;
  to.push(flowSnapshot(el));
  el._m = JSON.parse(snap);
  const ids = new Set(el._m.nodes.map((n) => n.id));
  const edges = new Set(el._m.edges.map((e) => e.id));
  el._selN = new Set([...el._selN].filter((id) => ids.has(id)));
  el._selE = new Set([...el._selE].filter((id) => edges.has(id)));
  flowRender(el);
  flowEmit(el);
}

function flowDelete(el) {
  if (!el._node.p.editable || !(el._selN.size || el._selE.size)) return;
  const before = flowSnapshot(el);
  const m = el._m;
  m.nodes = m.nodes.filter((n) => !el._selN.has(n.id));
  m.edges = m.edges.filter((e) => !el._selE.has(e.id) && !el._selN.has(e.source) && !el._selN.has(e.target));
  el._selN = new Set();
  el._selE = new Set();
  flowRender(el);
  flowCommit(el, before);
  flowSelect(el, []);
}

function flowAddEdge(el, source, sp, target, tp) {
  const edge = { id: "", source, target, source_port: sp, target_port: tp, label: "" };
  const why = UI.flow.linkError(el._m, edge);
  if (why) return flowSay(el, `Ligação recusada: ${why}`);
  const used = new Set(el._m.edges.map((e) => e.id));
  let n = el._m.edges.length + 1;
  while (used.has(`e${n}`)) n++;
  edge.id = `e${n}`;
  const before = flowSnapshot(el);
  el._m.edges.push(edge);
  flowPaint(el);
  flowCommit(el, before);
  flowSay(el, `Ligado: ${el._by.get(source).title} a ${el._by.get(target).title}`);
}

// ---------------------------------------------------------------- ponteiro

function flowMoveNodes(el, ids, dx, dy, from) {
  for (const id of ids) {
    const n = el._by.get(id);
    n.x = flowSnapTo(from.get(id).x + dx);
    n.y = flowSnapTo(from.get(id).y + dy);
    el._cards.get(id).style.transform = `translate(${n.x}px, ${n.y}px)`;
  }
  flowPaint(el);
}

function flowDragNodes(el, ev) {
  const ids = [...el._selN];
  const from = new Map(ids.map((id) => [id, { x: el._by.get(id).x, y: el._by.get(id).y }]));
  const before = flowSnapshot(el);
  let moved = false;
  UI.viewport.track(
    ev,
    (_e, dx, dy) => {
      moved ||= Math.hypot(dx, dy) > FLOW_DRAG_MIN;
      if (moved) flowMoveNodes(el, ids, dx / el._v.k, dy / el._v.k, from);
    },
    () => moved && flowCommit(el, before),
  );
}

function flowPickNode(el, card, ev, onHead) {
  const id = card.dataset.node;
  if (ev.shiftKey) {
    const next = new Set(el._selN);
    if (!next.delete(id)) next.add(id);
    flowSelect(el, next, el._selE);
    return;
  }
  if (!el._selN.has(id) || el._selE.size) flowSelect(el, [id]);
  if (onHead && el._node.p.editable) flowDragNodes(el, ev);
}

function flowPickEdge(el, hit, ev) {
  const id = hit.closest(".ui-flow-wire").dataset.edge;
  const edges = new Set(ev.shiftKey ? el._selE : []);
  if (!edges.delete(id)) edges.add(id);
  flowSelect(el, ev.shiftKey ? el._selN : [], edges, id);
}

function flowPan(el, ev, clearOnClick) {
  ev.preventDefault();
  const v0 = { ...el._v };
  let moved = false;
  el._touched = true;
  el.classList.add("panning");
  UI.viewport.track(
    ev,
    (_e, dx, dy) => {
      moved ||= Math.hypot(dx, dy) > FLOW_DRAG_MIN;
      el._v.x = v0.x + dx;
      el._v.y = v0.y + dy;
      flowApplyView(el);
    },
    () => {
      el.classList.remove("panning");
      if (!moved && clearOnClick) flowSelect(el, []);
    },
  );
}

function flowMarquee(el, ev) {
  const start = flowPoint(el, ev);
  const base = new Set(el._selN);
  const box = el._marquee;
  box.hidden = false;
  UI.viewport.track(
    ev,
    (e) => {
      const p = flowPoint(el, e);
      const [x0, x1] = [Math.min(start.wx, p.wx), Math.max(start.wx, p.wx)];
      const [y0, y1] = [Math.min(start.wy, p.wy), Math.max(start.wy, p.wy)];
      Object.assign(box.style, {
        left: `${Math.min(start.x, p.x)}px`,
        top: `${Math.min(start.y, p.y)}px`,
        width: `${Math.abs(p.x - start.x)}px`,
        height: `${Math.abs(p.y - start.y)}px`,
      });
      const hit = el._m.nodes.filter((n) => {
        const s = el._size.get(n.id);
        return n.x < x1 && n.x + s.w > x0 && n.y < y1 && n.y + s.h > y0;
      });
      flowSelect(el, new Set([...base, ...hit.map((n) => n.id)]));
    },
    () => {
      box.hidden = true;
    },
  );
}

function flowGhost(el, from, to) {
  el._ghost.setAttribute("d", from && to ? UI.flow.curve(from, { x: to.x + 7, y: to.y }).d : "");
}

function flowConnect(el, port, ev) {
  ev.preventDefault();
  const sid = port.dataset.node;
  const src = el._by.get(sid);
  const sp = port.dataset.port;
  const from = UI.flow.portAt(el, src, src.outputs.indexOf(sp), src.outputs.length, true);
  const ports = [...el._stage.querySelectorAll(".ui-flow-port.in")];
  const test = (p) =>
    !UI.flow.linkError(el._m, {
      source: sid,
      source_port: sp,
      target: p.dataset.node,
      target_port: p.dataset.port,
    });
  for (const p of ports) p.classList.toggle("ok", test(p));
  el.classList.add("linking");
  let over = null;
  UI.viewport.track(
    ev,
    (e) => {
      const p = flowPoint(el, e);
      flowGhost(el, from, { x: p.wx, y: p.wy });
      over = document.elementFromPoint(e.clientX, e.clientY)?.closest(".ui-flow-port.in") || null;
      for (const q of ports) q.classList.toggle("hot", q === over && q.classList.contains("ok"));
    },
    () => {
      el.classList.remove("linking");
      for (const q of ports) q.classList.remove("ok", "hot");
      flowGhost(el);
      if (over) flowAddEdge(el, sid, sp, over.dataset.node, over.dataset.port);
    },
  );
}

function flowDown(el, ev) {
  if (ev.target.closest("button, input")) return;
  if (ev.button === 1 || (ev.button === 0 && el._space)) return flowPan(el, ev, false);
  if (ev.button !== 0) return;
  const port = ev.target.closest(".ui-flow-port.out");
  const hit = ev.target.closest(".ui-flow-hit");
  const card = ev.target.closest(".ui-flow-node");
  if (port && el._node.p.editable) return flowConnect(el, port, ev);
  if (hit) return flowPickEdge(el, hit, ev);
  if (card) return flowPickNode(el, card, ev, !!ev.target.closest(".ui-flow-head"));
  if (ev.shiftKey) return flowMarquee(el, ev);
  flowPan(el, ev, true);
}

// ---------------------------------------------------------------- montagem

function flowButton(label, child, onClick) {
  const b = UI.h("button", "ui-flow-btn");
  b.type = "button";
  b.setAttribute("aria-label", label);
  if (child instanceof Node) b.append(child);
  else b.textContent = child;
  b.addEventListener("click", onClick);
  return b;
}

function flowChrome(el, icons) {
  const bar = UI.h("div", "ui-flow-controls");
  el._pct = flowButton("Zoom 100%", "100%", () => {
    el._touched = true;
    UI.viewport.zoomAt(el._v, el._box.width / 2, el._box.height / 2, 1 / el._v.k);
    flowApplyView(el);
  });
  bar.append(
    flowButton("Diminuir o zoom", UI.icon(icons.minus, 14), () => flowZoomBy(el, 1 / FLOW_ZOOM_STEP)),
    el._pct,
    flowButton("Aumentar o zoom", UI.icon(icons.plus, 14), () => flowZoomBy(el, FLOW_ZOOM_STEP)),
    flowButton("Ajustar à tela", UI.icon(icons.maximize, 14), () => flowFit(el)),
  );
  const mini = UI.h("div", "ui-flow-mini");
  el._miniSvg = UI.flow.svg("svg", { width: UI.flow.mini[0], height: UI.flow.mini[1], "aria-hidden": "true" });
  mini.append(el._miniSvg);
  mini.addEventListener("pointerdown", (ev) => {
    const move = (e) => {
      el._touched = true;
      const r = mini.getBoundingClientRect();
      const m = el._mini;
      const wx = (e.clientX - r.left - m.ox) / m.s + m.x0;
      const wy = (e.clientY - r.top - m.oy) / m.s + m.y0;
      el._v.x = el._box.width / 2 - wx * el._v.k;
      el._v.y = el._box.height / 2 - wy * el._v.k;
      flowApplyView(el);
    };
    move(ev);
    UI.viewport.track(ev, move);
  });
  return [bar, mini];
}

/** Botão "Adicionar" (só com `palette`): abre o menu de modelos; o nó nasce no centro da vista. */
function flowAddBar(el) {
  const bar = UI.h("div", "ui-flow-addbar");
  const btn = UI.h("button", "ui-flow-btn");
  btn.type = "button";
  btn.setAttribute("aria-haspopup", "menu");
  btn.append(UI.icon(el._node.p.icons.plus, 14), UI.h("span", "", "Adicionar"));
  btn.addEventListener("click", () => flowAddMenu(el));
  el._addBtn = btn;
  bar.hidden = !el._node.p.editable;
  bar.append(btn);
  return bar;
}

function flowBuild(el, node) {
  const view = UI.h("div", "ui-flow-view");
  const stage = UI.h("div", "ui-flow-stage");
  const svg = UI.flow.svg("svg", { class: "ui-flow-svg", "aria-hidden": "true" });
  el._wires = UI.flow.svg("g");
  el._ghost = UI.flow.svg("path", { class: "ui-flow-ghost" });
  svg.append(el._wires, el._ghost);
  stage.append(svg);
  el._marquee = UI.h("div", "ui-flow-marquee");
  el._marquee.hidden = true;
  el._live = UI.h("div", "ui-flow-live");
  el._live.setAttribute("aria-live", "polite");
  view.append(stage, el._marquee);
  Object.assign(el, { _view: view, _stage: stage, _node: node });
  el.append(view, el._live, ...flowChrome(el, node.p.icons));
  if (node.p.palette?.length) el.append(flowAddBar(el));
}

function flowWatch(el) {
  let first = true;
  const watcher = new ResizeObserver(() => {
    if (!el.isConnected) return watcher.disconnect(); // o editor saiu da página: o observador sai junto
    el._box = { width: el._view.clientWidth, height: el._view.clientHeight };
    if (first) {
      flowMeasure(el);
      flowPaint(el);
    }
    if (el._box.width && (first || !el._touched)) {
      first = false;
      flowFit(el);
    } else flowApplyView(el);
  });
  watcher.observe(el._view);
}

UI.kind("flow", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-flow");
    const p = node.p;
    el.setAttribute("aria-label", p.label || "Editor de fluxo");
    Object.assign(el, { _m: { nodes: structuredClone(p.nodes), edges: structuredClone(p.edges) } });
    Object.assign(el, { _v: UI.viewport.make(), _size: new Map(), _box: { width: 0, height: 0 } });
    Object.assign(el, { _selN: new Set(), _selE: new Set(), _undo: [], _redo: [], _lastSel: null });
    flowBuild(el, node);
    el._view.addEventListener("pointerdown", (ev) => flowDown(el, ev));
    el._view.addEventListener("dblclick", (ev) => flowDblClick(el, ev));
    el._view.addEventListener(
      "wheel",
      (ev) => {
        ev.preventDefault();
        el._touched = true;
        if (UI.viewport.wheel(ev, el._v, el._view.getBoundingClientRect())) flowApplyView(el);
      },
      { passive: false },
    );
    el.addEventListener("keydown", (ev) => UI.flow.key(el, ev));
    el.addEventListener("keyup", (ev) => ev.key === " " && (el._space = false));
    return el;
  },
  mounted(el) {
    el._box = { width: el._view.clientWidth, height: el._view.clientHeight };
    flowRender(el);
    flowWatch(el);
  },
  update(el, prop) {
    if (!["nodes", "edges", "editable", "runnable"].includes(prop)) return false;
    const server = flowServer(el);
    const same = flowCanon(el._m) === flowCanon(server);
    if (same && prop !== "editable" && prop !== "runnable") return true;
    if (!same) el._m = server;
    if (el._addBtn) el._addBtn.parentElement.hidden = !el._node.p.editable;
    el._selN = new Set([...el._selN].filter((id) => el._m.nodes.some((n) => n.id === id)));
    el._selE = new Set([...el._selE].filter((id) => el._m.edges.some((e) => e.id === id)));
    flowRender(el);
    return true;
  },
});

UI.flow = Object.assign(UI.flow || {}, {
  select: flowSelect,
  commit: flowCommit,
  snapshot: flowSnapshot,
  render: flowRender,
  paint: flowPaint,
  remove: flowDelete,
  addEdge: flowAddEdge,
  restore: flowRestore,
  zoomBy: flowZoomBy,
  fit: flowFit,
  say: flowSay,
  applyView: flowApplyView,
  ghost: flowGhost,
  snap: FLOW_SNAP,
});

// ---- src/kinds/form.js
// Entrada: botão, campo de texto, switch (e os demais controles de formulário).

function buttonContent(el, p) {
  el.replaceChildren();
  if (p.loading) el.append(UI.h("span", "ui-spinner-inline"));
  else if (p.icon) el.append(UI.icon(p.icon));
  if (p.text) el.append(UI.h("span", "ui-button-label", p.text));
  if (p.icon_right) el.append(UI.icon(p.icon_right));
  el.disabled = !!(p.disabled || p.loading);
  el.className = `ui-button ${p.variant || "default"} ${p.size || "md"}${p.text ? "" : " icon-only"}`;
  if (!p.text && !el.getAttribute("aria-label")) el.setAttribute("aria-label", p.tooltip || "botão");
}

UI.kind("button", {
  leaf: true,
  create(node) {
    const el = UI.h("button");
    el.type = node.p.submit ? "submit" : "button";
    buttonContent(el, node.p);
    el.addEventListener("click", () => UI.emit(el._node.id, "click"));
    return el;
  },
  update(el, prop, _value, node) {
    if (["text", "icon", "icon_right", "variant", "size", "disabled", "loading"].includes(prop)) {
      buttonContent(el, node.p);
      return true;
    }
    return false;
  },
});

/** Rótulo + controle + descrição/erro, como o Field do shadcn. */
UI.field = (node, control) => {
  const wrap = UI.h("div", "ui-field");
  const id = `ui-control-${node.id}`;
  control.id = id;
  if (node.p.label) {
    const label = UI.label(node.p, "label");
    label.htmlFor = id;
    wrap.append(label);
  }
  wrap.append(control);
  const help = UI.h("p", "ui-field-help");
  help.id = `ui-help-${++helpSeq}`;
  wrap.append(help);
  UI.fieldHelp(wrap, node.p);
  wrap._control = control;
  return wrap;
};

let helpSeq = 0;

UI.fieldHelp = (wrap, p) => {
  const help = wrap.querySelector(":scope > .ui-field-help");
  if (p.error) help.textContent = p.error;
  else UI.rich(help, p.description, p.description_html);
  help.classList.toggle("error", !!p.error);
  help.hidden = !(p.error || p.description);
  const control = wrap._control || wrap.querySelector("input,textarea,select,button");
  if (control) {
    control.setAttribute("aria-invalid", p.error ? "true" : "false");
    if (!help.id) help.id = `ui-help-${++helpSeq}`;
    if (help.hidden) control.removeAttribute("aria-describedby");
    else control.setAttribute("aria-describedby", help.id);
  }
};

const INPUT_DEBOUNCE_MS = 0; // Number manda a cada tecla

/** Envio do texto digitado: atrasa `p.debounce` ms; `flush()` manda o pendente na hora. Pendente nunca é sobrescrito. */
const ECHO_MAX = 64; // valores enviados à espera do eco

function typing(control, node, send) {
  let timer = null;
  const echoes = [];
  const flush = () => {
    if (timer === null) return;
    clearTimeout(timer);
    timer = null;
    echoes.push(control.value);
    if (echoes.length > ECHO_MAX) echoes.shift();
    send(control.value);
  };
  // o Python devolve cada valor enviado; um eco que chega depois de o usuário digitar mais não pode voltar o campo
  const isEcho = (value) => {
    const at = echoes.indexOf(value);
    if (at < 0) return false;
    echoes.splice(0, at + 1);
    return true;
  };
  const schedule = () => {
    clearTimeout(timer);
    control._sent = control.value; // o Python só devolve o valor se for diferente: o cursor não pula
    timer = setTimeout(flush, node.p.debounce || 0);
  };
  control.addEventListener("blur", flush);
  return { schedule, flush, isEcho, pending: () => timer !== null };
}

const EYE = {
  on: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',
  off: '<path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49"/><path d="M14.084 14.158a3 3 0 0 1-4.242-4.242"/><path d="M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143"/><path d="m2 2 20 20"/>',
};

/** Botão pequeno dentro da caixa do campo (olho, ×). */
function inputAction(label, glyph, onClick) {
  const btn = UI.h("button", "ui-input-action");
  btn.type = "button";
  btn.setAttribute("aria-label", label);
  btn.append(UI.icon(glyph, 14));
  btn.addEventListener("click", onClick);
  return btn;
}

/** Olho (senha), × (clearable) e ícone à direita; devolve o `sync` que mostra/esconde o ×. */
function inputExtras(box, input, p, out) {
  const clear = p.clearable
    ? inputAction("Limpar", UI.ICONS.x, () => {
        input.value = "";
        out.schedule();
        out.flush();
        input.focus();
        sync();
      })
    : null;
  const sync = () => {
    if (clear) clear.hidden = !input.value || input.disabled || input.readOnly;
  };
  if (clear) box.append(clear);
  if (p.type === "password") {
    const eye = inputAction("Mostrar senha", EYE.on, () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      eye.setAttribute("aria-label", show ? "Ocultar senha" : "Mostrar senha");
      eye.setAttribute("aria-pressed", String(show));
      eye.replaceChildren(UI.icon(show ? EYE.off : EYE.on, 14));
    });
    eye.setAttribute("aria-pressed", "false");
    box.append(eye);
  }
  if (p.icon_right) box.append(UI.icon(p.icon_right));
  input.addEventListener("input", sync);
  sync();
  return sync;
}

const MASK_TOKENS = { 0: /\d/, A: /\p{L}/u, "*": /./u };

/**
 * Aplica a máscara (`0` dígito, `A` letra, `*` qualquer, o resto literal) a `text`. Devolve o texto formatado e onde
 * fica o cursor: depois do último caractere digitado que estava antes de `caret`. Literais só entram quando vem mais
 * um caractere depois deles. shortcut: com `*` um literal da máscara digitado no meio conta como dado.
 */
function maskApply(mask, text, caret) {
  let out = "";
  let pending = "";
  let at = 0;
  let pos = 0;
  for (const tok of mask) {
    const test = MASK_TOKENS[tok];
    if (!test) {
      pending += tok;
      if (text[at] === tok) at++;
      continue;
    }
    while (at < text.length && !test.test(text[at])) at++;
    if (at >= text.length) break;
    out += pending + text[at];
    pending = "";
    if (at++ < caret) pos = out.length;
  }
  return { out, pos: caret >= text.length ? out.length : pos, over: at < text.length };
}

/** Primeira das máscaras (da menor para a maior) em que cabe todo o texto; a última se nenhuma. */
function maskPick(masks, text, caret) {
  let res;
  for (const m of masks) if (!(res = maskApply(m, text, caret)).over) break;
  return res;
}

/** Máscara ao digitar: reformata a cada `input` e devolve o cursor ao lugar certo; Backspace/Delete sobre literal apagam o dado vizinho. */
function maskInput(input, mask) {
  const masks = [].concat(mask);
  let before = input.value;
  input.addEventListener("beforeinput", () => {
    before = input.value;
  });
  input.addEventListener("input", (ev) => {
    let [text, caret] = [input.value, input.selectionStart ?? input.value.length];
    let res = maskPick(masks, text, caret);
    if (ev.inputType === "deleteContentBackward" && res.out === before && caret > 0) {
      text = text.slice(0, caret - 1) + text.slice(caret);
      res = maskPick(masks, text, caret - 1);
    }
    if (ev.inputType === "deleteContentForward" && res.out === before && caret < text.length) {
      text = text.slice(0, caret) + text.slice(caret + 1);
      res = maskPick(masks, text, caret);
    }
    if (res.out === input.value) return;
    input.value = res.out;
    input.setSelectionRange(res.pos, res.pos);
  });
}

UI.kind("input", {
  leaf: true,
  create(node) {
    const p = node.p;
    const box = UI.h("div", "ui-input");
    const input = UI.h("input", "ui-input-control");
    input.type = p.type || "text";
    input.value = p.value ?? "";
    input.placeholder = p.placeholder || "";
    input.disabled = !!p.disabled;
    input.readOnly = !!p.readonly;
    if (p.max_length) input.maxLength = p.max_length;
    if (p.autocomplete) input.autocomplete = p.autocomplete;
    if (p.icon) box.append(UI.icon(p.icon));
    box.append(input);
    const wrap = UI.field(node, input);
    wrap.replaceChild(box, input);
    box.append(input);
    if (p.mask) maskInput(input, p.mask);
    const out = typing(input, node, (v) => UI.emit(wrap._node.id, "change", v));
    input._typing = out;
    input._sync = inputExtras(box, input, p, out);
    input.addEventListener("input", out.schedule);
    input.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter" || ev.isComposing) return;
      out.flush();
      UI.emit(wrap._node.id, "submit", input.value);
    });
    return wrap;
  },
  update(el, prop, value, node) {
    const input = el._control;
    if (prop === "value") {
      const pending = input._typing.pending(); // digitando: o patch é de um valor antigo
      if (!pending && !input._typing.isEcho(value ?? "")) {
        if (input.value !== (value ?? "") && value !== input._sent) input.value = value ?? "";
        input._sent = undefined;
      }
      input._sync();
    } else if (prop === "placeholder") input.placeholder = value || "";
    else if (prop === "disabled") {
      input.disabled = !!value;
      input._sync();
    } else if (prop === "readonly") {
      input.readOnly = !!value;
      input._sync();
    } else if (prop === "max_length") {
      if (value) input.maxLength = value;
      else input.removeAttribute("maxlength");
    } else if (prop === "autocomplete") input.autocomplete = value || "";
    else if (prop === "debounce") return true;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

UI.kind("switch", {
  leaf: true,
  create(node) {
    const p = node.p;
    const wrap = UI.h("label", "ui-switch-row");
    const btn = UI.h("button", "ui-switch");
    btn.type = "button";
    btn.setAttribute("role", "switch");
    btn.setAttribute("aria-checked", String(!!p.checked));
    btn.disabled = !!p.disabled;
    if (p.aria_label) btn.setAttribute("aria-label", p.aria_label);
    btn.append(UI.h("span", "ui-switch-thumb"));
    // manda o valor novo, não "inverta": dois cliques rápidos terminam iguais à tela
    btn.addEventListener("click", () => {
      const next = btn.getAttribute("aria-checked") !== "true";
      btn.setAttribute("aria-checked", String(next));
      UI.emit(wrap._node.id, "change", next);
    });
    if (p.description) {
      // linha de ajuste: título e descrição à esquerda, o switch à direita
      wrap.classList.add("setting");
      const text = UI.h("span", "ui-switch-text");
      if (p.label) text.append(UI.h("span", "ui-switch-label", p.label));
      const desc = UI.h("span", "ui-switch-desc");
      UI.rich(desc, p.description, p.description_html);
      text.append(desc);
      wrap.append(text, btn);
    } else {
      wrap.append(btn);
      if (p.label) wrap.append(UI.h("span", "ui-switch-label", p.label));
    }
    wrap._control = btn;
    return wrap;
  },
  update(el, prop, value) {
    if (prop === "checked") el._control.setAttribute("aria-checked", String(!!value));
    else if (prop === "disabled") el._control.disabled = !!value;
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- helpers dos controles novos

const formSame = (a, b) => a === b || (Number.isNaN(a) && Number.isNaN(b));

/** Envolve um input com a caixa `.ui-input` e o rótulo/ajuda do `UI.field`. */
function formBox(node, control, extra = "") {
  const box = UI.h("div", `ui-input${extra ? ` ${extra}` : ""}`);
  box.append(control);
  const wrap = UI.field(node, control);
  wrap.replaceChild(box, control);
  box.append(control);
  return wrap;
}

/** Caixa para controles que não são um `<input>` (grupos, sliders, botões). */
function _formGroup(node, control) {
  const wrap = UI.h("div", "ui-field");
  if (node.p.label) {
    wrap.append(UI.label(node.p));
    if (!control.getAttribute("aria-label") && !control.getAttribute("aria-labelledby")) {
      control.setAttribute("aria-label", node.p.label);
    }
  }
  wrap.append(control);
  const help = UI.h("p", "ui-field-help");
  help.hidden = true;
  wrap.append(help);
  wrap._control = control;
  if (node.p.description || node.p.error) UI.fieldHelp(wrap, node.p);
  return wrap;
}

// ---------------------------------------------------------------- textarea, number, checkbox

UI.kind("textarea", {
  leaf: true,
  create(node) {
    const p = node.p;
    const ta = UI.h("textarea", "ui-input-control ui-textarea");
    ta.rows = p.rows || 3;
    ta.value = p.value ?? "";
    ta.placeholder = p.placeholder || "";
    ta.disabled = !!p.disabled;
    const wrap = formBox(node, ta, "ui-textarea-box");
    const grow = () => {
      if (!node.p.auto_grow) return;
      ta.style.height = "auto";
      ta.style.height = `${ta.scrollHeight}px`;
    };
    if (p.auto_grow) {
      ta.classList.add("auto-grow");
      queueMicrotask(grow);
    }
    const out = typing(ta, node, (v) => UI.emit(wrap._node.id, "change", v));
    ta._typing = out;
    ta.addEventListener("input", () => {
      grow();
      out.schedule();
    });
    return wrap;
  },
  update(el, prop, value, node) {
    const ta = el._control;
    if (prop === "value") {
      if (ta._typing.pending()) return true; // digitando: o patch é de um valor antigo
      const text = value ?? "";
      if (ta._typing.isEcho(text)) return true;
      if (ta.value !== text && text !== ta._sent) ta.value = text;
      ta._sent = undefined;
    } else if (prop === "placeholder") ta.placeholder = value || "";
    else if (prop === "rows") ta.rows = value || 3;
    else if (prop === "debounce") return true;
    else if (prop === "disabled") ta.disabled = !!value;
    else if (prop === "auto_grow") {
      ta.classList.toggle("auto-grow", !!value);
      ta.style.height = "";
      if (value) {
        ta.style.height = "auto";
        ta.style.height = `${ta.scrollHeight}px`;
      }
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

function formNumberOut(value, p) {
  let v = value;
  if (p.min != null) v = Math.max(v, p.min);
  if (p.max != null) v = Math.min(v, p.max);
  const step = p.step ?? 1;
  const integer = Number.isInteger(step) && Number.isInteger(p.min ?? 0) && Number.isInteger(p.max ?? 0);
  return integer ? Math.round(v) : v;
}

UI.kind("number", {
  leaf: true,
  create(node) {
    const p = node.p;
    const input = UI.h("input", "ui-input-control");
    input.type = "number";
    if (p.min != null) input.min = String(p.min);
    if (p.max != null) input.max = String(p.max);
    if (p.step != null) input.step = String(p.step);
    input.value = p.value ?? "";
    input.placeholder = p.placeholder || "";
    input.disabled = !!p.disabled;
    const wrap = formBox(node, input);
    let timer = null;
    input.addEventListener("input", () => {
      const raw = input.valueAsNumber;
      if (!Number.isFinite(raw)) return;
      const out = formNumberOut(raw, node.p);
      input._sent = String(out);
      clearTimeout(timer);
      timer = setTimeout(() => UI.emit(wrap._node.id, "change", out), INPUT_DEBOUNCE_MS);
    });
    return wrap;
  },
  update(el, prop, value, node) {
    const input = el._control;
    if (prop === "value") {
      const text = value == null ? "" : String(value);
      if (input.value !== text && text !== input._sent) input.value = text;
      input._sent = undefined;
    } else if (prop === "min" || prop === "max" || prop === "step") {
      if (value == null) input.removeAttribute(prop);
      else input.setAttribute(prop, String(value));
    } else if (prop === "placeholder") input.placeholder = value || "";
    else if (prop === "disabled") input.disabled = !!value;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

UI.kind("checkbox", {
  leaf: true,
  create(node) {
    const p = node.p;
    const wrap = UI.h("div", "ui-field");
    const row = UI.h("label", "ui-checkbox-row");
    const input = UI.h("input", "ui-checkbox");
    input.type = "checkbox";
    input.id = `ui-control-${node.id}`;
    input.checked = !!p.checked;
    input.indeterminate = !!p.indeterminate;
    if (p.indeterminate) input.setAttribute("aria-checked", "mixed");
    input.disabled = !!p.disabled;
    const text = UI.h("span", "ui-checkbox-label", p.label || "");
    text.hidden = !p.label;
    row.append(input, text);
    wrap.append(row);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = input;
    wrap._label = text;
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    input.addEventListener("change", () => {
      input.indeterminate = false;
      input.removeAttribute("aria-checked");
      UI.emit(wrap._node.id, "change", input.checked);
    });
    return wrap;
  },
  update(el, prop, value, node) {
    const input = el._control;
    if (prop === "checked") {
      input.checked = !!value;
      if (value) {
        input.indeterminate = false;
        input.removeAttribute("aria-checked");
      }
    } else if (prop === "indeterminate") {
      input.indeterminate = !!value;
      if (value) input.setAttribute("aria-checked", "mixed");
      else if (input.getAttribute("aria-checked") === "mixed") input.removeAttribute("aria-checked");
    } else if (prop === "label") {
      el._label.textContent = value || "";
      el._label.hidden = !value;
    } else if (prop === "disabled") input.disabled = !!value;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- radio, slider, toggle

UI.kind("radiogroup", {
  leaf: true,
  create(node) {
    const p = node.p;
    const wrap = UI.h("div", "ui-field");
    if (p.label) wrap.append(UI.label(p));
    const group = UI.h("div", "ui-radiogroup");
    group.setAttribute("role", "radiogroup");
    group.classList.toggle("horizontal", p.orientation === "horizontal");
    if (p.orientation === "horizontal") group.setAttribute("aria-orientation", "horizontal");
    if (p.label) group.setAttribute("aria-label", p.label);
    if (p.disabled) group.setAttribute("aria-disabled", "true");
    const name = `ui-radio-${node.id}`;
    const st = { value: p.value };
    const inputs = [];
    const sync = () => {
      const any = inputs.some((_input, i) => formSame(p.options[i].value, st.value));
      inputs.forEach((input, i) => {
        const on = formSame(p.options[i].value, st.value);
        input.checked = on;
        input.tabIndex = on || (!any && i === 0) ? 0 : -1;
      });
    };
    p.options.forEach((opt, i) => {
      const row = UI.h("label", "ui-radio-row");
      const input = UI.h("input", "ui-radio");
      input.type = "radio";
      input.name = name;
      input.value = String(i);
      input.disabled = !!p.disabled;
      input.addEventListener("change", () => {
        st.value = p.options[i].value;
        sync();
        UI.emit(wrap._node.id, "change", st.value);
      });
      inputs.push(input);
      if (!opt.description) row.append(input, UI.h("span", "ui-radio-label", opt.label));
      else {
        row.classList.add("with-desc");
        const text = UI.h("span", "ui-radio-text");
        text.append(UI.h("span", "ui-radio-label", opt.label), UI.h("span", "ui-radio-desc", opt.description));
        row.append(input, text);
      }
      group.append(row);
    });
    sync();
    group.addEventListener("keydown", (ev) => {
      if (p.disabled) return;
      const dir = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[ev.key];
      if (!dir) return;
      const cur = inputs.indexOf(document.activeElement);
      if (cur < 0) return;
      ev.preventDefault();
      const next = (cur + dir + inputs.length) % inputs.length;
      inputs[next].focus();
      if (!inputs[next].checked) inputs[next].click();
    });
    wrap.append(group);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = group;
    wrap._radio = { state: st, sync, inputs };
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    return wrap;
  },
  update(el, prop, value, node) {
    const r = el._radio;
    if (prop === "value") {
      r.state.value = value;
      r.sync();
    } else if (prop === "disabled") {
      for (const input of r.inputs) input.disabled = !!value;
      if (value) el._control.setAttribute("aria-disabled", "true");
      else el._control.removeAttribute("aria-disabled");
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

UI.kind("slider", {
  leaf: true,
  create(node) {
    const p = node.p;
    const wrap = UI.h("div", "ui-field ui-slider-field");
    if (p.label) wrap.append(UI.label(p));
    const box = UI.h("div", "ui-slider");
    const span = Array.isArray(p.value);
    if (span) box.classList.add("range");
    if (p.orientation === "vertical") box.classList.add("vertical");
    const bubbles = []; // show_value: um balão por cursor, visível enquanto arrasta ou foca
    const min = p.min ?? 0;
    const max = p.max ?? 100;
    const step = p.step ?? 1;
    const cur = (span ? p.value : [p.value ?? min]).map(Number);
    const out = UI.h("span", "ui-slider-value");
    const track = UI.h("div", "ui-slider-track");
    const inputs = [];
    // a faixa preenchida vai de --lo a --hi, em % do trilho
    const show = () => {
      out.textContent = span ? `${cur[0]} – ${cur[1]}` : String(cur[0]);
      const lo = Number(inputs[0].min);
      const range = Number(inputs[0].max) - lo || 1;
      const frac = (v) => Math.min(1, Math.max(0, (v - lo) / range));
      const pct = (v) => `${frac(v) * 100}%`;
      track.style.setProperty("--lo", span ? pct(cur[0]) : "0%");
      track.style.setProperty("--hi", pct(span ? cur[1] : cur[0]));
      bubbles.forEach((bubble, i) => {
        bubble.textContent = String(cur[i]);
        bubble.style.setProperty("--at", String(frac(cur[i])));
      });
    };
    for (let i = 0; i < (span ? 2 : 1); i++) {
      const input = UI.h("input", "ui-slider-input");
      input.type = "range";
      input.min = String(min);
      input.max = String(max);
      input.step = String(step);
      input.value = String(cur[i]);
      input.disabled = !!p.disabled;
      const side = span ? (i === 0 ? "mínimo" : "máximo") : "";
      input.setAttribute("aria-label", p.label ? `${p.label}${side ? ` (${side})` : ""}` : side || "valor");
      input.addEventListener("input", () => {
        let v = Number(input.value);
        if (span) {
          // o cursor de baixo não passa do de cima, e vice-versa
          v = i === 0 ? Math.min(v, cur[1]) : Math.max(v, cur[0]);
          input.value = String(v);
          cur[i] = v;
        } else cur[0] = v;
        show();
        UI.emit(wrap._node.id, "input", span ? cur.slice() : cur[0]);
      });
      inputs.push(input);
      track.append(input);
      if (p.show_value) {
        const bubble = UI.h("span", "ui-slider-bubble");
        bubble.setAttribute("aria-hidden", "true");
        bubbles.push(bubble);
        track.append(bubble);
      }
    }
    box.classList.toggle("bubbles", !!p.show_value);
    box.append(track, out);
    show();
    wrap.append(box);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = inputs[0];
    wrap._slider = { span, cur, inputs, show };
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    return wrap;
  },
  update(el, prop, value, node) {
    const s = el._slider;
    if (prop === "value") {
      const isSpan = Array.isArray(value);
      if (isSpan !== s.span) return false;
      const next = (isSpan ? value : [value ?? 0]).map(Number);
      for (let i = 0; i < s.inputs.length; i++) {
        if (s.cur[i] !== next[i]) {
          s.cur[i] = next[i];
          s.inputs[i].value = String(next[i]);
        }
      }
      s.show();
    } else if (prop === "disabled") {
      for (const input of s.inputs) input.disabled = !!value;
    } else if (prop === "min" || prop === "max" || prop === "step") {
      for (const input of s.inputs) input.setAttribute(prop, String(value));
      s.show();
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

function formToggleContent(el, p) {
  el.replaceChildren();
  if (p.icon) el.append(UI.icon(p.icon));
  if (p.label) el.append(UI.h("span", "", p.label));
  el.setAttribute("aria-label", p.label || p.tooltip || "alternar");
}

UI.kind("toggle", {
  leaf: true,
  create(node) {
    const p = node.p;
    const btn = UI.h("button", "ui-toggle");
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(!!p.pressed));
    btn.disabled = !!p.disabled;
    formToggleContent(btn, p);
    btn.addEventListener("click", () => {
      const next = btn.getAttribute("aria-pressed") !== "true";
      btn.setAttribute("aria-pressed", String(next));
      UI.emit(btn._node.id, "change", next);
    });
    return btn;
  },
  update(el, prop, value, node) {
    if (prop === "pressed") el.setAttribute("aria-pressed", String(!!value));
    else if (prop === "disabled") el.disabled = !!value;
    else if (prop === "label" || prop === "icon") formToggleContent(el, node.p);
    else return false;
    return true;
  },
});

/** Foco com setas, como o shadcn: Tab entra no grupo numa parada só; ←/→ andam, Home/End vão às pontas. */
function rovingFocus(group, buttons) {
  const live = () => buttons.filter((b) => !b.disabled);
  const stop = (btn) => {
    for (const b of buttons) b.tabIndex = b === btn ? 0 : -1;
  };
  const home = () => buttons.find((b) => b.getAttribute("aria-pressed") === "true" && !b.disabled) || live()[0];
  stop(home());
  group.addEventListener("focusin", (ev) => {
    if (buttons.includes(ev.target)) stop(ev.target);
  });
  group.addEventListener("keydown", (ev) => {
    const items = live();
    const at = items.indexOf(document.activeElement);
    const next = {
      ArrowRight: at + 1,
      ArrowDown: at + 1,
      ArrowLeft: at - 1,
      ArrowUp: at - 1,
      Home: 0,
      End: items.length - 1,
    }[ev.key];
    if (at < 0 || next === undefined || !items.length) return;
    ev.preventDefault();
    items[(next + items.length) % items.length].focus();
  });
}

UI.kind("togglegroup", {
  leaf: true,
  create(node) {
    const p = node.p;
    const wrap = UI.h("div", "ui-field");
    if (p.label) wrap.append(UI.label(p));
    const group = UI.h("div", "ui-togglegroup");
    group.setAttribute("role", "group");
    if (p.label) group.setAttribute("aria-label", p.label);
    const multi = !!p.multi;
    const st = { value: p.value };
    const buttons = [];
    const sync = () => {
      buttons.forEach((btn, i) => {
        const v = p.options[i].value;
        const on = multi
          ? Array.isArray(st.value) && st.value.some((item) => formSame(item, v))
          : formSame(st.value, v);
        btn.setAttribute("aria-pressed", String(on));
      });
    };
    p.options.forEach((opt, _i) => {
      const btn = UI.h("button", "ui-toggle");
      btn.type = "button";
      btn.disabled = !!p.disabled;
      if (opt.icon) btn.append(UI.icon(opt.icon));
      if (opt.label) btn.append(UI.h("span", "", opt.label));
      btn.setAttribute("aria-label", opt.label || "opção");
      btn.addEventListener("click", () => {
        if (multi) {
          const cur = Array.isArray(st.value) ? [...st.value] : [];
          const at = cur.findIndex((item) => formSame(item, opt.value));
          if (at >= 0) cur.splice(at, 1);
          else cur.push(opt.value);
          st.value = cur;
          sync();
          UI.emit(wrap._node.id, "change", cur.slice());
        } else {
          const same = formSame(st.value, opt.value);
          if (same && p.required) return; // valor obrigatório: a opção ativa não desmarca
          st.value = same ? null : opt.value;
          sync();
          UI.emit(wrap._node.id, "change", st.value);
        }
      });
      buttons.push(btn);
      group.append(btn);
    });
    sync();
    rovingFocus(group, buttons);
    wrap.append(group);
    wrap._control = group;
    wrap._group = { state: st, sync, buttons };
    return wrap;
  },
  update(el, prop, value, _node) {
    const g = el._group;
    if (prop === "value") {
      g.state.value = value;
      g.sync();
    } else if (prop === "disabled") {
      for (const btn of g.buttons) btn.disabled = !!value;
    } else return false;
    return true;
  },
});

UI.kind("form", {
  create() {
    const el = UI.h("form", "ui-form");
    el.noValidate = true;
    el.addEventListener("submit", (ev) => {
      ev.preventDefault();
      UI.emit(el._node.id, "submit");
    });
    return el;
  },
});

// ---- src/kinds/graph-sim.js
// Graph, parte 1: simulação de forças (repulsão por grade espacial, mola, centro, amortecimento).
// Sem DOM: recebe o número de nós e os pares de índices, e mexe em x/y. Usada por graph.js via UI.graph.

const GRAPH_CUTOFF = 110; // px do mundo: além disto dois nós não se repelem (e a grade usa este lado)
const GRAPH_REPULSION = 1400; // força de repulsão a 1px de distância (cai com o quadrado)
const GRAPH_LINK_LEN = 90; // px de repouso da mola de uma aresta
const GRAPH_LINK_K = 0.08; // rigidez da mola
const GRAPH_CENTER_K = 0.015; // puxão para o centro
const GRAPH_DAMPING = 0.78; // fração da velocidade que sobra a cada passo
const GRAPH_ALPHA_DECAY = 0.985; // o "calor" cai assim a cada passo
const GRAPH_ALPHA_MIN = 0.01; // abaixo disto a simulação para
const GRAPH_SPIRAL = 22; // px entre os nós da posição inicial em espiral
const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));
const GRAPH_CELL_KEY = 100003;

function graphCreate(n, links, old) {
  const sim = {
    n,
    links,
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
    fixed: new Uint8Array(n),
    next: new Int32Array(n),
    alpha: 1,
  };
  for (let i = 0; i < n; i++) {
    const r = GRAPH_SPIRAL * Math.sqrt(i + 0.5);
    sim.x[i] = old?.[i]?.x ?? r * Math.cos(i * GOLDEN_ANGLE);
    sim.y[i] = old?.[i]?.y ?? r * Math.sin(i * GOLDEN_ANGLE);
  }
  return sim;
}

/** Repulsão só entre nós de células vizinhas (lado = GRAPH_CUTOFF): custo ~ n em vez de n². */
function graphRepel(sim) {
  const { n, x, y, vx, vy, next } = sim;
  const head = new Map();
  const cell = (v) => Math.floor(v / GRAPH_CUTOFF);
  for (let i = 0; i < n; i++) {
    const key = cell(x[i]) * GRAPH_CELL_KEY + cell(y[i]);
    next[i] = head.get(key) ?? -1;
    head.set(key, i);
  }
  const cut2 = GRAPH_CUTOFF * GRAPH_CUTOFF;
  for (let i = 0; i < n; i++) {
    const cx = cell(x[i]);
    const cy = cell(y[i]);
    for (let gx = cx - 1; gx <= cx + 1; gx++)
      for (let gy = cy - 1; gy <= cy + 1; gy++)
        for (let j = head.get(gx * GRAPH_CELL_KEY + gy) ?? -1; j >= 0; j = next[j]) {
          if (j <= i) continue; // cada par uma vez; a força vale para os dois lados
          let dx = x[i] - x[j];
          let dy = y[i] - y[j];
          let d2 = dx * dx + dy * dy;
          if (d2 >= cut2) continue;
          if (d2 < 0.01) {
            dx = (i - j) * 0.01;
            dy = 0.01;
            d2 = dx * dx + dy * dy;
          }
          const f = (GRAPH_REPULSION * sim.alpha) / (d2 * Math.sqrt(d2));
          vx[i] += dx * f;
          vy[i] += dy * f;
          vx[j] -= dx * f;
          vy[j] -= dy * f;
        }
  }
}

function graphStep(sim) {
  const { n, x, y, vx, vy, fixed, links, alpha } = sim;
  graphRepel(sim);
  for (let l = 0; l < links.length; l++) {
    const [a, b] = links[l];
    const dx = x[b] - x[a];
    const dy = y[b] - y[a];
    const d = Math.hypot(dx, dy) || 0.01;
    const f = ((d - GRAPH_LINK_LEN) * GRAPH_LINK_K * alpha) / d;
    vx[a] += dx * f;
    vy[a] += dy * f;
    vx[b] -= dx * f;
    vy[b] -= dy * f;
  }
  for (let i = 0; i < n; i++) {
    vx[i] -= x[i] * GRAPH_CENTER_K * alpha;
    vy[i] -= y[i] * GRAPH_CENTER_K * alpha;
    if (fixed[i]) {
      vx[i] = 0;
      vy[i] = 0;
      continue;
    }
    vx[i] *= GRAPH_DAMPING;
    vy[i] *= GRAPH_DAMPING;
    x[i] += vx[i];
    y[i] += vy[i];
  }
  sim.alpha *= GRAPH_ALPHA_DECAY;
  return sim.alpha > GRAPH_ALPHA_MIN;
}

/** Roda passos até esfriar ou acabar o tempo (ms); devolve true se ainda está quente. */
function graphRun(sim, ms) {
  const end = performance.now() + ms;
  let hot = true;
  while (hot && performance.now() < end) hot = graphStep(sim);
  return hot;
}

UI.graph = Object.assign(UI.graph || {}, {
  create: graphCreate,
  step: graphStep,
  run: graphRun,
  min: GRAPH_ALPHA_MIN,
});

// ---- src/kinds/graph.js
// Graph: grafo de notas ligadas em <canvas>. Simulação de forças em graph-sim.js (UI.graph); pan e zoom em canvas-view.js.

const GRAPH_RADIUS = 5; // px do mundo de um nó de size 1
const GRAPH_LABEL_K = 0.8; // abaixo deste zoom os rótulos somem
const GRAPH_FONT_PX = 12;
const GRAPH_HIT_PAD = 4; // px da tela de folga ao acertar um nó
const GRAPH_DRAG_MIN = 3; // px antes de um clique virar arrasto
const GRAPH_REHEAT = 0.3; // calor ao arrastar um nó
const GRAPH_SETTLE_MS = 250; // tempo máximo dos passos de uma vez (montagem e movimento reduzido)
const GRAPH_FIT_MAX_K = 1.6; // zoom máximo ao ajustar à tela
const GRAPH_DIM = 0.14; // opacidade do que não é vizinho do nó sob o ponteiro
const GRAPH_REFIT_EVERY = 12; // quadros entre reajustes enquanto o usuário não mexeu na vista
const GRAPH_PALETTE = ["--chart-1", "--chart-2", "--chart-3", "--chart-4", "--chart-5"];
const GRAPH_TOKENS = ["--foreground", "--muted-foreground", "--background", "--primary", "--ring"];
const graphCalm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

function graphReadColors(el) {
  const css = getComputedStyle(el);
  const read = (name) => css.getPropertyValue(name).trim() || "gray";
  el._c = Object.fromEntries(GRAPH_TOKENS.map((t) => [t, read(t)]));
  el._palette = GRAPH_PALETTE.map(read);
  el._font = `${GRAPH_FONT_PX}px ${css.fontFamily}`;
}

// ---------------------------------------------------------------- dados

function graphLoad(el) {
  const p = el._node.p;
  const old = el._ids && new Map(el._ids.map((id, i) => [id, { x: el._sim.x[i], y: el._sim.y[i] }]));
  el._data = p.nodes;
  el._ids = p.nodes.map((n) => n.id);
  el._idx = new Map(el._ids.map((id, i) => [id, i]));
  el._adj = p.nodes.map(() => []);
  for (const [a, b] of p.links) {
    el._adj[a].push(b);
    el._adj[b].push(a);
  }
  const groups = [...new Set(p.nodes.map((n) => n.group).filter(Boolean))];
  el._color = p.nodes.map((n) => (n.group ? groups.indexOf(n.group) % GRAPH_PALETTE.length : -1));
  el._r = p.nodes.map((n) => GRAPH_RADIUS * Math.sqrt(n.size));
  el._sim = UI.graph.create(p.nodes.length, p.links, old && p.nodes.map((n) => old.get(n.id)));
  el._hover = -1;
  el._sel = p.selected == null ? -1 : (el._idx.get(p.selected) ?? -1);
  el._focus = Math.min(el._focus ?? -1, p.nodes.length - 1);
  graphList(el);
}

function graphList(el) {
  const items = el._data.map((n, i) => {
    const li = UI.h("li", "ui-graph-item", `${n.label}, ${el._adj[i].length} ligações`);
    li.id = `${el._uid}-${i}`;
    li.setAttribute("role", "option");
    li.setAttribute("aria-selected", String(i === el._sel));
    return li;
  });
  el._list.replaceChildren(...items);
  graphActive(el);
}

function graphActive(el) {
  if (el._focus >= 0) el._list.setAttribute("aria-activedescendant", `${el._uid}-${el._focus}`);
  else el._list.removeAttribute("aria-activedescendant");
}

// ---------------------------------------------------------------- desenho

const graphWorld = (el, ev) => {
  const r = el._canvas.getBoundingClientRect();
  return { x: (ev.clientX - r.left - el._v.x) / el._v.k, y: (ev.clientY - r.top - el._v.y) / el._v.k };
};

function graphNodeAt(el, ev) {
  const w = graphWorld(el, ev);
  const { x, y } = el._sim;
  for (let i = el._sim.n - 1; i >= 0; i--) {
    const reach = el._r[i] + GRAPH_HIT_PAD / el._v.k;
    if ((x[i] - w.x) ** 2 + (y[i] - w.y) ** 2 <= reach * reach) return i;
  }
  return -1;
}

function graphLit(el) {
  const listFocused = document.activeElement === el._list;
  const at = el._hover >= 0 ? el._hover : listFocused ? el._focus : -1;
  return at >= 0 ? new Set([at, ...el._adj[at]]) : null;
}

function graphEdges(el, lit, at) {
  const { ctx, _c: c, _sim: sim } = el;
  ctx.lineWidth = 1 / el._v.k;
  for (const strong of [false, true]) {
    ctx.beginPath();
    for (const [a, b] of sim.links) {
      if (lit && (a === at || b === at) !== strong) continue;
      if (!lit && strong) continue;
      ctx.moveTo(sim.x[a], sim.y[a]);
      ctx.lineTo(sim.x[b], sim.y[b]);
    }
    ctx.strokeStyle = strong ? c["--foreground"] : c["--muted-foreground"];
    ctx.globalAlpha = strong ? 0.85 : lit ? GRAPH_DIM * 0.6 : 0.4;
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

function graphNodes(el, lit) {
  const { ctx, _c: c, _sim: sim, _v: v } = el;
  const listFocused = document.activeElement === el._list;
  for (let i = 0; i < sim.n; i++) {
    const r = Math.max(el._r[i], 2 / v.k);
    ctx.globalAlpha = lit && !lit.has(i) ? GRAPH_DIM : 1;
    ctx.beginPath();
    ctx.arc(sim.x[i], sim.y[i], r, 0, 2 * Math.PI);
    ctx.fillStyle = el._color[i] < 0 ? c["--muted-foreground"] : el._palette[el._color[i]];
    ctx.fill();
    const ring = i === el._sel ? c["--primary"] : listFocused && i === el._focus ? c["--ring"] : null;
    if (ring || i === el._hover) {
      ctx.lineWidth = 2 / v.k;
      ctx.strokeStyle = ring || c["--foreground"];
      ctx.beginPath();
      ctx.arc(sim.x[i], sim.y[i], r + 3 / v.k, 0, 2 * Math.PI);
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
}

function graphLabels(el, lit) {
  const { ctx, _c: c, _sim: sim, _v: v } = el;
  const always = new Set([el._hover, el._sel, document.activeElement === el._list ? el._focus : -1]);
  const crowd = el._node.p.labels && v.k >= GRAPH_LABEL_K;
  ctx.font = el._font;
  ctx.textAlign = "center";
  ctx.lineWidth = 3;
  ctx.lineJoin = "round";
  for (let i = 0; i < sim.n; i++) {
    if (!(always.has(i) || (crowd && (!lit || lit.has(i))))) continue;
    const sx = sim.x[i] * v.k + v.x;
    const sy = sim.y[i] * v.k + v.y + el._r[i] * v.k + GRAPH_FONT_PX;
    if (sx < 0 || sy < 0 || sx > el._w || sy > el._h + GRAPH_FONT_PX) continue;
    ctx.globalAlpha = lit && !lit.has(i) ? GRAPH_DIM : 1;
    ctx.strokeStyle = c["--background"];
    ctx.strokeText(el._data[i].label, sx, sy);
    ctx.fillStyle = c["--foreground"];
    ctx.fillText(el._data[i].label, sx, sy);
  }
  ctx.globalAlpha = 1;
}

function graphDraw(el) {
  const { ctx, _v: v, _dpr: dpr } = el;
  const lit = graphLit(el);
  const at = el._hover >= 0 ? el._hover : document.activeElement === el._list ? el._focus : -1;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, el._w, el._h);
  ctx.setTransform(dpr * v.k, 0, 0, dpr * v.k, dpr * v.x, dpr * v.y);
  graphEdges(el, lit, at);
  graphNodes(el, lit);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  graphLabels(el, lit);
}

// ---------------------------------------------------------------- laço

function graphFit(el) {
  const { x, y, n } = el._sim;
  if (!n || !el._w) return;
  const box = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  for (let i = 0; i < n; i++) {
    box.x0 = Math.min(box.x0, x[i]);
    box.y0 = Math.min(box.y0, y[i]);
    box.x1 = Math.max(box.x1, x[i]);
    box.y1 = Math.max(box.y1, y[i]);
  }
  UI.viewport.fit(el._v, box, el._w, el._h, GRAPH_FIT_MAX_K);
}

function graphFrame(el) {
  el._raf = 0;
  if (!el.isConnected) return;
  if (el._visible && el._sim.alpha > UI.graph.min) {
    el._hot = UI.graph.step(el._sim); // um passo por quadro: esfria em ~5 s
    el._frames = (el._frames || 0) + 1;
    if (!el._touched && (!el._hot || el._frames % GRAPH_REFIT_EVERY === 0)) graphFit(el);
  }
  graphDraw(el);
  if (el._visible && el._sim.alpha > UI.graph.min) graphSchedule(el);
}

function graphSchedule(el) {
  if (!el._raf) el._raf = requestAnimationFrame(() => graphFrame(el));
}

/** Esquenta a simulação (com movimento reduzido, resolve tudo de uma vez e desenha só o resultado). */
function graphKick(el, alpha = 1) {
  el._sim.alpha = Math.max(el._sim.alpha, alpha);
  if (graphCalm()) {
    UI.graph.run(el._sim, GRAPH_SETTLE_MS);
    if (!el._touched) graphFit(el);
  }
  graphSchedule(el);
}

function graphResize(el) {
  const r = el._canvas.getBoundingClientRect();
  el._dpr = window.devicePixelRatio || 1;
  el._w = Math.round(r.width);
  el._h = Math.round(r.height);
  el._canvas.width = Math.round(el._w * el._dpr);
  el._canvas.height = Math.round(el._h * el._dpr);
  if (!el._touched) graphFit(el);
  graphSchedule(el);
}

// ---------------------------------------------------------------- ponteiro

function graphSelect(el, i) {
  el._sel = i;
  el._focus = i;
  graphActive(el);
  for (const [k, li] of [...el._list.children].entries()) li.setAttribute("aria-selected", String(k === i));
  graphSchedule(el);
  if (i >= 0) UI.emit(el._node.id, "select", el._ids[i]);
}

function graphDragNode(el, i, ev) {
  const start = graphWorld(el, ev);
  const sim = el._sim;
  const from = { x: sim.x[i], y: sim.y[i] };
  let moved = false;
  sim.fixed[i] = 1;
  UI.viewport.track(
    ev,
    (e, dx, dy) => {
      moved ||= Math.hypot(dx, dy) > GRAPH_DRAG_MIN;
      if (!moved) return;
      const w = graphWorld(el, e);
      sim.x[i] = from.x + w.x - start.x;
      sim.y[i] = from.y + w.y - start.y;
      graphKick(el, GRAPH_REHEAT);
    },
    () => {
      sim.fixed[i] = 0;
      if (!moved) graphSelect(el, i);
      else graphKick(el, GRAPH_REHEAT);
    },
  );
}

function graphPan(el, ev) {
  const v0 = { ...el._v };
  el._canvas.classList.add("panning");
  UI.viewport.track(
    ev,
    (_e, dx, dy) => {
      el._touched = true;
      el._v.x = v0.x + dx;
      el._v.y = v0.y + dy;
      graphDraw(el);
    },
    () => el._canvas.classList.remove("panning"),
  );
}

function graphHover(el, ev) {
  const i = ev.type === "pointerleave" ? -1 : graphNodeAt(el, ev);
  if (i === el._hover) return;
  el._hover = i;
  el._canvas.classList.toggle("over", i >= 0);
  graphSchedule(el);
}

// ---------------------------------------------------------------- teclado

function graphKey(el, ev) {
  const n = el._sim.n;
  const move = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[ev.key];
  if (move !== undefined && n) el._focus = Math.max(0, Math.min(n - 1, el._focus < 0 ? 0 : el._focus + move));
  else if (ev.key === "Home") el._focus = 0;
  else if (ev.key === "End") el._focus = n - 1;
  else if (ev.key === "Enter" && el._focus >= 0) graphSelect(el, el._focus);
  else return;
  ev.preventDefault();
  graphActive(el);
  graphReveal(el);
  graphSchedule(el);
}

/** Anda com a vista se o nó focado saiu da tela. */
function graphReveal(el) {
  const i = el._focus;
  if (i < 0) return;
  const sx = el._sim.x[i] * el._v.k + el._v.x;
  const sy = el._sim.y[i] * el._v.k + el._v.y;
  if (sx >= 0 && sy >= 0 && sx <= el._w && sy <= el._h) return;
  el._touched = true;
  el._v.x = el._w / 2 - el._sim.x[i] * el._v.k;
  el._v.y = el._h / 2 - el._sim.y[i] * el._v.k;
}

// ---------------------------------------------------------------- montagem

function graphWatch(el) {
  // os observadores só começam depois de o elemento entrar na página (antes, o primeiro aviso vem errado)
  new ResizeObserver(() => {
    if (!el._watching) {
      el._watching = true;
      new IntersectionObserver(([entry]) => {
        el._visible = entry.isIntersecting;
        graphSchedule(el);
      }).observe(el);
    }
    graphReadColors(el);
    graphResize(el);
  }).observe(el);
  const theme = new MutationObserver(() => {
    if (!el.isConnected) return theme.disconnect();
    graphReadColors(el);
    graphSchedule(el);
  });
  theme.observe(document.documentElement, { attributes: true, attributeFilter: ["class", "style"] });
}

let graphSeq = 0;

UI.kind("graph", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-graph");
    el._uid = `ui-graph-${++graphSeq}`;
    el._canvas = UI.h("canvas", "ui-graph-canvas");
    el._canvas.setAttribute("role", "img");
    el._canvas.setAttribute("aria-label", `${node.p.label || "Grafo de notas"}: ${node.p.nodes.length} nós`);
    el._list = UI.h("ul", "ui-graph-list");
    el._list.setAttribute("role", "listbox");
    el._list.setAttribute("aria-label", node.p.label || "Notas ligadas");
    el._list.tabIndex = 0;
    el.append(el._canvas, el._list);
    Object.assign(el, { _v: UI.viewport.make(), _w: 0, _h: 0, _dpr: 1, _visible: true, _touched: false });
    el.ctx = el._canvas.getContext("2d");
    return el;
  },
  mounted(el, node) {
    el._node = node;
    graphReadColors(el);
    graphLoad(el);
    el._canvas.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      const i = graphNodeAt(el, ev);
      if (i >= 0) graphDragNode(el, i, ev);
      else graphPan(el, ev);
    });
    for (const type of ["pointermove", "pointerleave"]) el._canvas.addEventListener(type, (ev) => graphHover(el, ev));
    el._canvas.addEventListener("dblclick", (ev) => {
      if (graphNodeAt(el, ev) >= 0) return;
      el._touched = false;
      graphFit(el);
      graphDraw(el);
    });
    el._canvas.addEventListener(
      "wheel",
      (ev) => {
        ev.preventDefault();
        el._touched = true;
        UI.viewport.wheel(ev, el._v, el._canvas.getBoundingClientRect(), true);
        graphDraw(el);
      },
      { passive: false },
    );
    el._list.addEventListener("keydown", (ev) => graphKey(el, ev));
    for (const type of ["focus", "blur"]) el._list.addEventListener(type, () => graphSchedule(el));
    graphResize(el);
    graphKick(el);
    graphWatch(el);
  },
  update(el, prop) {
    if (prop === "selected") {
      el._sel = el._node.p.selected == null ? -1 : (el._idx.get(el._node.p.selected) ?? -1);
      for (const [k, li] of [...el._list.children].entries()) li.setAttribute("aria-selected", String(k === el._sel));
    } else if (prop === "nodes" || prop === "links") {
      const p = el._node.p;
      const same =
        JSON.stringify(p.nodes) === JSON.stringify(el._data) &&
        JSON.stringify(p.links) === JSON.stringify(el._sim.links);
      if (same) return true;
      graphLoad(el);
      graphKick(el, GRAPH_REHEAT);
    } else if (prop !== "labels") return false;
    graphSchedule(el);
    return true;
  },
});

// ---- src/kinds/grid-edit.js
// DataGrid, parte 1: tipos de célula, edição no lugar, seletor de opções e área de transferência.
// A grade em si (montagem, seleção, teclado, colunas) está em grid.js.

const GRID_TONES = ["info", "success", "warning", "destructive", "secondary", "outline"];
const GRID_MAX_PASTE = 2000; // células de uma colagem; o Python recusa mais
const GRID_URL = /^(https?:\/\/\S+|mailto:\S+)$/i;
const GRID_YES = new Set(["true", "sim", "1", "x", "s", "yes"]);
const GRID_NO = new Set(["false", "não", "nao", "0", "", "n", "no"]);
const GRID_EMPTY = { text: "", url: "", checkbox: false, multi: [] };

const gridPad = (n) => String(n).padStart(2, "0");
const gridNorm = (v) => (v === "" || (Array.isArray(v) && !v.length) ? null : (v ?? null));
const gridSame = (a, b) => JSON.stringify(gridNorm(a)) === JSON.stringify(gridNorm(b));
const gridEmpty = (col) => GRID_EMPTY[col.type] ?? null;
const gridCanEdit = (el, col) => !!el._node.p.editable && col.editable !== false;

function gridDateText(iso) {
  const hit = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return hit ? `${hit[3]}/${hit[2]}/${hit[1]}` : "";
}

function gridDateIso(text) {
  const t = text.trim();
  let y;
  let m;
  let d;
  const br = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(t);
  const iso = /^(\d{4})-(\d{2})-(\d{2})$/.exec(t);
  if (br) [, d, m, y] = br;
  else if (iso) [, y, m, d] = iso;
  else return null;
  const when = new Date(Date.UTC(+y, +m - 1, +d));
  const real = when.getUTCFullYear() === +y && when.getUTCMonth() === +m - 1 && when.getUTCDate() === +d;
  return real ? `${y}-${gridPad(m)}-${gridPad(d)}` : null;
}

/** O valor como texto: o que o campo de edição mostra e o que vai para a área de transferência. */
function gridText(col, v) {
  if (v == null) return "";
  if (col.type === "number") return String(v).replace(".", ",");
  if (col.type === "checkbox") return v ? "true" : "false";
  if (col.type === "multi") return v.join(", ");
  if (col.type === "date") return gridDateText(v);
  return String(v);
}

function gridNumber(text) {
  const t = text.trim().replace(/\s/g, "");
  if (!t) return null;
  const plain = t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t;
  return /^[+-]?(\d+\.?\d*|\.\d+)$/.test(plain) ? Number(plain) : Number.NaN;
}

function gridOption(col, text) {
  const t = text.trim().toLowerCase();
  return col.options.find((o) => o.toLowerCase() === t);
}

function gridParseMulti(col, text) {
  const out = [];
  for (const part of text.split(/[,;]/)) {
    if (!part.trim()) continue;
    const opt = gridOption(col, part);
    if (opt === undefined) return null;
    if (!out.includes(opt)) out.push(opt);
  }
  return { value: out };
}

/** Texto -> `{value}` do tipo da coluna, ou `null` se não serve (o campo marca erro; a colagem pula a célula). */
function gridParse(col, text) {
  let hit;
  switch (col.type) {
    case "number": {
      const n = gridNumber(text);
      hit = Number.isNaN(n) ? null : { value: n };
      break;
    }
    case "checkbox": {
      const t = text.trim().toLowerCase();
      hit = GRID_YES.has(t) ? { value: true } : GRID_NO.has(t) ? { value: false } : null;
      break;
    }
    case "select": {
      const opt = text.trim() ? gridOption(col, text) : null;
      hit = opt === undefined ? null : { value: opt };
      break;
    }
    case "multi":
      hit = gridParseMulti(col, text);
      break;
    case "date": {
      const iso = text.trim() ? gridDateIso(text) : null;
      hit = iso === null && text.trim() ? null : { value: iso };
      break;
    }
    case "url":
      hit = !text.trim() || GRID_URL.test(text.trim()) ? { value: text.trim() } : null;
      break;
    default:
      hit = { value: text };
  }
  return hit && col.required && gridNorm(hit.value) === null ? null : hit;
}

function gridBadge(col, opt) {
  return UI.h("span", `ui-badge ${GRID_TONES[col.options.indexOf(opt) % GRID_TONES.length]}`, opt);
}

/** Desenha o valor dentro da célula, conforme o tipo. */
function gridPaint(cell, col, v) {
  const kids = [];
  if (col.type === "checkbox") {
    const wrap = UI.h("span", "ui-grid-box");
    const box = UI.h("input", "ui-checkbox");
    box.type = "checkbox";
    box.checked = !!v;
    box.tabIndex = -1;
    box.disabled = cell.hasAttribute("aria-readonly");
    box.setAttribute("aria-label", col.title);
    wrap.append(box);
    kids.push(wrap);
  } else if (col.type === "select" && v) kids.push(gridBadge(col, v));
  else if (col.type === "multi" && v?.length) kids.push(...v.map((o) => gridBadge(col, o)));
  else if (col.type === "number" && v != null) {
    kids.push(UI.h("span", "ui-grid-text", v.toLocaleString("pt-BR", { maximumFractionDigits: 10 })));
  } else if (v != null && v !== "" && col.type !== "select" && col.type !== "multi") {
    kids.push(UI.h("span", col.type === "url" ? "ui-grid-text ui-grid-link" : "ui-grid-text", gridText(col, v)));
  }
  cell.replaceChildren(...kids);
}

/** Aplica as edições `[linha, coluna, valor]` na hora e manda o Python validar; se ele não grava, `gridSettle` desfaz. */
function gridCommit(el, edits) {
  const out = [];
  for (const [r, c, value] of edits) {
    const col = el._cols[c];
    const row = el._rows[r];
    if (!gridCanEdit(el, col) || gridSame(row.v[col.key], value)) continue;
    row.v[col.key] = value;
    gridPaint(el._cells[r][c], col, value);
    out.push([row.id, col.key, value]);
  }
  if (!out.length) return;
  // o Python recusa mais de GRID_MAX_PASTE células por evento: um intervalo grande vai em lotes
  const lots = Math.ceil(out.length / GRID_MAX_PASTE);
  for (let i = 0; i < out.length; i += GRID_MAX_PASTE) UI.emit(el._node.id, "edit", out.slice(i, i + GRID_MAX_PASTE));
  if (lots > 1) gridSay(el, `${out.length} células alteradas em ${lots} lotes.`);
  gridSettle(el);
}

/** Abre o link de uma célula `url` pelo caminho dos links externos da lib (o clique em <a> que `00-core.js` trata). */
function gridOpenLink(el, r, c) {
  const href = el._rows[r].v[el._cols[c].key];
  if (typeof href !== "string" || !GRID_URL.test(href)) return;
  const a = UI.h("a");
  a.href = href;
  a.rel = "noopener";
  a.hidden = true;
  el.append(a);
  a.click();
  a.remove();
}

// ---------------------------------------------------------------- campo de edição

function gridEdit(el, r, c, seed) {
  const col = el._cols[c];
  if (el._editing || !gridCanEdit(el, col) || col.type === "checkbox") return;
  if (col.type === "select" || col.type === "multi") return gridPicker(el, r, c, seed);
  const cell = el._cells[r][c];
  const input = UI.h("input", "ui-grid-input");
  input.type = "text";
  input.value = seed ?? gridText(col, el._rows[r].v[col.key]);
  input.setAttribute("aria-label", col.title);
  if (col.type === "number") input.inputMode = "decimal";
  if (col.type === "date") input.placeholder = "dd/mm/aaaa";
  const ed = { id: el._rows[r].id, key: col.key, r, c, input };
  el._editing = ed;
  cell.classList.add("editing");
  cell.replaceChildren(input);
  if (col.type === "date" && el._node.p.calendar_icon) cell.append(gridCalButton(el, ed));
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
  input.addEventListener("keydown", (ev) => gridEditKey(el, ed, ev));
  input.addEventListener("input", () => input.removeAttribute("aria-invalid"));
  input.addEventListener("blur", () => {
    if (el._editing === ed && !ed.moving && !ed.pop && !gridFinish(el, true)) gridFinish(el, false);
  });
}

/** Fecha o campo; `save` grava o texto (devolve false e marca erro se ele não serve). */
function gridFinish(el, save) {
  const ed = el._editing;
  const col = el._cols[ed.c];
  const parsed = save ? gridParse(col, ed.input.value) : null;
  if (save && !parsed) {
    ed.input.setAttribute("aria-invalid", "true");
    return false;
  }
  el._editing = null;
  const cell = el._cells[ed.r][ed.c];
  cell.classList.remove("editing");
  gridPaint(cell, col, el._rows[ed.r].v[col.key]);
  if (parsed) gridCommit(el, [[ed.r, ed.c, parsed.value]]);
  return true;
}

function gridEditKey(el, ed, ev) {
  ev.stopPropagation();
  if (ev.key === "ArrowDown" && ed.openCal) {
    ev.preventDefault();
    return ed.openCal();
  }
  const move = { Enter: [ev.shiftKey ? -1 : 1, 0], Tab: [0, ev.shiftKey ? -1 : 1] }[ev.key];
  if (ev.key !== "Escape" && !move) return;
  ev.preventDefault();
  if (!gridFinish(el, ev.key !== "Escape")) return;
  if (move) gridMove(el, move[0], move[1], false);
  else gridFocusCur(el);
}

// ---------------------------------------------------------------- calendário da célula `date`

function gridCalButton(el, ed) {
  const b = UI.h("button", "ui-grid-cal");
  b.type = "button";
  b.tabIndex = -1;
  b.setAttribute("aria-label", "Abrir calendário");
  b.setAttribute("aria-haspopup", "dialog");
  b.append(UI.icon(el._node.p.calendar_icon, 14));
  b.addEventListener("pointerdown", (ev) => ev.preventDefault()); // o campo mantém o foco
  ed.openCal = () => gridCalendar(el, ed);
  b.addEventListener("click", ed.openCal);
  return b;
}

function gridCalendar(el, ed) {
  if (ed.pop) return ed.pop.hidePopover();
  const pop = UI.h("div", "ui-grid-picker ui-grid-calendar");
  pop.setAttribute("popover", "auto");
  pop.setAttribute("role", "dialog");
  pop.setAttribute("aria-label", "Escolher data");
  const cal = buildCalendar({
    value: gridDateIso(ed.input.value) || "",
    onPick: (iso) => {
      ed.input.value = gridDateText(iso);
      ed.pop = null;
      pop.hidePopover();
      if (el._editing === ed && !gridFinish(el, true)) gridFinish(el, false);
      gridFocusCur(el);
    },
  });
  pop.append(cal);
  pop.addEventListener("toggle", (ev) => {
    if (ev.newState !== "closed") return;
    pop.remove();
    if (ed.pop !== pop) return;
    ed.pop = null;
    if (el._editing === ed) ed.input.focus();
  });
  ed.pop = pop;
  el.append(pop);
  pop.showPopover();
  positionPanel(pop, el._cells[ed.r][ed.c], { side: "bottom", align: "start", gap: 2 });
  cal._cal.focus();
}

// ---------------------------------------------------------------- seletor de opções (select e multi)

function gridPicker(el, r, c, seed) {
  const col = el._cols[c];
  const multi = col.type === "multi";
  const pop = UI.h("div", "ui-grid-picker");
  pop.setAttribute("popover", "auto");
  const input = UI.h("input", "ui-grid-search");
  input.placeholder = multi ? "Buscar ou marcar…" : "Buscar…";
  input.setAttribute("aria-label", `Opções de ${col.title}`);
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-expanded", "true");
  const list = UI.h("div", "ui-grid-options");
  list.setAttribute("role", "listbox");
  list.id = `ui-grid-list-${el._node.id}`;
  input.setAttribute("aria-controls", list.id);
  if (multi) list.setAttribute("aria-multiselectable", "true");
  input.value = seed ?? "";
  pop.append(input, list);
  const ed = { id: el._rows[r].id, key: col.key, r, c, picker: true, pop };
  el._editing = ed;
  let items = [];
  let active = 0;
  const current = () => el._rows[ed.r].v[col.key];
  const picked = (opt) => (multi ? (current() || []).includes(opt) : current() === opt);
  const choose = (opt) => {
    if (opt === null) gridCommit(el, [[ed.r, ed.c, gridEmpty(col)]]);
    else if (multi) {
      const now = current() || [];
      gridCommit(el, [[ed.r, ed.c, now.includes(opt) ? now.filter((o) => o !== opt) : [...now, opt]]]);
    } else gridCommit(el, [[ed.r, ed.c, opt]]);
    if (multi && opt !== null) paint();
    else pop.hidePopover();
  };
  const paint = () => {
    const q = input.value.trim().toLowerCase();
    items = col.options.filter((o) => o.toLowerCase().includes(q));
    if (!col.required && !q && gridNorm(current()) !== null) items.push(null);
    active = Math.max(0, Math.min(active, items.length - 1));
    list.replaceChildren(
      ...items.map((opt, i) => {
        const row = UI.h(
          "div",
          `ui-option${opt !== null && picked(opt) ? " selected" : ""}${i === active ? " active" : ""}`,
        );
        row.id = `${list.id}-${i}`;
        row.setAttribute("role", "option");
        row.setAttribute("aria-selected", String(opt !== null && picked(opt)));
        row.append(opt === null ? UI.h("span", "ui-grid-clear", "Limpar") : gridBadge(col, opt));
        if (opt !== null && picked(opt)) {
          const mark = UI.h("span", "ui-option-check");
          mark.append(UI.icon(UI.ICONS.check, 14));
          row.append(mark);
        }
        row.addEventListener("pointerdown", (ev) => {
          ev.preventDefault(); // o campo de busca mantém o foco
          choose(opt);
        });
        return row;
      }),
    );
    if (!items.length) list.append(UI.h("div", "ui-option-empty", "Nenhuma opção"));
    input.setAttribute("aria-activedescendant", items.length ? `${list.id}-${active}` : "");
    list.children[active]?.scrollIntoView?.({ block: "nearest" });
  };
  input.addEventListener("input", () => {
    active = 0;
    paint();
  });
  input.addEventListener("keydown", (ev) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
    if (step) {
      active = (active + step + items.length) % Math.max(items.length, 1);
      paint();
    } else if (ev.key === "Enter" && items.length) choose(items[active]);
    else if (ev.key === "Tab" || ev.key === "Escape") pop.hidePopover();
    else return;
    ev.preventDefault();
  });
  pop.addEventListener("toggle", (ev) => {
    if (ev.newState !== "closed") return;
    pop.remove();
    el._editing = null;
    gridFocusCur(el);
  });
  // a linha pode mudar de índice (ou a coluna de lugar) enquanto o seletor está aberto: reposiciona na célula nova
  ed.place = () => {
    const cell = el._cells[ed.r][ed.c];
    pop.style.minWidth = `${Math.max(cell.offsetWidth, 208)}px`;
    positionPanel(pop, cell, { side: "bottom", align: "start", gap: 2 });
    paint();
  };
  el.append(pop);
  pop.showPopover();
  ed.place();
  input.focus();
}

// ---------------------------------------------------------------- área de transferência (TSV)

function gridCopy(el, ev) {
  if (el._editing || !el._cur) return;
  const [r0, c0, r1, c1] = gridRange(el);
  const lines = [];
  for (let r = r0; r <= r1; r++) {
    const cells = [];
    for (let c = c0; c <= c1; c++) {
      cells.push(gridText(el._cols[c], el._rows[r].v[el._cols[c].key]).replace(/[\t\r\n]+/g, " "));
    }
    lines.push(cells.join("\t"));
  }
  ev.clipboardData.setData("text/plain", lines.join("\n"));
  ev.preventDefault();
}

function gridPaste(el, ev) {
  if (el._editing || !el._cur) return;
  ev.preventDefault();
  const text = ev.clipboardData.getData("text/plain").replace(/\r\n?/g, "\n").replace(/\n$/, "");
  const edits = [];
  let rows = 0;
  let cols = 0;
  text.split("\n").forEach((line, i) => {
    const r = el._cur.r + i;
    if (r >= el._rows.length) return;
    rows = i + 1;
    line.split("\t").forEach((part, j) => {
      const c = el._cur.c + j;
      if (c >= el._cols.length) return;
      cols = Math.max(cols, j + 1);
      const hit = gridCanEdit(el, el._cols[c]) ? gridParse(el._cols[c], part) : null;
      if (hit) edits.push([r, c, hit.value]);
    });
  });
  gridCommit(el, edits.slice(0, GRID_MAX_PASTE));
  if (edits.length > GRID_MAX_PASTE)
    gridSay(el, `Colagem cortada: só as primeiras ${GRID_MAX_PASTE} de ${edits.length} células.`);
  if (rows && cols) {
    el._anchor = { ...el._cur };
    gridSetCur(el, el._cur.r + rows - 1, el._cur.c + cols - 1, true);
  }
}

// usadas por grid.js: o Biome olha um arquivo por vez e as daria como sem uso
UI.gridEdit = { gridOpenLink, gridEdit, gridCopy, gridPaste };

// ---- src/kinds/grid.js
// DataGrid: grade editável. Montagem, seleção, teclado, colunas e menu da linha.
// Tipos de célula, edição, seletor de opções e área de transferência: grid-edit.js.

const GRID_COL_W = 160; // px de uma coluna sem width
const GRID_MIN_COL = 56; // px mínimos ao redimensionar
const GRID_CHECK_W = 40; // px da coluna de marcar linhas
const GRID_SETTLE = 600; // ms até refazer a grade com os dados do Python, se ele não respondeu à edição
const GRID_DRAG = 5; // px que o ponteiro anda antes de o clique virar arrasto
const GRID_PAGE = 10; // linhas de PageUp e PageDown
const GRID_KEY_W = 16; // px de uma Alt+Shift+seta na largura da coluna

const gridClone = (rows) => rows.map((r) => ({ id: r.id, v: { ...r.v } }));
const gridClamp = (n, lo, hi) => Math.max(lo, Math.min(n, hi));
/** Uma posição da grade: índices e também o id da linha e a chave da coluna, que sobrevivem a um novo desenho. */
const gridAt = (el, r, c) => ({ r, c, id: el._rows[r]?.id, key: el._cols[c]?.key });

function gridSay(el, text) {
  el._live.textContent = "";
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

// ---------------------------------------------------------------- colunas

function gridOrdered(el) {
  const cols = el._node.p.columns || [];
  const by = new Map(cols.map((c) => [c.key, c]));
  const keys = (el._order || []).filter((k) => by.has(k));
  for (const c of cols) if (!keys.includes(c.key)) keys.push(c.key);
  el._order = keys;
  return keys.map((k) => by.get(k));
}

const gridWidth = (el, col) => el._w[col.key] ?? col.width ?? GRID_COL_W;

function gridTemplate(el) {
  const widths = el._cols.map((c) => gridWidth(el, c));
  const last = widths.pop();
  const lastCol = last === undefined ? [] : [`minmax(${last}px, 1fr)`];
  return [`${GRID_CHECK_W}px`, ...widths.map((w) => `${w}px`), ...lastCol].join(" ");
}

function gridEmitColumns(el) {
  UI.emit(
    el._node.id,
    "columns",
    el._cols.map((c) => [c.key, el._w[c.key] != null ? Math.round(el._w[c.key]) : (c.width ?? null)]),
  );
}

function gridResizeStart(el, col, ev) {
  ev.preventDefault();
  ev.stopPropagation();
  const x0 = ev.clientX;
  const w0 = gridWidth(el, col);
  const handle = ev.currentTarget;
  handle.setPointerCapture(ev.pointerId);
  const move = (e) => {
    el._w[col.key] = Math.max(GRID_MIN_COL, w0 + e.clientX - x0);
    el._table.style.setProperty("--gcols", gridTemplate(el));
  };
  const stop = () => {
    handle.removeEventListener("pointermove", move);
    handle.removeEventListener("pointerup", stop);
    handle.removeEventListener("pointercancel", stop);
    if (el._w[col.key] !== undefined && el._w[col.key] !== w0) gridEmitColumns(el);
  };
  handle.addEventListener("pointermove", move);
  handle.addEventListener("pointerup", stop);
  handle.addEventListener("pointercancel", stop);
}

// Segurar e arrastar o cabeçalho troca a coluna de lugar (ponteiro, nunca o arrastar nativo do HTML5).
function gridReorderStart(el, cell, ev) {
  if (ev.button !== 0 || ev.target.closest(".ui-grid-resize")) return;
  const cells = [...el._head.querySelectorAll(".ui-grid-head-cell[data-c]")];
  const boxes = cells.map((c) => c.getBoundingClientRect());
  const from = cells.indexOf(cell);
  const x0 = ev.clientX;
  let to = from;
  let moving = false;
  const move = (e) => {
    const dx = e.clientX - x0;
    if (!moving && Math.abs(dx) < GRID_DRAG) return;
    moving = true;
    cell.classList.add("dragging");
    el._head.classList.add("reordering");
    cell.style.transform = `translateX(${dx}px)`;
    const mid = boxes[from].left + boxes[from].width / 2 + dx;
    const over = boxes.findIndex((b) => mid >= b.left && mid < b.right);
    to = over < 0 ? (mid < boxes[0].left ? 0 : cells.length - 1) : over;
    cells.forEach((other, i) => {
      if (other === cell) return;
      const shift = from < to && i > from && i <= to ? -1 : to < from && i >= to && i < from ? 1 : 0;
      other.style.transform = shift ? `translateX(${shift * boxes[from].width}px)` : "";
    });
  };
  const stop = (e) => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", stop);
    document.removeEventListener("pointercancel", stop);
    if (!moving) return;
    el._head.classList.remove("reordering");
    if (e.type !== "pointerup" || to === from) {
      for (const c of cells) c.style.transform = "";
      cell.classList.remove("dragging");
      return;
    }
    const [col] = el._order.splice(from, 1);
    el._order.splice(to, 0, col);
    gridRender(el);
    gridEmitColumns(el);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

function gridHeadCell(el, col, c) {
  const cell = UI.h("div", "ui-grid-head-cell");
  cell.setAttribute("role", "columnheader");
  cell.setAttribute("aria-colindex", String(c + 2));
  cell.dataset.c = String(c);
  cell.tabIndex = -1;
  cell._h = c;
  cell.append(UI.h("span", "ui-grid-head-title", col.title));
  if (col.required) cell.append(UI.h("span", "ui-grid-req", "*"));
  cell.addEventListener("pointerdown", (ev) => gridReorderStart(el, cell, ev));
  const grip = UI.h("span", "ui-grid-resize");
  grip.setAttribute("aria-hidden", "true");
  grip.addEventListener("pointerdown", (ev) => gridResizeStart(el, col, ev));
  cell.append(grip);
  return cell;
}

function gridCheckAll(el, on) {
  el._checked = on ? new Set(el._rows.map((r) => r.id)) : new Set();
  gridPaintChecks(el);
  gridSay(el, on ? "Todas as linhas marcadas." : "Marcação das linhas removida.");
}

function gridRenderHead(el) {
  const check = UI.h("div", "ui-grid-head-cell ui-grid-checkcell");
  check.setAttribute("role", "columnheader");
  check.setAttribute("aria-colindex", "1");
  check.tabIndex = -1;
  check._h = -1;
  const all = UI.h("input", "ui-checkbox");
  all.type = "checkbox";
  all.tabIndex = -1;
  all.setAttribute("aria-label", "Selecionar todas as linhas");
  all.addEventListener("change", () => gridCheckAll(el, all.checked));
  el._all = all;
  check.append(all);
  el._head.replaceChildren(check, ...el._cols.map((col, c) => gridHeadCell(el, col, c)));
  el._table.style.setProperty("--gcols", gridTemplate(el));
  el._table.setAttribute("aria-colcount", String(el._cols.length + 1));
}

// ---------------------------------------------------------------- linhas

function gridPaintChecks(el) {
  for (const [r, row] of el._rowEls.entries()) {
    const on = el._checked.has(el._rows[r].id);
    row.classList.toggle("checked", on);
    row.firstChild.firstChild.checked = on;
  }
  const n = el._checked.size;
  el._all.checked = n > 0 && n === el._rows.length;
  el._all.indeterminate = n > 0 && n < el._rows.length;
}

function gridRowEl(el, row, r) {
  const rowEl = UI.h("div", "ui-grid-row");
  rowEl.setAttribute("role", "row");
  rowEl.setAttribute("aria-rowindex", String(r + 2));
  rowEl._r = r;
  const check = UI.h("div", "ui-grid-cell ui-grid-checkcell");
  check.setAttribute("role", "gridcell");
  check.setAttribute("aria-colindex", "1");
  check.tabIndex = -1;
  check._r = r;
  check._chk = true;
  el._checks[r] = check;
  const box = UI.h("input", "ui-checkbox");
  box.type = "checkbox";
  box.tabIndex = -1;
  box.setAttribute("aria-label", `Selecionar linha ${r + 1}`);
  box.addEventListener("change", () => {
    el._checked[box.checked ? "add" : "delete"](row.id);
    gridPaintChecks(el);
  });
  check.append(box);
  rowEl.append(check);
  const cells = el._cols.map((col, c) => {
    const cell = UI.h("div", `ui-grid-cell type-${col.type}`);
    cell.setAttribute("role", "gridcell");
    cell.setAttribute("aria-colindex", String(c + 2));
    cell.setAttribute("aria-selected", "false");
    if (!gridCanEdit(el, col)) cell.setAttribute("aria-readonly", "true");
    cell.tabIndex = -1;
    cell._r = r;
    cell._c = c;
    gridPaint(cell, col, row.v[col.key]);
    return cell;
  });
  rowEl.append(...cells);
  el._cells[r] = cells;
  return rowEl;
}

function gridRenderBody(el) {
  const had = el._cur;
  const hadAnchor = el._anchor;
  const focused = el._table.contains(document.activeElement) && !el._editing;
  el._cells = [];
  el._checks = [];
  el._lit = [];
  el._tab = null;
  el._rowEls = el._rows.map((row, r) => gridRowEl(el, row, r));
  el._body.replaceChildren(...el._rowEls);
  el._table.setAttribute("aria-rowcount", String(el._rows.length + 1));
  const ids = new Set(el._rows.map((r) => r.id));
  el._checked = new Set([...el._checked].filter((id) => ids.has(id)));
  gridPaintChecks(el);
  if (!el._rows.length || !el._cols.length) {
    el._cur = null;
    return;
  }
  const find = (at) => {
    const r = Math.max(
      0,
      el._rows.findIndex((row) => row.id === at?.id),
    );
    const c = Math.max(
      0,
      el._cols.findIndex((col) => col.key === at?.key),
    );
    return gridAt(el, r, c);
  };
  el._anchor = find(hadAnchor);
  const { r, c } = find(had);
  gridSetCur(el, r, c, true, focused);
}

/** Refaz a grade sem perder a edição aberta: o campo (ou seletor) segue a linha pelo id e a coluna pela chave.
 * Se a linha sumiu, fecha sem gravar. */
function gridKeepEditing(el, render) {
  const ed = el._editing;
  if (!ed) return render();
  ed.moving = true;
  ed.sel = ed.input ? [ed.input.selectionStart, ed.input.selectionEnd] : null;
  ed.kids = ed.input ? [...el._cells[ed.r][ed.c].children] : null;
  render();
  ed.moving = false;
  const r = el._rows.findIndex((row) => row.id === ed.id);
  const c = el._cols.findIndex((col) => col.key === ed.key);
  if (r < 0 || c < 0) {
    gridSay(el, "A linha mudou no servidor: a edição foi descartada.");
    if (ed.pop) return ed.pop.hidePopover();
    el._editing = null;
    return;
  }
  ed.r = r;
  ed.c = c;
  if (ed.place) return ed.place();
  const cell = el._cells[r][c];
  cell.classList.add("editing");
  cell.replaceChildren(...ed.kids);
  ed.input.focus();
  ed.input.setSelectionRange(...ed.sel);
}

function gridRender(el) {
  gridKeepEditing(el, () => {
    el._cols = gridOrdered(el);
    gridRenderHead(el);
    gridRenderBody(el);
  });
}

// Se o Python não respondeu à edição (handler que ignora, ou valor recusado), volta ao que ele mandou por último.
function gridSettle(el) {
  clearTimeout(el._settle);
  el._settle = setTimeout(() => {
    if (!el.isConnected) return;
    if (el._editing) return gridSettle(el);
    if (JSON.stringify(el._rows) === JSON.stringify(el._node.p.rows)) return;
    el._rows = gridClone(el._node.p.rows);
    gridRenderBody(el);
    gridSay(el, "Valor recusado: a célula voltou ao anterior.");
  }, GRID_SETTLE);
}

// ---------------------------------------------------------------- seleção e foco

function gridRange(el) {
  const { _anchor: a, _cur: b } = el;
  return [Math.min(a.r, b.r), Math.min(a.c, b.c), Math.max(a.r, b.r), Math.max(a.c, b.c)];
}

function gridPaintSel(el) {
  for (const cell of el._lit) {
    cell.classList.remove("in-range", "active");
    cell.setAttribute("aria-selected", "false");
  }
  el._lit = [];
  if (!el._cur) return;
  const [r0, c0, r1, c1] = gridRange(el);
  const multi = r0 !== r1 || c0 !== c1;
  for (let r = r0; r <= r1; r++) {
    for (let c = c0; c <= c1; c++) {
      const cell = el._cells[r][c];
      cell.classList.add("in-range");
      cell.setAttribute("aria-selected", "true");
      el._lit.push(cell);
    }
  }
  el._table.classList.toggle("ranged", multi);
  const cur = el._cells[el._cur.r][el._cur.c];
  cur.classList.add("active");
  if (el._tab && el._tab !== cur) el._tab.tabIndex = -1;
  cur.tabIndex = 0;
  el._tab = cur;
}

function gridFocusCur(el) {
  if (el._cur) el._cells[el._cur.r][el._cur.c].focus();
}

function gridSetCur(el, r, c, extend, focus = true) {
  if (!el._rows.length || !el._cols.length) return;
  el._cur = gridAt(el, gridClamp(r, 0, el._rows.length - 1), gridClamp(c, 0, el._cols.length - 1));
  if (!extend) el._anchor = { ...el._cur };
  gridPaintSel(el);
  if (focus) gridFocusCur(el);
}

function gridMove(el, dr, dc, extend) {
  if (el._cur) gridSetCur(el, el._cur.r + dr, el._cur.c + dc, extend);
}

// Tab anda como numa planilha (quebra de linha nas pontas); nas pontas da grade o foco sai.
function gridTab(el, back, ev) {
  const { r, c } = el._cur;
  const at = r * el._cols.length + c + (back ? -1 : 1);
  if (at < 0 || at >= el._rows.length * el._cols.length) return;
  ev.preventDefault();
  gridSetCur(el, Math.floor(at / el._cols.length), at % el._cols.length, false);
}

function gridEachInRange(el, fn) {
  const [r0, c0, r1, c1] = gridRange(el);
  for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) fn(r, c);
}

function gridClear(el) {
  const edits = [];
  gridEachInRange(el, (r, c) => {
    if (!el._cols[c].required) edits.push([r, c, gridEmpty(el._cols[c])]);
  });
  gridCommit(el, edits);
}

function gridToggle(el) {
  const edits = [];
  const first = el._rows[el._cur.r].v[el._cols[el._cur.c].key];
  gridEachInRange(el, (r, c) => {
    if (el._cols[c].type === "checkbox") edits.push([r, c, !first]);
  });
  gridCommit(el, edits);
}

function gridDelete(el, ids) {
  if (!el._node.p.deletable || !ids.length) return;
  UI.emit(el._node.id, "delete", ids);
  el._checked = new Set();
  gridPaintChecks(el);
}

// ---- cabeçalho e coluna de marcar: o teclado chega neles com as setas (WCAG 2.1.1)

function gridFocusHead(el, c) {
  el._head.children[c + 1]?.focus(); // c = -1 é a caixa "selecionar todas"
}

/** Alt+←/→ move a coluna; Alt+Shift+←/→ muda a largura. Os dois emitem `columns` e anunciam o resultado. */
function gridHeadAlt(el, c, dir, resize) {
  const col = el._cols[c];
  if (resize) {
    const w = Math.max(GRID_MIN_COL, gridWidth(el, col) + dir * GRID_KEY_W);
    el._w[col.key] = w;
    el._table.style.setProperty("--gcols", gridTemplate(el));
    gridEmitColumns(el);
    return gridSay(el, `Coluna ${col.title}: largura ${w} px`);
  }
  const to = c + dir;
  if (to < 0 || to >= el._cols.length)
    return gridSay(el, `Coluna ${col.title} já é a ${dir < 0 ? "primeira" : "última"}`);
  const [key] = el._order.splice(c, 1);
  el._order.splice(to, 0, key);
  gridRender(el);
  gridEmitColumns(el);
  gridFocusHead(el, to);
  gridSay(el, `Coluna ${col.title} movida para a posição ${to + 1} de ${el._cols.length}`);
}

function gridHeadKey(el, ev) {
  const c = ev.target._h;
  const dir = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
  if (dir && ev.altKey && c >= 0) gridHeadAlt(el, c, dir, ev.shiftKey);
  else if (dir) gridFocusHead(el, gridClamp(c + dir, -1, el._cols.length - 1));
  else if (ev.key === "ArrowDown" && el._rows.length) {
    if (c < 0) el._checks[0].focus();
    else gridSetCur(el, 0, c, false);
  } else if (ev.key === " " && c < 0) gridCheckAll(el, !el._all.checked);
  else return;
  ev.preventDefault();
}

function gridCheckKey(el, ev) {
  const r = ev.target._r;
  if (ev.key === "ArrowUp") {
    if (r > 0) el._checks[r - 1].focus();
    else gridFocusHead(el, -1);
  } else if (ev.key === "ArrowDown") el._checks[r + 1]?.focus();
  else if (ev.key === "ArrowRight") gridSetCur(el, r, 0, false);
  else if (ev.key === " ") {
    const id = el._rows[r].id;
    const on = !el._checked.has(id);
    el._checked[on ? "add" : "delete"](id);
    gridPaintChecks(el);
    gridSay(el, `Linha ${r + 1} ${on ? "marcada" : "desmarcada"}`);
  } else if (ev.key === "Delete") gridDelete(el, [...el._checked]);
  else return;
  ev.preventDefault();
}

function gridKey(el, ev) {
  if (ev.target._h !== undefined) return gridHeadKey(el, ev);
  if (ev.target._chk) return gridCheckKey(el, ev);
  if (!el._cur || ev.target._r === undefined) return;
  const mod = ev.ctrlKey || ev.metaKey;
  const { r, c } = el._cur;
  const col = el._cols[c];
  const far = mod ? Number.POSITIVE_INFINITY : 1;
  const arrows = { ArrowUp: [-far, 0], ArrowDown: [far, 0], ArrowLeft: [0, -far], ArrowRight: [0, far] };
  const page = { PageUp: -GRID_PAGE, PageDown: GRID_PAGE }[ev.key];
  const plain = !mod && !ev.shiftKey && !ev.altKey;
  if (plain && ev.key === "ArrowUp" && r === 0) gridFocusHead(el, c);
  else if (plain && ev.key === "ArrowLeft" && c === 0) el._checks[r].focus();
  else if (arrows[ev.key]) gridMove(el, ...arrows[ev.key], ev.shiftKey);
  else if (page) gridMove(el, page, 0, ev.shiftKey);
  else if (ev.key === "Home") gridSetCur(el, mod ? 0 : r, 0, ev.shiftKey);
  else if (ev.key === "End") gridSetCur(el, mod ? el._rows.length : r, el._cols.length, ev.shiftKey);
  else if (ev.key === "Tab") return gridTab(el, ev.shiftKey, ev);
  else if (ev.key === "Enter") {
    if (col.type === "checkbox" || ev.shiftKey) gridMove(el, ev.shiftKey ? -1 : 1, 0, false);
    else if (col.type === "url" && (mod || !gridCanEdit(el, col))) gridOpenLink(el, r, c);
    else gridEdit(el, r, c);
  } else if (ev.key === "F2") gridEdit(el, r, c);
  else if (ev.key === " " && col.type === "checkbox") gridToggle(el);
  else if (ev.key === "Backspace" || (ev.key === "Delete" && !el._checked.size)) gridClear(el);
  else if (ev.key === "Delete") gridDelete(el, [...el._checked]);
  else if (ev.key === "Escape") gridSetCur(el, r, c, false);
  else if (mod && ev.key.toLowerCase() === "a") {
    el._anchor = gridAt(el, 0, 0);
    gridSetCur(el, el._rows.length, el._cols.length, true);
  } else if (ev.key.length === 1 && !mod && !ev.altKey && ev.key !== " ") gridEdit(el, r, c, ev.key);
  else if (ev.key !== " ") return;
  ev.preventDefault();
}

// ---------------------------------------------------------------- mouse

function gridCellAt(x, y) {
  const cell = document.elementFromPoint(x, y)?.closest(".ui-grid-cell");
  return cell && cell._c !== undefined ? cell : null;
}

function gridPointer(el, ev) {
  const cell = ev.target.closest?.(".ui-grid-cell");
  if (ev.button !== 0 || !cell || cell._c === undefined || ev.target.closest(".ui-grid-input")) return;
  const already = el._cur?.r === cell._r && el._cur?.c === cell._c && !ev.shiftKey;
  gridSetCur(el, cell._r, cell._c, ev.shiftKey, false);
  const move = (e) => {
    const over = gridCellAt(e.clientX, e.clientY);
    if (over) gridSetCur(el, over._r, over._c, true, false);
  };
  const stop = () => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", stop);
    document.removeEventListener("pointercancel", stop);
    gridFocusCur(el);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
  cell._again = already;
}

function gridClick(el, ev) {
  const cell = ev.target.closest(".ui-grid-cell");
  if (!cell || cell._c === undefined) return;
  const col = el._cols[cell._c];
  if (col.type === "url" && (ev.ctrlKey || ev.metaKey)) gridOpenLink(el, cell._r, cell._c);
  else if (col.type === "checkbox" && ev.target.closest(".ui-grid-box")) gridToggle(el);
  else if ((col.type === "select" || col.type === "multi") && cell._again) gridEdit(el, cell._r, cell._c);
  cell._again = false;
}

function gridMenu(el, ev) {
  const cell = ev.target.closest(".ui-grid-cell");
  const rowEl = ev.target.closest(".ui-grid-row");
  if (!rowEl || !el._node.p.deletable) return;
  ev.preventDefault();
  const ids = el._checked.has(el._rows[rowEl._r].id) ? [...el._checked] : [el._rows[rowEl._r].id];
  if (cell?._c !== undefined) gridSetCur(el, cell._r, cell._c, false, false);
  const panel = UI.h("div", "ui-menu ui-grid-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  const item = UI.h(
    "button",
    "ui-menu-item destructive",
    ids.length > 1 ? `Excluir ${ids.length} linhas` : "Excluir linha",
  );
  item.type = "button";
  item.setAttribute("role", "menuitem");
  item.addEventListener("click", () => {
    panel.hidePopover();
    gridDelete(el, ids);
  });
  panel.append(item);
  panel.addEventListener("toggle", (e) => {
    if (e.newState !== "closed") return;
    panel.remove();
    gridFocusCur(el);
  });
  el.append(panel);
  panel.showPopover();
  positionPanel(panel, null, { point: { x: ev.clientX, y: ev.clientY } });
  item.focus();
}

// ---------------------------------------------------------------- o componente

function gridMake(node) {
  const el = UI.h("div", "ui-datagrid");
  const scroll = UI.h("div", "ui-grid-scroll");
  const table = UI.h("div", "ui-grid-table");
  table.setAttribute("role", "grid");
  table.setAttribute("aria-multiselectable", "true");
  if (node.p.label) table.setAttribute("aria-label", node.p.label);
  if (!node.p.editable) table.setAttribute("aria-readonly", "true");
  const head = UI.h("div", "ui-grid-head");
  head.setAttribute("role", "row");
  head.setAttribute("aria-rowindex", "1");
  const body = UI.h("div", "ui-grid-body");
  body.setAttribute("role", "rowgroup");
  table.append(head, body);
  scroll.append(table);
  const live = UI.h("div", "ui-grid-live");
  live.setAttribute("aria-live", "polite");
  el.append(scroll, live);
  if (node.p.addable) {
    const add = UI.h("button", "ui-grid-add");
    add.type = "button";
    add.append(UI.icon(node.p.add_icon, 14), UI.h("span", "", "Nova"));
    add.addEventListener("click", () => {
      el._added = el._rows.length;
      UI.emit(el._node.id, "add");
    });
    scroll.append(add);
  }
  Object.assign(el, {
    _scroll: scroll,
    _table: table,
    _head: head,
    _body: body,
    _live: live,
    _rows: gridClone(node.p.rows),
    _checked: new Set(),
    _w: {},
    _order: null,
    _editing: null,
    _cur: null,
    _anchor: null,
    _lit: [],
  });
  el._node = node;
  table.addEventListener("keydown", (ev) => gridKey(el, ev));
  table.addEventListener("pointerdown", (ev) => gridPointer(el, ev));
  table.addEventListener("click", (ev) => gridClick(el, ev));
  table.addEventListener("dblclick", (ev) => {
    const cell = ev.target.closest(".ui-grid-cell");
    if (cell?._c !== undefined) gridEdit(el, cell._r, cell._c);
  });
  table.addEventListener("contextmenu", (ev) => gridMenu(el, ev));
  el.addEventListener("copy", (ev) => gridCopy(el, ev));
  el.addEventListener("paste", (ev) => gridPaste(el, ev));
  gridRender(el);
  return el;
}

// Linhas novas do Python. Mesmas linhas na mesma ordem (uma edição): só repinta as células que mudaram.
// Senão refaz o corpo; depois de "+ Nova" leva a seleção para a linha criada.
function gridRows(el) {
  const next = gridClone(el._node.p.rows);
  clearTimeout(el._settle);
  if (next.length === el._rows.length && next.every((row, r) => row.id === el._rows[r].id)) {
    next.forEach((row, r) => {
      el._cols.forEach((col, c) => {
        const cell = el._cells[r][c];
        if (!cell.classList.contains("editing") && !gridSame(row.v[col.key], el._rows[r].v[col.key])) {
          gridPaint(cell, col, row.v[col.key]);
        }
      });
    });
    el._rows = next;
    return;
  }
  el._rows = next;
  gridKeepEditing(el, () => gridRenderBody(el));
  if (el._added != null && el._rows.length > el._added) {
    gridSetCur(el, el._added, 0, false);
    el._added = null;
  }
}

UI.kind("datagrid", {
  leaf: true,
  create: gridMake,
  update(el, prop) {
    if (prop === "rows") gridRows(el);
    else if (prop === "columns") {
      if ((el._node.on || []).includes("columns")) {
        el._order = null;
        el._w = {};
      }
      gridRender(el);
    } else return prop === "add_icon";
    return true;
  },
});

// usada por grid-edit.js: o Biome olha um arquivo por vez e a daria como sem uso
UI.gridSettle = gridSettle;

// ---- src/kinds/groups.js
// Grupos: ButtonGroup, InputGroup, Item e Resizable.

// ---------------------------------------------------------------- ButtonGroup

function paintButtonGroup(el, p) {
  el.classList.toggle("vertical", p.orientation === "vertical");
  if (p.label) el.setAttribute("aria-label", p.label);
  else el.removeAttribute("aria-label");
}

UI.kind("button-group", {
  create(node) {
    const el = UI.h("div", "ui-button-group");
    el.setAttribute("role", "group");
    paintButtonGroup(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop !== "orientation" && prop !== "label") return false;
    paintButtonGroup(el, node.p);
    return true;
  },
});

// ---------------------------------------------------------------- InputGroup

UI.kind("input-group-addon", {
  create(node) {
    const el = UI.h("div", "ui-input-group-addon");
    el.dataset.align = node.p.align === "end" ? "end" : "start";
    return el;
  },
});

UI.kind("input-group", {
  create(node) {
    const p = node.p;
    const box = UI.h("div", "ui-input-group");
    const input = UI.h("input", "ui-input-group-control");
    input.type = p.type || "text";
    input.value = p.value ?? "";
    input.placeholder = p.placeholder || "";
    input.disabled = !!p.disabled;
    box.append(input);
    const wrap = UI.field(node, input);
    wrap.replaceChild(box, input);
    box.append(input);
    // complementos: "start" antes do campo, "end" depois
    const place = (child) => (child.dataset.align === "end" ? box.append(child) : box.insertBefore(child, input));
    wrap._slot = {
      get children() {
        return [...box.children].filter((c) => c !== input);
      },
      append: place,
      insertBefore: place,
    };
    // clicar no texto ou ícone do complemento leva o foco ao campo
    box.addEventListener("click", (ev) => {
      if (!ev.target.closest("button, a, input")) input.focus();
    });
    const out = typing(input, node, (v) => UI.emit(wrap._node.id, "change", v));
    input._typing = out;
    input.addEventListener("input", out.schedule);
    input.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter" || ev.isComposing) return;
      out.flush();
      UI.emit(wrap._node.id, "submit", input.value);
    });
    return wrap;
  },
  update(el, prop, value, node) {
    const input = el._control;
    if (prop === "value") {
      if (input._typing.pending() || input._typing.isEcho(value ?? "")) return true;
      if (input.value !== (value ?? "") && value !== input._sent) input.value = value ?? "";
      input._sent = undefined;
    } else if (prop === "placeholder") input.placeholder = value || "";
    else if (prop === "disabled") input.disabled = !!value;
    else if (prop === "debounce") return true;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- Item

const isClickable = (el) => (el._node.on || []).includes("click");

function paintItem(el, p) {
  el.className = `ui-item ${p.variant || "default"} ${p.size || "default"}`;
}

UI.kind("item", {
  create(node) {
    const el = UI.h("div", "ui-item");
    paintItem(el, node.p);
    if ((node.on || []).includes("click")) {
      el.classList.add("clickable");
      el.setAttribute("role", "button");
      el.tabIndex = 0;
    }
    el.addEventListener("click", (ev) => {
      const inner = ev.target.closest("button, a, input, select, textarea");
      if (isClickable(el) && !(inner && el.contains(inner))) UI.emit(el._node.id, "click");
    });
    el.addEventListener("keydown", (ev) => {
      if (ev.target !== el || !isClickable(el) || (ev.key !== "Enter" && ev.key !== " ")) return;
      ev.preventDefault();
      UI.emit(el._node.id, "click");
    });
    return el;
  },
  update(el, prop, _value, node) {
    if (prop !== "variant" && prop !== "size") return false;
    const clickable = el.classList.contains("clickable");
    paintItem(el, node.p);
    el.classList.toggle("clickable", clickable);
    return true;
  },
});

for (const [kind, cls, role] of [
  ["item-group", "ui-item-group", "list"],
  ["item-content", "ui-item-content", null],
  ["item-actions", "ui-item-actions", null],
]) {
  UI.kind(kind, {
    create() {
      const el = UI.h("div", cls);
      if (role) el.setAttribute("role", role);
      return el;
    },
  });
}

UI.kind("item-media", {
  create: (node) => UI.h("div", `ui-item-media ${node.p.variant || "default"}`),
  update(el, prop, value) {
    if (prop !== "variant") return false;
    el.className = `ui-item-media ${value || "default"}`;
    return true;
  },
});

for (const [kind, cls] of [
  ["item-title", "ui-item-title"],
  ["item-description", "ui-item-description"],
]) {
  UI.kind(kind, {
    leaf: true,
    create(node) {
      const el = UI.h("div", cls);
      UI.rich(el, node.p.text, node.p.text_html);
      return el;
    },
    update(el, prop, _value, node) {
      if (prop !== "text" && prop !== "text_html") return false;
      UI.rich(el, node.p.text, node.p.text_html);
      return true;
    },
  });
}

// ---------------------------------------------------------------- Resizable

const RESIZE_STEP = 2; // % por tecla de seta; Shift anda mais
const RESIZE_STEP_BIG = 10;

const isHandle = (c) => c.classList.contains("ui-resizable-handle");
const panelsOf = (el) => [...el.children].filter((c) => !isHandle(c));
const minimumOf = (p, i) => (Array.isArray(p.minimum) ? p.minimum[i] : p.minimum) ?? 0;

/** Tamanhos em %: os de `sizes` se casam com os painéis; senão, iguais. */
function resetSizes(el) {
  const count = panelsOf(el).length;
  const given = el._node.p.sizes;
  el._sizes = given?.length === count ? [...given] : Array(count).fill(100 / count);
}

function paintResizable(el) {
  const p = el._node.p;
  const vertical = p.orientation === "vertical";
  el.classList.toggle("vertical", vertical);
  const stacked = el.classList.contains("stacked");
  panelsOf(el).forEach((panel, i) => {
    panel.style.flex = stacked ? "" : `${el._sizes[i]} 1 0%`;
  });
  for (const h of el._handles) {
    const i = h._i;
    const pair = el._sizes[i] + el._sizes[i + 1];
    h.setAttribute("aria-orientation", vertical ? "horizontal" : "vertical");
    h.setAttribute("aria-valuenow", String(Math.round(el._sizes[i])));
    h.setAttribute("aria-valuemin", String(Math.round(minimumOf(p, i))));
    h.setAttribute("aria-valuemax", String(Math.round(pair - minimumOf(p, i + 1))));
  }
}

/** Move o divisor `i` (entre os painéis i e i+1), a partir dos tamanhos `base`, em `delta` %. */
function moveHandle(el, i, base, delta) {
  const p = el._node.p;
  const pair = base[i] + base[i + 1];
  const next = Math.min(pair - minimumOf(p, i + 1), Math.max(minimumOf(p, i), base[i] + delta));
  el._sizes = [...base];
  el._sizes[i] = next;
  el._sizes[i + 1] = pair - next;
  paintResizable(el);
}

const emitSizes = (el) =>
  UI.emit(
    el._node.id,
    "change",
    el._sizes.map((n) => Math.round(n * 100) / 100),
  );

/** Espaço em px que os painéis dividem (o total menos os divisores). */
function flexSpace(el) {
  const key = el._node.p.orientation === "vertical" ? "height" : "width";
  return el.getBoundingClientRect()[key] - el._handles.reduce((sum, h) => sum + h.getBoundingClientRect()[key], 0);
}

function handleKeys(el, h, ev) {
  const vertical = el._node.p.orientation === "vertical";
  const step = ev.shiftKey ? RESIZE_STEP_BIG : RESIZE_STEP;
  const delta = {
    [vertical ? "ArrowUp" : "ArrowLeft"]: -step,
    [vertical ? "ArrowDown" : "ArrowRight"]: step,
    Home: -100,
    End: 100,
  }[ev.key];
  if (delta === undefined) return;
  ev.preventDefault();
  moveHandle(el, h._i, el._sizes, delta);
  emitSizes(el);
}

function makeHandle(el) {
  const h = UI.h("div", "ui-resizable-handle");
  h.setAttribute("role", "separator");
  h.tabIndex = 0;
  h.setAttribute("aria-label", "Redimensionar painéis");
  if (el._node.p.grip) {
    const grip = UI.h("span", "ui-resizable-grip");
    grip.append(UI.icon(el._node.p.grip, 10));
    h.append(grip);
  }
  const pos = (ev) => (el._node.p.orientation === "vertical" ? ev.clientY : ev.clientX);
  const end = () => {
    h._drag = null;
    el.classList.remove("dragging");
  };
  h.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    ev.preventDefault();
    h.setPointerCapture(ev.pointerId);
    h._drag = { id: ev.pointerId, from: pos(ev), sizes: [...el._sizes] };
    el.classList.add("dragging");
  });
  h.addEventListener("pointermove", (ev) => {
    if (h._drag?.id !== ev.pointerId || !flexSpace(el)) return;
    moveHandle(el, h._i, h._drag.sizes, ((pos(ev) - h._drag.from) / flexSpace(el)) * 100);
  });
  h.addEventListener("pointerup", (ev) => {
    if (h._drag?.id !== ev.pointerId) return;
    end();
    emitSizes(el);
  });
  h.addEventListener("pointercancel", () => {
    end();
    resetSizes(el);
    paintResizable(el);
  });
  h.addEventListener("keydown", (ev) => handleKeys(el, h, ev));
  return h;
}

/** Largura em px de um comprimento CSS (rem, em, vw...): mede um elemento de prova. */
function cssPx(value) {
  const probe = UI.h("div");
  probe.style.cssText = `position:fixed;visibility:hidden;width:${value}`;
  document.body.append(probe);
  const px = probe.getBoundingClientRect().width;
  probe.remove();
  return px;
}

/** `stack_below`: mais estreito que isso, os painéis empilham e o divisor some (só na horizontal). */
function paintStack(el) {
  const p = el._node.p;
  const below = p.stack_below && p.orientation !== "vertical" ? cssPx(p.stack_below) : 0;
  const stacked = el.getBoundingClientRect().width < below;
  if (stacked === el.classList.contains("stacked")) return;
  el.classList.toggle("stacked", stacked);
  paintResizable(el);
}

/** Garante painel, divisor, painel, divisor... Idempotente: só mexe no DOM se a ordem estiver errada. */
function syncResizable(el) {
  const panels = panelsOf(el);
  el._handles ??= [];
  while (el._handles.length < panels.length - 1) el._handles.push(makeHandle(el));
  el._handles.length = Math.max(0, panels.length - 1);
  el._handles.forEach((h, i) => {
    h._i = i;
  });
  const want = panels.flatMap((panel, i) => (i ? [el._handles[i - 1], panel] : [panel]));
  if (want.length !== el.children.length || want.some((c, i) => c !== el.children[i])) el.replaceChildren(...want);
  if (el._sizes?.length !== panels.length) resetSizes(el);
  paintResizable(el);
}

UI.kind("resizable", {
  create(node) {
    const el = UI.h("div", "ui-resizable");
    el._node = node; // o núcleo só define _node depois do create; os divisores precisam dele antes
    el._handles = [];
    el._sizes = [];
    new MutationObserver(() => syncResizable(el)).observe(el, { childList: true });
    if (node.p.stack_below) new ResizeObserver(() => paintStack(el)).observe(el);
    return el;
  },
  mounted: syncResizable,
  update(el, prop) {
    if (!["sizes", "minimum", "orientation"].includes(prop)) return false;
    if (prop === "sizes") resetSizes(el);
    paintResizable(el);
    if (prop === "orientation") paintStack(el);
    return true;
  },
});

// ---------------------------------------------------------------- SidePanel

const SIDE_STEP = 8; // px por tecla de seta; Shift anda mais
const SIDE_STEP_BIG = 32;

/** Põe a largura (presa entre mínimo e máximo); `commit` avisa o Python. */
function sideSet(el, width, commit) {
  const p = el._node.p;
  const w = Math.round(Math.min(p.maximum, Math.max(p.minimum, width)));
  el._width = w;
  el.style.width = `${w}px`;
  const h = el._handle;
  h.setAttribute("aria-valuemin", String(p.minimum));
  h.setAttribute("aria-valuemax", String(p.maximum));
  h.setAttribute("aria-valuenow", String(w));
  if (commit) UI.emit(el._node.id, "change", w);
}

function sideKeys(el, ev) {
  const p = el._node.p;
  const grow = p.side === "left" ? "ArrowRight" : "ArrowLeft";
  const step = ev.shiftKey ? SIDE_STEP_BIG : SIDE_STEP;
  const width = {
    [grow]: el._width + step,
    [grow === "ArrowRight" ? "ArrowLeft" : "ArrowRight"]: el._width - step,
    Home: p.minimum,
    End: p.maximum,
  }[ev.key];
  if (width === undefined) return;
  ev.preventDefault();
  sideSet(el, width, true);
}

UI.kind("sidepanel", {
  create(node) {
    const el = UI.h("aside", `ui-sidepanel ${node.p.side}`);
    const body = UI.h("div", "ui-sidepanel-body");
    const h = UI.h("div", "ui-sidepanel-handle");
    h.setAttribute("role", "separator");
    h.setAttribute("aria-orientation", "vertical");
    h.setAttribute("aria-label", "Redimensionar painel lateral");
    h.tabIndex = 0;
    el.append(body, h);
    el._slot = body;
    el._handle = h;
    const sign = () => (el._node.p.side === "left" ? 1 : -1);
    const end = () => {
      el._drag = null;
      el.classList.remove("dragging");
    };
    h.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      h.setPointerCapture(ev.pointerId);
      el._drag = { id: ev.pointerId, from: ev.clientX, width: el._width };
      el.classList.add("dragging");
    });
    h.addEventListener("pointermove", (ev) => {
      if (el._drag?.id === ev.pointerId) sideSet(el, el._drag.width + (ev.clientX - el._drag.from) * sign(), false);
    });
    h.addEventListener("pointerup", (ev) => {
      if (el._drag?.id !== ev.pointerId) return;
      const moved = el._width !== el._drag.width;
      end();
      if (moved) UI.emit(el._node.id, "change", el._width);
    });
    h.addEventListener("pointercancel", () => {
      sideSet(el, el._drag?.width ?? el._width, false);
      end();
    });
    h.addEventListener("keydown", (ev) => sideKeys(el, ev));
    el._node = node; // o núcleo só define _node depois do create; a largura precisa dele
    sideSet(el, node.p.size, false);
    return el;
  },
  update(el, prop, value) {
    if (prop === "side") el.className = `ui-sidepanel ${value}${el._drag ? " dragging" : ""}`;
    else if (prop === "size") {
      if (!el._drag) sideSet(el, value, false);
    } else if (prop === "minimum" || prop === "maximum") sideSet(el, el._width, false);
    else return false;
    return true;
  },
});

// ---- src/kinds/layout.js
// Layout: linha, coluna, grade, estrutura, sidebar, scroll e fit.

UI.kind("row", {
  create(node) {
    const el = UI.h("div", "ui-row");
    el.classList.toggle("wrap", !!node.p.wrap);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "wrap") return false;
    el.classList.toggle("wrap", !!value);
    return true;
  },
});

UI.kind("column", { create: () => UI.h("div", "ui-column") });

function gridColumns(el, p) {
  let cols = "";
  if (p.min_cell != null) cols = `repeat(auto-fill, minmax(min(${UI.size(p.min_cell)}, 100%), 1fr))`;
  else if (typeof p.cols === "number") cols = `repeat(${p.cols}, minmax(0, 1fr))`;
  else if (p.cols) cols = p.cols;
  el.style.gridTemplateColumns = cols;
}

UI.kind("grid", {
  create(node) {
    const el = UI.h("div", "ui-grid");
    gridColumns(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop !== "cols" && prop !== "min_cell") return false;
    gridColumns(el, node.p);
    return true;
  },
});

UI.kind("span", {
  create(node) {
    const el = UI.h("div", "ui-span");
    el.style.gridColumn = `span ${node.p.cols || 1}`;
    el.style.gridRow = `span ${node.p.rows || 1}`;
    return el;
  },
});

// ---------------------------------------------------------------- estrutura

UI.kind("stack", { create: () => UI.h("div", "ui-stack") });
UI.kind("center", { create: () => UI.h("div", "ui-center") });
UI.kind("spacer", { leaf: true, create: () => UI.h("div", "ui-spacer") });
UI.kind("page", {
  create: () => UI.h("main", "ui-page"),
  update(el, prop) {
    if (prop !== "route") return false;
    el.scrollTop = 0; // página nova começa no topo
    UI.replay(el); // e entra com o fade, como se fosse outro nó
    return true;
  },
});

UI.kind("sidebar", {
  create(node) {
    const p = node.p;
    const el = UI.h("aside", "ui-sidebar");
    el.setAttribute("aria-label", p.title || "Barra lateral");
    el.id = `ui-sidebar-${node.id}`;
    el.classList.toggle("collapsed", !!p.collapsed);
    const head = UI.h("div", "ui-sidebar-header");
    const brand = UI.h("div", "ui-sidebar-brand");
    if (p.icon) {
      const logo = UI.h("span", "ui-sidebar-logo");
      logo.append(UI.icon(p.icon, 16));
      brand.append(logo);
    }
    const names = UI.h("div", "ui-sidebar-names");
    names.append(UI.h("span", "ui-sidebar-title", p.title || ""));
    if (p.subtitle) names.append(UI.h("span", "ui-sidebar-subtitle", p.subtitle));
    brand.append(names);
    head.append(brand);
    const body = UI.h("nav", "ui-sidebar-body");
    el.append(head, body);
    el._slot = body;
    return el;
  },
  update(el, prop, value) {
    if (prop !== "collapsed") return false;
    el.classList.toggle("collapsed", !!value);
    return true;
  },
});

// O gatilho fica fora da barra (no cabeçalho): acha a barra da página para o aria-controls.
UI.kind("sidebar-trigger", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("button", "ui-button ghost sm icon-only ui-sidebar-trigger");
    el.type = "button";
    el.setAttribute("aria-label", p.label);
    el.title = p.label;
    el.append(UI.icon(p.icon, 16));
    el.setAttribute("aria-expanded", String(!p.collapsed));
    requestAnimationFrame(() => {
      const bar = document.querySelector(".ui-sidebar");
      if (bar) el.setAttribute("aria-controls", bar.id);
    });
    el.addEventListener("click", () => UI.emit(el._node.id, "change", !el._node.p.collapsed));
    return el;
  },
  update(el, prop, value) {
    if (prop !== "collapsed") return false;
    el.setAttribute("aria-expanded", String(!value));
    return true;
  },
});

UI.kind("sidebar-group", {
  create(node) {
    const el = UI.h("div", "ui-sidebar-group");
    el.setAttribute("role", "group");
    if (node.p.label) {
      const label = UI.h("div", "ui-sidebar-group-label", node.p.label);
      label.id = `ui-sidebar-group-${node.id}`;
      el.setAttribute("aria-labelledby", label.id);
      el.append(label);
    }
    return el;
  },
});

UI.kind("sidebar-footer", { create: () => UI.h("div", "ui-sidebar-footer") });

/** Rola a barra lateral o mínimo para mostrar o item ativo. Só o corpo da barra rola: a página e o foco ficam. */
function revealNav(el) {
  const body = el.closest(".ui-sidebar-body");
  if (!body) return;
  const box = body.getBoundingClientRect();
  const r = el.getBoundingClientRect();
  if (r.height === 0) return; // escondido (barra recolhida em outra aba etc.)
  // o rodapé fica preso por cima do fim da lista: o item não pode parar atrás dele
  const bottom = box.bottom - (body.querySelector(":scope > .ui-sidebar-footer")?.offsetHeight || 0);
  if (r.top < box.top) body.scrollTop += r.top - box.top;
  else if (r.bottom > bottom) body.scrollTop += r.bottom - bottom;
}

function navContent(el, p) {
  el.replaceChildren();
  if (p.icon) el.append(UI.icon(p.icon));
  el.append(UI.h("span", "ui-nav-label", p.text || ""));
  el.classList.toggle("active", !!p.active);
  if (p.active) el.setAttribute("aria-current", "page");
  else el.removeAttribute("aria-current");
  // a barra recolhida esconde o texto: o nome acessível e a dica (data-label) continuam
  el.setAttribute("aria-label", p.text || p.tooltip || "item");
  el.dataset.label = p.text || p.tooltip || "";
  // só quando passa a ser o ativo; no primeiro desenho o item ainda não está na página, então espera o quadro
  if (p.active && !el._wasActive) requestAnimationFrame(() => el.isConnected && revealNav(el));
  el._wasActive = !!p.active;
}

UI.kind("nav-item", {
  leaf: true,
  create(node) {
    const el = UI.h("button", "ui-nav-item");
    el.type = "button";
    navContent(el, node.p);
    el.addEventListener("click", () => UI.emit(el._node.id, "click"));
    return el;
  },
  update(el, prop, _value, node) {
    if (!["text", "icon", "active"].includes(prop)) return false;
    navContent(el, node.p);
    return true;
  },
});

// ---------------------------------------------------------------- Scroll

UI.kind("scroll", {
  create(node) {
    const el = UI.h("div", "ui-scroll");
    el.tabIndex = 0;
    el._follow = !!node.p.follow;
    el._followNow = () => {
      if (el._follow) el.scrollTop = el.scrollHeight;
    };
    new MutationObserver(el._followNow).observe(el, { childList: true, subtree: true, characterData: true });
    queueMicrotask(el._followNow);
    UI.watchScroll(el, node.id);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "follow") return false;
    el._follow = !!value;
    if (value) el._followNow();
    return true;
  },
});

// ---------------------------------------------------------------- Fit

// Mostra só o filho cujo limite (`at`, em px) é o maior que cabe na largura do próprio contêiner.
function paintFit(el) {
  const at = el._node?.p.at || [];
  const width = el.clientWidth;
  let pick = 0;
  at.forEach((min, i) => {
    if (width >= min) pick = i;
  });
  [...el.children].forEach((child, i) => {
    child.classList.toggle("fit-off", i !== pick);
  });
}

UI.kind("fit", {
  create() {
    const el = UI.h("div", "ui-fit");
    new ResizeObserver(() => paintFit(el)).observe(el);
    new MutationObserver(() => paintFit(el)).observe(el, { childList: true });
    return el;
  },
  update(el, prop) {
    if (prop !== "at") return false;
    paintFit(el);
    return true;
  },
});

// ---- src/kinds/navigation.js
// Layout: barras, breadcrumb, aspect, navigation menu e carousel.

// ---------------------------------------------------------------- barras

UI.kind("header", {
  create(node) {
    const el = UI.h("header", "ui-header");
    const title = UI.h("h1", "ui-header-title", node.p.title || "");
    title.hidden = !node.p.title;
    const actions = UI.h("div", "ui-header-actions");
    el.append(title, actions);
    el._title = title;
    el._slot = actions;
    return el;
  },
  update(el, prop, value) {
    if (prop !== "title") return false;
    el._title.textContent = value ?? "";
    el._title.hidden = !value;
    return true;
  },
});

function pageHeaderText(el, p) {
  el._back.hidden = !p.back;
  el._backLabel.textContent = p.back || "";
  UI.rich(el._title, p.title, p.title_html);
  UI.rich(el._desc, p.description, p.description_html);
  el._desc.hidden = !p.description;
}

UI.kind("page-header", {
  create(node) {
    const el = UI.h("div", "ui-page-header");
    const text = UI.h("div", "ui-page-header-text");
    const back = UI.glyph("button", "ui-page-header-back", "left", 14);
    back.type = "button";
    const backLabel = UI.h("span", "", "");
    back.append(backLabel);
    back.addEventListener("click", () => UI.emit(el._node.id, "back"));
    const title = UI.h("h1", "ui-page-header-title");
    const desc = UI.h("p", "ui-page-header-desc");
    text.append(back, title, desc);
    const actions = UI.h("div", "ui-page-header-actions");
    el.append(text, actions);
    Object.assign(el, { _back: back, _backLabel: backLabel, _title: title, _desc: desc, _slot: actions });
    pageHeaderText(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (!["title", "description", "title_html", "description_html", "back"].includes(prop)) return false;
    pageHeaderText(el, node.p);
    return true;
  },
});

UI.kind("statusbar", { create: () => UI.h("footer", "ui-statusbar") });

UI.kind("toolbar", {
  create(node) {
    const el = UI.h("div", "ui-toolbar");
    el.setAttribute("role", "toolbar");
    if (node.p.label) el.setAttribute("aria-label", node.p.label);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "label") return false;
    if (value) el.setAttribute("aria-label", value);
    else el.removeAttribute("aria-label");
    return true;
  },
});

// ---------------------------------------------------------------- Breadcrumb

function renderBreadcrumb(el, p) {
  const list = el._list;
  const items = p.items || [];
  list.replaceChildren();
  items.forEach(([label, value], index) => {
    const li = UI.h("li", "ui-breadcrumb-item");
    if (index === items.length - 1) {
      const span = UI.h("span", "ui-breadcrumb-current", label);
      span.setAttribute("aria-current", "page");
      li.append(span);
    } else {
      const btn = UI.h("button", "ui-breadcrumb-link", label);
      btn.type = "button";
      btn.addEventListener("click", () => UI.emit(el._node.id, "click", value));
      li.append(btn);
    }
    list.append(li);
  });
}

UI.kind("breadcrumb", {
  leaf: true,
  create(node) {
    const el = UI.h("nav", "ui-breadcrumb");
    el.setAttribute("aria-label", node.p.label || "Trilha");
    const list = UI.h("ol", "ui-breadcrumb-list");
    el.append(list);
    el._list = list;
    renderBreadcrumb(el, node.p);
    return el;
  },
  update(el, prop, _value, node) {
    if (prop === "label") el.setAttribute("aria-label", node.p.label || "Trilha");
    if (prop === "items" || prop === "label") {
      renderBreadcrumb(el, node.p);
      return true;
    }
    return false;
  },
});

// ---------------------------------------------------------------- AspectRatio

UI.kind("aspect", {
  create(node) {
    const el = UI.h("div", "ui-aspect");
    el.style.aspectRatio = String(node.p.ratio ?? 16 / 9);
    return el;
  },
  update(el, prop, value) {
    if (prop !== "ratio") return false;
    el.style.aspectRatio = String(value);
    return true;
  },
});

// ---------------------------------------------------------------- NavigationMenu

const NAVMENU_OPEN_MS = 150; // passar o mouse de raspão não abre
const NAVMENU_CLOSE_MS = 300;

UI.kind("navigation-menu", {
  leaf: true,
  create(node) {
    const el = UI.h("nav", "ui-navmenu");
    el.setAttribute("aria-label", node.p.label || "Navegação");
    const list = UI.h("ul", "ui-navmenu-list");
    el._triggers = [];
    list.append(...(node.p.items || []).map((item, g) => navmenuItem(el, node, item, g)));
    el.append(list);
    return el;
  },
});

function navmenuItem(el, node, item, g) {
  const li = UI.h("li", "ui-navmenu-item");
  const trigger = UI.h("button", "ui-navmenu-trigger");
  trigger.type = "button";
  trigger.append(UI.h("span", "", item.title));
  li.append(trigger);
  el._triggers.push(trigger);
  trigger.addEventListener("keydown", (ev) => navmenuTriggerKey(el, trigger, ev));
  if (!item.links) {
    trigger.addEventListener("click", () => UI.emit(el._node.id, `link:${g}`));
    return li;
  }
  trigger.append(UI.icon(UI.ICONS.down, 12));
  trigger.setAttribute("aria-expanded", "false");
  const panel = UI.h("div", "ui-navmenu-content");
  panel.id = `ui-navmenu-${node.id}-${g}`;
  panel.setAttribute("popover", "auto");
  trigger.setAttribute("aria-controls", panel.id);
  trigger.setAttribute("popovertarget", panel.id);
  panel.append(...item.links.map((link, i) => navmenuLink(el, panel, trigger, link, `link:${g}:${i}`)));
  li.append(panel);
  panel.addEventListener("toggle", (ev) => {
    const isOpen = ev.newState === "open";
    trigger.setAttribute("aria-expanded", String(isOpen));
    if (isOpen) positionPanel(panel, trigger, { gap: 6 });
  });
  panel.addEventListener("keydown", (ev) => navmenuPanelKey(panel, trigger, ev));
  let timer = null;
  const later = (open) => {
    clearTimeout(timer);
    timer = setTimeout(
      () => open !== panel.matches(":popover-open") && panel.togglePopover(open),
      open ? NAVMENU_OPEN_MS : NAVMENU_CLOSE_MS,
    );
  };
  li.addEventListener("pointerenter", () => later(true));
  li.addEventListener("pointerleave", () => later(false));
  return li;
}

function navmenuLink(el, panel, trigger, link, event) {
  const btn = UI.h("button", "ui-navmenu-link");
  btn.type = "button";
  const title = UI.h("span", "ui-navmenu-link-title");
  if (link.icon) title.append(UI.icon(link.icon, 16));
  title.append(UI.h("span", "", link.title));
  btn.append(title);
  if (link.description) btn.append(UI.h("span", "ui-navmenu-link-desc", link.description));
  btn.addEventListener("click", () => {
    panel.hidePopover();
    trigger.focus();
    UI.emit(el._node.id, event);
  });
  return btn;
}

function navmenuTriggerKey(el, trigger, ev) {
  const all = el._triggers;
  const i = all.indexOf(trigger);
  if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
    all[(i + (ev.key === "ArrowRight" ? 1 : -1) + all.length) % all.length].focus();
  } else if (ev.key === "ArrowDown" && trigger.getAttribute("aria-controls")) {
    const panel = document.getElementById(trigger.getAttribute("aria-controls"));
    if (!panel.matches(":popover-open")) panel.showPopover();
    panel.querySelector(".ui-navmenu-link")?.focus();
  } else return;
  ev.preventDefault();
}

function navmenuPanelKey(panel, trigger, ev) {
  const links = [...panel.querySelectorAll(".ui-navmenu-link")];
  const i = links.indexOf(document.activeElement);
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
    links[(i + (ev.key === "ArrowDown" ? 1 : -1) + links.length) % links.length]?.focus();
  } else if (ev.key === "Escape") {
    panel.hidePopover();
    trigger.focus();
  } else return;
  ev.preventDefault();
}

// ---------------------------------------------------------------- Carousel

// O slide muda na hora (sem esperar o Python); o `change` só avisa o estado.
const DRAG_START = 6; // px até o gesto virar arrasto
const DRAG_SWIPE = 0.2; // fração da largura que confirma a troca

function carouselDrag(el, viewport) {
  let drag = null;
  viewport.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    drag = { x: ev.clientX, id: ev.pointerId, dx: 0, on: false };
  });
  viewport.addEventListener("pointermove", (ev) => {
    if (!drag || ev.pointerId !== drag.id) return;
    drag.dx = ev.clientX - drag.x;
    if (!drag.on && Math.abs(drag.dx) > DRAG_START) {
      drag.on = true;
      viewport.setPointerCapture(ev.pointerId);
      el.classList.add("dragging");
    }
    if (drag.on) el._slot.style.transform = `translateX(calc(${-el._index * 100}% + ${drag.dx}px))`;
  });
  const end = () => {
    if (!drag) return;
    const { dx, on } = drag;
    drag = null;
    if (!on) return;
    el.classList.remove("dragging");
    const swallow = (ev) => ev.stopPropagation(); // arrasto não é clique
    viewport.addEventListener("click", swallow, true);
    setTimeout(() => viewport.removeEventListener("click", swallow, true));
    const step = Math.abs(dx) > viewport.clientWidth * DRAG_SWIPE ? (dx < 0 ? 1 : -1) : 0;
    carouselGo(el, el._index + step, true);
  };
  viewport.addEventListener("pointerup", end);
  viewport.addEventListener("pointercancel", end);
}

// Troca sozinho a cada `autoplay` segundos; para no hover, no foco e com movimento reduzido.
function carouselAutoplay(el) {
  clearTimeout(el._timer);
  const seconds = Number(el._node.p.autoplay) || 0;
  el._track.setAttribute("aria-live", seconds ? "off" : "polite");
  if (!seconds || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  el._timer = setTimeout(() => {
    if (!el.isConnected) return;
    const count = el._slot.children.length;
    const last = !el._node.p.loop && el._index >= count - 1;
    if (!el._paused && !last) carouselGo(el, el._index + 1, true);
    if (!last) carouselAutoplay(el);
  }, seconds * 1000);
}

function carouselDots(el) {
  const count = el._slot.children.length;
  const on = el._node.p.indicators !== false && count > 1;
  if (!on) return el._dots.replaceChildren();
  if (el._dots.children.length !== count) {
    el._dots.replaceChildren(
      ...Array.from({ length: count }, (_, i) => {
        const dot = UI.h("button", "ui-carousel-dot");
        dot.type = "button";
        dot.setAttribute("aria-label", `Ir para o slide ${i + 1}`);
        dot.addEventListener("click", () => carouselGo(el, i, true));
        return dot;
      }),
    );
  }
  [...el._dots.children].forEach((dot, i) => {
    if (i === el._index) dot.setAttribute("aria-current", "true");
    else dot.removeAttribute("aria-current");
  });
}

UI.kind("carousel", {
  create(node) {
    const el = UI.h("div", "ui-carousel");
    el.tabIndex = 0;
    el.setAttribute("role", "region");
    el.setAttribute("aria-roledescription", "carrossel");
    el.setAttribute("aria-label", node.p.label || "Carrossel");
    const stage = UI.h("div", "ui-carousel-stage");
    const viewport = UI.h("div", "ui-carousel-viewport");
    const track = UI.h("div", "ui-carousel-track");
    viewport.append(track);
    const prev = UI.glyph("button", "ui-carousel-nav prev", "left");
    const next = UI.glyph("button", "ui-carousel-nav next", "right");
    prev.type = next.type = "button";
    prev.setAttribute("aria-label", "Slide anterior");
    next.setAttribute("aria-label", "Próximo slide");
    stage.append(viewport, prev, next);
    const dots = UI.h("div", "ui-carousel-dots");
    el.append(stage, dots);
    Object.assign(el, { _slot: track, _track: track, _dots: dots, _index: node.p.index || 0, _paused: false });
    const go = (step) => carouselGo(el, el._index + step, true);
    prev.addEventListener("click", () => go(-1));
    next.addEventListener("click", () => go(1));
    el.addEventListener("keydown", (ev) => {
      if (ev.target !== el || (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight")) return;
      ev.preventDefault();
      go(ev.key === "ArrowRight" ? 1 : -1);
    });
    for (const [on, paused] of [
      ["pointerenter", true],
      ["pointerleave", false],
      ["focusin", true],
    ]) {
      el.addEventListener(on, () => (el._paused = paused));
    }
    el.addEventListener("focusout", () => (el._paused = el.matches(":hover")));
    carouselDrag(el, viewport);
    return el;
  },
  update(el, prop, value) {
    if (prop === "index") carouselGo(el, value || 0, false);
    else if (prop === "loop" || prop === "indicators") carouselGo(el, el._index, false);
    else if (prop === "autoplay") carouselAutoplay(el);
    else return false;
    return true;
  },
  mounted(el) {
    carouselGo(el, el._index, false);
    carouselAutoplay(el);
  },
});

function carouselGo(el, target, emit) {
  const slides = [...el._slot.children];
  const count = slides.length;
  if (!count) return;
  const loop = !!el._node?.p.loop;
  const index = loop ? (target + count) % count : Math.max(0, Math.min(target, count - 1));
  const changed = index !== el._index;
  el._index = index;
  el._slot.style.transform = `translateX(${-index * 100}%)`;
  slides.forEach((slide, i) => {
    slide.setAttribute("aria-roledescription", "slide");
    // o rótulo próprio do slide fica; só o "N de M" automático é refeito
    if (!slide.hasAttribute("aria-label") || slide.dataset.autolabel) {
      slide.setAttribute("aria-label", `${i + 1} de ${count}`);
      slide.dataset.autolabel = "1";
    }
    slide.inert = i !== index;
  });
  el.querySelector(".ui-carousel-nav.prev").disabled = !loop && index === 0;
  el.querySelector(".ui-carousel-nav.next").disabled = !loop && index === count - 1;
  carouselDots(el);
  if (emit && changed) UI.emit(el._node.id, "change", index);
}

// ---- src/kinds/overlay.js
// Sobreposição: diálogos nativos, sheet e drawer.

// ---------------------------------------------------------------- modal nativo

function applyModalText(el, p) {
  UI.rich(el._title, p.title, p.title_html);
  el._title.hidden = !p.title;
  UI.rich(el._desc, p.description, p.description_html);
  el._desc.hidden = !p.description;
  if (p.title) {
    el.setAttribute("aria-labelledby", el._title.id);
    el.removeAttribute("aria-label");
  } else {
    el.removeAttribute("aria-labelledby");
    el.setAttribute("aria-label", el.classList.contains("ui-sheet") ? "Painel" : "Diálogo");
  }
}

function buildModalHeader(el, node) {
  const p = node.p;
  const head = UI.h("div", "ui-modal-header");
  const titles = UI.h("div", "ui-modal-titles");
  const title = UI.h("h2", "ui-modal-title");
  title.id = `ui-modal-title-${node.id}`;
  const desc = UI.h("p", "ui-modal-desc");
  titles.append(title, desc);
  const close = UI.glyph("button", "ui-modal-close", "x");
  close.type = "button";
  close.setAttribute("aria-label", "Fechar");
  close.addEventListener("click", () => el.close("close"));
  head.append(titles, close);
  el._title = title;
  el._desc = desc;
  applyModalText(el, p);
  return head;
}

const dismissable = (el) => el._node.p.dismissable !== false;

function bindModal(el, onOpen) {
  el.addEventListener("close", () => {
    if (el._syncing) {
      el._syncing = false;
      return;
    }
    UI.emit(el._node.id, "change", false);
  });
  // Clique no fundo: o alvo do clique é o próprio <dialog>.
  el.addEventListener("click", (ev) => {
    if (ev.target === el && dismissable(el)) el.close("backdrop");
  });
  // Esc: o keydown barra o fechar do navegador e o `cancel` cobre o resto (o Chrome fecha no segundo Esc)
  el.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !dismissable(el)) ev.preventDefault();
  });
  el.addEventListener("cancel", (ev) => {
    if (!dismissable(el)) ev.preventDefault();
  });
  el._openModal = () => {
    if (el.open) return;
    el.showModal();
    // como o Radix: foco no primeiro controle do conteúdo, não no X do cabeçalho (autofocus explícito ganha)
    const first = el.querySelector(
      "[autofocus], .ui-modal-body :is(input, textarea, select, button, [tabindex]):not([disabled], [tabindex='-1'])",
    );
    first?.focus();
    onOpen?.();
  };
  el._syncOpen = (value) => {
    if (value) {
      if (!el.open) el._openModal();
    } else if (el.open) {
      el._syncing = true;
      el.close("prop");
    }
  };
}

function openOnMount(el) {
  if (!el._node.p.open) return;
  queueMicrotask(() => {
    if (el.isConnected && el._node.p.open && !el.open) el._openModal();
  });
}

const MODAL_TEXT = ["title", "description", "title_html", "description_html"];
const MODAL_SIZES = ["sm", "md", "lg", "xl", "full"];

// open, textos, tamanho e dismissable (lido na hora do clique ou do Esc) são iguais em todo modal
function modalUpdate(el, prop, value, node) {
  if (prop === "open") el._syncOpen(!!value);
  else if (MODAL_TEXT.includes(prop)) applyModalText(el, node.p);
  else if (prop === "size") {
    for (const size of MODAL_SIZES) el.classList.remove(`size-${size}`);
    el.classList.add(`size-${MODAL_SIZES.includes(value) ? value : "md"}`);
  } else return prop === "dismissable";
  return true;
}

const sizeClass = (p) => (p.size ? ` size-${p.size}` : "");

UI.kind("dialog", {
  leave: true,
  create(node) {
    const el = UI.h("dialog", `ui-modal${sizeClass(node.p)}`);
    el.append(buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    return el;
  },
  update: modalUpdate,
  mounted: openOnMount,
});

const SHEET_SIDES = ["right", "left", "top", "bottom"];

UI.kind("sheet", {
  leave: true,
  create(node) {
    const p = node.p;
    const el = UI.h("dialog", `ui-modal ui-sheet side-${p.side || "right"}${sizeClass(p)}`);
    el.append(buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    return el;
  },
  update(el, prop, value, node) {
    if (prop !== "side") return modalUpdate(el, prop, value, node);
    for (const side of SHEET_SIDES) el.classList.remove(`side-${side}`);
    el.classList.add(`side-${SHEET_SIDES.includes(value) ? value : "right"}`);
    return true;
  },
  mounted: openOnMount,
});

const DRAWER_CLOSE_PX = 100; // arrastou mais que isso para baixo: fecha (como o vaul)

// Arrastar a gaveta para baixo pela alça ou pelo cabeçalho; soltar antes do limite volta ao lugar.
function dragToClose(el) {
  let startY = null;
  const reset = () => {
    startY = null;
    el.style.transform = "";
    el.style.transition = "";
  };
  el.addEventListener("pointerdown", (ev) => {
    if (!ev.target.closest(".ui-drawer-handle, .ui-modal-header") || ev.target.closest("button")) return;
    startY = ev.clientY;
    el.setPointerCapture(ev.pointerId);
    el.style.transition = "none";
  });
  el.addEventListener("pointermove", (ev) => {
    if (startY !== null) el.style.transform = `translateY(${Math.max(0, ev.clientY - startY)}px)`;
  });
  el.addEventListener("pointerup", (ev) => {
    if (startY === null) return;
    const far = dismissable(el) && ev.clientY - startY > DRAWER_CLOSE_PX;
    reset();
    if (far) el.close("drag");
  });
  el.addEventListener("pointercancel", reset);
}

UI.kind("drawer", {
  leave: true,
  create(node) {
    const el = UI.h("dialog", `ui-modal ui-drawer${sizeClass(node.p)}`);
    if (node.p.content) el.dataset.content = node.p.content;
    el.append(UI.h("div", "ui-drawer-handle"), buildModalHeader(el, node));
    const body = UI.h("div", "ui-modal-body");
    el.append(body);
    el._slot = body;
    bindModal(el);
    dragToClose(el);
    return el;
  },
  update(el, prop, value, node) {
    if (prop !== "content") return modalUpdate(el, prop, value, node);
    if (value) el.dataset.content = value;
    else delete el.dataset.content;
    return true;
  },
  mounted: openOnMount,
});

// ---- src/kinds/palette.js
// Sobreposição: paleta de comandos.

// ---------------------------------------------------------------- CommandPalette

const PALETTE_QUERY_DEBOUNCE_MS = 150; // pausa na digitação antes de mandar o texto ao Python (`on_query`)
const PALETTE_QUERY_MAX = 200; // o mesmo limite do Python

function paletteText(value) {
  return String(value).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

// MenuLabel abre um grupo; o grupo (e o título) some quando a busca não deixa nenhum item dele
function paletteGroups(items, query) {
  const groups = [];
  let group = { label: null, items: [] };
  for (const item of items) {
    if (item.label != null) {
      groups.push(group);
      group = { label: item.label, items: [] };
    } else if (!item.sep && (!query || paletteText(item.text).includes(query))) group.items.push(item);
  }
  groups.push(group);
  return groups.filter((g) => g.items.length);
}

function paletteButton(el, item, index) {
  const btn = UI.h("button", `ui-palette-item${item.destructive ? " destructive" : ""}`);
  btn.type = "button";
  btn.id = `ui-palette-${el._node.id}-${item.i}`;
  btn.setAttribute("role", "option");
  btn.setAttribute("aria-selected", String(index === el._active));
  btn.disabled = !!item.disabled;
  if (item.icon) btn.append(UI.icon(item.icon, 16));
  btn.append(UI.h("span", "ui-menu-text", item.text));
  if (item.shortcut) btn.append(menuShortcut(item.shortcut));
  btn.addEventListener("click", () => pickPalette(el, item));
  return btn;
}

function renderPalette(el) {
  const query = paletteText(el._input.value.trim());
  let groups = paletteGroups(el._node.p.items || [], query);
  let filtered = groups.flatMap((g) => g.items);
  const typed = el._input.value.trim();
  if (!filtered.length && typed && el._node.p.submit_label) {
    // `on_submit`: sem item que case, uma linha usa o texto
    const text = el._node.p.submit_label.replace("{query}", typed);
    filtered = [{ i: "submit", text, submit: true }];
    groups = [{ label: null, items: filtered }];
  }
  el._filtered = filtered;
  el._active = Math.min(el._active, Math.max(0, filtered.length - 1));
  el._list.replaceChildren();
  let index = 0;
  for (const group of groups) {
    const box = UI.h("div", "ui-palette-group");
    box.setAttribute("role", "group");
    if (group.label) {
      const title = UI.h("div", "ui-palette-label", group.label);
      title.id = `ui-palette-${el._node.id}-g${index}`;
      box.setAttribute("aria-labelledby", title.id);
      box.append(title);
    }
    for (const item of group.items) box.append(paletteButton(el, item, index++));
    el._list.append(box);
  }
  el._empty.hidden = filtered.length > 0;
  const activeItem = filtered[el._active];
  if (activeItem) el._input.setAttribute("aria-activedescendant", `ui-palette-${el._node.id}-${activeItem.i}`);
  else el._input.removeAttribute("aria-activedescendant");
  el._list.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
}

function paletteFooter() {
  const foot = UI.h("div", "ui-palette-footer");
  foot.setAttribute("aria-hidden", "true");
  for (const [keys, text] of [
    [["up", "down"], "mover"],
    [["Enter"], "abrir"],
    [["Esc"], "fechar"],
  ]) {
    const hint = UI.h("span", "ui-palette-hint");
    hint.append(...keys.map(UI.kbd), text);
    foot.append(hint);
  }
  return foot;
}

// `on_query`: manda o texto depois da pausa; `now` manda já (ao fechar, para o Python não ficar com o texto velho)
function queryPalette(el, now = false) {
  clearTimeout(el._queryTimer);
  const send = () => {
    const text = el._input.value.trim();
    if (text === el._sentQuery) return;
    el._sentQuery = text;
    UI.emit(el._node.id, "query", text);
  };
  if (now) send();
  else el._queryTimer = setTimeout(send, PALETTE_QUERY_DEBOUNCE_MS);
}

function pickPalette(el, item) {
  if (!item || item.disabled) return;
  if (item.submit) UI.emit(el._node.id, "submit", el._input.value.trim());
  else UI.emit(el._node.id, `item:${item.i}`);
  el.close("pick");
}

function paletteKey(el, ev) {
  const items = el._filtered || [];
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
    ev.preventDefault();
    if (!items.length) return;
    const delta = ev.key === "ArrowDown" ? 1 : -1;
    el._active = (el._active + delta + items.length) % items.length;
    renderPalette(el);
  } else if (ev.key === "Enter") {
    ev.preventDefault();
    pickPalette(el, items[el._active]);
  } else if (ev.key === "Escape") {
    ev.preventDefault();
    el.close("escape");
  }
}

// Ctrl+K / ⌘K abre a paleta montada, sem a app registrar nada; um `keys={"ctrl+k": ...}` da app tem prioridade.
document.addEventListener("keydown", (ev) => {
  if (ev.key.toLowerCase() !== "k" || !(ev.ctrlKey || ev.metaKey) || ev.altKey || ev.shiftKey) return;
  if (UI.keys.has("ctrl+k") || UI.keys.has("meta+k")) return;
  const palette = document.querySelector("dialog.ui-palette");
  if (!palette || palette.open) return;
  ev.preventDefault();
  UI.emit(palette._node.id, "change", true);
});

UI.kind("command-palette", {
  leave: true,
  create(node) {
    const el = UI.h("dialog", "ui-modal ui-palette");
    el.setAttribute("aria-label", node.p.placeholder || "Buscar comandos");
    const search = UI.h("div", "ui-palette-search");
    if (node.p.search_icon) search.append(UI.icon(node.p.search_icon, 16));
    const input = UI.h("input", "ui-palette-input");
    input.type = "text";
    input.placeholder = node.p.placeholder || "Buscar...";
    input.maxLength = PALETTE_QUERY_MAX;
    input.setAttribute("aria-label", node.p.placeholder || "Buscar");
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-expanded", "true");
    input.setAttribute("aria-controls", `ui-palette-list-${node.id}`);
    input.setAttribute("aria-autocomplete", "list");
    search.append(input);
    const list = UI.h("div", "ui-palette-list");
    list.id = `ui-palette-list-${node.id}`;
    list.setAttribute("role", "listbox");
    const empty = UI.h("div", "ui-palette-empty", "Nenhum resultado");
    empty.hidden = true;
    el.append(search, list, empty, paletteFooter());
    el._input = input;
    el._list = list;
    el._empty = empty;
    el._active = 0;
    el._filtered = [];
    el._sentQuery = "";
    bindModal(el, () => {
      input.value = "";
      el._active = 0;
      renderPalette(el);
      input.focus();
    });
    el.addEventListener("close", () => {
      input.value = "";
      queryPalette(el, true); // o Python não fica com o texto de antes
    });
    input.addEventListener("input", () => {
      el._active = 0;
      renderPalette(el);
      queryPalette(el);
    });
    input.addEventListener("keydown", (ev) => paletteKey(el, ev));
    return el;
  },
  update(el, prop, value) {
    if (prop === "open") {
      el._syncOpen(!!value);
      return true;
    }
    if (prop === "items") {
      renderPalette(el);
      return true;
    }
    if (prop === "placeholder") {
      el._input.placeholder = value || "";
      return true;
    }
    return false;
  },
  mounted: openOnMount,
});

// ---- src/kinds/pickers.js
// Tags, data, cor, código (OTP) e nota.

// ---------------------------------------------------------------- tags, data, cor

function formPaintTags(chips, values, disabled, onRemove) {
  chips.replaceChildren();
  values.forEach((tag, i) => {
    const chip = UI.h("span", "ui-tag");
    chip.append(UI.h("span", "ui-tag-text", tag));
    const x = UI.glyph("button", "ui-tag-remove", "x", 12);
    x.type = "button";
    x.tabIndex = -1;
    x.disabled = disabled;
    x.setAttribute("aria-label", `Remover ${tag}`);
    x.addEventListener("click", (ev) => {
      ev.stopPropagation();
      onRemove(i);
    });
    chip.append(x);
    chips.append(chip);
  });
}

UI.kind("tags", {
  leaf: true,
  create(node) {
    const p = node.p;
    const id = `ui-control-${node.id}`;
    const wrap = UI.h("div", "ui-field");
    if (p.label) {
      const label = UI.label(p, "label");
      label.htmlFor = id;
      wrap.append(label);
    }
    const box = UI.h("div", "ui-input ui-tags-box");
    const chips = UI.h("span", "ui-tags-chips");
    const input = UI.h("input", "ui-input-control ui-tags-input");
    input.id = id;
    input.placeholder = p.placeholder || "";
    input.disabled = !!p.disabled;
    input.setAttribute("aria-label", p.label || p.placeholder || "Etiquetas");
    box.append(chips, input);
    wrap.append(box);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = input;
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    const st = { values: Array.isArray(p.value) ? [...p.value] : [] };
    const paint = () => formPaintTags(chips, st.values, !!p.disabled, remove);
    const emit = () => UI.emit(wrap._node.id, "change", st.values.slice());
    const remove = (i) => {
      if (i < 0 || i >= st.values.length) return;
      st.values.splice(i, 1);
      paint();
      emit();
      input.focus();
    };
    const add = () => {
      const parts = input.value
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      if (!parts.length || p.disabled) return;
      input.value = "";
      const fresh = [...new Set(parts)].filter((t) => !st.values.includes(t));
      if (!fresh.length) return;
      st.values.push(...fresh);
      paint();
      emit();
    };
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === ",") {
        ev.preventDefault();
        ev.stopPropagation();
        add();
      } else if (ev.key === "Backspace" && input.value === "" && st.values.length) {
        st.values.pop();
        paint();
        emit();
      }
    });
    input.addEventListener("paste", (ev) => {
      const text = ev.clipboardData?.getData("text") || "";
      if (!text.includes(",")) return;
      ev.preventDefault();
      input.value += text;
      add();
    });
    input.addEventListener("blur", add);
    box.addEventListener("click", (ev) => {
      if (!ev.target.closest(".ui-tag-remove")) input.focus();
    });
    paint();
    wrap._tags = { state: st, paint };
    return wrap;
  },
  update(el, prop, value, node) {
    const t = el._tags;
    if (prop === "value") {
      const next = Array.isArray(value) ? value.map(String) : [];
      if (next.length !== t.state.values.length || next.some((v, i) => v !== t.state.values[i])) {
        t.state.values = next;
        t.paint();
      }
    } else if (prop === "disabled") {
      el._control.disabled = !!value;
      t.paint();
    } else if (prop === "placeholder") el._control.placeholder = value || "";
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// "#abc" e "#aabbcc" (com ou sem "#") viram "#rrggbb"; qualquer outra coisa, "".
function colorHex(text) {
  const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec((text || "").trim());
  if (!m) return "";
  const hex = m[1].length === 3 ? [...m[1]].map((c) => c + c).join("") : m[1];
  return `#${hex.toLowerCase()}`;
}

UI.kind("colorpicker", {
  leaf: true,
  create(node) {
    const p = node.p;
    const input = UI.h("input", "ui-color-input");
    input.type = "color";
    input.value = colorHex(p.value) || "#000000";
    input.disabled = !!p.disabled;
    input.setAttribute("aria-label", p.label ? `${p.label} (seletor)` : "Seletor de cor");
    const hex = UI.h("input", "ui-input-control ui-color-hex");
    hex.type = "text";
    hex.value = input.value;
    hex.maxLength = 7;
    hex.spellcheck = false;
    hex.autocomplete = "off";
    hex.disabled = !!p.disabled;
    hex.setAttribute("aria-label", p.label ? `${p.label} (hex)` : "Cor em hex");
    const wrap = formBox(node, input, "ui-color-box");
    input.parentElement.append(hex);
    wrap._hex = hex;
    input.addEventListener("input", () => {
      hex.value = input.value;
      hex.removeAttribute("aria-invalid");
      UI.emit(wrap._node.id, "change", input.value);
    });
    const commit = () => {
      const color = colorHex(hex.value);
      if (!color) return hex.setAttribute("aria-invalid", "true");
      hex.removeAttribute("aria-invalid");
      hex.value = input.value = color;
      UI.emit(wrap._node.id, "change", color);
    };
    hex.addEventListener("change", commit);
    hex.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") commit();
    });
    hex.addEventListener("input", () => hex.removeAttribute("aria-invalid"));
    return wrap;
  },
  update(el, prop, value, node) {
    const input = el._control;
    if (prop === "value") {
      const color = colorHex(value);
      if (color && input.value !== color) input.value = el._hex.value = color;
    } else if (prop === "disabled") input.disabled = el._hex.disabled = !!value;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- OTP, rating e formulário

function formOtpRender(inputs, code) {
  const chars = String(code || "").split("");
  inputs.forEach((input, i) => {
    if (input.value !== (chars[i] || "")) input.value = chars[i] || "";
  });
}

function formOtpController(wrap, inputs) {
  const length = inputs.length;
  const emit = () => {
    const code = inputs.map((input) => input.value).join("");
    UI.emit(wrap._node.id, "change", code);
    if (inputs.every((input) => input.value !== "")) UI.emit(wrap._node.id, "complete", code);
  };
  const fillFrom = (start, text) => {
    const digits = text.replace(/\D/g, "").split("");
    let at = start;
    for (const d of digits) {
      if (at >= length) break;
      inputs[at].value = d;
      at++;
    }
    return Math.min(at, length - 1);
  };
  inputs.forEach((input, i) => {
    input.addEventListener("input", () => {
      const digits = input.value.replace(/\D/g, "");
      if (!digits) {
        input.value = "";
        emit();
        return;
      }
      if (digits.length > 1) fillFrom(i, digits);
      else input.value = digits[0];
      let next = i + 1;
      while (next < length && inputs[next].value !== "") next++;
      inputs[Math.min(next, length - 1)].focus();
      emit();
    });
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Backspace") {
        ev.preventDefault();
        if (input.value !== "") input.value = "";
        else if (i > 0) {
          inputs[i - 1].value = "";
          inputs[i - 1].focus();
        }
        emit();
      } else if (ev.key === "ArrowLeft" && i > 0) {
        ev.preventDefault();
        inputs[i - 1].focus();
      } else if (ev.key === "ArrowRight" && i < length - 1) {
        ev.preventDefault();
        inputs[i + 1].focus();
      }
    });
    input.addEventListener("paste", (ev) => {
      ev.preventDefault();
      const data = ev.clipboardData || window.clipboardData;
      const text = data ? data.getData("text") : "";
      fillFrom(i, text);
      let last = i;
      inputs.forEach((inp, idx) => {
        if (inp.value !== "") last = idx;
      });
      inputs[Math.min(last + 1, length - 1)].focus();
      emit();
    });
    input.addEventListener("focus", () => input.select());
  });
}

UI.kind("otp", {
  leaf: true,
  create(node) {
    const p = node.p;
    const length = p.length || 6;
    const wrap = UI.h("div", "ui-field");
    if (p.label) {
      const label = UI.label(p, "label");
      label.htmlFor = `ui-control-${node.id}`;
      wrap.append(label);
    }
    const group = UI.h("div", "ui-otp");
    group.setAttribute("role", "group");
    if (p.label) group.setAttribute("aria-label", p.label);
    const inputs = [];
    for (let i = 0; i < length; i++) {
      const input = UI.h("input", "ui-otp-input");
      input.type = "text";
      input.inputMode = "numeric";
      input.autocomplete = i === 0 ? "one-time-code" : "off";
      input.maxLength = 1;
      input.disabled = !!p.disabled;
      if (i === 0) input.id = `ui-control-${node.id}`;
      input.setAttribute("aria-label", `Dígito ${i + 1} de ${length}`);
      inputs.push(input);
      group.append(input);
    }
    formOtpRender(inputs, p.value);
    formOtpController(wrap, inputs);
    wrap.append(group);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = inputs[0];
    wrap._otp = { inputs };
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    return wrap;
  },
  update(el, prop, value, node) {
    const o = el._otp;
    if (prop === "value") {
      if (o.inputs.map((input) => input.value).join("") !== (value || "")) formOtpRender(o.inputs, value);
    } else if (prop === "disabled") {
      for (const input of o.inputs) input.disabled = !!value;
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

UI.kind("rating", {
  leaf: true,
  create(node) {
    const p = node.p;
    const max = p.max || 5;
    const wrap = UI.h("div", "ui-field");
    if (p.label) wrap.append(UI.label(p));
    const group = UI.h("div", "ui-rating");
    group.setAttribute("role", "radiogroup");
    group.setAttribute("aria-label", p.label || "Avaliação");
    const st = { value: Number(p.value) || 0 };
    const stars = [];
    const sync = () => {
      stars.forEach((star, i) => {
        const n = i + 1;
        star.setAttribute("aria-checked", String(n === st.value));
        star.classList.toggle("filled", n <= st.value);
        star.tabIndex = n === (st.value || 1) ? 0 : -1;
      });
    };
    const pick = (n, emit) => {
      st.value = n;
      sync();
      if (emit) UI.emit(wrap._node.id, "change", n);
    };
    for (let n = 1; n <= max; n++) {
      const star = UI.glyph("button", "ui-rating-star", "star", 20);
      star.type = "button";
      star.dataset.star = String(n);
      star.setAttribute("role", "radio");
      star.setAttribute("aria-label", `${n} de ${max}`);
      star.disabled = !!p.disabled;
      star.addEventListener("click", () => pick(n, true));
      stars.push(star);
      group.append(star);
    }
    group.addEventListener("keydown", (ev) => {
      if (p.disabled) return;
      const cur = st.value || 0;
      const controls = {
        ArrowRight: () => Math.min(max, cur + 1),
        ArrowUp: () => Math.min(max, cur + 1),
        ArrowLeft: () => Math.max(0, cur - 1),
        ArrowDown: () => Math.max(0, cur - 1),
        Home: () => 1,
        End: () => max,
        Delete: () => 0,
        0: () => 0,
      };
      const next = controls[ev.key];
      if (!next) return;
      ev.preventDefault();
      pick(next(), true);
      const target = stars[Math.max(0, st.value || 1) - 1];
      if (target) target.focus();
    });
    sync();
    wrap.append(group);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = group;
    wrap._rating = { state: st, sync, stars };
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    return wrap;
  },
  update(el, prop, value, node) {
    const r = el._rating;
    if (prop === "value") {
      r.state.value = Number(value) || 0;
      r.sync();
    } else if (prop === "disabled") {
      for (const star of r.stars) star.disabled = !!value;
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---- src/kinds/popover.js
// Sobreposição: popover, menus, dicas, hovercard e menubar.

/** O atalho à direita de um item de menu ou da paleta, com as teclas separadas. */
function menuShortcut(keys) {
  const box = UI.h("span", "ui-menu-shortcut");
  box.append(UI.kbd(keys));
  return box;
}

// Posiciona um painel `popover` junto ao gatilho (`side`: lado; `align`: start, center ou end ao longo dele),
// ou no ponto do clique (menu de contexto). Sem espaço no lado pedido, vira para o oposto.
function positionPanel(panel, trigger, options = {}) {
  const { point = null, gap = 4, side = "bottom", align = "start", shift = 0 } = options;
  const rect = { width: panel.offsetWidth, height: panel.offsetHeight }; // sem o zoom de entrada
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  let left;
  let top;
  if (point) {
    left = point.x;
    top = point.y;
  } else {
    const r = trigger.getBoundingClientRect();
    const along = (start, size, own) =>
      start + (align === "center" ? (size - own) / 2 : align === "end" ? size - own : 0);
    // [posição no lado pedido, posição no lado oposto, limite da janela nesse eixo]
    const across = (before, after, own, limit) => {
      const [want, other] =
        side === "top" || side === "left" ? [before - gap - own, after + gap] : [after + gap, before - gap - own];
      const fits = (at) => at >= 8 && at + own <= limit - 8;
      return fits(want) || !fits(other) ? want : other;
    };
    if (side === "left" || side === "right") {
      left = across(r.left, r.right, rect.width, vw);
      top = along(r.top, r.height, rect.height) + shift;
    } else {
      left = along(r.left, r.width, rect.width) + shift;
      top = across(r.top, r.bottom, rect.height, vh);
    }
  }
  left = Math.max(8, Math.min(left, vw - rect.width - 8));
  top = Math.max(8, Math.min(top, vh - rect.height - 8));
  panel.style.left = `${Math.max(0, left)}px`;
  panel.style.top = `${Math.max(0, top)}px`;
}

// ---------------------------------------------------------------- Popover

UI.kind("popover", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-popover-wrap");
    const trigger = UI.h(
      "button",
      `ui-button ${p.variant} ${p.size} ui-popover-trigger${p.trigger_text ? "" : " icon-only"}`,
    );
    trigger.type = "button";
    if (p.trigger_icon) trigger.append(UI.icon(p.trigger_icon, 16));
    if (p.trigger_text) trigger.append(UI.h("span", "", p.trigger_text));
    else trigger.setAttribute("aria-label", p.tooltip || "Abrir");
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-expanded", "false");
    const panel = UI.h("div", "ui-popover-panel");
    panel.id = `ui-popover-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", p.trigger_text || "Popover");
    trigger.setAttribute("aria-controls", panel.id);
    trigger.setAttribute("popovertarget", panel.id);
    el.append(trigger, panel);
    el._slot = panel;
    panel.addEventListener("toggle", (ev) => {
      const isOpen = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(isOpen));
      if (el._node && el._node.p.open !== undefined && el._node.p.open !== isOpen)
        UI.emit(el._node.id, "change", isOpen);
      if (!isOpen) return;
      positionPanel(panel, trigger, { side: el._node?.p.side, align: el._node?.p.align });
      const focusable = panel.querySelector("button, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])");
      focusable?.focus();
    });
    panel.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape") return;
      ev.preventDefault();
      panel.hidePopover();
      trigger.focus();
    });
    // aberto pela app (open=): espera o gatilho entrar na página para posicionar
    if (p.open) requestAnimationFrame(() => panel.isConnected && panel.showPopover());
    return el;
  },
  update(el, prop, value) {
    if (prop !== "open") return false;
    const panel = el._slot;
    if (value !== panel.matches(":popover-open")) value ? panel.showPopover() : panel.hidePopover();
    return true;
  },
});

// ---------------------------------------------------------------- menus

const RADIO_DOT = '<circle cx="12" cy="12" r="5" fill="currentColor"/>';
const SUB_OPEN_DELAY = 100; // ms com o mouse no item antes de abrir o submenu
const SUB_CLOSE_DELAY = 150; // ms antes de fechar o submenu ao passar para outro item (dá tempo de ir até ele)
const SUB_GRACE_MS = 300; // ms que o ponteiro tem para chegar ao submenu cruzando outros itens
const SUB_GRACE_PX = 8; // folga acima e abaixo do submenu na zona de tolerância
const MENU_ROLES = { check: "menuitemcheckbox", radio: "menuitemradio" };

function menuButton(panel, host, item, root) {
  const btn = UI.h("button", `ui-menu-item${item.destructive ? " destructive" : ""}`);
  btn.type = "button";
  btn.setAttribute("role", MENU_ROLES[item.mode] || "menuitem");
  btn.tabIndex = -1;
  btn.disabled = !!item.disabled;
  btn.dataset.item = item.i;
  if (item.mode) {
    const mark = UI.h("span", "ui-menu-mark");
    mark.append(UI.icon(item.mode === "radio" ? RADIO_DOT : UI.ICONS.check, 14));
    btn.append(mark);
    btn.setAttribute("aria-checked", String(!!item.checked));
  }
  if (item.icon) btn.append(UI.icon(item.icon, 14));
  btn.append(UI.h("span", "ui-menu-text", item.text));
  if (item.shortcut) btn.append(menuShortcut(item.shortcut));
  btn.addEventListener("pointerenter", (ev) => menuHover(panel, btn, item, ev));
  btn.addEventListener("pointermove", (ev) => {
    panel._lastPoint = { x: ev.clientX, y: ev.clientY };
  });
  if (item.sub) menuSub(panel, host, btn, item, root);
  else btn.addEventListener("click", () => menuClick(panel, host, btn, item));
  return btn;
}

function renderMenu(panel, host, node, root = null) {
  panel.replaceChildren();
  const buttons = [];
  for (const item of node.p.items || []) {
    if (item.sep) {
      const sep = UI.h("div", "ui-menu-sep");
      sep.setAttribute("role", "separator");
      panel.append(sep);
    } else if (item.label != null) panel.append(UI.h("div", "ui-menu-label", item.label));
    else {
      const btn = menuButton(panel, host, item, root || panel);
      panel.append(btn);
      buttons.push(btn);
      if (btn._sub) panel.append(btn._sub);
    }
  }
  panel._items = buttons;
  panel._shape = menuShape(node.p.items);
}

// o formato dos itens sem o estado de marcação: se só ele mudou, basta atualizar os ✓ no lugar
const menuShape = (items) => JSON.stringify(items, (key, value) => (key === "checked" ? undefined : value));

function syncMenu(panel, host, items) {
  if (panel._shape !== menuShape(items)) {
    renderMenu(panel, host, { p: { items } });
    return;
  }
  const walk = (list) => {
    for (const item of list || []) {
      if (item.mode)
        panel.querySelector(`[data-item="${item.i}"]`)?.setAttribute("aria-checked", String(!!item.checked));
      if (item.sub) walk(item.sub);
    }
  };
  walk(items);
}

function menuClick(panel, host, btn, item) {
  if (!item.mode) return activateMenu(panel, host, item);
  // marcar e escolher não fecham o menu; o novo estado volta do Python
  const data = item.mode === "check" ? btn.getAttribute("aria-checked") !== "true" : undefined;
  UI.emit(host._node.id, `item:${item.i}`, data);
}

function activateMenu(panel, host, item) {
  const root = panel._root || panel;
  const back = root._returnFocus || root._trigger;
  root.hidePopover();
  back?.focus?.();
  UI.emit(host._node.id, `item:${item.i}`);
}

// O ponteiro está indo para o submenu aberto? Dentro do triângulo entre o último ponto e a borda do submenu.
function towardSub(panel, ev) {
  const from = panel._lastPoint;
  const sub = panel._openSub;
  if (!from || !sub) return false;
  const r = sub.getBoundingClientRect();
  const x = r.left > from.x ? r.left : r.right; // borda do submenu virada para o ponteiro
  const side = (ay, by) => (x - from.x) * (ev.clientY - ay) - (by - ay) * (ev.clientX - from.x);
  const moving = Math.abs(ev.clientX - from.x) > 0 && Math.sign(ev.clientX - from.x) === Math.sign(x - from.x);
  return moving && side(from.y, r.top - SUB_GRACE_PX) >= 0 !== side(from.y, r.bottom + SUB_GRACE_PX) >= 0;
}

// Painel raiz fechou: nenhum timer de submenu pode abrir nada depois.
function menuClosed(panel) {
  clearTimeout(panel._subTimer);
  panel._lastPoint = null;
}

function menuHover(panel, btn, item, ev) {
  clearTimeout(panel._subTimer);
  const open = item.sub && !item.disabled;
  if (!open && !panel._openSub) return;
  if (btn._sub !== panel._openSub && towardSub(panel, ev)) {
    // a caminho do submenu: espera o ponteiro chegar; se parar aqui, vale este item
    panel._subTimer = setTimeout(() => menuHover(panel, btn, item, { clientX: NaN, clientY: NaN }), SUB_GRACE_MS);
    return;
  }
  if (!open || btn._sub !== panel._openSub)
    panel._subTimer = setTimeout(
      () => (open ? menuSubOpen(panel, btn, false) : panel._openSub?.hidePopover()),
      open ? SUB_OPEN_DELAY : SUB_CLOSE_DELAY,
    );
}

function menuSubOpen(panel, btn, focus) {
  const sub = btn._sub;
  if (panel._openSub && panel._openSub !== sub) panel._openSub.hidePopover();
  sub._focus = focus;
  if (sub.matches(":popover-open")) focus && focusFirstItem(sub);
  else sub.showPopover();
  panel._openSub = sub;
}

function menuSub(panel, host, btn, item, root) {
  const sub = UI.h("div", "ui-menu");
  sub.setAttribute("popover", "auto"); // dentro do painel pai: abrir o submenu não fecha o pai
  sub.setAttribute("role", "menu");
  sub._trigger = btn;
  sub._root = root;
  btn._sub = sub;
  btn.setAttribute("aria-haspopup", "menu");
  btn.setAttribute("aria-expanded", "false");
  btn.append(UI.glyph("span", "ui-menu-chevron", "right", 14));
  renderMenu(sub, host, { p: { items: item.sub } }, root);
  btn.addEventListener("click", () => menuSubOpen(panel, btn, true));
  btn.addEventListener("keydown", (ev) => {
    if (ev.key !== "ArrowRight") return;
    ev.preventDefault();
    ev.stopPropagation(); // a barra de menus usaria a seta para trocar de menu
    menuSubOpen(panel, btn, true);
  });
  sub.addEventListener("pointerenter", () => clearTimeout(panel._subTimer));
  sub.addEventListener("keydown", (ev) => {
    ev.stopPropagation(); // o painel pai não pode tratar as teclas do submenu
    if (ev.key !== "ArrowLeft") return menuKeydown(sub, ev);
    ev.preventDefault();
    sub.hidePopover();
    btn.focus();
  });
  sub.addEventListener("toggle", (ev) => {
    const open = ev.newState === "open";
    btn.setAttribute("aria-expanded", String(open));
    if (!open) {
      if (panel._openSub === sub) panel._openSub = null;
      return;
    }
    positionPanel(sub, btn, { side: "right", gap: 2, shift: -5 }); // -5: a borda e o respiro do painel
    if (sub._focus) focusFirstItem(sub);
  });
}

// Digitar uma letra foca o próximo item que começa com ela (volta ao primeiro depois do último).
function menuTypeahead(items, index, key) {
  const label = (btn) => btn.querySelector(".ui-menu-text")?.textContent.trim().toLowerCase() ?? "";
  for (let step = 1; step <= items.length; step++) {
    const at = (index + step) % items.length;
    if (label(items[at]).startsWith(key.toLowerCase())) return at;
  }
  return -1;
}

function menuKeydown(panel, ev) {
  const items = (panel._items || []).filter((b) => !b.disabled);
  if (!items.length) return;
  const index = items.indexOf(document.activeElement);
  let next = null;
  if (ev.key === "ArrowDown") next = index < 0 || index === items.length - 1 ? 0 : index + 1;
  else if (ev.key === "ArrowUp") next = index <= 0 ? items.length - 1 : index - 1;
  else if (ev.key === "Home") next = 0;
  else if (ev.key === "End") next = items.length - 1;
  else if (ev.key === "Escape") {
    ev.preventDefault();
    const back = panel._returnFocus || panel._trigger;
    panel.hidePopover();
    back?.focus?.();
    return;
  } else if (ev.key === "Tab") {
    (panel._root || panel).hidePopover();
    return;
  } else if (ev.key.length === 1 && ev.key !== " " && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
    if (ev.target.matches?.("input, textarea")) return; // a letra é do campo dentro do painel
    next = menuTypeahead(items, index, ev.key);
    if (next < 0) return;
  } else {
    return;
  }
  ev.preventDefault();
  items[next]?.focus();
}

function focusFirstItem(panel) {
  (panel._items || []).find((b) => !b.disabled)?.focus();
}

// Itens novos (✓ que muda): atualiza no lugar, sem fechar o menu aberto.
function menuUpdate(el, prop, value) {
  if (prop !== "items") return false;
  syncMenu(el._panel, el, value);
  return true;
}

UI.kind("dropdown-menu", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-menu-wrap");
    const trigger = UI.h("button", `ui-button outline md${p.trigger ? "" : " icon-only"}`);
    trigger.type = "button";
    if (p.trigger_icon) trigger.append(UI.icon(p.trigger_icon, 16));
    if (p.trigger) trigger.append(UI.h("span", "", p.trigger));
    else trigger.setAttribute("aria-label", p.tooltip || "Menu");
    trigger.setAttribute("aria-haspopup", "menu");
    trigger.setAttribute("aria-expanded", "false");
    const panel = UI.h("div", "ui-menu");
    panel.id = `ui-menu-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "menu");
    trigger.setAttribute("aria-controls", panel.id);
    trigger.setAttribute("popovertarget", panel.id);
    el.append(trigger, panel);
    el._trigger = trigger;
    panel._trigger = trigger;
    el._panel = panel;
    renderMenu(panel, el, node);
    panel.addEventListener("toggle", (ev) => {
      const isOpen = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(isOpen));
      if (!isOpen) return menuClosed(panel);
      positionPanel(panel, trigger, { side: el._node?.p.side, align: el._node?.p.align });
      focusFirstItem(panel);
    });
    panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
    return el;
  },
  update: menuUpdate,
});

UI.kind("context-menu", {
  create(node) {
    const el = UI.h("div", "ui-context-wrap");
    const area = UI.h("div", "ui-context-area");
    const panel = UI.h("div", "ui-menu");
    panel.id = `ui-menu-${node.id}`;
    panel.setAttribute("popover", "auto");
    panel.setAttribute("role", "menu");
    panel._trigger = area;
    el.append(area, panel);
    el._slot = area;
    el._panel = panel;
    renderMenu(panel, el, node);
    area.addEventListener("contextmenu", (ev) => {
      ev.preventDefault();
      panel._returnFocus = document.activeElement;
      const point = { x: ev.clientX, y: ev.clientY };
      if (panel.matches(":popover-open")) {
        positionPanel(panel, area, { point });
        focusFirstItem(panel);
      } else {
        el._menuPoint = point;
        panel.showPopover();
      }
    });
    panel.addEventListener("toggle", (ev) => {
      if (ev.newState !== "open") return menuClosed(panel);
      const point = el._menuPoint;
      el._menuPoint = null;
      positionPanel(panel, area, point ? { point } : {});
      focusFirstItem(panel);
    });
    panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
    return el;
  },
  update: menuUpdate,
});

// ---------------------------------------------------------------- Tooltip

const TIP_GAP = 6;

// Abre depois de `delay` ao passar o mouse, na hora ao focar pelo teclado; fecha ao sair, clicar, rolar ou com Esc.
function tooltipEvents(el, bubble) {
  let timer = null;
  const isOpen = () => bubble.matches(":popover-open");
  const hide = () => {
    clearTimeout(timer);
    if (isOpen()) bubble.hidePopover();
  };
  const show = () => {
    clearTimeout(timer);
    if (isOpen()) return;
    const p = el._node.p;
    bubble.showPopover();
    positionPanel(bubble, el, { side: p.side, align: p.align, gap: TIP_GAP });
  };
  const onKey = (ev) => ev.key === "Escape" && hide();
  bubble.addEventListener("toggle", (ev) => {
    const method = ev.newState === "open" ? "addEventListener" : "removeEventListener";
    document[method]("keydown", onKey);
    window[method]("scroll", hide, true);
  });
  el.addEventListener("pointerenter", () => {
    clearTimeout(timer);
    timer = setTimeout(show, (el._node.p.delay ?? 0.3) * 1000);
  });
  el.addEventListener("pointerleave", hide);
  el.addEventListener("pointerdown", hide);
  el.addEventListener("focusin", (ev) => ev.target.matches(":focus-visible") && show());
  el.addEventListener("focusout", hide);
}

UI.kind("tooltip", {
  create(node) {
    const el = UI.h("span", "ui-tip");
    const bubble = UI.h("span", "ui-tip-bubble", node.p.text || "");
    bubble.id = `ui-tooltip-${node.id}`;
    bubble.setAttribute("role", "tooltip");
    bubble.setAttribute("popover", "manual");
    el.append(bubble);
    tooltipEvents(el, bubble);
    return el;
  },
  update(el, prop, value) {
    if (prop === "text") el.querySelector(".ui-tip-bubble").textContent = value ?? "";
    else if (!["side", "align", "delay"].includes(prop)) return false; // lidos na hora de abrir
    return true;
  },
  mounted(el) {
    const bubble = el.querySelector(".ui-tip-bubble");
    const target = [...el.children].find((child) => child !== bubble);
    const focusable = target?.matches?.("button,a,input,select,textarea,[tabindex]")
      ? target
      : target?.querySelector?.("button,a,input,select,textarea,[tabindex]");
    if (!focusable || !bubble) return;
    const ids = new Set((focusable.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean));
    ids.add(bubble.id);
    focusable.setAttribute("aria-describedby", [...ids].join(" "));
  },
});

// ---------------------------------------------------------------- HoverCard

UI.kind("hovercard-content", {
  create(node) {
    const el = UI.h("div", "ui-hovercard-content");
    el.id = `ui-hovercard-${node.id}`;
    el.setAttribute("popover", "manual");
    el.setAttribute("role", "dialog");
    return el;
  },
});

// Abre e fecha com atraso, como o Radix: passar o mouse de ardor não pisca o cartão.
UI.kind("hovercard", {
  create() {
    const el = UI.h("span", "ui-hovercard");
    let timer = null;
    const panel = () => el.querySelector(":scope > .ui-hovercard-content");
    const trigger = () => [...el.children].find((c) => !c.classList.contains("ui-hovercard-content"));
    const later = (open) => {
      clearTimeout(timer);
      const p = el._node.p;
      timer = setTimeout(() => toggleHoverCard(panel(), trigger(), open), (open ? p.open_delay : p.close_delay) * 1000);
    };
    el.addEventListener("mouseenter", () => later(true));
    el.addEventListener("mouseleave", () => later(false));
    el.addEventListener("focusin", () => later(true));
    el.addEventListener("focusout", (ev) => !el.contains(ev.relatedTarget) && later(false));
    el.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape" || !panel()?.matches(":popover-open")) return;
      clearTimeout(timer);
      toggleHoverCard(panel(), trigger(), false);
    });
    return el;
  },
});

function toggleHoverCard(panel, trigger, open) {
  if (!panel || open === panel.matches(":popover-open")) return;
  if (!open) {
    panel.hidePopover();
    return;
  }
  panel.showPopover();
  positionPanel(panel, trigger);
}

// ---------------------------------------------------------------- Menubar

// Um gatilho por menu (`role=menubar`, foco itinerante): só um fica no Tab, as setas andam entre eles.
UI.kind("menubar", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-menubar");
    el.setAttribute("role", "menubar");
    el.setAttribute("aria-label", node.p.label || "Menu");
    el._menus = (node.p.menus || []).map((menu, m) => menubarMenu(el, node, menu, m));
    return el;
  },
  update(el, prop, value) {
    const same =
      value.length === el._menus.length && value.every((menu, m) => menu.label === el._menus[m].trigger.textContent);
    if (prop !== "menus" || !same) return false;
    for (const [m, menu] of value.entries()) syncMenu(el._menus[m].panel, el, menu.items);
    return true;
  },
});

function menubarMenu(el, node, menu, m) {
  const trigger = UI.h("button", "ui-menubar-trigger", menu.label);
  trigger.type = "button";
  trigger.tabIndex = m === 0 ? 0 : -1;
  trigger.setAttribute("role", "menuitem");
  trigger.setAttribute("aria-haspopup", "menu");
  trigger.setAttribute("aria-expanded", "false");
  const panel = UI.h("div", "ui-menu");
  panel.id = `ui-menubar-${node.id}-${m}`;
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel.setAttribute("aria-label", menu.label);
  panel._trigger = trigger;
  trigger.setAttribute("aria-controls", panel.id);
  trigger.setAttribute("popovertarget", panel.id);
  renderMenu(panel, el, { p: { items: menu.items } });
  el.append(trigger, panel);
  panel.addEventListener("toggle", (ev) => {
    const isOpen = ev.newState === "open";
    trigger.setAttribute("aria-expanded", String(isOpen));
    trigger.classList.toggle("open", isOpen);
    if (!isOpen) return menuClosed(panel);
    positionPanel(panel, trigger);
    focusFirstItem(panel);
  });
  // com um menu aberto, passar o mouse noutro gatilho troca de menu (como numa barra de menus nativa)
  trigger.addEventListener("pointerenter", () => {
    if (el._menus.some((x) => x.panel !== panel && x.panel.matches(":popover-open"))) panel.showPopover();
  });
  trigger.addEventListener("keydown", (ev) => menubarTriggerKey(el, m, ev));
  panel.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") {
      ev.preventDefault();
      menubarOpen(el, m + (ev.key === "ArrowRight" ? 1 : -1));
    } else menuKeydown(panel, ev);
  });
  return { trigger, panel };
}

function menubarIndex(el, m) {
  return (m + el._menus.length) % el._menus.length;
}

function menubarFocus(el, m) {
  const next = menubarIndex(el, m);
  el._menus.forEach((x, i) => {
    x.trigger.tabIndex = i === next ? 0 : -1;
  });
  el._menus[next].trigger.focus();
  return next;
}

function menubarOpen(el, m) {
  el._menus[menubarFocus(el, m)].panel.showPopover();
}

function menubarTriggerKey(el, m, ev) {
  if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") menubarFocus(el, m + (ev.key === "ArrowRight" ? 1 : -1));
  else if (ev.key === "ArrowDown") menubarOpen(el, m);
  else if (ev.key === "Home") menubarFocus(el, 0);
  else if (ev.key === "End") menubarFocus(el, -1);
  else return;
  ev.preventDefault();
}

// ---- src/kinds/select.js
// Select e Combobox: listbox ARIA à mão (sem biblioteca).

// ---------------------------------------------------------------- select (listbox à mão)

// ponto de estado ("dot:success") ou ícone antes do rótulo
// Abre a lista para cima quando não cabe embaixo e cabe em cima.
function formFlip(popup) {
  popup.classList.remove("up");
  const box = popup.getBoundingClientRect();
  const anchor = popup.parentElement.getBoundingClientRect();
  popup.classList.toggle("up", box.bottom > window.innerHeight - 8 && anchor.top - box.height > 8);
}

function optionContent(opt) {
  const parts = [];
  if (opt.dot) parts.push(UI.h("span", `ui-dot ${opt.dot}`));
  else if (opt.icon) parts.push(UI.icon(opt.icon, 14));
  parts.push(opt.label);
  return parts;
}

function formFindOption(options, value) {
  return options.findIndex((opt) => formSame(opt.value, value));
}

// Próximo índice habilitado andando `delta` (com volta); sem nenhum habilitado, devolve `from`.
function formStep(options, from, delta) {
  const n = options.length;
  let i = from;
  for (let k = 0; k < n; k++) {
    i = i < 0 ? (delta > 0 ? 0 : n - 1) : (i + delta + n) % n;
    if (!options[i].disabled) return i;
  }
  return from;
}

function formPaintList(popup, options, isSelected, active) {
  popup.replaceChildren();
  let group = null;
  options.forEach((opt, i) => {
    if (opt.group && opt.group !== group) {
      const head = UI.h("div", "ui-option-group", opt.group);
      head.setAttribute("role", "presentation");
      popup.append(head);
    }
    group = opt.group || null;
    const cls = `ui-option${isSelected(opt) ? " selected" : ""}${i === active ? " active" : ""}${opt.disabled ? " disabled" : ""}`;
    const item = UI.h("div", cls);
    item.append(...optionContent(opt));
    if (isSelected(opt)) item.append(UI.glyph("span", "ui-option-check", "check", 14));
    item.id = `${popup.id}-opt-${i}`;
    item.setAttribute("role", "option");
    item.setAttribute("aria-selected", String(!!isSelected(opt)));
    if (opt.disabled) item.setAttribute("aria-disabled", "true");
    popup.append(item);
  });
}

function formSetActive(popup, trigger, active) {
  const items = popup.querySelectorAll(".ui-option");
  items.forEach((item, i) => {
    item.classList.toggle("active", i === active);
  });
  const cur = active >= 0 ? items[active] : null;
  if (cur) {
    trigger.setAttribute("aria-activedescendant", cur.id);
    cur.scrollIntoView({ block: "nearest" });
  } else trigger.removeAttribute("aria-activedescendant");
}

function formSelectController(wrap, trigger, popup, p, labelSpan) {
  const st = { open: false, active: -1, value: p.value, options: p.options || [] };
  if (p.max_height) popup.style.maxHeight = p.max_height;
  let typed = "";
  let typedTimer = null;
  const syncLabel = () => {
    const i = formFindOption(st.options, st.value);
    labelSpan.replaceChildren(...(i >= 0 ? optionContent(st.options[i]) : [p.placeholder || ""]));
    labelSpan.classList.toggle("placeholder", i < 0);
  };
  const paint = () => {
    formPaintList(popup, st.options, (opt) => formSame(opt.value, st.value), st.active);
    formSetActive(popup, trigger, st.active);
  };
  const move = (delta) => {
    if (!st.options.length) return;
    st.active = formStep(st.options, st.active, delta);
    paint();
  };
  const close = (refocus) => {
    if (!st.open) return;
    st.open = false;
    UI.setOpen(popup, false);
    trigger.setAttribute("aria-expanded", "false");
    trigger.removeAttribute("aria-activedescendant");
    st.active = -1;
    if (refocus) trigger.focus();
  };
  const open = () => {
    if (trigger.disabled || st.open) return;
    st.open = true;
    UI.setOpen(popup, true);
    trigger.setAttribute("aria-expanded", "true");
    const at = formFindOption(st.options, st.value);
    st.active = at >= 0 ? at : formStep(st.options, -1, 1);
    paint();
    formFlip(popup);
  };
  const choose = (i) => {
    const opt = st.options[i];
    if (!opt || opt.disabled) return;
    st.value = opt.value;
    syncLabel();
    close(true);
    if (p.onChoose)
      p.onChoose(opt.value); // select interno de outro componente (calendário)
    else UI.emit(wrap._node.id, "change", opt.value);
  };
  const typeahead = (char) => {
    typed += char.toLowerCase();
    clearTimeout(typedTimer);
    typedTimer = setTimeout(() => {
      typed = "";
    }, 500);
    const n = st.options.length;
    for (let step = 1; step <= n; step++) {
      const i = (Math.max(st.active, -1) + step + n) % n;
      if (!st.options[i].disabled && st.options[i].label.toLowerCase().startsWith(typed)) {
        st.active = i;
        paint();
        break;
      }
    }
  };
  trigger.addEventListener("click", () => (st.open ? close(true) : open()));
  trigger.addEventListener("keydown", (ev) => {
    const key = ev.key;
    if (!st.open) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(key)) {
        ev.preventDefault();
        open();
      }
      return;
    }
    if (key === "ArrowDown" || key === "ArrowUp") {
      ev.preventDefault();
      move(key === "ArrowDown" ? 1 : -1);
    } else if (key === "Enter" || key === " ") {
      ev.preventDefault();
      choose(st.active);
    } else if (key === "Escape") {
      ev.preventDefault();
      ev.stopPropagation();
      close(true);
    } else if (key === "Tab") close(false);
    else if (key === "Home" || key === "End") {
      ev.preventDefault();
      st.active = formStep(st.options, -1, key === "Home" ? 1 : -1);
      paint();
    } else if (key.length === 1 && !ev.ctrlKey && !ev.metaKey && !ev.altKey) typeahead(key);
  });
  popup.addEventListener("mousedown", (ev) => ev.preventDefault());
  popup.addEventListener("click", (ev) => {
    const item = ev.target.closest(".ui-option");
    if (!item || !popup.contains(item)) return;
    choose([...popup.querySelectorAll(".ui-option")].indexOf(item));
  });
  const outside = (ev) => {
    if (!wrap.isConnected) {
      document.removeEventListener("pointerdown", outside);
      return;
    }
    if (!wrap.contains(ev.target)) close(false);
  };
  document.addEventListener("pointerdown", outside);
  syncLabel();
  return {
    state: st,
    sync() {
      syncLabel();
      if (st.open) paint();
    },
    popup,
  };
}

UI.kind("select", {
  leaf: true,
  create(node) {
    const p = node.p;
    const id = `ui-control-${node.id}`;
    const wrap = UI.h("div", "ui-field ui-select-field");
    if (p.label) {
      const label = UI.label(p, "label");
      label.htmlFor = id;
      wrap.append(label);
    }
    const box = UI.h("div", "ui-select");
    box.id = id;
    const trigger = UI.h("button", `ui-select-trigger${p.size === "sm" ? " sm" : ""}`);
    trigger.type = "button";
    trigger.setAttribute("role", "combobox");
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    trigger.setAttribute("aria-controls", `${id}-list`);
    trigger.setAttribute("aria-label", p.label || p.placeholder || "Selecionar");
    trigger.disabled = !!p.disabled;
    const labelSpan = UI.h("span", "ui-select-label");
    const caret = UI.glyph("span", "ui-select-caret", "down");
    caret.setAttribute("aria-hidden", "true");
    trigger.append(labelSpan, caret);
    const popup = UI.h("div", "ui-select-popup");
    popup.id = `${id}-list`;
    popup.setAttribute("role", "listbox");
    if (p.label) popup.setAttribute("aria-label", p.label);
    popup.hidden = true;
    box.append(trigger, popup);
    wrap.append(box);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = trigger;
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    wrap._select = formSelectController(wrap, trigger, popup, p, labelSpan);
    return wrap;
  },
  update(el, prop, value, node) {
    const ctrl = el._select;
    if (prop === "value") {
      ctrl.state.value = value;
      ctrl.sync();
    } else if (prop === "options") {
      ctrl.state.options = value || [];
      ctrl.state.active = Math.min(ctrl.state.active, ctrl.state.options.length - 1);
      ctrl.sync();
    } else if (prop === "size") el._control.classList.toggle("sm", value === "sm");
    else if (prop === "max_height") ctrl.popup.style.maxHeight = value || "";
    else if (prop === "disabled") el._control.disabled = !!value;
    else if (prop === "placeholder") ctrl.sync();
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- combobox (select com busca)

function formComboLabel(options, value) {
  const i = formFindOption(options, value);
  return i >= 0 ? options[i].label : "";
}

function formComboboxController(wrap, input, popup, chips, p) {
  const multi = !!p.multi;
  const st = {
    open: false,
    active: -1,
    query: "",
    options: p.options || [],
    visible: [],
    value: multi ? null : p.value,
    values: multi && Array.isArray(p.value) ? [...p.value] : [],
  };
  const selected = (opt) => (multi ? st.values.some((v) => formSame(v, opt.value)) : formSame(opt.value, st.value));
  const emit = () => UI.emit(wrap._node.id, "change", multi ? st.values.slice() : st.value);
  const textOf = (v) => formComboLabel(st.options, v) || (typeof v === "string" && wrap._node.p.allow_create ? v : "");
  const paint = () => {
    const loading = !!wrap._node.p.loading;
    if (st.visible.length) formPaintList(popup, st.visible, selected, st.active);
    else if (loading) popup.replaceChildren();
    else {
      const empty = UI.h("div", "ui-option-empty", "Nenhuma opção");
      empty.setAttribute("role", "presentation");
      popup.replaceChildren(empty);
    }
    if (loading) {
      const row = UI.h("div", "ui-option-empty ui-option-loading");
      row.setAttribute("role", "presentation");
      row.append(UI.h("span", "ui-spinner-inline"), "Carregando...");
      popup.append(row);
    }
    formSetActive(popup, input, st.open ? st.active : -1);
  };
  // "Criar «texto»" quando o texto digitado não bate com nenhuma opção
  const creatable = (q) => {
    const same = (opt) => opt.label.toLowerCase() === q.toLowerCase() || formSame(opt.value, q);
    return wrap._node.p.allow_create && q && !st.options.some(same) && !st.values.includes(q);
  };
  const refresh = () => {
    const q = st.query.trim();
    st.visible = q ? st.options.filter((opt) => opt.label.toLowerCase().includes(q.toLowerCase())) : st.options.slice();
    if (creatable(q)) st.visible.push({ value: q, label: `Criar «${q}»`, create: true });
    st.active = st.visible.length ? formStep(st.visible, Math.min(st.active, st.visible.length) - 1, 1) : -1;
    paint();
  };
  const paintChips = () => {
    chips.replaceChildren();
    chips.hidden = st.values.length === 0;
    if (!multi) return;
    input.placeholder = st.values.length ? "" : p.placeholder || ""; // com chips, o placeholder só rouba espaço
    for (const v of st.values) {
      const label = formComboLabel(st.options, v) || String(v);
      const chip = UI.h("span", "ui-tag");
      chip.append(UI.h("span", "ui-tag-text", label));
      const x = UI.glyph("button", "ui-tag-remove", "x", 12);
      x.type = "button";
      x.tabIndex = -1;
      x.disabled = !!p.disabled;
      x.setAttribute("aria-label", `Remover ${label}`);
      x.addEventListener("click", (ev) => {
        ev.stopPropagation();
        st.values = st.values.filter((item) => !formSame(item, v));
        paintChips();
        refresh();
        emit();
        input.focus();
      });
      chip.append(x);
      chips.append(chip);
    }
  };
  const restoreInput = () => {
    st.query = "";
    input.value = multi ? "" : textOf(st.value);
  };
  const close = (refocus) => {
    if (!st.open) return;
    st.open = false;
    UI.setOpen(popup, false);
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    st.active = -1;
    restoreInput();
    if (refocus) input.focus();
  };
  const open = () => {
    if (input.disabled || st.open) return;
    st.open = true;
    UI.setOpen(popup, true);
    input.setAttribute("aria-expanded", "true");
    if (!multi) st.query = "";
    st.active = Math.max(0, formFindOption(st.options, st.value));
    refresh();
    formFlip(popup);
  };
  const choose = (i) => {
    const opt = st.visible[i];
    if (!opt || opt.disabled) return;
    if (multi) {
      const at = st.values.findIndex((v) => formSame(v, opt.value));
      if (at >= 0) st.values.splice(at, 1);
      else st.values.push(opt.value);
      paintChips();
      st.query = "";
      input.value = "";
      st.active = i;
      refresh();
      emit();
      input.focus();
    } else {
      st.value = opt.value;
      close(true);
      emit();
    }
  };
  const move = (delta) => {
    if (!st.visible.length) return;
    st.active = formStep(st.visible, st.active, delta);
    paint();
  };
  input.addEventListener("input", () => {
    st.query = input.value;
    if (!st.open) {
      st.open = true;
      UI.setOpen(popup, true);
      input.setAttribute("aria-expanded", "true");
    }
    st.active = -1;
    refresh();
    formFlip(popup);
  });
  input.addEventListener("click", () => {
    if (!st.open) open();
  });
  input.addEventListener("keydown", (ev) => {
    const key = ev.key;
    if (key === "ArrowDown" || key === "ArrowUp") {
      ev.preventDefault();
      if (!st.open) open();
      else move(key === "ArrowDown" ? 1 : -1);
    } else if (key === "Enter") {
      if (st.open) {
        ev.preventDefault();
        if (st.active >= 0) choose(st.active);
      }
    } else if (key === "Escape") {
      if (st.open) {
        ev.preventDefault();
        ev.stopPropagation();
        close(true);
      }
    } else if (key === "Tab") close(false);
    else if (key === "Backspace" && multi && input.value === "" && st.values.length) {
      ev.preventDefault();
      st.values.pop();
      paintChips();
      refresh();
      emit();
    } else if ((key === "Home" || key === "End") && st.open) {
      ev.preventDefault();
      st.active = formStep(st.visible, -1, key === "Home" ? 1 : -1);
      paint();
    }
  });
  popup.addEventListener("mousedown", (ev) => ev.preventDefault());
  popup.addEventListener("click", (ev) => {
    const item = ev.target.closest(".ui-option");
    if (!item || !popup.contains(item)) return;
    choose([...popup.querySelectorAll(".ui-option")].indexOf(item));
  });
  const outside = (ev) => {
    if (!wrap.isConnected) {
      document.removeEventListener("pointerdown", outside);
      return;
    }
    if (!wrap.contains(ev.target)) close(false);
  };
  document.addEventListener("pointerdown", outside);
  paintChips();
  restoreInput();
  return {
    state: st,
    sync(value) {
      if (multi) {
        st.values = Array.isArray(value) ? [...value] : [];
        paintChips();
      } else {
        st.value = value;
        if (!st.open) input.value = textOf(st.value);
      }
      if (st.open) refresh();
    },
    repaint() {
      paintChips();
    },
    setOptions(options) {
      st.options = options || [];
      paintChips();
      if (st.open) refresh();
      else restoreInput();
    },
    repaintList() {
      if (st.open) paint();
    },
  };
}

UI.kind("combobox", {
  leaf: true,
  create(node) {
    const p = node.p;
    const id = `ui-control-${node.id}`;
    const wrap = UI.h("div", "ui-field");
    if (p.label) {
      const label = UI.label(p, "label");
      label.htmlFor = id;
      wrap.append(label);
    }
    const combo = UI.h("div", "ui-combobox");
    const box = UI.h("div", "ui-input ui-combobox-box");
    const chips = UI.h("span", "ui-combobox-chips");
    chips.hidden = true;
    const input = UI.h("input", "ui-input-control ui-combobox-input");
    input.id = id;
    input.type = "text";
    input.autocomplete = "off";
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-haspopup", "listbox");
    input.setAttribute("aria-expanded", "false");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-controls", `${id}-list`);
    input.setAttribute("aria-label", p.label || p.placeholder || "Buscar opção");
    input.placeholder = p.placeholder || "";
    input.disabled = !!p.disabled;
    const caret = UI.glyph("span", "ui-select-caret", "updown");
    caret.setAttribute("aria-hidden", "true");
    box.append(chips, input, caret);
    const popup = UI.h("div", "ui-select-popup");
    popup.id = `${id}-list`;
    popup.setAttribute("role", "listbox");
    if (p.label) popup.setAttribute("aria-label", p.label);
    popup.hidden = true;
    combo.append(box, popup);
    wrap.append(combo);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = input;
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    box.addEventListener("click", (ev) => {
      if (!ev.target.closest(".ui-tag-remove")) input.focus();
    });
    wrap._combobox = formComboboxController(wrap, input, popup, chips, p);
    return wrap;
  },
  update(el, prop, value, node) {
    const ctrl = el._combobox;
    if (prop === "value") ctrl.sync(value);
    else if (prop === "options") ctrl.setOptions(value);
    else if (prop === "loading") ctrl.repaintList();
    else if (prop === "allow_create") ctrl.setOptions(node.p.options);
    else if (prop === "disabled") {
      el._control.disabled = !!value;
      ctrl.repaint();
    } else if (prop === "placeholder") el._control.placeholder = value || "";
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---- src/kinds/sortable.js
// SortableList: arrastar reordena (por ponteiro: o arrastar nativo trava o Qt); no teclado, ↑/↓ na alça movem o item.

const SORT_SLOP = 4; // px antes de virar arrasto

// A linha segue o ponteiro e as vizinhas abrem espaço; ao soltar, o item vai para onde o meio dela parou.
function sortableDrag(el, row, index, ev) {
  if (ev.button !== 0 || el._props.disabled || ev.target.closest(".ui-sortable-remove")) return;
  const rows = [...el._list.children];
  const boxes = rows.map((r) => r.getBoundingClientRect());
  const height = boxes[index].height;
  let to = index;
  let moved = false;
  const move = (e) => {
    const dy = e.clientY - ev.clientY;
    if (!moved && Math.abs(dy) < SORT_SLOP) return;
    if (!moved) {
      moved = true;
      row.setPointerCapture(ev.pointerId);
      row.classList.add("dragging");
      el._list.classList.add("reordering");
    }
    const mid = boxes[index].top + height / 2 + dy;
    to = boxes.filter((b, i) => i !== index && b.top + b.height / 2 < mid).length;
    row.style.transform = `translateY(${dy}px)`;
    rows.forEach((r, i) => {
      if (i === index) return;
      const shift = index < to && i > index && i <= to ? -height : to < index && i >= to && i < index ? height : 0;
      r.style.transform = shift ? `translateY(${shift}px)` : "";
    });
  };
  const end = (e) => {
    row.removeEventListener("pointermove", move);
    row.removeEventListener("pointerup", end);
    row.removeEventListener("pointercancel", end);
    el._list.classList.remove("reordering");
    row.classList.remove("dragging");
    for (const r of rows) r.style.transform = "";
    if (moved && e.type === "pointerup") sortableMove(el, index, to);
  };
  row.addEventListener("pointermove", move);
  row.addEventListener("pointerup", end);
  row.addEventListener("pointercancel", end);
}

function sortableLabel(el, value) {
  const opt = (el._props.options || []).find((o) => formSame(o.value, value));
  return opt ? opt.label : String(value);
}

function sortableEmit(el, next) {
  el._value = next;
  sortableRender(el);
  UI.emit(el._node.id, "change", next);
}

function sortableMove(el, from, to) {
  if (to < 0 || to >= el._value.length || from === to) return;
  const next = el._value.slice();
  next.splice(to, 0, next.splice(from, 1)[0]);
  sortableEmit(el, next);
}

function sortableRow(el, value, index) {
  const p = el._props;
  const label = sortableLabel(el, value);
  const row = UI.h("li", "ui-sortable-item");
  const grip = UI.h("button", "ui-sortable-grip");
  grip.type = "button";
  grip.disabled = !!p.disabled;
  grip._value = value;
  grip.setAttribute("aria-label", `Mover ${label} (${index + 1} de ${el._value.length}); use as setas`);
  grip.append(UI.icon(p.grip_icon, 14));
  grip.addEventListener("keydown", (ev) => {
    if (ev.key !== "ArrowUp" && ev.key !== "ArrowDown") return;
    ev.preventDefault();
    sortableMove(el, index, index + (ev.key === "ArrowUp" ? -1 : 1));
  });
  const remove = UI.glyph("button", "ui-sortable-remove", "x", 14);
  remove.type = "button";
  remove.disabled = !!p.disabled;
  remove.setAttribute("aria-label", `Tirar ${label}`);
  remove.addEventListener("click", () =>
    sortableEmit(
      el,
      el._value.filter((_, i) => i !== index),
    ),
  );
  row.append(grip, UI.h("span", "ui-sortable-index", String(index + 1)), UI.h("span", "ui-sortable-text", label));
  row.append(remove);
  row.addEventListener("pointerdown", (ev) => sortableDrag(el, row, index, ev));
  return row;
}

function sortableRender(el) {
  const p = el._props;
  // redesenhar troca os botões: a alça focada volta a ter foco no mesmo item, onde quer que ele esteja agora
  const grip = document.activeElement?.closest(".ui-sortable-grip");
  const held = grip && el._list.contains(grip) ? grip._value : undefined;
  el._list.replaceChildren(...el._value.map((value, i) => sortableRow(el, value, i)));
  if (held !== undefined) {
    const at = el._value.findIndex((v) => formSame(v, held));
    el._list.children[at]?.querySelector(".ui-sortable-grip")?.focus();
  }
  const rest = (p.options || []).filter((o) => !el._value.some((v) => formSame(v, o.value)));
  el._extra.replaceChildren();
  el._extra.hidden = !rest.length;
  if (rest.length) el._extra.append(UI.h("span", "ui-sortable-extra-label", "Fora:"));
  for (const opt of rest) {
    const add = UI.h("button", "ui-sortable-add");
    add.type = "button";
    add.disabled = !!p.disabled;
    add.setAttribute("aria-label", `Pôr ${opt.label}`);
    add.append(UI.icon(p.plus_icon, 12), opt.label);
    add.addEventListener("click", () => sortableEmit(el, [...el._value, opt.value]));
    el._extra.append(add);
  }
}

UI.kind("sortable-list", {
  leaf: true,
  create(node) {
    const p = node.p;
    const box = UI.h("div", "ui-sortable");
    const list = UI.h("ol", "ui-sortable-list");
    if (p.label) list.setAttribute("aria-label", p.label);
    const extra = UI.h("div", "ui-sortable-extra");
    box.append(list, extra);
    const wrap = UI.field(node, box);
    Object.assign(wrap, { _list: list, _extra: extra, _props: p, _value: (p.value || []).slice() });
    sortableRender(wrap);
    return wrap;
  },
  update(el, prop, _value, node) {
    if (prop !== "value" && prop !== "options") return false;
    el._props = node.p;
    el._value = (node.p.value || []).slice();
    sortableRender(el);
    return true;
  },
});

// ---- src/kinds/timepicker.js
// Seletor de hora: campo digitável + popover com colunas rolantes (hora, minuto, segundo, AM/PM).

const tpPad = (n) => String(n).padStart(2, "0");
const TP_SETTLE = 600; // ms até repintar com o valor do Python, se ele não respondeu à mudança
const TP_TYPED = /^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([ap])?m?$/i;

/** "HH:MM[:SS]" → segundos do dia, ou null. */
function tpSecs(text) {
  const m = /^(\d{2}):(\d{2})(?::(\d{2}))?$/.exec(text || "");
  return m ? Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3] || 0) : null;
}

function tpIso(t, c) {
  const part = `${tpPad((t / 3600) | 0)}:${tpPad(((t / 60) | 0) % 60)}`;
  return c.seconds ? `${part}:${tpPad(t % 60)}` : part;
}

// O que as colunas e o campo precisam saber, tirado das props.
function tpConfig(p) {
  return {
    lo: tpSecs(p.min) ?? 0,
    hi: tpSecs(p.max) ?? 86399,
    step: p.step || 1,
    seconds: !!p.seconds,
    h12: !!p.hour12,
  };
}

function tpText(t, c) {
  const h = (t / 3600) | 0;
  if (!c.h12) return tpIso(t, c);
  const rest = tpIso(t, c).slice(2);
  return `${tpPad(h % 12 || 12)}${rest} ${h >= 12 ? "PM" : "AM"}`;
}

// shortcut: o ajuste só alinha minuto e segundo; se min/max não casam com o passo, a hora fica no limite mais próximo.
function tpFit(t, c) {
  let x = Math.min(Math.max(t, c.lo), c.hi);
  if (!c.seconds) x -= x % 60;
  x -= ((((x / 60) | 0) % 60) % c.step) * 60;
  while (x < c.lo) x += 60 * c.step;
  return x;
}

/** O que foi digitado → segundos do dia, `null` se for inválido ou fora de min/max e do passo. */
function tpParse(text, c) {
  const m = TP_TYPED.exec(text.trim());
  if (!m) return null;
  let h = Number(m[1]);
  if (m[4]) {
    if (h < 1 || h > 12) return null;
    h = (h % 12) + (m[4].toLowerCase() === "p" ? 12 : 0);
  }
  const [min, sec] = [Number(m[2]), Number(m[3] || 0)];
  if (h > 23 || min > 59 || sec > 59 || (sec && !c.seconds)) return null;
  const t = h * 3600 + min * 60 + sec;
  return tpFit(t, c) === t ? t : null;
}

const tpHour = (t) => (t / 3600) | 0;
const tpMinute = (t) => ((t / 60) | 0) % 60;

// Cada coluna: o que mostra, como lê o valor atual, como o escreve num horário e que unidade compara ao validar.
function tpColumns(c) {
  const range = (n, step = 1) => Array.from({ length: Math.ceil(n / step) }, (_, i) => i * step);
  const hours = c.h12 ? [12, ...range(11).map((i) => i + 1)] : range(24);
  const cols = [
    {
      label: "Horas",
      items: hours.map((v) => [v, tpPad(v)]),
      read: (t) => (c.h12 ? tpHour(t) % 12 || 12 : tpHour(t)),
      write: (t, v) => (c.h12 ? (v % 12) + (tpHour(t) >= 12 ? 12 : 0) : v) * 3600 + (t % 3600),
      unit: tpHour,
    },
    {
      label: "Minutos",
      items: range(60, c.step).map((v) => [v, tpPad(v)]),
      read: tpMinute,
      write: (t, v) => tpHour(t) * 3600 + v * 60 + (t % 60),
      unit: (t) => (t / 60) | 0,
    },
  ];
  if (c.seconds) {
    cols.push({
      label: "Segundos",
      items: range(60).map((v) => [v, tpPad(v)]),
      read: (t) => t % 60,
      write: (t, v) => t - (t % 60) + v,
      unit: (t) => t,
    });
  }
  if (c.h12) {
    cols.push({
      label: "Período",
      items: [
        [0, "AM"],
        [1, "PM"],
      ],
      read: (t) => (t >= 43200 ? 1 : 0),
      write: (t, v) => (t % 43200) + v * 43200,
      unit: (t) => (t >= 43200 ? 1 : 0),
    });
  }
  return cols;
}

// Uma coluna rolável (listbox): `items` são os botões na ordem; a seta pula os desabilitados.
function tpBuildColumn(col, pick) {
  const el = UI.h("div", "ui-timepicker-col");
  el.setAttribute("role", "listbox");
  el.setAttribute("aria-label", col.label);
  el.items = col.items.map(([value, text]) => {
    const btn = UI.h("button", "ui-timepicker-item", text);
    btn.type = "button";
    btn.setAttribute("role", "option");
    btn.addEventListener("click", () => pick(col, value));
    return btn;
  });
  el.append(...el.items);
  el.addEventListener("keydown", (ev) => {
    const at = el.items.indexOf(document.activeElement);
    const dir = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
    let next = dir ? at + dir : { Home: 0, End: el.items.length - 1 }[ev.key];
    if (next === undefined || at < 0) return;
    ev.preventDefault();
    while (el.items[next]?.disabled) next += dir || (ev.key === "Home" ? 1 : -1);
    if (el.items[next]) el.items[next].click();
    el.items[next]?.focus();
  });
  return el;
}

/** Monta o painel. `st.v` é o horário em segundos (null sem valor); `onPick(t)` recebe o horário escolhido. */
function tpBuildPanel(c, st, onPick) {
  const panel = UI.h("div", "ui-timepicker-cols");
  const base = () => st.v ?? tpFit(0, c);
  const cols = tpColumns(c);
  const els = cols.map((col) =>
    tpBuildColumn(col, (picked, value) => {
      const t = picked.write(base(), value);
      onPick(tpFit(t, c));
    }),
  );
  panel.append(...els);
  panel.refresh = () => {
    cols.forEach((col, i) => {
      const now = st.v === null ? null : col.read(st.v);
      const chosen = col.items.findIndex(([v]) => v === now);
      els[i].items.forEach((btn, k) => {
        const t = col.write(base(), col.items[k][0]);
        btn.disabled = col.unit(tpFit(t, c)) !== col.unit(t);
        btn.classList.toggle("selected", k === chosen);
        btn.setAttribute("aria-selected", String(k === chosen));
        btn.tabIndex = k === chosen || (chosen < 0 && k === els[i].items.findIndex((b) => !b.disabled)) ? 0 : -1;
      });
    });
  };
  panel.reveal = () => {
    for (const el of els) {
      const on = el.querySelector(".selected");
      if (on) el.scrollTop = on.offsetTop - (el.clientHeight - on.offsetHeight) / 2;
    }
  };
  panel.firstItem = () => els[0].querySelector("[tabindex='0']");
  return panel;
}

function tpSync(wrap, p = wrap._node.p) {
  const tp = wrap._tp;
  tp.input.value = tp.st.v === null ? "" : tpText(tp.st.v, tp.cfg);
  tp.input.removeAttribute("aria-invalid");
  tp.input.placeholder = p.placeholder || `hh:mm${p.seconds ? ":ss" : ""}${p.hour12 ? " AM" : ""}`;
  tp.clear.hidden = tp.st.v === null || !!p.disabled;
  tp.panel.refresh();
}

// Muda o horário (null limpa), atualiza a tela e avisa o Python.
function tpCommit(wrap, t) {
  const tp = wrap._tp;
  if (t === tp.st.v) return tpSync(wrap);
  tp.st.v = t;
  tpSync(wrap);
  UI.emit(wrap._node.id, "change", t === null ? "" : tpIso(t, tp.cfg));
  // o Python recusou (nenhum `update` chegou): volta ao valor dele
  clearTimeout(wrap._settle);
  wrap._settle = setTimeout(() => {
    tp.st.v = tpSecs(wrap._node.p.value);
    tpSync(wrap);
  }, TP_SETTLE);
}

function tpTyped(wrap) {
  const tp = wrap._tp;
  const text = tp.input.value.trim();
  const t = text ? tpParse(text, tp.cfg) : null;
  if (text && t === null) tp.input.setAttribute("aria-invalid", "true");
  else tpCommit(wrap, t);
}

function tpTrigger(p) {
  const trigger = UI.h("button", "ui-input-action ui-timepicker-trigger");
  trigger.type = "button";
  trigger.disabled = !!p.disabled;
  trigger.setAttribute("aria-label", "Abrir seletor de hora");
  trigger.setAttribute("aria-haspopup", "dialog");
  trigger.setAttribute("aria-expanded", "false");
  if (p.clock_icon) trigger.append(UI.icon(p.clock_icon, 16));
  return trigger;
}

UI.kind("timepicker", {
  leaf: true,
  create(node) {
    const p = node.p;
    const cfg = tpConfig(p);
    const input = UI.h("input", "ui-input-control ui-timepicker-input");
    input.type = "text";
    input.autocomplete = "off";
    input.disabled = !!p.disabled;
    const wrap = formBox(node, input, "ui-timepicker");
    const box = input.parentElement;
    const trigger = tpTrigger(p);
    const popup = UI.h("div", "ui-timepicker-panel");
    popup.id = `ui-timepicker-${node.id}`;
    popup.setAttribute("popover", "auto");
    popup.setAttribute("role", "dialog");
    popup.setAttribute("aria-label", "Escolher hora");
    trigger.setAttribute("aria-controls", popup.id);
    trigger.setAttribute("popovertarget", popup.id);
    const st = { v: tpSecs(p.value) };
    const panel = tpBuildPanel(cfg, st, (t) => tpCommit(wrap, t));
    popup.append(panel);
    const clear = UI.h("button", "ui-input-action");
    clear.type = "button";
    clear.setAttribute("aria-label", "Limpar");
    clear.append(UI.icon(UI.ICONS.x, 14));
    clear.addEventListener("click", () => {
      tpCommit(wrap, null);
      input.focus();
    });
    if (p.clearable) box.append(clear);
    box.append(trigger, popup);
    wrap._tp = { input, trigger, popup, panel, cfg, st, clear };
    tpSync(wrap, p);
    input.addEventListener("input", () => input.removeAttribute("aria-invalid"));
    input.addEventListener("change", () => tpTyped(wrap));
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") tpTyped(wrap);
      else if (ev.key === "ArrowDown" && !popup.matches(":popover-open")) {
        ev.preventDefault();
        popup.showPopover();
      }
    });
    popup.addEventListener("toggle", (ev) => {
      const open = ev.newState === "open";
      trigger.setAttribute("aria-expanded", String(open));
      if (!open) return;
      panel.refresh();
      positionPanel(popup, box);
      panel.reveal();
      panel.firstItem()?.focus({ preventScroll: true });
    });
    popup.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape" && ev.key !== "Enter") return;
      ev.preventDefault();
      if (ev.key === "Enter") document.activeElement.closest?.(".ui-timepicker-item")?.click();
      popup.hidePopover();
      trigger.focus();
    });
    return wrap;
  },
  update(el, prop, _value, node) {
    const tp = el._tp;
    clearTimeout(el._settle);
    if (prop === "value") tp.st.v = tpSecs(node.p.value);
    if (["value", "placeholder"].includes(prop)) tpSync(el, node.p);
    else if (prop === "disabled") {
      tp.input.disabled = tp.trigger.disabled = !!node.p.disabled;
      tpSync(el, node.p);
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else if (prop !== "label") return false;
    return true;
  },
});

// ---- src/kinds/transfer.js
// FileUpload (área de soltar arquivos) e TransferList (duas listas com mover entre elas).
// `DROP_NATIVE` (extras.js) e `formSame` (form.js) são de topo do mesmo bundle.

// ---------------------------------------------------------------- FileUpload

const TL_SETTLE = 600; // ms até repintar com o valor do Python, se ele não respondeu à mudança
const UPLOAD_MAX_FILES = 10; // o Python recusa mais que isto por vez

/** O `dataTransfer.files` vira o que o Python aceita: só nome, tamanho e tipo (o caminho vem do transporte nativo). */
const uploadFiles = (list) =>
  [...list].slice(0, UPLOAD_MAX_FILES).map((f) => ({ name: f.name || "arquivo", size: f.size, type: f.type }));

function uploadPaint(el, p) {
  el._icon.replaceChildren(UI.icon(p.upload_icon, 20));
  el._title.textContent = p.title ?? "";
  el._desc.textContent = p.description ?? "";
  el._desc.hidden = !p.description;
  el._pick.disabled = !!p.disabled;
  el.toggleAttribute("data-disabled", !!p.disabled);
  el._list.hidden = !p.files?.length;
  el._list.replaceChildren(
    ...(p.files || []).map((file, index) => {
      const row = UI.h("li", "ui-file-upload-item");
      row.append(UI.icon(p.file_icon, 16), UI.h("span", "ui-file-upload-name", file.name));
      row.lastChild.title = file.name;
      if (file.size) row.append(UI.h("span", "ui-file-upload-size", file.size));
      if (p.removable) {
        const remove = UI.glyph("button", "ui-button ghost icon-only sm ui-file-upload-remove", "x", 14);
        remove.type = "button";
        remove.disabled = !!p.disabled;
        remove.setAttribute("aria-label", `Remover ${file.name}`);
        remove.addEventListener("click", () => {
          UI.emit(el._node.id, "remove", index);
          el._pick.focus();
        });
        row.append(remove);
      }
      return row;
    }),
  );
}

/** Soltar: no nativo o caminho real chega ao Python pelo transporte (`drop`); na web a página manda nome e tamanho. */
function uploadWireDrop(el) {
  const carries = (ev) => [...(ev.dataTransfer?.types || [])].includes("Files");
  el.addEventListener("dragover", (ev) => {
    if (!carries(ev) || el._node.p.disabled) return;
    ev.preventDefault();
    ev.dataTransfer.dropEffect = "copy";
    el.toggleAttribute("data-over", true); // com isto os filhos largam o mouse e o alvo do `drop` é a própria área
  });
  el.addEventListener("dragleave", (ev) => {
    if (!el.contains(ev.relatedTarget)) el.toggleAttribute("data-over", false);
  });
  el.addEventListener("drop", (ev) => {
    if (!carries(ev)) return;
    ev.preventDefault();
    el.toggleAttribute("data-over", false);
    if (!DROP_NATIVE && !el._node.p.disabled) UI.emit(el._node.id, "files", uploadFiles(ev.dataTransfer.files));
  });
}

UI.kind("file-upload", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-file-upload");
    const zone = UI.h("div", "ui-file-upload-zone");
    el._icon = UI.h("span", "ui-file-upload-icon");
    el._title = UI.h("span", "ui-file-upload-title");
    el._desc = UI.h("span", "ui-file-upload-desc");
    el._pick = UI.h("button", "ui-button outline sm", "Escolher");
    el._pick.type = "button";
    zone.append(el._icon, el._title, el._desc, el._pick);
    zone.addEventListener("click", () => !el._node.p.disabled && UI.emit(el._node.id, "pick"));
    el._list = UI.h("ul", "ui-file-upload-list");
    el.append(zone, el._list);
    uploadPaint(el, node.p);
    uploadWireDrop(el);
    return el;
  },
  update(el, _prop, _value, node) {
    uploadPaint(el, node.p);
    return true;
  },
});

// ---------------------------------------------------------------- TransferList

const TL_AVAILABLE = 0;
const TL_CHOSEN = 1;

/** Os itens de cada lado: disponíveis na ordem das opções, escolhidos na ordem em que entraram. */
function transferSides(el) {
  const options = el._node.p.options || [];
  const chosen = (el._local || el._node.p.value || [])
    .map((v) => options.find((o) => formSame(o.value, v)))
    .filter(Boolean);
  return [options.filter((o) => !chosen.includes(o)), chosen];
}

const transferVisible = (items, query) =>
  items.filter((o) => o.label.toLowerCase().includes(query.trim().toLowerCase()));

function transferItem(el, side, option, tabbable) {
  const marked = el._sel[side].has(option.value);
  const row = UI.h("div", "ui-transfer-item");
  row.setAttribute("role", "option");
  row.setAttribute("aria-selected", String(marked));
  row.tabIndex = tabbable ? 0 : -1;
  row._value = option.value;
  const box = UI.h("input", "ui-checkbox");
  box.type = "checkbox";
  box.tabIndex = -1;
  box.checked = marked;
  box.disabled = !!el._node.p.disabled;
  box.setAttribute("aria-hidden", "true");
  row.append(box, UI.h("span", "ui-transfer-label", option.label));
  row.addEventListener("focus", () => (el._cur[side] = option.value));
  row.addEventListener("click", (ev) => {
    ev.preventDefault(); // o clique é da linha toda; o checkbox só mostra o estado
    row.focus();
    transferToggle(el, side, option.value);
  });
  return row;
}

function transferToggle(el, side, value) {
  if (el._node.p.disabled) return;
  const marked = el._sel[side];
  if (!marked.delete(value)) marked.add(value);
  transferPaint(el);
}

/** Leva `values` para o outro lado e avisa o Python com a lista nova de escolhidos. */
function transferMove(el, from, values) {
  if (el._node.p.disabled || !values.length) return;
  const chosen = transferSides(el)[TL_CHOSEN].map((o) => o.value);
  const next =
    from === TL_AVAILABLE ? [...chosen, ...values] : chosen.filter((v) => !values.some((m) => formSame(m, v)));
  el._sel[from].clear();
  el._local = next; // otimista até o Python mandar o valor de volta (`update`)
  transferPaint(el);
  UI.emit(el._node.id, "change", next);
  clearTimeout(el._settle); // o Python recusou (nenhum `update` chegou): volta ao valor dele
  el._settle = setTimeout(() => {
    el._local = null;
    transferPaint(el);
  }, TL_SETTLE);
}

/** Os marcados (na ordem das opções) ou, sem nenhum marcado, só o item em foco. */
function transferMarked(el, side, focused) {
  const items = transferSides(el)[side];
  const marked = items.filter((o) => el._sel[side].has(o.value)).map((o) => o.value);
  return marked.length || focused === undefined ? marked : [focused];
}

function transferKey(el, side, ev) {
  const row = ev.target.closest(".ui-transfer-item");
  if (!row) return;
  const rows = [...row.parentElement.children];
  const at = rows.indexOf(row);
  const go = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: rows.length - 1 }[ev.key];
  if (go !== undefined) {
    ev.preventDefault();
    rows[Math.max(0, Math.min(go, rows.length - 1))].focus();
  } else if (ev.key === " ") {
    ev.preventDefault();
    transferToggle(el, side, row._value);
  } else if (ev.key === "Enter") {
    ev.preventDefault();
    transferMove(el, side, transferMarked(el, side, row._value));
  }
}

function transferPanel(el, side) {
  const box = UI.h("div", "ui-transfer-panel");
  box.setAttribute("role", "group");
  const head = UI.h("div", "ui-transfer-head");
  const all = UI.h("input", "ui-checkbox");
  all.type = "checkbox";
  all.addEventListener("change", () => {
    const { items } = el._panels[side];
    const visible = transferVisible(items, el._q[side]);
    for (const o of visible) el._sel[side][all.checked ? "add" : "delete"](o.value);
    transferPaint(el);
  });
  const title = UI.h("span", "ui-transfer-title");
  const count = UI.h("span", "ui-transfer-count");
  head.append(all, title, count);
  const search = UI.h("div", "ui-input ui-transfer-search");
  const field = UI.h("input", "ui-input-control");
  field.type = "search";
  field.placeholder = "Buscar";
  field.addEventListener("input", () => {
    el._q[side] = field.value;
    transferPaint(el);
  });
  search.append(field);
  const list = UI.h("div", "ui-transfer-list");
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-multiselectable", "true");
  list.addEventListener("keydown", (ev) => transferKey(el, side, ev));
  box.append(head, search, list);
  return { box, all, title, count, search, field, list, items: [] };
}

function transferButton(name, onClick) {
  const btn = UI.h("button", "ui-button outline icon-only sm");
  btn.type = "button";
  btn.addEventListener("click", onClick);
  btn._icon = name;
  return btn;
}

/** O foco sobrevive ao repintar: volta ao mesmo item, ou ao vizinho de quando ele mudou de lado. */
function transferRefocus(el, side, held) {
  const rows = [...el._panels[side].list.children].filter((r) => r._value !== undefined);
  const row = rows.find((r) => formSame(r._value, held.value)) || rows[Math.min(held.index, rows.length - 1)];
  row?.focus();
}

function transferPaint(el) {
  const p = el._node.p;
  const off = !!p.disabled;
  const active = document.activeElement?.closest(".ui-transfer-item");
  const sides = transferSides(el);
  const held = [TL_AVAILABLE, TL_CHOSEN]
    .filter((s) => active && el._panels[s].list.contains(active))
    .map((s) => ({ side: s, value: active._value, index: [...active.parentElement.children].indexOf(active) }))[0];
  for (const side of [TL_AVAILABLE, TL_CHOSEN]) {
    const panel = el._panels[side];
    const items = sides[side];
    const marked = el._sel[side];
    for (const v of [...marked]) if (!items.some((o) => formSame(o.value, v))) marked.delete(v);
    const visible = transferVisible(items, el._q[side]);
    const on = visible.filter((o) => marked.has(o.value)).length;
    const tabbable = visible.some((o) => formSame(o.value, el._cur[side])) ? el._cur[side] : visible[0]?.value;
    panel.items = items;
    panel.box.setAttribute("aria-label", p.titles[side]);
    panel.list.setAttribute("aria-label", p.titles[side]);
    panel.title.textContent = p.titles[side];
    panel.count.textContent = `${marked.size} de ${items.length}`;
    panel.all.checked = !!visible.length && on === visible.length;
    panel.all.indeterminate = on > 0 && on < visible.length;
    panel.all.disabled = off || !visible.length;
    panel.all.setAttribute("aria-label", `Marcar tudo em ${p.titles[side]}`);
    panel.search.hidden = !p.searchable;
    panel.field.disabled = off;
    panel.field.setAttribute("aria-label", `Buscar em ${p.titles[side]}`);
    panel.list.replaceChildren(
      ...(visible.length
        ? visible.map((o) => transferItem(el, side, o, formSame(o.value, tabbable)))
        : [UI.h("p", "ui-transfer-empty", items.length ? "Nada encontrado" : "Vazio")]),
    );
  }
  if (held) transferRefocus(el, held.side, held);
  transferButtons(el, sides, p, off);
}

function transferButtons(el, sides, p, off) {
  const [from0, from1] = [TL_AVAILABLE, TL_CHOSEN];
  const visible = (side) => transferVisible(sides[side], el._q[side]).map((o) => o.value);
  const rules = [
    [el._btns.allRight, `Mover todos para ${p.titles[1]}`, visible(from0).length],
    [el._btns.right, `Mover marcados para ${p.titles[1]}`, transferMarked(el, from0).length],
    [el._btns.left, `Mover marcados para ${p.titles[0]}`, transferMarked(el, from1).length],
    [el._btns.allLeft, `Mover todos para ${p.titles[0]}`, visible(from1).length],
  ];
  for (const [btn, label, count] of rules) {
    btn.disabled = off || !count;
    btn.title = label;
    btn.setAttribute("aria-label", label);
    btn.replaceChildren(UI.icon(p.icons[btn._icon], 16));
  }
  el.toggleAttribute("data-disabled", off);
}

UI.kind("transfer-list", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-transfer");
    el.setAttribute("role", "group");
    Object.assign(el, { _sel: [new Set(), new Set()], _q: ["", ""], _cur: [undefined, undefined], _local: null });
    el._panels = [transferPanel(el, TL_AVAILABLE), transferPanel(el, TL_CHOSEN)];
    const visible = (side) => transferVisible(el._panels[side].items, el._q[side]).map((o) => o.value);
    el._btns = {
      allRight: transferButton("chevrons-right", () => transferMove(el, TL_AVAILABLE, visible(TL_AVAILABLE))),
      right: transferButton("chevron-right", () => transferMove(el, TL_AVAILABLE, transferMarked(el, TL_AVAILABLE))),
      left: transferButton("chevron-left", () => transferMove(el, TL_CHOSEN, transferMarked(el, TL_CHOSEN))),
      allLeft: transferButton("chevrons-left", () => transferMove(el, TL_CHOSEN, visible(TL_CHOSEN))),
    };
    const mid = UI.h("div", "ui-transfer-actions");
    mid.append(...Object.values(el._btns));
    el.append(el._panels[TL_AVAILABLE].box, mid, el._panels[TL_CHOSEN].box);
    el._node = node; // ainda não existe durante o `create`: o desenho precisa de `p`
    transferPaint(el);
    return el;
  },
  update(el, _prop, _value, node) {
    el._node = node;
    clearTimeout(el._settle);
    el._local = null;
    transferPaint(el);
    return true;
  },
});

// ---- src/kinds/treetable.js
// TreeTable: tabela em árvore (treegrid). Com estado ligado o Python manda só as linhas visíveis; sem, manda todas e abrir/fechar é local.

function ttRows(el) {
  return [...el._tt.body.children];
}

function ttCell(col, value, row, first) {
  const cell = dataTableCell(col, value);
  if (!first) return cell;
  const caret = row.kids
    ? UI.glyph("span", "ui-tree-caret", row.open ? "down" : "right", 14)
    : UI.h("span", "ui-tree-caret");
  caret.setAttribute("aria-hidden", "true");
  cell.classList.add("ui-tt-first");
  cell.style.setProperty("--level", String(row.level - 1));
  cell.prepend(caret);
  return cell;
}

function ttRow(el, row) {
  const st = el._tt;
  const tr = UI.h("div", "ui-tt-row");
  tr.setAttribute("role", "row");
  tr.dataset.key = row.id;
  tr.setAttribute("aria-level", String(row.level));
  tr.setAttribute("aria-selected", String(st.selected === row.id));
  if (row.kids) tr.setAttribute("aria-expanded", String(row.open));
  tr.classList.toggle("selected", st.selected === row.id);
  tr.tabIndex = row.id === st.active ? 0 : -1;
  st.cols.forEach((col, i) => {
    tr.append(ttCell(col, row.cells[i], row, i === 0));
  });
  return tr;
}

// Modo local: `st.all` tem todas as linhas e `st.open` os ids abertos; as visíveis saem daí.
function ttShow(st) {
  if (!st.local) {
    st.rows = st.all;
    return;
  }
  const hidden = new Set();
  st.rows = [];
  for (const r of st.all) {
    if (hidden.has(r.parent)) {
      hidden.add(r.id);
      continue;
    }
    const open = r.kids && st.open.has(r.id);
    if (r.kids && !open) hidden.add(r.id);
    st.rows.push({ ...r, open });
  }
}

function ttRender(el) {
  const st = el._tt;
  const hadFocus = el.contains(document.activeElement);
  if (!st.rows.some((r) => r.id === st.active)) {
    const shown = st.rows.some((r) => r.id === st.selected);
    st.active = shown ? st.selected : (st.rows[0]?.id ?? null);
  }
  st.body.replaceChildren(...st.rows.map((r) => ttRow(el, r)));
  if (hadFocus)
    ttRows(el)
      .find((tr) => tr.dataset.key === st.active)
      ?.focus();
}

function ttMove(el, key) {
  const st = el._tt;
  if (key == null) return;
  st.active = key;
  for (const tr of ttRows(el)) tr.tabIndex = tr.dataset.key === key ? 0 : -1;
  ttRows(el)
    .find((tr) => tr.dataset.key === key)
    ?.focus();
}

function ttSelect(el, key) {
  const st = el._tt;
  st.selected = key;
  ttMove(el, key);
  for (const tr of ttRows(el)) {
    const on = tr.dataset.key === key;
    tr.classList.toggle("selected", on);
    tr.setAttribute("aria-selected", String(on));
  }
  UI.emit(el._node.id, "pick", key);
}

function ttToggle(el, key, open) {
  const st = el._tt;
  st.active = key;
  if (st.local) {
    if (open) st.open.add(key);
    else st.open.delete(key);
    ttShow(st);
    ttRender(el);
  }
  UI.emit(el._node.id, "toggle", [key, open]);
}

function ttKey(el, ev) {
  const st = el._tt;
  const tr = ev.target.closest(".ui-tt-row");
  const at = st.rows.findIndex((r) => r.id === tr?.dataset.key);
  if (at < 0) return;
  const row = st.rows[at];
  let handled = true;
  if (ev.key === "ArrowDown") ttMove(el, st.rows[Math.min(st.rows.length - 1, at + 1)].id);
  else if (ev.key === "ArrowUp") ttMove(el, st.rows[Math.max(0, at - 1)].id);
  else if (ev.key === "Home") ttMove(el, st.rows[0].id);
  else if (ev.key === "End") ttMove(el, st.rows[st.rows.length - 1].id);
  else if (ev.key === "ArrowRight" && row.kids) {
    if (row.open) ttMove(el, st.rows[at + 1].id);
    else ttToggle(el, row.id, true);
  } else if (ev.key === "ArrowLeft" && (row.open || row.parent)) {
    if (row.open) ttToggle(el, row.id, false);
    else ttMove(el, row.parent);
  } else if (ev.key === "Enter" || ev.key === " ") ttSelect(el, row.id);
  else handled = false;
  if (handled) ev.preventDefault();
}

UI.kind("treetable", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-table ui-treetable");
    el.setAttribute("role", "treegrid");
    if (p.label) el.setAttribute("aria-label", p.label);
    el.style.setProperty("--tcols", dataCols(p, null));
    el.style.setProperty("--rowh", "40px");
    const head = UI.h("div", "ui-table-head");
    head.setAttribute("role", "row");
    for (const col of p.columns || []) {
      const cell = UI.h("div", `ui-table-head-cell align-${col.align || "left"}`, col.label);
      cell.setAttribute("role", "columnheader");
      head.append(cell);
    }
    const body = UI.h("div", "ui-table-body");
    body.setAttribute("role", "rowgroup");
    el.append(head, body);
    el._tt = {
      cols: p.columns || [],
      body,
      all: p.rows || [],
      rows: [],
      local: !!p.local,
      open: new Set((p.rows || []).filter((r) => r.open).map((r) => r.id)),
      selected: p.selected ?? null,
      active: p.selected ?? null,
    };
    ttShow(el._tt);
    el.addEventListener("click", (ev) => {
      const tr = ev.target.closest(".ui-tt-row");
      const row = el._tt.rows.find((r) => r.id === tr?.dataset.key);
      if (!row) return;
      if (row.kids && ev.target.closest(".ui-tree-caret")) ttToggle(el, row.id, !row.open);
      else ttSelect(el, row.id);
    });
    el.addEventListener("keydown", (ev) => ttKey(el, ev));
    ttRender(el);
    return el;
  },
  update(el, prop, value) {
    const st = el._tt;
    if (prop === "rows") {
      st.all = value || [];
      if (st.local) st.open = new Set(st.all.filter((r) => r.open).map((r) => r.id));
      ttShow(st);
    } else if (prop === "selected") st.selected = value ?? null;
    else return false;
    ttRender(el);
    return true;
  },
});

// ---- src/kinds/whiteboard-shapes.js
// Whiteboard: geometria e desenho das formas em SVG, sem estado. O que whiteboard.js usa fica em UI.wb.

const WB_NS = "http://www.w3.org/2000/svg";
const WB_ARROW = 14; // comprimento da ponta da seta
const WB_HANDLE = 9; // px do lado de uma alça
const WB_CHAR_W = 8.5; // largura média de uma letra, para o tamanho de um texto solto
const WB_LINE_H = 21; // altura de uma linha de texto
const WB_NAMES = {
  rect: "Retângulo",
  ellipse: "Elipse",
  diamond: "Losango",
  line: "Linha",
  arrow: "Seta",
  pen: "Traço livre",
  text: "Texto",
  note: "Nota",
};
const WB_HANDLES = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];
const WB_ROUND = (n) => Math.round(n * 100) / 100;

function wbEl(tag, attrs = {}) {
  const e = document.createElementNS(WB_NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  return e;
}

/** A caixa de uma forma (linhas podem ter w e h negativos). */
function wbBox(s) {
  return { x: Math.min(s.x, s.x + s.w), y: Math.min(s.y, s.y + s.h), w: Math.abs(s.w), h: Math.abs(s.h) };
}

function wbUnion(list) {
  const boxes = list.map(wbBox);
  const x = Math.min(...boxes.map((b) => b.x));
  const y = Math.min(...boxes.map((b) => b.y));
  const x2 = Math.max(...boxes.map((b) => b.x + b.w));
  const y2 = Math.max(...boxes.map((b) => b.y + b.h));
  return { x, y, w: x2 - x, h: y2 - y };
}

function wbIntersects(a, b) {
  return a.x <= b.x + b.w && b.x <= a.x + a.w && a.y <= b.y + b.h && b.y <= a.y + a.h;
}

/** Leva a forma de uma caixa para outra (mover e redimensionar); o traço livre escala os pontos junto. */
function wbScale(s, from, to) {
  const sx = from.w ? to.w / from.w : 1;
  const sy = from.h ? to.h / from.h : 1;
  return {
    ...s,
    x: to.x + (s.x - from.x) * sx,
    y: to.y + (s.y - from.y) * sy,
    w: s.w * sx,
    h: s.h * sy,
    points: s.points.map(([px, py]) => [px * sx, py * sy]),
  };
}

/** Tamanho estimado de um texto solto (sem medir no DOM). */
function wbTextSize(text) {
  const lines = text.split("\n");
  return { w: Math.max(40, Math.max(...lines.map((l) => l.length)) * WB_CHAR_W + 4), h: lines.length * WB_LINE_H };
}

function wbArrowHead(s) {
  const x2 = s.x + s.w;
  const y2 = s.y + s.h;
  const a = Math.atan2(s.h, s.w);
  const side = (d) => `${x2 - WB_ARROW * Math.cos(a + d)} ${y2 - WB_ARROW * Math.sin(a + d)}`;
  return `M${side(0.45)} L${x2} ${y2} L${side(-0.45)}`;
}

function wbBody(s) {
  const { x, y, w, h } = s;
  switch (s.type) {
    case "ellipse":
      return [wbEl("ellipse", { cx: x + w / 2, cy: y + h / 2, rx: w / 2, ry: h / 2 })];
    case "diamond":
      return [
        wbEl("polygon", { points: `${x + w / 2},${y} ${x + w},${y + h / 2} ${x + w / 2},${y + h} ${x},${y + h / 2}` }),
      ];
    case "line":
    case "arrow": {
      const body = [wbEl("line", { x1: x, y1: y, x2: x + w, y2: y + h })];
      if (s.type === "arrow") body.push(wbEl("path", { d: wbArrowHead(s), fill: "none" }));
      return body;
    }
    case "pen":
      return [
        wbEl("path", {
          d: s.points.map(([px, py], i) => `${i ? "L" : "M"}${x + px} ${y + py}`).join(" "),
          fill: "none",
        }),
      ];
    case "text":
      return [];
    default:
      return [wbEl("rect", { x, y, width: w, height: h, rx: s.type === "note" ? 2 : 6 })];
  }
}

function wbLabel(s) {
  const fo = wbEl("foreignObject", { x: s.x, y: s.y, width: Math.max(s.w, 1), height: Math.max(s.h, 1) });
  const div = document.createElement("div");
  div.className = "ui-wb-label";
  div.textContent = s.text; // sempre texto, nunca HTML
  fo.append(div);
  return fo;
}

/** O `<g>` de uma forma. `opts`: selected, editing (o texto some enquanto o editor está aberto). */
function wbDraw(s, opts = {}) {
  const g = wbEl("g", { class: `ui-wb-shape ui-wb-${s.type} ui-wb-c-${s.color}${s.fill ? " ui-wb-filled" : ""}` });
  g.dataset.sid = s.id;
  g.setAttribute("tabindex", "0");
  g.setAttribute("role", "button");
  g.setAttribute("aria-pressed", opts.selected ? "true" : "false");
  g.setAttribute("aria-label", s.text ? `${WB_NAMES[s.type]}: ${s.text.slice(0, 60)}` : WB_NAMES[s.type]);
  const body = wbBody(s);
  if (s.type === "line" || s.type === "arrow" || s.type === "pen") {
    const hit = body[0].cloneNode();
    hit.setAttribute("class", "ui-wb-hit");
    g.append(hit);
  } else if (s.type === "text") {
    g.append(wbEl("rect", { x: s.x, y: s.y, width: s.w, height: s.h, class: "ui-wb-hit" }));
  }
  g.append(...body);
  if (s.text && !opts.editing && s.type !== "line" && s.type !== "arrow" && s.type !== "pen") g.append(wbLabel(s));
  return g;
}

/** Moldura da seleção e as 8 alças, em px de tela (`b` é a caixa na tela). */
function wbOverlay(b, handles) {
  const g = wbEl("g");
  g.append(wbEl("rect", { class: "ui-wb-selbox", x: b.x, y: b.y, width: b.w, height: b.h }));
  if (!handles) return g;
  const at = { w: b.x, n: b.y, e: b.x + b.w, s: b.y + b.h, cx: b.x + b.w / 2, cy: b.y + b.h / 2 };
  for (const name of WB_HANDLES) {
    const x = name.includes("w") ? at.w : name.includes("e") ? at.e : at.cx;
    const y = name.includes("n") ? at.n : name.includes("s") ? at.s : at.cy;
    const h = wbEl("rect", {
      class: `ui-wb-handle ui-wb-h-${name}`,
      x: x - WB_HANDLE / 2,
      y: y - WB_HANDLE / 2,
      width: WB_HANDLE,
      height: WB_HANDLE,
      rx: 2,
    });
    h.dataset.handle = name;
    g.append(h);
  }
  return g;
}

UI.wb = {
  el: wbEl,
  box: wbBox,
  union: wbUnion,
  intersects: wbIntersects,
  scale: wbScale,
  textSize: wbTextSize,
  draw: wbDraw,
  overlay: wbOverlay,
  round: WB_ROUND,
};

// ---- src/kinds/whiteboard-tools.js
// Whiteboard: gestos do ponteiro (pan, selecionar, mover, redimensionar, desenhar, apagar). Chamados por whiteboard.js.

const WB_DRAG = 3; // px antes de o clique virar arrasto
const WB_PEN_DIST = 3; // px de tela mínimos entre dois pontos do traço livre
const WB_MIN_SIZE = 8; // menor lado ao redimensionar, em unidades do quadro
const WB_SIZES = { rect: [120, 80], ellipse: [120, 80], diamond: [120, 90], note: [170, 130] }; // clique sem arrastar
const WB_FILLABLE = new Set(["rect", "ellipse", "diamond"]);
const WB_MAX_SHAPES = 2000; // o mesmo limite do Python
const WB_MAX_POINTS = 2000;
const WB_MAX_TOTAL_POINTS = 200_000; // pontos de todos os traços do quadro, o mesmo limite do Python
const WB_MAX_COORD = 1_000_000;

const wbId = () => `s${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

/** O ponto do ponteiro em coordenadas do quadro (limitado ao que o Python aceita). */
function wbPoint(el, ev) {
  const r = el._svg.getBoundingClientRect();
  const v = el._view;
  const c = (n) => Math.max(-WB_MAX_COORD, Math.min(WB_MAX_COORD, n));
  return { x: c((ev.clientX - r.left - v.x) / v.z), y: c((ev.clientY - r.top - v.y) / v.z) };
}

const wbUsed = (list) => list.reduce((n, s) => n + s.points.length, 0);

const wbPointsWarn = () =>
  UI.toast({
    text: "Limite de pontos do quadro atingido",
    description: "Apague traços para desenhar mais.",
    tone: "warning",
  });

/** Cabem `extra` pontos a mais no quadro? Se não, avisa pela região de avisos (aria-live) e devolve `true`. */
function wbPointsFull(list, extra) {
  const full = wbUsed(list) + extra.length > WB_MAX_TOTAL_POINTS;
  if (full) wbPointsWarn();
  return full;
}

const wbFar = (a, b) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) >= WB_DRAG;

/** Segue o ponteiro (capturado no quadro) até soltar; `up(evento, cancelado)` fecha o gesto. */
function wbGesture(el, ev, move, up) {
  const svg = el._svg;
  try {
    svg.setPointerCapture(ev.pointerId);
  } catch {
    // ponteiro sintético: sem captura, os eventos seguem chegando ao quadro
  }
  el._busy = true;
  const end = (e) => {
    svg.removeEventListener("pointermove", move);
    svg.removeEventListener("pointerup", end);
    svg.removeEventListener("pointercancel", end);
    el._busy = false;
    up(e, e.type === "pointercancel");
    wbSync(el); // já manda ao soltar, sem esperar a pausa, e adota o que o Python gravou durante o gesto
  };
  svg.addEventListener("pointermove", move);
  svg.addEventListener("pointerup", end);
  svg.addEventListener("pointercancel", end);
}

function wbPan(el, ev) {
  const v0 = { ...el._view };
  el._svg.classList.add("panning");
  wbGesture(
    el,
    ev,
    (e) => {
      el._view.x = v0.x + e.clientX - ev.clientX;
      el._view.y = v0.y + e.clientY - ev.clientY;
      wbView(el);
    },
    () => el._svg.classList.remove("panning"),
  );
}

function wbMove(el, ev) {
  const before = el._shapes;
  const p0 = wbPoint(el, ev);
  let moved = false;
  wbGesture(
    el,
    ev,
    (e) => {
      moved ||= wbFar(e, ev);
      if (!moved) return;
      const p = wbPoint(el, e);
      const [dx, dy] = [p.x - p0.x, p.y - p0.y];
      el._shapes = before.map((s) => (el._sel.has(s.id) ? { ...s, x: s.x + dx, y: s.y + dy } : s));
      wbRender(el);
    },
    () => moved && wbRecord(el, before),
  );
}

/** A caixa nova ao arrastar a alça `handle` até `p`; `keep` (Shift) mantém a proporção nos cantos. */
function wbResized(bb, handle, p, keep) {
  let [l, t, r, b] = [bb.x, bb.y, bb.x + bb.w, bb.y + bb.h];
  if (bb.w && handle.includes("w")) l = Math.min(p.x, r - WB_MIN_SIZE);
  if (bb.w && handle.includes("e")) r = Math.max(p.x, l + WB_MIN_SIZE);
  if (bb.h && handle.includes("n")) t = Math.min(p.y, b - WB_MIN_SIZE);
  if (bb.h && handle.includes("s")) b = Math.max(p.y, t + WB_MIN_SIZE);
  if (keep && handle.length === 2 && bb.w && bb.h) {
    const k = Math.max((r - l) / bb.w, (b - t) / bb.h);
    if (handle.includes("w")) l = bb.x + bb.w - bb.w * k;
    else r = bb.x + bb.w * k;
    if (handle.includes("n")) t = bb.y + bb.h - bb.h * k;
    else b = bb.y + bb.h * k;
  }
  return { x: l, y: t, w: r - l, h: b - t };
}

function wbResize(el, ev, handle) {
  const before = el._shapes;
  const bb = UI.wb.union(before.filter((s) => el._sel.has(s.id)));
  wbGesture(
    el,
    ev,
    (e) => {
      const to = wbResized(bb, handle, wbPoint(el, e), e.shiftKey);
      el._shapes = before.map((s) => (el._sel.has(s.id) ? UI.wb.scale(s, bb, to) : s));
      wbRender(el);
    },
    () => wbRecord(el, before),
  );
}

function wbMarquee(el, ev) {
  const base = ev.shiftKey ? new Set(el._sel) : new Set();
  const r = el._svg.getBoundingClientRect();
  const a = wbPoint(el, ev);
  let moved = false;
  if (!ev.shiftKey) wbSelect(el, base);
  wbGesture(
    el,
    ev,
    (e) => {
      moved ||= wbFar(e, ev);
      if (!moved) return;
      const [x, y] = [Math.min(ev.clientX, e.clientX) - r.left, Math.min(ev.clientY, e.clientY) - r.top];
      el._marquee = { x, y, w: Math.abs(e.clientX - ev.clientX), h: Math.abs(e.clientY - ev.clientY) };
      const b = wbPoint(el, e);
      const box = { x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(a.x - b.x), h: Math.abs(a.y - b.y) };
      const hits = el._shapes.filter((s) => UI.wb.intersects(box, UI.wb.box(s))).map((s) => s.id);
      wbSelect(el, new Set([...base, ...hits]));
    },
    () => {
      el._marquee = null;
      wbView(el);
    },
  );
}

function wbDownSelect(el, ev) {
  const handle = ev.target.closest("[data-handle]");
  if (handle) return wbResize(el, ev, handle.dataset.handle);
  const sid = ev.target.closest("[data-sid]")?.dataset.sid;
  if (!sid) return wbMarquee(el, ev);
  const next = new Set(el._sel);
  if (ev.shiftKey && next.delete(sid)) return wbSelect(el, next);
  wbSelect(el, ev.shiftKey ? next.add(sid) : el._sel.has(sid) ? next : new Set([sid]));
  wbMove(el, ev);
}

const wbNew = (el, type, p) => ({
  id: wbId(),
  type,
  x: p.x,
  y: p.y,
  w: 0,
  h: 0,
  points: [],
  text: "",
  color: el._color,
  fill: el._fill && WB_FILLABLE.has(type),
});

function wbFinish(el, id, before) {
  wbSelect(el, new Set([id]));
  wbSetTool(el, "select");
  wbRecord(el, before);
  wbRender(el);
}

function wbDownDraw(el, ev) {
  if (el._shapes.length >= WB_MAX_SHAPES) return;
  const before = el._shapes;
  const p0 = wbPoint(el, ev);
  const type = el._tool;
  const linear = type === "line" || type === "arrow";
  const s = wbNew(el, type, p0);
  let moved = false;
  el._shapes = [...before, s];
  wbRender(el);
  wbGesture(
    el,
    ev,
    (e) => {
      const p = wbPoint(el, e);
      moved ||= wbFar(e, ev);
      const [dx, dy] = [p.x - p0.x, p.y - p0.y];
      const next = linear
        ? { ...s, w: dx, h: dy }
        : { ...s, x: Math.min(p0.x, p.x), y: Math.min(p0.y, p.y), w: Math.abs(dx), h: Math.abs(dy) };
      el._shapes = [...before, next];
      wbRender(el);
    },
    (_e, cancelled) => {
      if (cancelled || (linear && !moved)) {
        el._shapes = before;
        wbRender(el);
        return;
      }
      if (!moved) {
        const [w, h] = WB_SIZES[type];
        el._shapes = [...before, { ...s, w, h }];
      }
      wbFinish(el, s.id, before);
    },
  );
}

function wbDownPen(el, ev) {
  if (el._shapes.length >= WB_MAX_SHAPES || wbPointsFull(el._shapes, [0, 0])) return;
  const before = el._shapes;
  const used = wbUsed(before);
  let warned = false;
  const path = [wbPoint(el, ev)];
  const s = wbNew(el, "pen", path[0]);
  const draw = () => {
    const [xs, ys] = [path.map((p) => p.x), path.map((p) => p.y)];
    const [x, y] = [Math.min(...xs), Math.min(...ys)];
    const points = path.map((p) => [p.x - x, p.y - y]);
    el._shapes = [...before, { ...s, x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y, points }];
    wbRender(el);
  };
  draw();
  wbGesture(
    el,
    ev,
    (e) => {
      const [p, last] = [wbPoint(el, e), path.at(-1)];
      if (path.length >= WB_MAX_POINTS || Math.hypot(p.x - last.x, p.y - last.y) * el._view.z < WB_PEN_DIST) return;
      if (used + path.length >= WB_MAX_TOTAL_POINTS) {
        if (!warned) wbPointsWarn(); // o traço para de crescer
        warned = true;
        return;
      }
      path.push(p);
      draw();
    },
    (_e, cancelled) => {
      if (cancelled) el._shapes = before;
      else if (path.length === 1) path.push({ x: path[0].x + 0.1, y: path[0].y });
      if (!cancelled) draw();
      wbSelect(el, new Set());
      wbRecord(el, before);
    },
  );
}

/** Texto e nota: o clique põe a forma e abre o editor. */
function wbDownPlace(el, ev) {
  if (el._shapes.length >= WB_MAX_SHAPES) return;
  const before = el._shapes;
  wbGesture(
    el,
    ev,
    () => {},
    (e, cancelled) => {
      if (cancelled) return;
      const p = wbPoint(el, e);
      const note = el._tool === "note";
      const [w, h] = note ? WB_SIZES.note : [40, 21];
      const s = { ...wbNew(el, el._tool, note ? { x: p.x - w / 2, y: p.y - h / 2 } : p), w, h };
      el._shapes = [...before, s];
      wbSelect(el, new Set([s.id]));
      wbSetTool(el, "select");
      wbEditStart(el, s.id, before);
    },
  );
}

function wbDownErase(el, ev) {
  const before = el._shapes;
  const hit = (e) => {
    const id = document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-sid]")?.dataset.sid;
    if (!id || !el._shapes.some((s) => s.id === id)) return;
    el._shapes = el._shapes.filter((s) => s.id !== id);
    wbRender(el);
  };
  hit(ev);
  wbGesture(el, ev, hit, () => wbRecord(el, before));
}

const WB_DOWN = {
  select: wbDownSelect,
  rect: wbDownDraw,
  ellipse: wbDownDraw,
  diamond: wbDownDraw,
  line: wbDownDraw,
  arrow: wbDownDraw,
  pen: wbDownPen,
  text: wbDownPlace,
  note: wbDownPlace,
  eraser: wbDownErase,
};

function wbDown(el, ev) {
  el._svg.focus({ preventScroll: true });
  if (ev.button === 1 || el._space || el._tool === "hand" || el._p.readonly) {
    if (ev.button <= 1) {
      ev.preventDefault();
      wbPan(el, ev);
    }
    return;
  }
  if (ev.button !== 0) return;
  ev.preventDefault();
  WB_DOWN[el._tool](el, ev);
}

Object.assign(UI.wb, { down: wbDown, id: wbId, maxShapes: WB_MAX_SHAPES, maxCoord: WB_MAX_COORD });

// ---- src/kinds/whiteboard.js
// Whiteboard: quadro branco infinito. Montagem, barra de ferramentas, vista (pan e zoom), seleção, histórico,
// teclado e edição de texto. Os gestos do ponteiro ficam em whiteboard-tools.js e o desenho das formas em
// whiteboard-shapes.js (ligados por UI.wb).

const WB_DEBOUNCE = 250; // ms entre soltar o ponteiro e mandar a lista ao Python
const WB_HISTORY = 100; // passos guardados para desfazer
const WB_MIN_ZOOM = 0.1;
const WB_MAX_ZOOM = 4;
const WB_ZOOM_STEP = 1.2; // botões − e +
const WB_WHEEL = 0.01; // zoom por unidade de roda com Ctrl
const WB_GRID = 24; // espaço entre os pontos da grade, em unidades do quadro
const WB_FIT_PAD = 60; // px de folga ao ajustar
const WB_FIT_MAX = 2; // zoom máximo ao ajustar
const WB_NUDGE = 1;
const WB_NUDGE_BIG = 10;
const WB_COPY_OFFSET = 16; // deslocamento de Ctrl+D
const WB_MAX_TEXT = 2000;
const WB_SENT_MAX = 20; // listas mandadas que ainda esperam o eco do Python
const WB_FONT = 14; // px do texto das formas (no zoom 100%)
const WB_COLORS = [
  ["default", "Padrão"],
  ["primary", "Primária"],
  ["destructive", "Destrutiva"],
  ["success", "Sucesso"],
  ["warning", "Aviso"],
  ["info", "Info"],
];
const WB_TOOLS = [
  ["select", "Selecionar", "V"],
  ["hand", "Mão", "H"],
  ["rect", "Retângulo", "R"],
  ["ellipse", "Elipse", "O"],
  ["diamond", "Losango", "D"],
  ["line", "Linha", "L"],
  ["arrow", "Seta", "A"],
  ["pen", "Lápis", "P"],
  ["text", "Texto", "T"],
  ["note", "Nota", "N"],
  ["eraser", "Borracha", "E"],
];
const WB_KEYS = Object.fromEntries(WB_TOOLS.map(([tool, , key]) => [key.toLowerCase(), tool]));
const WB_EDITABLE = new Set(["rect", "ellipse", "diamond", "text", "note"]);
let wbSeq = 0;

// ---------------------------------------------------------------- dados

const wbClamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));

/** A forma como o Python a recebe: números arredondados e dentro do limite. */
function wbWire(s) {
  const n = (v) => wbClamp(UI.wb.round(Number(v) || 0), -UI.wb.maxCoord, UI.wb.maxCoord);
  return {
    id: s.id,
    type: s.type,
    x: n(s.x),
    y: n(s.y),
    w: n(s.w),
    h: n(s.h),
    points: (s.points || []).map(([px, py]) => [n(px), n(py)]),
    text: s.text || "",
    color: s.color || "default",
    fill: !!s.fill,
  };
}

const wbKey = (list) => JSON.stringify(list.map(wbWire));
const wbSame = (a, b) => a === b || (a.length === b.length && a.every((s, i) => s === b[i]));

function wbFlush(el) {
  clearTimeout(el._timer);
  el._timer = 0;
  if (!el._node || el._held) return; // um valor do Python espera para ser adotado: não o cobre com a lista velha
  const wire = el._shapes.map(wbWire);
  el._sent.push(JSON.stringify(wire));
  if (el._sent.length > WB_SENT_MAX) el._sent.shift();
  UI.emit(el._node.id, "change", wire);
}

/** Fim de gesto, de edição ou saída do foco: adota o valor do Python que esperava, ou manda o que está pendente. */
function wbSync(el) {
  wbSettle(el);
  if (el._timer) wbFlush(el);
}

function wbChanged(el) {
  clearTimeout(el._timer);
  el._timer = setTimeout(() => wbFlush(el), WB_DEBOUNCE);
  wbView(el);
}

/** Fecha uma mudança: `before` (a lista de antes) vira um passo de desfazer. */
function wbRecord(el, before) {
  if (wbSame(before, el._shapes)) return;
  el._undo.push(before);
  if (el._undo.length > WB_HISTORY) el._undo.shift();
  el._redo = [];
  wbChanged(el);
}

function wbStep(el, from, to) {
  if (!from.length) return;
  to.push(el._shapes);
  el._shapes = from.pop();
  wbRender(el);
  wbChanged(el);
}

// ---------------------------------------------------------------- vista e desenho

function wbRender(el) {
  const ids = new Set(el._shapes.map((s) => s.id));
  if ([...el._sel].some((id) => !ids.has(id))) el._sel = new Set([...el._sel].filter((id) => ids.has(id)));
  const held = document.activeElement?.closest?.("[data-sid]")?.dataset.sid;
  const editing = el._edit?.id;
  el._world.replaceChildren(
    ...el._shapes.map((s) => UI.wb.draw(s, { selected: el._sel.has(s.id), editing: s.id === editing })),
  );
  if (held) {
    el._quiet = true;
    [...el._world.children].find((g) => g.dataset.sid === held)?.focus({ preventScroll: true });
    el._quiet = false;
  }
  wbView(el);
}

function wbSelBox(el) {
  el._ui.replaceChildren();
  const v = el._view;
  const sel = el._shapes.filter((s) => el._sel.has(s.id));
  if (sel.length && !el._p.readonly) {
    const b = UI.wb.union(sel);
    const box = { x: b.x * v.z + v.x, y: b.y * v.z + v.y, w: b.w * v.z, h: b.h * v.z };
    el._ui.append(UI.wb.overlay(box, el._tool === "select"));
  }
  const m = el._marquee;
  if (m) el._ui.append(UI.wb.el("rect", { class: "ui-wb-marquee", x: m.x, y: m.y, width: m.w, height: m.h }));
}

function wbView(el) {
  const v = el._view;
  el._world.setAttribute("transform", `translate(${v.x} ${v.y}) scale(${v.z})`);
  const step = WB_GRID * v.z;
  el._dots.setAttribute("patternTransform", `translate(${v.x} ${v.y}) scale(${v.z})`);
  el._grid.style.display = el._p.grid === false || step < 6 ? "none" : "";
  el._zoomLabel.textContent = `${Math.round(v.z * 100)}%`;
  el._undoBtn.disabled = !el._undo.length || !!el._p.readonly;
  el._redoBtn.disabled = !el._redo.length || !!el._p.readonly;
  wbSelBox(el);
}

function wbZoomAt(el, z, cx, cy) {
  const v = el._view;
  const next = wbClamp(z, WB_MIN_ZOOM, WB_MAX_ZOOM);
  v.x = cx - ((cx - v.x) / v.z) * next;
  v.y = cy - ((cy - v.y) / v.z) * next;
  v.z = next;
  wbView(el);
}

function wbZoomBy(el, factor) {
  const r = el._svg.getBoundingClientRect();
  wbZoomAt(el, el._view.z * factor, r.width / 2, r.height / 2);
}

function wbFit(el) {
  const r = el._svg.getBoundingClientRect();
  const v = el._view;
  if (!el._shapes.length) Object.assign(v, { x: 0, y: 0, z: 1 });
  else {
    const b = UI.wb.union(el._shapes);
    const z = (side, size) => (size ? (side - 2 * WB_FIT_PAD) / size : WB_FIT_MAX);
    v.z = wbClamp(Math.min(z(r.width, b.w), z(r.height, b.h), WB_FIT_MAX), WB_MIN_ZOOM, WB_MAX_ZOOM);
    v.x = (r.width - b.w * v.z) / 2 - b.x * v.z;
    v.y = (r.height - b.h * v.z) / 2 - b.y * v.z;
  }
  wbView(el);
}

function wbWheel(el, ev) {
  ev.preventDefault();
  const r = el._svg.getBoundingClientRect();
  if (ev.ctrlKey || ev.metaKey)
    wbZoomAt(el, el._view.z * Math.exp(-ev.deltaY * WB_WHEEL), ev.clientX - r.left, ev.clientY - r.top);
  else {
    el._view.x -= ev.deltaX;
    el._view.y -= ev.deltaY;
    wbView(el);
  }
}

// ---------------------------------------------------------------- seleção, ferramenta e estilo

function wbSelect(el, ids) {
  el._sel = ids;
  for (const g of el._world.children) g.setAttribute("aria-pressed", ids.has(g.dataset.sid) ? "true" : "false");
  const first = el._shapes.find((s) => ids.has(s.id));
  if (first && ids.size === 1) Object.assign(el, { _color: first.color, _fill: first.fill });
  wbPalette(el);
  wbSelBox(el);
}

function wbSetTool(el, tool) {
  el._tool = tool;
  el._svg.dataset.tool = tool;
  for (const [name, btn] of Object.entries(el._toolBtns)) btn.setAttribute("aria-pressed", String(name === tool));
  wbSelBox(el);
}

function wbPalette(el) {
  for (const [name, btn] of Object.entries(el._colorBtns)) btn.setAttribute("aria-pressed", String(name === el._color));
  el._fillBtn.setAttribute("aria-pressed", String(el._fill));
}

function wbStyle(el, patch) {
  Object.assign(el, patch);
  wbPalette(el);
  if (!el._sel.size || el._p.readonly) return;
  const before = el._shapes;
  const props = { ...(patch._color && { color: patch._color }), ...("_fill" in patch && { fill: patch._fill }) };
  el._shapes = before.map((s) => (el._sel.has(s.id) ? { ...s, ...props } : s));
  wbRender(el);
  wbRecord(el, before);
}

function wbDelete(el) {
  if (!el._sel.size) return;
  const before = el._shapes;
  el._shapes = before.filter((s) => !el._sel.has(s.id));
  wbRender(el);
  wbRecord(el, before);
}

function wbDuplicate(el) {
  const before = el._shapes;
  const room = UI.wb.maxShapes - before.length;
  const copies = before
    .filter((s) => el._sel.has(s.id))
    .slice(0, Math.max(room, 0))
    .map((s) => ({
      ...s,
      id: UI.wb.id(),
      x: s.x + WB_COPY_OFFSET,
      y: s.y + WB_COPY_OFFSET,
      points: s.points.map((p) => [...p]),
    }));
  if (
    !copies.length ||
    wbPointsFull(
      before,
      copies.flatMap((c) => c.points),
    )
  )
    return;
  el._shapes = [...before, ...copies];
  wbRender(el);
  wbSelect(el, new Set(copies.map((s) => s.id)));
  wbRecord(el, before);
}

function wbNudge(el, dx, dy) {
  const before = el._shapes;
  el._shapes = before.map((s) => (el._sel.has(s.id) ? { ...s, x: s.x + dx, y: s.y + dy } : s));
  wbRender(el);
  wbRecord(el, before);
}

// ---------------------------------------------------------------- edição de texto

function wbEditLayout(el) {
  const s = el._shapes.find((x) => x.id === el._edit.id);
  const [v, ta] = [el._view, el._ta];
  const b = UI.wb.box(s);
  const text = s.type === "text";
  ta.style.left = `${b.x * v.z + v.x}px`;
  ta.style.top = `${b.y * v.z + v.y}px`;
  ta.style.width = `${Math.max(b.w * v.z, text ? 120 : 0)}px`;
  ta.style.height = `${Math.max(b.h * v.z, text ? 28 : 0)}px`;
  ta.style.fontSize = `${WB_FONT * v.z}px`;
  ta.classList.toggle("ui-wb-ta-plain", text);
}

function wbEditStart(el, id, before = el._shapes) {
  const s = el._shapes.find((x) => x.id === id);
  if (!s || !WB_EDITABLE.has(s.type) || el._p.readonly) return;
  el._edit = { id, before };
  el._ta.value = s.text;
  el._ta.hidden = false;
  wbRender(el);
  wbEditLayout(el);
  el._ta.focus();
  el._ta.select();
}

function wbEditEnd(el) {
  const edit = el._edit;
  if (!edit) return;
  el._edit = null;
  el._ta.hidden = true;
  const text = el._ta.value.slice(0, WB_MAX_TEXT);
  const keep = text.trim() !== "" || el._shapes.find((s) => s.id === edit.id)?.type !== "text";
  el._shapes = keep
    ? el._shapes.map((s) => {
        if (s.id !== edit.id || s.text === text) return s;
        return { ...s, text, ...(s.type === "text" && UI.wb.textSize(text)) };
      })
    : el._shapes.filter((s) => s.id !== edit.id);
  wbRender(el);
  wbRecord(el, edit.before);
  wbSettle(el);
}

function wbEditInput(el) {
  const edit = el._edit;
  const text = el._ta.value;
  el._shapes = el._shapes.map((s) => (s.id === edit.id && s.type === "text" ? { ...s, ...UI.wb.textSize(text) } : s));
  wbEditLayout(el);
}

// ---------------------------------------------------------------- teclado

const WB_COMBOS = ["z", "y", "d", "a"]; // as combinações com Ctrl que o quadro trata

function wbCombo(el, ev, k) {
  if (k === "z") return ev.shiftKey ? wbStep(el, el._redo, el._undo) : wbStep(el, el._undo, el._redo);
  if (k === "y") return wbStep(el, el._redo, el._undo);
  if (k === "d") return wbDuplicate(el);
  if (k === "a") return wbSelect(el, new Set(el._shapes.map((s) => s.id)));
}

const WB_ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

function wbKeydown(el, ev) {
  if (ev.target.closest("textarea") || ev.altKey) return;
  const k = ev.key;
  const mod = ev.ctrlKey || ev.metaKey;
  if (k === " " && !ev.target.closest("button")) {
    ev.preventDefault();
    el._space = true;
    el._svg.classList.add("panning-ready");
    return;
  }
  if (k === "+" || k === "=") return wbZoomBy(el, WB_ZOOM_STEP);
  if (k === "-") return wbZoomBy(el, 1 / WB_ZOOM_STEP);
  if (k === "0" && !mod) {
    Object.assign(el._view, { x: 0, y: 0, z: 1 });
    return wbView(el);
  }
  if (el._p.readonly) return;
  if (mod) {
    if (!WB_COMBOS.includes(k.toLowerCase())) return; // o resto (Ctrl+K etc.) é da app
    ev.preventDefault();
    return wbCombo(el, ev, k.toLowerCase());
  }
  const step = ev.shiftKey ? WB_NUDGE_BIG : WB_NUDGE;
  if (k in WB_ARROWS && el._sel.size) {
    ev.preventDefault();
    return wbNudge(el, WB_ARROWS[k][0] * step, WB_ARROWS[k][1] * step);
  }
  if (k === "Delete" || k === "Backspace") return wbDelete(el);
  if (k === "Escape") return el._tool === "select" ? wbSelect(el, new Set()) : wbSetTool(el, "select");
  if (k === "Enter" && el._sel.size === 1 && !ev.target.closest("button")) return wbEditStart(el, [...el._sel][0]);
  if (WB_KEYS[k.toLowerCase()]) wbSetTool(el, WB_KEYS[k.toLowerCase()]);
}

// ---------------------------------------------------------------- montagem

function wbButton(icon, label, onClick, cls = "ui-wb-btn") {
  const b = UI.h("button", cls);
  b.type = "button";
  b.setAttribute("aria-label", label);
  b.title = label;
  if (icon) b.append(UI.icon(icon, 16));
  b.addEventListener("click", onClick);
  return b;
}

function wbToolbar(el, icons) {
  const bar = UI.h("div", "ui-wb-bar ui-wb-tools");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Ferramentas do quadro");
  el._toolBtns = {};
  for (const [tool, name, key] of WB_TOOLS) {
    const b = wbButton(icons[tool], `${name} (${key})`, () => wbSetTool(el, tool));
    b.setAttribute("aria-pressed", "false");
    b.setAttribute("aria-keyshortcuts", key);
    el._toolBtns[tool] = b;
    bar.append(b);
    if (tool === "hand") bar.append(UI.h("span", "ui-wb-sep"));
  }
  return bar;
}

function wbColors(el, icons) {
  const bar = UI.h("div", "ui-wb-bar ui-wb-colors");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Cor e preenchimento");
  el._colorBtns = {};
  for (const [color, name] of WB_COLORS) {
    const b = wbButton(null, `Cor: ${name}`, () => wbStyle(el, { _color: color }), "ui-wb-btn ui-wb-swatch");
    b.dataset.color = color;
    b.append(UI.h("span", `ui-wb-dot ui-wb-c-${color}`));
    el._colorBtns[color] = b;
    bar.append(b);
  }
  bar.append(UI.h("span", "ui-wb-sep"));
  el._fillBtn = wbButton(icons.fill, "Preenchimento", () => wbStyle(el, { _fill: !el._fill }));
  bar.append(el._fillBtn);
  return bar;
}

function wbZoomBar(el, icons) {
  const bar = UI.h("div", "ui-wb-bar ui-wb-zoom");
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Zoom e histórico");
  el._undoBtn = wbButton(icons.undo, "Desfazer (Ctrl+Z)", () => wbStep(el, el._undo, el._redo));
  el._redoBtn = wbButton(icons.redo, "Refazer (Ctrl+Shift+Z)", () => wbStep(el, el._redo, el._undo));
  el._zoomLabel = wbButton(
    null,
    "Zoom 100%: voltar a 100%",
    () => {
      wbZoomBy(el, 1 / el._view.z);
    },
    "ui-wb-btn ui-wb-pct",
  );
  const minus = wbButton(null, "Diminuir o zoom", () => wbZoomBy(el, 1 / WB_ZOOM_STEP));
  minus.append(UI.h("span", "ui-wb-glyph", "−"));
  const plus = wbButton(icons.plus, "Aumentar o zoom", () => wbZoomBy(el, WB_ZOOM_STEP));
  const fit = wbButton(icons.fit, "Ajustar ao conteúdo", () => wbFit(el));
  bar.append(el._undoBtn, el._redoBtn, UI.h("span", "ui-wb-sep"), minus, el._zoomLabel, plus, fit);
  return bar;
}

function wbSvg(el, label) {
  const id = `ui-wb-dots-${++wbSeq}`;
  const svg = UI.wb.el("svg", { class: "ui-wb-svg", tabindex: "0", role: "group", "aria-label": label });
  const dots = UI.wb.el("pattern", { id, width: WB_GRID, height: WB_GRID, patternUnits: "userSpaceOnUse" });
  dots.append(UI.wb.el("circle", { class: "ui-wb-dot-grid", cx: 1, cy: 1, r: 1 }));
  const defs = UI.wb.el("defs");
  defs.append(dots);
  const grid = UI.wb.el("rect", { class: "ui-wb-grid", width: "100%", height: "100%", fill: `url(#${id})` });
  Object.assign(el, { _svg: svg, _dots: dots, _grid: grid, _world: UI.wb.el("g"), _ui: UI.wb.el("g") });
  svg.append(defs, grid, el._world, el._ui);
  return svg;
}

function wbListen(el) {
  const svg = el._svg;
  svg.addEventListener("pointerdown", (ev) => UI.wb.down(el, ev));
  svg.addEventListener("wheel", (ev) => wbWheel(el, ev), { passive: false });
  svg.addEventListener("dblclick", (ev) => {
    const sid = ev.target.closest("[data-sid]")?.dataset.sid;
    if (!sid) return;
    wbSelect(el, new Set([sid]));
    wbEditStart(el, sid);
  });
  svg.addEventListener("focusin", (ev) => {
    const sid = ev.target.closest?.("[data-sid]")?.dataset.sid;
    if (sid && !el._quiet && !el._busy && !el._sel.has(sid)) wbSelect(el, new Set([sid]));
  });
  el.addEventListener("keydown", (ev) => wbKeydown(el, ev));
  el.addEventListener("keyup", (ev) => {
    if (ev.key !== " ") return;
    el._space = false;
    svg.classList.remove("panning-ready");
  });
  el.addEventListener("focusout", (ev) => {
    if (!el.contains(ev.relatedTarget)) wbSync(el);
  });
  el._ta.addEventListener("blur", () => wbEditEnd(el));
  el._ta.addEventListener("input", () => wbEditInput(el));
  el._ta.addEventListener("keydown", (ev) => {
    ev.stopPropagation();
    if (ev.key === "Escape" || (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey))) {
      ev.preventDefault();
      wbEditEnd(el);
      svg.focus({ preventScroll: true });
    }
  });
}

UI.kind("whiteboard", {
  leaf: true,
  create(node) {
    const p = node.p;
    const icons = p.icons || {};
    const el = UI.h("div", "ui-whiteboard");
    Object.assign(el, {
      _p: p,
      _shapes: wbShapes(p.shapes),
      _sel: new Set(),
      _view: { x: 0, y: 0, z: 1 },
      _undo: [],
      _redo: [],
      _color: "default",
      _fill: false,
      _edit: null,
      _space: false,
      _timer: 0,
      _held: null, // o `shapes` que o Python mandou durante um gesto, edição ou envio pendente
    });
    el._sent = [wbKey(el._shapes)];
    const ta = UI.h("textarea", "ui-wb-ta");
    ta.hidden = true;
    ta.maxLength = WB_MAX_TEXT;
    ta.setAttribute("aria-label", "Texto da forma");
    el._ta = ta;
    el.append(wbSvg(el, p.label), wbToolbar(el, icons), wbColors(el, icons), wbZoomBar(el, icons), ta);
    wbListen(el);
    el.classList.toggle("ui-wb-readonly", !!p.readonly);
    wbSetTool(el, p.tool || "select");
    wbPalette(el);
    wbRender(el);
    return el;
  },
  removed(el) {
    wbEditEnd(el);
    wbSync(el); // a última mudança sai antes do nó
  },
  update(el, prop, value, node) {
    el._p = node.p;
    if (prop === "shapes") return wbAdopt(el, value);
    if (prop === "tool") wbSetTool(el, value || "select");
    else if (prop === "readonly") el.classList.toggle("ui-wb-readonly", !!value);
    else if (prop === "label") el._svg.setAttribute("aria-label", value ?? "");
    else if (prop !== "grid" && prop !== "icons") return false;
    wbView(el);
    return true;
  },
});

const wbShapes = (list) => (list || []).map((s) => ({ ...wbWire(s) }));

/**
 * O Python devolveu `shapes`: o eco do que a página mandou não repinta nem perde a seleção. Um valor diferente é
 * dele e ganha da edição local; se há gesto ou edição em curso, espera o fim (`wbSettle`).
 */
function wbAdopt(el, value) {
  const incoming = wbShapes(value);
  const at = el._sent.indexOf(wbKey(incoming));
  if (at >= 0) el._sent.splice(0, at + 1);
  else {
    el._held = incoming;
    wbSettle(el);
  }
  return true;
}

function wbSettle(el) {
  if (!el._held || el._busy || el._edit) return;
  const incoming = el._held;
  el._held = null;
  clearTimeout(el._timer); // a mudança local pendente perde para o valor do Python
  el._timer = 0;
  el._sent = [wbKey(incoming)];
  if (wbKey(incoming) === wbKey(el._shapes)) return;
  el._undo.push(el._shapes);
  el._redo = [];
  el._shapes = incoming;
  wbRender(el);
}

// ---- src/kinds/window.js
// TitleBar: a barra de uma janela sem moldura. A área do título arrasta a janela (classe do pywebview);
// os filhos e os botões de janela ficam fora dela, para o clique não virar arrasto.

const TITLEBAR_BUTTONS = [
  ["minimize", "Minimizar"],
  ["maximize", "Maximizar"],
  ["close", "Fechar"],
];

UI.kind("titlebar", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-titlebar");
    const drag = UI.h("div", "ui-titlebar-drag pywebview-drag-region");
    drag.append(UI.h("span", "ui-titlebar-title", p.title));
    const slot = UI.h("div", "ui-titlebar-actions");
    el.append(drag, slot);
    el._slot = slot;
    if (p.controls) {
      el.append(titlebarControls(el, p));
      drag.addEventListener("dblclick", () => UI.emit(el._node.id, "window", "maximize"));
    }
    return el;
  },
  update(el, prop, value) {
    if (prop !== "title") return false;
    el.querySelector(".ui-titlebar-title").textContent = value ?? "";
    return true;
  },
});

function titlebarControls(el, p) {
  const box = UI.h("div", "ui-titlebar-controls");
  for (const [action, label] of TITLEBAR_BUTTONS) {
    const button = UI.h("button", `ui-titlebar-button ${action}`);
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.title = label;
    button.append(UI.icon(p[`icon_${action}`], 14));
    button.addEventListener("click", () => UI.emit(el._node.id, "window", action));
    if (action === "maximize") button._icons = [p.icon_maximize, p.icon_restore];
    box.append(button);
  }
  requestAnimationFrame(syncMaximized);
  return box;
}

// o botão do meio mostra "restaurar" quando a janela ocupa a tela toda (o pywebview não avisa a página)
function syncMaximized() {
  const full = window.outerWidth >= screen.availWidth && window.outerHeight >= screen.availHeight;
  for (const button of document.querySelectorAll(".ui-titlebar-button.maximize")) {
    if (button._full === full) continue;
    button._full = full;
    const label = full ? "Restaurar" : "Maximizar";
    button.setAttribute("aria-label", label);
    button.title = label;
    button.replaceChildren(UI.icon(button._icons[full ? 1 : 0], 14));
  }
}
window.addEventListener("resize", syncMaximized);

// ---- src/90-transport.js
// Transportes: nativo (pywebview js_api, sem porta) ou navegador (SSE + POST em 127.0.0.1, com token).

function nativeTransport() {
  const api = () => window.pywebview.api;
  return {
    event: (id, name, data) => api().event(id, name, data ?? null),
    rows: (id, start, end) => api().rows(id, start, end),
    start: () => window.addEventListener("pywebviewready", () => api().ready()),
  };
}

function webTransport() {
  const token = new URLSearchParams(location.hash.slice(1)).get("token") || "";
  const post = (path, body) =>
    fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Ardor-Token": token },
      body: JSON.stringify(body),
    }).then((r) => {
      if (!r.ok) throw new Error(`ardor: ${path} respondeu ${r.status}`);
      return r.json();
    });
  return {
    // falhou (ex.: 413 acima de 1 MB): avisa uma vez, sem reenviar
    event: (id, name, data) =>
      post("/api/event", { id, name, data: data ?? null }).catch(() =>
        UI.toast({ text: "Não foi possível enviar a alteração", tone: "destructive" }),
      ),
    rows: (id, start, end) => post("/api/rows", { id, start, end }),
    start() {
      const stream = new EventSource(`/api/stream?token=${encodeURIComponent(token)}`);
      stream.onmessage = (ev) => UI.receive(JSON.parse(ev.data));
      stream.onopen = () => post("/api/ready", {});
    },
  };
}

UI.transport = location.protocol === "file:" ? nativeTransport() : webTransport();
UI.transport.start();
