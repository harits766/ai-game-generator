import { esc, chip, timer, intro, wait, bar, btn, changed, sfx, splash, vibe, confetti, endCard, dur, addGains, sendGuess, newGuesses, memo, sameWord, almost } from './common.js';
import { GAMBAR } from '../data.js';
import { fresh, shuffle, teamName } from '../ui.js';

const DUR = (C) => dur(C, 'gambar', 'draw', 75);
const COLORS = ['#1b1233', '#ef4444', '#3b82f6', '#22c55e', '#f59e0b', '#ffffff'];
const PTS = [10, 8, 7, 6, 5, 4, 3];
const W = 800, H = 600;
const EMPTY = { ok: [], feed: [] };
let pen = 0; // selected color on the drawer's phone

const g = {
  id: 'gambar', name: 'Gambar Kilat', like: 'Pictionary', group: 'battle',
  timers: [{ k: 'draw', label: 'Waktu gambar', def: 75 }],
  blurb: 'Satu orang gambar di HP, yang lain adu cepet nebak.',
  steps: ['Gantian jadi penggambar. Kata rahasianya cuma muncul di HP dia.', 'Gambarnya langsung kelihatan di semua layar. Ga boleh nulis huruf atau angka!', 'Ketik tebakan di HP, boleh berkali-kali. Makin cepet bener, makin gede poinnya.', 'Penggambar dapet +2 tiap ada yang bener (maks 10).'],
  say: 'Gambar Kilat! Ga perlu jago gambar, yang penting kebaca',
  min: 3,
  async start(C) { await C.H.setStage('gambar', { phase: 'intro' }); },
  host(C) {
    const st = C.stage;
    if (st.phase === 'intro') return intro(g) + bar(btn('next', 'Mulai gambar', 'primary xl'));
    if (st.phase === 'end') return endCard(C, 'Juara Gambar Kilat', st.gains) + bar(btn('toMenu', 'Menu', 'primary'));
    if (st.phase === 'reveal') return revealHtml(C) + bar(st.turn < st.of ? btn('next', 'Penggambar berikutnya', 'primary xl') : btn('finish', 'Lihat juara', 'primary xl'));
    return `<div class="card center">${head(C)}${timer(st.endsAt, DUR(C))}${board()}<div id="ghint" class="ghint">${esc(st.hint)}</div><div id="gfeed">${feed(C)}</div></div>`
      + bar(btn('reveal', 'Buka jawaban'), btn('reword', 'Ganti kata'), btn('next', 'Ganti penggambar'));
  },
  hostMount: (el, C) => paint(el, C),
  hostActs: {
    next: (C) => next(C),
    reword: (C) => next(C, C.stage.drawer),
    reveal: (C) => C.once('rev', () => reveal(C)),
    finish: (C) => C.H.patch({ phase: 'end', gains: C.H.mem.gains || {} }),
  },
  tick(C) {
    const st = C.stage;
    if (st.phase !== 'draw') return;
    judge(C);
    const guessers = C.active.filter((p) => p.id !== st.drawer);
    const all = guessers.length > 0 && guessers.every((p) => (C.H.mem.ok || []).includes(p.id));
    if (all || C.now() > st.endsAt + 300) return C.once('rev', () => reveal(C));
    if (C.now() > st.endsAt - DUR(C) / 2) C.once('hint', () => C.H.patch({ hint: mask(C.H.mem.word, true) }));
  },
  player(C) {
    const st = C.stage;
    if (st.phase === 'intro') return intro(g);
    if (st.phase === 'end') return endCard(C, 'Juara Gambar Kilat', st.gains);
    if (st.phase === 'reveal') return revealHtml(C);
    if (st.phase !== 'draw') return wait();
    if (C.me.id === st.drawer) return `<div class="card gdraw"><div class="center"><small class="muted">Gambar ini, jangan ditulis:</small><div class="gword">${esc((C.secret || {}).word || '...')}</div></div>${timer(st.endsAt, DUR(C), false)}
      ${board()}<div class="gtools">${COLORS.map((c, i) => `<button class="gcol ${i === 5 ? 'er' : ''} ${i === pen ? 'sel' : ''}" data-act="pen" data-arg="${i}" style="background:${c}" aria-label="${i === 5 ? 'Penghapus' : 'Warna ' + (i + 1)}">${i === 5 ? 'Hapus' : ''}</button>`).join('')}
      <button class="btn sm" data-act="undo">Batalin</button><button class="btn sm" data-act="wipe">Kosongin</button></div><div id="gfeed">${feed(C)}</div></div>`;
    const done = okList(st).includes(C.me.id);
    return `<div class="card center">${head(C)}${timer(st.endsAt, DUR(C), false)}${board()}<div id="ghint" class="ghint">${esc(st.hint)}</div>
      ${done ? '<div class="card center result good"><h2>Bener! Jangan dibocorin ya</h2></div>' : `<form class="grow" data-guess><input id="gin" class="big-input" maxlength="40" autocomplete="off" placeholder="Tebakan lu..."><button type="button" class="btn primary" data-act="guess">Tebak</button></form><p id="gfb" class="gfb"></p>`}
      <div id="gfeed">${feed(C)}</div></div>`;
  },
  // Everything that changes while people type or draw goes through pupdate, so the phone keyboard and the pen never reset.
  psig: (C) => JSON.stringify([C.stage.k, C.stage.phase, C.secret, okList(C.stage).includes(C.me.id), C.stage.phase === 'draw' ? 0 : C.stage.gains]),
  playerMount(el, C) {
    paint(el, C);
    const f = el.querySelector('[data-guess]');
    if (f) f.addEventListener('submit', (e) => { e.preventDefault(); g.playerActs.guess(C); });
    if (C.stage.phase === 'draw' && C.me.id === C.stage.drawer) drawing(el.querySelector('#gcv'), C);
  },
  pupdate(el, C) {
    paint(el, C);
    const set = (id, html) => { const x = el.querySelector(id); if (x && x.innerHTML !== html) x.innerHTML = html; };
    set('#gfeed', feed(C));
    set('#ghint', esc(C.stage.hint));
    const fb = (C.stage.fb || {})[C.me.id];
    set('#gfb', fb ? `"${esc(fb)}" dikit lagi!` : '');
  },
  playerActs: {
    guess: (C) => {
      const i = document.getElementById('gin');
      const t = i && i.value.trim();
      if (!t) return;
      i.value = '';
      i.focus();
      vibe(15);
      return sendGuess(C, { t });
    },
    pen: (C, i, el) => { pen = +i; el.parentNode.querySelectorAll('.gcol').forEach((b, k) => b.classList.toggle('sel', k === pen)); },
    undo: (C) => { const ks = Object.keys(strokes(C)).sort(); if (ks.length) return C.sendTo(strokePath(C, ks[ks.length - 1]), null); },
    wipe: (C) => C.sendTo(strokePath(C), null),
  },
  fx(C, prev) {
    const st = C.stage;
    if (!changed(C, prev)) {
      const me = C.me && C.me.id;
      const n = okList(st).length;
      if (n > okList(prev).length) { if (me && okList(st)[n - 1] === me) { sfx.good(); splash('BENER', 'good'); vibe([30, 40, 30]); } else sfx.pop(); }
      return;
    }
    if (st.phase === 'draw') { sfx.go(); if (C.me && C.me.id === st.drawer) { pen = 0; vibe([60, 40, 60]); } }
    if (st.phase === 'reveal') sfx.reveal();
    if (st.phase === 'end') { sfx.win(); confetti(); }
  },
};

