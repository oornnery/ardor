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
    }).then((r) => {
      if (!r.ok) throw new Error(`ardor: ${path} respondeu ${r.status}`);
      return r.json();
    });
  return {
    // falhou (ex.: 413 acima de 1 MB): avisa uma vez, sem reenviar
    event: (id, name, data) =>
      post("/api/event", { id, name, data: data ?? null }).catch(() =>
        UI.toast({ text: "Não foi possível enviar a alteração", tone: "destructive" }),
      ),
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
