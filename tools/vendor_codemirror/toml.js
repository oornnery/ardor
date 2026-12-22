// TOML for the CodeEditor. The mode in @codemirror/legacy-modes takes `\` as an escape in 'literal' strings, so one
// Windows path colours the rest of the file as text; it also splits 1_000, 0xff and dates without a Z.
import { StreamLanguage } from "@codemirror/language";

const HEADER = /^\[(?:"(?:\\.|[^"\\])*"|'[^']*'|[^\]"'#])*\]{0,2}/;
const STRING = /^(?:"(?:\\.|[^"\\])*"?|'[^']*'?)/;
const KEY = /^[^\s=#"'[\]{},]+/;
const DATE = /^\d{4}-\d\d-\d\d(?:[t ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:z|[+-]\d\d:\d\d)?)?/i;
const TIME = /^\d\d:\d\d(?::\d\d(?:\.\d+)?)?/;
const NUMBER = /^(?:0x[\da-f_]+|0o[0-7_]+|0b[01_]+|[+-]?(?:inf\b|nan\b|\d[\d_]*(?:\.[\d_]+)?(?:e[+-]?[\d_]+)?))/i;

/** The rest of a line inside a multi-line string. */
function multiline(stream, state) {
  while (!stream.eol()) {
    if (stream.match(state.close)) {
      state.close = "";
      break;
    }
    if (state.close === '"""') stream.eat("\\");
    stream.next();
  }
  return "string";
}

function value(stream) {
  if (stream.match(DATE) || stream.match(TIME) || stream.match(NUMBER)) return "number";
  if (stream.match(/^(?:true|false)\b/)) return "bool";
  if (!stream.match(/^\w+/)) stream.next();
  return null;
}

function token(stream, state) {
  if (state.close) return multiline(stream, state);
  if (stream.sol() && !state.nest) state.key = true;
  if (stream.eatSpace()) return null;
  if (stream.eat("#")) {
    stream.skipToEnd();
    return "comment";
  }
  if (state.key && !state.nest && stream.match(HEADER)) return "tagName";
  if (!state.key && stream.match(/^(?:"""|''')/)) {
    state.close = stream.current();
    return multiline(stream, state);
  }
  if (stream.match(STRING)) return state.key ? "attributeName" : "string";
  if (state.key && stream.match(KEY)) return "attributeName";
  if (stream.eat("=")) {
    state.key = false;
    return null;
  }
  const open = stream.eat(/[[{]/);
  if (open) {
    state.nest += open;
    state.key = open === "{";
    return "bracket";
  }
  if (stream.eat(/[\]}]/)) {
    state.nest = state.nest.slice(0, -1);
    state.key = false;
    return "bracket";
  }
  if (stream.eat(",")) {
    state.key = state.nest.endsWith("{"); // the next key of an inline table
    return null;
  }
  return value(stream);
}

export const toml = StreamLanguage.define({
  name: "toml",
  // key: a key is expected; nest: the open [ and {; close: the end of the multi-line string we are in
  startState: () => ({ key: true, nest: "", close: "" }),
  token,
  languageData: { commentTokens: { line: "#" } },
});