const okList = (st) => (st && st.ok) || [];
const board = () => `<canvas id="gcv" class="gcv" width="${W}" height="${H}"></canvas>`;
const head = (C) => { const p = C.pl(C.stage.drawer); return `<div class="qmeta">Gambar ${C.stage.turn}/${C.stage.of}</div><p>${chip(p)} dari ${esc(teamName(p.team))} lagi gambar</p>`; };
const feed = (C) => {
  const st = C.stage;
  return `<div class="chips gfeed">${okList(st).map((id) => chip(C.pl(id), ' bener')).join('')}${(st.feed || []).map((x) => `<span class="chip">${esc(C.pl(x.id).av)} ${esc(x.t)}</span>`).join('')}</div>`;
};
const mask = (w, first) => w.split(' ').map((x) => [...x].map((c, i) => (first && i === 0 ? c.toUpperCase() : '_')).join(' ')).join('   ');

// ---------- strokes: in/<k>/<drawer>/s/<key> = { c: color, p: "x,y x,y" } in 0-999 coordinates ----------
const strokes = (C) => ((C.inputs[C.stage.drawer] || {}).s) || {};
const strokePath = (C, key) => `in/${C.stage.k}/${C.me.id}/s${key ? '/' + key : ''}`;

function paint(el, C) {
  const cv = el.querySelector('#gcv');
  if (!cv) return;
  const x = cv.getContext('2d');
  x.fillStyle = '#fff';
  x.fillRect(0, 0, W, H);
  x.lineCap = x.lineJoin = 'round';
  const all = strokes(C);
  Object.keys(all).sort().forEach((key) => {
    const s = all[key];
    const pts = String((s && s.p) || '').split(' ').map((p) => p.split(',').map(Number)).filter((p) => p.length === 2 && p.every(Number.isFinite));
    if (!pts.length) return;
    x.strokeStyle = COLORS[s.c] || COLORS[0];
    x.lineWidth = s.c === 5 ? 44 : 9;
    x.beginPath();
    x.moveTo((pts[0][0] / 999) * W, (pts[0][1] / 999) * H);
    pts.forEach((p) => x.lineTo((p[0] / 999) * W, (p[1] / 999) * H));
    if (pts.length === 1) x.lineTo((pts[0][0] / 999) * W + 0.1, (pts[0][1] / 999) * H);
    x.stroke();
  });
}

