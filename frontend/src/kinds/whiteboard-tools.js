// Whiteboard: gestos do ponteiro (pan, selecionar, mover, redimensionar, desenhar, apagar). Chamados por whiteboard.js.

const WB_DRAG = 3; // px antes de o clique virar arrasto
const WB_PEN_DIST = 3; // px de tela mínimos entre dois pontos do traço livre
const WB_MIN_SIZE = 8; // menor lado ao redimensionar, em unidades do quadro
const WB_SIZES = { rect: [120, 80], ellipse: [120, 80], diamond: [120, 90], note: [170, 130] }; // clique sem arrastar
const WB_FILLABLE = new Set(["rect", "ellipse", "diamond"]);
const WB_MAX_SHAPES = 2000; // o mesmo limite do Python
const WB_MAX_POINTS = 2000;
const WB_MAX_TOTAL_POINTS = 200_000; // pontos de todos os traços do quadro, o mesmo limite do Python
const WB_MAX_COORD = 1_000_000;

const wbId = () => `s${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

/** O ponto do ponteiro em coordenadas do quadro (limitado ao que o Python aceita). */
function wbPoint(el, ev) {
  const r = el._svg.getBoundingClientRect();
  const v = el._view;
  const c = (n) => Math.max(-WB_MAX_COORD, Math.min(WB_MAX_COORD, n));
  return { x: c((ev.clientX - r.left - v.x) / v.z), y: c((ev.clientY - r.top - v.y) / v.z) };
}

const wbUsed = (list) => list.reduce((n, s) => n + s.points.length, 0);

const wbPointsWarn = () =>
  UI.toast({
    text: "Limite de pontos do quadro atingido",
    description: "Apague traços para desenhar mais.",
    tone: "warning",
  });

/** Cabem `extra` pontos a mais no quadro? Se não, avisa pela região de avisos (aria-live) e devolve `true`. */
function wbPointsFull(list, extra) {
  const full = wbUsed(list) + extra.length > WB_MAX_TOTAL_POINTS;
  if (full) wbPointsWarn();
  return full;
}

const wbFar = (a, b) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) >= WB_DRAG;

/** Segue o ponteiro (capturado no quadro) até soltar; `up(evento, cancelado)` fecha o gesto. */
function wbGesture(el, ev, move, up) {
  const svg = el._svg;
  try {
    svg.setPointerCapture(ev.pointerId);
  } catch {
    // ponteiro sintético: sem captura, os eventos seguem chegando ao quadro
  }
  el._busy = true;
  const end = (e) => {
    svg.removeEventListener("pointermove", move);
    svg.removeEventListener("pointerup", end);
    svg.removeEventListener("pointercancel", end);
    el._busy = false;
    up(e, e.type === "pointercancel");
    wbSync(el); // já manda ao soltar, sem esperar a pausa, e adota o que o Python gravou durante o gesto
  };
  svg.addEventListener("pointermove", move);
  svg.addEventListener("pointerup", end);
  svg.addEventListener("pointercancel", end);
}

function wbPan(el, ev) {
  const v0 = { ...el._view };
  el._svg.classList.add("panning");
  wbGesture(
    el,
    ev,
    (e) => {
      el._view.x = v0.x + e.clientX - ev.clientX;
      el._view.y = v0.y + e.clientY - ev.clientY;
      wbView(el);
    },
    () => el._svg.classList.remove("panning"),
  );
}

function wbMove(el, ev) {
  const before = el._shapes;
  const p0 = wbPoint(el, ev);
  let moved = false;
  wbGesture(
    el,
    ev,
    (e) => {
      moved ||= wbFar(e, ev);
      if (!moved) return;
      const p = wbPoint(el, e);
      const [dx, dy] = [p.x - p0.x, p.y - p0.y];
      el._shapes = before.map((s) => (el._sel.has(s.id) ? { ...s, x: s.x + dx, y: s.y + dy } : s));
      wbRender(el);
    },
    () => moved && wbRecord(el, before),
  );
}

/** A caixa nova ao arrastar a alça `handle` até `p`; `keep` (Shift) mantém a proporção nos cantos. */
function wbResized(bb, handle, p, keep) {
  let [l, t, r, b] = [bb.x, bb.y, bb.x + bb.w, bb.y + bb.h];
  if (bb.w && handle.includes("w")) l = Math.min(p.x, r - WB_MIN_SIZE);
  if (bb.w && handle.includes("e")) r = Math.max(p.x, l + WB_MIN_SIZE);
  if (bb.h && handle.includes("n")) t = Math.min(p.y, b - WB_MIN_SIZE);
  if (bb.h && handle.includes("s")) b = Math.max(p.y, t + WB_MIN_SIZE);
  if (keep && handle.length === 2 && bb.w && bb.h) {
    const k = Math.max((r - l) / bb.w, (b - t) / bb.h);
    if (handle.includes("w")) l = bb.x + bb.w - bb.w * k;
    else r = bb.x + bb.w * k;
    if (handle.includes("n")) t = bb.y + bb.h - bb.h * k;
    else b = bb.y + bb.h * k;
  }
  return { x: l, y: t, w: r - l, h: b - t };
}

function wbResize(el, ev, handle) {
  const before = el._shapes;
  const bb = UI.wb.union(before.filter((s) => el._sel.has(s.id)));
  wbGesture(
    el,
    ev,
    (e) => {
      const to = wbResized(bb, handle, wbPoint(el, e), e.shiftKey);
      el._shapes = before.map((s) => (el._sel.has(s.id) ? UI.wb.scale(s, bb, to) : s));
      wbRender(el);
    },
    () => wbRecord(el, before),
  );
}

function wbMarquee(el, ev) {
  const base = ev.shiftKey ? new Set(el._sel) : new Set();
  const r = el._svg.getBoundingClientRect();
  const a = wbPoint(el, ev);
  let moved = false;
  if (!ev.shiftKey) wbSelect(el, base);
  wbGesture(
    el,
    ev,
    (e) => {
      moved ||= wbFar(e, ev);
      if (!moved) return;
      const [x, y] = [Math.min(ev.clientX, e.clientX) - r.left, Math.min(ev.clientY, e.clientY) - r.top];
      el._marquee = { x, y, w: Math.abs(e.clientX - ev.clientX), h: Math.abs(e.clientY - ev.clientY) };
      const b = wbPoint(el, e);
      const box = { x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(a.x - b.x), h: Math.abs(a.y - b.y) };
      const hits = el._shapes.filter((s) => UI.wb.intersects(box, UI.wb.box(s))).map((s) => s.id);
      wbSelect(el, new Set([...base, ...hits]));
    },
    () => {
      el._marquee = null;
      wbView(el);
    },
  );
}

function wbDownSelect(el, ev) {
  const handle = ev.target.closest("[data-handle]");
  if (handle) return wbResize(el, ev, handle.dataset.handle);
  const sid = ev.target.closest("[data-sid]")?.dataset.sid;
  if (!sid) return wbMarquee(el, ev);
  const next = new Set(el._sel);
  if (ev.shiftKey && next.delete(sid)) return wbSelect(el, next);
  wbSelect(el, ev.shiftKey ? next.add(sid) : el._sel.has(sid) ? next : new Set([sid]));
  wbMove(el, ev);
}

const wbNew = (el, type, p) => ({
  id: wbId(),
  type,
  x: p.x,
  y: p.y,
  w: 0,
  h: 0,
  points: [],
  text: "",
  color: el._color,
  fill: el._fill && WB_FILLABLE.has(type),
});

function wbFinish(el, id, before) {
  wbSelect(el, new Set([id]));
  wbSetTool(el, "select");
  wbRecord(el, before);
  wbRender(el);
}

function wbDownDraw(el, ev) {
  if (el._shapes.length >= WB_MAX_SHAPES) return;
  const before = el._shapes;
  const p0 = wbPoint(el, ev);
  const type = el._tool;
  const linear = type === "line" || type === "arrow";
  const s = wbNew(el, type, p0);
  let moved = false;
  el._shapes = [...before, s];
  wbRender(el);
  wbGesture(
    el,
    ev,
    (e) => {
      const p = wbPoint(el, e);
      moved ||= wbFar(e, ev);
      const [dx, dy] = [p.x - p0.x, p.y - p0.y];
      const next = linear
        ? { ...s, w: dx, h: dy }
        : { ...s, x: Math.min(p0.x, p.x), y: Math.min(p0.y, p.y), w: Math.abs(dx), h: Math.abs(dy) };
      el._shapes = [...before, next];
      wbRender(el);
    },
    (_e, cancelled) => {
      if (cancelled || (linear && !moved)) {
        el._shapes = before;
        wbRender(el);
        return;
      }
      if (!moved) {
        const [w, h] = WB_SIZES[type];
        el._shapes = [...before, { ...s, w, h }];
      }
      wbFinish(el, s.id, before);
    },
  );
}

function wbDownPen(el, ev) {
  if (el._shapes.length >= WB_MAX_SHAPES || wbPointsFull(el._shapes, [0, 0])) return;
  const before = el._shapes;
  const used = wbUsed(before);
  let warned = false;
  const path = [wbPoint(el, ev)];
  const s = wbNew(el, "pen", path[0]);
  const draw = () => {
    const [xs, ys] = [path.map((p) => p.x), path.map((p) => p.y)];
    const [x, y] = [Math.min(...xs), Math.min(...ys)];
    const points = path.map((p) => [p.x - x, p.y - y]);
    el._shapes = [...before, { ...s, x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y, points }];
    wbRender(el);
  };
  draw();
  wbGesture(
    el,
    ev,
    (e) => {
      const [p, last] = [wbPoint(el, e), path.at(-1)];
      if (path.length >= WB_MAX_POINTS || Math.hypot(p.x - last.x, p.y - last.y) * el._view.z < WB_PEN_DIST) return;
      if (used + path.length >= WB_MAX_TOTAL_POINTS) {
        if (!warned) wbPointsWarn(); // o traço para de crescer
        warned = true;
        return;
      }
      path.push(p);
      draw();
    },
    (_e, cancelled) => {
      if (cancelled) el._shapes = before;
      else if (path.length === 1) path.push({ x: path[0].x + 0.1, y: path[0].y });
      if (!cancelled) draw();
      wbSelect(el, new Set());
      wbRecord(el, before);
    },
  );
}

/** Texto e nota: o clique põe a forma e abre o editor. */
function wbDownPlace(el, ev) {
  if (el._shapes.length >= WB_MAX_SHAPES) return;
  const before = el._shapes;
  wbGesture(
    el,
    ev,
    () => {},
    (e, cancelled) => {
      if (cancelled) return;
      const p = wbPoint(el, e);
      const note = el._tool === "note";
      const [w, h] = note ? WB_SIZES.note : [40, 21];
      const s = { ...wbNew(el, el._tool, note ? { x: p.x - w / 2, y: p.y - h / 2 } : p), w, h };
      el._shapes = [...before, s];
      wbSelect(el, new Set([s.id]));
      wbSetTool(el, "select");
      wbEditStart(el, s.id, before);
    },
  );
}

function wbDownErase(el, ev) {
  const before = el._shapes;
  const hit = (e) => {
    const id = document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-sid]")?.dataset.sid;
    if (!id || !el._shapes.some((s) => s.id === id)) return;
    el._shapes = el._shapes.filter((s) => s.id !== id);
    wbRender(el);
  };
  hit(ev);
  wbGesture(el, ev, hit, () => wbRecord(el, before));
}

const WB_DOWN = {
  select: wbDownSelect,
  rect: wbDownDraw,
  ellipse: wbDownDraw,
  diamond: wbDownDraw,
  line: wbDownDraw,
  arrow: wbDownDraw,
  pen: wbDownPen,
  text: wbDownPlace,
  note: wbDownPlace,
  eraser: wbDownErase,
};

function wbDown(el, ev) {
  el._svg.focus({ preventScroll: true });
  if (ev.button === 1 || el._space || el._tool === "hand" || el._p.readonly) {
    if (ev.button <= 1) {
      ev.preventDefault();
      wbPan(el, ev);
    }
    return;
  }
  if (ev.button !== 0) return;
  ev.preventDefault();
  WB_DOWN[el._tool](el, ev);
}

Object.assign(UI.wb, { down: wbDown, id: wbId, maxShapes: WB_MAX_SHAPES, maxCoord: WB_MAX_COORD });
