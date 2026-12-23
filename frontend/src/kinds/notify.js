// `notify` through the page's Notification API (--web, and the native backends that are not Qt). Where the page cannot
// show one (no API, permission denied, a webview that blocks it) a toast says it instead. A click goes back to Python
// as the `done` event of the job, when Python gave it an `id`; `result` is a job that hears `"page"` or `"toast"`.

const NOTIFY_TOAST_S = 6; // how long the fallback toast stays

const NOTIFY_KEYED = new Map(); // key -> {note, gone} of the notification that has it, also while permission is asked

UI.notify = ({ title, text, key, stay, id, result }) => {
  const slot = { note: null, gone: false };
  const before = NOTIFY_KEYED.get(key);
  if (before && !before.note) before.gone = true; // still waiting for the permission: only the newest one shows
  if (key) NOTIFY_KEYED.set(key, slot);
  const said = (shown) => result && UI.transport.event(result, "done", shown); // where it went, if Python asked
  const fallback = () => {
    if (slot.gone) return;
    UI.toast({ text: title, description: text || undefined, duration: NOTIFY_TOAST_S });
    said("toast");
  };
  const show = () => {
    if (slot.gone) return; // dismissed before the user allowed it
    const note = new Notification(title, { body: text, tag: key || undefined, requireInteraction: !!stay });
    slot.note = note;
    note.onclose = () => NOTIFY_KEYED.get(key) === slot && NOTIFY_KEYED.delete(key);
    said("page");
    note.onclick = () => {
      window.focus();
      if (id) UI.transport.event(id, "done", null);
    };
  };
  if (typeof Notification === "undefined" || Notification.permission === "denied") return fallback();
  if (Notification.permission === "granted") return show();
  Notification.requestPermission()
    .then((answer) => (answer === "granted" ? show() : fallback()))
    .catch(fallback);
};

UI.notifyDismiss = (key) => {
  const slot = NOTIFY_KEYED.get(key);
  if (!slot) return;
  slot.gone = true;
  NOTIFY_KEYED.delete(key);
  slot.note?.close();
};
