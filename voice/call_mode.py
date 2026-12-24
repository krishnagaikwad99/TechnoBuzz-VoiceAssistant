"""Hands-free two-way call. The browser detects when the customer starts and stops
speaking, sends that audio to Python, plays the reply and then listens again."""
import base64

import streamlit as st

_HTML = """
<div class="call">
  <button class="start">📞 Start call</button>
  <button class="skip" hidden>✋ Interrupt</button>
  <div class="status" aria-live="polite">Press Start call, then just talk.</div>
  <div class="meter"><i></i></div>
  <label><input type="checkbox" class="barge"> Interrupt by speaking (use headphones)</label>
</div>
"""

_CSS = """
.call{border:2px solid #e85d04;border-radius:14px;padding:14px;background:#fff;font-family:sans-serif;color:#14213d}
button{font:inherit;font-weight:600;border:0;border-radius:10px;padding:10px 18px;cursor:pointer;margin-right:8px}
.start{background:#e85d04;color:#fff}.start.live{background:#c1121f}.skip{background:#eef1f7;color:#14213d}
.status{margin:10px 0 6px;font-weight:600}
.meter{height:6px;background:#eef1f7;border-radius:3px;overflow:hidden;margin-bottom:8px}
.meter i{display:block;height:100%;width:0;background:#e85d04}
label{font-size:.85rem}
"""

