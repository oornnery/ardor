// Input: button, text field, switch (and the other form controls).

function buttonContent(el, p) {
  el.replaceChildren();
  if (p.loading) el.append(UI.h("span", "ui-spinner-inline"));
  else if (p.icon) el.append(UI.icon(p.icon));
  if (p.text) el.append(UI.h("span", "ui-button-label", p.text));
  if (p.icon_right) el.append(UI.icon(p.icon_right));
  el.disabled = !!(p.disabled || p.loading);
  el.className = `ui-button ${p.variant || "default"} ${p.size || "md"}${p.text ? "" : " icon-only"}`;
  buttonName(el, p);
}

// icon-only: the name follows the tooltip (an explicit `aria_label` wins); with text, the text is the name
function buttonName(el, p) {
  const name = p.aria_label || (p.text ? "" : p.tooltip || "button");
  if (name) el.setAttribute("aria-label", name);
  else el.removeAttribute("aria-label");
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
    if (prop === "tooltip" || prop === "aria_label") buttonName(el, node.p); // `title` comes from the common props
    return false;
  },
});

/** Label + control + description/error, like shadcn's Field. */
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

const INPUT_DEBOUNCE_MS = 0; // Number sends on every key

/** Sends the typed text: delays `p.debounce` ms; `flush()` sends the pending one right away. Pending is never overwritten. */
const ECHO_MAX = 64; // sent values waiting for the echo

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
  // Python returns each sent value; an echo arriving after the user typed more must not roll the field back
  const isEcho = (value) => {
    const at = echoes.indexOf(value);
    if (at < 0) return false;
    echoes.splice(0, at + 1);
    return true;
  };
  const schedule = () => {
    clearTimeout(timer);
    control._sent = control.value; // Python only returns the value if it differs: the cursor does not jump
    timer = setTimeout(flush, node.p.debounce || 0);
  };
  control.addEventListener("blur", flush);
  return { schedule, flush, isEcho, forget: () => echoes.splice(0), pending: () => timer !== null };
}

const EYE = {
  on: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',
  off: '<path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49"/><path d="M14.084 14.158a3 3 0 0 1-4.242-4.242"/><path d="M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143"/><path d="m2 2 20 20"/>',
};

/** Small button inside the field box (eye, ×). */
function inputAction(label, glyph, onClick) {
  const btn = UI.h("button", "ui-input-action");
  btn.type = "button";
  btn.setAttribute("aria-label", label);
  btn.append(UI.icon(glyph, 14));
  btn.addEventListener("click", onClick);
  return btn;
}

/** Eye (password), × (clearable) and right icon; returns the `sync` that shows/hides the ×. */
function inputExtras(box, input, p, out) {
  const clear = p.clearable
    ? inputAction(UI.t("common.clear"), UI.ICONS.x, () => {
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
    const eye = inputAction(UI.t("form.reveal"), EYE.on, () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      eye.setAttribute("aria-label", show ? UI.t("form.conceal") : UI.t("form.reveal"));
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
 * Applies the mask (`0` digit, `A` letter, `*` any, the rest literal) to `text`. Returns the formatted text and where
 * the cursor goes: after the last typed character that was before `caret`. Literals only come in when one more
 * character follows them. shortcut: with `*` a mask literal typed in the middle counts as data.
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

/** The first of the masks (smallest to largest) that fits the whole text; the last if none does. */
function maskPick(masks, text, caret) {
  let res;
  for (const m of masks) if (!(res = maskApply(m, text, caret)).over) break;
  return res;
}

/** Mask while typing: reformats on every `input` and returns the cursor to the right place; Backspace/Delete over a literal erase the neighboring data. */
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
      const pending = input._typing.pending(); // typing: the patch is of an old value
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
    // sends the new value, not "invert": two quick clicks end up equal to the screen
    btn.addEventListener("click", () => {
      const next = btn.getAttribute("aria-checked") !== "true";
      btn.setAttribute("aria-checked", String(next));
      UI.emit(wrap._node.id, "change", next);
    });
    if (p.description) {
      // settings row: title and description on the left, the switch on the right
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

// ---------------------------------------------------------------- helpers of the new controls

const formSame = (a, b) => a === b || (Number.isNaN(a) && Number.isNaN(b));

/** Wraps an input with the `.ui-input` box and the label/help of `UI.field`. */
function formBox(node, control, extra = "") {
  const box = UI.h("div", `ui-input${extra ? ` ${extra}` : ""}`);
  box.append(control);
  const wrap = UI.field(node, control);
  wrap.replaceChild(box, control);
  box.append(control);
  return wrap;
}

/** Box for controls that are not an `<input>` (groups, sliders, buttons). */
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
      if (ta._typing.pending()) return true; // typing: the patch is of an old value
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
    // leaving the field: it shows what was sent (the clamp), not what was typed
    input.addEventListener("change", () => {
      if (Number.isFinite(input.valueAsNumber)) input.value = String(formNumberOut(input.valueAsNumber, node.p));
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
