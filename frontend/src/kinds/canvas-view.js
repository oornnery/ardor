// Tela com pan e zoom, em comum entre FlowEditor e Graph: a vista é { x, y, k } (translação em px e escala).
// Funções puras e o rastreio do ponteiro; cada componente decide o que desenhar.

const VIEW_MIN_K = 0.2;
const VIEW_MAX_K = 2.5;
const VIEW_WHEEL_STEP = 1.0015; // fator por unidade de deltaY da roda
const VIEW_FIT_PAD = 64; // px de folga ao ajustar à tela

UI.viewport = {
  make: () => ({ x: 0, y: 0, k: 1 }),

  clamp: (k) => Math.max(VIEW_MIN_K, Math.min(VIEW_MAX_K, k)),

  /** Muda a escala mantendo parado o ponto (px, py) da tela (coordenadas locais à caixa). */
  zoomAt(v, px, py, factor) {
    const k = UI.viewport.clamp(v.k * factor);
    const f = k / v.k;
    v.x = px - (px - v.x) * f;
    v.y = py - (py - v.y) * f;
    v.k = k;
  },

  /** Roda: com Ctrl (ou `always`) dá zoom no cursor; sem, anda com a vista. Devolve true se mexeu. */
  wheel(ev, v, rect, always = false) {
    if (!ev.deltaY && !ev.deltaX) return false;
    if (ev.ctrlKey || always) {
      UI.viewport.zoomAt(v, ev.clientX - rect.left, ev.clientY - rect.top, VIEW_WHEEL_STEP ** -ev.deltaY);
    } else {
      v.x -= ev.deltaX;
      v.y -= ev.deltaY;
    }
    return true;
  },

  /** Ajusta a vista para a caixa do mundo { x0, y0, x1, y1 } caber numa tela de w × h (sem passar de `maxK`). */
  fit(v, box, w, h, maxK = 1) {
    const bw = Math.max(box.x1 - box.x0, 1);
    const bh = Math.max(box.y1 - box.y0, 1);
    const k = UI.viewport.clamp(Math.min((w - 2 * VIEW_FIT_PAD) / bw, (h - 2 * VIEW_FIT_PAD) / bh, maxK));
    v.k = k;
    v.x = (w - bw * k) / 2 - box.x0 * k;
    v.y = (h - bh * k) / 2 - box.y0 * k;
  },

  /** Rastreia o ponteiro no documento (não precisa de captura): move(e, dx, dy) e end(e, cancelado). */
  track(ev, move, end) {
    const id = ev.pointerId;
    const x0 = ev.clientX;
    const y0 = ev.clientY;
    const onMove = (e) => e.pointerId === id && move(e, e.clientX - x0, e.clientY - y0);
    const stop = (cancelled) => (e) => {
      if (e.pointerId !== id) return;
      document.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerup", up);
      document.removeEventListener("pointercancel", cancel);
      end?.(e, cancelled);
    };
    const up = stop(false);
    const cancel = stop(true);
    document.addEventListener("pointermove", onMove);
    document.addEventListener("pointerup", up);
    document.addEventListener("pointercancel", cancel);
  },
};
