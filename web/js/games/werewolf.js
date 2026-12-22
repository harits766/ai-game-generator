import { esc, chip, timer, intro, wait, bar, btn, answered, progress, changed, sfx, splash, vibe, confetti, dur, addGains, memo } from './common.js';
import { shuffle } from '../ui.js';

const NDUR = (C) => dur(C, 'werewolf', 'night', 35);
const DDUR = (C) => dur(C, 'werewolf', 'day', 120);
const VDUR = (C) => dur(C, 'werewolf', 'vote', 40);
const hostMem = (C) => memo(C, { dead: [], seen: {} });
const ROLE = {
  w: { n: 'Serigala', e: '🐺', d: 'Tiap malam pilih 1 korban bareng serigala lain. Siang, pura-pura jadi warga.' },
  s: { n: 'Peramal', e: '🔮', d: 'Tiap malam cek 1 orang: serigala atau bukan.' },
  g: { n: 'Penjaga', e: '🛡️', d: 'Tiap malam lindungi 1 orang. Ga boleh orang yang sama 2 malam berturut-turut.' },
  v: { n: 'Warga', e: '🧑‍🌾', d: 'Cari serigala lewat diskusi dan voting siang hari.' },
};
const wolves = (n) => (n <= 6 ? 1 : n <= 11 ? 2 : n <= 16 ? 3 : 4);

const g = {
  id: 'werewolf', name: 'Malam Serigala', like: 'Werewolf', emoji: '🐺', group: 'heboh',
  timers: [{ k: 'night', label: 'Waktu malam', def: 35 }, { k: 'day', label: 'Waktu diskusi', def: 120 }, { k: 'vote', label: 'Waktu voting', def: 40 }],
  blurb: 'Serigala nyamar jadi warga. Bongkar sebelum desanya habis!',
  steps: ['Tiap orang dapet peran rahasia di HP: Serigala, Peramal, Penjaga, atau Warga.', 'Malam: semua pilih 1 orang di HP. Yang berefek cuma pilihan Serigala, Peramal, dan Penjaga.', 'Siang: korban diumumin, terus diskusi dan voting buat ngusir 1 orang.', 'Warga menang kalau semua serigala keusir. Serigala menang kalau jumlahnya udah sama dengan warga.'],
  say: 'Desa ini ga aman... ada serigala di antara kita 🐺 HP jangan sampai diintip!',
  min: 5,
  async start(C) { await C.H.setStage('werewolf', { phase: 'intro' }); },
  host(C) {
    const st = C.stage, n = C.active.length;
    if (st.phase === 'intro') return intro(g, `<label>Jumlah serigala</label><input id="wwn" type="number" min="1" max="${Math.max(1, Math.floor((n - 1) / 2))}" value="${wolves(n)}">`) + (n < 4 ? '<div class="card warn">Butuh minimal 4 orang.</div>' : bar(btn('deal', '🃏 Bagi peran', 'primary xl')));
    if (st.phase === 'end') return endHtml(C) + bar(btn('again', '🔁 Main lagi', 'primary'), btn('toMenu', '🏠 Menu'));
    const dead = graves(C);
    if (st.phase === 'night') return `<div class="card center night"><div class="bigemoji">🌙</div><h2>Malam ke-${st.day}</h2><p>Semua pilih 1 orang di HP. Jangan saling intip!</p>${timer(st.endsAt, NDUR(C))}${progress(C, st.alive)}</div>${dead}` + bar(btn('dawn', '⏭️ Langsung pagi'));
    if (st.phase === 'day') return `<div class="card center">${news(C)}<h2>Diskusi! Siapa serigalanya?</h2>${timer(st.endsAt, DDUR(C))}</div>${dead}` + bar(btn('vote', '🗳️ Mulai voting', 'primary xl'));
    if (st.phase === 'vote') return `<div class="card center"><h2>🗳️ Voting</h2>${timer(st.endsAt, VDUR(C))}${progress(C, st.alive)}</div>${dead}` + bar(btn('count', '⏭️ Hitung suara'));
    if (st.phase === 'out') return outHtml(C) + bar(btn('night', '🌙 Lanjut malam', 'primary xl'));
    return '';
  },
  hostActs: {
    deal: (C) => deal(C, +(document.getElementById('wwn')?.value) || wolves(C.active.length)),
    again: (C) => C.H.setStage('werewolf', { phase: 'intro' }),
    dawn: (C) => C.once('dawn', () => dawn(C)),
    vote: (C) => C.once('vote', () => vote(C)),
    count: (C) => C.once('count', () => count(C)),
    night: (C) => C.once('night', () => night(C, C.stage.day + 1)),
  },
  tick(C) {
    const st = C.stage, late = C.now() > st.endsAt + 300;
    const here = (st.alive || []).filter((id) => C.players[id]);
    if (st.phase === 'night' && (late || answered(C, here).all)) C.once('dawn', () => dawn(C));
    if (st.phase === 'day' && late) C.once('vote', () => vote(C));
    if (st.phase === 'vote' && (late || answered(C, here).all)) C.once('count', () => count(C));
  },
  player(C) {
    const st = C.stage, sec = C.secret || {}, me = C.me.id;
    if (st.phase === 'intro') return intro(g);
    if (st.phase === 'end') return endHtml(C);
    const role = ROLE[sec.role];
    if (!role) return wait('Game lagi jalan', 'Lu ikut di ronde berikutnya ya.');
    const alive = (st.alive || []).includes(me);
    const mates = (sec.mates || []).filter((id) => id !== me);
    // Closed by default so a neighbour glancing at the phone doesn't see the role.
    const card = `<details class="secret"><summary><small>Tap buat liat/tutup peran lu</small></summary><div class="word">${role.e} ${role.n}</div><small>${role.d}</small>
      ${mates.length ? `<p>Temen serigala: ${mates.map((id) => chip(C.pl(id))).join('')}</p>` : ''}
      ${sec.seen ? `<p>Hasil ramalan: ${Object.entries(sec.seen).map(([id, w]) => chip(C.pl(id), w ? ' 🐺' : ' bukan 🐺')).join('')}</p>` : ''}</details>`;
    if (!alive) return `<div class="card center"><div class="bigemoji">👻</div><h2>Lu udah keluar</h2><p class="muted">Nonton aja, jangan bocorin apa-apa!</p></div>${st.phase === 'out' ? outHtml(C) : ''}${graves(C)}`;
    if (st.phase === 'night') {
      const ban = sec.role === 'g' ? sec.last : null;
      const pool = st.alive.filter((id) => (sec.role === 'g' || id !== me) && !(sec.role === 'w' && mates.includes(id)));
      const picks = sec.role === 'w' ? mates.filter((id) => C.inputs[id]).map((id) => `${esc(C.pl(id).name)} pilih ${esc(C.pl(C.inputs[id].t).name)}`).join(', ') : '';
      // Same layout for every role, so the screen doesn't give anyone away from a distance.
      return card + `<div class="card night"><h2>🌙 Malam ke-${st.day}</h2><p class="muted">${{ w: 'Pilih korban', s: 'Pilih yang mau diramal', g: 'Pilih yang mau dilindungi', v: 'Pilih yang paling lu curigai (ga ada efeknya)' }[sec.role]}</p>${timer(st.endsAt, NDUR(C), false)}
        ${picks ? `<p>${picks}</p>` : ''}${people(C, pool, C.mine && C.mine.t, ban)}</div>`;
    }
    if (st.phase === 'day') return `<div class="card center">${news(C)}<h2>Diskusi!</h2>${timer(st.endsAt, DDUR(C), false)}</div>` + card + graves(C);
    if (st.phase === 'vote') return `<div class="card"><h2>🗳️ Usir siapa?</h2>${timer(st.endsAt, VDUR(C), false)}${people(C, st.alive.filter((id) => id !== me), C.mine && C.mine.t)}</div>` + card;
    if (st.phase === 'out') return outHtml(C) + card;
    return wait();
  },
  psig: (C) => JSON.stringify([C.stage, C.secret, C.mine, ((C.secret || {}).mates || []).map((id) => C.inputs[id])]),
  playerActs: { pick: (C, id) => { vibe(20); return C.send({ t: id }); } },
  fx(C, prev) {
    if (!changed(C, prev)) return;
    const st = C.stage;
    if (st.phase === 'night') { sfx.whoosh(); splash('🌙'); }
    if (st.phase === 'day') { if (st.died) { sfx.boom(); if (C.me && C.me.id === st.died) { splash('💀 LU!', 'bad'); vibe(400); } } else sfx.reveal(); }
    if (st.phase === 'vote') sfx.go();
    if (st.phase === 'out') st.out ? sfx.boom() : sfx.whoosh();
    if (st.phase === 'end') { sfx.win(); confetti(); }
  },
};

