import { makeMenu, board } from './menu.js';
import kuis from './kuis.js';
import tabu from './tabu.js';
import frekuensi from './frekuensi.js';
import undercover from './undercover.js';
import gelombang from './gelombang.js';

export const GAMES = {};
[kuis, tabu, frekuensi, undercover, gelombang, board].forEach((g) => { GAMES[g.id] = g; });
GAMES.menu = makeMenu(GAMES);
