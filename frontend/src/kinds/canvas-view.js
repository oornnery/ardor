// Pan and zoom canvas shared by FlowEditor and Graph: the view is { x, y, k } (translation in px and scale).
// Pure functions and pointer tracking; each component decides what to draw.

const VIEW_MIN_K = 0.2;
const VIEW_MAX_K = 2.5;
const VIEW_WHEEL_STEP = 1.0015; // factor per unit of wheel deltaY
const VIEW_FIT_PAD = 64; // px of slack when fitting to the screen

UI.viewport = {
  make: () => ({ x: 0, y: 0, k: 1 }),

  clamp: (k) => Math.max(VIEW_MIN_K, Math.min(VIEW_MAX_K, k)),

  /** Changes the scale keeping the screen point (px, py) still (coordinates local to the box). */
  zoomAt(v, px, py, factor) {
    const k = UI.viewport.clamp(v.k * factor);
    const f = k / v.k;
    v.x = px - (px - v.x) * f;
    v.y = py - (py - v.y) * f;
    v.k = k;
  },

  /** Wheel: with Ctrl (or `always`) zooms at the cursor; otherwise pans the view. Returns true if it moved. */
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

  /** Fits the view so the world box { x0, y0, x1, y1 } fits a w × h screen (without going past `maxK`). */
  fit(v, box, w, h, maxK = 1) {
    const bw = Math.max(box.x1 - box.x0, 1);
    const bh = Math.max(box.y1 - box.y0, 1);
    const k = UI.viewport.clamp(Math.min((w - 2 * VIEW_FIT_PAD) / bw, (h - 2 * VIEW_FIT_PAD) / bh, maxK));
    v.k = k;
    v.x = (w - bw * k) / 2 - box.x0 * k;
    v.y = (h - bh * k) / 2 - box.y0 * k;
  },

  /** Tracks the pointer on the document (no capture needed): move(e, dx, dy) and end(e, cancelled). */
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
