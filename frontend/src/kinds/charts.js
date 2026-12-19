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
