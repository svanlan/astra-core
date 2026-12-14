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

/* ---------- Real-Time 2-Way RELAY 16kHz PCM Streaming (1:1 with RelayClient.cpp) ---------- */
let micStream = null;
let micCtx = null;
let recorderNode = null;
let silentGain = null;
let sampleAccum = [];
let playCtx = null;
let nextPlayAt = 0;

export function unlockRelayAudioOut() {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!playCtx) playCtx = new Ctx();
  if (playCtx.state === "suspended") playCtx.resume().catch(() => {});
  nextPlayAt = Math.max(nextPlayAt, playCtx.currentTime);
}

export function decodeBase64Pcm(b64) {
  if (!b64 || typeof b64 !== "string") return null;
  const bin = atob(b64);
  if (bin.length < 2) return null;
  const even = bin.length - (bin.length % 2);
  const bytes = new Uint8Array(even);
  for (let i = 0; i < even; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}

export function playIncomingPcm16k(pcmBytes) {
  if (!pcmBytes || pcmBytes.byteLength < 2) return;
  unlockRelayAudioOut();
  const samples = Math.floor(pcmBytes.byteLength / 2);
  const view = new DataView(pcmBytes.buffer, pcmBytes.byteOffset, samples * 2);
  const audioBuf = playCtx.createBuffer(1, samples, 16000);
  const ch = audioBuf.getChannelData(0);
  for (let i = 0; i < samples; i++) {
    ch[i] = view.getInt16(i * 2, true) / 32768.0;
  }
  const src = playCtx.createBufferSource();
  src.buffer = audioBuf;
  src.connect(playCtx.destination);
  const now = playCtx.currentTime;
  if (nextPlayAt < now || nextPlayAt - now > 0.6) nextPlayAt = now + 0.025;
  src.start(nextPlayAt);
  nextPlayAt += audioBuf.duration;
}

export async function startLiveRelayMic(onChunk) {
  unlockRelayAudioOut();
  sampleAccum = [];
  micStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  const Ctx = window.AudioContext || window.webkitAudioContext;
  micCtx = new Ctx();
  if (micCtx.state === "suspended") await micCtx.resume().catch(() => {});
  const inputRate = micCtx.sampleRate || 48000;
  const ratio = inputRate / 16000;
  const src = micCtx.createMediaStreamSource(micStream);
  recorderNode = micCtx.createScriptProcessor(2048, 1, 1);
  // Route through a 0-gain node so iPhone speaker never feeds back local mic audio
  silentGain = micCtx.createGain();
  silentGain.gain.value = 0;

  recorderNode.onaudioprocess = (ev) => {
    const inp = ev.inputBuffer.getChannelData(0);
    const outCount = Math.floor(inp.length / ratio);
    for (let i = 0; i < outCount; i++) {
      // Box-filter average across source window to prevent aliasing
      const start = Math.floor(i * ratio);
      const end = Math.min(inp.length, Math.max(start + 1, Math.floor((i + 1) * ratio)));
      let sum = 0;
      for (let k = start; k < end; k++) sum += inp[k];
      const s = Math.max(-1, Math.min(1, sum / (end - start)));
      sampleAccum.push(s < 0 ? Math.round(s * 0x8000) : Math.round(s * 0x7FFF));
    }
    // Keep buffer real-time bounded (max 300ms = 4800 samples) & emit 100ms (1600 samples = 3200 bytes) frames like RelayClient.cpp
    if (sampleAccum.length > 4800) sampleAccum = sampleAccum.slice(-3200);
    while (sampleAccum.length >= 1600) {
      const frame = sampleAccum.splice(0, 1600);
      const buf = new ArrayBuffer(3200);
      const view = new DataView(buf);
      for (let j = 0; j < 1600; j++) view.setInt16(j * 2, frame[j], true);
      onChunk(new Uint8Array(buf));
    }
  };
  src.connect(recorderNode);
  recorderNode.connect(silentGain);
  silentGain.connect(micCtx.destination);
}

export async function stopLiveRelayMic(onChunk) {
  try { if (recorderNode) recorderNode.disconnect(); } catch (_) {}
  try { if (silentGain) silentGain.disconnect(); } catch (_) {}
  try { if (micCtx) await micCtx.close(); } catch (_) {}
  try { if (micStream) micStream.getTracks().forEach(t => t.stop()); } catch (_) {}
  recorderNode = null;
  silentGain = null;
  micCtx = null;
  micStream = null;
  if (sampleAccum.length >= 160 && typeof onChunk === "function") {
    const n = Math.min(1600, sampleAccum.length);
    const buf = new ArrayBuffer(n * 2);
    const view = new DataView(buf);
    for (let j = 0; j < n; j++) view.setInt16(j * 2, sampleAccum[j], true);
    onChunk(new Uint8Array(buf));
  }
  sampleAccum = [];
}

/* ---------- 16kHz Mono PCM WAV Voice Note Recorder (VANGUARD -> Jensen Reply) ---------- */
let vnStream = null;
let vnCtx = null;
let vnNode = null;
let vnGain = null;
let vnChunks = [];
let vnSampleRate = 48000;

export async function startVoiceNoteMic() {
  await stopVoiceNoteWav(true);
  vnStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
  const Ctx = window.AudioContext || window.webkitAudioContext;
  vnCtx = new Ctx();
  if (vnCtx.state === "suspended") await vnCtx.resume();
  vnSampleRate = vnCtx.sampleRate || 48000;
  vnChunks = [];
  const src = vnCtx.createMediaStreamSource(vnStream);
  vnNode = vnCtx.createScriptProcessor(4096, 1, 1);
  vnGain = vnCtx.createGain();
  vnGain.gain.value = 0;
  vnNode.onaudioprocess = (ev) => {
    vnChunks.push(new Float32Array(ev.inputBuffer.getChannelData(0)));
  };
  src.connect(vnNode);
  vnNode.connect(vnGain);
  vnGain.connect(vnCtx.destination);
}

export async function stopVoiceNoteWav(discard = false) {
  try { if (vnNode) vnNode.disconnect(); } catch (_) {}
  try { if (vnGain) vnGain.disconnect(); } catch (_) {}
  try { if (vnCtx) await vnCtx.close(); } catch (_) {}
  try { if (vnStream) vnStream.getTracks().forEach(t => t.stop()); } catch (_) {}
  vnNode = null; vnGain = null; vnCtx = null; vnStream = null;
  const chunks = vnChunks.slice();
  vnChunks = [];
  if (discard || !chunks.length) return null;
  const ratio = vnSampleRate / 16000;
  let total = 0;
  for (const c of chunks) total += c.length;
  const outLen = Math.max(1, Math.floor(total / ratio));
  const pcm = new Int16Array(outLen);
  let srcOff = 0, ci = 0;
  const at = (pos) => {
    const idx = Math.floor(pos);
    while (ci < chunks.length && srcOff + chunks[ci].length <= idx) { srcOff += chunks[ci].length; ci++; }
    return ci < chunks.length ? (chunks[ci][idx - srcOff] || 0) : 0;
  };
  for (let i = 0; i < outLen; i++) {
    const s = Math.max(-1, Math.min(1, at(i * ratio)));
    pcm[i] = s < 0 ? s * 32768 : s * 32767;
  }
  const buf = new ArrayBuffer(44 + pcm.byteLength);
  const view = new DataView(buf);
  const ws = (o, s) => { for (let i = 0; i < s.length; i++) view.setUint8(o + i, s.charCodeAt(i)); };
  ws(0, "RIFF"); view.setUint32(4, 36 + pcm.byteLength, true); ws(8, "WAVE");
  ws(12, "fmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true); view.setUint32(28, 32000, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  ws(36, "data"); view.setUint32(40, pcm.byteLength, true);
  new Int16Array(buf, 44).set(pcm);
  const bytes = new Uint8Array(buf);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 8192) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
  return { b64: btoa(bin), durationMs: Math.round((outLen / 16000) * 1000) };
}
