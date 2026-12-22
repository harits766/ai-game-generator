import { esc, chip, confetti, sfx } from './common.js';
import { GM_LINES } from '../data.js';
import { pick, teamName } from '../ui.js';
import { TREND } from '../trend.js';

const week = (d) => new Date(d + 'T00:00:00').toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' });

const tile = (g, id, extra = '', trend = null) => `
  <button class="tile ${extra}" data-act="pick" data-arg="${id}">
    ${trend ? `<span class="rankno">#${trend.rank}</span>` : ''}<span class="te">${g.emoji}</span><b>${esc(g.name)}</b><small>${esc(g.blurb)}</small>
    <span class="tags">${g.min ? `<em class="tag">min ${g.min} org</em>` : ''}${trend && trend.dir === 'naik' ? '<em class="tag naik">📈 lagi naik</em>' : ''}</span>
  </button>`;

export function makeMenu(GAMES) {
  return {
    id: 'menu', name: 'Menu', emoji: '🏠',
    host(C) {
      const n = C.active.length;
      const ai = C.meta.ai;
      const pickId = ai && GAMES[ai.game] ? ai.game : null;
      return `
      <div class="menuhead">
        <div class="row"><button class="btn" data-act="showJoin">📱 QR Join</button><button class="btn" data-act="split">🔀 Acak Kubu</button><button class="btn" data-act="showBoard">📣 Klasemen ke semua HP</button></div>
      </div>
      ${n < 3 ? `<div class="card warn">Baru ${n} orang yang masuk. Klik <b>📱 QR Join</b> biar yang lain scan.</div>` : ''}
      ${pickId ? `
        <section class="group aipick">
          <h3>⭐ Game buat acara ini <small>${ai.custom ? 'game custom' : 'dipilih di studio'}${ai.rounds ? ` • ${ai.rounds} konten` : ''}${ai.topic ? ` • topik: ${esc(ai.topic)}` : ''}${ai.doc ? ` • materi: ${esc(ai.doc)}` : ''}</small></h3>
          <div class="tiles">${tile(GAMES[pickId], pickId, 'hero')}</div>
        </section>` : ''}
      ${pickId ? '' : `
      <section class="group">
        <h3>🔥 Paling dicari <small>Diurutin dari kunjungan Wikipedia ke game sejenis, minggu ${week(TREND.week)}</small></h3>
        <div class="tiles">${TREND.ranked.map((t) => tile(GAMES[t.engine], t.engine, '', t)).join('')}</div>
      </section>
      <section class="group">
        <h3>🎯 Pilihan kami <small>Belum ada data trend yang kuat, tapi seru buat selingan</small></h3>
        <div class="tiles">${TREND.picks.map((id) => tile(GAMES[id], id)).join('')}</div>
      </section>`}`;
    },
    hostActs: {
      pick: (C, id) => {
        const g = GAMES[id];
        if (g.min && C.active.length < g.min) { if (!confirm(`${g.name} idealnya minimal ${g.min} orang (sekarang ${C.active.length}). Tetep mulai?`)) return; }
        start(C, g);
      },
      showBoard: (C) => C.H.setStage('board'),
    },
    player(C) {
      const ranked = [...C.plist].sort((a, b) => (b.pts || 0) - (a.pts || 0)).slice(0, 5);
      return `<div class="card center lobby">
        <div class="bigav">${esc(C.me.av)}</div>
        <h2>Halo, ${esc(C.me.name)}!</h2>
        <p class="teamtag t${C.me.team}">Lu di ${C.me.team === 'A' ? '🟢' : '🟡'} ${esc(teamName(C.me.team))}</p>
        <p class="muted">Host lagi milih game. Ramein dulu pake tombol reaksi di bawah 👇</p>
      </div>
      <div class="card"><h3>Yang udah masuk (${C.active.length})</h3><div class="chips">${C.active.map((p) => chip(p)).join('')}</div></div>
      ${ranked.some((p) => p.pts) ? `<div class="card"><h3>🏆 Top 5</h3><ol class="board">${ranked.map((p, i) => `<li><span class="rank">${i + 1}</span>${chip(p)}<b>${p.pts || 0}</b></li>`).join('')}</ol></div>` : ''}`;
    },
    psig: (C) => JSON.stringify([C.stage.k, C.me, C.active.map((p) => [p.name, p.av, p.team, p.pts])]),
  };
}

const redraw = (C) => C.redraw();

async function start(C, g) {
  await C.H.secrets(null);
  C.H.mem = {};
  if (g.start) await g.start(C);
  else await C.H.setStage(g.id, { phase: 'intro' });
  if (g.say) C.H.say(typeof g.say === 'function' ? g.say(C) : g.say);
}

export const board = {
  id: 'board', name: 'Klasemen', emoji: '🏆',
  host: (C) => `<div class="card">${C.S.boardHtml(C)}</div><div class="hostbar"><button class="btn primary" data-act="toMenu">🏠 Balik ke menu</button></div>`,
  hostActs: { toMenu: (C) => C.H.menu() },
  player: (C) => {
    const rank = [...C.plist].sort((a, b) => (b.pts || 0) - (a.pts || 0)).findIndex((p) => p.id === C.me.id) + 1;
    return `<div class="card center"><p>Peringkat lu</p><div class="bignum">#${rank}</div><p class="muted">${C.me.pts || 0} poin</p></div><div class="card">${C.S.boardHtml(C, 10)}</div>`;
  },
  fx: (C, prev) => { if (!prev || prev.k !== C.stage.k) { sfx.win(); confetti(160); } },
};

export const menuSay = () => pick(GM_LINES.menu);
