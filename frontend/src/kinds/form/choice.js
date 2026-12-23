// Form controls: radio group, slider, toggle and toggle group.

const formSame = (a, b) => a === b || (Number.isNaN(a) && Number.isNaN(b));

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
    const bubbles = []; // show_value: one bubble per knob, visible while dragging or focused
    const min = p.min ?? 0;
    const max = p.max ?? 100;
    const step = p.step ?? 1;
    const cur = (span ? p.value : [p.value ?? min]).map(Number);
    const out = UI.h("span", "ui-slider-value");
    const track = UI.h("div", "ui-slider-track");
    const inputs = [];
    // the filled band goes from --lo to --hi, in % of the track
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
      const side = span ? UI.t(i === 0 ? "form.minimum" : "form.maximum") : "";
      input.setAttribute(
        "aria-label",
        p.label ? (side ? UI.t("form.side_of", { label: p.label, side }) : p.label) : side || UI.t("form.value"),
      );
      input.addEventListener("input", () => {
        let v = Number(input.value);
        if (span) {
          // the lower knob does not pass the upper one, and vice versa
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
  el.setAttribute("aria-label", p.label || p.tooltip || UI.t("form.toggle"));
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
    else {
      if (prop === "tooltip") formToggleContent(el, node.p); // `title` comes from the common props
      return false;
    }
    return true;
  },
});

/** Focus with arrows, like shadcn: Tab enters the group in a single stop; ←/→ move, Home/End go to the ends. */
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
    if (p.label || p.aria_label) group.setAttribute("aria-label", p.label || p.aria_label);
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
      btn.setAttribute("aria-label", opt.label || UI.t("form.option"));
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
          if (same && p.required) return; // required value: the active option does not unselect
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
