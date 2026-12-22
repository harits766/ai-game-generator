// AI content: the studio writes rooms/<code>/content = { quiz:[...] } (one kind per game, see READ below). Banks in data.js are swapped in place, so every game module that
// imported them plays the room's content. Rooms without content keep the default banks.
import * as D from './data.js';
import { setPackKey } from './ui.js';

const orig = Object.fromEntries(Object.entries(D).filter(([k]) => k !== 'AVATARS' && k !== 'GM_LINES').map(([k, v]) => [k, [...v]]));
const fill = (arr, src) => arr.splice(0, arr.length, ...src);
const list = (x) => (Array.isArray(x) ? x : x && typeof x === 'object' ? Object.values(x) : []).filter(Boolean);
const texts = (x) => list(x).map((v) => (typeof v === 'string' ? v : v.q)).filter(Boolean);
const words = (x) => list(x).filter((v) => v.w && v.c).map((v) => ({ w: v.w, c: v.c }));

// bank in data.js -> [how to read the room's items, fewest items the game can run on]
const READ = {
  QUIZ: [(c) => list(c.quiz).filter((x) => x.q && list(x.o).length === 4).map((x) => ({ q: x.q, o: list(x.o), a: +x.a || 0 })), 1],
  TABU: [(c) => list(c.tabu).filter((x) => x.w).map((x) => ({ w: x.w, ban: list(x.ban) })), 1],
  HERD: [(c) => texts(c.herd), 1],
  UNDERCOVER: [(c) => list(c.undercover).filter((x) => x.w && x.u).map((x) => [x.w, x.u]), 1],
  SPECTRUM: [(c) => list(c.spectrum).filter((x) => x.l && x.r).map((x) => [x.l, x.r]), 1],
  KIBUL: [(c) => list(c.kibul).filter((x) => x.q && x.a).map((x) => ({ q: x.q, a: String(x.a), alt: list(x.alt) })), 1],
  RECEH: [(c) => texts(c.receh), 4],
  SIPALING: [(c) => texts(c.sipaling), 1],
  SIAPA: [(c) => texts(c.siapa), 1],
  LIFE: [(c) => texts(c.life), 1],
  GAMBAR: [(c) => list(c.gambar).map((x) => x.w).filter(Boolean), 1],
  BINGO: [(c) => words(c.bingo), 12],
  TTS: [(c) => words(c.tts), 6],
  TOD: [(c) => { const t = list(c.tod).filter((x) => x.q && (x.k === 'T' || x.k === 'D')); return t.some((x) => x.k === 'T') && t.some((x) => x.k === 'D') ? t : []; }, 2],
};

export function useContent(code, content) {
  const c = content || {};
  let ai = false;
  for (const [bank, [read, min]] of Object.entries(READ)) {
    const items = read(c);
    const ok = items.length >= min;
    fill(D[bank], ok ? items : orig[bank]);
    ai = ai || ok;
  }
  setPackKey(ai ? 'ai_' + code : '');
}

// Custom game (slot 6) plays on one of the 5 engines; its name, rules and blurb replace the base game's
// intro card for everyone in the room.
const base = {};
export function useCustom(GAMES, ai) {
  Object.entries(base).forEach(([id, b]) => Object.assign(GAMES[id], b));
  const c = ai && ai.custom;
  if (!c || !GAMES[ai.game]) return;
  const g = GAMES[ai.game];
  base[ai.game] = base[ai.game] || { name: g.name, emoji: g.emoji, blurb: g.blurb, steps: g.steps, say: g.say };
  Object.assign(g, { name: c.name, emoji: c.emoji || '🧪', blurb: c.blurb || g.blurb, steps: list(c.steps).length ? list(c.steps) : g.steps,
    say: `${c.name}! Game custom buatan AI, mainnya pakai mesin ${c.base}. Gas!` });
}
