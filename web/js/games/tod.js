import { esc, chip, timer, intro, wait, bar, btn, answered, progress, changed, sfx, splash, vibe, confetti, endCard, dur, addGains, SPIN, roulette, mountSpin, nextSpeaker } from './common.js';
import { TOD } from '../data.js';
import { fresh, shuffle } from '../ui.js';

const DDUR = (C) => dur(C, 'tod', 'do', 60);
const VDUR = (C) => dur(C, 'tod', 'vote', 15);
const KIND = { T: { n: 'JUJUR', e: '💬', p: 5 }, D: { n: 'BERANI', e: '🔥', p: 8 } };

const g = {
  id: 'tod', name: 'Jujur atau Berani', like: 'Truth or Dare', emoji: '🎯', group: 'heboh',
  timers: [{ k: 'do', label: 'Waktu jawab/tantangan', def: 60 }, { k: 'vote', label: 'Waktu penilaian', def: 15 }],
  blurb: 'Roda milih orangnya, dia milih jujur atau tantangan, yang lain jadi juri.',
  steps: ['Roda muter dan milih 1 orang.', 'Dia pilih JUJUR (+5) atau BERANI (+8) di HP-nya. Pertanyaannya boleh diganti 1 kali.', 'Selesai, semua yang lain nilai di HP: SAH atau KURANG.', 'Mayoritas bilang sah = dapet poin. Nyerah = semua orang di kubu lawan +2.'],
  say: 'Jujur atau berani? Yang ga nyaman boleh ganti atau nyerah, ga usah dipaksa ya 🎯',
  min: 3,
  async start(C) { await C.H.setStage('tod', { phase: 'intro' }); },
  host(C) {
    const st = C.stage;
    if (st.phase === 'intro') return intro(g) + bar(btn('spin', '🎡 Putar roda', 'primary xl'));
    if (st.phase === 'end') return endCard(C, 'Paling Berani', st.gains) + bar(btn('toMenu', '🏠 Menu', 'primary'));
    const sp = C.pl(st.speaker);
    if (st.phase === 'spin') return `<div class="card center">${roulette()}<p id="spinq" style="opacity:0;transition:.5s">${esc(sp.name)}, pilih di HP lu: Jujur atau Berani?</p></div>` + bar(btn('kind', '💬 Jujur', '', 'T'), btn('kind', '🔥 Berani', '', 'D'), btn('spin', '🎡 Putar ulang'));
    if (st.phase === 'do') return `<div class="card center">${task(C)}${timer(st.endsAt, DDUR(C))}</div>` + bar(btn('vote', '✅ Udah, nilai sekarang', 'primary xl'), btn('swap', '🔄 Ganti'), btn('giveup', '🏳️ Nyerah'));
    if (st.phase === 'vote') return `<div class="card center">${task(C)}${timer(st.endsAt, VDUR(C))}${progress(C, st.voters)}</div>` + bar(btn('count', '⏭️ Hitung'));
    if (st.phase === 'result') return result(C) + bar(btn('spin', '🎡 Orang berikutnya', 'primary xl'), btn('finish', '🏁 Udahan'));
    return '';
  },
  hostMount: (el, C) => { if (C.stage.phase === 'spin') mountSpin(el, C, () => showQ(el)); },
  hostActs: {
    spin: (C) => spin(C),
    kind: (C, k) => C.once('kind', () => ask(C, k)),
    swap: (C) => C.H.patch({ q: question(C.stage.kind) }),
    vote: (C) => C.once('vote', () => vote(C)),
    giveup: (C) => C.once('vote', () => settle(C, 'nyerah')),
    count: (C) => C.once('count', () => count(C)),
    finish: (C) => C.H.patch({ phase: 'end', gains: C.H.mem.gains || {} }),
  },
  tick(C) {
    const st = C.stage, sp = C.inputs[st.speaker];
    if (st.phase === 'spin' && sp && KIND[sp.k]) C.once('kind', () => ask(C, sp.k));
    if (st.phase === 'do') {
      if (sp && sp.swap && !st.swapped) C.once('swap', () => C.H.patch({ q: question(st.kind), swapped: true }));
      if (sp && sp.quit) return C.once('vote', () => settle(C, 'nyerah'));
      if ((sp && sp.done) || C.now() > st.endsAt + 300) C.once('vote', () => vote(C));
    }
    if (st.phase === 'vote' && (C.now() > st.endsAt + 300 || answered(C, st.voters).all)) C.once('count', () => count(C));
  },
  player(C) {
    const st = C.stage, mine = C.me.id === st.speaker, sp = C.pl(st.speaker);
    if (st.phase === 'intro') return intro(g);
    if (st.phase === 'end') return endCard(C, 'Paling Berani', st.gains);
    if (st.phase === 'spin') return `<div class="card center">${roulette()}<div id="spinq" style="opacity:0;transition:.5s">${mine
      ? `<h2>Lu pilih apa?</h2><div class="choices two">${Object.entries(KIND).map(([k, v]) => `<button class="btn bigbtn ${k === 'D' ? 'danger' : 'primary'}" data-act="kind" data-arg="${k}">${v.e} ${v.n}<br><small>+${v.p}</small></button>`).join('')}</div>`
      : `<p>${esc(sp.name)} lagi milih...</p>`}</div></div>`;
    if (st.phase === 'do') return `<div class="card center">${task(C)}${timer(st.endsAt, DDUR(C), false)}${mine
      ? `<button class="btn primary xl" data-act="say" data-arg="done">✅ Udah</button><div class="row">${st.swapped ? '' : '<button class="btn" data-act="say" data-arg="swap">🔄 Ganti (1x)</button>'}<button class="btn" data-act="say" data-arg="quit">🏳️ Nyerah</button></div>`
      : '<p class="muted">Simak baik-baik, abis ini lu yang nilai.</p>'}</div>`;
    if (st.phase === 'vote') {
      if (!st.voters.includes(C.me.id)) return `<div class="card center"><div class="bigemoji">😬</div><h2>Yang lain lagi nilai lu...</h2></div>`;
      if (C.mine) return `<div class="card center"><div class="bigemoji">${C.mine === 'Y' ? '👍' : '👎'}</div><p>Penilaian lu masuk</p></div>`;
      return `<div class="card center">${task(C)}${timer(st.endsAt, VDUR(C), false)}<div class="choices two"><button class="btn primary bigbtn" data-act="rate" data-arg="Y">👍 SAH</button><button class="btn bigbtn" data-act="rate" data-arg="N">👎 KURANG</button></div></div>`;
    }
    if (st.phase === 'result') return result(C);
    return wait();
  },
  playerMount: (el, C) => { if (C.stage.phase === 'spin') mountSpin(el, C, () => showQ(el)); },
  playerActs: {
    kind: (C, k) => { if (C.now() > C.stage.at + SPIN) { vibe(30); return C.send({ k }); } },
    say: (C, k) => { vibe(20); return C.send({ [k]: 1 }); },
    rate: (C, v) => { vibe(20); return C.send(v); },
  },
  fx(C, prev) {
    if (!changed(C, prev)) return;
    const st = C.stage;
    if (st.phase === 'do') { sfx.go(); splash(KIND[st.kind].n, st.kind === 'D' ? 'bad' : 'good'); }
    if (st.phase === 'result') { if (st.res === 'sah') { sfx.win(); confetti(70); } else sfx.bad(); }
    if (st.phase === 'end') { sfx.win(); confetti(); }
  },
};

