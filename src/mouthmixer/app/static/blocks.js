"use strict";
// MouthMixer Blocks: one screen to build a song from blocks. Record each part (or each drum) with your mouth over a
// reference song, edit it on a grid, move / duplicate blocks; everything plays live, no "build" step.
// Project: rows (one sound each: a drum, or an instrument), patterns (the notes, in beats; raw timing kept and a
// "tidy" amount pulls it to the grid), blocks (a pattern placed on a row at a bar; copies share their pattern
// until "make unique"). A block that starts later plays over the one under it (fills over a groove).

const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const uid = () => Math.random().toString(36).slice(2, 9);
const api = async (url, opt = {}) => { const r = await fetch(url, opt); if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (e) {} throw new Error(m); } return r; };
const toast = (m, ms = 2600) => { const t = $("#toast"); t.textContent = m; t.style.display = "block"; clearTimeout(toast.h); toast.h = setTimeout(() => t.style.display = "none", ms); };
const SCALES = { minor: [0, 2, 3, 5, 7, 8, 10], major: [0, 2, 4, 5, 7, 9, 11] };
const NOTE = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"];
const HUE = { drum: 18, keys: 210, bass: 280, horns: 40, winds: 160, strings: 340, guitar: 100, synth: 190, voice: 300, mallets: 60 };
let HDW = 290;
const VIEW = Object.assign({ hdw: 290, rowh: 34, fs: 13, edh: 280 }, (() => { try { return JSON.parse(localStorage.getItem("blocks-view") || "{}"); } catch (e) { return {}; } })());
function applyView(keep) {
  const st = document.documentElement.style; HDW = VIEW.hdw;
  st.setProperty("--hdw", VIEW.hdw + "px"); st.setProperty("--rowh", VIEW.rowh + "px"); st.setProperty("--fs", VIEW.fs + "px"); st.setProperty("--edh", VIEW.edh + "px");
  if (keep) try { localStorage.setItem("blocks-view", JSON.stringify(VIEW)); } catch (e) {}
}
applyView();
let CONTENTS = {};  // what the reference's main parts probably hold

let S = null;          // sounds catalogue
let REFS = [];         // reference songs
let P = null;          // the project
let sel = { block: null, row: null };
const SEL = new Set();  // every selected block (sel.block is the one shown in the editor)
let CLIP = null;        // copied blocks: [{row, pattern, dbar}]
const selected = () => P.blocks.filter(b => SEL.has(b.id) || b.id === sel.block);
function dupGroup(list, offsetBars) {  // linked copies of these blocks, shifted; the copies become the selection
  const made = list.map(b => ({ id: uid(), row: b.row, pattern: b.pattern, bar: b.bar + offsetBars }));
  P.blocks.push(...made); SEL.clear(); made.forEach(b => SEL.add(b.id)); sel.block = made[0] ? made[0].id : null; return made;
}
const span = list => [Math.min(...list.map(b => b.bar)), Math.max(...list.map(b => b.bar + pat(b.pattern).bars))];
let zoom = 46;         // px per bar
const hist = { undo: [], redo: [] };

// ------------------------------------------------------------------ project helpers
const spb = () => 60 / P.bpm;
const bar = () => 4 * spb();
const pat = id => P.patterns.find(p => p.id === id);
const row = id => P.rows.find(r => r.id === id);
const refOf = () => P.ref && REFS.find(r => r.slug === P.ref.slug);
const instr = id => S.instruments.find(i => i.id === id);
const family = r => r.kind === "drum" ? "drum" : r.kind === "audio" ? "voice" : (instr(r.sound) || {}).family || "keys";
function normGain(b, layer) {  // to a standard peak: 0.9 for a hard hit, a softer layer proportionally under it
  let pk = 0; for (let c = 0; c < b.numberOfChannels; c++) { const d = b.getChannelData(c); for (let i = 0; i < d.length; i += 4) pk = Math.max(pk, Math.abs(d[i])); }
  const want = 0.9 * Math.pow(layer / 110, 0.8);
  return pk > 1e-4 ? Math.min(16, want / pk) : 1;
}
// Your parts' finishing stage: a finished song is mastered loud; raw parts next to it sound small. Gentle glue
// compression, then makeup gain into a limiter (fast, high ratio, just under full scale) so peaks never distort.
function finishBus(ctx, out) {
  const input = ctx.createGain(), glue = ctx.createDynamicsCompressor(), make = ctx.createGain(), lim = ctx.createDynamicsCompressor();
  glue.threshold.value = -16; glue.ratio.value = 2; glue.attack.value = 0.02; glue.release.value = 0.25; glue.knee.value = 10;
  make.gain.value = Math.pow(10, 2 / 20);  // gentle: a full band of your parts already sits near a mastered song
  lim.threshold.value = -1.5; lim.ratio.value = 20; lim.attack.value = 0.002; lim.release.value = 0.1; lim.knee.value = 0;
  input.connect(glue); glue.connect(make); make.connect(lim); lim.connect(out);
  return { input };
}
// A vocal take's level evened out on playback (whatever the mic level was): its loud moments to about -14 dBFS,
// at most +24 dB, never over -1 dBFS peak. Worked out once per take; the recording itself is untouched.
const TAKE_GAIN = new WeakMap();
function takeGain(b) {
  if (TAKE_GAIN.has(b)) return TAKE_GAIN.get(b);
  const d = b.getChannelData(0), hop = Math.round(b.sampleRate * 0.05), rms = []; let pk = 0;
  for (let i = 0; i + hop <= d.length; i += hop) { let e = 0; for (let k = i; k < i + hop; k += 2) { e += d[k] * d[k]; pk = Math.max(pk, Math.abs(d[k])); } rms.push(Math.sqrt(e / (hop / 2))); }
  rms.sort((x, y) => x - y); const loud = rms[Math.floor(rms.length * 0.95)] || 0;
  const g = loud > 1e-5 ? Math.min(Math.pow(10, 24 / 20), Math.pow(10, -16 / 20) / loud, pk > 0 ? Math.pow(10, -1 / 20) / pk : 1) : 1;
  TAKE_GAIN.set(b, g); return g;
}
// Hi-hats: a note's length is how open it is. Short = closed; longer = the open hat, choked after that length (like
// closing the pedal); a new hat hit cuts off a ringing one, as on a real hi-hat.
const HATS = new Set([42, 44, 46]);
const isHat = r => r && r.kind === "drum" && HATS.has(r.drum);
const OPEN_FROM = 0.3;  // beats: from here up a hat note plays open
const FX0 = { lowcut: true, presence: 3, smooth: 0.5, reverb: 0.18, echo: 0.1 };  // a vocal's sound: simple and kind