const people = (C, ids, mine, ban) => `<div class="choices two">${ids.map((id) => { const p = C.pl(id); return `<button class="choice ${mine === id ? 'sel' : ''}" data-act="pick" data-arg="${id}" ${ban === id ? 'disabled style="opacity:.35"' : ''}><span class="av">${esc(p.av)}</span>${esc(p.name)}</button>`; }).join('')}</div><p class="muted center">Boleh ganti selama waktunya masih ada.</p>`;
const news = (C) => { const st = C.stage; return st.died ? `<div class="bigemoji">💀</div><h2>${esc(C.pl(st.died).name)} jadi korban semalam</h2><p>Dia ${ROLE[st.role].e} ${ROLE[st.role].n}</p>` : '<div class="bigemoji">🌅</div><h2>Semalam ga ada korban</h2>'; };
const graves = (C) => { const d = C.stage.dead || []; return d.length ? `<div class="card"><h3>Udah keluar</h3><div class="chips">${d.map((x) => chip(C.pl(x.id), ' ' + ROLE[x.r].e)).join('')}</div></div>` : ''; };
function outHtml(C) {
  const st = C.stage;
  const tally = Object.entries(st.tally || {}).sort((a, b) => b[1] - a[1]);
  return `<div class="card center">${st.out ? `<div class="bigav">${esc(C.pl(st.out).av)}</div><h2>${esc(C.pl(st.out).name)} diusir!</h2><p>Ternyata ${ROLE[st.role].e} ${ROLE[st.role].n}</p>` : '<div class="bigemoji">🤝</div><h2>Suara seri, ga ada yang diusir</h2>'}
    <div class="chips" style="justify-content:center">${tally.map(([id, n]) => chip(C.pl(id), ` ${n} suara`)).join('')}</div></div>`;
}
function endHtml(C) {
  const st = C.stage;
  return `<div class="card center"><div class="bigemoji">${st.winner === 'w' ? '🐺' : '🎉'}</div><h2>${st.winner === 'w' ? 'Serigala menang!' : 'Warga menang!'}</h2>
    <div class="chips" style="justify-content:center">${Object.entries(st.roles).map(([id, r]) => chip(C.pl(id), ` ${ROLE[r].e}${(st.gains || {})[id] ? ` +${st.gains[id]}` : ''}`)).join('')}</div></div>`;
}

