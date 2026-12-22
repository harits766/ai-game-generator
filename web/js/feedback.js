// Kartu penilaian setelah satu game selesai. Buat peserta dan host, boleh dilewatin.
import { esc } from './ui.js';
import { db } from './db.js';
import { API_URL } from './config.js';

// Id-nya harus sama dengan TAGS di core/complaints.py.
export const TAGS = {
  soal_salah: 'Soal atau jawabannya salah', susah: 'Kesusahan', gampang: 'Kegampangan', bingung: 'Aturannya bingungin',
  lag: 'Lag atau putus', lama: 'Kelamaan', bosan: 'Kurang seru',
};
let R = null;       // { game, name, rating, tags, busy, done, err }

export const askRating = (g) => { R = { game: g.id, name: g.name, rating: 0, tags: [] }; };
export const ratingSig = () => JSON.stringify(R);

export function ratingHtml() {
  if (!R || !API_URL) return '';
  if (R.done) return '<div class="card center rate"><p>Makasih, penilaiannya udah masuk.</p></div>';
  return `<div class="card rate">
    <h3 id="ratelabel">Gimana ${esc(R.name)} tadi?</h3>
    <div class="ratenums" role="group" aria-labelledby="ratelabel">${[1, 2, 3, 4, 5].map((n) => `<button data-act="rateNum" data-arg="${n}" aria-pressed="${n === R.rating}">${n}</button>`).join('')}</div>
    <p class="rateends"><small>Ga seru</small><small>Seru banget</small></p>
    ${R.rating ? `<p>Ada yang kurang? Boleh dikosongin.</p>
    <div class="ratetags">${Object.entries(TAGS).map(([k, v]) => `<button data-act="rateTag" data-arg="${k}" aria-pressed="${R.tags.includes(k)}">${v}</button>`).join('')}</div>
    <label for="ratetext">Komentar (opsional)</label><textarea id="ratetext" maxlength="300" rows="2" placeholder="Jangan tulis nama atau data pribadi orang"></textarea>
    ${R.err ? `<p class="err">${esc(R.err)}</p>` : ''}
    <button class="btn gold xl" data-act="rateSend" ${R.busy ? 'disabled' : ''}>${R.busy ? 'Ngirim...' : 'Kirim penilaian'}</button>` : ''}
    <p><small>Tanpa nama, dipakai buat benerin game. <a href="syarat.html" target="_blank" rel="noopener">Datanya dipakai gimana</a></small></p>
  </div>`;
}

export const ratingActs = (code, redraw) => ({
  rateNum: (n) => { R.rating = +n; redraw(); },
  rateTag: (t) => { R.tags = R.tags.includes(t) ? R.tags.filter((x) => x !== t) : [...R.tags, t]; redraw(); },
  async rateSend() {
    const mine = R;
    const comment = document.getElementById('ratetext').value;
    mine.busy = true; mine.err = '';
    redraw();
    try {
      const r = await fetch(API_URL + '/api/feedback', {
        method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + (await db.token()) },
        body: JSON.stringify({ code, game: mine.game, rating: mine.rating, tags: mine.tags, comment }),
      });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail);
      mine.done = true;
    } catch (e) {
      console.error(e);
      mine.err = typeof e.message === 'string' && e.message.startsWith('Penilaian') ? e.message : 'Belum kekirim. Coba lagi ya.';
    }
    mine.busy = false;
    redraw();
  },
});
