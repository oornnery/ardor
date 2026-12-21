// `notify` through the page's Notification API (--web, and the native backends that are not Qt). Where the page cannot
// show one (no API, permission denied, a webview that blocks it) a toast says it instead. A click goes back to Python
// as the `done` event of the job, when Python gave it an `id`; `result` is a job that hears `"page"` or `"toast"`.

const NOTIFY_TOAST_S = 6; // how long the fallback toast stays

UI.notify = ({ title, text, key, id, result }) => {
  const said = (shown) => result && UI.transport.event(result, "done", shown); // where it went, if Python asked
  const fallback = () => {
    UI.toast({ text: title, description: text || undefined, duration: NOTIFY_TOAST_S });
    said("toast");
  };
  const show = () => {
    const note = new Notification(title, { body: text, tag: key || undefined });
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