_JS = """
const calls = new WeakMap();
const RATE = 16000;

function toWavBase64(chunks, inputRate) {
  const length = chunks.reduce((n, c) => n + c.length, 0);
  const all = new Float32Array(length);
  let at = 0;
  for (const c of chunks) { all.set(c, at); at += c.length; }
  const step = inputRate / RATE, count = Math.floor(length / step);
  const view = new DataView(new ArrayBuffer(44 + count * 2));
  const text = (pos, s) => [...s].forEach((ch, i) => view.setUint8(pos + i, ch.charCodeAt(0)));
  text(0, 'RIFF'); view.setUint32(4, 36 + count * 2, true); text(8, 'WAVEfmt ');
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, RATE, true); view.setUint32(28, RATE * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true); text(36, 'data'); view.setUint32(40, count * 2, true);
  for (let i = 0; i < count; i++) {
    const from = Math.floor(i * step), to = Math.max(from + 1, Math.floor((i + 1) * step));
    let sum = 0;
    for (let j = from; j < to; j++) sum += all[j];
    const v = Math.max(-1, Math.min(1, sum / (to - from)));
    view.setInt16(44 + i * 2, v * 32767, true);
  }
  const bytes = new Uint8Array(view.buffer);
  let binary = '';
  for (let i = 0; i < bytes.length; i += 32768) binary += String.fromCharCode(...bytes.subarray(i, i + 32768));
  return btoa(binary);
}

export default function (component) {
  const { parentElement, data, setTriggerValue } = component;
  const q = s => parentElement.querySelector(s);
  let call = calls.get(parentElement);
  if (!call) {
    call = { mode: 'off', played: 0, waiting: 0 };
    calls.set(parentElement, call);
  }
  call.send = setTriggerValue;

  const status = t => { q('.status').textContent = t; };
  const clearSpeech = () => { call.pre = []; call.speech = []; call.talking = false; call.loud = 0; call.quiet = 0; };

  const listen = () => {
    if (call.mode === 'off') return;
    clearTimeout(call.timer);
    call.mode = 'listening';
    q('.skip').hidden = true;
    clearSpeech();
    status('🎙️ Listening... speak now');
  };
  const wait = label => {
    call.mode = 'thinking';
    status(label);
    clearTimeout(call.timer);
    call.timer = setTimeout(listen, 90000);  // never stay stuck
  };
  const stopPlaying = () => {
    if (!call.source) return;
    call.source.onended = null;
    call.source.stop();
    call.source = null;
  };
  const hangUp = () => {
    call.mode = 'off';
    clearTimeout(call.timer);
    stopPlaying();
    call.stream?.getTracks().forEach(t => t.stop());
    call.context?.close();
    call.stream = call.context = call.processor = null;
    q('.start') && (q('.start').textContent = '📞 Start call', q('.start').classList.remove('live'), q('.skip').hidden = true);
    q('.status') && status('Call ended.');
  };

  const play = async base64 => {
    stopPlaying();
    try {
      const bytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0));
      const buffer = await call.context.decodeAudioData(bytes.buffer);
      if (call.mode === 'off') return;
      call.source = call.context.createBufferSource();
      call.source.buffer = buffer;
      call.source.connect(call.context.destination);
      call.source.onended = () => { call.source = null; setTimeout(listen, 300); };
      call.mode = 'speaking';
      clearTimeout(call.timer);
      clearSpeech();
      q('.skip').hidden = false;
      status('🔊 Assistant is speaking...');
      call.source.start();
    } catch (e) { listen(); }
  };

  const onAudio = event => {
    const samples = new Float32Array(event.inputBuffer.getChannelData(0));
    let sum = 0;
    for (const v of samples) sum += v * v;
    const level = Math.sqrt(sum / samples.length);
    q('.meter i').style.width = Math.min(100, level * 600) + '%';
    const barge = call.mode === 'speaking' && q('.barge').checked;
    if (call.mode !== 'listening' && !barge) return;

    const seconds = samples.length / call.context.sampleRate;
    const threshold = Math.min(0.08, Math.max(barge ? 0.05 : 0.015, call.noise * 3));
    const loud = level > threshold;
    if (!call.talking) {
      call.pre.push(samples);
      if (call.pre.length > 8) call.pre.shift();  // keep the first syllable
      call.loud = loud ? call.loud + seconds : 0;
      if (!loud && !barge) call.noise = call.noise * 0.95 + level * 0.05;
      if (call.loud < (barge ? 0.3 : 0.15)) return;
      if (barge) { stopPlaying(); q('.skip').hidden = true; call.mode = 'listening'; }
      call.talking = true;
      call.speech = [...call.pre];
      status('🗣️ I can hear you...');
      return;
    }
    call.speech.push(samples);
    call.quiet = loud ? 0 : call.quiet + seconds;
    const total = call.speech.reduce((n, c) => n + c.length, 0) / call.context.sampleRate;
    if (call.quiet < 1.3 && total < 30) return;
    const audio = toWavBase64(call.speech, call.context.sampleRate);
    clearSpeech();
    call.waiting = Date.now();
    wait('⏳ Thinking...');
    call.send('utterance', { id: call.waiting, audio });
  };

  q('.start').onclick = async () => {
    if (call.mode !== 'off') return hangUp();
    try {
      call.stream = await navigator.mediaDevices.getUserMedia(
        { audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      call.context = new (window.AudioContext || window.webkitAudioContext)();
      await call.context.resume();
    } catch (e) {
      status('Microphone is blocked or missing. Allow it from the address bar and try again.');
      return;
    }
    call.noise = 0.005;
    const input = call.context.createMediaStreamSource(call.stream);
    call.processor = call.context.createScriptProcessor(2048, 1, 1);
    call.processor.onaudioprocess = onAudio;
    input.connect(call.processor);
    call.processor.connect(call.context.destination);
    q('.start').textContent = '⏹️ End call';
    q('.start').classList.add('live');
    call.waiting = Date.now();
    wait('Connecting...');
    call.send('utterance', { id: call.waiting, audio: '' });  // ask for the greeting
  };
  q('.skip').onclick = () => { stopPlaying(); listen(); };

  // Python has answered the last thing we sent.
  if (call.mode !== 'off' && data && data.handled === call.waiting && call.played !== data.handled) {
    call.played = data.handled;
    if (data.audio) play(data.audio); else listen();
  }

  return () => setTimeout(() => { if (!parentElement.isConnected) hangUp(); }, 200);
}
"""

_component = st.components.v2.component("technobuzz_call", html=_HTML, css=_CSS, js=_JS)


def call_widget(key: str, handled: int, audio: bytes | None):
    """Returns {"id":..., "audio": base64 WAV} when the customer finishes speaking."""
    encoded = base64.b64encode(audio).decode() if audio else ""
    result = _component(key=key, data={"handled": handled, "audio": encoded},
                        on_utterance_change=lambda: None)
    return result.utterance