const showQ = (el) => { const q = el.querySelector('#spinq'); if (q) q.style.opacity = 1; };
const task = (C) => { const st = C.stage, k = KIND[st.kind]; return `<p>${chip(C.pl(st.speaker))}</p><div class="qmeta">${k.e} ${k.n} +${k.p}</div><div class="quote">${esc(st.q)}</div>`; };
const keep = (C) => { const { speaker, kind, q } = C.stage; return { speaker, kind, q }; };
const question = (k) => fresh('tod_' + k, TOD.filter((x) => x.k === k), 1)[0].q;

function result(C) {
  const st = C.stage;
  return `<div class="card center">${task(C)}<div class="bigemoji">${st.res === 'sah' ? '🎉' : st.res === 'nyerah' ? '🏳️' : '🙃'}</div><h2>${st.res === 'sah' ? `SAH! +${KIND[st.kind].p}` : st.res === 'nyerah' ? 'Nyerah, kubu lawan +2' : 'Kurang meyakinkan, 0 poin'}</h2>
    ${st.res === 'nyerah' ? '' : `<p class="muted">👍 ${st.yes} &nbsp; 👎 ${st.no}</p>`}</div>`;
}

async function spin(C) {
  if (!C.active.length) return;
  await C.H.setStage('tod', { phase: 'spin', speaker: nextSpeaker(C), names: shuffle(C.active.map((p) => p.id)), at: C.now() });
}
const ask = (C, kind) => C.H.setStage('tod', { phase: 'do', speaker: C.stage.speaker, kind, q: question(kind), endsAt: C.now() + DDUR(C) });
const vote = (C) => C.H.setStage('tod', { ...keep(C), phase: 'vote', voters: C.active.filter((p) => p.id !== C.stage.speaker).map((p) => p.id), endsAt: C.now() + VDUR(C) });
function count(C) {
  const v = Object.values(C.inputs);
  const yes = v.filter((x) => x === 'Y').length, no = v.filter((x) => x === 'N').length;
  return settle(C, yes >= no ? 'sah' : 'kurang', yes, no); // ga ada yang nilai = dianggap sah
}
async function settle(C, res, yes = 0, no = 0) {
  const st = C.stage, gains = {};
  if (res === 'sah') gains[st.speaker] = KIND[st.kind].p;
  if (res === 'nyerah') C.byTeam(C.pl(st.speaker).team === 'A' ? 'B' : 'A').forEach((p) => { gains[p.id] = 2; });
  await addGains(C, gains);
  await C.H.patch({ phase: 'result', res, yes, no });
}

export default g;
