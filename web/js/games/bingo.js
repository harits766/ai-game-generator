import { esc, chip, timer, intro, wait, bar, btn, changed, sfx, splash, vibe, confetti, endCard, dur, addGains, memo } from './common.js';
import { BINGO } from '../data.js';
import { shuffle } from '../ui.js';

const NUMS = 40;
const EMPTY = { cards: {}, claims: {}, win: [], gains: {} };
const PRIZE = [20, 12, 8];
const CDUR = (C, mode) => (mode === 'kata' ? dur(C, 'bingo', 'clue', 15) : dur(C, 'bingo', 'call', 7));

const g = {
  id: 'bingo', name: 'Bingo', emoji: '🔢', group: 'battle',
  timers: [{ k: 'call', label: 'Jeda antar angka', def: 7 }, { k: 'clue', label: 'Waktu per petunjuk (mode kata)', def: 15 }],
  blurb: 'Tiap HP dapet kartu beda. Penuhin satu garis, terus pencet BINGO!',
  steps: ['Tiap orang dapet kartu acak di HP masing-masing.', 'Mode angka: tandain angka yang disebut. Mode kata: baca petunjuknya, cari katanya di kartu lu.', 'Satu garis penuh (mendatar, menurun, atau diagonal) = pencet BINGO!', 'Salah pencet, tombolnya kekunci 2 panggilan. Juara 1-3 dapet 20, 12, dan 8 poin.'],
  say: 'Bingo! Pasang mata, jangan sampe kelewat 🔢',
  min: 2,
  async start(C) { await C.H.setStage('bingo', { phase: 'intro' }); },
  host(C) {
    const st = C.stage;
    if (st.phase === 'intro') {
      const ai = C.meta.ai && C.meta.ai.game === 'bingo';
      return intro(g) + bar(btn('begin', '🔤 Mulai mode kata', ai ? 'primary xl' : 'xl', 'kata'), btn('begin', '🔢 Mulai mode angka', ai ? 'xl' : 'primary xl', 'angka'));
    }
    if (st.phase === 'end') return endCard(C, 'Juara Bingo', st.gains) + bar(btn('toMenu', '🏠 Menu', 'primary'));
    return `<div class="card center">${callHtml(C)}${timer(st.endsAt, CDUR(C, st.mode))}${history(st)}${winners(C)}</div>` + bar(btn('call', '⏭️ Panggil berikutnya', 'primary xl'), btn('finish', '🏁 Udahan'));
  },
  hostActs: {
    begin: (C, mode) => begin(C, mode),
    call: (C) => call(C),
    finish: (C) => finish(C),
  },
  tick(C) {
    const st = C.stage;
    if (st.phase !== 'play') return;
    const mem = memo(C, EMPTY);
    C.active.forEach((p) => { if (!mem.cards[p.id]) C.sendTo('secret/' + p.id, deal(mem, p.id)); }); // yang baru join tetep dapet kartu
    claims(C);
    const left = C.active.filter((p) => !mem.win.includes(p.id)).length;
    if (mem.win.length >= PRIZE.length || !left) return C.once('end', () => finish(C));
    if (C.now() > st.endsAt) C.once('call' + st.n, () => call(C));
  },
  player(C) {
    const st = C.stage;
    if (st.phase === 'intro') return intro(g);
    if (st.phase === 'end') return endCard(C, 'Juara Bingo', st.gains);
    const card = (C.secret || {}).card;
    if (st.phase !== 'play' || !card) return wait('Kartu lu lagi dibagiin...');
    const rank = (st.win || []).indexOf(C.me.id);
    const size = Math.sqrt(card.length);
    const marks = marked(C);
    const locked = ((st.lock || {})[C.me.id] || 0) > st.n;
    return `<div class="card center">${callHtml(C)}${timer(st.endsAt, CDUR(C, st.mode), false)}</div>
      ${rank >= 0 ? `<div class="card center result good"><h2>🎉 BINGO! Lu juara ${rank + 1}</h2></div>` : ''}
      <div class="bcard ${st.mode}" style="--n:${size}">${card.map((t, i) => `<button class="bcell ${marks.includes(i) ? 'on' : ''}" data-act="mark" data-arg="${i}" ${rank >= 0 ? 'disabled' : ''}>${esc(t)}</button>`).join('')}</div>
      ${rank >= 0 ? '' : `<button class="btn gold xl" data-act="claim" ${locked || !line(marks, size) ? 'disabled' : ''}>${locked ? '🔒 Belum bingo, tunggu 2 panggilan' : 'BINGO!'}</button>`}${history(st)}${winners(C)}`;
  },
  psig: (C) => JSON.stringify([C.stage, C.secret, C.mine]),
  playerActs: {
    mark: (C, i) => { const m = marked(C); vibe(15); return C.send({ m: m.includes(+i) ? m.filter((x) => x !== +i) : [...m, +i], c: (C.mine && C.mine.c) || 0 }); },
    claim: (C) => { vibe([40, 40, 40]); return C.send({ m: marked(C), c: ((C.mine && C.mine.c) || 0) + 1 }); },
  },
  fx(C, prev) {
    const st = C.stage;
    if (changed(C, prev)) {
      if (st.phase === 'play') sfx.go();
      if (st.phase === 'end') { sfx.win(); confetti(); }
      return;
    }
    if (st.phase !== 'play') return;
    if (prev.n !== st.n) sfx.pop();
    const w = st.win || [];
    if (w.length > (prev.win || []).length) { sfx.win(); splash('BINGO!', 'good'); confetti(80); }
    const me = C.me && C.me.id;
    if (me && ((st.lock || {})[me] || 0) > ((prev.lock || {})[me] || 0)) { sfx.bad(); vibe(200); }
  },
};

