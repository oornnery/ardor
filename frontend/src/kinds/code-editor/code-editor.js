// CodeEditor on CodeMirror 6, loaded from libs/codemirror only when one is on screen (`window.ArdorCM`).
// The text is never put in the page as HTML. The theme is in theme.js, the hooks in hooks.js.

const CODE_CURSOR_MS = 150; // the caret must rest this long before `on_cursor` fires
const CODE_SELECTED_MAX = 10000; // same as `SELECTED_MAX` in components/code_editor.py
const CODE_ECHO_MAX = 4; // texts sent and not yet echoed back by Python
const CODE_LABEL = UI.t("code_editor.label");
const CODE_SETTINGS = ["readonly", "line_numbers", "wrap", "tab_size", "indent_with_tabs", "placeholder", "label"];
const codeEditors = new Set(); // elements, for the theme
let codeRemoteNote = null; // marks a change that came from Python: it is not sent back

const codeNormalize = (text) => (text ?? "").replace(/\r\n?/g, "\n"); // what CodeMirror keeps in a document

function codeLanguage(name) {
  const make = name && Object.hasOwn(window.ArdorCM.languages, name) ? window.ArdorCM.languages[name] : null;
  return make ? make() : [];
}

/** Extensions that depend on the props; one compartment holds them all. */
function codeSettings(p) {
  const { EditorState, EditorView, indentUnit, lineNumbers, highlightActiveLineGutter, placeholder } = window.ArdorCM;
  const size = p.tab_size || 4;
  return [
    EditorState.tabSize.of(size),
    indentUnit.of(p.indent_with_tabs ? "\t" : " ".repeat(size)),
    EditorState.readOnly.of(!!p.readonly),
    EditorView.editable.of(!p.readonly),
    p.line_numbers === false ? [] : [lineNumbers(), highlightActiveLineGutter()],
    p.wrap ? EditorView.lineWrapping : [],
    p.placeholder ? placeholder(p.placeholder) : [],
    EditorView.contentAttributes.of({
      "aria-label": p.label || CODE_LABEL,
      "aria-readonly": p.readonly ? "true" : "false",
    }),
  ];
}

/** The character offset of (line, column), kept inside the document. */
function codePosAt(doc, line, column = 1) {
  const at = doc.line(Math.min(Math.max(line, 1), doc.lines));
  return at.from + Math.min(Math.max(column - 1, 0), at.length);
}

// ---------------------------------------------------------------- text going to Python

function codeFlush(el) {
  if (!el._timer) return;
  clearTimeout(el._timer);
  el._timer = 0;
  const text = el._cm.view.state.doc.toString();
  el._echoes.push(text);
  if (el._echoes.length > CODE_ECHO_MAX) el._echoes.shift();
  codeEmit(el, "change", text);
}

function codeCursor(el) {
  el._cursorTimer = 0;
  if (!el._cm) return;
  const { state } = el._cm.view;
  const { from, to, head } = state.selection.main;
  const where = codeLocate(state.doc, head);
  const text = state.sliceDoc(from, Math.min(to, from + CODE_SELECTED_MAX));
  codeEmit(el, "cursor", { line: where.line, column: where.column, start: from, end: to, text });
}

function codeChanged(el, update) {
  const note = codeRemoteNote;
  if (update.docChanged && !update.transactions.every((tr) => tr.annotation(note))) {
    clearTimeout(el._timer);
    el._timer = setTimeout(() => codeFlush(el), el._node.p.debounce || 0);
  }
  if ((update.selectionSet || update.docChanged) && codeHas(el, "cursor")) {
    clearTimeout(el._cursorTimer);
    el._cursorTimer = setTimeout(() => codeCursor(el), CODE_CURSOR_MS);
  }
}

function codeSave(el) {
  if (!codeHas(el, "save")) return false; // the app's own Ctrl+S, if any, still works
  codeFlush(el);
  codeEmit(el, "save", el._cm.view.state.doc.toString());
  return true;
}

// ---------------------------------------------------------------- text coming from Python

