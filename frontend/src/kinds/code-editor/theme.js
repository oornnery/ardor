// CodeEditor look: the app's theme tokens as CodeMirror styles. Colors are CSS variables, so a theme change repaints
// the editor by itself; the compartment only tells CodeMirror whether the theme is dark (its own defaults need it).
// The syntax colors are the ones the `Code` component uses (`.tk-*` in content.css).

const codeMix = (token, other = "var(--foreground)") => `color-mix(in oklab, var(${token}) 80%, ${other})`;
const CODE_INFO_RED = "color-mix(in oklab, var(--info) 55%, var(--destructive))";
const CODE_COLOR = {
  string: codeMix("--success"),
  number: codeMix("--warning"),
  keyword: `color-mix(in oklab, ${CODE_INFO_RED} 80%, var(--foreground))`,
  function: codeMix("--info"),
  attribute: `color-mix(in oklab, color-mix(in oklab, var(--success) 50%, var(--info)) 80%, var(--foreground))`,
  tag: codeMix("--destructive"),
  muted: "var(--muted-foreground)",
};

function codeHighlight() {
  const { HighlightStyle, tags: t } = window.ArdorCM;
  const { string, number, keyword, function: fn, attribute, tag, muted } = CODE_COLOR;
  return HighlightStyle.define([
    { tag: [t.comment, t.lineComment, t.blockComment, t.docComment], color: muted, fontStyle: "italic" },
    { tag: [t.string, t.special(t.string), t.regexp, t.character, t.docString], color: string },
    { tag: [t.number, t.integer, t.float, t.bool, t.null, t.atom], color: number },
    {
      tag: [t.keyword, t.controlKeyword, t.operatorKeyword, t.definitionKeyword, t.moduleKeyword, t.modifier, t.self],
      color: keyword,
      fontWeight: "600",
    },
    {
      tag: [t.function(t.variableName), t.function(t.propertyName), t.definition(t.function(t.variableName))],
      color: fn,
    },
    { tag: [t.annotation, t.macroName], color: fn, fontStyle: "italic" },
    { tag: [t.standard(t.variableName), t.standard(t.name), t.tagName], color: tag },
    { tag: [t.attributeName, t.attributeValue], color: attribute },
    { tag: [t.typeName, t.className, t.namespace], color: fn },
    { tag: [t.punctuation, t.bracket, t.separator, t.angleBracket, t.derefOperator], color: muted },
    { tag: [t.heading, t.strong], fontWeight: "700" },
    { tag: t.emphasis, fontStyle: "italic" },
    { tag: [t.link, t.url], color: fn, textDecoration: "underline" },
    { tag: t.inserted, color: string },
    { tag: t.deleted, color: tag },
    { tag: t.meta, color: muted },
    { tag: t.invalid, color: "var(--destructive)" },
  ]);
}

const CODE_FIELD = {
  backgroundColor: "var(--background)",
  color: "var(--foreground)",
  border: "1px solid var(--input)",
  borderRadius: "calc(var(--radius) - 2px)",
};

function codeChrome() {
  return {
    "&": { color: "var(--foreground)", backgroundColor: "var(--background)", height: "100%", fontSize: "0.8125rem" },
    "&.cm-focused": { outline: "none" },
    ".cm-scroller": { fontFamily: "var(--font-mono, ui-monospace, monospace)", lineHeight: "1.55" },
    ".cm-content": { caretColor: "var(--foreground)", padding: "0.5rem 0" },
    ".cm-cursor, .cm-dropCursor": { borderLeftColor: "var(--foreground)" },
    "&.cm-focused .cm-fat-cursor": { background: "var(--foreground)", color: "var(--background) !important" },
    "&:not(.cm-focused) .cm-fat-cursor": {
      background: "none !important",
      outline: "1px solid var(--muted-foreground) !important",
    },
    ".cm-line": { padding: "0 0.75rem" },
    "&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground": {
      background: "color-mix(in oklab, var(--ring) 35%, transparent)",
    },
    ".cm-gutters": {
      backgroundColor: "var(--background)",
      color: "var(--muted-foreground)",
      border: "none",
      borderRight: "1px solid var(--border)",
    },
    ".cm-activeLine": { backgroundColor: "color-mix(in oklab, var(--accent) 45%, transparent)" },
    ".cm-activeLineGutter": {
      backgroundColor: "color-mix(in oklab, var(--accent) 45%, transparent)",
      color: "var(--foreground)",
    },
    ".cm-placeholder": { color: "var(--muted-foreground)" },
    "&.cm-focused .cm-matchingBracket": { backgroundColor: "var(--accent)", outline: "1px solid var(--ring)" },
    ".cm-selectionMatch": { backgroundColor: "color-mix(in oklab, var(--ring) 20%, transparent)" },
  };
}