const marked = (C) => (C.mine && C.mine.m) || [];
function line(marks, n) {
  const has = (r, c) => marks.includes(r * n + c);
  const idx = [...Array(n).keys()];
  return idx.some((i) => idx.every((j) => has(i, j)) || idx.every((j) => has(j, i))) || idx.every((i) => has(i, i)) || idx.every((i) => has(i, n - 1 - i));
}
const callHtml = (C) => {
  const st = C.stage;
  return `<div class="qmeta">Panggilan ${st.n}/${st.of}</div>${st.mode === 'kata' ? `<h2 class="qtext">${esc(st.cur)}</h2>` : `<div class="bignum">${esc(st.cur)}</div>`}`;
};
const history = (st) => ((st.hist || []).length ? `<div class="chips bhist"><small class="muted">Udah keluar:</small>${[...st.hist].reverse().map((t) => `<span class="chip">${esc(t)}</span>`).join('')}</div>` : '');
const winners = (C) => { const w = C.stage.win || []; return w.length ? `<div class="chips" style="justify-content:center">${w.map((id, i) => chip(C.pl(id), ` ${['🥇', '🥈', '🥉'][i]}`)).join('')}</div>` : ''; };

// ---------- host ----------
function deal(mem, id) {
  const cells = mem.size * mem.size;
  mem.cards[id] = shuffle(mem.pool.map((_, i) => i)).slice(0, cells);
  return { card: mem.cards[id].map((i) => mem.pool[i].w) };
}

async function begin(C, mode) {
  const pool = mode === 'kata' ? shuffle(BINGO).slice(0, 25) : [...Array(NUMS)].map((_, i) => ({ w: String(i + 1) }));
  const mem = (C.H.mem = { mode, pool, size: pool.length >= 20 ? 4 : 3, order: shuffle(pool.map((_, i) => i)), n: 1, cards: {}, claims: {}, win: [], gains: {} });
  const secrets = {};
  C.active.forEach((p) => { secrets[p.id] = deal(mem, p.id); });
  await C.H.secrets(secrets);
  await C.H.setStage('bingo', { phase: 'play', mode, of: pool.length, ...current(mem), endsAt: C.now() + CDUR(C, mode) });
}

// Mode kata: the word itself only shows up in the history after the next call, the current one is just a clue.
function current(mem) {
  const words = mem.order.slice(0, mem.n).map((i) => mem.pool[i]);
  const cur = words[words.length - 1];
  return { n: mem.n, cur: mem.mode === 'kata' ? cur.c : cur.w, hist: words.slice(0, -1).map((x) => x.w) };
}

function call(C) {
  const mem = C.H.mem;
  if (mem.n >= mem.order.length) return finish(C);
  mem.n++;
  return C.H.patch({ ...current(mem), endsAt: C.now() + CDUR(C, mem.mode) });
}

function claims(C) {
  const mem = memo(C, EMPTY);
  for (const [id, v] of Object.entries(C.inputs)) {
    if (!v || !v.c || v.c <= (mem.claims[id] || 0) || mem.win.includes(id) || !mem.cards[id]) continue;
    mem.claims[id] = v.c;
    const out = mem.order.slice(0, mem.n);
    const good = (v.m || []).filter((i) => out.includes(mem.cards[id][i]));
    if (line(good, mem.size) && mem.win.length < PRIZE.length) {
      mem.win.push(id);
      addGains(C, { [id]: PRIZE[mem.win.length - 1] });
      C.H.patch({ win: mem.win });
    } else C.H.patch({ ['lock/' + id]: mem.n + 2 });
  }
}

async function finish(C) {
  await C.H.secrets(null);
  await C.H.patch({ phase: 'end', gains: C.H.mem.gains || {} });
}

export default g;
