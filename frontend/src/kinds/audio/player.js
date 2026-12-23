// AudioPlayer: an <audio> element as the clock, one track per channel (audio/wave.js draws and seeks it).
// Muting routes the sound through Web Audio (a splitter and a gain per channel), only when the page may read the
// file: a source it may not read plays silent in the graph.

const AUDIO_MAX_BYTES = 32 * 1024 * 1024; // the page decodes no more than this
const AUDIO_MAX_SECONDS = 1200; // nor longer: the decoded samples stay in memory while it works
const AUDIO_RATE = 8000; // decode rate: plenty for a drawing
const AUDIO_BUCKETS = 1000;
const AUDIO_MAX_CHANNELS = 8;

function audioName(st, i) {
  const given = st.node.p.channels?.[i];
  if (given != null) return given;
  if (st.count === 2) return UI.t(i ? "audio.right" : "audio.left");
  return st.count === 1 ? UI.t("audio.mono") : UI.t("audio.channel", { n: i + 1 });
}

/** The first bytes prove the page may read the file; `whole` then reads it, up to the limit. */
async function audioRead(st, url, whole) {
  const stop = new AbortController();
  st.ac.signal.addEventListener("abort", () => stop.abort(), { once: true });
  try {
    const res = await fetch(url, { signal: stop.signal });
    if (!res.ok) return { readable: false };
    const chunks = [];
    let size = 0;
    const reader = res.body.getReader();
    while (whole && size <= AUDIO_MAX_BYTES) {
      const { done, value } = await reader.read();
      if (done) return { readable: true, bytes: await new Blob(chunks).arrayBuffer() };
      chunks.push(value);
      size += value.length;
    }
    stop.abort();
    return { readable: true };
  } catch {
    return { readable: false };
  }
}

async function audioDecode(bytes) {
  const buffer = await new OfflineAudioContext(1, 1, AUDIO_RATE).decodeAudioData(bytes);
  const count = Math.min(AUDIO_BUCKETS, buffer.length);
  return Array.from({ length: Math.min(buffer.numberOfChannels, AUDIO_MAX_CHANNELS) }, (_, c) => {
    const data = buffer.getChannelData(c);
    return Array.from({ length: count }, (_, i) => {
      let peak = 0;
      const end = Math.floor(((i + 1) * data.length) / count);
      for (let k = Math.floor((i * data.length) / count); k < end; k++) peak = Math.max(peak, Math.abs(data[k]));
      return Math.min(1, peak);
    });
  });
}

/** Sets the source, then finds the peaks Python did not send. Muting waits for it: it fixes the channel count. */
async function audioLoad(el, url) {
  const st = el._audio;
  const { readable } = await audioRead(st, url, false);
  if (st.ac.signal.aborted) return;
  st.readable = readable;
  const remote = new URL(url, location.href);
  // without this, the graph gets silence from another origin; a server that refused the read would refuse to play
  if (readable && remote.protocol.startsWith("http") && remote.origin !== location.origin)
    st.audio.crossOrigin = "anonymous";
  st.audio.src = url;
  if (!st.peaks && readable) await audioDecodeFile(el, url);
  st.counted = true;
  if (!st.ac.signal.aborted) audioSyncMutes(st);
}

/** Peaks of a file Python does not read, within the limits; without them the tracks stay flat. */
async function audioDecodeFile(el, url) {
  const st = el._audio;
  await new Promise((done) => st.audio.addEventListener("loadedmetadata", done, { once: true }));
  if (!(st.audio.duration <= AUDIO_MAX_SECONDS)) return;
  const { bytes } = await audioRead(st, url, true);
  if (!bytes || st.ac.signal.aborted) return;
  try {
    st.peaks = await audioDecode(bytes);
  } catch {
    return; // a format the page cannot decode: flat tracks
  }
  if (!st.ac.signal.aborted) audioTracks(el);
}

/**
 * Built on the first mute: <audio> -> splitter -> one gain per channel -> speakers. One or two channels keep their
 * side; more are mixed, since the browser drops the channels past the speakers.
 */
function audioGraph(st) {
  if (st.ctx) return;
  st.ctx = new AudioContext();
  const split = st.ctx.createChannelSplitter(st.count);
  const mixed = st.count > 2;
  const out = mixed ? st.ctx.createGain() : st.ctx.createChannelMerger(st.count);
  if (mixed) out.gain.value = 1 / Math.sqrt(st.count);
  st.ctx.createMediaElementSource(st.audio).connect(split);
  st.split = split;
  st.gains = Array.from({ length: st.count }, (_, i) => {
    const gain = st.ctx.createGain();
    split.connect(gain, i);
    gain.connect(out, 0, mixed ? 0 : i);
    return gain;
  });
  out.connect(st.ctx.destination);
  st.out = out;
}

function audioSyncMutes(st) {
  const known = st.readable && (st.peaks || (st.counted && st.node.p.channels));
  st.tracks.forEach(({ mute, track }, i) => {
    const off = st.muted.has(i);
    mute.disabled = !known;
    mute.setAttribute("aria-pressed", String(off));
    mute.replaceChildren(UI.icon(st.node.p.icons[off ? "off" : "on"], 14));
    track.classList.toggle("muted", off);
  });
}

