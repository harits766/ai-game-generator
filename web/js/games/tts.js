import { esc, chip, timer, intro, wait, bar, btn, changed, sfx, splash, vibe, confetti, endCard, dur, addGains, sendGuess, newGuesses, sameWord, memo } from './common.js';
import { TTS } from '../data.js';
import { shuffle } from '../ui.js';

const DUR = (C) => dur(C, 'tts', 'total', 300);
const EMPTY = { done: {}, hint: {}, gains: {} };
const SIZE = 12, WORDS = 12;
const pts = (len) => (len >= 8 ? 8 : 5);
let sel = 0; // selected clue on this phone

const g = {
  id: 'tts', name: 'Teka-Teki Silang', emoji: '✏️', group: 'battle',
  timers: [{ k: 'total', label: 'Waktu total', def: 300 }],
  blurb: 'Satu TTS dikeroyok bareng. Siapa cepet, kotaknya jadi milik kubunya.',
  steps: ['Semua orang liat TTS yang sama di HP.', 'Pilih petunjuk mana aja, ketik jawabannya.', 'Yang pertama bener dapet 5 poin (kata panjang 8 poin), dan kotaknya berubah jadi warna kubu lu.', 'Huruf yang udah kebuka ngebantu kata lain. Mentok? Host bisa bocorin huruf.'],
  say: 'Teka-Teki Silang! Bagi tugas sama kubu lu biar cepet ✏️',
  min: 2,
  async start(C) { await C.H.setStage('tts', { phase: 'intro' }); },
  host(C) {
    const st = C.stage;
    if (st.phase === 'intro') return intro(g) + bar(btn('begin', '▶️ Mulai', 'primary xl'));
    if (st.phase === 'end') return endCard(C, 'Juara TTS', st.gains) + `<div class="card">${grid(C)}${clues(C)}</div>` + bar(btn('toMenu', '🏠 Menu', 'primary'));
    return `<div class="card">${count(st)}${timer(st.endsAt, DUR(C))}<div class="tcols">${grid(C)}${clues(C)}</div></div>` + bar(btn('hint', '💡 Bocorin 1 huruf'), btn('finish', '🏁 Selesai'));
  },
  hostActs: {
    begin: (C) => begin(C),
    hint: (C) => hint(C),
    finish: (C) => C.once('end', () => finish(C)),
  },
  tick(C) {
    const st = C.stage;
    if (st.phase !== 'play') return;
    judge(C);
    if (C.now() > st.endsAt + 300 || memo(C, EMPTY).words.every((_, i) => C.H.mem.done['w' + i])) C.once('end', () => finish(C));
  },
  player(C) {
    const st = C.stage;
    if (st.phase === 'intro') return intro(g);
    if (st.phase === 'end') return endCard(C, 'Juara TTS', st.gains) + `<div class="card">${grid(C)}${clues(C)}</div>`;
    if (st.phase !== 'play') return wait();
    if (!st.words[sel] || (st.done || {})['w' + sel]) sel = nextOpen(st);
    return `<div class="card">${timer(st.endsAt, DUR(C), false)}<div id="tgrid">${grid(C, sel)}</div>
      <div class="tans"><div id="tcur">${current(C)}</div><form class="grow" data-guess><input id="tin" class="big-input caps" maxlength="20" autocomplete="off" autocapitalize="characters" placeholder="Jawaban"><button type="button" class="btn primary" data-act="guess">Kirim</button></form><p id="tfb" class="gfb"></p></div>
      <div id="tclues">${clues(C, sel)}</div></div>`;
  },
  psig: (C) => JSON.stringify([C.stage.k, C.stage.phase]),
  playerMount(el, C) {
    const f = el.querySelector('[data-guess]');
    if (f) f.addEventListener('submit', (e) => { e.preventDefault(); g.playerActs.guess(C); });
  },
  pupdate(el, C) {
    const st = C.stage;
    if (st.phase !== 'play') return;
    if ((st.done || {})['w' + sel]) sel = nextOpen(st);
    refresh(el, C);
  },
  playerActs: {
    pick: (C, i) => { sel = +i; refresh(document, C); const t = document.getElementById('tin'); if (t) { t.value = ''; t.focus({ preventScroll: true }); } },
    guess: (C) => {
      const t = document.getElementById('tin');
      const v = t && t.value.trim();
      if (!v || !C.stage.words[sel]) return;
      t.value = '';
      t.focus({ preventScroll: true });
      vibe(15);
      return sendGuess(C, { i: sel, t: v });
    },
  },
  fx(C, prev) {
    const st = C.stage;
    if (changed(C, prev)) {
      if (st.phase === 'play') { sel = 0; sfx.go(); }
      if (st.phase === 'end') { sfx.win(); confetti(); }
      return;
    }
    const a = Object.keys(st.done || {}), b = Object.keys((prev && prev.done) || {});
    const me = C.me && C.me.id;
    if (a.length > b.length) {
      const last = st.done[a.find((k) => !b.includes(k))];
      if (me && last.by === me) { sfx.good(); splash('+' + pts(last.w.length), 'good'); vibe([30, 40, 30]); } else sfx.pop();
    }
    const fb = me && (st.fb || {})[me];
    if (fb && fb !== ((prev && prev.fb) || {})[me]) { sfx.bad(); vibe(120); }
  },
};

