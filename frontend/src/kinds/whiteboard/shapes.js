// Whiteboard: geometry and drawing of the shapes in SVG, stateless. What whiteboard.js uses lives in UI.wb.

const WB_NS = "http://www.w3.org/2000/svg";
const WB_ARROW = 14; // length of the arrow tip
const WB_HANDLE = 9; // px side of a handle
const WB_CHAR_W = 8.5; // average width of a letter, for the size of a loose text
const WB_LINE_H = 21; // height of a line of text
const WB_NAMES = UI.tmap({
  rect: "whiteboard.shape.rect",
  ellipse: "whiteboard.shape.ellipse",
  diamond: "whiteboard.shape.diamond",
  line: "whiteboard.shape.line",
  arrow: "whiteboard.shape.arrow",
  pen: "whiteboard.shape.pen",
  text: "whiteboard.shape.text",
  note: "whiteboard.shape.note",
  frame: "whiteboard.shape.frame",
  image: "whiteboard.shape.image",
  markdown: "whiteboard.shape.markdown",
  file: "whiteboard.shape.file",
  embed: "whiteboard.shape.embed",
});
const WB_LABELED = new Set(["rect", "ellipse", "diamond", "text", "note"]); // the text is drawn inside the shape
const WB_HANDLES = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];
const WB_ROUND = (n) => Math.round(n * 100) / 100;

