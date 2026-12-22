// KeyCapture: a field that records a keyboard shortcut.

function captureDraw(el) {
  const p = el._node.p;
  const field = el._field;
  field.replaceChildren();
  let text = p.placeholder || UI.t("keycapture.placeholder");
  if (el._armed) {
    text = UI.t("keycapture.recording");
    field.append(UI.h("span", "ui-keycapture-hint", text));
  } else if (el._value) {
    text = el._value;
    field.append(UI.kbd(el._value));
  } else field.append(UI.h("span", "ui-keycapture-hint", text));
  const name = p.aria_label || p.label;
  field.setAttribute("aria-label", name ? `${name}: ${text}` : text);
}

function captureArm(el, on) {
  if (el._armed === on) return;
  el._armed = on;
  captureDraw(el);
}

function captureSet(el, value) {
  el._value = value;
  UI.emit(el._node.id, "change", value);
  captureArm(el, false);
  captureDraw(el);
}

// Armed (focused): every key is the answer, and the app's own shortcuts do not see it. Tab always moves on.
function captureKey(el, ev) {
  if (el._node.p.disabled) return;
  if (!el._armed) {
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault();
      captureArm(el, true);
    }
    return;
  }
  if (ev.key === "Tab" && !ev.ctrlKey && !ev.altKey && !ev.metaKey) return;
  ev.preventDefault();
  ev.stopPropagation();
  if (ev.repeat || ev.isComposing || ev.key === "+") return; // "+" cannot be written in a shortcut text
  const bare = !(ev.ctrlKey || ev.altKey || ev.shiftKey || ev.metaKey);
  if (bare && ev.key === "Escape") captureArm(el, false);
  else if (bare && (ev.key === "Backspace" || ev.key === "Delete")) captureSet(el, "");
  else {
    const combo = UI.combo(ev); // null for a modifier alone: it waits for the key
    if (combo) captureSet(el, combo);
  }
}

UI.kind("key-capture", {
  leaf: true,
  create(node) {
    const field = UI.h("div", "ui-keycapture");
    field.setAttribute("role", "button");
    field.tabIndex = node.p.disabled ? -1 : 0;
    field.setAttribute("aria-disabled", String(!!node.p.disabled));
    const wrap = formBox(node, field);
    wrap._node = node; // the first draw is before the renderer sets it
    wrap._field = field;
    wrap._value = node.p.value || "";
    wrap._armed = false;
    field.addEventListener("focus", () => !node.p.disabled && captureArm(wrap, true));
    field.addEventListener("blur", () => captureArm(wrap, false));
    field.addEventListener("click", () => !node.p.disabled && captureArm(wrap, true));
    field.addEventListener("keydown", (ev) => captureKey(wrap, ev));
    captureDraw(wrap);
    return wrap;
  },
  update(el, prop, value) {
    if (prop === "value") el._value = value || "";
    else if (prop === "disabled") {
      el._field.tabIndex = value ? -1 : 0;
      el._field.setAttribute("aria-disabled", String(!!value));
    } else if (prop !== "placeholder") return false;
    captureDraw(el);
    return true;
  },
});
