// Input: button, text field, switch and form; fields.js and choice.js hold the other controls.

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
  } else if (node.p.aria_label) control.setAttribute("aria-label", node.p.aria_label);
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

/** Sends the typed text: delays `p.debounce` ms; `flush()` sends the pending one right away. Pending is never overwritten. */
const ECHO_MAX = 64; // sent values waiting for the echo

function typing(control, node, send) {
  let timer = null;
  const echoes = [];
  const flush = () => {
    if (timer === null) return undefined;
    clearTimeout(timer);
    timer = null;
    UI.held.delete(flush);
    echoes.push(control.value);
    if (echoes.length > ECHO_MAX) echoes.shift();
    return send(control.value);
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
    UI.held.add(flush);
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
    const box = UI.h("div", `ui-input${p.size ? ` ${p.size}` : ""}`);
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
