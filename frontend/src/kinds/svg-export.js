// SVG export in the page: Python sends a standalone SVG (resolved colours, nothing remote, no foreignObject, so the
// canvas stays clean); the page draws it and hands the PNG back: to Python when the job has an `id` (native mode, which
// asks where to save), as a download otherwise (browser). Used by the Whiteboard and by the charts (`export_chart`).

const SVG_PNG_PIXELS = 36_000_000; // most pixels of the canvas; a larger drawing is drawn at a smaller scale
const SVG_PNG_SIDE = 16_384; // most pixels of one side, the same limit as Python
const SVG_REVOKE_MS = 10_000; // how long a download link lives

const svgImage = (url) =>
  new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("the SVG could not be drawn"));
    img.src = url;
  });

const svgDataUrl = (blob) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });

/** The SVG drawn at `scale` pixels per unit (less when it would not fit the canvas), as a PNG blob. */
async function svgRaster(svg, scale) {
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  try {
    const img = await svgImage(url);
    const [w, h] = [img.naturalWidth || 1, img.naturalHeight || 1];
    const k = Math.min(scale, Math.sqrt(SVG_PNG_PIXELS / (w * h)), SVG_PNG_SIDE / Math.max(w, h));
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

function svgDownload(blob, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), SVG_REVOKE_MS);
}

/** The `png` patch: `{svg, scale, name, format, id?}`; `format` "svg" downloads the text as it is. */
async function svgExport({ svg, scale, name, format, id }) {
  try {
    if (format === "svg") return svgDownload(new Blob([svg], { type: "image/svg+xml" }), name);
    const blob = await svgRaster(svg, scale);
    if (!id) return svgDownload(blob, name);
    const url = await svgDataUrl(blob);
    UI.transport.event(id, "done", url.slice(url.indexOf(",") + 1));
  } catch (err) {
    UI.toast({ text: "Could not export the file", description: err.message, tone: "destructive" });
  }
}

UI.svgExport = svgExport;