// A vocal's sound, live: low cut (rumble, mic thumps) -> presence (clearer, forward) -> smooth (compression: quiet and
// loud words even) -> a little room (reverb) and a tempo echo. Works in the live context and in WAV export.
const IRS = new WeakMap();
function roomIR(ctx) {
  if (IRS.has(ctx)) return IRS.get(ctx);
  const n = Math.round(ctx.sampleRate * 1.8), b = ctx.createBuffer(2, n, ctx.sampleRate);
  for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 3.2) * (i < 600 ? i / 600 : 1); }
  IRS.set(ctx, b); return b;
}
function vocalChain(ctx, out) {
  const N = { input: ctx.createGain(), hp: ctx.createBiquadFilter(), pres: ctx.createBiquadFilter(), air: ctx.createBiquadFilter(),
    comp: ctx.createDynamicsCompressor(), make: ctx.createGain(), rev: ctx.createConvolver(), revG: ctx.createGain(),
    dl: ctx.createDelay(2), dlF: ctx.createBiquadFilter(), fb: ctx.createGain(), echoG: ctx.createGain() };
  N.hp.type = "highpass"; N.hp.Q.value = 0.7; N.pres.type = "peaking"; N.pres.frequency.value = 3200; N.pres.Q.value = 0.9;
  N.air.type = "highshelf"; N.air.frequency.value = 9000; N.comp.attack.value = 0.006; N.comp.release.value = 0.16; N.comp.knee.value = 8;
  N.rev.buffer = roomIR(ctx); N.dlF.type = "lowpass"; N.dlF.frequency.value = 3500;
  N.input.connect(N.hp); N.hp.connect(N.pres); N.pres.connect(N.air); N.air.connect(N.comp); N.comp.connect(N.make); N.make.connect(out);
  N.make.connect(N.rev); N.rev.connect(N.revG); N.revG.connect(out);
  N.make.connect(N.echoG); N.echoG.connect(N.dl); N.dl.connect(N.dlF); N.dlF.connect(N.fb); N.fb.connect(N.dl); N.dlF.connect(out);
  N.set = fx => {
    fx = Object.assign({}, FX0, fx || {});
    N.hp.frequency.value = fx.lowcut ? 110 : 20; N.pres.gain.value = fx.presence; N.air.gain.value = fx.presence * 0.6;
    const c = fx.smooth; N.comp.threshold.value = -14 - 20 * c; N.comp.ratio.value = 1.5 + 5 * c; N.make.gain.value = Math.pow(10, c * 8 / 20);
    N.revG.gain.value = fx.reverb * 1.2; N.echoG.gain.value = fx.echo; N.fb.gain.value = 0.3; N.dl.delayTime.value = Math.min(1.9, 0.75 * spb());
  };
  return N;
}
const uses = pid => P.blocks.filter(b => b.pattern === pid).length;
function tidyNotes(p) {  // the notes as played: raw timing pulled toward the grid by the tidy amount
  const t = p.tidy ?? 0.7, g = p.grid || 0.25;
  return (p.notes || []).filter(n => Array.isArray(n) && isFinite(n[0])).map(n => { const b = n[0] + t * (Math.round(n[0] / g) * g - n[0]); return [Math.max(0, b), n[1], n[2], n[3]]; });
}
function blank(name, ref) {
  const r = ref && REFS.find(x => x.slug === ref);
  return { name, bpm: r ? r.bpm : 120, tonic: 7, mode: "minor", bars: 64, snapKey: true,
    ref: r ? { slug: r.slug, offsetBars: 0, nudgeMs: 0, stems: {} } : null,
    sections: r && r.slug === "pull-the-trigger" ? [["Intro", 0], ["Verse 1", 8], ["Chorus 1", 24], ["Verse 2", 40], ["Chorus 2", 56],
      ["Keys solo", 72], ["Bridge", 80], ["Chorus 3", 96], ["Outro", 112]].map(([n, b]) => ({ name: n, bar: b })) : [{ name: "Start", bar: 0 }],
    rows: [], patterns: [], blocks: [], version: 1 };
}
function change(fn, keepRedo) {  // every edit goes through here: undo point, redraw, live engine refresh, autosave
  if (Find.preview) clearPreview(true);
  hist.undo.push(JSON.stringify(P)); if (hist.undo.length > 100) hist.undo.shift();
  if (!keepRedo) hist.redo = [];
  fn(); after();
}
function after() { Eng.rebuild(); drawAll(); save(); loadContents(); }
async function loadContents() {  // what the reference's main parts probably hold (worked out once per song, cached)
  if (!P || !P.ref || loadContents.slug === P.ref.slug) return; loadContents.slug = P.ref.slug; CONTENTS = {};
  try { CONTENTS = (await (await api(`/api/blocks/ref/${P.ref.slug}/contents`)).json()).contents; drawTimeline(); } catch (e) {}
}
let saveT = null, dirty = false;
function withoutPreview() {
  return Object.assign({}, P, { rows: P.rows.filter(r => !r.temp), patterns: P.patterns.filter(p => !p.temp), blocks: P.blocks.filter(b => !b.temp) });
}
function keepLocal() {  // a copy in this window after every change: survives MouthMixer closing or crashing
  try { localStorage.setItem("blocks-local-" + P.name, JSON.stringify(withoutPreview())); } catch (e) {}
}
function save() {
  P.savedAt = Date.now(); keepLocal(); dirty = true;
  $("#saved").textContent = "saving…"; $("#saved").style.color = ""; clearTimeout(saveT);
  saveT = setTimeout(async function trySave() {
    try {
      await api(`/api/blocks/projects/${encodeURIComponent(P.name)}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(withoutPreview()) });
      dirty = false; $("#saved").textContent = "saved"; $("#saved").style.color = "";
    } catch (e) {
      $("#saved").textContent = "NOT SAVED to disk (MouthMixer not answering): your work is kept in this window, retrying…"; $("#saved").style.color = "var(--rec)";
      saveT = setTimeout(trySave, 5000);
    }
  }, 900);
}
addEventListener("beforeunload", e => { if (dirty || Rec.pending.length) { e.preventDefault(); e.returnValue = ""; } });
function undo() { if (!hist.undo.length) return; hist.redo.push(JSON.stringify(P)); P = JSON.parse(hist.undo.pop()); fixSel(); after(); }
function redo() { if (!hist.redo.length) return; hist.undo.push(JSON.stringify(P)); P = JSON.parse(hist.redo.pop()); fixSel(); after(); }
function fixSel() { NSEL.clear(); for (const id of [...SEL]) if (!P.blocks.find(b => b.id === id)) SEL.delete(id); if (sel.block && !P.blocks.find(b => b.id === sel.block)) sel.block = null; if (sel.row && !row(sel.row)) sel.row = null; }

// ------------------------------------------------------------------ audio engine
const Eng = {
  ctx: null, master: null, rowGain: {}, refGain: {}, buf: {}, refBuf: {}, abuf: {}, fx: {}, events: [], live: new Set(), refLive: [],
  playing: false, nextBeat: 0, nextTime: 0, segs: [], timer: null, cursor: 0, loop: { on: false, a: 0, b: 16 },
  met: false, countIn: true, rec: null,
  async init() {
    if (this.ctx) { if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {}); return; }
    this.ctx = new AudioContext({ latencyHint: "interactive" });
    this.master = this.ctx.createGain(); this.master.connect(this.ctx.destination);
    this.mine = finishBus(this.ctx, this.master);  // your parts -> glue + loudness -> out
    this.myBus = this.ctx.createGain(); this.myBus.connect(this.mine.input);      // "Your parts" volume
    this.refBus = this.ctx.createGain(); this.refBus.connect(this.master);        // "Original" volume
  },
  gainFor(id, map) { if (!map[id]) { const g = this.ctx.createGain(); g.connect(map === this.rowGain ? this.myBus : this.refBus); map[id] = g; } return map[id]; },
  sampleKey(sound, pitch, vel) { return `${sound}|${pitch}|${vel >= 88 ? 110 : 64}`; },
  sampleFor(r, n) {  // which rendered note to play for this note: in the instrument's range, an octave shift if needed
    if (r.kind === "drum") return { sound: r.sound, pitch: isHat(r) ? (n[1] >= OPEN_FROM ? 46 : 42) : r.drum, rate: 1 };
    const i = instr(r.sound) || { low: 21, high: 108 }; let p = Math.round(n[2]), q = p;
    while (q < i.low) q += 12; while (q > i.high) q -= 12;
    return { sound: r.sound, pitch: q, rate: Math.pow(2, (p - q) / 12) };
  },
  load(sound, pitch, vel) {
    const k = this.sampleKey(sound, pitch, vel);
    if (!this.buf[k]) this.buf[k] = fetch(`/api/blocks/sample?sound=${encodeURIComponent(sound)}&pitch=${pitch}&vel=${vel >= 88 ? 110 : 64}`)
      .then(r => r.arrayBuffer()).then(a => this.ctx.decodeAudioData(a)).then(b => { b.norm = normGain(b, vel >= 88 ? 110 : 64); return (this.buf[k] = b); })
      .catch(() => (delete this.buf[k], null));
    return this.buf[k];
  },
  rebuild() {  // all notes of the song as one sorted event list (cheap; done after every edit)
    if (!this.ctx) return;
    const solo = P.rows.some(r => r.solo);
    const ev = [];
    for (const r of P.rows) {
      const g = this.gainFor(r.id, this.rowGain);
      g.gain.value = (r.mute || (solo && !r.solo)) ? 0 : (r.vol ?? 0.8);
      if (r.kind === "audio") {  // a vocal: each block plays its take's audio over the bars it's heard
        if (!this.fx[r.id]) this.fx[r.id] = vocalChain(this.ctx, g);
        this.fx[r.id].set(r.fx);
        for (const e of audioRuns(r)) { ev.push(e); this.loadAudio(e.id); }
        continue;
      }
      for (const [bStart, from, to, p] of expanded(r)) for (const n of tidyNotes(p)) {
        const t = bStart * 4 + n[0], tq = Math.round(t * 4) / 4;  // a hit a hair early still belongs to its bar
        if (tq < from * 4 || tq >= to * 4) continue;
        ev.push({ beat: t, len: r.kind === "drum" ? (isHat(r) && n[1] >= OPEN_FROM ? n[1] : 0) : n[1], n, r: r.id, hat: isHat(r) });
        const s = this.sampleFor(r, n); this.load(s.sound, s.pitch, n[3]);
      }
    }
    ev.sort((a, b) => a.beat - b.beat); this.events = ev;
    this.myBus.gain.value = P.myVol ?? 1; this.refBus.gain.value = P.refVol ?? 1;
    const ref = refOf();
    if (ref) for (const st of ref.stems) { const o = P.ref.stems[st.id]; const g = this.gainFor(st.id, this.refGain); g.gain.value = o && o.on ? (o.vol ?? 0.8) : 0; }
    const end = Math.max(16, ...P.blocks.map(b => b.bar + (pat(b.pattern) || { bars: 0 }).bars),
      ref && ref.bars ? ref.bars + (P.ref.offsetBars || 0) - 8 : 0);  // never shorter than the original (it stopped mid-song)
    if (end + 8 > P.bars) P.bars = Math.ceil((end + 8) / 8) * 8;
  },
  loadAudio(id) {
    if (!this.abuf[id]) this.abuf[id] = fetch(`/api/blocks/audio/${id}`).then(r => r.arrayBuffer()).then(a => this.ctx.decodeAudioData(a))
      .then(b => { this.abuf[id] = b; drawTimeline(); return b; }).catch(() => (delete this.abuf[id], null));
    return this.abuf[id];
  },
  playAudio(e, when, skip, ctx = this.ctx, dest = null) {  // a vocal run from `skip` seconds in; stops at the loop's end
    const b = this.abuf[e.id]; if (!b || b.then) return;
    let off = e.off + skip, dur = e.dur - skip;
    if (ctx === this.ctx && this.loop.on) { const startBeat = e.beat + skip / spb(); if (startBeat < this.loop.b) dur = Math.min(dur, (this.loop.b - startBeat) * spb()); }
    if (off < 0) { when -= off; dur += off; off = 0; }
    if (dur <= 0.01 || off >= b.duration) return;
    const src = ctx.createBufferSource(), g = ctx.createGain(); src.buffer = b;
    const lv = takeGain(b);
    g.gain.setValueAtTime(0, when); g.gain.linearRampToValueAtTime(lv, when + 0.006);
    g.gain.setValueAtTime(lv, when + Math.max(0.006, dur - 0.012)); g.gain.linearRampToValueAtTime(0, when + dur);
    src.connect(g); g.connect(dest || this.fx[e.r].input); src.start(when, off, dur + 0.01);
    if (ctx === this.ctx) { this.live.add(src); src.onended = () => this.live.delete(src); }
  },
  audioFrom(beat, when) {  // vocals already under way at this beat (play from the middle of a block, or a loop restart)
    for (const e of this.events) if (e.audio && e.beat < beat - 1e-6 && beat < e.beat + e.dur / spb()) this.playAudio(e, when, (beat - e.beat) * spb());
  },
  async loadRefStem(id) {
    const ref = refOf(); if (!ref || this.refBuf[id]) return this.refBuf[id];
    const [kind, name] = id.split("/");
    this.refBuf[id] = fetch(`/api/blocks/ref/${ref.slug}/${kind}/${encodeURIComponent(name)}`).then(r => r.arrayBuffer())
      .then(a => this.ctx.decodeAudioData(a)).then(b => (this.refBuf[id] = b)).catch(() => (delete this.refBuf[id], null));
    return this.refBuf[id];
  },
  refTime(beat) { const ref = refOf(); return ref.downbeat_s + (beat / 4 - (P.ref.offsetBars || 0)) * bar() + (P.ref.nudgeMs || 0) / 1000; },
  startRef(at, beat, untilBeat) {  // the reference's parts from this beat, at context time `at`
    const ref = refOf(); if (!ref) return;
    for (const st of ref.stems) {
      const o = P.ref.stems[st.id]; if (!o || !o.on) continue;
      const b = this.refBuf[st.id]; if (!b || b.then) continue;
      let off = this.refTime(beat), when = at;
      if (off < 0) { when -= off; off = 0; } if (off >= b.duration) continue;
      const s = this.ctx.createBufferSource(); s.buffer = b; s.connect(this.refGain[st.id]);
      const dur = untilBeat != null ? (untilBeat - beat) * spb() : undefined;
      s.start(when, off, dur); this.refLive.push(s);
    }
  },
  play(fromBeat, opts = {}) {
    this.stop(); this.playing = true;
    const t0 = this.ctx.currentTime + 0.08 + (opts.countIn ? bar() : 0);
    if (opts.countIn) for (let k = 0; k < 4; k++) this.click(t0 - bar() + k * spb(), k === 0, 0.5);
    this.nextBeat = fromBeat; this.nextTime = t0; this.segs = [{ t: t0, beat: fromBeat, pass: 0 }];
    this.startRef(t0, fromBeat, this.loop.on && fromBeat < this.loop.b ? this.loop.b : null);
    this.audioFrom(fromBeat, t0);
    this.timer = setInterval(() => this.tick(), 25); this.tick();
    $("#playBtn").textContent = "■ Stop"; $("#playBtn").classList.add("on");
  },
  stop() {
    clearInterval(this.timer); this.timer = null;
    for (const s of this.live) try { s.stop(); } catch (e) {} this.live.clear();
    for (const s of this.refLive) try { s.stop(); } catch (e) {} this.refLive = [];
    if (this.playing) this.cursor = this.beatNow();
    this.playing = false; $("#playBtn").textContent = "▶ Play"; $("#playBtn").classList.remove("on");
  },
  beatNow() {  // the song beat playing right now
    if (!this.playing) return this.cursor;
    const t = this.ctx.currentTime; let s = this.segs[0];
    for (const x of this.segs) if (x.t <= t) s = x;
    return Math.max(0, s.beat + (t - s.t) / spb());
  },
  beatAt(t) { let s = this.segs[0]; for (const x of this.segs) if (x.t <= t) s = x; return { beat: s.beat + (t - s.t) / spb(), pass: s.pass }; },
  tick() {
    const ahead = this.ctx.currentTime + 0.18, step = 0.25;
    while (this.nextTime < ahead) {
      const b0 = this.nextBeat, b1 = b0 + step;
      if (this.met && Math.abs(b0 - Math.round(b0)) < 1e-6) this.click(this.nextTime, Math.round(b0) % 4 === 0, 0.25);
      for (const e of this.events) { if (e.beat >= b1) break; if (e.beat >= b0) this.note(e, this.nextTime + (e.beat - b0) * spb()); }
      this.nextBeat = b1; this.nextTime += step * spb();
      if (this.loop.on && this.nextBeat >= this.loop.b - 1e-6 && b0 < this.loop.b) {
        this.nextBeat = this.loop.a;
        const pass = this.segs[this.segs.length - 1].pass + 1;
        this.segs.push({ t: this.nextTime, beat: this.loop.a, pass }); if (this.segs.length > 400) this.segs.splice(1, 1);
        this.startRef(this.nextTime, this.loop.a, this.loop.b);
        this.audioFrom(this.loop.a, this.nextTime);
      }
      if (!this.loop.on && this.nextBeat > P.bars * 4) { setTimeout(() => this.stop(), 50); break; }
    }
  },
  note(e, when) {
    const r = row(e.r); if (!r) return;
    if (e.audio) return this.playAudio(e, when, 0);
    const s = this.sampleFor(r, e.n), b = this.buf[this.sampleKey(s.sound, s.pitch, e.n[3])];
    if (!b || b.then) return;  // still loading (first play of a new sound)
    const src = this.ctx.createBufferSource(); src.buffer = b; src.playbackRate.value = s.rate;
    const g = this.ctx.createGain(); g.gain.value = (b.norm || 1) * Math.min(1.4, e.n[3] / (e.n[3] >= 88 ? 110 : 64));
    src.connect(g); g.connect(this.rowGain[r.id]);
    src.start(when);
    if (e.hat) {
      if (this.lastHat && this.lastHat.until > when) { const o = this.lastHat.g.gain; o.cancelScheduledValues(when); o.setValueAtTime(o.value, when); o.linearRampToValueAtTime(0.0001, when + 0.03); }
      this.lastHat = { g, until: e.len > 0 ? when + e.len * spb() + 0.06 : when + 0.3 };
    }
    if (e.len > 0) { const end = when + e.len * spb(); g.gain.setValueAtTime(g.gain.value, end); g.gain.linearRampToValueAtTime(0.0001, end + 0.07); src.stop(end + 0.09); }
    this.live.add(src); src.onended = () => this.live.delete(src);
  },
  click(when, hi, vol) {
    const o = this.ctx.createOscillator(), g = this.ctx.createGain(); o.frequency.value = hi ? 1600 : 1050;
    g.gain.setValueAtTime(vol, when); g.gain.exponentialRampToValueAtTime(0.001, when + 0.05);
    o.connect(g); g.connect(this.master); o.start(when); o.stop(when + 0.06);
  },
  preview(r, pitch) {
    const n = [0, isHat(r) ? 0.2 : 0.4, pitch, 100], s = this.sampleFor(r, n);
    Promise.resolve(this.load(s.sound, s.pitch, 100)).then(b => { if (!b) return; this.note({ r: r.id, n, len: 0.4 }, this.ctx.currentTime + 0.01); });
  },
};
function audioRuns(r) {  // a vocal row's heard stretches: one event per run of consecutive bars of one block
  const out = []; let run = null;
  const push = () => {
    if (!run) return; const p = run.p, id = (p.takes || [])[p.take ?? 0]; if (!id) return;
    out.push({ beat: run.from * 4, audio: true, r: r.id, id, off: (run.from - run.bs) * bar() + (p.nudgeMs || 0) / 1000, dur: (run.to - run.from) * bar(), len: 0 });
  };
  for (const [bs, from, to, p] of expanded(r)) {
    if (run && run.bs === bs && run.p === p && run.to === from) run.to = to; else { push(); run = { bs, from, to, p }; }
  }
  push(); return out;
}
function expanded(r) {  // [block start bar, from bar, to bar, pattern] per bar actually heard (later block wins)
  const bl = P.blocks.filter(b => b.row === r.id && pat(b.pattern)).sort((a, b) => a.bar - b.bar), out = [];
  bl.forEach((b, i) => {
    const p = pat(b.pattern), e = b.bar + p.bars;
    const later = bl.slice(i + 1).filter(y => y.bar < e).map(y => [y.bar, y.bar + pat(y.pattern).bars]);
    for (let k = b.bar; k < e; k++) if (!later.some(([a, z]) => a <= k && k < z)) out.push([b.bar, k, k + 1, p]);
  });
  return out;
}

// ------------------------------------------------------------------ recording
const Rec = {
  stream: null, node: null, chunks: [], latencyMs: null, pending: [],
  async upload(t, sr) {  // a vocal take to disk; if MouthMixer isn't answering it stays in the page (and plays) and goes later
    try { return (await (await api(`/api/blocks/audio?sr=${sr}`, { method: "POST", body: t.buffer })).json()).id; }
    catch (e) {
      const id = "local-" + uid(), b = Eng.ctx.createBuffer(1, t.length, sr); b.copyToChannel(t, 0); Eng.abuf[id] = b;
      this.pending.push({ id, t, sr }); setTimeout(() => this.retry(), 5000);
      toast("Couldn't save the vocal to disk yet: it's kept here and will be saved when MouthMixer answers.", 5000);
      return id;
    }
  },
  async retry() {
    for (const q of this.pending.slice()) {
      try {
        const id = (await (await api(`/api/blocks/audio?sr=${q.sr}`, { method: "POST", body: q.t.buffer })).json()).id;
        Eng.abuf[id] = Eng.abuf[q.id];
        for (const p of P.patterns) if (p.takes) p.takes = p.takes.map(x => x === q.id ? id : x);
        this.pending = this.pending.filter(x => x !== q); after();
      } catch (e) { setTimeout(() => this.retry(), 5000); return; }
    }
  },
  async arm() {
    if (this.stream) return;
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
    await Eng.ctx.audioWorklet.addModule("/static/capture-worklet.js");
    const src = Eng.ctx.createMediaStreamSource(this.stream);
    this.node = new AudioWorkletNode(Eng.ctx, "mm-capture", { channelCount: 1, channelCountMode: "explicit" });
    const sink = Eng.ctx.createGain(); sink.gain.value = 0; src.connect(this.node); this.node.connect(sink); sink.connect(Eng.ctx.destination);
    this.node.port.onmessage = e => {
      const d = e.data.d; let pk = 0; for (let i = 0; i < d.length; i += 16) pk = Math.max(pk, Math.abs(d[i]));
      $("#recmeter i").style.width = Math.min(100, pk * 140) + "%";
      if (this.on) this.chunks.push(e.data);
    };
  },
  latency() {
    if (this.latencyMs != null) return this.latencyMs;
    const c = Eng.ctx; return ((c.baseLatency || 0.01) + (c.outputLatency || 0.02)) * 1000 + 15;
  },
  async start() {
    const r = row(sel.row);
    if (!r) return toast("Pick a row to record into first: click its ● button.");
    await Eng.init(); await this.arm();
    this.chunks = []; this.on = true; this.target = r.id;
    const from = Eng.loop.on ? Eng.loop.a : Math.floor(Eng.cursor / 4) * 4;
    this.from = from;
    Eng.play(from, { countIn: Eng.countIn });
    $("#recBtn").classList.add("on");
  },
  async keepAudio(r, y, sr, t0) {  // a vocal: the recording itself, cut into one take per time round
    const lat = this.latency() / 1000, L = Eng.loop.on, spanB = L ? Eng.loop.b - Eng.loop.a : null;
    const segs = Eng.segs.filter(s => !L || s.beat === Eng.loop.a), takes = [];
    for (const sg of segs) {
      const i0 = Math.round((sg.t + lat - t0) * sr); if (i0 >= y.length) break;
      const n = L ? Math.round(spanB * spb() * sr) : y.length - Math.max(0, i0);
      const a = Math.max(0, i0), cut = y.slice(a, Math.min(y.length, a + n));
      if (cut.length < (L ? n * 0.6 : sr)) continue;  // a time round you stopped early in
      let e = 0; for (let k = 0; k < cut.length; k += 64) e += cut[k] * cut[k]; if (Math.sqrt(e / (cut.length / 64)) < 0.002) continue;  // silent
      const pad = new Float32Array(L ? n : cut.length); pad.set(cut, i0 < 0 ? -i0 : 0); takes.push(pad);
    }
    if (!takes.length) return toast("Nothing recorded. Is the mic on? (watch the green level bar)");
    toast("Saving your vocal…", 6000);
    const ids = [];
    for (const t of takes) ids.push(await this.upload(t, sr));
    const bars = L ? Math.max(1, Math.round(spanB / 4)) : Math.max(1, Math.ceil(takes[0].length / sr / bar()));
    const startBar = Math.floor((L ? Eng.loop.a : this.from) / 4);
    change(() => {
      let b = P.blocks.find(x => x.row === r.id && x.bar === startBar && pat(x.pattern).bars === bars), p;
      if (b) { p = pat(b.pattern); p.takes = ids; p.take = ids.length - 1; }
      else {
        p = { id: uid(), kind: "audio", name: `${r.name} ${P.patterns.filter(x => x.row === r.id).length + 1}`, row: r.id, bars, notes: [], takes: ids, take: ids.length - 1, nudgeMs: 0 };
        P.patterns.push(p); b = { id: uid(), row: r.id, pattern: p.id, bar: startBar }; P.blocks.push(b);
      }
      sel.block = b.id;
    });
    toast(`${ids.length} vocal take${ids.length > 1 ? "s" : ""} kept: playing the last one (pick another under Take, below).`, 4000);
  },
  async stop() {
    this.on = false; Eng.stop(); $("#recBtn").classList.remove("on");
    const ch = this.chunks; if (!ch.length) return;
    const sr = Eng.ctx.sampleRate, t0 = ch[0].t, tEnd = ch[ch.length - 1].t + ch[ch.length - 1].d.length / sr;
    const y = new Float32Array(Math.ceil((tEnd - t0) * sr) + 1);
    for (const c of ch) y.set(c.d, Math.round((c.t - t0) * sr));
    const r = row(this.target), mode = r.kind === "drum" ? "drum" : "pitch";
    if (r.kind === "audio") return this.keepAudio(r, y, sr, t0);
    toast("Turning your recording into notes…", 8000);
    let notes;
    try { notes = (await (await api(`/api/blocks/transcribe?mode=${mode}&sr=${sr}`, { method: "POST", body: y.buffer })).json()).notes; }
    catch (e) { return toast("Couldn't read the recording: " + e.message); }
    const lat = this.latency() / 1000, L = Eng.loop.on, a = L ? Eng.loop.a : this.from;
    const span = L ? Eng.loop.b - Eng.loop.a : null, takes = {};
    for (const n of notes) {
      let { beat, pass } = Eng.beatAt(t0 + n[0] - lat);
      if (beat < a - 0.3) continue;  // during the count-in
      let local = beat - a; if (L && (local < -0.3 || local >= span)) continue;
      // a hit a hair before the loop's first beat belongs to the next time round, not the end of this one
      if (L && local > span - 0.3 && Eng.segs.some(s => s.pass === pass + 1)) { pass += 1; local = 0; }
      local = Math.max(0, local);
      const key = L ? pass : 0;
      const hatLen = isHat(r) && n[2] ? Math.max(0.25, Math.round(n[2] / spb() * 4) / 4) : 0.25;
      const nn = mode === "drum" ? [local, isHat(r) ? hatLen : 0.25, r.drum, n[1]] : [local, n[1] / spb(), snapPitch(n[2]), n[3]];
      (takes[key] = takes[key] || []).push(nn);
    }
    const list = Object.keys(takes).sort((x, z) => x - z).map(k => takes[k]).filter(t => t.length);
    if (!list.length) return toast("No sounds found in that recording. Is the mic on? (watch the green level bar)");
    const bars = L ? Math.max(1, Math.round(span / 4)) : Math.max(1, Math.ceil((Math.max(...list[0].map(n => n[0] + 0.25))) / 4));
    change(() => {
      const startBar = Math.floor(a / 4);
      let b = P.blocks.find(x => x.row === r.id && x.bar === startBar && pat(x.pattern).bars === bars), p;
      if (b) { p = pat(b.pattern); p.takes = list; p.take = list.length - 1; p.notes = JSON.parse(JSON.stringify(list[list.length - 1])); }
      else {
        p = { id: uid(), name: `${r.name} ${P.patterns.filter(x => x.row === r.id).length + 1}`, row: r.id, bars, notes: JSON.parse(JSON.stringify(list[list.length - 1])),
          tidy: mode === "drum" ? 0.8 : 0.6, grid: 0.25, takes: list, take: list.length - 1 };
        P.patterns.push(p); b = { id: uid(), row: r.id, pattern: p.id, bar: startBar }; P.blocks.push(b);
      }
      sel.block = b.id;
    });
    toast(`${list.length} take${list.length > 1 ? "s" : ""} recorded: using the last one (switch takes in the editor below).`);
  },
};
function snapPitch(m) {
  if (!P.snapKey) return Math.round(m);
  const sc = SCALES[P.mode] || SCALES.minor; let best = Math.round(m), bd = 99;
  for (let p = Math.floor(m) - 2; p <= Math.ceil(m) + 2; p++) if (sc.includes(((p - P.tonic) % 12 + 12) % 12) && Math.abs(p - m) < bd) { bd = Math.abs(p - m); best = p; }
  return best;
}
async function syncTest(auto) {
  // Your total delay: the click goes out (through Bluetooth too, which Windows browsers don't report), you hear it, say
  // "ta", the mic brings it back. Clicks 0.75 s apart; the one delay (0-800 ms) that lines up most of your "ta"s with
  // the clicks wins (the old test looked only 0.4 s after each click and grabbed the previous "ta" when the delay was
  // big, which left recordings late).
  await Eng.init(); await Rec.arm();
  if (!confirm((auto ? "Before your first recording: a 10-second mic timing test, so your takes land exactly on the beat.\n\n" : "") +
    "Put your headphones on (the ones you record with). You'll hear 8 clicks: say \"ta\" on each one, right on the click.\n\nReady?")) return false;
  Rec.chunks = []; Rec.on = true;
  const gap = 0.75, t0 = Eng.ctx.currentTime + 0.6, clicks = [];
  for (let k = 0; k < 8; k++) { Eng.click(t0 + k * gap, k === 0, 0.5); clicks.push(t0 + k * gap); }
  await new Promise(r => setTimeout(r, (0.6 + 8 * gap + 1.0) * 1000));
  Rec.on = false;
  const ch = Rec.chunks, sr = Eng.ctx.sampleRate; if (!ch.length) { toast("No sound from the mic."); return false; }
  const s0 = ch[0].t, y = new Float32Array(Math.ceil((ch[ch.length - 1].t - s0) * sr) + 4096);
  for (const c of ch) y.set(c.d, Math.round((c.t - s0) * sr));
  const on = (await (await api(`/api/blocks/transcribe?mode=drum&sr=${sr}`, { method: "POST", body: y.buffer })).json()).notes.map(x => s0 + x[0]);
  let best = null;
  for (let d = 0; d <= 0.8; d += 0.005) {
    const hit = clicks.map(c => on.find(t => Math.abs(t - (c + d)) < 0.045)).filter(Boolean);
    if (!best || hit.length > best.n) best = { n: hit.length, d };
  }
  if (!best || best.n < 5) { toast(`Heard only ${best ? best.n : 0} of the 8 "ta"s clearly. Try again, a bit louder and right on the clicks.`, 5000); return false; }
  const offs = clicks.map(c => on.find(t => Math.abs(t - (c + best.d)) < 0.045)).filter(Boolean).map((t, i, a) => t);
  const diffs = clicks.map(c => { const t = on.find(x => Math.abs(x - (c + best.d)) < 0.045); return t == null ? null : t - c; }).filter(v => v != null).sort((p, q) => p - q);
  Rec.latencyMs = Math.round(diffs[Math.floor(diffs.length / 2)] * 1000);
  localStorage.setItem("blocks-latency-ms", Rec.latencyMs);
  try { await api("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ vocal_latency_ms: Rec.latencyMs, latency_pipeline: "worklet" }) }); } catch (e) {}
  showLatency();
  toast(`Mic timing set: ${Rec.latencyMs} ms (heard ${best.n} of 8 "ta"s). Your recordings are moved that much earlier to land on the beat.`, 5000);
  return true;
}
function showLatency() {
  const b = $("#syncBtn"); if (!b) return;
  b.textContent = Rec.latencyMs == null ? "Mic timing: not set" : `Mic timing: ${Rec.latencyMs} ms`;
  b.style.color = Rec.latencyMs == null ? "var(--rec)" : "";
}

// ------------------------------------------------------------------ drawing: timeline
function drawAll() { drawTimeline(); drawEditor(); $("#name").textContent = P.name; $("#tempo").textContent = `${Math.round(P.bpm * 10) / 10} BPM · ${NOTE[P.tonic]} ${P.mode}`; }
function drawTimeline() {
  const W = P.bars * zoom, tl = $("#tl"); tl.style.width = (HDW + W) + "px";
  let h = `<div id="ruler"><div class="hd"><span>Bars: drag to set the loop</span><span>Double-click: add a section name</span><div id="hdgrip" title="Drag to make the names column wider"></div></div><div id="rl" style="width:${W}px">`;
  for (let b = 0; b < P.bars; b++) if (b % (zoom < 30 ? 4 : 1) === 0) h += `<span class="bn" style="left:${b * zoom + 2}px">${b + 1}</span>`;
  for (const s of P.sections) h += `<span class="sec" data-sec="${P.sections.indexOf(s)}" style="left:${s.bar * zoom}px">${esc(s.name)}</span>`;
  if (Eng.loop.on || Eng.loop.b > Eng.loop.a) h += `<div id="loopbar" style="left:${Eng.loop.a / 4 * zoom}px;width:${(Eng.loop.b - Eng.loop.a) / 4 * zoom}px;opacity:${Eng.loop.on ? 0.8 : 0.3}"></div>`;
  h += `</div></div>`;
  const ref = refOf();
  if (P.ref) {
    h += `<div class="row grp"><div class="hd"><b style="color:var(--ref)">Original: ${esc(ref ? ref.title : P.ref.slug)}</b><label class="mut" title="Volume of all the original's parts at once" style="font-size:.85em">All <input type="range" min="0" max="1.5" step="0.05" value="${P.refVol ?? 1}" data-act="refall"></label><button data-act="refquick" title="Switch groups of the original's parts at once">Quick ▾</button><button data-act="refmore" title="Separate drums, horns, strings…">${P.ref.showAll ? "Fewer parts" : "More parts"}</button><button data-act="refset" title="Line it up">Align</button></div><div class="lane" style="width:${W}px"></div></div>`;
    if (ref) for (const st of ref.stems) {
      const o = P.ref.stems[st.id] || {};
      if (!P.ref.showAll && !st.id.startsWith("sw/") && !st.id.startsWith("vox/") && !o.on) continue;
      const holds = CONTENTS[st.id] && CONTENTS[st.id].length ? "probably: " + CONTENTS[st.id].join(", ") : "";
      h += `<div class="row" data-ref="${st.id}"><div class="hd"><span class="nm" title="${esc(st.name + (holds ? " (" + holds + ")" : ""))}" style="color:${o.on ? "var(--fg)" : "var(--mut)"}">${esc(st.name)}${holds ? `<small>${esc(holds)}</small>` : ""}</span>
        <button data-act="refon" class="${o.on ? "on" : ""}" title="Hear this part (also while recording)">${o.on ? "On" : "Off"}</button>
        <input type="range" min="0" max="1.2" step="0.05" value="${o.vol ?? 0.8}" data-act="refvol" title="Volume"></div>
        <div class="lane" style="width:${W}px"><canvas class="refenv" data-env="${st.id}" data-on="${o.on ? 1 : 0}" width="${Math.min(W, 32000)}" height="${VIEW.rowh - 6}" style="position:absolute;left:0;top:3px;width:${W}px;height:${VIEW.rowh - 6}px"></canvas></div></div>`;
    }
  }
  h += `<div class="row grp"><div class="hd"><b>Your parts</b><label class="mut" title="Volume of all your parts at once" style="font-size:.85em">All <input type="range" min="0" max="1.5" step="0.05" value="${P.myVol ?? 1}" data-act="myall"></label><button data-act="myquick" title="Mute / unmute groups of your parts at once">Quick ▾</button><button data-act="adddrum">+ Drum</button><button data-act="addinst">+ Instrument</button><button data-act="addvox" title="Record your voice (kept as audio, with a vocal sound)">+ Vocal</button></div><div class="lane" style="width:${W}px"></div></div>`;
  for (const r of P.rows) {
    const opts = r.kind === "audio" ? `<span class="mut" style="font-size:.85em">your voice</span>` : r.kind === "drum"
      ? `<select data-act="drum" title="${esc((S.drums.find(d => d.note === r.drum) || {}).name || "")}">${S.drums.map(d => `<option value="${d.note}" ${d.note === r.drum ? "selected" : ""}>${esc(d.name)}</option>`).join("")}</select><select data-act="kit" title="${esc((S.kits.find(k => k.id === r.sound) || {}).name || "")}">${[...new Set(S.kits.map(k => k.group))].map(gr => `<optgroup label="${esc(gr)}">${S.kits.filter(k => k.group === gr).map(k => `<option value="${k.id}" ${k.id === r.sound ? "selected" : ""} title="${esc(k.name)}">${esc(gr.startsWith("Persona") ? k.name : k.name.split(" (")[0])}</option>`).join("")}</optgroup>`).join("")}</select>`
      : `<select data-act="inst" title="${esc((instr(r.sound) || {}).name || "")}">${S.instruments.map(i => `<option value="${i.id}" ${i.id === r.sound ? "selected" : ""}>${esc(i.name)}</option>`).join("")}</select>`;
    h += `<div class="row ${sel.row === r.id ? "selrow" : ""}" data-row="${r.id}"><div class="hd">
      <button data-act="arm" class="rec ${sel.row === r.id ? "on" : ""}" title="Record into this row">●</button>
      ${r.kind === "drum" ? "" : `<span class="nm" data-act="rename" title="${esc(r.name)} (double-click to rename)">${esc(r.name)}</span>`}${opts}
      <button data-act="mute" class="${r.mute ? "on" : ""}" title="Mute">M</button><button data-act="solo" class="${r.solo ? "on" : ""}" title="Solo">S</button>
      <input type="range" min="0" max="1.2" step="0.05" value="${r.vol ?? 0.8}" data-act="vol" title="Volume" style="width:44px">
      <button data-act="delrow" title="Delete this row">×</button></div>
      <div class="lane" data-lane="${r.id}" style="width:${W}px">`;
    for (const b of P.blocks.filter(x => x.row === r.id)) {
      const p = pat(b.pattern); if (!p) continue;
      const hue = HUE[family(r)] ?? 200, n = uses(p.id);
      h += `<div class="blk ${sel.block === b.id || SEL.has(b.id) ? "sel" : ""}" data-blk="${b.id}" style="left:${b.bar * zoom}px;width:${p.bars * zoom - 2}px;background:hsl(${hue} 45% ${n > 1 ? 34 : 28}%)"><canvas width="${p.bars * zoom}" height="${VIEW.rowh - 7}"></canvas><span>${esc(p.name)}${n > 1 ? ` ×${n}` : ""}</span></div>`;
    }
    h += `</div></div>`;
  }
  if (!P.rows.length) h += `<div class="empty">Add a part: <b>+ Drum</b> for one drum (kick, snare, hi-hat… one row each), or <b>+ Instrument</b> for bass, melody, horns… Then press its <b>●</b>, and Record.</div>`;
  let g = "";
  for (let b = 0; b <= P.bars; b++) g += `<div class="gl ${P.sections.some(s => s.bar === b) ? "s" : ""}" style="left:${HDW + b * zoom}px"></div>`;
  tl.innerHTML = h + g + `<div id="head"></div>`;
  $("#head").style.height = tl.scrollHeight + "px";
  for (const el of tl.querySelectorAll(".blk")) drawMini(el);
  for (const el of tl.querySelectorAll(".refenv")) drawEnv(el);
  drawHead();
}
function drawMini(el) {  // a block's notes, small
  const b = P.blocks.find(x => x.id === el.dataset.blk), p = pat(b.pattern), r = row(b.row), c = el.querySelector("canvas"), g = c.getContext("2d");
  g.fillStyle = "rgba(255,255,255,.85)";
  const H = c.height;
  if (p.kind === "audio") {
    const id = (p.takes || [])[p.take ?? 0], ab = Eng.abuf[id]; if (!ab || ab.then) return;
    const d = ab.getChannelData(0), per = Math.max(1, Math.floor(d.length / c.width));
    for (let x = 0; x < c.width; x++) { let m = 0; for (let i = x * per; i < (x + 1) * per && i < d.length; i += 8) m = Math.max(m, Math.abs(d[i])); const h = Math.min(H, m * H * 1.6); g.fillRect(x, (H - h) / 2, 1, Math.max(1, h)); }
    return;
  }
  const ns = tidyNotes(p), w = c.width / (p.bars * 4);
  if (r.kind === "drum") for (const n of ns) g.fillRect(n[0] * w, H * 0.58, 2, H * 0.33);
  else { const ps = ns.map(n => n[2]), lo = Math.min(...ps) - 1, hi = Math.max(...ps) + 1; for (const n of ns) g.fillRect(n[0] * w, H - 2 - (n[2] - lo) / (hi - lo || 1) * (H * 0.5), Math.max(2, n[1] * w), 2); }
}
const ENV = {};  // the original's parts: loudness every 50 ms, to show where each one plays
function drawEnv(c) {
  const id = c.dataset.env, ref = refOf(); if (!ref) return;
  const e = ENV[ref.slug + id];
  if (!e) {
    if (ENV[ref.slug + id] === undefined) {
      const [kind, name] = id.split("/"); ENV[ref.slug + id] = null;
      api(`/api/blocks/ref/${ref.slug}/env/${kind}/${encodeURIComponent(name)}`).then(r => r.json()).then(j => { ENV[ref.slug + id] = j; const el = document.querySelector(`.refenv[data-env="${id}"]`); if (el) drawEnv(el); }).catch(() => {});
    }
    return;
  }
  const g = c.getContext("2d"), H = c.height, k = c.width / (P.bars * zoom), on = c.dataset.on === "1";
  g.clearRect(0, 0, c.width, H);
  for (let x = 0; x < c.width; x++) {
    const beat = x / k / zoom * 4, i = Math.floor(Eng.refTime(beat) / e.hop); if (i < 0 || i >= e.db.length) continue;
    const v = (e.db[i] + 60) / 60; if (v <= 0.08) continue;  // quieter than ~-55 dB: silent / bleed
    const a = v > 0.5 ? 1 : v * 1.4;  // where the part really plays stands out; faint bleed stays faint
    g.fillStyle = on ? `rgba(110,150,220,${0.25 + 0.65 * a})` : `rgba(140,140,150,${0.12 + 0.3 * a})`;
    const h = Math.max(1, v * H); g.fillRect(x, (H - h) / 2, 1, h);
  }
}
function drawHead() {
  const hd = $("#head"); if (!hd) return;
  const b = Eng.beatNow(); hd.style.left = (HDW + b / 4 * zoom) + "px";
  $("#pos").textContent = `${Math.floor(b / 4) + 1}.${Math.floor(b % 4) + 1}`;
}
(function anim() { if (P && Eng.ctx) drawHead(); requestAnimationFrame(anim); })();

// ------------------------------------------------------------------ timeline interaction
function laneBar(e, el) { const r = el.getBoundingClientRect(); return Math.max(0, Math.floor((e.clientX - r.left) / zoom)); }
$("#scroll").addEventListener("mousedown", e => {
  if (e.target.id === "hdgrip") {  // drag the names column wider / narrower
    const x0 = e.clientX, w0 = VIEW.hdw;
    const mv = ev => { VIEW.hdw = Math.max(200, Math.min(700, w0 + ev.clientX - x0)); applyView(); drawTimeline(); };
    const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); applyView(true); };
    addEventListener("mousemove", mv); addEventListener("mouseup", up); e.preventDefault(); return;
  }
  const blk = e.target.closest(".blk"), rl = e.target.closest("#rl");
  if (e.button === 2) return;
  if (blk) return dragBlock(e, blk);
  if (e.target.closest("[data-lane]")) return boxSelect(e);
  if (rl && !e.target.classList.contains("sec")) {  // set the play position, or drag to mark the loop
    const r = rl.getBoundingClientRect(), x0 = e.clientX - r.left, b0 = Math.floor(x0 / zoom);
    let moved = false;
    const mv = ev => { const b1 = Math.floor((ev.clientX - r.left) / zoom); if (b1 !== b0) { moved = true; Eng.loop.a = Math.min(b0, b1) * 4; Eng.loop.b = (Math.max(b0, b1) + 1) * 4; Eng.loop.on = true; $("#loopBtn").classList.add("on"); drawTimeline(); } };
    const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); if (!moved) { Eng.cursor = Math.max(0, x0 / zoom * 4); if (Eng.playing) Eng.play(Math.floor(Eng.cursor)); drawHead(); } };
    addEventListener("mousemove", mv); addEventListener("mouseup", up);
  }
});
function dragBlock(e, el) {
  const b = P.blocks.find(x => x.id === el.dataset.blk);
  if (e.shiftKey || ((e.ctrlKey || e.metaKey) && !SEL.size && false)) {  // Shift+click: add / remove from the selection
    if (sel.block && !SEL.size) SEL.add(sel.block);
    if (SEL.has(b.id)) SEL.delete(b.id); else SEL.add(b.id);
    sel.block = SEL.size ? b.id : null; sel.row = b.row; drawAll(); return;
  }
  if (!SEL.has(b.id)) { SEL.clear(); }  // a plain click on an unselected block selects just it
  sel.block = b.id; sel.row = b.row;
  const group = SEL.size ? selected() : [b], dup = e.ctrlKey || e.altKey || e.metaKey;
  const x0 = e.clientX, y0 = e.clientY; let moved = false, target = b.row, d = 0, ctrlClick = dup;
  const els = group.map(g => document.querySelector(`.blk[data-blk="${g.id}"]`));
  const mv = ev => {
    d = Math.round((ev.clientX - x0) / zoom); d = Math.max(d, -Math.min(...group.map(g => g.bar)));
    const over = document.elementFromPoint(ev.clientX, ev.clientY), ln = over && over.closest("[data-lane],[data-row]");
    const rid = ln && (ln.dataset.lane || ln.dataset.row); const tr = rid && row(rid);
    if (tr && tr.kind === row(b.row).kind) target = rid;
    if (Math.abs(ev.clientX - x0) > 3 || Math.abs(ev.clientY - y0) > 3) moved = true;
    group.forEach((g, i) => { if (els[i]) { els[i].style.left = (g.bar + d) * zoom + "px"; els[i].style.opacity = dup ? 0.6 : 1; } });
  };
  const up = () => {
    removeEventListener("mousemove", mv); removeEventListener("mouseup", up);
    if (!moved) {
      if (ctrlClick) { if (sel.block && !SEL.size) SEL.add(sel.block); SEL.has(b.id) && SEL.size > 1 ? SEL.delete(b.id) : SEL.add(b.id); }  // Ctrl+click: toggle
      drawAll(); return;
    }
    change(() => {
      const one = group.length === 1;  // one block can change rows; a group keeps its rows
      if (dup) { const made = dupGroup(group, d); if (one) made[0].row = target; }
      else group.forEach(g => { g.bar += d; if (one) g.row = target; });
      if (one) sel.row = target;
    });
  };
  addEventListener("mousemove", mv); addEventListener("mouseup", up);
}
// drag a box on empty space to select every block it touches
function boxSelect(e) {
  const tl = $("#tl"), r0 = tl.getBoundingClientRect(), x0 = e.clientX - r0.left, y0 = e.clientY - r0.top;
  const box = document.createElement("div"); box.style.cssText = "position:absolute;border:1px dashed var(--sel);background:rgba(242,193,78,.08);z-index:9;pointer-events:none";
  tl.appendChild(box); let moved = false;
  const mv = ev => {
    const x1 = ev.clientX - r0.left, y1 = ev.clientY - r0.top; if (Math.abs(x1 - x0) + Math.abs(y1 - y0) > 4) moved = true;
    Object.assign(box.style, { left: Math.min(x0, x1) + "px", top: Math.min(y0, y1) + "px", width: Math.abs(x1 - x0) + "px", height: Math.abs(y1 - y0) + "px" });
  };
  const up = ev => {
    removeEventListener("mousemove", mv); removeEventListener("mouseup", up); box.remove();
    if (!moved) {  // a plain click: end the selection without redrawing (a redraw between the two clicks of a
      // double-click replaced the element under the mouse, so the double-click that makes a new block never fired)
      if (!e.shiftKey && SEL.size) { SEL.clear(); for (const el of tl.querySelectorAll(".blk.sel")) if (el.dataset.blk !== sel.block) el.classList.remove("sel"); }
      return;
    }
    const R = { l: Math.min(e.clientX, ev.clientX), r: Math.max(e.clientX, ev.clientX), t: Math.min(e.clientY, ev.clientY), b: Math.max(e.clientY, ev.clientY) };
    if (!e.shiftKey) SEL.clear();
    for (const el of tl.querySelectorAll(".blk")) { const q = el.getBoundingClientRect(); if (q.right > R.l && q.left < R.r && q.bottom > R.t && q.top < R.b) SEL.add(el.dataset.blk); }
    const first = P.blocks.find(x => SEL.has(x.id)); sel.block = first ? first.id : null; if (first) sel.row = first.row;
    drawAll(); if (SEL.size > 1) toast(`${SEL.size} blocks selected: Ctrl+D duplicates them, drag moves them, Ctrl+drag copies them.`);
  };
  addEventListener("mousemove", mv); addEventListener("mouseup", up);
}
$("#scroll").addEventListener("dblclick", e => {
  const blk = e.target.closest(".blk"), lane = e.target.closest("[data-lane]"), rl = e.target.closest("#rl");
  if (blk) { const b = P.blocks.find(x => x.id === blk.dataset.blk), p = pat(b.pattern); Eng.loop = { on: true, a: b.bar * 4, b: (b.bar + p.bars) * 4 }; $("#loopBtn").classList.add("on"); playToggle(true); return; }
  if (rl) { const r = rl.getBoundingClientRect(), b = Math.floor((e.clientX - r.left) / zoom), n = prompt("Section name (e.g. Verse 2, Chorus, Bridge):"); if (n) change(() => { P.sections = P.sections.filter(s => s.bar !== b); P.sections.push({ name: n, bar: b }); P.sections.sort((x, y) => x.bar - y.bar); }); return; }
  if (lane) {
    const r = row(lane.dataset.lane), b0 = laneBar(e, lane);
    if (r.kind === "audio") return toast("A vocal block comes from a recording: mark some bars, press this row's ●, then Record.", 4000);
    change(() => { const p = { id: uid(), name: `${r.name} ${P.patterns.filter(x => x.row === r.id).length + 1}`, row: r.id, bars: 4, notes: [], tidy: 0.7, grid: 0.25 }; P.patterns.push(p); const b = { id: uid(), row: r.id, pattern: p.id, bar: b0 }; P.blocks.push(b); sel.block = b.id; sel.row = r.id; });
  }
});
$("#scroll").addEventListener("click", e => {
  const t = e.target, act = t.dataset.act, rEl = t.closest("[data-row]"), refEl = t.closest("[data-ref]"), sec = t.closest(".sec");
  if (sec) { const s = P.sections[+sec.dataset.sec], n = prompt("Rename this section (empty = remove it):", s.name); if (n !== null) change(() => { if (n.trim()) s.name = n.trim(); else P.sections.splice(+sec.dataset.sec, 1); }); return; }
  if (act === "adddrum") return addRow("drum");
  if (act === "addinst") return addRow("pitch");
  if (act === "addvox") return change(() => { const r = { id: uid(), kind: "audio", name: "Vocal", vol: 0.9, fx: Object.assign({}, FX0) }; P.rows.push(r); sel.row = r.id; sel.block = null; });
  if (act === "refset") return alignDialog();
  if (act === "refquick") return refQuick(e);
  if (act === "myquick") return myQuick(e);
  if (act === "refmore") { P.ref.showAll = !P.ref.showAll; drawTimeline(); save(); return; }
  if (refEl && act === "refon") {
    const id = refEl.dataset.ref; change(() => { const o = P.ref.stems[id] = P.ref.stems[id] || {}; o.on = !o.on; });
    Eng.init().then(() => Eng.loadRefStem(id)).then(() => { if (Eng.playing) Eng.play(Math.floor(Eng.beatNow())); });
    return;
  }
  if (!rEl) { if (!t.closest(".blk")) { /* empty space */ } return; }
  const r = row(rEl.dataset.row);
  if (act === "arm") { sel.row = sel.row === r.id ? null : r.id; drawTimeline(); return; }
  if (act === "mute") return change(() => r.mute = !r.mute);
  if (act === "solo") return change(() => r.solo = !r.solo);
  if (act === "delrow") { if (confirm(`Delete the row "${r.name}" and its blocks?`)) change(() => { P.rows = P.rows.filter(x => x !== r); P.blocks = P.blocks.filter(b => b.row !== r.id); P.patterns = P.patterns.filter(p => p.row !== r.id); }); return; }
  if (t.closest(".blk")) { sel.block = t.closest(".blk").dataset.blk; sel.row = r.id; drawAll(); }
  else if (t.closest(".hd") && !act) { sel.row = r.id; drawTimeline(); }
});
$("#scroll").addEventListener("change", e => {
  const t = e.target, act = t.dataset.act, rEl = t.closest("[data-row]"), refEl = t.closest("[data-ref]");
  if (refEl && act === "refvol") return change(() => { const o = P.ref.stems[refEl.dataset.ref] = P.ref.stems[refEl.dataset.ref] || {}; o.vol = +t.value; });
  if (!rEl) return; const r = row(rEl.dataset.row);
  if (act === "vol") change(() => r.vol = +t.value);
  if (act === "drum") change(() => { r.drum = +t.value; r.name = S.drums.find(d => d.note === r.drum).name; for (const p of P.patterns.filter(p => p.row === r.id)) p.notes.forEach(n => n[2] = r.drum); });
  if (act === "kit") change(() => r.sound = t.value);
  if (act === "inst") change(() => { r.sound = t.value; });
});
$("#scroll").addEventListener("input", e => {
  const a = e.target.dataset.act;
  if (a === "refall" && Eng.refBus) Eng.refBus.gain.value = +e.target.value;
  if (a === "myall" && Eng.myBus) Eng.myBus.gain.value = +e.target.value;
});
$("#scroll").addEventListener("change", e => {
  const a = e.target.dataset.act;
  if (a === "refall") change(() => P.refVol = +e.target.value);
  if (a === "myall") change(() => P.myVol = +e.target.value);
});
$("#scroll").addEventListener("input", e => { const t = e.target; if (t.dataset.act === "vol" || t.dataset.act === "refvol") { const r = t.closest("[data-row]"); if (r && Eng.rowGain[r.dataset.row]) Eng.rowGain[r.dataset.row].gain.value = +t.value; const f = t.closest("[data-ref]"); if (f && Eng.refGain[f.dataset.ref]) Eng.refGain[f.dataset.ref].gain.value = +t.value; } });
$("#scroll").addEventListener("dblclick", e => { const n = e.target.closest('[data-act="rename"]'); if (!n) return; const r = row(n.closest("[data-row]").dataset.row), v = prompt("Row name:", r.name); if (v) change(() => r.name = v); });
$("#scroll").addEventListener("contextmenu", e => {
  const blk = e.target.closest(".blk"); if (!blk) return; e.preventDefault();
  const b = P.blocks.find(x => x.id === blk.dataset.blk), p = pat(b.pattern);
  if (SEL.size > 1 && SEL.has(b.id)) {
    const g = selected(), [a, z] = span(g);
    return menu(e, [[`Duplicate these ${g.length} after them`, () => change(() => dupGroup(g, z - a))],
      [`Make these ${g.length} unique`, () => change(() => g.forEach(x => { const q = pat(x.pattern); if (uses(q.id) > 1) { const c = JSON.parse(JSON.stringify(q)); c.id = uid(); c.name = q.name + " (own)"; P.patterns.push(c); x.pattern = c.id; } }))],
      ["Loop these bars", () => { Eng.loop = { on: true, a: a * 4, b: z * 4 }; $("#loopBtn").classList.add("on"); drawTimeline(); }],
      [`Delete these ${g.length}`, () => change(() => { const ids = new Set(g.map(x => x.id)); P.blocks = P.blocks.filter(x => !ids.has(x.id)); P.patterns = P.patterns.filter(q => uses(q.id)); SEL.clear(); sel.block = null; })]]);
  }
  SEL.clear(); sel.block = b.id; sel.row = b.row; drawAll();
  menu(e, [["Duplicate after it", () => change(() => { const c = { id: uid(), row: b.row, pattern: b.pattern, bar: b.bar + p.bars }; P.blocks.push(c); sel.block = c.id; })],
    ["Make this copy unique", () => makeUnique(b)], ["Rename", () => { const v = prompt("Block name:", p.name); if (v) change(() => p.name = v); }],
    ["Loop this block", () => { Eng.loop = { on: true, a: b.bar * 4, b: (b.bar + p.bars) * 4 }; $("#loopBtn").classList.add("on"); drawTimeline(); }],
    ["Delete", () => delBlock(b)]]);
});
// ------------------------------------------------------------------ quick toggles for groups of parts
function refKind(st) {  // drums / bass / vocals / melodic, from the part's name
  const n = (st.id + " " + st.name).toLowerCase();
  if (st.id === "sw/drums" || st.id.startsWith("drums/") || /drum|kick|snare|hh|hi-hat|cymbal|ride|crash|tom|percussion/.test(n)) return "drums";
  if (/vocal|voice|choir/.test(n)) return "vocals";
  if (/bass/.test(n)) return "bass";
  return "melodic";
}
function myKind(r) { if (r.kind === "drum") return "drums"; if (r.kind === "audio") return "vocals"; const f = family(r); return f === "bass" ? "bass" : f === "voice" ? "vocals" : "melodic"; }
const GROUPS = [["All on", () => true], ["All off", () => false], ["Drums only", k => k === "drums"], ["No drums", k => k !== "drums"],
  ["Melodic only (no drums, no vocals)", k => k === "melodic"], ["Drums + bass", k => k === "drums" || k === "bass"], ["Vocals only", k => k === "vocals"]];
function refQuick(e) {
  const ref = refOf(); if (!ref) return;
  menu(e, GROUPS.map(([label, on]) => [label, () => {
    change(() => {
      for (const st of ref.stems) {
        const o = P.ref.stems[st.id] = P.ref.stems[st.id] || { vol: 0.8 }, k = refKind(st);
        // the full drum part and its separate pieces would double up: "drums" uses the full part unless pieces are shown
        o.on = !!on(k) && !(k === "drums" && (P.ref.showAll ? st.id === "sw/drums" : st.id.startsWith("drums/")));
        if (st.id.startsWith("mega/") || st.id.startsWith("vox/")) o.on = false;  // the main parts already contain these (switch them on by hand)
      }
    });
    Eng.init().then(() => Promise.all(Object.entries(P.ref.stems).filter(([, o]) => o.on).map(([id]) => Eng.loadRefStem(id))))
      .then(() => { if (Eng.playing) Eng.play(Math.floor(Eng.beatNow())); });
  }]));
}
function myQuick(e) {
  menu(e, GROUPS.filter(g => g[0] !== "Vocals only" || P.rows.some(r => myKind(r) === "vocals")).map(([label, on]) => [label.replace("All off", "Mute all"),
    () => change(() => { for (const r of P.rows) { r.solo = false; r.mute = !on(myKind(r)); } })]));
}
function makeUnique(b) { const p = pat(b.pattern); if (uses(p.id) < 2) return toast("This block isn't shared: it's already unique."); change(() => { const c = JSON.parse(JSON.stringify(p)); c.id = uid(); c.name = p.name + " (own)"; P.patterns.push(c); b.pattern = c.id; }); }
function delBlock(b) { change(() => { P.blocks = P.blocks.filter(x => x !== b); if (!uses(b.pattern)) P.patterns = P.patterns.filter(p => p.id !== b.pattern); sel.block = null; }); }
function menu(e, items) {
  const m = $("#menu"); m.innerHTML = items.map((it, i) => `<div data-i="${i}">${esc(it[0])}</div>`).join("");
  m.style.left = e.clientX + "px"; m.style.top = e.clientY + "px"; m.style.display = "block";
  m.onclick = ev => { const i = ev.target.dataset.i; m.style.display = "none"; if (i != null) items[+i][1](); };
}
addEventListener("mousedown", e => { if (!e.target.closest("#menu")) $("#menu").style.display = "none"; });
function addRow(kind) {
  if (kind === "drum") {
    const used = P.rows.filter(r => r.kind === "drum").map(r => r.drum), next = [36, 38, 42, 46, 49, 47, 39].find(d => !used.includes(d)) || 36;
    change(() => { const r = { id: uid(), kind: "drum", name: S.drums.find(d => d.note === next).name, sound: (P.rows.find(r => r.kind === "drum") || {}).sound || "kit:ptt", drum: next, vol: 0.8 }; P.rows.push(r); sel.row = r.id; });
  } else change(() => { const r = { id: uid(), kind: "pitch", name: "Melody", sound: "sfz:piano@cyn", vol: 0.8 }; P.rows.push(r); sel.row = r.id; });
}

// ------------------------------------------------------------------ editor (bottom)
const Ed = { cellW: 22, rowH: 13, lo: 48, hi: 72, drag: null };
function drawEditor() {
  if (Ed.nselFor !== sel.block) { NSEL.clear(); Ed.nselFor = sel.block; }
  const bar_ = $("#edbar"), c = $("#edc"), b = P.blocks.find(x => x.id === sel.block);
  const vr = b ? row(b.row) : row(sel.row);
  if (vr && vr.kind === "audio") return drawVocalEditor(b, vr);
  if (!b) { bar_.innerHTML = `<span class="mut">Click a block to edit it here. Double-click an empty spot in a row to make a new block. Right-click a block for more.</span>`; c.width = 10; c.height = 10; return; }
  const p = pat(b.pattern), r = row(b.row), n = uses(p.id);
  const songWarn = p.fromSong ? `<span style="color:#f2c14e" title="Fine for ideas and practice; change the notes before you release the song">⚠ from a real song: change it before release</span>` : "";
  const takes = (p.takes || []).length > 1 ? `<label class="mut">Take <select id="takeSel">${p.takes.map((t, i) => `<option value="${i}" ${i === p.take ? "selected" : ""}>${i + 1}</option>`).join("")}</select></label>` : "";
  bar_.innerHTML = `<b>${esc(p.name)}</b><span class="mut">${esc(r.name)} · bars ${b.bar + 1}-${b.bar + p.bars}${n > 1 ? ` · <b style="color:var(--sel)">shared by ${n} blocks: edits change all of them</b>` : ""}</span>
    ${n > 1 ? `<button id="uniqBtn">Make this one unique</button>` : ""}
    <span class="mut">Length</span><button id="barsDn">−</button><span>${p.bars} bar${p.bars > 1 ? "s" : ""}</span><button id="barsUp">+</button>
    ${takes}<label class="mut" title="0: exactly as you did it · 100: right on the beat">Tidy <input type="range" id="tidy" min="0" max="1" step="0.05" value="${p.tidy ?? 0.7}"></label>
    <label class="mut">Grid <select id="gridSel">${[[0.25, "1/16"], [0.5, "1/8"], [1 / 3, "triplet"], [1, "1/4"]].map(([v, l]) => `<option value="${v}" ${Math.abs((p.grid || 0.25) - v) < 1e-3 ? "selected" : ""}>${l}</option>`).join("")}</select></label>
    ${r.kind === "pitch" ? `<button id="octDn" title="Everything an octave down">Oct −</button><button id="octUp">Oct +</button><label class="mut"><input type="checkbox" id="snapKey" ${P.snapKey ? "checked" : ""}> recordings snap to the key</label>` : ""}
    <button id="loopBlk" title="Loop this block and play">⟲ Loop it</button><button id="clearBlk">Clear notes</button>${songWarn}
    <span class="mut">${isHat(r) ? "Click: add / remove a hit · drag right from a hit: open it up (longer = more open) · Shift+click: softer / louder" : r.kind === "drum" ? "Click a box: add / remove a hit · Shift+click: softer / louder" : "Click: add a note · drag: move · drag its right end: longer · right-click: delete"}</span>`;
  if (r.kind === "drum") drawSteps(b, p, r); else drawRoll(b, p, r);
}
$("#edbar").addEventListener("click", e => {
  const b = P.blocks.find(x => x.id === sel.block); if (!b) return; const p = pat(b.pattern), id = e.target.id;
  if (p.kind === "audio" && id !== "loopBlk") return;
  if (id === "uniqBtn") makeUnique(b);
  if (id === "barsUp") change(() => p.bars = Math.min(32, p.bars + 1));
  if (id === "barsDn") change(() => { p.bars = Math.max(1, p.bars - 1); p.notes = p.notes.filter(n => n[0] < p.bars * 4); });
  if (id === "octUp" || id === "octDn") change(() => p.notes.forEach(n => n[2] += id === "octUp" ? 12 : -12));
  if (id === "loopBlk") { Eng.loop = { on: true, a: b.bar * 4, b: (b.bar + p.bars) * 4 }; $("#loopBtn").classList.add("on"); playToggle(true); }
  if (id === "clearBlk" && confirm("Remove every note in this block?")) change(() => p.notes = []);
});
$("#edbar").addEventListener("change", e => {
  const b = P.blocks.find(x => x.id === sel.block); if (!b) return; const p = pat(b.pattern), id = e.target.id;
  if (id === "takeSel") change(() => { p.take = +e.target.value; p.notes = JSON.parse(JSON.stringify(p.takes[p.take])); });
  if (id === "tidy") change(() => p.tidy = +e.target.value);
  if (id === "gridSel") change(() => p.grid = +e.target.value);
  if (id === "snapKey") change(() => P.snapKey = e.target.checked);
});
$("#edbar").addEventListener("input", e => { if (e.target.id === "tidy") { const p = pat(P.blocks.find(x => x.id === sel.block).pattern); p.tidy = +e.target.value; Eng.rebuild(); drawEditor(); } });
function drawVocalEditor(b, r) {
  const bar_ = $("#edbar"), c = $("#edc"), fx = Object.assign({}, FX0, r.fx || {}), p = b && pat(b.pattern), n = p ? uses(p.id) : 0;
  const sl = (k, label, min, max, step, tip) => `<label class="mut" title="${tip}">${label} <input type="range" data-fx="${k}" min="${min}" max="${max}" step="${step}" value="${fx[k]}"></label>`;
  bar_.innerHTML = `<b>${esc(r.name)}</b>${p ? `<span class="mut">bars ${b.bar + 1}-${b.bar + p.bars}${n > 1 ? ` · <b style="color:var(--sel)">shared by ${n} blocks</b>` : ""}</span>` : `<span class="mut">Mark some bars, press this row's ●, then Record and sing. Wear headphones.</span>`}
    ${p && (p.takes || []).length > 1 ? `<label class="mut">Take <select id="vTake">${p.takes.map((t, i) => `<option value="${i}" ${i === p.take ? "selected" : ""}>${i + 1}</option>`).join("")}</select></label>` : ""}
    ${p ? `<label class="mut" title="Slide your vocal earlier (-) or later (+) if it feels off the beat">Timing <input type="number" id="vNudge" step="10" value="${p.nudgeMs || 0}" style="width:64px"> ms</label>` : ""}
    <span class="mut">Vocal sound:</span><label class="mut" title="Removes rumble and mic thumps"><input type="checkbox" data-fx="lowcut" ${fx.lowcut ? "checked" : ""}> Low cut</label>
    ${sl("presence", "Presence", 0, 8, 0.5, "Clearer, more forward")}${sl("smooth", "Smooth", 0, 1, 0.05, "Evens out quiet and loud words (compression)")}
    ${sl("reverb", "Room", 0, 0.6, 0.02, "A little space around your voice (reverb)")}${sl("echo", "Echo", 0, 0.5, 0.02, "An echo in time with the song")}
    <button id="vReset" title="Back to the starting sound">Reset sound</button>${p ? `<button id="vClean" title="Take the room's echo out of this take (AI de-reverb). Your original take is kept.">✨ Clean up echo</button>` : ""}${p ? `<button id="loopBlk">⟲ Loop it</button>` : ""}`;
  const W = Math.max($("#edbody").clientWidth - 10, 300); c.width = W; c.height = 90;
  const g = c.getContext("2d"); g.fillStyle = "#1d1f25"; g.fillRect(0, 0, W, 90);
  if (!p) return;
  for (let k = 0; k <= p.bars * 4; k++) { g.fillStyle = k % 4 === 0 ? "#4a4e5a" : "#2c2f37"; g.fillRect(k / (p.bars * 4) * W, 0, 1, 90); }
  const ab = Eng.abuf[(p.takes || [])[p.take ?? 0]]; if (!ab || ab.then) return;
  const d = ab.getChannelData(0), per = Math.max(1, Math.floor(d.length / W)); g.fillStyle = "hsl(300 45% 62%)";
  for (let x = 0; x < W; x++) { let m = 0; for (let i = x * per; i < (x + 1) * per && i < d.length; i += 4) m = Math.max(m, Math.abs(d[i])); const h = Math.min(88, m * 150); g.fillRect(x, 45 - h / 2, 1, Math.max(1, h)); }
}
$("#edbar").addEventListener("input", e => {  // vocal sliders: heard while you drag
  const k = e.target.dataset.fx; if (!k) return; const r = row((P.blocks.find(x => x.id === sel.block) || {}).row || sel.row); if (!r) return;
  r.fx = Object.assign({}, FX0, r.fx || {}, { [k]: e.target.type === "checkbox" ? e.target.checked : +e.target.value });
  if (Eng.fx[r.id]) Eng.fx[r.id].set(r.fx);
});
$("#edbar").addEventListener("change", e => {
  const r = row((P.blocks.find(x => x.id === sel.block) || {}).row || sel.row); if (!r || r.kind !== "audio") return;
  const b = P.blocks.find(x => x.id === sel.block), p = b && pat(b.pattern);
  if (e.target.dataset.fx) change(() => { r.fx = Object.assign({}, FX0, r.fx || {}, { [e.target.dataset.fx]: e.target.type === "checkbox" ? e.target.checked : +e.target.value }); });
  if (e.target.id === "vTake" && p) change(() => p.take = +e.target.value);
  if (e.target.id === "vNudge" && p) change(() => p.nudgeMs = +e.target.value || 0);
});
$("#edbar").addEventListener("click", e => { if (e.target.id !== "vReset") return; const r = row((P.blocks.find(x => x.id === sel.block) || {}).row || sel.row); if (r) change(() => r.fx = Object.assign({}, FX0)); });
function drawSteps(b, p, r) {  // one lane per drum row; this block's row editable, the others shown for context
  const c = $("#edc"), g = c.getContext("2d"), steps = p.bars * 16, drumRows = P.rows.filter(x => x.kind === "drum");
  const W = Math.max(($("#edbody").clientWidth - 110) / steps, 14); Ed.cellW = W;
  c.width = 110 + steps * W; c.height = 8 + drumRows.length * 26; Ed.layout = { kind: "drum", rows: drumRows };
  g.fillStyle = "#1d1f25"; g.fillRect(0, 0, c.width, c.height);
  drumRows.forEach((dr, i) => {
    const y = 4 + i * 26, mine = dr.id === r.id;
    g.fillStyle = mine ? "#e9e7e2" : "#7d7a73"; g.font = "12px system-ui"; g.fillText(dr.name, 6, y + 16);
    const hits = {};
    const lens = {};
    if (mine) for (const n of tidyNotes(p)) { hits[Math.round(n[0] * 4)] = n[3]; lens[Math.round(n[0] * 4)] = n[1]; }
    else for (const [bs, from, to, q] of expanded(dr)) for (const n of tidyNotes(q)) { const a = Math.round((bs * 4 + n[0]) * 4) / 4, t = a - b.bar * 4; if (t >= 0 && t < p.bars * 4 && a >= from * 4 && a < to * 4) hits[Math.round(t * 4)] = n[3]; }
    for (let s = 0; s < steps; s++) {
      const x = 110 + s * W, v = hits[s];
      g.fillStyle = s % 16 === 0 ? "#3b3f4a" : s % 4 === 0 ? "#30333c" : "#272a31"; g.fillRect(x + 1, y, W - 2, 22);
      if (v) { g.fillStyle = mine ? `hsl(18 70% ${30 + v / 127 * 35}%)` : "rgba(160,160,170,.45)"; g.fillRect(x + 2, y + 1 + (mine ? (1 - v / 127) * 12 : 6), W - 4, mine ? 20 - (1 - v / 127) * 12 : 8); }
    }
    if (mine) p.notes.forEach(n => { if (!NSEL.has(n)) return; const t = tidyNotes({ notes: [n], tidy: p.tidy, grid: p.grid })[0]; if (!t) return; g.strokeStyle = "#f2c14e"; g.lineWidth = 2; g.strokeRect(110 + Math.round(t[0] * 4) * W + 1, y, W - 2, 22); g.lineWidth = 1; });
    if (mine && isHat(dr)) for (const [st, ln] of Object.entries(lens)) if (ln >= OPEN_FROM) {  // an open hat: a tail as long as it rings
      const x = 110 + (+st) * W, w = ln * 4 * W; g.fillStyle = "rgba(242,193,78,.55)"; g.fillRect(x + W - 2, y + 8, Math.max(0, w - W), 6);
      g.fillStyle = "#f2c14e"; g.font = "10px system-ui"; g.fillText("open", x + 3, y + 30 > y + 22 ? y + 21 : y + 21);
    }
  });
}
function drawRoll(b, p, r) {
  const c = $("#edc"), g = c.getContext("2d"), beats = p.bars * 4, ns = tidyNotes(p);
  if (!Ed.rangeFor || Ed.rangeFor !== p.id) {
    const ps = p.notes.map(n => n[2]), i = instr(r.sound) || { low: 36, high: 84 };
    const mid = ps.length ? Math.round((Math.min(...ps) + Math.max(...ps)) / 2) : Math.round((i.low + i.high) / 2);
    Ed.lo = mid - 14; Ed.hi = mid + 14; Ed.rangeFor = p.id;
  }
  const rows = Ed.hi - Ed.lo + 1, H = 11, cw = Math.max(($("#edbody").clientWidth - 46) / (beats * 4), 10);
  Ed.cellW = cw; Ed.rowH = H; c.width = 46 + beats * 4 * cw; c.height = rows * H; Ed.layout = { kind: "pitch" };
  const sc = SCALES[P.mode] || SCALES.minor;
  for (let k = 0; k < rows; k++) {
    const pitch = Ed.hi - k, inKey = sc.includes(((pitch - P.tonic) % 12 + 12) % 12), y = k * H;
    g.fillStyle = inKey ? "#262930" : "#1e2026"; g.fillRect(46, y, c.width, H);
    g.fillStyle = pitch % 12 === P.tonic ? "#e0846f" : inKey ? "#9a978f" : "#55524c"; g.font = "10px system-ui";
    if (inKey || pitch % 12 === 0) g.fillText(NOTE[pitch % 12] + (Math.floor(pitch / 12) - 1), 4, y + H - 2);
  }
  for (let s = 0; s <= beats * 4; s++) { g.fillStyle = s % 16 === 0 ? "#4a4e5a" : s % 4 === 0 ? "#363a44" : "#2a2d34"; g.fillRect(46 + s * cw, 0, 1, c.height); }
  ns.forEach((n, i) => { const y = (Ed.hi - n[2]) * H; if (y < 0 || y >= c.height) return; g.fillStyle = `hsl(${HUE[family(r)] ?? 200} 60% ${40 + n[3] / 127 * 25}%)`; g.fillRect(46 + n[0] * 4 * cw, y + 1, Math.max(4, n[1] * 4 * cw - 1), H - 2);
    if (NSEL.has(p.notes[i])) { g.strokeStyle = "#f2c14e"; g.lineWidth = 2; g.strokeRect(46 + n[0] * 4 * cw + 1, y + 1, Math.max(4, n[1] * 4 * cw - 2), H - 2); g.lineWidth = 1; } });
}
function edPos(e) { const r = $("#edc").getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
$("#edc").addEventListener("contextmenu", e => e.preventDefault());
function edDown(e) {
  const b = P.blocks.find(x => x.id === sel.block); if (!b) return; const p = pat(b.pattern), r = row(b.row), { x, y } = edPos(e);
  if (Ed.layout.kind === "drum") {
    const i = Math.floor((y - 4) / 26), dr = Ed.layout.rows[i], s = Math.floor((x - 110) / Ed.cellW);
    if (!dr || s < 0 || s >= p.bars * 16) return;
    if (dr.id !== r.id) { sel.row = dr.id; toast(`That's the ${dr.name} row: click one of its blocks to edit it.`); return; }
    const at = tidyNotes(p).findIndex(n => Math.round(n[0] * 4) === s);
    if (isHat(r) && at >= 0 && !e.shiftKey) {  // a hat: drag right from a hit to open it up (click without dragging removes it)
      const x0 = e.clientX, orig = p.notes[at][1]; let moved = false; hist.undo.push(JSON.stringify(P)); hist.redo = [];
      const mv = ev => { const d = Math.round((ev.clientX - x0) / Ed.cellW); if (d !== 0) moved = true; p.notes[at][1] = Math.max(0.25, Math.min(p.bars * 4, (1 + Math.max(0, d)) / 4)); drawEditor(); };
      const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); if (!moved) { p.notes.splice(at, 1); } else { p.notes[at][1] = p.notes[at][1] || orig; } after(); };
      addEventListener("mousemove", mv); addEventListener("mouseup", up); return;
    }
    change(() => {
      if (at >= 0 && e.shiftKey) { const v = p.notes[at][3]; p.notes[at][3] = v > 100 ? 45 : v > 70 ? 118 : 85; }
      else if (at >= 0) p.notes.splice(at, 1);
      else p.notes.push([s / 4, 0.25, r.drum, e.shiftKey ? 60 : 105]);
    });
    if (at < 0) Eng.init().then(() => Eng.preview(r, r.drum));
    return;
  }
  const beat = (x - 46) / (Ed.cellW * 4), pitch = Ed.hi - Math.floor(y / Ed.rowH), q = Math.max(0, Math.floor(beat * 4) / 4);
  if (beat < 0) return;
  const ns = tidyNotes(p), hit = ns.findIndex(n => n[2] === pitch && beat >= n[0] && beat <= n[0] + n[1]);
  if (e.button === 2 || e.altKey) { if (hit >= 0) change(() => p.notes.splice(hit, 1)); return; }
  hist.undo.push(JSON.stringify(P)); hist.redo = [];
  let idx = hit, mode = "move";
  if (hit < 0) { p.notes.push([q, 0.5, pitch, 100]); idx = p.notes.length - 1; mode = "len"; }
  else { const n = ns[hit]; if ((n[0] + n[1] - beat) * 4 * Ed.cellW < 7) mode = "len"; p.notes[hit] = [n[0], n[1], n[2], n[3]]; }
  const orig = p.notes[idx].slice(), b0 = beat, p0 = pitch;
  Eng.init().then(() => Eng.preview(r, p.notes[idx][2]));
  const mv = ev => {
    const pt = edPos(ev), bb = (pt.x - 46) / (Ed.cellW * 4), pp = Ed.hi - Math.floor(pt.y / Ed.rowH), n = p.notes[idx];
    if (mode === "len") n[1] = Math.max(0.25, Math.round((bb - n[0]) * 4) / 4 || 0.25);
    else { n[0] = Math.max(0, Math.round((orig[0] + bb - b0) * 4) / 4); if (pp !== n[2]) { n[2] = orig[2] + (pp - p0); Eng.preview(r, n[2]); } }
    drawEditor();
  };
  const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); p.notes = p.notes.filter(n => n[0] < p.bars * 4); after(); };
  addEventListener("mousemove", mv); addEventListener("mouseup", up);
}
// ---- selecting notes: Shift+drag a box (Shift+click a note: add / remove it); drag a selected note to move them all
const NSEL = new Set();  // the selected notes (the note arrays themselves)
let NCLIP = null, edHover = false;
$("#ed").addEventListener("mouseenter", () => { edHover = true; }); $("#ed").addEventListener("mouseleave", () => { edHover = false; });
$("#edc").addEventListener("mousemove", e => { if (!Ed.layout) return; const { x } = edPos(e); Ed.mouseBeat = (x - (Ed.layout.kind === "drum" ? 110 : 46)) / (Ed.cellW * 4); });
function edBlock() { const b = P.blocks.find(x => x.id === sel.block); return b ? { b, p: pat(b.pattern), r: row(b.row) } : null; }
function noteRects(p, r) {  // where each of this block's notes is drawn (same order as p.notes)
  if (Ed.layout.kind === "drum") {
    const li = Ed.layout.rows.findIndex(x => x.id === r.id), y = 4 + li * 26, W = Ed.cellW;
    return p.notes.map(n => { const t = tidyNotes({ notes: [n], tidy: p.tidy, grid: p.grid })[0] || n; return { x: 110 + Math.round(t[0] * 4) * W, y, w: isHat(r) && n[1] >= OPEN_FROM ? n[1] * 4 * W : W, h: 22 }; });
  }
  return p.notes.map(n => { const t = tidyNotes({ notes: [n], tidy: p.tidy, grid: p.grid })[0] || n; return { x: 46 + t[0] * 4 * Ed.cellW, y: (Ed.hi - t[2]) * Ed.rowH, w: Math.max(4, t[1] * 4 * Ed.cellW), h: Ed.rowH }; });
}
function hitNote(p, r, x, y) { return noteRects(p, r).findIndex(q => x >= q.x && x <= q.x + q.w && y >= q.y && y <= q.y + q.h); }
$("#edc").addEventListener("mousedown", e => {
  const eb = edBlock(); if (!eb || !Ed.layout || eb.p.kind === "audio") return edDown(e);
  const { p, r } = eb, { x, y } = edPos(e), i = hitNote(p, r, x, y);
  if (e.button === 0 && e.shiftKey) {  // a box (or, with no drag, the old Shift+click: softer / louder, or add / remove)
    const c = $("#edc"), g = c.getContext("2d"), s0 = { x, y }; let moved = false;
    const mv = ev => {
      const s1 = edPos(ev); if (Math.abs(s1.x - s0.x) + Math.abs(s1.y - s0.y) > 4) moved = true; if (!moved) return;
      drawEditor(); g.strokeStyle = "#f2c14e"; g.setLineDash([4, 3]); g.strokeRect(Math.min(s0.x, s1.x) + 0.5, Math.min(s0.y, s1.y) + 0.5, Math.abs(s1.x - s0.x), Math.abs(s1.y - s0.y)); g.setLineDash([]);
    };
    const up = ev => {
      removeEventListener("mousemove", mv); removeEventListener("mouseup", up);
      if (!moved) { if (Ed.layout.kind === "pitch" && i >= 0) { const n = p.notes[i]; NSEL.has(n) ? NSEL.delete(n) : NSEL.add(n); drawEditor(); } else edDown(e); return; }
      const s1 = edPos(ev), R = { l: Math.min(s0.x, s1.x), r: Math.max(s0.x, s1.x), t: Math.min(s0.y, s1.y), b: Math.max(s0.y, s1.y) };
      noteRects(p, r).forEach((q, k) => { if (q.x + q.w > R.l && q.x < R.r && q.y + q.h > R.t && q.y < R.b) NSEL.add(p.notes[k]); });
      drawEditor(); if (NSEL.size) toast(`${NSEL.size} note${NSEL.size > 1 ? "s" : ""} selected: Ctrl+C copies, Ctrl+V pastes where your mouse is, drag moves them, Delete removes them.`, 4000);
    };
    addEventListener("mousemove", mv); addEventListener("mouseup", up); return;
  }
  if (e.button === 0 && i >= 0 && NSEL.has(p.notes[i]) && NSEL.size > 1) {  // drag the selection
    hist.undo.push(JSON.stringify(P)); hist.redo = [];
    const group = p.notes.filter(n => NSEL.has(n)), orig = group.map(n => n.slice()), x0 = x, y0 = y, drum = Ed.layout.kind === "drum";
    const mv = ev => {
      const s1 = edPos(ev), db = Math.round((s1.x - x0) / Ed.cellW) / 4, dp = drum ? 0 : -Math.round((s1.y - y0) / Ed.rowH);
      const lo = Math.min(...orig.map(n => n[0])), d = Math.max(-lo, db);
      group.forEach((n, k) => { n[0] = orig[k][0] + d; if (!drum) n[2] = orig[k][2] + dp; }); drawEditor();
    };
    const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); p.notes = p.notes.filter(n => n[0] < p.bars * 4); after(); };
    addEventListener("mousemove", mv); addEventListener("mouseup", up); return;
  }
  if (NSEL.size) { NSEL.clear(); }  // a plain click elsewhere ends the selection
  edDown(e);
});
function noteKeys(e) {  // Ctrl+C / Ctrl+V / Ctrl+A / Delete / Esc on notes while the mouse is over the editor
  const eb = edBlock(); if (!eb || eb.p.kind === "audio") return false;
  const { p, r } = eb, k = e.key.toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
  if (ctrl && k === "a") { e.preventDefault(); NSEL.clear(); p.notes.forEach(n => NSEL.add(n)); drawEditor(); return true; }
  if (ctrl && k === "c") {
    const sel_ = p.notes.filter(n => NSEL.has(n)); if (!sel_.length) { toast("Select notes first: Shift+drag a box around them."); return true; }
    const lo = Math.min(...sel_.map(n => n[0])), hi = Math.max(...sel_.map(n => n[0] + Math.max(0.25, n[1])));
    NCLIP = { drum: r.kind === "drum", start: lo, span: Math.ceil((hi - lo) * 4) / 4, notes: sel_.map(n => [n[0] - lo, n[1], n[2], n[3]]) };
    toast(`${sel_.length} note${sel_.length > 1 ? "s" : ""} copied: point where they should go in the editor and press Ctrl+V.`); return true;
  }
  if (ctrl && k === "v") {
    if (!NCLIP) { toast("Copy some notes first (Shift+drag a box, then Ctrl+C)."); return true; }
    if (NCLIP.drum !== (r.kind === "drum")) { toast(NCLIP.drum ? "Those are drum hits: paste them into a drum row's block." : "Those are notes: paste them into an instrument row's block."); return true; }
    const at = Ed.mouseBeat != null && Ed.mouseBeat >= 0 ? Math.round(Ed.mouseBeat * 4) / 4 : NCLIP.start + NCLIP.span;
    let cut = 0;
    change(() => {
      NSEL.clear();
      for (const n of NCLIP.notes) { const nn = [at + n[0], n[1], r.kind === "drum" ? r.drum : n[2], n[3]]; if (nn[0] < p.bars * 4) { p.notes.push(nn); NSEL.add(nn); } else cut++; }
    });
    if (cut) toast(`${cut} note${cut > 1 ? "s" : ""} didn't fit in this block (make it longer with Length +).`);
    return true;
  }
  if (k === "delete" || k === "backspace") { if (NSEL.size) change(() => { p.notes = p.notes.filter(n => !NSEL.has(n)); NSEL.clear(); }); return true; }
  if (k === "escape") { NSEL.clear(); drawEditor(); return true; }
  return false;
}

