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
