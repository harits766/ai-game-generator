import { esc, chip, timer, intro, wait, bar, btn, changed, sfx, vibe, confetti, dur, addGains, roulette, mountSpin, nextSpeaker } from './common.js';
import { LIFE } from '../data.js';
import { fresh, shuffle } from '../ui.js';

const TALK = (C) => dur(C, 'life', 'talk', 180);

const g = {
  id: 'life', name: 'Life Update', emoji: '🌙', group: 'deep',
  timers: [{ k: 'talk', label: 'Waktu cerita', def: 180 }],
  blurb: 'Deep talk bergilir. Roda milih siapa yang cerita, yang lain nyimak dan nanya.',
  steps: ['Roda acak milih siapa yang cerita dan pertanyaannya. Pertanyaannya boleh diganti.', 'Cerita 1 kejadian spesifik, jangan cuma "aman-aman aja".', 'Abis cerita, siapa aja boleh ngirim pertanyaan lewat HP. Host yang milih mana yang ditampilin.', 'Penutup: semua kirim 1 kalimat dukungan buat dia. Pencerita +5, yang ngirim dukungan +1.'],
  say: 'Life Update. HP boleh nyala, tapi hatinya full nyimak ya 🌙',
  min: 2,
  async start(C) { await C.H.setStage('life', { phase: 'intro' }); },
  host(C) {
    const st = C.stage, sp = C.pl(st.speaker);
    if (st.phase === 'intro') return intro(g) + bar(btn('spin', '🎡 Putar roda', 'primary xl'));
    const edit = `<div class="row"><input id="lcq" maxlength="160" placeholder="Tulis pertanyaan sendiri..." style="flex:3">${btn('customQ', '✍️ Pakai')}${btn('rerollQ', '🔄 Ganti')}</div>`;
    if (st.phase === 'spin') return `<div class="card center">${roulette()}<div id="spinq" class="quote" style="opacity:0;transition:.5s">${esc(st.q)}</div>${edit}</div>` + bar(btn('talk', '🎤 Mulai cerita', 'primary xl'), btn('spin', '🎡 Putar ulang'));
    if (st.phase === 'talk') return `<div class="card center"><h2>${esc(sp.av)} ${esc(sp.name)} cerita</h2><div class="quote">${esc(st.q)}</div>${timer(st.endsAt, TALK(C))}</div>` + bar(btn('ask', '⏭️ Buka sesi tanya', 'primary xl'), btn('cheer', '⏩ Langsung dukungan'));
    if (st.phase === 'ask') {
      const qs = Object.entries(C.inputs).filter(([, v]) => v && v.q);
      return `<div class="card center"><h2>Pertanyaan buat ${esc(sp.av)} ${esc(sp.name)}</h2>${st.shown ? `<div class="quote">${esc(st.shown.q)}<br><small class="muted">dari ${esc(C.pl(st.shown.by).name)}</small></div>` : '<p class="muted">Yang lain lagi ngetik pertanyaan di HP...</p>'}</div>
        <div class="card"><h3>📥 Masuk (${qs.length})</h3>${qs.map(([id, v]) => `<div class="prow"><span style="flex:1">${esc(v.q)} <small class="muted">dari ${esc(C.pl(id).name)}</small></span>${btn('showQ', '📣 Tampilkan', 'sm', id)}</div>`).join('') || '<p class="muted">Belum ada.</p>'}</div>` + bar(btn('cheer', '💛 Lanjut dukungan', 'primary xl'));
    }
    if (st.phase === 'cheer') return cheer(C) + bar(btn('spin', '🎡 Orang berikutnya', 'primary xl'), btn('done', '🏁 Udahan'));
    return '';
  },
  hostMount: (el, C) => mount(el, C),
  hostActs: {
    spin: async (C) => { await pay(C); return C.H.setStage('life', { phase: 'spin', speaker: nextSpeaker(C), q: fresh('life', LIFE, 1)[0], names: shuffle(C.active.map((p) => p.id)), at: C.now() }); },
    customQ: (C) => { const i = document.getElementById('lcq'), q = i.value.trim(); if (q) { i.value = ''; return C.H.patch({ q }); } },
    rerollQ: (C) => C.H.patch({ q: fresh('life', LIFE, 1)[0] }),
    talk: (C) => C.H.setStage('life', { ...keep(C), phase: 'talk', endsAt: C.now() + TALK(C) }),
    ask: (C) => C.H.setStage('life', { ...keep(C), phase: 'ask' }),
    showQ: (C, id) => C.H.patch({ shown: { q: C.inputs[id].q, by: id } }),
    cheer: (C) => C.H.setStage('life', { ...keep(C), phase: 'cheer' }),
    done: async (C) => { await pay(C); return C.H.menu(); },
  },
  player(C) {
    const st = C.stage, sp = C.pl(st.speaker), mine = C.me.id === st.speaker;
    if (st.phase === 'intro') return intro(g);
    if (st.phase === 'spin') return `<div class="card center">${roulette()}<div id="spinq" class="quote" style="opacity:0;transition:.5s">${esc(st.q)}</div></div>`;
    if (st.phase === 'talk') return `<div class="card center"><h2>${mine ? '🎤 Giliran lu cerita' : `${esc(sp.av)} ${esc(sp.name)} lagi cerita`}</h2><div class="quote">${esc(st.q)}</div>${timer(st.endsAt, TALK(C), false)}<p class="muted">${mine ? 'Cerita 1 kejadian spesifik ya. Ga nyaman? Minta host ganti pertanyaan.' : 'Simak dulu, abis ini lu boleh nanya.'}</p></div>`;
    if (st.phase === 'ask') {
      const shown = st.shown ? `<div class="card center"><h3>${mine ? 'Pertanyaan buat lu:' : `Buat ${esc(sp.name)}:`}</h3><div class="quote">${esc(st.shown.q)}</div></div>` : '';
      if (mine) return shown || wait('Yang lain lagi nulis pertanyaan buat lu...', 'Tarik napas dulu 😌');
      if (C.mine) return shown + '<div class="card center"><p>Pertanyaan lu udah masuk ✅</p></div>';
      return shown + form('lq', `Mau nanya apa ke ${esc(sp.name)}? (opsional)`, 'Tulis pertanyaan lu...', 'q');
    }
    if (st.phase === 'cheer') return cheer(C) + (mine || C.mine ? '' : form('lq', `Kirim dukungan buat ${esc(sp.name)}`, 'mis. Keren udah berani cerita!', 'c'));
    return wait();
  },
  psig: (C) => JSON.stringify([C.stage, C.mine, C.stage.phase === 'cheer' && C.inputs]),
  playerMount: (el, C) => mount(el, C),
  playerActs: { text: (C, k) => { const v = document.getElementById('lq').value.trim(); if (v) { vibe(20); return C.send({ [k]: v }); } } },
  fx(C, prev) {
    const st = C.stage;
    if (!changed(C, prev)) { if (st.shown && JSON.stringify(st.shown) !== JSON.stringify(prev.shown)) sfx.reveal(); return; }
    if (st.phase === 'cheer') { sfx.win(); confetti(60); }
  },
};

