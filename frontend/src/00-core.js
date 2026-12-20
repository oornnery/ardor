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