// ---------- host ----------
async function deal(C, n) {
  const ids = shuffle(C.active.map((p) => p.id));
  const nw = Math.max(1, Math.min(n, Math.floor((ids.length - 1) / 2)));
  const roles = {};
  ids.forEach((id, i) => { roles[id] = i < nw ? 'w' : i === nw ? 's' : i === nw + 1 ? 'g' : 'v'; });
  C.H.mem = { roles, alive: shuffle(ids), dead: [], seen: {}, last: null };
  await night(C, 1);
}

function secrets(C) {
  const { roles, seen, last } = hostMem(C);
  const pack = ids(roles, 'w');
  return C.H.secrets(Object.fromEntries(Object.entries(roles).map(([id, r]) => [id, { role: r, ...(r === 'w' ? { mates: pack } : {}), ...(r === 's' && Object.keys(seen).length ? { seen } : {}), ...(r === 'g' && last ? { last } : {}) }])));
}
const ids = (roles, r) => Object.keys(roles).filter((id) => roles[id] === r);
const base = (C) => ({ alive: hostMem(C).alive, dead: hostMem(C).dead });

async function night(C, day) {
  await secrets(C);
  await C.H.setStage('werewolf', { ...base(C), phase: 'night', day, endsAt: C.now() + NDUR(C) });
}

// Most-picked id; ties resolved at random (night) or as nobody (vote).
function top(votes, tie) {
  const t = {};
  votes.forEach((id) => { t[id] = (t[id] || 0) + 1; });
  const max = Math.max(0, ...Object.values(t));
  const best = Object.keys(t).filter((id) => t[id] === max);
  return { t, id: best.length === 1 ? best[0] : best.length && tie ? shuffle(best)[0] : null };
}

async function dawn(C) {
  const mem = hostMem(C), st = C.stage;
  const act = (id) => { const t = C.inputs[id] && C.inputs[id].t; return mem.alive.includes(id) && mem.alive.includes(t) ? t : null; };
  const [seer] = ids(mem.roles, 's'), [guard] = ids(mem.roles, 'g');
  const prey = top(ids(mem.roles, 'w').map(act).filter((t) => t && mem.roles[t] !== 'w'), true).id;
  const safe = act(guard) !== mem.last ? act(guard) : null;
  const look = act(seer);
  if (look) mem.seen[look] = mem.roles[look] === 'w';
  mem.last = safe;
  const died = prey && prey !== safe ? prey : null;
  if (died) kill(mem, died);
  if (await over(C)) return;
  await secrets(C);
  await C.H.setStage('werewolf', { ...base(C), phase: 'day', day: st.day, died, role: died ? mem.roles[died] : null, endsAt: C.now() + DDUR(C) });
}
function kill(mem, id) {
  mem.alive = mem.alive.filter((x) => x !== id);
  mem.dead = [...mem.dead, { id, r: mem.roles[id] }];
}
const vote = (C) => C.H.setStage('werewolf', { ...base(C), phase: 'vote', day: C.stage.day, endsAt: C.now() + VDUR(C) });

async function count(C) {
  const mem = hostMem(C);
  const { t, id } = top(mem.alive.map((x) => C.inputs[x] && C.inputs[x].t).filter((x) => mem.alive.includes(x)), false);
  if (id) kill(mem, id);
  if (await over(C)) return;
  await C.H.setStage('werewolf', { ...base(C), phase: 'out', day: C.stage.day, out: id, role: id ? mem.roles[id] : null, tally: t });
}

async function over(C) {
  const { roles, alive } = C.H.mem;
  const bad = alive.filter((id) => roles[id] === 'w').length;
  const winner = !bad ? 'v' : bad >= alive.length - bad ? 'w' : null;
  if (!winner) return false;
  const gains = {};
  Object.entries(roles).forEach(([id, r]) => { if ((r === 'w') === (winner === 'w')) gains[id] = (winner === 'w' ? 10 : 6) + (alive.includes(id) ? 2 : 0); });
  await addGains(C, gains);
  await C.H.secrets(null);
  await C.H.setStage('werewolf', { phase: 'end', winner, roles, gains });
  return true;
}

export default g;