const keep = (C) => { const { speaker, q } = C.stage; return { speaker, q }; };
const mount = (el, C) => { if (C.stage.phase === 'spin') mountSpin(el, C, () => { const q = el.querySelector('#spinq'); if (q) q.style.opacity = 1; }); };
const form = (id, title, ph, k) => `<div class="card"><h3>${title}</h3><textarea id="${id}" maxlength="160" placeholder="${ph}"></textarea><button class="btn primary xl" data-act="text" data-arg="${k}">Kirim</button></div>`;
function cheer(C) {
  const notes = Object.entries(C.inputs).filter(([, v]) => v && v.c);
  return `<div class="card center"><h2>💛 Dukungan buat ${esc(C.pl(C.stage.speaker).name)}</h2>${notes.length ? '' : '<p class="muted">Lagi pada nulis...</p>'}</div><div class="wall">${notes.map(([id, v], i) => `<div class="note" style="--rot:${(i % 3) - 1}deg">${esc(v.c)}<small>${esc(C.pl(id).name)}</small></div>`).join('')}</div>`;
}
// Points are given when the host leaves the support screen.
async function pay(C) {
  if (C.stage.phase !== 'cheer') return;
  const gains = { [C.stage.speaker]: 5 };
  Object.entries(C.inputs).forEach(([id, v]) => { if (v && v.c && id !== C.stage.speaker) gains[id] = 1; });
  await addGains(C, gains);
}

export default g;