$("#edbody").addEventListener("wheel", e => { if (Ed.layout && Ed.layout.kind === "pitch" && !e.shiftKey) { e.preventDefault(); const d = e.deltaY > 0 ? -2 : 2; Ed.lo += d; Ed.hi += d; drawEditor(); } }, { passive: false });

// ------------------------------------------------------------------ transport + top bar
async function playToggle(force) {
  await Eng.init();
  if (Rec.on) return Rec.stop();
  if (Eng.playing && !force) return Eng.stop();
  if (P.ref) await Promise.all(Object.entries(P.ref.stems).filter(([, o]) => o.on).map(([id]) => Eng.loadRefStem(id)));
  Eng.rebuild();
  Eng.play(Eng.loop.on ? Eng.loop.a : Eng.cursor);
}
$("#playBtn").onclick = () => playToggle();
$("#recBtn").onclick = async () => { if (Rec.on) return Rec.stop(); await Eng.init();
  if (Rec.latencyMs == null && !(await syncTest(true))) return toast("Recording needs the mic timing first (top bar: Mic timing).", 4000); if (P.ref) await Promise.all(Object.entries(P.ref.stems).filter(([, o]) => o.on).map(([id]) => Eng.loadRefStem(id))); Eng.rebuild(); Rec.start().catch(e => toast("Couldn't use the microphone: " + e.message, 5000)); };