function audioMute(st, i) {
  audioGraph(st);
  if (!st.muted.delete(i)) st.muted.add(i);
  st.gains[i].gain.value = st.muted.has(i) ? 0 : 1;
  st.ctx.resume();
  audioSyncMutes(st);
  UI.audioWave.paint(st);
}

function audioTrack(el, i) {
  const st = el._audio;
  const name = audioName(st, i);
  const row = UI.h("div", "ui-audio-channel");
  const head = UI.h("div", "ui-audio-head");
  const mute = UI.h("button", "ui-button ghost sm icon-only");
  mute.type = "button";
  mute.setAttribute("aria-label", UI.t("audio.mute", { name }));
  mute.title = mute.getAttribute("aria-label");
  mute.addEventListener("click", () => audioMute(st, i));
  head.append(mute, UI.h("span", "ui-audio-name", name));
  const track = UI.h("div", "ui-audio-track");
  track.tabIndex = 0;
  track.setAttribute("role", "slider");
  track.setAttribute("aria-label", UI.t("audio.position", { name }));
  track.setAttribute("aria-valuemin", "0");
  const canvas = UI.h("canvas");
  track.append(canvas);
  UI.audioWave.seeking(st, track);
  row.append(head, track);
  return { row, mute, track, canvas };
}

/** One row per channel: as many as the peaks, else the names given, else one. */
function audioTracks(el) {
  const st = el._audio;
  st.count = st.peaks?.length || st.node.p.channels?.length || 1;
  for (const { canvas } of st.tracks) st.resize.unobserve(canvas);
  st.tracks = Array.from({ length: st.count }, (_, i) => audioTrack(el, i));
  st.list.replaceChildren(...st.tracks.map((t) => t.row));
  for (const { canvas } of st.tracks) st.resize.observe(canvas);
  st.loudest = Math.max(0.05, ...(st.peaks || []).flat());
  audioSyncMutes(st);
  UI.audioWave.show(st);
}

function audioFail(st) {
  st.play.disabled = true;
  st.error.hidden = false;
}

function audioToggle(st) {
  if (!st.audio.paused) return st.audio.pause();
  st.ctx?.resume();
  st.audio.play().catch(() => {}); // a refusal or a bad file: the button stays on "play"
}

function audioListen(st) {
  const on = (name, run) => st.audio.addEventListener(name, run, { signal: st.ac.signal });
  const button = () => {
    const playing = !st.audio.paused;
    st.play.replaceChildren(UI.icon(st.node.p.icons[playing ? "pause" : "play"], 16));
    st.play.setAttribute("aria-label", UI.t(playing ? "audio.pause" : "audio.play"));
    st.play.title = st.play.getAttribute("aria-label");
  };
  const frame = () => {
    UI.audioWave.paint(st);
    st.frame = st.audio.paused ? 0 : requestAnimationFrame(frame);
  };
  on("play", () => {
    button();
    cancelAnimationFrame(st.frame);
    frame();
  });
  on("pause", button);
  for (const name of ["timeupdate", "seeked", "durationchange", "pause"]) on(name, () => UI.audioWave.show(st));
  on("loadedmetadata", () => {
    st.play.disabled = false;
  });
  on("error", () => audioFail(st));
  button();
}

function audioBuild(el, node) {
  const st = { node, audio: new Audio(), ac: new AbortController(), muted: new Set(), tracks: [], frame: 0 };
  el._audio = st;
  st.audio.preload = "metadata";
  st.peaks = node.p.peaks || null;
  st.play = UI.h("button", "ui-button outline sm icon-only");
  st.play.type = "button";
  st.play.disabled = true;
  st.play.addEventListener("click", () => audioToggle(st));
  st.time = UI.h("span", "ui-audio-time", "0:00 / 0:00");
  st.error = UI.h("span", "ui-audio-error", UI.t("audio.error"));
  st.error.hidden = true;
  const bar = UI.h("div", "ui-audio-bar");
  bar.append(st.play, st.time, st.error);
  st.list = UI.h("div", "ui-audio-tracks");
  el.append(bar, st.list);
  st.resize = new ResizeObserver(() => UI.audioWave.paint(st));
  st.theme = new MutationObserver(() => UI.audioWave.paint(st));
  st.theme.observe(document.documentElement, { attributes: true, attributeFilter: ["class", "style"] });
  window.addEventListener("resize", () => UI.audioWave.paint(st), { signal: st.ac.signal }); // a new pixel ratio
}

UI.kind("audio-player", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-audio");
    el.setAttribute("role", "group");
    el.setAttribute("aria-label", node.p.label);
    audioBuild(el, node);
    audioListen(el._audio);
    audioTracks(el);
    if (node.p.src) audioLoad(el, node.p.src);
    else audioFail(el._audio);
    return el;
  },
  removed(el) {
    const st = el._audio;
    st.ac.abort(); // first: dropping the source below must not report an error
    cancelAnimationFrame(st.frame);
    st.resize.disconnect();
    st.theme.disconnect();
    st.audio.pause();
    st.audio.removeAttribute("src");
    st.audio.load();
    st.ctx?.close();
  },
});
