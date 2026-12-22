import { esc, chip, timer, arr } from '../ui.js';
import { sfx, splash, confetti, vibe } from '../fx.js';
import { norm } from '../ui.js';

export { esc, chip, timer, arr, sfx, splash, confetti, vibe };

// Rules card shown on every screen during a game's intro phase.
export function intro(g, extra = '') {
  return `<div class="card intro">
    <div class="gtitle"><span class="ge">${g.emoji}</span><h2>${esc(g.name)}</h2></div>
    <p class="blurb">${esc(g.blurb)}</p>
    <ol class="steps">${g.steps.map((s) => `<li>${esc(s)}</li>`).join('')}</ol>${g.like ? `<p><small>Cara mainnya sejenis ${esc(g.like)}. Sigmagenk Arena dibuat sendiri dan ga berafiliasi dengan pemilik game lain.</small></p>` : ''}${extra}
  </div>`;
}
export const wait = (text = 'Tunggu host ya...', sub = '') => `<div class="card center waitcard"><div class="spinner"></div><p>${esc(text)}</p>${sub ? `<small class="muted">${sub}</small>` : ''}</div>`;
export const bar = (...btns) => `<div class="hostbar">${btns.filter(Boolean).join('')}</div>`;
export const btn = (act, label, cls = '', arg = '') => `<button class="btn ${cls}" data-act="${act}" ${arg !== '' ? `data-arg="${esc(arg)}"` : ''}>${label}</button>`;
export const answered = (C, ids) => {
  const list = ids || C.active.map((p) => p.id);
  const n = list.filter((id) => C.inputs[id] !== undefined).length;
  return { n, total: list.length, all: list.length > 0 && n >= list.length };
};
export const progress = (C, ids) => { const a = answered(C, ids); return `<div class="answered"><b>${a.n}</b>/${a.total} udah jawab</div>`; };
export function whoAnswered(C, ids) {
  const list = ids || C.active.map((p) => p.id);
  return `<div class="whogrid">${list.map((id) => { const p = C.pl(id); return `<span class="who ${C.inputs[id] !== undefined ? 'done' : ''}">${esc(p.av)}<small>${esc(p.name)}</small></span>`; }).join('')}</div>`;
}
// Phase-change hook helper: runs fn when stage phase/key changed vs prev.
export const changed = (C, prev) => !prev || prev.k !== C.stage.k || prev.phase !== C.stage.phase;
export const sortBy = (a, f) => [...a].sort((x, y) => f(y) - f(x));
export function endCard(C, title = 'Game Selesai!', gains) {
  const list = gains ? Object.entries(gains).filter(([, v]) => v).sort((a, b) => b[1] - a[1]).slice(0, 8) : [];
  return `<div class="card center"><h2>🏁 ${esc(title)}</h2>
    ${list.length ? `<ol class="board">${list.map(([id, v], i) => `<li style="--i:${i}"><span class="rank">${['🥇', '🥈', '🥉'][i] || i + 1}</span>${chip(C.pl(id))}<b>+${v}</b></li>`).join('')}</ol>` : ''}
  </div>`;
}

// Host-adjustable durations: each game lists `timers: [{ k, label, def }]` (seconds);
// the host edits them before the game starts and they live in meta/timers/<gameId>/<k>.
export function dur(C, gameId, k, def) {
  const v = C.meta && C.meta.timers && C.meta.timers[gameId] && C.meta.timers[gameId][k];
  return (v > 0 ? v : def) * 1000;
}

// Number of questions for AI rooms: the studio wrote meta/ai.rounds = how many items it generated.
export function rounds(C, gameId, def) {
  const ai = C.meta && C.meta.ai;
  const n = ai && ai.game === gameId && ai.rounds ? ai.rounds : def;
  return Math.max(3, Math.min(15, n));
}