$("#loopBtn").onclick = () => { Eng.loop.on = !Eng.loop.on; if (Eng.loop.on && Eng.loop.b <= Eng.loop.a) { Eng.loop.a = Math.floor(Eng.cursor / 16) * 16; Eng.loop.b = Eng.loop.a + 16; } $("#loopBtn").classList.toggle("on", Eng.loop.on); drawTimeline(); };
$("#metBtn").onclick = () => { Eng.met = !Eng.met; $("#metBtn").classList.toggle("on", Eng.met); };
$("#cntBtn").onclick = () => { Eng.countIn = !Eng.countIn; $("#cntBtn").classList.toggle("on", Eng.countIn); };
$("#undoBtn").onclick = undo; $("#redoBtn").onclick = redo;
$("#zoomIn").onclick = () => { zoom = Math.min(160, zoom * 1.3); drawTimeline(); };
$("#zoomOut").onclick = () => { zoom = Math.max(12, zoom / 1.3); drawTimeline(); };
$("#syncBtn").onclick = () => syncTest().catch(e => toast(e.message));
$("#helpBtn").onclick = help;
$("#edbar").addEventListener("click", async e => {
  if (e.target.id !== "vClean") return;
  const b = P.blocks.find(x => x.id === sel.block); if (!b) return; const p = pat(b.pattern), id = (p.takes || [])[p.take ?? 0]; if (!id) return;
  if (String(id).startsWith("local-")) return toast("This take isn't saved to disk yet; try again in a moment.");
  e.target.disabled = true; e.target.textContent = "Cleaning… (about 10-30 s)";
  try {
    const nid = (await (await api(`/api/blocks/clean-vocal/${id}`, { method: "POST" })).json()).id;
    await Eng.loadAudio(nid);
    change(() => { p.takes.push(nid); p.take = p.takes.length - 1; });
    toast("Cleaned take added (the original is still there under Take).", 4500);
  } catch (err) { toast("Couldn't clean it: " + err.message, 5000); drawEditor(); }
});

