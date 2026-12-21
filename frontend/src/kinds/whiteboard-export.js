// Whiteboard: PNG export in the page. Python sends the board as a standalone SVG (`shapes_to_svg`: resolved colours, no
// remote images, no foreignObject, so the canvas stays clean); the page draws it and hands the PNG back: to Python
// when the job has an `id` (native mode, which asks where to save), as a download otherwise (browser).

const WB_PNG_PIXELS = 36_000_000; // most pixels of the canvas; a larger board is drawn at a smaller scale
const WB_PNG_SIDE = 16_384; // most pixels of one side, the same limit as Python
const WB_REVOKE_MS = 10_000; // how long a download link lives

const wbImage = (url) =>
  new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("the board could not be drawn"));
    img.src = url;
  });

/** The board SVG drawn at `scale` pixels per unit (less when it would not fit the canvas), as a PNG blob. */
async function wbRaster(svg, scale) {
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  try {
    const img = await wbImage(url);
    const [w, h] = [img.naturalWidth || 1, img.naturalHeight || 1];
    const k = Math.min(scale, Math.sqrt(WB_PNG_PIXELS / (w * h)), WB_PNG_SIDE / Math.max(w, h));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(w * k));
    canvas.height = Math.max(1, Math.round(h * k));
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    return await new Promise((resolve, reject) =>
      canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("the canvas gave no image"))), "image/png"),
    );
  } finally {
    URL.revokeObjectURL(url);
  }
}

function wbDownload(blob, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), WB_REVOKE_MS);
}

/** The `png` patch: `{svg, scale, name, id?}`. */
async function wbPng({ svg, scale, name, id }) {
  try {
    const blob = await wbRaster(svg, scale);
    if (!id) return wbDownload(blob, name);
    const url = await UI.wb.read(blob);
    UI.transport.event(id, "done", url.slice(url.indexOf(",") + 1));
  } catch (err) {
    UI.toast({ text: "Could not export the PNG", description: err.message, tone: "destructive" });
  }
}

UI.wb = Object.assign(UI.wb ?? {}, { png: wbPng });