function drawing(cv, C) {
  if (!cv) return;
  let cur = null, seq = 0, lastSend = 0, tmr = 0;
  const key = () => 's' + Math.round(C.now()).toString(36).padStart(9, '0') + (seq++ % 36).toString(36);
  const at = (e) => { const r = cv.getBoundingClientRect(); const f = (v, a, n) => Math.max(0, Math.min(999, Math.round(((v - a) / n) * 999))); return `${f(e.clientX, r.left, r.width)},${f(e.clientY, r.top, r.height)}`; };
  // The key is fixed per stroke, so resending while drawing only replaces the unfinished piece (max 60 points).
  const flush = () => { clearTimeout(tmr); tmr = 0; lastSend = Date.now(); if (cur) C.sendTo(strokePath(C, cur.key), { c: cur.c, p: cur.p.join(' ') }); };
  cv.addEventListener('pointerdown', (e) => { e.preventDefault(); try { cv.setPointerCapture(e.pointerId); } catch {} cur = { key: key(), c: pen, p: [at(e)] }; flush(); });
  cv.addEventListener('pointermove', (e) => {
    if (!cur) return;
    const p = at(e);
    if (p === cur.p[cur.p.length - 1]) return;
    cur.p.push(p);
    if (cur.p.length >= 60) { flush(); cur = { key: key(), c: cur.c, p: [p] }; return; }
    if (Date.now() - lastSend > 80) flush(); else if (!tmr) tmr = setTimeout(flush, 80);
  });
  const up = () => { if (cur) flush(); cur = null; };
  cv.addEventListener('pointerup', up);
  cv.addEventListener('pointercancel', up);
}

// ---------- host ----------
async function next(C, same) {
  const mem = C.H.mem;
  if (!mem.of) {
    // Alternate kubu so both sides draw equally often.
    const A = shuffle(C.byTeam('A')), B = shuffle(C.byTeam('B'));
    const q = [];
    while (A.length || B.length) { if (A.length) q.push(A.pop().id); if (B.length) q.push(B.pop().id); }
    mem.queue = q.slice(0, 10);
    mem.of = mem.queue.length;
  }
  mem.queue = mem.queue || [];
  let drawer = same || mem.queue.shift();
  while (drawer && !C.players[drawer]) drawer = mem.queue.shift();
  if (!drawer) return C.H.setStage('gambar', { phase: 'end', gains: mem.gains || {} });
  const [word] = fresh('gambar', GAMBAR, 1);
  Object.assign(mem, { word, ok: [], feed: [], seen: {} });
  await C.H.secrets({ [drawer]: { word } });
  await C.H.setStage('gambar', { phase: 'draw', drawer, turn: mem.of - mem.queue.length, of: mem.of, hint: mask(word), endsAt: C.now() + DUR(C) });
}

function judge(C) {
  const mem = memo(C, EMPTY), st = C.stage;
  const list = newGuesses(C).filter((x) => x.id !== st.drawer && !mem.ok.includes(x.id) && x.t);
  if (!list.length) return;
  const up = {};
  for (const x of list) {
    if (mem.ok.includes(x.id)) continue;
    if (sameWord(x.t, mem.word)) { mem.ok.push(x.id); up['fb/' + x.id] = null; continue; }
    const close = almost(x.t, mem.word);
    up['fb/' + x.id] = close ? x.t : null;
    // Near misses stay private, otherwise the feed gives the answer away.
    if (!close) mem.feed = [...mem.feed, { id: x.id, t: String(x.t).slice(0, 40) }].slice(-8);
  }
  return C.H.patch({ ...up, ok: mem.ok, feed: mem.feed });
}

async function reveal(C) {
  const mem = memo(C, EMPTY), st = C.stage;
  const gains = {};
  mem.ok.forEach((id, i) => { gains[id] = PTS[Math.min(i, PTS.length - 1)]; });
  if (mem.ok.length && C.players[st.drawer]) gains[st.drawer] = Math.min(10, mem.ok.length * 2);
  await addGains(C, gains);
  await C.H.secrets(null);
  await C.H.patch({ phase: 'reveal', word: mem.word, gains });
}

function revealHtml(C) {
  const st = C.stage;
  const list = Object.entries(st.gains || {}).sort((a, b) => b[1] - a[1]);
  return `<div class="card center"><p class="muted">Jawabannya</p><div class="gword">${esc(st.word)}</div>${board()}
    ${list.length ? `<div class="chips" style="justify-content:center">${list.map(([id, n]) => chip(C.pl(id), ` ${id === st.drawer ? 'gambar ' : ''}+${n}`)).join('')}</div>` : '<p>Ga ada yang bener</p>'}</div>`;
}

export default g;