// ------------------------------------------------------------------ Find: hum or beatbox -> established patterns
const Find = { open: false, kind: "drums", src: "all", style: "", likeRef: true, query: null, at: 0, results: [], preview: null, busy: false };
const KIND_NAMES = { drums: "Drums", bass: "Bass", chords: "Chords", melody: "Melody", riff: "Riff" };
const KIND_SOUND = { bass: "sfz:bass_finger@ptt", chords: "sfz:piano@cyn", melody: "synth:epiano_cyn", riff: "sfz:tenor_sax@ptt" };
const SRC_NAMES = { all: "Everything", free: "Free to use only", groove: "Real drummers", song: "From real songs", made: "Made here (progressions, bass)" };
$("#findBtn").onclick = () => { Find.open = !Find.open; renderFind(); };
function renderFind() {
  const el = $("#find"); el.style.display = Find.open ? "flex" : "none"; if (!Find.open) { clearPreview(); return; }
  const styles = Find.kind === "drums" ? ["", "funk", "jazz", "rock", "hiphop", "soul", "latin", "pop", "reggae", "afrobeat", "punk", "blues", "fill"] :
    Find.kind === "chords" || Find.kind === "bass" ? ["", "minor", "major", "persona colours", "stabs", "held", "push", "walking", "octave funk", "disco octaves"] : [""];
  el.innerHTML = `<div class="fh">
    <div style="display:flex;align-items:center;gap:8px"><b style="font-size:1.1em">Find patterns</b><span style="flex:1"></span><button id="fClose">✕</button></div>
    <div class="tabs">${Object.entries(KIND_NAMES).map(([k, n]) => `<button data-kind="${k}" class="${Find.kind === k ? "on" : ""}">${n}</button>`).join("")}</div>
    <div style="display:flex;gap:6px;flex-wrap:wrap">
      <button id="fHum" class="${Find.busy ? "on" : ""}" style="border-color:var(--rec)">● ${Find.kind === "drums" ? "Beatbox" : "Hum"} 2 bars</button>
      <button id="fBlock" title="Use the selected block's notes as the search">From selected block</button>
      <button id="fBrowse" title="No search: just show patterns of this kind">Browse</button></div>
    <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
      <select id="fSrc">${Object.entries(SRC_NAMES).map(([k, n]) => `<option value="${k}" ${Find.src === k ? "selected" : ""}>${n}</option>`).join("")}</select>
      ${styles.length > 1 ? `<select id="fStyle">${styles.map(x => `<option value="${x}" ${Find.style === x ? "selected" : ""}>${x || "Any style"}</option>`).join("")}</select>` : ""}
      ${P.ref ? `<label class="mut"><input type="checkbox" id="fRef" ${Find.likeRef ? "checked" : ""}> like my reference</label>` : ""}</div>
    <span class="mut" style="font-size:.85em">${Find.query ? `Matching your ${Find.kind === "drums" ? "beat" : "notes"} (${Find.query.length} found). Results are ranked by how close they are.` : "Hum / beatbox over the song (it plays, with a bar of clicks first), or browse."} ▶ previews over your song; + Use adds it as a block.</span></div>
    <div class="res">${Find.results.length ? Find.results.map((r, i) => `<div class="it" data-i="${i}"><span class="nm">${esc(r.name)}</span>
      <span class="tg">${esc((r.tags || []).join(" · "))}${r.bpm ? ` · ${Math.round(r.bpm)} BPM` : ""}</span>
      ${r.src === "song" ? `<div class="warn">⚠ from a real song: great for ideas, change it before releasing</div>` : ""}
      <div class="bt"><button data-act="fprev">${Find.preview && Find.preview.id === r.id ? "■ Stop" : "▶ Preview"}</button><button data-act="fuse" style="border-color:var(--ok)">+ Use</button><span class="sc">${Math.round(r.score)}% match</span></div></div>`).join("")
      : `<div class="empty">${Find.busy ? "Listening…" : "No results yet."}</div>`}</div>`;
}
$("#find").addEventListener("click", async e => {
  const t = e.target;
  if (t.id === "fClose") { Find.open = false; return renderFind(); }
  if (t.dataset.kind) { Find.kind = t.dataset.kind; Find.query = null; Find.results = []; Find.style = ""; clearPreview(); renderFind(); return search(); }
  if (t.id === "fBrowse") { Find.query = null; return search(); }
  if (t.id === "fBlock") {
    const b = P.blocks.find(x => x.id === sel.block); if (!b) return toast("Select a block first.");
    const p = pat(b.pattern), r = row(b.row);
    Find.query = tidyNotes(p).filter(n => n[0] < 8).map(n => [n[0], n[1], r.kind === "drum" ? r.drum : n[2], n[3]]);
    Find.at = b.bar; return search();
  }
  if (t.id === "fHum") return humForFind();
  const it = t.closest(".it"); if (!it) return; const res = Find.results[+it.dataset.i];
  if (t.dataset.act === "fprev") return Find.preview && Find.preview.id === res.id ? clearPreview() : previewPattern(res);
  if (t.dataset.act === "fuse") return usePattern(res);
});
$("#find").addEventListener("change", e => {
  if (e.target.id === "fSrc") Find.src = e.target.value;
  if (e.target.id === "fStyle") Find.style = e.target.value;
  if (e.target.id === "fRef") Find.likeRef = e.target.checked;
  search();
});
async function search() {
  try {
    const r = await (await api("/api/blocks/find", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: Find.kind, query: Find.query, tonic: P.tonic, mode: P.mode, src: Find.src, style: Find.style,
        ref: Find.likeRef && P.ref ? P.ref.slug : null, n: 40 }) })).json();
    Find.results = r.results;
    if (!r.ready) toast("The pattern library is still being built: only part of it is searchable yet.", 4000);
  } catch (e) { toast("Search failed: " + e.message); }
  renderFind();
}
async function humForFind() {
  if (Find.busy) return;
  await Eng.init();
  try { await Rec.arm(); } catch (e) { return toast("Couldn't use the microphone: " + e.message, 5000); }
  if (Rec.latencyMs == null && !(await syncTest(true))) return;
  const a = Eng.loop.on ? Eng.loop.a : Math.floor(Eng.cursor / 4) * 4, span = 8, keep = Object.assign({}, Eng.loop);
  Find.busy = true; Find.at = a / 4; renderFind(); clearPreview();
  Rec.chunks = []; Rec.on = true; Eng.loop = { on: false, a: keep.a, b: keep.b };
  Eng.rebuild(); Eng.play(a, { countIn: true }); toast(`After the clicks: ${Find.kind === "drums" ? "beatbox" : "hum"} for 2 bars.`, 3000);
  await new Promise(res => { const w = () => (Eng.beatNow() >= a + span + 0.3 || !Eng.playing) ? res() : setTimeout(w, 50); setTimeout(w, 300); });
  Rec.on = false; Eng.stop(); Eng.loop = keep;
  const ch = Rec.chunks; Find.busy = false;
  if (!ch.length) { renderFind(); return toast("Nothing recorded."); }
  const sr = Eng.ctx.sampleRate, t0 = ch[0].t, y = new Float32Array(Math.ceil((ch[ch.length - 1].t - t0) * sr) + 4096);
  for (const c of ch) y.set(c.d, Math.round((c.t - t0) * sr));
  const lat = Rec.latency() / 1000, q = [];
  if (Find.kind === "drums") {
    const hits = (await (await api(`/api/blocks/beatbox?sr=${sr}`, { method: "POST", body: y.buffer })).json()).hits;
    for (const h of hits) { const b = Eng.beatAt(t0 + h[0] - lat).beat - a; if (b > -0.2 && b < span) q.push([Math.max(0, b), 0.25, h[2], h[1]]); }
  } else {
    const ns = (await (await api(`/api/blocks/transcribe?mode=pitch&sr=${sr}`, { method: "POST", body: y.buffer })).json()).notes;
    for (const n of ns) { const b = Eng.beatAt(t0 + n[0] - lat).beat - a; if (b > -0.2 && b < span) q.push([Math.max(0, b), n[1] / spb(), Math.round(n[2]), n[3]]); }
  }
  if (!q.length) { renderFind(); return toast("No sounds heard: is the mic on? (watch the green level bar)", 4000); }
  Find.query = q; search();
}
function clearPreview(quiet) {
  if (!Find.preview) return;
  P.rows = P.rows.filter(r => !r.temp); P.patterns = P.patterns.filter(p => !p.temp); P.blocks = P.blocks.filter(b => !b.temp);
  if (Find.preview.loop) Eng.loop = Find.preview.loop;
  Find.preview = null; if (!quiet) { Eng.stop(); Eng.rebuild(); drawTimeline(); renderFind(); }
}
async function patternNotes(res) {
  const center = Find.query && Find.kind !== "drums" ? Find.query.map(n => n[2]).sort((a, b) => a - b)[Math.floor(Find.query.length / 2)] : "";
  return (await (await api(`/api/blocks/pattern/${res.id}?tonic=${P.tonic}&mode=${P.mode}${center !== "" ? `&center=${center}` : ""}`)).json()).notes;
}
const DRUM_ROW_NOTE = n => ({ 35: 36, 44: 42, 40: 38, 37: 38 }[n] || n);
function rowsFor(kind, notes, temp) {  // the rows a pattern goes on: drums one row per drum, anything else one row
  if (kind === "drums") {
    const kit = (P.rows.find(r => r.kind === "drum" && !r.temp) || {}).sound || "kit:ptt", by = {};
    for (const n of notes) { const d = DRUM_ROW_NOTE(n[2]); (by[d] = by[d] || []).push(d === 42 && n[2] === 46 ? [n[0], 0.5, 42, n[3]] : [n[0], d === 42 ? 0.25 : 0.25, d, n[3]]); }
    return Object.entries(by).map(([d, ns]) => {
      d = +d; let r = temp ? null : P.rows.find(x => x.kind === "drum" && x.drum === d);
      if (!r) { r = { id: uid(), kind: "drum", name: (S.drums.find(x => x.note === d) || { name: "Drum " + d }).name, sound: kit, drum: d, vol: 0.8, temp: temp || undefined }; P.rows.push(r); }
      return [r, ns];
    });
  }
  const selRow = row(sel.row);
  let r = !temp && selRow && selRow.kind === "pitch" ? selRow : null;
  if (!r) { r = { id: uid(), kind: "pitch", name: KIND_NAMES[kind], sound: selRow && selRow.kind === "pitch" ? selRow.sound : KIND_SOUND[kind], vol: 0.8, temp: temp || undefined }; P.rows.push(r); }
  return [[r, notes]];
}
async function previewPattern(res) {
  clearPreview(true); await Eng.init();
  const notes = await patternNotes(res), keep = Object.assign({}, Eng.loop);
  for (const [r, ns] of rowsFor(Find.kind, notes, true)) {
    const p = { id: uid(), name: "Preview", row: r.id, bars: 2, notes: ns, tidy: 0, grid: 0.25, temp: true };
    P.patterns.push(p); P.blocks.push({ id: uid(), row: r.id, pattern: p.id, bar: Find.at, temp: true });
  }
  Find.preview = { id: res.id, loop: keep };
  Eng.loop = { on: true, a: Find.at * 4, b: Find.at * 4 + 8 };
  Eng.rebuild(); await Promise.all(Object.values(Eng.buf)); drawTimeline(); renderFind();
  Eng.play(Eng.loop.a);
}
async function usePattern(res) {
  const notes = await patternNotes(res); clearPreview(true);
  change(() => {
    let first = null;
    for (const [r, ns] of rowsFor(Find.kind, notes, false)) {
      const p = { id: uid(), name: res.name.slice(0, 60), row: r.id, bars: 2, notes: ns, tidy: 0, grid: 0.25, fromSong: res.src === "song" || undefined };
      P.patterns.push(p); const b = { id: uid(), row: r.id, pattern: p.id, bar: Find.at }; P.blocks.push(b); first = first || b;
    }
    if (first) { sel.block = first.id; sel.row = first.row; }
  });
  toast(`Added at bar ${Find.at + 1}. It's a normal block: edit it, copy it (Ctrl+D), make it unique…`, 4000);
}
$("#fileBtn").onclick = e => menu(e, [["New song…", newDialog], ["Open…", openDialog], ["Import MIDI into this song…", () => $("#midiFile").click()],
  ["Song settings (tempo, key)…", settingsDialog], ["Restore a backup…", restoreDialog]]);
