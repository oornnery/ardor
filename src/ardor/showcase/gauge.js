// Componente próprio: um medidor em SVG. Registra o tipo "gauge" no renderizador do ardor.
"use strict";

UI.kind("gauge", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "gauge");
    el.innerHTML =
      '<svg viewBox="0 0 120 70" aria-hidden="true"><path class="gauge-track" d="M10 60 A50 50 0 0 1 110 60"/>' +
      '<path class="gauge-value" d="M10 60 A50 50 0 0 1 110 60" pathLength="100"/></svg>';
    el.append(UI.h("div", "gauge-label"));
    el.setAttribute("role", "meter");
    el.setAttribute("aria-valuemin", "0");
    el.setAttribute("aria-valuemax", "100");
    paint(el, node.p);
    el.addEventListener("click", () => UI.emit(el._node.id, "click", el._node.p.value));
    return el;
  },
  update(el, _prop, _value, node) {
    paint(el, node.p);
    return true;
  },
});

function paint(el, p) {
  const value = Math.max(0, Math.min(100, p.value || 0));
  el.querySelector(".gauge-value").style.strokeDasharray = `${value} 100`;
  el.querySelector(".gauge-label").textContent = `${p.label}: ${Math.round(value)}%`;
  el.setAttribute("aria-valuenow", String(value));
  el.setAttribute("aria-label", p.label);
}
