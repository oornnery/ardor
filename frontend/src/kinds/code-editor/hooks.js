// CodeEditor hooks: hover, completion and go-to-definition ask Python and wait for the answer.
// A request is an event with an id made here; Python answers with `send(key, "answer", {id, what, result})`, which
// arrives at `codeAnswer`. One request of each kind is open at a time: a new one cancels the older, and a late
// answer (after CODE_HOOK_MS, or for an old id) is dropped, so a slow handler never holds typing back.

const CODE_HOOK_MS = 1500; // same as the docstring of `CodeEditor`
const CODE_KINDS = [
  "function",
  "method",
  "class",
  "variable",
  "property",
  "keyword",
  "constant",
  "type",
  "text",
  "namespace",
];
const CODE_WORD = /[\w$]*/;
const CODE_WORD_ALL = /^[\w$]*$/;

const codeHas = (el, what) => (el._node.on || []).includes(what);

/** `{line, column}` (from 1) of a character offset. */
function codeLocate(doc, pos) {
  const line = doc.lineAt(pos);
  return { line: line.number, column: pos - line.from + 1 };
}

/** Emits one event at a time, in order: the text of a change must reach Python before the save or the question. */
function codeEmit(el, name, data) {
  el._chain = el._chain.then(() => UI.emit(el._node.id, name, data)).catch(() => {});
  return el._chain;
}

function codeAsk(el, what, args) {
  codeFlush(el); // the position is in the text of now: the handler must see that text
  const open = el._ask.get(what);
  if (open) open.done(null); // a newer question of the same kind replaces the older
  return new Promise((resolve) => {
    const id = ++el._askSeq;
    const done = (result) => {
      clearTimeout(timer);
      if (el._ask.get(what)?.id === id) el._ask.delete(what);
      resolve(result);
    };
    const timer = setTimeout(() => done(null), CODE_HOOK_MS);
    el._ask.set(what, { id, done });
    codeEmit(el, what, { id, ...args });
  });
}

/** Python's answer (`receive` "answer"). */
function codeAnswer(el, { id, what, result }) {
  const open = el._ask.get(what);
  if (open && open.id === id) open.done(result ?? null);
}

function codeHover(el) {
  return window.ArdorCM.hoverTooltip(async (view, pos) => {
    if (!codeHas(el, "hover")) return null;
    const text = await codeAsk(el, "hover", codeLocate(view.state.doc, pos));
    if (typeof text !== "string" || !text) return null;
    // plain text only: textContent, never HTML
    return { pos, above: true, create: () => ({ dom: UI.h("div", "ui-code-hover", text) }) };
  });
}

function codeOption(item) {
  const option = { label: String(item.label), apply: item.insert ?? String(item.label) };
  if (item.detail) option.detail = String(item.detail);
  if (CODE_KINDS.includes(item.kind)) option.type = item.kind;
  return option;
}

async function codeSuggest(el, ctx) {
  if (!codeHas(el, "complete")) return null;
  const word = ctx.matchBefore(CODE_WORD);
  if (!word || (word.from === word.to && !ctx.explicit)) return null;
  const where = codeLocate(ctx.state.doc, ctx.pos);
  const items = await codeAsk(el, "complete", { ...where, prefix: ctx.state.sliceDoc(word.from, word.to) });
  if (ctx.aborted || !Array.isArray(items) || !items.length) return null;
  return { from: word.from, options: items.map(codeOption), validFor: CODE_WORD_ALL };
}

/** Ask for the definition of what is at `pos` and move the caret there. */
function codeDefine(el, view, pos) {
  if (!codeHas(el, "definition")) return false;
  codeAsk(el, "definition", codeLocate(view.state.doc, pos)).then((to) => {
    if (to && el._cm) codeGoto(el, to.line, to.column);
  });
  return true;
}

function codeDefinition(el) {
  const { EditorView, keymap } = window.ArdorCM;
  const click = (ev, view) => {
    if (ev.button !== 0 || !(ev.ctrlKey || ev.metaKey)) return false;
    const pos = view.posAtCoords({ x: ev.clientX, y: ev.clientY });
    if (pos == null || !codeDefine(el, view, pos)) return false;
    ev.preventDefault();
    return true;
  };
  return [
    keymap.of([{ key: "F12", run: (view) => codeDefine(el, view, view.state.selection.main.head) }]),
    EditorView.domEventHandlers({ mousedown: click }),
  ];
}

/** The extensions of the three hooks; each one answers only if Python gave the editor that handler. */
function codeHooks(el) {
  return [
    codeHover(el),
    window.ArdorCM.autocompletion({ override: [(ctx) => codeSuggest(el, ctx)] }),
    codeDefinition(el),
  ];
}

UI.codeHooks = { install: codeHooks, answer: codeAnswer };