async function restoreDialog() {
  const bs = (await (await api(`/api/blocks/backups/${encodeURIComponent(P.name)}`)).json()).backups;
  let local = null; try { local = JSON.parse(localStorage.getItem("blocks-local-" + P.name) || "null"); } catch (e) {}
  const opts = (local ? [`<option value="local">Kept in this window: ${new Date(local.savedAt || 0).toLocaleString()}</option>`] : [])
    .concat(bs.map(b => `<option value="${esc(b.file)}">${new Date(b.saved * 1000).toLocaleString()}</option>`));
  dlg(`<h2>Restore a backup</h2><p>A backup is kept every few minutes while you work (the last 40). Restoring keeps your current version
    one Ctrl+Z away.</p>${opts.length ? `<select id="bkSel" size="10" style="width:100%">${opts.join("")}</select>` : "<p>No backups yet: they start after a few minutes of work.</p>"}`,
    opts.length ? async () => {
      const v = $("#bkSel").value; if (!v) return false;
      const data = v === "local" ? local : await (await api(`/api/blocks/backups/${encodeURIComponent(P.name)}/${v}`)).json();
      const name = P.name; change(() => { P = Object.assign(data, { name }); fixSel(); }); toast("Backup restored. Ctrl+Z takes you back.");
    } : null);
}
$("#viewBtn").onclick = e => menu(e, [
  ["Text: larger", () => { VIEW.fs = Math.min(20, VIEW.fs + 1); applyView(true); drawAll(); }], ["Text: smaller", () => { VIEW.fs = Math.max(10, VIEW.fs - 1); applyView(true); drawAll(); }],
  ["Rows: taller", () => { VIEW.rowh = Math.min(64, VIEW.rowh + 4); applyView(true); drawAll(); }], ["Rows: shorter", () => { VIEW.rowh = Math.max(26, VIEW.rowh - 4); applyView(true); drawAll(); }],
  ["Names column: wider", () => { VIEW.hdw = Math.min(700, VIEW.hdw + 40); applyView(true); drawAll(); }], ["Names column: narrower", () => { VIEW.hdw = Math.max(200, VIEW.hdw - 40); applyView(true); drawAll(); }],
  ["Editor: taller", () => { VIEW.edh = Math.min(innerHeight - 140, VIEW.edh + 60); applyView(true); drawEditor(); }], ["Editor: shorter", () => { VIEW.edh = Math.max(90, VIEW.edh - 60); applyView(true); drawEditor(); }],
  ["Reset the layout", () => { Object.assign(VIEW, { hdw: 290, rowh: 34, fs: 13, edh: 280 }); applyView(true); drawAll(); }]]);
