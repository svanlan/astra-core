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

/* ---------- Real RELAY Microphone Capture -> 16kHz Mono PCM WAV ---------- */
let micStream = null;
let audioCtx = null;
let recorderNode = null;
let pcmChunks = [];

function encodeWav16k(chunks, inputRate) {
  let total = 0;
  for (const c of chunks) total += c.length;
  const merged = new Float32Array(total);
  let off = 0;
  for (const c of chunks) { merged.set(c, off); off += c.length; }

  // Downsample to 16000 Hz mono int16
  const ratio = inputRate / 16000;
  const outLen = Math.max(1, Math.floor(merged.length / ratio));
  const buf = new ArrayBuffer(44 + outLen * 2);
  const view = new DataView(buf);
  const writeStr = (p, s) => { for (let i = 0; i < s.length; i++) view.setUint8(p + i, s.charCodeAt(i)); };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + outLen * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true);
  view.setUint32(28, 32000, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, outLen * 2, true);
  for (let i = 0; i < outLen; i++) {
    const sample = Math.max(-1, Math.min(1, merged[Math.floor(i * ratio)] || 0));
    view.setInt16(44 + i * 2, sample < 0 ? sample * 0x8000 : sample * 0x7FFF, true);
  }
  return new Uint8Array(buf);
}

export async function startRelayMic() {
  pcmChunks = [];
  micStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  const Ctx = window.AudioContext || window.webkitAudioContext;
  audioCtx = new Ctx();
  const src = audioCtx.createMediaStreamSource(micStream);
  recorderNode = audioCtx.createScriptProcessor(4096, 1, 1);
  recorderNode.onaudioprocess = (ev) => {
    pcmChunks.push(new Float32Array(ev.inputBuffer.getChannelData(0)));
  };
  src.connect(recorderNode);
  recorderNode.connect(audioCtx.destination);
}

export async function stopRelayMic() {
  const rate = audioCtx ? audioCtx.sampleRate : 48000;
  try { if (recorderNode) recorderNode.disconnect(); } catch (_) {}
  try { if (audioCtx) await audioCtx.close(); } catch (_) {}
  try { if (micStream) micStream.getTracks().forEach(t => t.stop()); } catch (_) {}
  recorderNode = null;
  audioCtx = null;
  micStream = null;
  if (!pcmChunks.length) return null;
  const wav = encodeWav16k(pcmChunks, rate);
  pcmChunks = [];
  return wav;
}
