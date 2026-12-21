// `read=True` on FileUpload, FileDrop and ChatInput under --web: the page sends the picked files to Python in chunks
// (uploads.py explains the steps); Python then calls the component's `drop` handler with the real paths.

const WEB_READ_CHUNK = 512 * 1024; // under MAX_BODY (transport/web.py)
const WEB_READ_FILES = 10; // Python refuses more than this at a time

/** Does this component read files in the page? Native mode already has the paths. */
const webReads = (el) => !DROP_NATIVE && !!el._node.p.read;

/** Sends `files` (File objects) in three steps: ask for ids, send the chunks, say it is done. Failures toast. */
async function webReadSend(el, files) {
  const node = el._node.id;
  const list = files.slice(0, WEB_READ_FILES);
  const fail = (text) => UI.toast({ text, tone: "destructive" });
  const ask = await UI.transport.upload("begin", { node, files: list.map(({ name, size }) => ({ name, size })) });
  if (!ask.ok) return fail(ask.error || UI.t("upload.read_failed"));
  const cancel = (error) => {
    UI.transport.upload("cancel", { node, ids: ask.ids });
    fail(error || UI.t("upload.failed"));
  };
  for (const [i, file] of list.entries()) {
    for (let at = 0, seq = 0; at < file.size; at += WEB_READ_CHUNK, seq++) {
      const sent = await UI.transport.upload(
        `chunk?id=${encodeURIComponent(ask.ids[i])}&seq=${seq}`,
        file.slice(at, at + WEB_READ_CHUNK),
      );
      if (!sent.ok) return cancel(sent.error);
    }
  }
  const done = await UI.transport.upload("done", { node, ids: ask.ids });
  if (!done.ok) fail(done.error || UI.t("upload.failed"));
}

/** The browser's own picker, for the click that native mode answers with a dialog. */
function webReadPick(el) {
  const input = UI.h("input");
  input.type = "file";
  input.multiple = !!el._node.p.multiple;
  if (el._node.p.accept) input.accept = el._node.p.accept;
  input.addEventListener("change", () => input.files.length && webReadSend(el, [...input.files]));
  input.click();
}

UI.webRead = { on: webReads, send: webReadSend, pick: webReadPick };
