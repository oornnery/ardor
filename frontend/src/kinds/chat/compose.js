// Chat composer triggers: "/" opens the commands and "@" the mentions in a listbox above the field.
// The list reuses the Select option rows (`formPaintList`, `formSetActive`, `formStep`) and `paletteText`.

const COMPOSE_QUERY_MS = 150; // typing pause before `on_mention_query`, like CommandPalette's `on_query`
const COMPOSE_QUERY_MAX = 200; // Python refuses longer text

/** The trigger before the caret: "/" only at the very start of the text, "@" at the start or after a space. */
function composeToken(ta) {
  const before = ta.value.slice(0, ta.selectionStart);
  const command = /^\/(\S*)$/.exec(before);
  const mention = /(?:^|\s)@(\S*)$/.exec(before);
  const hit = command || mention;
  if (!hit || hit[1].length > COMPOSE_QUERY_MAX) return null;
  return { kind: command ? "command" : "mention", query: hit[1], start: before.length - hit[1].length - 1 };
}

/** What the list shows: the commands or mentions matching the text (the app's own search is trusted as it is). */
function composeItems(p, token) {
  const mention = token.kind === "mention";
  const all = (mention ? p.mentions : p.commands) || [];
  const query = paletteText(token.query);
  if (mention && p.search_mentions) return all;
  return all.filter((item) => paletteText(`${item.name} ${item.description || ""}`).includes(query));
}

function composeOption(item, prefix) {
  const label = UI.h("span", "ui-chat-pick");
  label.append(UI.h("span", "ui-chat-pick-name", prefix + item.name));
  if (item.description) label.append(UI.h("span", "ui-chat-pick-desc", item.description));
  return { value: item.name, label, icon: item.icon, item };
}

function composeClose(el) {
  const c = el._compose;
  if (c.open) UI.setOpen(c.popup, false);
  c.open = false;
  c.sig = "";
  el._ta.setAttribute("aria-expanded", "false");
  el._ta.removeAttribute("aria-activedescendant");
  composeSearch(el, "");
}

/** `on_mention_query`: the text after "@", sent after a pause (and "" when the list closes). */
function composeSearch(el, text) {
  const c = el._compose;
  clearTimeout(c.timer);
  if (!el._node.p.search_mentions || text === c.sent) return;
  const send = () => {
    c.sent = text;
    UI.emit(el._node.id, "mention_query", text);
  };
  if (text === "") send();
  else c.timer = setTimeout(send, COMPOSE_QUERY_MS);
}

function composeSay(el, count) {
  el._compose.say.textContent = count ? UI.t("chat.results", { count }) : UI.t("common.no_results");
}

function composePaint(el, items, prefix) {
  const c = el._compose;
  const options = items.map((item) => composeOption(item, prefix));
  c.options = options;
  if (options.length) formPaintList(c.popup, options, () => false, c.active);
  else {
    const empty = UI.h("div", "ui-option-empty", UI.t("common.no_results"));
    empty.setAttribute("role", "presentation");
    c.popup.replaceChildren(empty);
  }
  formSetActive(c.popup, el._ta, options.length ? c.active : -1);
  composeSay(el, options.length);
}

/** Opens, updates or closes the list for what is before the caret. `force` repaints even if nothing was typed. */
function composeRefresh(el, force = false) {
  const c = el._compose;
  const token = composeToken(el._ta);
  const sig = token ? `${token.kind}|${token.start}|${token.query}` : "";
  if (!token || c.dismissed === `${token.kind}|${token.start}`) {
    if (!token) c.dismissed = "";
    return composeClose(el);
  }
  const p = el._node.p;
  const items = composeItems(p, token);
  if (!items.length && !(token.kind === "mention" && p.search_mentions)) return composeClose(el);
  if (sig === c.sig && !force) return;
  if (token.kind === "mention") composeSearch(el, token.query);
  const fresh = sig !== c.sig;
  c.token = token;
  c.sig = sig;
  if (fresh) c.active = items.length ? 0 : -1;
  c.active = Math.min(c.active, items.length - 1);
  composePaint(el, items, token.kind === "command" ? "/" : "@");
  if (!c.open) {
    c.open = true;
    UI.setOpen(c.popup, true);
    el._ta.setAttribute("aria-expanded", "true");
  }
}

