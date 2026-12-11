// AI content: the studio (Streamlit) writes rooms/<code>/content = { quiz:[...], tabu:[...], herd:[...],
// undercover:[...], spectrum:[...] }. Banks in data.js are swapped in place, so every game module that
// imported them plays the room's content. Rooms without content keep the default banks.
import * as D from './data.js';
import { setPackKey } from './ui.js';

const orig = { QUIZ: [...D.QUIZ], TABU: [...D.TABU], HERD: [...D.HERD], UNDERCOVER: [...D.UNDERCOVER], SPECTRUM: [...D.SPECTRUM] };
const fill = (arr, src) => arr.splice(0, arr.length, ...src);
const ok = (a) => Array.isArray(a) && a.length > 0;
const list = (x) => (Array.isArray(x) ? x : x && typeof x === 'object' ? Object.values(x) : []).filter(Boolean);

export function useContent(code, content) {
  const c = content || {};
  const quiz = list(c.quiz).filter((x) => x.q && list(x.o).length === 4).map((x) => ({ q: x.q, o: list(x.o), a: +x.a || 0 }));
  const tabu = list(c.tabu).filter((x) => x.w).map((x) => ({ w: x.w, ban: list(x.ban) }));
  const herd = list(c.herd).map((x) => (typeof x === 'string' ? x : x.q)).filter(Boolean);
  const uc = list(c.undercover).filter((x) => x.w && x.u).map((x) => [x.w, x.u]);
  const sp = list(c.spectrum).filter((x) => x.l && x.r).map((x) => [x.l, x.r]);
  fill(D.QUIZ, ok(quiz) ? quiz : orig.QUIZ);
  fill(D.TABU, ok(tabu) ? tabu : orig.TABU);
  fill(D.HERD, ok(herd) ? herd : orig.HERD);
  fill(D.UNDERCOVER, ok(uc) ? uc : orig.UNDERCOVER);
  fill(D.SPECTRUM, ok(sp) ? sp : orig.SPECTRUM);
  setPackKey(ok(quiz) || ok(tabu) || ok(herd) || ok(uc) || ok(sp) ? 'ai_' + code : '');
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
