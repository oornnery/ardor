// Efeitos de tela pedidos pelo Python: toasts e diálogos prontos (confirm, prompt, choose, alert).

const TOAST_MAX = 4;

/** Fecha o toast com a saída em fade (de novo não faz nada). */
function dismiss(toast) {
  if (toast.dataset.state !== "closed") UI.exit(toast, () => toast.remove());
}

UI.toast = ({ text, tone = "default", description, duration = 4 }) => {
  let region = document.getElementById("ui-toasts");
  if (!region) {
    region = UI.h("section", "ui-toasts");
    region.id = "ui-toasts";
    region.setAttribute("aria-live", "polite");
    region.setAttribute("aria-label", "Avisos");
    region.dataset.position = UI.toastPosition || "bottom-right";
    document.body.append(region);
  }
  const toast = UI.h("div", `ui-toast ${tone}`);
  toast.setAttribute("role", tone === "destructive" ? "alert" : "status");
  if (UI.ICONS[tone]) toast.append(UI.glyph("span", "ui-toast-icon", tone));
  toast.append(UI.h("div", "ui-toast-title", text));
  if (description) toast.append(UI.h("div", "ui-toast-description", description));
  const close = UI.glyph("button", "ui-toast-close", "x", 14);
  close.type = "button";
  close.setAttribute("aria-label", "Fechar aviso");
  close.addEventListener("click", () => dismiss(toast));
  toast.append(close);
  region.append(toast);
  while (region.children.length > TOAST_MAX) region.firstElementChild.remove();
  if (duration > 0) setTimeout(() => dismiss(toast), duration * 1000);
};

/** Diálogo pronto sobre <dialog>: foco preso, Esc e fundo inerte vêm do navegador. */
UI.dialog = ({
  id,
  kind,
  title,
  message,
  yes = "OK",
  no = "Cancelar",
  destructive,
  initial = "",
  placeholder = "",
  options = [],
}) => {
  const dlg = UI.h("dialog", "ui-dialog ui-dialog-small");
  const form = UI.h("form", "ui-dialog-body");
  form.method = "dialog";
  if (title) form.append(UI.h("h2", "ui-dialog-title", title));
  form.append(UI.h("p", "ui-dialog-description", message));
  let input = null;
  if (kind === "prompt") {
    input = UI.h("input", "ui-input-control");
    input.value = initial;
    input.placeholder = placeholder;
    input.setAttribute("aria-label", title || message);
    const box = UI.h("div", "ui-input");
    box.append(input);
    form.append(box);
  }
  let picked = null;
  for (const option of options) {
    const pick = UI.h("button", "ui-button outline md", option);
    pick.value = "yes";
    pick.addEventListener("click", () => (picked = option));
    form.append(pick);
  }
  const footer = UI.h("div", "ui-dialog-footer");
  if (kind !== "alert") {
    const cancel = UI.h("button", "ui-button outline md", no);
    cancel.value = "no";
    footer.append(cancel);
  }
  const ok = UI.h("button", `ui-button ${destructive ? "destructive" : "primary"} md`, yes);
  ok.value = "yes";
  if (kind !== "choose") footer.append(ok);
  form.append(footer);
  dlg.append(form);
  document.body.append(dlg);
  dlg.addEventListener("close", () => {
    const reply = dlg.returnValue === "yes" ? "yes" : "no";
    if (kind !== "alert") UI.transport.event(id, reply, input ? input.value : picked);
    UI.exit(dlg, () => dlg.remove()); // o <dialog> fecha com a transição; sai do DOM no fim
  });
  dlg.showModal();
  (input || (kind === "choose" ? form.querySelector("button") : ok)).focus();
};