function composePick(el, option) {
  const c = el._compose;
  const { token } = c;
  const p = el._node.p;
  if (!option || !token) return;
  const run = token.kind === "command" && p.run_command;
  const prefix = token.kind === "command" ? "/" : "@";
  const ta = el._ta;
  ta.setRangeText(run ? "" : `${prefix}${option.value} `, token.start, ta.selectionStart, "end");
  composeClose(el);
  ta.dispatchEvent(new Event("input", { bubbles: true })); // grows, enables Send, sends the draft
  if (run) {
    ta._typing.flush(); // Python has the text without the token before the command runs
    UI.emit(el._node.id, "command", option.value);
  }
  ta.focus();
}

function composeKey(el, ev) {
  const c = el._compose;
  if (!c.open || ev.isComposing) return;
  const { key } = ev;
  const stop = () => {
    ev.preventDefault();
    ev.stopImmediatePropagation();
  };
  if ((key === "ArrowDown" || key === "ArrowUp") && c.options.length) {
    stop();
    c.active = formStep(c.options, c.active, key === "ArrowDown" ? 1 : -1);
    formPaintList(c.popup, c.options, () => false, c.active);
    formSetActive(c.popup, el._ta, c.active);
  } else if ((key === "Enter" || key === "Tab") && !ev.shiftKey && c.options[c.active]) {
    stop();
    composePick(el, c.options[c.active]);
  } else if (key === "Escape") {
    stop();
    c.dismissed = `${c.token.kind}|${c.token.start}`; // stays closed until the token changes
    composeClose(el);
  }
}

function composeAria(el) {
  const p = el._node.p;
  const on = !!(p.commands || p.mentions || p.search_mentions);
  const ta = el._ta;
  if (on) {
    ta.setAttribute("role", "combobox");
    ta.setAttribute("aria-autocomplete", "list");
    ta.setAttribute("aria-haspopup", "listbox");
    ta.setAttribute("aria-controls", el._compose.popup.id);
    ta.setAttribute("aria-expanded", String(el._compose.open));
  } else
    for (const name of ["role", "aria-autocomplete", "aria-haspopup", "aria-controls", "aria-expanded"])
      ta.removeAttribute(name);
}

UI.chatCompose = {
  wire(el, node) {
    const popup = UI.h("div", "ui-select-popup ui-chat-picks");
    popup.id = `ui-chat-picks-${node.id}`;
    popup.setAttribute("role", "listbox");
    popup.setAttribute("aria-label", UI.t("chat.suggestions"));
    popup.hidden = true;
    const say = UI.h("span", "ui-chat-sr");
    say.setAttribute("role", "status");
    el.append(popup, say);
    el._compose = { popup, say, open: false, sig: "", active: -1, options: [], token: null, sent: "", dismissed: "" };
    const ta = el._ta;
    popup.addEventListener("mousedown", (ev) => ev.preventDefault()); // the field keeps the focus
    popup.addEventListener("click", (ev) => {
      const row = ev.target.closest(".ui-option");
      if (row) composePick(el, el._compose.options[[...popup.querySelectorAll(".ui-option")].indexOf(row)]);
    });
    ta.addEventListener("keydown", (ev) => composeKey(el, ev), { capture: true });
    ta.addEventListener("input", () => composeRefresh(el));
    ta.addEventListener("click", () => composeRefresh(el));
    ta.addEventListener("keyup", (ev) => {
      if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(ev.key)) composeRefresh(el);
    });
    ta.addEventListener("blur", () => composeClose(el));
    queueMicrotask(() => composeAria(el)); // the node is only set on the element after `create`
  },
  refresh: (el) => composeRefresh(el),
  /** The props that only change the lists: handled here so the field is not rebuilt (it would lose the focus). */
  update(el, prop) {
    if (!["commands", "mentions", "run_command", "search_mentions"].includes(prop)) return false;
    composeAria(el);
    composeRefresh(el, true);
    return true;
  },
};