/** `[from, to, insert]` that turns `old` into `text` changing only the middle (the caret stays where it was). */
function codeSpan(old, text) {
  const high = (c) => c >= 0xd800 && c <= 0xdbff;
  const low = (c) => c >= 0xdc00 && c <= 0xdfff;
  const max = Math.min(old.length, text.length);
  let a = 0;
  while (a < max && old.charCodeAt(a) === text.charCodeAt(a)) a++;
  if (a && high(old.charCodeAt(a - 1))) a--; // not between the halves of a surrogate pair
  let b = 0;
  while (b < max - a && old.charCodeAt(old.length - 1 - b) === text.charCodeAt(text.length - 1 - b)) b++;
  if (b && low(old.charCodeAt(old.length - b))) b--;
  return [a, old.length - b, text.slice(a, text.length - b)];
}

/** The `value` prop changed. Python's echo of the text the editor sent changes nothing: the caret and the undo
 *  history stay. A text that really differs replaces the document in one transaction. */
function codeSetValue(el, value) {
  if (!el._cm || el._timer) return; // not started (it reads the prop) or typed since: this patch is older
  const text = codeNormalize(value);
  const at = el._echoes.indexOf(text);
  if (at >= 0) {
    el._echoes.splice(0, at + 1);
    return;
  }
  const { view } = el._cm;
  const old = view.state.doc.toString();
  if (old === text) return;
  const [from, to, insert] = codeSpan(old, text);
  el._echoes = [];
  view.dispatch({ changes: { from, to, insert }, annotations: codeRemoteNote.of(true) });
}

function codeMarks(el, items) {
  const { state } = el._cm.view;
  return (items || []).map((d) => {
    const from = codePosAt(state.doc, d.line, d.column);
    const end = d.end_line ? codePosAt(state.doc, d.end_line, d.end_column || 1) : state.doc.lineAt(from).to;
    return {
      from,
      to: Math.max(end, Math.min(from + 1, state.doc.length)),
      severity: d.severity,
      message: d.message,
      source: d.source,
    };
  });
}

function codeMark(el, items) {
  const { view } = el._cm;
  view.dispatch(window.ArdorCM.setDiagnostics(view.state, codeMarks(el, items)));
}

// ---------------------------------------------------------------- Python's messages: goto, select, focus

function codeGoto(el, line, column) {
  const { view } = el._cm;
  const pos = codePosAt(view.state.doc, line, column);
  view.dispatch({
    selection: { anchor: pos },
    effects: window.ArdorCM.EditorView.scrollIntoView(pos, { y: "center" }),
  });
  view.focus();
}

function codeSelect(el, d) {
  const { view } = el._cm;
  const anchor = codePosAt(view.state.doc, d.start_line, d.start_col);
  const head = codePosAt(view.state.doc, d.end_line, d.end_col);
  view.dispatch({
    selection: { anchor, head },
    effects: window.ArdorCM.EditorView.scrollIntoView(head, { y: "center" }),
  });
  view.focus();
}

function codeReceive(el, name, data) {
  if (name === "answer") return UI.codeHooks.answer(el, data);
  if (!el._cm) {
    el._early.push([name, data]); // the lib is still loading
    return undefined;
  }
  if (name === "goto") codeGoto(el, data.line, data.column);
  else if (name === "select") codeSelect(el, data);
  else if (name === "focus") el._cm.view.focus();
  return undefined;
}

// ---------------------------------------------------------------- keys

/** Vim keys, when the app asks for them. `:w` is the editor's own save. */
function codeVim(on) {
  if (!on) return [];
  const { Vim, vim } = window.ArdorCM;
  if (!codeVim.ready) {
    Vim.defineEx("write", "w", (cm) => codeSave(cm.cm6.dom.closest(".ui-code-editor")));
    codeVim.ready = true;
  }
  return vim({ status: true });
}

/** Vim is on and not inserting text. */
function codeVimNormal(view) {
  const vim = window.ArdorCM.getCM(view)?.state.vim;
  return !!vim && !vim.insertMode;
}

function codeKeys(el) {
  const { Prec, keymap, indentMore, indentLess, indentUnit } = window.ArdorCM;
  const tab = (view) => {
    if (codeVimNormal(view)) return false; // the browser moves the focus: the way out of the editor
    if (view.state.selection.ranges.some((r) => !r.empty)) return indentMore(view);
    view.dispatch({
      ...view.state.replaceSelection(view.state.facet(indentUnit)),
      scrollIntoView: true,
      userEvent: "input",
    });
    return true;
  };
  return Prec.high(
    keymap.of([
      { key: "Mod-s", run: () => codeSave(el), preventDefault: true },
      { key: "Tab", run: tab, shift: (view) => !codeVimNormal(view) && indentLess(view) },
    ]),
  );
}

