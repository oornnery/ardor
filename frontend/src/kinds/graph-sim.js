// Graph, parte 1: simulação de forças (repulsão por grade espacial, mola, centro, amortecimento).
// Sem DOM: recebe o número de nós e os pares de índices, e mexe em x/y. Usada por graph.js via UI.graph.

const GRAPH_CUTOFF = 110; // px do mundo: além disto dois nós não se repelem (e a grade usa este lado)
const GRAPH_REPULSION = 1400; // força de repulsão a 1px de distância (cai com o quadrado)
const GRAPH_LINK_LEN = 90; // px de repouso da mola de uma aresta
const GRAPH_LINK_K = 0.08; // rigidez da mola
const GRAPH_CENTER_K = 0.015; // puxão para o centro
const GRAPH_DAMPING = 0.78; // fração da velocidade que sobra a cada passo
const GRAPH_ALPHA_DECAY = 0.985; // o "calor" cai assim a cada passo
const GRAPH_ALPHA_MIN = 0.01; // abaixo disto a simulação para
const GRAPH_SPIRAL = 22; // px entre os nós da posição inicial em espiral
const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));
const GRAPH_CELL_KEY = 100003;

function graphCreate(n, links, old) {
  const sim = {
    n,
    links,
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
    fixed: new Uint8Array(n),
    next: new Int32Array(n),
    alpha: 1,
  };
  for (let i = 0; i < n; i++) {
    const r = GRAPH_SPIRAL * Math.sqrt(i + 0.5);
    sim.x[i] = old?.[i]?.x ?? r * Math.cos(i * GOLDEN_ANGLE);
    sim.y[i] = old?.[i]?.y ?? r * Math.sin(i * GOLDEN_ANGLE);
  }
  return sim;
}

/** Repulsão só entre nós de células vizinhas (lado = GRAPH_CUTOFF): custo ~ n em vez de n². */
function graphRepel(sim) {
  const { n, x, y, vx, vy, next } = sim;
  const head = new Map();
  const cell = (v) => Math.floor(v / GRAPH_CUTOFF);
  for (let i = 0; i < n; i++) {
    const key = cell(x[i]) * GRAPH_CELL_KEY + cell(y[i]);
    next[i] = head.get(key) ?? -1;
    head.set(key, i);
  }
  const cut2 = GRAPH_CUTOFF * GRAPH_CUTOFF;
  for (let i = 0; i < n; i++) {
    const cx = cell(x[i]);
    const cy = cell(y[i]);
    for (let gx = cx - 1; gx <= cx + 1; gx++)
      for (let gy = cy - 1; gy <= cy + 1; gy++)
        for (let j = head.get(gx * GRAPH_CELL_KEY + gy) ?? -1; j >= 0; j = next[j]) {
          if (j <= i) continue; // cada par uma vez; a força vale para os dois lados
          let dx = x[i] - x[j];
          let dy = y[i] - y[j];
          let d2 = dx * dx + dy * dy;
          if (d2 >= cut2) continue;
          if (d2 < 0.01) {
            dx = (i - j) * 0.01;
            dy = 0.01;
            d2 = dx * dx + dy * dy;
          }
          const f = (GRAPH_REPULSION * sim.alpha) / (d2 * Math.sqrt(d2));
          vx[i] += dx * f;
          vy[i] += dy * f;
          vx[j] -= dx * f;
          vy[j] -= dy * f;
        }
  }
}

function graphStep(sim) {
  const { n, x, y, vx, vy, fixed, links, alpha } = sim;
  graphRepel(sim);
  for (let l = 0; l < links.length; l++) {
    const [a, b] = links[l];
    const dx = x[b] - x[a];
    const dy = y[b] - y[a];
    const d = Math.hypot(dx, dy) || 0.01;
    const f = ((d - GRAPH_LINK_LEN) * GRAPH_LINK_K * alpha) / d;
    vx[a] += dx * f;
    vy[a] += dy * f;
    vx[b] -= dx * f;
    vy[b] -= dy * f;
  }
  for (let i = 0; i < n; i++) {
    vx[i] -= x[i] * GRAPH_CENTER_K * alpha;
    vy[i] -= y[i] * GRAPH_CENTER_K * alpha;
    if (fixed[i]) {
      vx[i] = 0;
      vy[i] = 0;
      continue;
    }
    vx[i] *= GRAPH_DAMPING;
    vy[i] *= GRAPH_DAMPING;
    x[i] += vx[i];
    y[i] += vy[i];
  }
  sim.alpha *= GRAPH_ALPHA_DECAY;
  return sim.alpha > GRAPH_ALPHA_MIN;
}

/** Roda passos até esfriar ou acabar o tempo (ms); devolve true se ainda está quente. */
function graphRun(sim, ms) {
  const end = performance.now() + ms;
  let hot = true;
  while (hot && performance.now() < end) hot = graphStep(sim);
  return hot;
}

UI.graph = Object.assign(UI.graph || {}, {
  create: graphCreate,
  step: graphStep,
  run: graphRun,
  min: GRAPH_ALPHA_MIN,
});
