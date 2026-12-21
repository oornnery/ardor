// DataView form view (components/dataview_form.py): the fields keep what is typed and Submit sends it all at once.

const DVF_FIELD = "[data-key^='dvf-']";

/** The fields have no handler of their own, so nothing reaches Python when they change; this keeps what they say. */
const dvfEmit = UI.emit;
UI.emit = (id, name, data) => {
  if (name === "change" || name === "input") {
    const field = UI.els.get(id)?.closest?.(DVF_FIELD);
    const form = field?.closest(".ui-dvform");
    if (form) form._draft[field.dataset.key.slice(4)] = data;
  }
  return dvfEmit(id, name, data);
};

const dvfFields = (form) => [...form.querySelectorAll(DVF_FIELD)];

/** Text boxes send on blur or Enter: read them straight, so a value still being typed is not lost. */
function dvfCollect(form) {
  for (const field of dvfFields(form)) {
    const box = ["input", "textarea"].includes(field._node.t) ? field.querySelector("input,textarea") : null;
    if (box) form._draft[field.dataset.key.slice(4)] = box.value;
  }
  return form._draft;
}

function dvfClearErrors(form) {
  for (const msg of form.querySelectorAll(".ui-dvform-error")) msg.remove();
  for (const box of form.querySelectorAll("[aria-invalid]")) box.removeAttribute("aria-invalid");
}

function dvfShow(form, text, tone) {
  form._status.textContent = text;
  form._status.className = `ui-dvform-status ${tone}`;
}

function dvfErrors(form, data) {
  dvfClearErrors(form);
  let first = null;
  for (const [name, text] of Object.entries(data.errors)) {
    const field = form.querySelector(`[data-key="dvf-${CSS.escape(name)}"]`);
    if (!field) continue;
    const msg = UI.h("p", "ui-dvform-error", text);
    msg.setAttribute("role", "alert");
    field.append(msg);
    const box = field.querySelector("input,textarea,button");
    box?.setAttribute("aria-invalid", "true");
    first ??= box;
  }
  dvfShow(form, data.message, "bad");
  first?.focus();
}

/** Builds every field again from its node: empty, as the page first drew it. */
function dvfClear(form, message) {
  dvfClearErrors(form);
  for (const field of dvfFields(form)) field.replaceWith(UI.build(field._node));
  form._draft = {};
  dvfShow(form, message, "ok");
}

UI.kind("dvform", {
  create(node) {
    const form = UI.h("form", "ui-dvform");
    form.noValidate = true;
    form._draft = {};
    form._slot = UI.h("div", "ui-dvform-fields");
    form._status = UI.h("p", "ui-dvform-status");
    form._status.setAttribute("role", "status");
    form.append(form._slot, form._status);
    form.setAttribute("aria-label", node.p.label || UI.t("dataview.label"));
    form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      dvfClearErrors(form);
      dvfShow(form, "", "");
      UI.emit(form._node.id, "submit", dvfCollect(form));
    });
    form.addEventListener("input", () => dvfShow(form, "", ""));
    return form;
  },
  receive(form, name, data) {
    if (name === "errors") dvfErrors(form, data);
    else if (name === "saved") dvfClear(form, data);
  },
});