function codeBasics() {
  const cm = window.ArdorCM;
  return [
    cm.history(),
    cm.drawSelection(),
    cm.highlightSpecialChars(),
    cm.indentOnInput(),
    cm.bracketMatching(),
    cm.closeBrackets(),
    cm.highlightActiveLine(),
    cm.highlightSelectionMatches(),
    cm.search({ top: true }),
    cm.lintGutter(),
    cm.keymap.of([
      ...cm.closeBracketsKeymap,
      ...cm.defaultKeymap,
      ...cm.searchKeymap,
      ...cm.historyKeymap,
      ...cm.completionKeymap,
      ...cm.lintKeymap,
    ]),
  ];
}

// ---------------------------------------------------------------- start and stop

function codeStart(el) {
  if (el._dead) return;
  const cm = window.ArdorCM;
  const p = el._node.p;
  codeRemoteNote ??= cm.Annotation.define();
  const parts = {
    lang: new cm.Compartment(),
    set: new cm.Compartment(),
    dark: new cm.Compartment(),
    vim: new cm.Compartment(),
  };
  const view = new cm.EditorView({
    parent: el,
    state: cm.EditorState.create({
      doc: codeNormalize(p.value),
      extensions: [
        parts.vim.of(codeVim(p.vim)), // first: it sees the keys before the other keymaps
        codeKeys(el),
        codeBasics(),
        UI.codeHooks.install(el),
        UI.codeTheme.look(),
        parts.dark.of(UI.codeTheme.dark()),
        parts.lang.of(codeLanguage(p.language)),
        parts.set.of(codeSettings(p)),
        cm.EditorView.updateListener.of((update) => codeChanged(el, update)),
        cm.EditorView.domEventHandlers({ blur: () => codeFlush(el) }),
      ],
    }),
  });
  el._cm = { view, ...parts };
  if (p.diagnostics) codeMark(el, p.diagnostics);
  for (const [name, data] of el._early.splice(0)) codeReceive(el, name, data);
}

const codeSetTheme = UI.setTheme;
UI.setTheme = (mode) => {
  codeSetTheme(mode);
  for (const el of codeEditors) el._cm?.view.dispatch({ effects: el._cm.dark.reconfigure(UI.codeTheme.dark()) });
};

UI.kind("code-editor", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-code-editor");
    Object.assign(el, {
      _timer: 0,
      _cursorTimer: 0,
      _echoes: [],
      _early: [],
      _chain: Promise.resolve(),
      _ask: new Map(),
    });
    el._askSeq = 0;
    el.style.height = node.p.height || "";
    // a key the editor handled (CodeMirror calls preventDefault) is not for the app's shortcuts or the palette
    el.addEventListener("keydown", (ev) => ev.defaultPrevented && ev.stopPropagation());
    codeEditors.add(el);
    UI.load("codemirror")
      .then(() => codeStart(el))
      .catch((err) => el.append(UI.h("p", "ui-code-editor-error", err.message)));
    return el;
  },
  receive: codeReceive,
  update(el, prop, value, node) {
    if (prop === "height") el.style.height = value || "";
    else if (prop === "debounce" || prop === "autocomplete")
      return true; // read when used
    else if (!el._cm)
      return true; // not started: `codeStart` reads the props
    else if (prop === "value") codeSetValue(el, value);
    else if (prop === "language") el._cm.view.dispatch({ effects: el._cm.lang.reconfigure(codeLanguage(value)) });
    else if (prop === "vim") el._cm.view.dispatch({ effects: el._cm.vim.reconfigure(codeVim(value)) });
    else if (prop === "diagnostics") codeMark(el, value);
    else if (CODE_SETTINGS.includes(prop))
      el._cm.view.dispatch({ effects: el._cm.set.reconfigure(codeSettings(node.p)) });
    else return false;
    return true;
  },
  removed(el) {
    el._dead = true;
    if (el._cm) codeFlush(el);
    clearTimeout(el._timer);
    clearTimeout(el._cursorTimer);
    for (const open of [...el._ask.values()]) open.done(null);
    el._cm?.view.destroy();
    el._cm = null;
    codeEditors.delete(el);
  },
});
