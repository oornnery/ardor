// BlockEditor, the equation block: TeX kept as text (`text`, edited in a plain box) and drawn as MathML by a small
// reader of the common subset: letters, numbers, `^` and `_`, `{}`, `\frac`, `\sqrt`, `\text`, Greek letters and the usual
// operators. Anything else (an unknown command, an unclosed `{`) shows the source instead, in the same box. The
// MathML is made of DOM nodes with text only; no HTML and no library.

const BLOCKS_MATH_NS = "http://www.w3.org/1998/Math/MathML";
const BLOCKS_TEX_TOKEN = /\\[a-zA-Z]+|\\.|\d+(?:\.\d+)?|[a-zA-Z]|[^\s]/g;
const BLOCKS_TEX_MAX_TOKENS = 2000;
const BLOCKS_TEX_MAX_DEPTH = 20;
const BLOCKS_TEX_SYMBOLS = {
  alpha: "α",
  beta: "β",
  gamma: "γ",
  delta: "δ",
  epsilon: "ε",
  theta: "θ",
  lambda: "λ",
  mu: "μ",
  pi: "π",
  rho: "ρ",
  sigma: "σ",
  tau: "τ",
  phi: "φ",
  omega: "ω",
  Gamma: "Γ",
  Delta: "Δ",
  Theta: "Θ",
  Lambda: "Λ",
  Pi: "Π",
  Sigma: "Σ",
  Phi: "Φ",
  Omega: "Ω",
  infty: "∞",
  partial: "∂",
  nabla: "∇",
  ldots: "…",
  cdots: "⋯",
  pm: "±",
  times: "×",
  cdot: "·",
  div: "÷",
  leq: "≤",
  geq: "≥",
  neq: "≠",
  approx: "≈",
  equiv: "≡",
  sim: "∼",
  to: "→",
  rightarrow: "→",
  leftarrow: "←",
  Rightarrow: "⇒",
  in: "∈",
  subset: "⊂",
  forall: "∀",
  exists: "∃",
  sum: "∑",
  prod: "∏",
  int: "∫",
  lim: "lim",
  sin: "sin",
  cos: "cos",
  tan: "tan",
  log: "log",
  ln: "ln",
};
const BLOCKS_TEX_WORDS = ["lim", "sin", "cos", "tan", "log", "ln"]; // upright names

const blocksMathNode = (tag, text = "") => {
  const node = document.createElementNS(BLOCKS_MATH_NS, tag);
  if (text) node.textContent = text;
  return node;
};

/** A reader over the tokens of a TeX line; `parse()` returns a MathML node or throws when it cannot read the line. */
function blocksTexParser(src) {
  const tokens = src.match(BLOCKS_TEX_TOKEN) || [];
  if (tokens.length > BLOCKS_TEX_MAX_TOKENS) throw new Error("too long");
  let at = 0;
  const take = () => tokens[at++];
  const row = (list) => {
    if (list.length === 1) return list[0];
    const node = blocksMathNode("mrow");
    node.append(...list);
    return node;
  };
  const atom = (depth) => {
    if (depth > BLOCKS_TEX_MAX_DEPTH) throw new Error("too deep");
    const tok = take();
    if (tok === undefined || tok === "}" || tok === "^" || tok === "_") throw new Error("unexpected");
    if (tok === "{") return group(depth + 1);
    if (/^\d/.test(tok)) return blocksMathNode("mn", tok);
    if (/^[a-zA-Z]$/.test(tok)) return blocksMathNode("mi", tok);
    if (tok[0] !== "\\") return blocksMathNode("mo", tok);
    return command(tok.slice(1), depth);
  };
  const command = (name, depth) => {
    if (name === "frac") {
      const node = blocksMathNode("mfrac");
      node.append(atom(depth + 1), atom(depth + 1));
      return node;
    }
    if (name === "sqrt") {
      // the radical is a sign and a line over the content: the font of a window may have no `msqrt` glyph
      const under = blocksMathNode("mrow");
      under.classList.add("ui-block-radicand");
      under.append(atom(depth + 1));
      const node = blocksMathNode("mrow");
      node.append(blocksMathNode("mo", "√"), under);
      return node;
    }
    if (name === "text") return blocksMathNode("mtext", raw());
    if (name === "left" || name === "right") return blocksMathNode("mo", take() === "." ? "" : tokens[at - 1]);
    const sym = BLOCKS_TEX_SYMBOLS[name];
    if (sym === undefined) {
      if (name.length === 1) return blocksMathNode("mo", name); // `\{`, `\,` ...
      throw new Error(`unknown command ${name}`);
    }
    return blocksMathNode(BLOCKS_TEX_WORDS.includes(name) || /^[α-ωΑ-Ω∂∇∞]$/.test(sym) ? "mi" : "mo", sym);
  };
  const raw = () => {
    if (take() !== "{") throw new Error("text needs braces");
    const words = [];
    while (tokens[at] !== undefined && tokens[at] !== "}") words.push(take());
    if (take() !== "}") throw new Error("unclosed brace");
    return words.join(" ");
  };
  const scripted = (depth) => {
    const base = atom(depth);
    let sub = null;
    let sup = null;
    while (tokens[at] === "^" || tokens[at] === "_") {
      const mark = take();
      const arg = atom(depth + 1);
      if (mark === "^") sup = arg;
      else sub = arg;
    }
    if (!sub && !sup) return base;
    const node = blocksMathNode(sub && sup ? "msubsup" : sup ? "msup" : "msub");
    node.append(base, ...[sub, sup].filter(Boolean));
    return node;
  };
  const group = (depth) => {
    const list = [];
    while (tokens[at] !== "}") {
      if (tokens[at] === undefined) throw new Error("unclosed brace");
      list.push(scripted(depth));
    }
    take();
    return list.length ? row(list) : blocksMathNode("mrow");
  };
  return {
    parse() {
      const list = [];
      while (at < tokens.length) list.push(scripted(0));
      return list.length ? row(list) : blocksMathNode("mrow");
    },
  };
}

/** The `<math>` element for a TeX line, or `null` when the line is not in the subset (or is empty). */
function blocksTexToMathml(src) {
  if (!src.trim()) return null;
  try {
    const math = blocksMathNode("math");
    math.setAttribute("display", "block");
    math.append(blocksTexParser(src).parse());
    return math;
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------- the block

function blocksEquationBuild(el, root, b, body) {
  const box = UI.h("div", "ui-block-eq");
  const out = UI.h("div", "ui-block-eq-out");
  out.setAttribute("role", "math");
  const t = blocksTextEl(el, b);
  t.classList.add("ui-block-eq-src");
  t.dataset.ph = String.raw`TeX, for example \frac{a}{b}`;
  Object.assign(root, { _text: t, _focus: t, _eqOut: out });
  box.append(out, t);
  body.append(box);
  blocksEquationDraw(root, b);
}

/** The drawing of the TeX: MathML when it reads, the source in a box when it does not. */
function blocksEquationDraw(root, b) {
  const out = root._eqOut;
  const math = blocksTexToMathml(b.text);
  out.classList.toggle("plain", !math && !!b.text);
  out.classList.toggle("empty", !b.text);
  out.setAttribute(
    "aria-label",
    b.text ? UI.t("blocks.equation_label", { text: b.text }) : UI.t("blocks.type.equation"),
  );
  if (math) out.replaceChildren(math);
  else out.textContent = b.text;
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksMath = { blocksEquationBuild, blocksEquationDraw };
