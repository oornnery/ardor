// Form controls: the shared box helpers, textarea, number and checkbox.

// ---------------------------------------------------------------- helpers of the new controls

const INPUT_DEBOUNCE_MS = 0; // Number sends on every key

/** Wraps an input with the `.ui-input` box and the label/help of `UI.field`. */
function formBox(node, control, extra = "") {
  const box = UI.h("div", `ui-input${extra ? ` ${extra}` : ""}${node.p.size ? ` ${node.p.size}` : ""}`);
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

/** `auto_grow`: as tall as its text. A field that is not on screen has no height to read and keeps its `rows`. */
function textareaGrow(ta) {
  if (!ta.classList.contains("auto-grow")) return; // the user drags the corner of this one
  ta.style.height = "auto";
  ta.style.height = ta.scrollHeight ? `${ta.scrollHeight}px` : "";
}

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
    if (p.auto_grow) {
      ta.classList.add("auto-grow");
      queueMicrotask(() => textareaGrow(ta));
    }
    const out = typing(ta, node, (v) => UI.emit(wrap._node.id, "change", v));
    ta._typing = out;
    ta.addEventListener("input", () => {
      textareaGrow(ta);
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
      if (ta.value !== text && text !== ta._sent) {
        ta.value = text;
        textareaGrow(ta);
      }
      ta._sent = undefined;
    } else if (prop === "placeholder") ta.placeholder = value || "";
    else if (prop === "rows") ta.rows = value || 3;
    else if (prop === "debounce") return true;
    else if (prop === "disabled") ta.disabled = !!value;
    else if (prop === "auto_grow") {
      ta.classList.toggle("auto-grow", !!value);
      ta.style.height = "";
      textareaGrow(ta);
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

function checkboxMixed(input, mixed) {
  input.indeterminate = !!mixed;
  if (mixed) input.setAttribute("aria-checked", "mixed");
  else input.removeAttribute("aria-checked");
}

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
    checkboxMixed(input, p.indeterminate);
    input.disabled = !!p.disabled;
    if (p.aria_label) input.setAttribute("aria-label", p.aria_label);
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
      checkboxMixed(input, false);
      UI.emit(wrap._node.id, "change", input.checked);
    });
    return wrap;
  },
  update(el, prop, value, node) {
    const input = el._control;
    if (prop === "checked") {
      input.checked = !!value;
      checkboxMixed(input, node.p.indeterminate); // a refused click: mixed again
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
