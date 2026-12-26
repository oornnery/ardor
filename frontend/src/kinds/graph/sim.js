// Graph, part 1: force simulation (repulsion by spatial grid, spring, center, damping).
// No DOM: takes the node count and the index pairs, and moves x/y. Used by graph.js via UI.graph.

const GRAPH_CUTOFF = 110; // world px: beyond this two nodes do not repel (and the grid uses this side)
const GRAPH_REPULSION = 1400; // repulsion force at 1px distance (falls with the square)
const GRAPH_LINK_LEN = 90; // resting px of an edge spring
const GRAPH_LINK_K = 0.08; // spring stiffness
const GRAPH_MAX_STEP = 100; // px a node moves in one step, at most: the pull of many edges adds up and overshoots
const GRAPH_CENTER_K = 0.015; // pull toward the center
const GRAPH_DAMPING = 0.78; // fraction of velocity left each step
const GRAPH_ALPHA_DECAY = 0.985; // the "heat" falls like this each step
const GRAPH_ALPHA_MIN = 0.01; // below this the simulation stops
const GRAPH_SPIRAL = 22; // px between nodes of the initial spiral position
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

/** Repulsion only between nodes of neighboring cells (side = GRAPH_CUTOFF): cost ~ n instead of n². */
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
          if (j <= i) continue; // each pair once; the force applies to both sides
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
    const slow = Math.min(GRAPH_DAMPING, GRAPH_MAX_STEP / (Math.hypot(vx[i], vy[i]) || 1));
    vx[i] *= slow;
    vy[i] *= slow;
    x[i] += vx[i];
    y[i] += vy[i];
  }
  sim.alpha *= GRAPH_ALPHA_DECAY;
  return sim.alpha > GRAPH_ALPHA_MIN;
}

/** Runs steps until cool or time runs out (ms); returns true if still hot. */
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
