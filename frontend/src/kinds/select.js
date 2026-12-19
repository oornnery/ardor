// Select e Combobox: listbox ARIA à mão (sem biblioteca).

// ---------------------------------------------------------------- select (listbox à mão)

// ponto de estado ("dot:success") ou ícone antes do rótulo
// Abre a lista para cima quando não cabe embaixo e cabe em cima.
function formFlip(popup) {
  popup.classList.remove("up");
  const box = popup.getBoundingClientRect();
  const anchor = popup.parentElement.getBoundingClientRect();
  popup.classList.toggle("up", box.bottom > window.innerHeight - 8 && anchor.top - box.height > 8);
}

function optionContent(opt) {
  const parts = [];
  if (opt.dot) parts.push(UI.h("span", `ui-dot ${opt.dot}`));
  else if (opt.icon) parts.push(UI.icon(opt.icon, 14));
  parts.push(opt.label);
  return parts;
}

function formFindOption(options, value) {
  return options.findIndex((opt) => formSame(opt.value, value));
}

function formPaintList(popup, options, isSelected, active) {
  popup.replaceChildren();
  options.forEach((opt, i) => {
    const cls = `ui-option${isSelected(opt) ? " selected" : ""}${i === active ? " active" : ""}`;
    const item = UI.h("div", cls);
    item.append(...optionContent(opt));
    item.id = `${popup.id}-opt-${i}`;
    item.setAttribute("role", "option");
    item.setAttribute("aria-selected", String(!!isSelected(opt)));
    popup.append(item);
  });
}

function formSetActive(popup, trigger, active) {
  const items = popup.querySelectorAll(".ui-option");
  items.forEach((item, i) => {
    item.classList.toggle("active", i === active);
  });
  const cur = active >= 0 ? items[active] : null;
  if (cur) {
    trigger.setAttribute("aria-activedescendant", cur.id);
    cur.scrollIntoView({ block: "nearest" });
  } else trigger.removeAttribute("aria-activedescendant");
}

function formSelectController(wrap, trigger, popup, p, labelSpan) {
  const st = { open: false, active: -1, value: p.value, options: p.options || [] };
  let typed = "";
  let typedTimer = null;
  const syncLabel = () => {
    const i = formFindOption(st.options, st.value);
    labelSpan.replaceChildren(...(i >= 0 ? optionContent(st.options[i]) : [p.placeholder || ""]));
    labelSpan.classList.toggle("placeholder", i < 0);
  };
  const paint = () => {
    formPaintList(popup, st.options, (opt) => formSame(opt.value, st.value), st.active);
    formSetActive(popup, trigger, st.active);
  };
  const move = (delta) => {
    const n = st.options.length;
    if (!n) return;
    st.active = st.active < 0 ? (delta > 0 ? 0 : n - 1) : (st.active + delta + n) % n;
    paint();
  };
  const close = (refocus) => {
    if (!st.open) return;
    st.open = false;
    UI.setOpen(popup, false);
    trigger.setAttribute("aria-expanded", "false");
    trigger.removeAttribute("aria-activedescendant");
    st.active = -1;
    if (refocus) trigger.focus();
  };
  const open = () => {
    if (trigger.disabled || st.open) return;
    st.open = true;
    UI.setOpen(popup, true);
    trigger.setAttribute("aria-expanded", "true");
    st.active = Math.max(0, formFindOption(st.options, st.value));
    paint();
    formFlip(popup);
  };
  const choose = (i) => {
    const opt = st.options[i];
    if (!opt) return;
    st.value = opt.value;
    syncLabel();
    close(true);
    UI.emit(wrap._node.id, "change", opt.value);
  };
  const typeahead = (char) => {
    typed += char.toLowerCase();
    clearTimeout(typedTimer);
    typedTimer = setTimeout(() => {
      typed = "";
    }, 500);
    const n = st.options.length;
    for (let step = 1; step <= n; step++) {
      const i = (Math.max(st.active, -1) + step + n) % n;
      if (st.options[i].label.toLowerCase().startsWith(typed)) {
        st.active = i;
        paint();
        break;
      }
    }
  };
  trigger.addEventListener("click", () => (st.open ? close(true) : open()));
  trigger.addEventListener("keydown", (ev) => {
    const key = ev.key;
    if (!st.open) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(key)) {
        ev.preventDefault();
        open();
      }
      return;
    }
    if (key === "ArrowDown" || key === "ArrowUp") {
      ev.preventDefault();
      move(key === "ArrowDown" ? 1 : -1);
    } else if (key === "Enter" || key === " ") {
      ev.preventDefault();
      choose(st.active);
    } else if (key === "Escape") {
      ev.preventDefault();
      ev.stopPropagation();
      close(true);
    } else if (key === "Tab") close(false);
    else if (key === "Home" || key === "End") {
      ev.preventDefault();
      st.active = key === "Home" ? 0 : st.options.length - 1;
      paint();
    } else if (key.length === 1 && !ev.ctrlKey && !ev.metaKey && !ev.altKey) typeahead(key);
  });
  popup.addEventListener("mousedown", (ev) => ev.preventDefault());
  popup.addEventListener("click", (ev) => {
    const item = ev.target.closest(".ui-option");
    if (!item || !popup.contains(item)) return;
    choose([...popup.children].indexOf(item));
  });
  const outside = (ev) => {
    if (!wrap.isConnected) {
      document.removeEventListener("pointerdown", outside);
      return;
    }
    if (!wrap.contains(ev.target)) close(false);
  };
  document.addEventListener("pointerdown", outside);
  syncLabel();
  return {
    state: st,
    sync() {
      syncLabel();
      if (st.open) paint();
    },
  };
}