function codePopups() {
  const box = {
    backgroundColor: "var(--popover)",
    color: "var(--popover-foreground)",
    border: "1px solid var(--border)",
    borderRadius: "var(--radius)",
    boxShadow: "0 4px 12px color-mix(in oklab, var(--foreground) 12%, transparent)",
  };
  return {
    ".cm-tooltip": box,
    ".cm-tooltip.cm-tooltip-autocomplete > ul": { fontFamily: "var(--font-mono, ui-monospace, monospace)" },
    ".cm-tooltip-autocomplete ul li[aria-selected]": {
      backgroundColor: "var(--accent)",
      color: "var(--accent-foreground)",
    },
    ".cm-completionDetail": { color: "var(--muted-foreground)", marginLeft: "1em" },
    ".cm-tooltip-lint": { padding: "0.25rem 0" },
    ".cm-diagnostic": { padding: "0.25rem 0.75rem", fontSize: "0.8125rem", borderLeft: "none" },
    ".cm-diagnostic-error": { color: "var(--destructive)" },
    ".cm-diagnostic-warning": { color: "var(--warning)" },
    ".cm-diagnostic-info, .cm-diagnostic-hint": { color: "var(--info)" },
    ".cm-lintRange-error": codeSquiggle("--destructive"),
    ".cm-lintRange-warning": codeSquiggle("--warning"),
    ".cm-lintRange-info, .cm-lintRange-hint": codeSquiggle("--info"),
    ".cm-panels": { ...box, borderRadius: 0, borderLeft: "none", borderRight: "none" },
    ".cm-panels.cm-panels-top": { borderTop: "none" },
    ".cm-panels.cm-panels-bottom": { borderBottom: "none" },
    ".cm-vim-panel": {
      padding: "0.125rem 0.75rem",
      fontFamily: "var(--font-mono, ui-monospace, monospace)",
      fontSize: "0.75rem",
      color: "var(--muted-foreground)",
    },
    ".cm-vim-panel input": { color: "var(--foreground)", fontFamily: "inherit" },
    ".cm-panel.cm-search": { padding: "0.5rem 2rem 0.5rem 0.75rem", fontSize: "0.8125rem" },
    ".cm-panel.cm-search input.cm-textfield": {
      ...CODE_FIELD,
      padding: "0.25rem 0.5rem",
      margin: "0 0.25rem 0.25rem 0",
    },
    ".cm-panel.cm-search input.cm-textfield:focus-visible": { outline: "2px solid var(--ring)", outlineOffset: "-1px" },
    ".cm-panel.cm-search button.cm-button": {
      ...CODE_FIELD,
      backgroundImage: "none",
      padding: "0.25rem 0.5rem",
      margin: "0 0.25rem 0.25rem 0",
      cursor: "pointer",
    },
    ".cm-panel.cm-search button.cm-button:hover": {
      backgroundColor: "var(--accent)",
      color: "var(--accent-foreground)",
    },
    ".cm-panel.cm-search button[name=close]": { color: "var(--muted-foreground)", border: "none" },
    ".cm-panel.cm-search label": { color: "var(--muted-foreground)", marginRight: "0.5rem" },
  };
}

/** A wavy underline in a theme color (CodeMirror's own one is a fixed-color image). */
function codeSquiggle(token) {
  return {
    backgroundImage: "none",
    textDecoration: `underline wavy var(${token})`,
    textUnderlineOffset: "3px",
    paddingBottom: 0,
  };
}

const codeIsDark = () => document.documentElement.classList.contains("dark");

/** The static look (one per page) and a function for the compartment that follows light and dark. */
function codeLook() {
  const { EditorView, syntaxHighlighting } = window.ArdorCM;
  return [EditorView.theme({ ...codeChrome(), ...codePopups() }), syntaxHighlighting(codeHighlight())];
}

const codeDarkness = () => window.ArdorCM.EditorView.darkTheme.of(codeIsDark());

UI.codeTheme = { look: codeLook, dark: codeDarkness };