$("#exportBtn").onclick = e => menu(e, [["MIDI: whole song (for FL Studio)", () => exportMidi()], ["MIDI: selected row only", () => sel.row ? exportMidi(sel.row) : toast("Select a row first (its ● button).")],
  ["WAV: your parts mixed", exportWav]]);
addEventListener("keydown", e => {
  if (e.target.matches && e.target.matches("input,select,textarea")) return;
  if (edHover && !(e.code === "Space") && noteKeys(e)) return;
  if (e.code === "Space") { e.preventDefault(); playToggle(); }
  else if (e.key === "r" || e.key === "R") $("#recBtn").click();
  else if (e.key === "l" || e.key === "L") $("#loopBtn").click();
  else if (e.key === "m" || e.key === "M") $("#metBtn").click();
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? redo() : undo(); }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") { e.preventDefault(); redo(); }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "d") { e.preventDefault(); const g = selected(); if (g.length) { const [a, z] = span(g); change(() => dupGroup(g, z - a)); } }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "c") { const g = selected(); if (g.length) { const a = span(g)[0]; CLIP = g.map(b => ({ row: b.row, pattern: b.pattern, dbar: b.bar - a })); toast(`${g.length} block${g.length > 1 ? "s" : ""} copied: Ctrl+V pastes at the playhead.`); } }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "v") { if (CLIP && CLIP.length) { const at = Math.floor(Eng.beatNow() / 4); change(() => { const made = CLIP.filter(c => row(c.row) && pat(c.pattern)).map(c => ({ id: uid(), row: c.row, pattern: c.pattern, bar: at + c.dbar })); P.blocks.push(...made); SEL.clear(); made.forEach(m => SEL.add(m.id)); sel.block = made[0] ? made[0].id : null; }); } }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "a") { e.preventDefault(); SEL.clear(); P.blocks.forEach(b => SEL.add(b.id)); sel.block = P.blocks[0] ? P.blocks[0].id : null; drawAll(); }
  else if (e.key === "Escape") { SEL.clear(); drawTimeline(); }
  else if (e.key === "Delete" || e.key === "Backspace") { const g = selected(); if (g.length) change(() => { const ids = new Set(g.map(b => b.id)); P.blocks = P.blocks.filter(b => !ids.has(b.id)); P.patterns = P.patterns.filter(p => uses(p.id)); SEL.clear(); sel.block = null; }); }
});
(function split() {  // drag the bar between the blocks and the editor
  $("#split").addEventListener("mousedown", e => { const y0 = e.clientY, h0 = $("#ed").offsetHeight; const mv = ev => { VIEW.edh = Math.max(90, Math.min(innerHeight - 140, h0 - (ev.clientY - y0))); applyView(); }; const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); applyView(true); drawEditor(); }; addEventListener("mousemove", mv); addEventListener("mouseup", up); });
})();
addEventListener("resize", () => drawEditor());

