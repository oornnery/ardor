// Whiteboard: what the page tells the app besides the shapes (`select`, `view` and `edit`, each only when it is
// listened to) and `whiteboard_goto`. Called by whiteboard.js, tools.js and edit.js.

const wbSelIds = (el) => el._shapes.filter((s) => el._sel.has(s.id)).map((s) => s.id);

/** A text or a gesture that can change the shapes is open; a pan is not one. */
const wbOpen = (el) => !!el._edit || (!!el._busy && !el._svg.classList.contains("panning"));

/** An event of the board, after the changes that are still on their way. */
function wbEmit(el, name, data) {
  const send = () => UI.emit(el._node.id, name, data);
  if (el._out) el._out.then(send, send);
  else send();
}

/** What changed since the last time, once the handler that is running ends: what it sends goes first. */
function wbTell(el) {
  if (el._telling) return;
  el._telling = true;
  queueMicrotask(() => {
    el._telling = false;
    if (el.isConnected) wbTellNow(el);
  });
}

function wbTellNow(el) {
  const on = el._node.on || [];
  const open = wbOpen(el);
  if (on.includes("edit") && open !== el._toldOpen) wbEmit(el, "edit", open);
  el._toldOpen = open;
  if (on.includes("select") && !el._busy && !el._edit) {
    const ids = wbSelIds(el);
    if (ids.join("\n") !== el._toldSel) {
      el._toldSel = ids.join("\n");
      UI.wb.sync(el); // the app holds the shapes before it hears they are selected
      wbEmit(el, "select", ids);
    }
  }
  if (on.includes("view") && wbViewKey(el) !== el._toldView && !el._viewTimer) wbViewWait(el);
}

const wbViewKey = (el) => `${el._view.x} ${el._view.y} ${el._view.z}`;

function wbViewWait(el) {
  el._viewSeen = wbViewKey(el);
  el._viewTimer = setTimeout(() => wbTellView(el), WB_DEBOUNCE);
}

/** Sends the view once it stopped moving for a moment. */
function wbTellView(el) {
  if (el._busy || wbViewKey(el) !== el._viewSeen) return wbViewWait(el);
  wbViewFlush(el);
}

/** Sends the view that waits, before any other event (`UI.held`): the handler of a click may close the board. The
 *  promise is there while the view is on its way, or a second event would pass the first one that waits for it. */
function wbViewFlush(el) {
  if (el._busy) return el._viewOut;
  clearTimeout(el._viewTimer);
  el._viewTimer = 0;
  if (wbViewKey(el) === el._toldView) return el._viewOut;
  el._toldView = wbViewKey(el);
  const { x, y, z } = el._view;
  const out = UI.emitNow(el._node.id, "view", [UI.wb.round(-x / z), UI.wb.round(-y / z), z]);
  const done = () => el._viewOut === going && (el._viewOut = null);
  const going = out?.then(done, done); // a view that fails does not hold the events that wait for it
  el._viewOut = going;
  return going;
}

/** `whiteboard_goto`: selects shape `id` and brings it to the middle, with a smaller zoom when it does not fit. */
function wbGoto(el, id) {
  UI.wb.editEnd(el);
  if (!el._shapes.some((s) => s.id === id)) return;
  wbSelect(el, new Set([id]));
  el._goto?.disconnect();
  el._goto = new ResizeObserver(() => wbCenterOn(el, id)); // tells the size at once, or when a hidden board shows
  el._goto.observe(el._svg);
}

function wbCenterOn(el, id) {
  const r = el._svg.getBoundingClientRect();
  if (!r.width || !r.height) return;
  el._goto.disconnect();
  const s = el._shapes.find((x) => x.id === id);
  if (!s) return;
  const b = UI.wb.box(s);
  const v = el._view;
  const room = (side, size) => (size ? Math.max(side - 2 * WB_FIT_PAD, 1) / size : v.z);
  v.z = wbClamp(Math.min(v.z, room(r.width, b.w), room(r.height, b.h)), WB_MIN_ZOOM, WB_MAX_ZOOM);
  v.x = r.width / 2 - (b.x + b.w / 2) * v.z;
  v.y = r.height / 2 - (b.y + b.h / 2) * v.z;
  wbView(el);
}

UI.wb = Object.assign(UI.wb ?? {}, {
  goto: wbGoto,
  tell: wbTell,
  emit: wbEmit,
  tellStop(el) {
    UI.held.delete(el._flushView);
    clearTimeout(el._viewTimer);
    el._goto?.disconnect();
  },
  /** The view the board opens with: `view` of Python is the board point at the top left corner and the zoom. */
  tellStart(el) {
    const [x, y, z] = el._p.view || [0, 0, 1];
    el._view = { x: -x * z, y: -y * z, z };
    Object.assign(el, { _toldSel: "", _toldView: wbViewKey(el), _toldOpen: false });
    el._flushView = () => wbViewFlush(el);
    UI.held.add(el._flushView);
  },
});
