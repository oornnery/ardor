// Components that use a third-party JS lib (mermaid, leaflet), loaded from the extra packages only when they show up on screen.
// User text goes in only through textContent; the only innerHTML is the SVG mermaid generates in "strict" mode.

// ---------------------------------------------------------------- mermaid

const diagrams = new Set(); // elements already drawn: the theme changes and they redraw
let mermaidQueue = Promise.resolve(); // mermaid.render is not reentrant: one at a time
let mermaidSeq = 0;

/** Draws `code` inside `el`; a syntax error becomes a discreet line in place of the diagram. */
// mermaid does not understand oklch: paints 1 pixel with the theme variable and reads the color back as hex.
const pixel = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
function themeHex(name) {
  pixel.clearRect(0, 0, 1, 1);
  pixel.fillStyle = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  pixel.fillRect(0, 0, 1, 1);
  const [r, g, b] = pixel.getImageData(0, 0, 1, 1).data;
  return `#${[r, g, b].map((c) => c.toString(16).padStart(2, "0")).join("")}`;
}
function mermaidTheme(dark) {
  return {
    darkMode: dark,
    background: themeHex("--background"),
    primaryColor: themeHex("--muted"),
    primaryTextColor: themeHex("--foreground"),
    primaryBorderColor: themeHex("--border"),
    nodeBorder: themeHex("--border"),
    secondaryColor: themeHex("--accent"),
    tertiaryColor: themeHex("--card"),
    lineColor: themeHex("--muted-foreground"),
    textColor: themeHex("--foreground"),
    fontFamily: getComputedStyle(document.body).fontFamily,
  };
}

UI.mermaid = (el, code) => {
  const run = (el._run = (el._run || 0) + 1); // new code invalidates a drawing still in the queue
  el._code = code;
  diagrams.add(el);
  mermaidQueue = mermaidQueue.then(async () => {
    const id = `ui-mermaid-${++mermaidSeq}`;
    try {
      await UI.load("mermaid");
      const dark = document.documentElement.classList.contains("dark");
      mermaid.initialize({
        startOnLoad: false,
        securityLevel: "strict",
        theme: "base",
        themeVariables: mermaidTheme(dark),
        suppressErrorRendering: true,
      });
      const { svg } = await mermaid.render(id, code);
      if (el._run !== run) return;
      el.classList.remove("error");
      el.innerHTML = svg;
    } catch (err) {
      document.getElementById(`d${id}`)?.remove(); // mermaid leaves a helper node in the body when it fails
      if (el._run !== run) return;
      el.classList.add("error");
      el.replaceChildren(
        UI.h(
          "p",
          "ui-mermaid-error",
          UI.t("embeds.invalid_diagram", { error: String(err.message || err).split("\n")[0] }),
        ),
      );
    }
  });
};

const setTheme = UI.setTheme;
UI.setTheme = (mode) => {
  setTheme(mode);
  for (const el of diagrams) {
    if (el.isConnected) UI.mermaid(el, el._code);
    else diagrams.delete(el);
  }
};

UI.kind("mermaid", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-mermaid");
    el.setAttribute("role", "img");
    if (node.p.label) el.setAttribute("aria-label", node.p.label);
    UI.mermaid(el, node.p.code);
    return el;
  },
  update(el, prop, value) {
    if (prop === "code") UI.mermaid(el, value);
    else if (prop === "label") el.setAttribute("aria-label", value ?? "");
    else return false;
    return true;
  },
});

// Markdown sends ```mermaid as <div class="ui-mermaid" data-mermaid="...">: here it becomes a diagram.
const markdown = UI.kinds.markdown;
const mdCreate = markdown.create;
const mdUpdate = markdown.update;
const drawMermaid = (el) => {
  for (const box of el.querySelectorAll(".ui-mermaid[data-mermaid]")) UI.mermaid(box, box.dataset.mermaid);
};
markdown.create = (node, ui) => {
  const el = mdCreate(node, ui);
  drawMermaid(el);
  return el;
};
markdown.update = (el, prop, value, node) => {
  const handled = mdUpdate(el, prop, value, node);
  if (prop === "html") drawMermaid(el);
  return handled;
};

// ---------------------------------------------------------------- map (leaflet)

const TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors';

/** Puts the markers of `el._view.markers` on the map. Each one: [lat, lon, label]. */
function drawMarkers(el) {
  el._layer.clearLayers();
  el._view.markers.forEach(([lat, lon, label], index) => {
    const marker = L.marker([lat, lon], { title: label || undefined, alt: label || UI.t("map.marker") });
    if (label) marker.bindPopup(UI.h("span", "", label)); // element, not string: the text does not become HTML
    marker.on("click", () => UI.emit(el._node.id, "marker", index));
    el._layer.addLayer(marker);
  });
}

function startMap(el) {
  L.Icon.Default.prototype.options.imagePath = `${UI.vendor.leaflet}/images/`;
  const view = el._view;
  const map = L.map(el, { center: view.center, zoom: view.zoom });
  map.attributionControl.setPrefix("Leaflet");
  L.tileLayer(TILES, { maxZoom: 19, attribution: ATTRIBUTION }).addTo(map);
  el._map = map;
  el._layer = L.layerGroup().addTo(map);
  map.on("click", (ev) => UI.emit(el._node.id, "click", [ev.latlng.lat, ev.latlng.lng]));
  new ResizeObserver(() => map.invalidateSize()).observe(el);
  drawMarkers(el);
}

UI.kind("map", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-map");
    el.setAttribute("role", "region");
    el.setAttribute("aria-label", node.p.label || UI.t("map.label"));
    el._view = { center: node.p.center, zoom: node.p.zoom, markers: node.p.markers || [] };
    UI.load("leaflet")
      .then(() => startMap(el))
      .catch((err) => el.append(UI.h("p", "ui-map-error", err.message)));
    return el;
  },
  update(el, prop, value) {
    if (prop === "label") {
      el.setAttribute("aria-label", value || UI.t("map.label"));
      return true;
    }
    if (!["center", "zoom", "markers"].includes(prop)) return false;
    el._view[prop] = prop === "markers" ? value || [] : value;
    if (!el._map) return true; // the lib is still loading: startMap reads the current _view
    if (prop === "markers") drawMarkers(el);
    else el._map.setView(el._view.center, el._view.zoom, { animate: false });
    return true;
  },
});
