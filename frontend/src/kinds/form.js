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
    if (p.icon) box.append(UI.icon(p.icon));
    box.append(input);
    const wrap = UI.field(node, input);
    wrap.replaceChild(box, input);
    box.append(input);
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
      if (input._typing.pending()) return true; // digitando: o patch é de um valor antigo
      if (input._typing.isEcho(value ?? "")) return true;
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
      row.append(input, UI.h("span", "ui-radio-label", opt.label));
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
      const pct = (v) => `${Math.min(100, Math.max(0, ((v - lo) / range) * 100))}%`;
      track.style.setProperty("--lo", span ? pct(cur[0]) : "0%");
      track.style.setProperty("--hi", pct(span ? cur[1] : cur[0]));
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
    }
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
