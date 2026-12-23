// AudioPlayer: a track's canvas (the peaks as bars, the played part in the primary color) and seeking on it.

const AUDIO_BAR = 2; // CSS px of a bar
const AUDIO_STEP = 3; // bar and gap
const AUDIO_SEEK = { ArrowLeft: -5, ArrowDown: -5, ArrowRight: 5, ArrowUp: 5, PageDown: -30, PageUp: 30 }; // seconds

function audioClock(seconds) {
  const s = Math.floor(Number.isFinite(seconds) ? seconds : 0);
  const two = (n) => String(n).padStart(2, "0");
  const hours = Math.floor(s / 3600);
  const minutes = Math.floor(s / 60) % 60;
  return hours ? `${hours}:${two(minutes)}:${two(s % 60)}` : `${minutes}:${two(s % 60)}`;
}

function audioDraw(st, canvas, i) {
  const { clientWidth: width, clientHeight: height } = canvas;
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  const [w, h] = [Math.round(width * ratio), Math.round(height * ratio)];
  if (canvas.width !== w || canvas.height !== h) Object.assign(canvas, { width: w, height: h });
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);
  const style = getComputedStyle(canvas);
  const color = (name) => style.getPropertyValue(name);
  const peaks = st.peaks?.[i] || [];
  const at = st.audio.duration > 0 ? (st.audio.currentTime / st.audio.duration) * width : 0;
  const bars = Math.floor(width / AUDIO_STEP);
  for (let bar = 0; bar < bars; bar++) {
    const from = Math.floor((bar * peaks.length) / bars);
    let peak = 0;
    for (let k = from; k < Math.max(from + 1, ((bar + 1) * peaks.length) / bars); k++)
      peak = Math.max(peak, peaks[k] || 0);
    const tall = Math.max(1, (peak / st.loudest) * (height - 4));
    const x = bar * AUDIO_STEP;
    ctx.fillStyle = color(x < at && !st.muted.has(i) ? "--primary" : "--muted-foreground");
    ctx.fillRect(x, (height - tall) / 2, AUDIO_BAR, tall);
  }
  ctx.fillStyle = color("--foreground");
  if (at) ctx.fillRect(Math.min(at, width - 1), 0, 1, height);
}

function audioPaint(st) {
  st.tracks.forEach(({ canvas }, i) => {
    audioDraw(st, canvas, i);
  });
}

/** The clock, the sliders' values and the drawing. */
function audioShow(st) {
  const { currentTime, duration } = st.audio;
  const time = audioClock(currentTime);
  const total = audioClock(duration);
  st.time.textContent = `${time} / ${total}`;
  for (const { track } of st.tracks) {
    track.setAttribute("aria-valuemax", String(Math.floor(duration || 0)));
    track.setAttribute("aria-valuenow", String(Math.floor(currentTime)));
    track.setAttribute("aria-valuetext", UI.t("audio.time", { time, total }));
  }
  audioPaint(st);
}

function audioGo(st, seconds) {
  const { duration } = st.audio;
  if (duration > 0 && Number.isFinite(duration)) st.audio.currentTime = Math.min(Math.max(seconds, 0), duration);
}

function audioSeeking(st, track) {
  const point = (ev) => {
    const box = track.getBoundingClientRect();
    audioGo(st, ((ev.clientX - box.left) / box.width) * st.audio.duration);
  };
  track.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    track.setPointerCapture(ev.pointerId);
    point(ev);
  });
  track.addEventListener("pointermove", (ev) => track.hasPointerCapture(ev.pointerId) && point(ev));
  track.addEventListener("keydown", (ev) => {
    if (ev.key in AUDIO_SEEK) audioGo(st, st.audio.currentTime + AUDIO_SEEK[ev.key]);
    else if (ev.key === "Home") audioGo(st, 0);
    else if (ev.key === "End") audioGo(st, st.audio.duration);
    else return;
    ev.preventDefault();
    ev.stopPropagation(); // not a shortcut of the app
  });
}

UI.audioWave = { paint: audioPaint, show: audioShow, seeking: audioSeeking };
