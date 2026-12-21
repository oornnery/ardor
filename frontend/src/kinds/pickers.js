// Tags, date, color, code (OTP) and rating.

// ---------------------------------------------------------------- tags, date, color

function formPaintTags(chips, values, disabled, onRemove) {
  chips.replaceChildren();
  values.forEach((tag, i) => {
    const chip = UI.h("span", "ui-tag");
    chip.append(UI.h("span", "ui-tag-text", tag));
    const x = UI.glyph("button", "ui-tag-remove", "x", 12);
    x.type = "button";
    x.tabIndex = -1;
    x.disabled = disabled;
    x.setAttribute("aria-label", UI.t("common.remove_item", { label: tag }));
    x.addEventListener("click", (ev) => {
      ev.stopPropagation();
      onRemove(i);
    });
    chip.append(x);
    chips.append(chip);
  });
}

UI.kind("tags", {
  leaf: true,
  create(node) {
    const p = node.p;
    const id = `ui-control-${node.id}`;
    const wrap = UI.h("div", "ui-field");
    if (p.label) {
      const label = UI.label(p, "label");
      label.htmlFor = id;
      wrap.append(label);
    }
    const box = UI.h("div", "ui-input ui-tags-box");
    const chips = UI.h("span", "ui-tags-chips");
    const input = UI.h("input", "ui-input-control ui-tags-input");
    input.id = id;
    input.placeholder = p.placeholder || "";
    input.disabled = !!p.disabled;
    input.setAttribute("aria-label", p.label || p.placeholder || UI.t("tags.label"));
    box.append(chips, input);
    wrap.append(box);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = input;
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    const st = { values: Array.isArray(p.value) ? [...p.value] : [] };
    const paint = () => formPaintTags(chips, st.values, !!p.disabled, remove);
    const emit = () => UI.emit(wrap._node.id, "change", st.values.slice());
    const remove = (i) => {
      if (i < 0 || i >= st.values.length) return;
      st.values.splice(i, 1);
      paint();
      emit();
      input.focus();
    };
    const add = () => {
      const parts = input.value
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      if (!parts.length || p.disabled) return;
      input.value = "";
      const fresh = [...new Set(parts)].filter((t) => !st.values.includes(t));
      if (!fresh.length) return;
      st.values.push(...fresh);
      paint();
      emit();
    };
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === ",") {
        ev.preventDefault();
        ev.stopPropagation();
        add();
      } else if (ev.key === "Backspace" && input.value === "" && st.values.length) {
        st.values.pop();
        paint();
        emit();
      }
    });
    input.addEventListener("paste", (ev) => {
      const text = ev.clipboardData?.getData("text") || "";
      if (!text.includes(",")) return;
      ev.preventDefault();
      input.value += text;
      add();
    });
    input.addEventListener("blur", add);
    box.addEventListener("click", (ev) => {
      if (!ev.target.closest(".ui-tag-remove")) input.focus();
    });
    paint();
    wrap._tags = { state: st, paint };
    return wrap;
  },
  update(el, prop, value, node) {
    const t = el._tags;
    if (prop === "value") {
      const next = Array.isArray(value) ? value.map(String) : [];
      if (next.length !== t.state.values.length || next.some((v, i) => v !== t.state.values[i])) {
        t.state.values = next;
        t.paint();
      }
    } else if (prop === "disabled") {
      el._control.disabled = !!value;
      t.paint();
    } else if (prop === "placeholder") el._control.placeholder = value || "";
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// "#abc" and "#aabbcc" (with or without "#") become "#rrggbb"; anything else, "".
function colorHex(text) {
  const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec((text || "").trim());
  if (!m) return "";
  const hex = m[1].length === 3 ? [...m[1]].map((c) => c + c).join("") : m[1];
  return `#${hex.toLowerCase()}`;
}

UI.kind("colorpicker", {
  leaf: true,
  create(node) {
    const p = node.p;
    const input = UI.h("input", "ui-color-input");
    input.type = "color";
    input.value = colorHex(p.value) || "#000000";
    input.disabled = !!p.disabled;
    input.setAttribute("aria-label", p.label ? UI.t("color.picker_of", { label: p.label }) : UI.t("color.label"));
    const hex = UI.h("input", "ui-input-control ui-color-hex");
    hex.type = "text";
    hex.value = input.value;
    hex.maxLength = 7;
    hex.spellcheck = false;
    hex.autocomplete = "off";
    hex.disabled = !!p.disabled;
    hex.setAttribute("aria-label", p.label ? UI.t("color.hex_of", { label: p.label }) : UI.t("color.hex"));
    const wrap = formBox(node, input, "ui-color-box");
    input.parentElement.append(hex);
    wrap._hex = hex;
    input.addEventListener("input", () => {
      hex.value = input.value;
      hex.removeAttribute("aria-invalid");
      UI.emit(wrap._node.id, "change", input.value);
    });
    const commit = () => {
      const color = colorHex(hex.value);
      if (!color) return hex.setAttribute("aria-invalid", "true");
      hex.removeAttribute("aria-invalid");
      hex.value = input.value = color;
      UI.emit(wrap._node.id, "change", color);
    };
    hex.addEventListener("change", commit);
    hex.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") commit();
    });
    hex.addEventListener("input", () => hex.removeAttribute("aria-invalid"));
    return wrap;
  },
  update(el, prop, value, node) {
    const input = el._control;
    if (prop === "value") {
      const color = colorHex(value);
      if (color && input.value !== color) input.value = el._hex.value = color;
    } else if (prop === "disabled") input.disabled = el._hex.disabled = !!value;
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- OTP, rating and form

function formOtpRender(inputs, code) {
  const chars = String(code || "").split("");
  inputs.forEach((input, i) => {
    if (input.value !== (chars[i] || "")) input.value = chars[i] || "";
  });
}

function formOtpController(wrap, inputs) {
  const length = inputs.length;
  const emit = () => {
    const code = inputs.map((input) => input.value).join("");
    UI.emit(wrap._node.id, "change", code);
    if (inputs.every((input) => input.value !== "")) UI.emit(wrap._node.id, "complete", code);
  };
  const fillFrom = (start, text) => {
    const digits = text.replace(/\D/g, "").split("");
    let at = start;
    for (const d of digits) {
      if (at >= length) break;
      inputs[at].value = d;
      at++;
    }
    return Math.min(at, length - 1);
  };
  inputs.forEach((input, i) => {
    input.addEventListener("input", () => {
      const digits = input.value.replace(/\D/g, "");
      if (!digits) {
        input.value = "";
        emit();
        return;
      }
      if (digits.length > 1) fillFrom(i, digits);
      else input.value = digits[0];
      let next = i + 1;
      while (next < length && inputs[next].value !== "") next++;
      inputs[Math.min(next, length - 1)].focus();
      emit();
    });
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Backspace") {
        ev.preventDefault();
        if (input.value !== "") input.value = "";
        else if (i > 0) {
          inputs[i - 1].value = "";
          inputs[i - 1].focus();
        }
        emit();
      } else if (ev.key === "ArrowLeft" && i > 0) {
        ev.preventDefault();
        inputs[i - 1].focus();
      } else if (ev.key === "ArrowRight" && i < length - 1) {
        ev.preventDefault();
        inputs[i + 1].focus();
      }
    });
    input.addEventListener("paste", (ev) => {
      ev.preventDefault();
      const data = ev.clipboardData || window.clipboardData;
      const text = data ? data.getData("text") : "";
      fillFrom(i, text);
      let last = i;
      inputs.forEach((inp, idx) => {
        if (inp.value !== "") last = idx;
      });
      inputs[Math.min(last + 1, length - 1)].focus();
      emit();
    });
    input.addEventListener("focus", () => input.select());
  });
}

