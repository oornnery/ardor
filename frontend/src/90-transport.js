// Transportes: nativo (pywebview js_api, sem porta) ou navegador (SSE + POST em 127.0.0.1, com token).

function nativeTransport() {
  const api = () => window.pywebview.api;
  return {
    event: (id, name, data) => api().event(id, name, data ?? null),
    rows: (id, start, end) => api().rows(id, start, end),
    start: () => window.addEventListener("pywebviewready", () => api().ready()),
  };
}

function webTransport() {
  const token = new URLSearchParams(location.hash.slice(1)).get("token") || "";
  const post = (path, body) =>
    fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Ardor-Token": token },
      body: JSON.stringify(body),
    }).then((r) => r.json());
  return {
    event: (id, name, data) => post("/api/event", { id, name, data: data ?? null }),
    rows: (id, start, end) => post("/api/rows", { id, start, end }),
    start() {
      const stream = new EventSource(`/api/stream?token=${encodeURIComponent(token)}`);
      stream.onmessage = (ev) => UI.receive(JSON.parse(ev.data));
      stream.onopen = () => post("/api/ready", {});
    },
  };
}

UI.transport = location.protocol === "file:" ? nativeTransport() : webTransport();
UI.transport.start();