function wbEl(tag, attrs = {}) {
  const e = document.createElementNS(WB_NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  return e;
}

/** The box of a shape (lines may have negative w and h). */
function wbBox(s) {
  return { x: Math.min(s.x, s.x + s.w), y: Math.min(s.y, s.y + s.h), w: Math.abs(s.w), h: Math.abs(s.h) };
}

function wbUnion(list) {
  const boxes = list.map(wbBox);
  const x = Math.min(...boxes.map((b) => b.x));
  const y = Math.min(...boxes.map((b) => b.y));
  const x2 = Math.max(...boxes.map((b) => b.x + b.w));
  const y2 = Math.max(...boxes.map((b) => b.y + b.h));
  return { x, y, w: x2 - x, h: y2 - y };
}

function wbIntersects(a, b) {
  return a.x <= b.x + b.w && b.x <= a.x + a.w && a.y <= b.y + b.h && b.y <= a.y + a.h;
}

/** Moves the shape from one box to another (move and resize); freehand scales its points along. */
function wbScale(s, from, to) {
  const sx = from.w ? to.w / from.w : 1;
  const sy = from.h ? to.h / from.h : 1;
  return {
    ...s,
    x: to.x + (s.x - from.x) * sx,
    y: to.y + (s.y - from.y) * sy,
    w: s.w * sx,
    h: s.h * sy,
    points: s.points.map(([px, py]) => [px * sx, py * sy]),
  };
}

/** Estimated size of a loose text (without measuring in the DOM). */
function wbTextSize(text) {
  const lines = text.split("\n");
  return { w: Math.max(40, Math.max(...lines.map((l) => l.length)) * WB_CHAR_W + 4), h: lines.length * WB_LINE_H };
}

function wbArrowHead(s) {
  const x2 = s.x + s.w;
  const y2 = s.y + s.h;
  const a = Math.atan2(s.h, s.w);
  const side = (d) => `${x2 - WB_ARROW * Math.cos(a + d)} ${y2 - WB_ARROW * Math.sin(a + d)}`;
  return `M${side(0.45)} L${x2} ${y2} L${side(-0.45)}`;
}

function wbBody(s) {
  const { x, y, w, h } = s;
  switch (s.type) {
    case "ellipse":
      return [wbEl("ellipse", { cx: x + w / 2, cy: y + h / 2, rx: w / 2, ry: h / 2 })];
    case "diamond":
      return [
        wbEl("polygon", { points: `${x + w / 2},${y} ${x + w},${y + h / 2} ${x + w / 2},${y + h} ${x},${y + h / 2}` }),
      ];
    case "line":
    case "arrow": {
      const body = [wbEl("line", { x1: x, y1: y, x2: x + w, y2: y + h })];
      if (s.type === "arrow") body.push(wbEl("path", { d: wbArrowHead(s), fill: "none" }));
      return body;
    }
    case "pen":
      return [
        wbEl("path", {
          d: s.points.map(([px, py], i) => `${i ? "L" : "M"}${x + px} ${y + py}`).join(" "),
          fill: "none",
        }),
      ];
    case "text":
      return [];
    default:
      return [wbEl("rect", { x, y, width: w, height: h, rx: s.type === "note" ? 2 : 6 })];
  }
}

function wbLabel(s) {
  const fo = wbEl("foreignObject", { x: s.x, y: s.y, width: Math.max(s.w, 1), height: Math.max(s.h, 1) });
  const div = document.createElement("div");
  div.className = "ui-wb-label";
  div.textContent = s.text; // always text, never HTML
  fo.append(div);
  return fo;
}

/** The `<g>` of a shape. `o`: selected, editing (the text goes away while the editor is open), snap, html, icons, keys. */
function wbDraw(s, o = {}) {
  const flags = [s.fill && "ui-wb-filled", s.locked && "ui-wb-locked", o.snap && "ui-wb-snap"];
  const g = wbEl("g", {
    class: ["ui-wb-shape", `ui-wb-${s.type}`, `ui-wb-c-${s.color}`, ...flags].filter(Boolean).join(" "),
  });
  g.dataset.sid = s.id;
  g.setAttribute("tabindex", s.locked ? "-1" : "0");
  g.setAttribute("role", "button");
  g.setAttribute("aria-pressed", o.selected ? "true" : "false");
  g.setAttribute("aria-label", s.text ? `${WB_NAMES[s.type]}: ${s.text.slice(0, 60)}` : WB_NAMES[s.type]);
  const body = wbBody(s);
  if (s.type === "line" || s.type === "arrow" || s.type === "pen") {
    const hit = body[0].cloneNode();
    hit.setAttribute("class", "ui-wb-hit");
    g.append(hit);
  } else if (s.type === "text") {
    g.append(wbEl("rect", { x: s.x, y: s.y, width: s.w, height: s.h, class: "ui-wb-hit" }));
  }
  g.append(...body, ...UI.wb.card(s, o));
  if (s.text && !o.editing && WB_LABELED.has(s.type)) g.append(wbLabel(s));
  return g;
}

/** Selection frame and the 8 handles, in screen px (`b` is the box on screen). `ends`: the two ends of a line instead. */
function wbOverlay(b, handles, ends = null) {
  const g = wbEl("g");
  g.append(wbEl("rect", { class: "ui-wb-selbox", x: b.x, y: b.y, width: b.w, height: b.h }));
  if (ends) {
    for (const [end, p] of Object.entries(ends)) {
      const h = wbEl("circle", { class: "ui-wb-handle ui-wb-end", cx: p.x, cy: p.y, r: WB_HANDLE / 2 + 1 });
      h.dataset.end = end;
      g.append(h);
    }
    return g;
  }
  if (!handles) return g;
  const at = { w: b.x, n: b.y, e: b.x + b.w, s: b.y + b.h, cx: b.x + b.w / 2, cy: b.y + b.h / 2 };
  for (const name of WB_HANDLES) {
    const x = name.includes("w") ? at.w : name.includes("e") ? at.e : at.cx;
    const y = name.includes("n") ? at.n : name.includes("s") ? at.s : at.cy;
    const h = wbEl("rect", {
      class: `ui-wb-handle ui-wb-h-${name}`,
      x: x - WB_HANDLE / 2,
      y: y - WB_HANDLE / 2,
      width: WB_HANDLE,
      height: WB_HANDLE,
      rx: 2,
    });
    h.dataset.handle = name;
    g.append(h);
  }
  return g;
}

UI.wb = Object.assign(UI.wb ?? {}, {
  el: wbEl,
  names: WB_NAMES,
  box: wbBox,
  union: wbUnion,
  intersects: wbIntersects,
  scale: wbScale,
  textSize: wbTextSize,
  draw: wbDraw,
  overlay: wbOverlay,
  round: WB_ROUND,
});