UI.kind("otp", {
  leaf: true,
  create(node) {
    const p = node.p;
    const length = p.length || 6;
    const wrap = UI.h("div", "ui-field");
    if (p.label) {
      const label = UI.label(p, "label");
      label.htmlFor = `ui-control-${node.id}`;
      wrap.append(label);
    }
    const group = UI.h("div", "ui-otp");
    group.setAttribute("role", "group");
    if (p.label) group.setAttribute("aria-label", p.label);
    const inputs = [];
    for (let i = 0; i < length; i++) {
      const input = UI.h("input", "ui-otp-input");
      input.type = "text";
      input.inputMode = "numeric";
      input.autocomplete = i === 0 ? "one-time-code" : "off";
      input.maxLength = 1;
      input.disabled = !!p.disabled;
      if (i === 0) input.id = `ui-control-${node.id}`;
      input.setAttribute("aria-label", UI.t("otp.digit", { at: i + 1, total: length }));
      inputs.push(input);
      group.append(input);
    }
    formOtpRender(inputs, p.value);
    formOtpController(wrap, inputs);
    wrap.append(group);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = inputs[0];
    wrap._otp = { inputs };
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    return wrap;
  },
  update(el, prop, value, node) {
    const o = el._otp;
    if (prop === "value") {
      if (o.inputs.map((input) => input.value).join("") !== (value || "")) formOtpRender(o.inputs, value);
    } else if (prop === "disabled") {
      for (const input of o.inputs) input.disabled = !!value;
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

UI.kind("rating", {
  leaf: true,
  create(node) {
    const p = node.p;
    const max = p.max || 5;
    const wrap = UI.h("div", "ui-field");
    if (p.label) wrap.append(UI.label(p));
    const group = UI.h("div", "ui-rating");
    group.setAttribute("role", "radiogroup");
    group.setAttribute("aria-label", p.label || UI.t("rating.label"));
    const st = { value: Number(p.value) || 0 };
    const stars = [];
    const sync = () => {
      stars.forEach((star, i) => {
        const n = i + 1;
        star.setAttribute("aria-checked", String(n === st.value));
        star.classList.toggle("filled", n <= st.value);
        star.tabIndex = n === (st.value || 1) ? 0 : -1;
      });
    };
    const pick = (n, emit) => {
      st.value = n;
      sync();
      if (emit) UI.emit(wrap._node.id, "change", n);
    };
    for (let n = 1; n <= max; n++) {
      const star = UI.glyph("button", "ui-rating-star", "star", 20);
      star.type = "button";
      star.dataset.star = String(n);
      star.setAttribute("role", "radio");
      star.setAttribute("aria-label", UI.t("common.n_of", { n, total: max }));
      star.disabled = !!p.disabled;
      star.addEventListener("click", () => pick(n, true));
      stars.push(star);
      group.append(star);
    }
    group.addEventListener("keydown", (ev) => {
      if (p.disabled) return;
      const cur = st.value || 0;
      const controls = {
        ArrowRight: () => Math.min(max, cur + 1),
        ArrowUp: () => Math.min(max, cur + 1),
        ArrowLeft: () => Math.max(0, cur - 1),
        ArrowDown: () => Math.max(0, cur - 1),
        Home: () => 1,
        End: () => max,
        Delete: () => 0,
        0: () => 0,
      };
      const next = controls[ev.key];
      if (!next) return;
      ev.preventDefault();
      pick(next(), true);
      const target = stars[Math.max(0, st.value || 1) - 1];
      if (target) target.focus();
    });
    sync();
    wrap.append(group);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = group;
    wrap._rating = { state: st, sync, stars };
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    return wrap;
  },
  update(el, prop, value, node) {
    const r = el._rating;
    if (prop === "value") {
      r.state.value = Number(value) || 0;
      r.sync();
    } else if (prop === "disabled") {
      for (const star of r.stars) star.disabled = !!value;
    } else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});