const nextOpen = (st) => Math.max(0, st.words.findIndex((_, i) => !(st.done || {})['w' + i]));
const label = (w) => `${w.no} ${w.d === 'A' ? 'Mendatar' : 'Menurun'}`;
const count = (st) => `<div class="qmeta center">${Object.keys(st.done || {}).length}/${st.words.length} kata kebuka</div>`;
const cellsOf = (w) => [...Array(w.len).keys()].map((k) => (w.d === 'A' ? `${w.r}_${w.c + k}` : `${w.r + k}_${w.c}`));

function current(C) {
  const st = C.stage, w = st.words[sel];
  if (!w) return '';
  const known = letters(C);
  return `<b>${label(w)}</b> <small class="muted">(${w.len} huruf)</small><br>${esc(w.clue)}<div class="tmask">${cellsOf(w).map((k) => (known[k] ? known[k].l : '_')).join(' ')}</div>`;
}
function refresh(el, C) {
  const set = (id, html) => { const x = el.querySelector(id); if (x && x.innerHTML !== html) x.innerHTML = html; };
  set('#tgrid', grid(C, sel));
  set('#tcur', current(C));
  set('#tclues', clues(C, sel));
  const fb = (C.stage.fb || {})[C.me.id];
  set('#tfb', fb ? '❌ ' + esc(fb.split('|')[1]) + ' belum pas' : '');
}
// Letters everyone may see: solved words + letters the host gave away.
function letters(C) {
  const st = C.stage, out = {};
  Object.entries(st.hint || {}).forEach(([k, l]) => { out[k] = { l }; });
  st.words.forEach((w, i) => { const d = (st.done || {})['w' + i]; if (d) cellsOf(w).forEach((k, n) => { out[k] = { l: d.w[n], t: d.team || (out[k] && out[k].t) }; }); });
  return out;
}
function grid(C, cur = -1) {
  const st = C.stage, known = letters(C), cells = {};
  st.words.forEach((w, i) => cellsOf(w).forEach((k, n) => { const x = (cells[k] = cells[k] || { ws: [] }); x.ws.push(i); if (n === 0) x.no = w.no; if (i === cur) x.cur = true; }));
  let html = '';
  for (let r = 0; r < st.rows; r++) for (let c = 0; c < st.cols; c++) {
    const x = cells[`${r}_${c}`], l = known[`${r}_${c}`];
    // Tapping a crossing jumps to a word there that is still open.
    html += x ? `<span class="tc ${l && l.t ? 't' + l.t : ''} ${x.cur ? 'cur' : ''}" data-act="pick" data-arg="${x.ws.find((i) => i !== cur && !(st.done || {})['w' + i]) ?? x.ws[0]}">${x.no ? `<i>${x.no}</i>` : ''}${l ? esc(l.l) : ''}</span>` : '<span></span>';
  }
  return `<div class="tgrid" style="--c:${st.cols}">${html}</div>`;
}
function clues(C, cur = -1) {
  const st = C.stage;
  const one = (d) => st.words.map((w, i) => ({ w, i })).filter((x) => x.w.d === d).sort((a, b) => a.w.no - b.w.no).map(({ w, i }) => {
    const done = (st.done || {})['w' + i];
    return `<button class="tclue ${done ? 'done' : ''} ${i === cur ? 'cur' : ''}" data-act="pick" data-arg="${i}" ${done ? 'disabled' : ''}><b>${w.no}</b><span>${esc(w.clue)} <small>(${w.len})</small>${done ? `<br><small>${esc(done.w)} ${done.by ? 'oleh ' + chip(C.pl(done.by)) : ''}</small>` : ''}</span></button>`;
  }).join('');
  return `<div class="tclues"><h3>➡️ Mendatar</h3>${one('A')}<h3>⬇️ Menurun</h3>${one('D')}</div>`;
}