// ------------------------------------------------------------------ dialogs, import, export
function dlg(html, onOk) {
  $("#dlgIn").innerHTML = html + `<div class="btns"><button id="dlgCancel">Cancel</button>${onOk ? `<button id="dlgOk" class="on">OK</button>` : ""}</div>`;
  $("#dlg").style.display = "flex"; $("#dlgCancel").onclick = () => $("#dlg").style.display = "none";
  if (onOk) $("#dlgOk").onclick = async () => { if ((await onOk()) !== false) $("#dlg").style.display = "none"; };
}
function newDialog() {
  dlg(`<h2>New song</h2><label>Name</label><input id="nName" placeholder="Safety Off v2">
    <label>Reference song (its parts play along, for timing and feel; your parts are your own)</label>
    <select id="nRef"><option value="">None</option>${REFS.map(r => `<option value="${r.slug}" ${r.slug === "pull-the-trigger" ? "selected" : ""}>${esc(r.title)} (${r.bpm} BPM${r.tempo_question ? ", or double" : ""})</option>`).join("")}</select>`,
    async () => {
      const n = $("#nName").value.trim(); if (!n) { toast("Give it a name."); return false; }
      P = blank(n, $("#nRef").value || null); hist.undo = []; hist.redo = []; sel = { block: null, row: null };
      const ref = refOf(); if (ref) { for (const st of ref.stems) if (["sw/drums", "sw/bass", "sw/piano", "sw/other", "sw/guitar"].includes(st.id)) P.ref.stems[st.id] = { on: st.id !== "sw/drums", vol: 0.8 }; }
      localStorage.setItem("blocks-last", n); await Eng.init(); after();
      toast("New song. Start with + Drum (one row per drum) or + Instrument.", 4000);
    });
}
async function openDialog() {
  const ps = (await (await api("/api/blocks/projects")).json()).projects;
  dlg(`<h2>Open a song</h2>${ps.length ? `<select id="oSel" size="8" style="width:100%">${ps.map(p => `<option>${esc(p.name)}</option>`).join("")}</select>` : "<p>No songs yet: make a new one.</p>"}`,
    ps.length ? async () => { const n = $("#oSel").value; if (!n) return false; await openProject(n); } : null);
}
async function openProject(n) {
  P = await (await api(`/api/blocks/projects/${encodeURIComponent(n)}`)).json(); P.name = n;
  try {  // newer work kept in this window than on disk (MouthMixer closed before it saved): offer it back
    const l = JSON.parse(localStorage.getItem("blocks-local-" + n) || "null");
    if (l && (l.savedAt || 0) > (P.savedAt || 0) + 1500 && confirm(`"${n}" has newer changes kept in this window (from ${new Date(l.savedAt).toLocaleString()}) than the saved song. Restore them?`)) { P = l; P.name = n; setTimeout(save, 50); }
  } catch (e) {}
  hist.undo = []; hist.redo = []; sel = { block: null, row: null }; localStorage.setItem("blocks-last", n);
  await Eng.init(); Eng.rebuild(); drawAll(); loadContents(); $("#saved").textContent = "opened";
}
function settingsDialog() {
  dlg(`<h2>Song settings</h2><label>Tempo (BPM)${P.ref ? " — set by the reference" : ""}</label><input id="sBpm" type="number" step="0.1" value="${P.bpm}" ${P.ref ? "disabled" : ""}>
    <label>Key (for "snap to key" and the piano roll's highlighted notes)</label><div style="display:flex;gap:6px"><select id="sTon">${NOTE.map((n, i) => `<option value="${i}" ${i === P.tonic ? "selected" : ""}>${n}</option>`).join("")}</select>
    <select id="sMode"><option ${P.mode === "minor" ? "selected" : ""}>minor</option><option ${P.mode === "major" ? "selected" : ""}>major</option></select></div>`,
    () => change(() => { if (!P.ref) P.bpm = +$("#sBpm").value || P.bpm; P.tonic = +$("#sTon").value; P.mode = $("#sMode").value; }));
}
function alignDialog() {
  dlg(`<h2>Line up the original</h2><p>If the original's bar 1 isn't your bar 1, move it here. Nudge if it sounds a hair early or late.</p>
    <label>The original starts at your bar</label><input id="aOff" type="number" value="${(P.ref.offsetBars || 0) + 1}">
    <label>Nudge (ms, + = later)</label><input id="aNud" type="number" step="5" value="${P.ref.nudgeMs || 0}">`,
    () => change(() => { P.ref.offsetBars = (+$("#aOff").value || 1) - 1; P.ref.nudgeMs = +$("#aNud").value || 0; }));
}
$("#midiFile").onchange = async e => {
  const f = e.target.files[0]; e.target.value = ""; if (!f) return;
  let rows; try { rows = (await (await api(`/api/blocks/import-midi?bpm=${P.bpm}`, { method: "POST", body: await f.arrayBuffer() })).json()).rows; } catch (err) { return toast(err.message, 5000); }
  change(() => {
    for (const ir of rows) {
      const r = ir.kind === "drum" ? { id: uid(), kind: "drum", name: ir.name, sound: "kit:ptt", drum: ir.drum, vol: 0.8 } : { id: uid(), kind: "pitch", name: ir.name, sound: guessInst(ir.name), vol: 0.8 };
      P.rows.push(r);
      // cut into 4-bar blocks; identical chunks share one pattern (linked copies, like you'd build it by hand)
      const end = Math.max(...ir.notes.map(n => n[0])) + 1, seen = {};
      for (let b0 = 0; b0 * 4 < end; b0 += 4) {
        const ns = ir.notes.filter(n => n[0] >= b0 * 4 && n[0] < (b0 + 4) * 4).map(n => [Math.round((n[0] - b0 * 4) * 1000) / 1000, n[1], n[2], n[3]]);
        if (!ns.length) continue;
        const key = JSON.stringify(ns.map(n => [n[0], n[2]]));
        if (!seen[key]) { const p = { id: uid(), name: `${ir.name} ${Object.keys(seen).length + 1}`, row: r.id, bars: 4, notes: ns, tidy: 0, grid: 0.25 }; P.patterns.push(p); seen[key] = p.id; }
        P.blocks.push({ id: uid(), row: r.id, pattern: seen[key], bar: b0 });
      }
    }
  });
  toast(`Imported ${rows.length} row${rows.length > 1 ? "s" : ""}, cut into 4-bar blocks (repeats are linked copies).`, 4000);
};
function guessInst(n) { n = n.toLowerCase(); const m = [["bass", "sfz:bass_finger@ptt"], ["sax", "sfz:tenor_sax@ptt"], ["trumpet", "sfz:trumpet_ff@ptt"], ["electric piano", "synth:epiano_cyn"], ["piano", "sfz:piano@cyn"], ["cello", "sfz:cellos_spic@ptt"], ["string", "sfz:violins_spic@ptt"], ["guitar", "sfz:hollow_dry"], ["organ", "synth:organ_cyn@cyn"], ["flute", "sfz:flute"], ["horn", "sfz:horn"], ["pad", "synth:super_pad"]]; return (m.find(([k]) => n.includes(k)) || [0, "sfz:piano@cyn"])[1]; }
async function exportMidi(rowId) {
  const r = await api(`/api/blocks/export-midi${rowId ? "?row=" + rowId : ""}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(P) });
  download(await r.blob(), `${P.name}${rowId ? " - " + row(rowId).name : ""}.mid`);
}
async function exportWav() {
  await Eng.init(); toast("Mixing…", 20000);
  const sr = 44100, end = Math.max(...Eng.events.map(e => e.beat + Math.max(e.len, e.audio ? e.dur / spb() : 1)), 4) * spb() + 3, oc = new OfflineAudioContext(2, Math.ceil(end * sr), sr);
  const solo = P.rows.some(r => r.solo), gains = {};
  const chains = {}, fin = finishBus(oc, oc.destination), bus = { input: oc.createGain() };
  bus.input.gain.value = P.myVol ?? 1; bus.input.connect(fin.input);
  for (const r of P.rows) {
    const g = oc.createGain(); g.gain.value = (r.mute || (solo && !r.solo)) ? 0 : (r.vol ?? 0.8); g.connect(bus.input); gains[r.id] = g;
    if (r.kind === "audio") { chains[r.id] = vocalChain(oc, g); chains[r.id].set(r.fx); }
  }
  for (const e of Eng.events) {
    if (e.audio) { await Eng.loadAudio(e.id); Eng.playAudio(e, e.beat * spb(), 0, oc, chains[e.r].input); continue; }
    const r = row(e.r), s = Eng.sampleFor(r, e.n), b = await Eng.load(s.sound, s.pitch, e.n[3]); if (!b) continue;
    const src = oc.createBufferSource(); src.buffer = b; src.playbackRate.value = s.rate; const g = oc.createGain(); g.gain.value = (b.norm || 1) * Math.min(1.4, e.n[3] / (e.n[3] >= 88 ? 110 : 64));
    src.connect(g); g.connect(gains[r.id]); const when = e.beat * spb(); src.start(when);
    if (e.len > 0) { const t = when + e.len * spb(); g.gain.setValueAtTime(g.gain.value, t); g.gain.linearRampToValueAtTime(0.0001, t + 0.07); src.stop(t + 0.09); }
  }
  const buf = await oc.startRendering(), L = buf.getChannelData(0), R = buf.getChannelData(1);
  let pk = 0; for (let i = 0; i < L.length; i++) pk = Math.max(pk, Math.abs(L[i]), Math.abs(R[i]));
  const k = pk > 0.95 ? 0.95 / pk : 1, out = new DataView(new ArrayBuffer(44 + L.length * 4));
  const ws = (o, s) => [...s].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
  ws(0, "RIFF"); out.setUint32(4, 36 + L.length * 4, true); ws(8, "WAVEfmt "); out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 2, true);
  out.setUint32(24, sr, true); out.setUint32(28, sr * 4, true); out.setUint16(32, 4, true); out.setUint16(34, 16, true); ws(36, "data"); out.setUint32(40, L.length * 4, true);
  for (let i = 0; i < L.length; i++) { out.setInt16(44 + i * 4, Math.max(-1, Math.min(1, L[i] * k)) * 32767, true); out.setInt16(46 + i * 4, Math.max(-1, Math.min(1, R[i] * k)) * 32767, true); }
  download(new Blob([out], { type: "audio/wav" }), `${P.name}.wav`); toast("WAV saved to your Downloads.");
}
function download(blob, name) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); }
function help() {
  dlg(`<h2>Help</h2><p><b>Something not right?</b> Pick what you're hearing:</p>
    <details><summary><b>My voice sounds echoed / like a room</b></summary><ol>
      <li>Get close: about a fist (10-15 cm) from the mic. Close up, your voice is much louder than the room's echo.</li>
      <li>Soften the room: sing facing a wardrobe full of clothes, or hang a duvet / blanket behind and around you. Hard walls make the echo.</li>
      <li>Turn off any effects / "enhancements" for the mic in Windows (Sound settings → your mic → Properties).</li>
      <li>Then select the vocal block and press <b>✨ Clean up echo</b>: an AI takes the room out of the take (your original stays under Take).</li>
      <li>Add space back on purpose with <b>Room</b> and <b>Echo</b>: a dry take plus a little reverb sounds like a studio; a roomy take doesn't.</li></ol></details>
    <details><summary><b>My voice is quiet</b></summary><ol>
      <li>Watch the green bar at the top while you sing your loudest line: it should reach about two-thirds, never the end.</li>
      <li>Too low? Windows Sound settings → Input → your mic → raise Volume. Then get a little closer.</li>
      <li>Blocks also evens each take out on playback, and the <b>Your parts</b> "All" slider turns everything you made up at once.</li></ol></details>
    <details><summary><b>My recording is late / early</b></summary><ol>
      <li>Do <b>Mic timing</b> (top bar) with the headphones you record with. Do it again whenever you change headphones (Bluetooth adds a lot of delay).</li>
      <li>For an old take: select its block, set <b>Timing</b> in the editor (−200 ms moves it earlier).</li></ol></details>
    <details><summary><b>What I hummed / beatboxed comes out jumbled</b></summary><ol>
      <li>Use <b>🔍 Find</b>: hum or beatbox 2 bars, and pick a clean, established pattern that matches its shape (melody, bass, chords, riff or drums). It goes in as a normal, editable block.</li>
      <li>Or keep your take and raise <b>Tidy</b> in the editor (pulls timing onto the beat), or Shift+drag a box to select stray notes and press Delete.</li>
      <li>For beats: record each drum on its own row (kick row, snare row…), it's far cleaner than all at once.</li></ol></details>
    <details><summary><b>Nothing plays / I can't hear something</b></summary><ol>
      <li>Check the row's <b>M</b> (mute) and <b>S</b> (solo) buttons, and both <b>All</b> volume sliders.</li>
      <li>The original's parts only play when switched <b>On</b>.</li>
      <li>A brand-new sound may skip its first note while it loads; press play again.</li></ol></details>
    <details><summary><b>It sounds distorted</b></summary><ol><li>Lower the mic level in Windows (the green bar shouldn't hit the end), and lower the loudest rows' volume.</li></ol></details>
    <h2 style="margin-top:16px">How it works</h2><ol>
    <li><b>Song ▾ → New song</b>, pick a reference (e.g. Pull the Trigger). Its parts appear at the top: switch on the ones you want to hear. What's on also plays while you record, for timing.</li>
    <li><b>+ Drum</b> adds one drum (kick, snare, hi-hat…): one row each, so you record each drum on its own. <b>+ Instrument</b> adds a melody, bass, horns… row; pick its sound.</li>
    <li>Drag on the bar numbers to mark a few bars (that's the loop). Press a row's <b>●</b>, then <b>Record</b> (R). One bar of clicks, then the loop plays round and round: do your part each time; every time round is a take. Press Record again to stop.</li>
    <li>Your part appears as a <b>block</b>. Click it to edit it below: drums on a step grid, notes on a piano roll. <b>Tidy</b> moves your timing toward the beat. <b>Take</b> picks another time round.</li>
    <li>In the editor, <b>Shift+drag</b> a box to select notes (Shift+click a note: add / remove it; Ctrl+A: all). Drag a selected note to move them all; <b>Ctrl+C</b>, point where they should go, <b>Ctrl+V</b>; Delete removes them. With the mouse over the editor these keys work on notes, over the blocks on blocks.</li>
    <li><b>🔍 Find</b>: hum or beatbox 2 bars over the song (or use a selected block, or just browse), and get established patterns that match: drums from real drummers, chords and bass made for Persona-style songs, and parts from thousands of real songs (marked ⚠: change those before releasing). ▶ previews it over your song; + Use adds it as a block.</li>
    <li>Select several blocks: <b>Shift+click</b> or <b>Ctrl+click</b> them, or <b>drag a box</b> on empty space (Ctrl+A: all, Esc: none). Then <b>Ctrl+D</b> duplicates them after themselves, drag moves them, Ctrl+drag copies them, <b>Ctrl+C / Ctrl+V</b> pastes them at the playhead, Delete removes them.</li>
    <li>Build the song: <b>drag</b> a block to move it, <b>Ctrl+drag</b> to copy it (copies stay linked: fix one, all change), right-click for <b>Make unique</b>, delete, loop. A short block laid over a longer one plays instead of it there: that's how you add <b>fills</b> and transitions.</li>
    <li>Everything plays live: edit while it loops. <b>Space</b> play/stop, <b>R</b> record, <b>L</b> loop, <b>M</b> click, <b>Ctrl+Z</b> undo, <b>Ctrl+D</b> duplicate, <b>Delete</b>.</li>
    <li>Done: <b>Export ▾</b> → MIDI for FL Studio, or a WAV of your parts. Songs save by themselves.</li></ol>
    <p><b>Mic timing</b> (top bar): do it once with your headphones on, so recordings land exactly on the beat. Use headphones always, or the original leaks into your recording.</p>`);
}

// ------------------------------------------------------------------ start
(async function start() {
  S = await (await api("/api/blocks/sounds")).json();
  REFS = (await (await api("/api/blocks/refs")).json()).refs;
  const lat = localStorage.getItem("blocks-latency-ms"); if (lat != null) Rec.latencyMs = +lat;
  else try { const s = await (await fetch("/api/settings")).json(); if (s.latency_measured) Rec.latencyMs = s.vocal_latency_ms; } catch (e) {}
  showLatency();
  const last = localStorage.getItem("blocks-last");
  if (last) { try { await openProject(last); return; } catch (e) {} }
  P = blank("Untitled", null); drawAll(); newDialog();
})();
