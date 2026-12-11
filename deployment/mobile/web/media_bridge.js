/* ASTRA MOBILE 2100 — Real Media, Camera HLS, Plex, Loveline & RELAY Engine */

const STORAGE_DEV_HEX = "astra_mobile_device_hex_v1";

export function getDeviceHex() {
  let hex = "";
  try { hex = localStorage.getItem(STORAGE_DEV_HEX) || ""; } catch (_) {}
  if (!/^[a-f0-9]{32}$/.test(hex)) {
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    hex = Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem(STORAGE_DEV_HEX, hex); } catch (_) {}
  }
  return hex;
}

export function bridgeUrl(subpath) {
  return "/mobile-api/terminal/bridge/" + String(subpath || "").replace(/^\/+/, "");
}

export async function bridgeGet(subpath, deviceName = "VANGUARD") {
  const res = await fetch(bridgeUrl(subpath), {
    credentials: "same-origin",
    cache: "no-store",
    headers: { "X-Astra-Device-Name": deviceName },
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

export async function bridgePost(subpath, body, csrfToken, deviceName = "VANGUARD", rawBytes = null, contentType = "application/json") {
  const headers = { "X-Astra-Device-Name": deviceName };
  if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
  if (contentType) headers["Content-Type"] = contentType;
  const res = await fetch(bridgeUrl(subpath), {
    method: "POST",
    credentials: "same-origin",
    headers,
    body: rawBytes !== null ? rawBytes : JSON.stringify(body || {}),
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

/* ---------- Persistent Global Audio Player (Loveline & Space Radio) ---------- */
let globalAudio = null;
export function getAudioPlayer() {
  if (!globalAudio) {
    globalAudio = new Audio();
    globalAudio.preload = "none";
  }
  return globalAudio;
}

export function playAudioStream(url, volume = 0.85) {
  const audio = getAudioPlayer();
  audio.volume = Math.max(0, Math.min(1, volume));
  if (audio.src !== new URL(url, location.origin).href) {
    audio.src = url;
  }
  return audio.play().catch(() => {});
}

export function stopAudioStream() {
  if (!globalAudio) return;
  globalAudio.pause();
  globalAudio.removeAttribute("src");
  globalAudio.load();
}

/* ---------- Persistent Native HLS Camera Video Element ---------- */
let sharedCamVideo = null;
let sharedCamUrl = "";

export function mountCameraVideo(container, streamUrl, muted) {
  if (!container) return;
  if (!sharedCamVideo) {
    sharedCamVideo = document.createElement("video");
    sharedCamVideo.autoplay = true;
    sharedCamVideo.playsInline = true;
    sharedCamVideo.setAttribute("playsinline", "");
    sharedCamVideo.setAttribute("webkit-playsinline", "");
    sharedCamVideo.controls = false;
  }
  sharedCamVideo.muted = Boolean(muted);
  if (streamUrl && sharedCamUrl !== streamUrl) {
    sharedCamUrl = streamUrl;
    sharedCamVideo.src = streamUrl;
    sharedCamVideo.load();
    sharedCamVideo.play().catch(() => {});
  } else if (streamUrl && sharedCamVideo.paused) {
    sharedCamVideo.play().catch(() => {});
  }
  if (sharedCamVideo.parentElement !== container) {
    container.prepend(sharedCamVideo);
  }
}

export function resetCameraVideo() {
  sharedCamUrl = "";
  if (sharedCamVideo) {
    sharedCamVideo.pause();
    sharedCamVideo.removeAttribute("src");
    sharedCamVideo.load();
  }
}

/* ---------- Real-Time 2-Way RELAY 16kHz PCM Streaming (Send + Receive) ---------- */
let micStream = null;
let micCtx = null;
let recorderNode = null;
let sampleAccum = [];
let playCtx = null;
let nextPlayAt = 0;

export function unlockRelayAudioOut() {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!playCtx) playCtx = new Ctx();
  if (playCtx.state === "suspended") playCtx.resume().catch(() => {});
  nextPlayAt = Math.max(nextPlayAt, playCtx.currentTime);
}

export function playIncomingPcm16k(rawBuf) {
  if (!rawBuf || rawBuf.byteLength < 2) return;
  unlockRelayAudioOut();
  const samples = Math.floor(rawBuf.byteLength / 2);
  const view = new DataView(rawBuf);
  const audioBuf = playCtx.createBuffer(1, samples, 16000);
  const ch = audioBuf.getChannelData(0);
  for (let i = 0; i < samples; i++) {
    ch[i] = view.getInt16(i * 2, true) / 32768.0;
  }
  const src = playCtx.createBufferSource();
  src.buffer = audioBuf;
  src.connect(playCtx.destination);
  const now = playCtx.currentTime;
  if (nextPlayAt < now) nextPlayAt = now + 0.02;
  src.start(nextPlayAt);
  nextPlayAt += audioBuf.duration;
}

export async function startLiveRelayMic(onChunk) {
  unlockRelayAudioOut();
  sampleAccum = [];
  micStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  const Ctx = window.AudioContext || window.webkitAudioContext;
  micCtx = new Ctx();
  const inputRate = micCtx.sampleRate || 48000;
  const ratio = inputRate / 16000;
  const src = micCtx.createMediaStreamSource(micStream);
  recorderNode = micCtx.createScriptProcessor(4096, 1, 1);
  recorderNode.onaudioprocess = (ev) => {
    const inp = ev.inputBuffer.getChannelData(0);
    const count = Math.floor(inp.length / ratio);
    for (let i = 0; i < count; i++) {
      const s = Math.max(-1, Math.min(1, inp[Math.floor(i * ratio)] || 0));
      sampleAccum.push(s < 0 ? Math.round(s * 0x8000) : Math.round(s * 0x7FFF));
    }
    // Emit live 3200-sample (6400-byte = 200ms) PCM frames immediately
    while (sampleAccum.length >= 3200) {
      const frame = sampleAccum.splice(0, 3200);
      const buf = new ArrayBuffer(6400);
      const view = new DataView(buf);
      for (let j = 0; j < 3200; j++) view.setInt16(j * 2, frame[j], true);
      onChunk(new Uint8Array(buf));
    }
  };
  src.connect(recorderNode);
  recorderNode.connect(micCtx.destination);
}

export async function stopLiveRelayMic(onChunk) {
  try { if (recorderNode) recorderNode.disconnect(); } catch (_) {}
  try { if (micCtx) await micCtx.close(); } catch (_) {}
  try { if (micStream) micStream.getTracks().forEach(t => t.stop()); } catch (_) {}
  recorderNode = null;
  micCtx = null;
  micStream = null;
  if (sampleAccum.length >= 160 && typeof onChunk === "function") {
    const n = Math.min(3200, sampleAccum.length);
    const buf = new ArrayBuffer(n * 2);
    const view = new DataView(buf);
    for (let j = 0; j < n; j++) view.setInt16(j * 2, sampleAccum[j], true);
    onChunk(new Uint8Array(buf));
  }
  sampleAccum = [];
}