UI.kind("select", {
  leaf: true,
  create(node) {
    const p = node.p;
    const id = `ui-control-${node.id}`;
    const wrap = UI.h("div", "ui-field ui-select-field");
    if (p.label) {
      const label = UI.label(p, "label");
      label.htmlFor = id;
      wrap.append(label);
    }
    const box = UI.h("div", "ui-select");
    box.id = id;
    const trigger = UI.h("button", "ui-select-trigger");
    trigger.type = "button";
    trigger.setAttribute("role", "combobox");
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    trigger.setAttribute("aria-controls", `${id}-list`);
    trigger.setAttribute("aria-label", p.label || p.placeholder || "Selecionar");
    trigger.disabled = !!p.disabled;
    const labelSpan = UI.h("span", "ui-select-label");
    const caret = UI.glyph("span", "ui-select-caret", "down");
    caret.setAttribute("aria-hidden", "true");
    trigger.append(labelSpan, caret);
    const popup = UI.h("div", "ui-select-popup");
    popup.id = `${id}-list`;
    popup.setAttribute("role", "listbox");
    if (p.label) popup.setAttribute("aria-label", p.label);
    popup.hidden = true;
    box.append(trigger, popup);
    wrap.append(box);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = trigger;
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    wrap._select = formSelectController(wrap, trigger, popup, p, labelSpan);
    return wrap;
  },
  update(el, prop, value, node) {
    const ctrl = el._select;
    if (prop === "value") {
      ctrl.state.value = value;
      ctrl.sync();
    } else if (prop === "disabled") el._control.disabled = !!value;
    else if (prop === "placeholder") ctrl.sync();
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});

// ---------------------------------------------------------------- combobox (select com busca)

function formComboLabel(options, value) {
  const i = formFindOption(options, value);
  return i >= 0 ? options[i].label : "";
}

function formComboboxController(wrap, input, popup, chips, p) {
  const options = p.options || [];
  const multi = !!p.multi;
  const st = {
    open: false,
    active: -1,
    query: "",
    visible: [],
    value: multi ? null : p.value,
    values: multi && Array.isArray(p.value) ? [...p.value] : [],
  };
  const selected = (opt) => (multi ? st.values.some((v) => formSame(v, opt.value)) : formSame(opt.value, st.value));
  const emit = () => UI.emit(wrap._node.id, "change", multi ? st.values.slice() : st.value);
  const paint = () => {
    if (!st.visible.length) {
      const empty = UI.h("div", "ui-option-empty", "Nenhuma opção");
      empty.setAttribute("role", "presentation");
      popup.replaceChildren(empty);
    } else formPaintList(popup, st.visible, selected, st.active);
    formSetActive(popup, input, st.open ? st.active : -1);
  };
  const refresh = () => {
    const q = st.query.trim().toLowerCase();
    st.visible = q ? options.filter((opt) => opt.label.toLowerCase().includes(q)) : options.slice();
    if (!st.visible.length) st.active = -1;
    else st.active = Math.max(0, Math.min(st.active, st.visible.length - 1));
    paint();
  };
  const paintChips = () => {
    chips.replaceChildren();
    chips.hidden = st.values.length === 0;
    if (!multi) return;
    for (const v of st.values) {
      const label = formComboLabel(options, v) || String(v);
      const chip = UI.h("span", "ui-tag");
      chip.append(UI.h("span", "ui-tag-text", label));
      const x = UI.glyph("button", "ui-tag-remove", "x", 12);
      x.type = "button";
      x.tabIndex = -1;
      x.disabled = !!p.disabled;
      x.setAttribute("aria-label", `Remover ${label}`);
      x.addEventListener("click", (ev) => {
        ev.stopPropagation();
        st.values = st.values.filter((item) => !formSame(item, v));
        paintChips();
        refresh();
        emit();
        input.focus();
      });
      chip.append(x);
      chips.append(chip);
    }
  };
  const restoreInput = () => {
    st.query = "";
    input.value = multi ? "" : formComboLabel(options, st.value);
  };
  const close = (refocus) => {
    if (!st.open) return;
    st.open = false;
    UI.setOpen(popup, false);
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    st.active = -1;
    restoreInput();
    if (refocus) input.focus();
  };
  const open = () => {
    if (input.disabled || st.open) return;
    st.open = true;
    UI.setOpen(popup, true);
    input.setAttribute("aria-expanded", "true");
    if (!multi) st.query = "";
    st.active = Math.max(0, formFindOption(options, st.value));
    refresh();
    formFlip(popup);
  };
  const choose = (i) => {
    const opt = st.visible[i];
    if (!opt) return;
    if (multi) {
      const at = st.values.findIndex((v) => formSame(v, opt.value));
      if (at >= 0) st.values.splice(at, 1);
      else st.values.push(opt.value);
      paintChips();
      st.query = "";
      input.value = "";
      st.active = i;
      refresh();
      emit();
      input.focus();
    } else {
      st.value = opt.value;
      close(true);
      emit();
    }
  };
  const move = (delta) => {
    const n = st.visible.length;
    if (!n) return;
    st.active = st.active < 0 ? (delta > 0 ? 0 : n - 1) : (st.active + delta + n) % n;
    paint();
  };
  input.addEventListener("input", () => {
    st.query = input.value;
    if (!st.open) {
      st.open = true;
      UI.setOpen(popup, true);
      input.setAttribute("aria-expanded", "true");
    }
    st.active = 0;
    refresh();
    formFlip(popup);
  });
  input.addEventListener("click", () => {
    if (!st.open) open();
  });
  input.addEventListener("keydown", (ev) => {
    const key = ev.key;
    if (key === "ArrowDown" || key === "ArrowUp") {
      ev.preventDefault();
      if (!st.open) open();
      else move(key === "ArrowDown" ? 1 : -1);
    } else if (key === "Enter") {
      if (st.open) {
        ev.preventDefault();
        if (st.active >= 0) choose(st.active);
      }
    } else if (key === "Escape") {
      if (st.open) {
        ev.preventDefault();
        ev.stopPropagation();
        close(true);
      }
    } else if (key === "Tab") close(false);
    else if (key === "Backspace" && multi && input.value === "" && st.values.length) {
      ev.preventDefault();
      st.values.pop();
      paintChips();
      refresh();
      emit();
    } else if ((key === "Home" || key === "End") && st.open) {
      ev.preventDefault();
      st.active = key === "Home" ? 0 : st.visible.length - 1;
      paint();
    }
  });
  popup.addEventListener("mousedown", (ev) => ev.preventDefault());
  popup.addEventListener("click", (ev) => {
    const item = ev.target.closest(".ui-option");
    if (!item || !popup.contains(item)) return;
    choose([...popup.querySelectorAll(".ui-option")].indexOf(item));
  });
  const outside = (ev) => {
    if (!wrap.isConnected) {
      document.removeEventListener("pointerdown", outside);
      return;
    }
    if (!wrap.contains(ev.target)) close(false);
  };
  document.addEventListener("pointerdown", outside);
  paintChips();
  restoreInput();
  return {
    state: st,
    sync(value) {
      if (multi) {
        st.values = Array.isArray(value) ? [...value] : [];
        paintChips();
      } else {
        st.value = value;
        if (!st.open) input.value = formComboLabel(options, st.value);
      }
      if (st.open) refresh();
    },
    repaint() {
      paintChips();
    },
  };
}

UI.kind("combobox", {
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
    const combo = UI.h("div", "ui-combobox");
    const box = UI.h("div", "ui-input ui-combobox-box");
    const chips = UI.h("span", "ui-combobox-chips");
    chips.hidden = true;
    const input = UI.h("input", "ui-input-control ui-combobox-input");
    input.id = id;
    input.type = "text";
    input.autocomplete = "off";
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-haspopup", "listbox");
    input.setAttribute("aria-expanded", "false");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-controls", `${id}-list`);
    input.setAttribute("aria-label", p.label || p.placeholder || "Buscar opção");
    input.placeholder = p.placeholder || "";
    input.disabled = !!p.disabled;
    const caret = UI.glyph("span", "ui-select-caret", "updown");
    caret.setAttribute("aria-hidden", "true");
    box.append(chips, input, caret);
    const popup = UI.h("div", "ui-select-popup");
    popup.id = `${id}-list`;
    popup.setAttribute("role", "listbox");
    if (p.label) popup.setAttribute("aria-label", p.label);
    popup.hidden = true;
    combo.append(box, popup);
    wrap.append(combo);
    const help = UI.h("p", "ui-field-help");
    help.hidden = true;
    wrap.append(help);
    wrap._control = input;
    if (p.description || p.error) UI.fieldHelp(wrap, p);
    box.addEventListener("click", (ev) => {
      if (!ev.target.closest(".ui-tag-remove")) input.focus();
    });
    wrap._combobox = formComboboxController(wrap, input, popup, chips, p);
    return wrap;
  },
  update(el, prop, value, node) {
    const ctrl = el._combobox;
    if (prop === "value") ctrl.sync(value);
    else if (prop === "disabled") {
      el._control.disabled = !!value;
      ctrl.repaint();
    } else if (prop === "placeholder") el._control.placeholder = value || "";
    else if (prop === "error" || prop === "description" || prop === "description_html") UI.fieldHelp(el, node.p);
    else return false;
    return true;
  },
});