// Firebase drops empty lists/objects, so H.mem can come back without them after a host reload. Put them back.
export function memo(C, defaults) {
  const mem = C.H.mem;
  for (const [k, v] of Object.entries(defaults)) if (mem[k] == null) mem[k] = structuredClone(v);
  return mem;
}

// Add points to players and to this game's running total (shown on the end card).
export async function addGains(C, gains) {
  const mem = C.H.mem;
  mem.gains = mem.gains || {};
  Object.entries(gains).forEach(([id, n]) => { mem.gains[id] = (mem.gains[id] || 0) + n; });
  await C.H.addPts(gains);
}

// ---------- typed guesses (Gambar Kilat, Teka-Teki Silang) ----------
// Each guess is its own child under in/<k>/<me>/g, so fast typing never overwrites a guess the host hasn't judged yet.
export const sendGuess = (C, v) => C.sendTo(`in/${C.stage.k}/${C.me.id}/g/n${Math.round(C.now())}`, { ...v, at: C.now() });
// Host only: guesses not judged yet, oldest first. mem.seen remembers judged ones across a host reload.
export function newGuesses(C) {
  const seen = (C.H.mem.seen = C.H.mem.seen || {});
  const out = [];
  for (const [id, v] of Object.entries(C.inputs)) {
    for (const [key, x] of Object.entries((v && v.g) || {})) {
      if (seen[id + key] || !x || !C.players[id]) continue;
      seen[id + key] = 1;
      out.push({ id, key, ...x });
    }
  }
  return out.sort((a, b) => a.at - b.at);
}
const tight = (s) => norm(s).replace(/ /g, '');
export const sameWord = (a, b) => tight(a) === tight(b);
// True when a guess is one or two typos away from the answer.
export function almost(a, b) {
  a = tight(a); b = tight(b);
  if (b.length < 4 || Math.abs(a.length - b.length) > 2) return false;
  let row = [...Array(b.length + 1).keys()];
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(next[j - 1] + 1, row[j] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    row = next;
  }
  return row[b.length] <= (b.length >= 8 ? 2 : 1);
}

// ---------- name roulette (Jujur atau Berani, Life Update) ----------
export const SPIN = 3200;
export const roulette = () => '<div class="roulette" id="roul"></div>';
// Stage needs { speaker, names, at }. onEnd runs once on every screen when the wheel stops.
export function mountSpin(el, C, onEnd) {
  const st = C.stage;
  const box = el.querySelector('#roul');
  if (!box) return;
  const names = st.names || [st.speaker];
  const endAt = st.at + SPIN;
  const face = (id, size) => { const p = C.pl(id); box.innerHTML = `<div><div style="font-size:${size}rem">${esc(p.av)}</div><div class="nm">${esc(p.name)}</div></div>`; };
  let last = -1;
  const tick = () => {
    if (!document.body.contains(box)) return;
    const now = C.now();
    if (now >= endAt) {
      face(st.speaker, 4);
      if (onEnd) onEnd();
      if (now - endAt > 600) return;
      sfx.win();
      if (C.me && C.me.id === st.speaker) { vibe([100, 50, 100]); splash('🎤 LU!'); } else confetti(40);
      return;
    }
    // Slows down as it approaches the end.
    const idx = Math.floor(Math.sqrt(Math.max(0, (now - st.at) / SPIN)) * 30) % names.length;
    if (idx !== last) { last = idx; face(names[idx], 3); sfx.tick(); }
    requestAnimationFrame(tick);
  };
  tick();
}
// Next person for the wheel: everyone gets a turn before anyone repeats.
export function nextSpeaker(C) {
  const mem = C.H.mem;
  mem.done = mem.done || [];
  let pool = C.active.filter((p) => !mem.done.includes(p.id));
  if (!pool.length) { mem.done = []; pool = C.active; }
  const speaker = pool[Math.floor(Math.random() * pool.length)].id;
  mem.done.push(speaker);
  return speaker;
}