// ---------- crossword builder ----------
export function build(bank) {
  const seen = new Set();
  const pool = bank.map((x) => ({ w: x.w.toUpperCase().replace(/[^A-Z]/g, ''), clue: x.c })).filter((x) => x.w.length >= 3 && x.w.length <= SIZE && !seen.has(x.w) && seen.add(x.w));
  let best = null;
  for (let t = 0; t < 40; t++) {
    const res = attempt(shuffle(pool).slice(0, 30).sort((a, b) => b.w.length - a.w.length + (Math.random() - 0.5) * 6));
    if (!best || res.score > best.score) best = res;
  }
  return best;
}
function attempt(pool) {
  const cell = {}, placed = [];
  let box = null, cross = 0;
  const grow = (w, r, c, d) => { const r2 = d === 'D' ? r + w.length - 1 : r, c2 = d === 'A' ? c + w.length - 1 : c; return box ? [Math.min(box[0], r), Math.min(box[1], c), Math.max(box[2], r2), Math.max(box[3], c2)] : [r, c, r2, c2]; };
  // Number of crossings, or -1 when the word would touch or clash with another one.
  const fits = (w, r, c, d) => {
    const [dr, dc] = d === 'A' ? [0, 1] : [1, 0];
    const at = (k, side = 0) => cell[`${r + dr * k + dc * side}_${c + dc * k + dr * side}`];
    if (at(-1) || at(w.length)) return -1;
    let n = 0;
    for (let k = 0; k < w.length; k++) {
      const x = at(k);
      if (x) { if (x.l !== w[k] || x.d.includes(d)) return -1; n++; } else if (at(k, 1) || at(k, -1)) return -1;
    }
    return n;
  };
  const put = (x, r, c, d) => {
    [...x.w].forEach((l, k) => { const key = d === 'A' ? `${r}_${c + k}` : `${r + k}_${c}`; cell[key] = { l, d: (cell[key] ? cell[key].d : '') + d }; });
    box = grow(x.w, r, c, d);
    placed.push({ ...x, r, c, d });
  };
  let rest = pool;
  if (rest.length) { put(rest[0], 0, 0, 'A'); rest = rest.slice(1); }
  for (let pass = 0; pass < 2; pass++) {
    rest = rest.filter((x) => {
      if (placed.length >= WORDS) return false;
      let top = null;
      for (const [key, v] of Object.entries(cell)) {
        if (v.d.length > 1) continue;
        const [r, c] = key.split('_').map(Number), d = v.d === 'A' ? 'D' : 'A';
        for (let k = 0; k < x.w.length; k++) {
          if (x.w[k] !== v.l) continue;
          const r0 = d === 'D' ? r - k : r, c0 = d === 'A' ? c - k : c;
          const n = fits(x.w, r0, c0, d);
          if (n < 1) continue;
          const b = grow(x.w, r0, c0, d), rows = b[2] - b[0] + 1, cols = b[3] - b[1] + 1;
          if (rows > SIZE || cols > SIZE) continue;
          const s = n * 20 - rows * cols * 0.2;
          if (!top || s > top.s) top = { s, r0, c0, d, n };
        }
      }
      if (!top) return true;
      put(x, top.r0, top.c0, top.d);
      cross += top.n;
      return false;
    });
  }
  const [r0, c0, r1, c1] = box || [0, 0, 0, 0];
  const words = placed.map((x) => ({ ...x, r: x.r - r0, c: x.c - c0 })).sort((a, b) => a.r - b.r || a.c - b.c);
  let no = 0, last = '';
  words.forEach((x) => { const at = x.r + '_' + x.c; if (at !== last) no++; last = at; x.no = no; });
  return { words, rows: r1 - r0 + 1, cols: c1 - c0 + 1, score: placed.length * 10 + cross };
}

// ---------- host ----------
async function begin(C) {
  const b = build(TTS);
  C.H.mem = { words: b.words.map((x) => x.w), done: {}, hint: {}, seen: {}, gains: {} };
  await C.H.setStage('tts', { phase: 'play', rows: b.rows, cols: b.cols, words: b.words.map((x) => ({ no: x.no, r: x.r, c: x.c, d: x.d, len: x.w.length, clue: x.clue })), endsAt: C.now() + DUR(C) });
}

function judge(C) {
  const mem = memo(C, EMPTY), up = {}, gains = {};
  for (const x of newGuesses(C)) {
    const w = mem.words[x.i], key = 'w' + x.i;
    if (!w || mem.done[key]) continue;
    if (sameWord(x.t, w)) {
      mem.done[key] = { w, by: x.id, team: C.players[x.id].team || 'A' };
      up['done/' + key] = mem.done[key];
      up['fb/' + x.id] = null;
      gains[x.id] = (gains[x.id] || 0) + pts(w.length);
    } else up['fb/' + x.id] = `${x.key}|${String(x.t).slice(0, 20).toUpperCase()}`;
  }
  if (!Object.keys(up).length) return;
  if (Object.keys(gains).length) addGains(C, gains);
  return C.H.patch(up);
}

function hint(C) {
  const mem = memo(C, EMPTY), st = C.stage, known = letters(C), open = [];
  st.words.forEach((w, i) => { if (!mem.done['w' + i]) cellsOf(w).forEach((k, n) => { if (!known[k]) open.push([k, mem.words[i][n]]); }); });
  if (!open.length) return;
  const [k, l] = open[Math.floor(Math.random() * open.length)];
  mem.hint[k] = l;
  return C.H.patch({ ['hint/' + k]: l });
}

function finish(C) {
  const mem = memo(C, EMPTY), done = {};
  mem.words.forEach((w, i) => { done['w' + i] = mem.done['w' + i] || { w }; });
  return C.H.patch({ phase: 'end', done, gains: mem.gains });
}

export default g;
