// Bagian "Pantau model" di halaman Admin: gabungan hasil job mingguan (monitor.json) dan data hidup dari API.
import { bars, day, driftBars, modelLines, num, pct, status, table } from '../js/charts.js';

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const ACTIONS = 'https://github.com/harits766/ai-game-generator/actions/workflows/refresh-data.yml';
const STALE_DAYS = 10;

export async function loadMonitor(api) {
  const weekly = fetch('../jeroan/monitor.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  const live = api('/admin/monitor').catch((e) => { console.error(e); return null; });
  return { weekly: await weekly, live: await live };
}

const check = (title, state, text) => `<div><b>${title}</b>${status(state)}<p>${text}</p></div>`;
const chance = (p) => (p > 0.99 ? 'di atas 99%' : p < 0.01 ? 'di bawah 1%' : pct(p));
const waiting = (r, what) => `Baru ${num(r.n_now)} ${what} di 28 hari ini dan ${num(r.n_before)} di 12 minggu sebelumnya. Dihitung kalau dua-duanya minimal ${r.min_n}.`;

function complaintText(f) {
  if (f.p_up == null) return waiting(f, 'penilaian');
  return `Peluang keluhan beneran naik: ${chance(f.p_up)}. Sekarang ${pct(f.rate_now)}, sebelumnya ${pct(f.rate_before)}. Perkiraan 28 hari ke depan ${pct(f.expected)} (antara ${pct(f.low)} sampai ${pct(f.high)}).`;
}

function weeklyHtml(m) {
  if (!m) return '<div class="card"><h2>Drift mingguan</h2><p>Laporannya gagal dimuat. Coba muat ulang.</p></div>';
  const age = Math.floor((Date.now() - new Date(m.generated_at)) / 864e5), md = m.model_drift;
  return `${age > STALE_DAYS ? `<div class="card warn">Laporan drift terakhir udah ${age} hari. Job mingguannya kemungkinan gagal, atau PR-nya belum di-merge. <a href="${ACTIONS}" target="_blank" rel="noopener">Cek GitHub Actions</a></div>` : ''}
  <div class="card"><h2>Drift mingguan</h2>
    <p class="muted">Dihitung GitHub Actions tiap Senin dari kunjungan Wikipedia. Data sampai minggu ${day(m.data.to, true)}.</p>
    <div class="checks">
      ${check('Data drift', m.data_drift.status, `${m.data_drift.features.filter((f) => f.status === 'drift').length} dari ${m.data_drift.features.length} fitur lewat batas. Alarm nyala kalau minimal 2.`)}
      ${check('Model drift', md.status, `Error model ${num(md.ratio * 100)}% dari error tebakan naif di 8 minggu terakhir. Kalau lewat 100%, prediksinya otomatis ga dipakai.`)}
    </div>
    <h3>Error model dari waktu ke waktu</h3>${modelLines(m)}
    <h3>Pergeseran tiap fitur</h3>${driftBars(m)}
    <p>${m.in_use ? `Prediksi model ${esc(m.evaluation.champion)} lagi dipakai buat urutan menu.` : 'Prediksi model lagi ga dipakai. Urutan menu balik ke data asli.'}</p>
    <div class="row"><a class="btn" href="${ACTIONS}" target="_blank" rel="noopener">Latih ulang di GitHub Actions</a></div>
  </div>`;
}

function liveHtml(l) {
  if (!l) return '<div class="card"><h2>Penilaian dan AI</h2><p>Datanya gagal dimuat. Coba muat ulang.</p></div>';
  const { feedback: f, ai, choices: c, taste: t } = l;
  return `<div class="card"><h2>Penilaian pemain</h2>
    <p>${f.reviews ? `${num(f.reviews)} penilaian dari ${num(f.rooms)} room di 28 hari terakhir, rata-rata ${num(f.average, 1)} dari 5.` : 'Belum ada penilaian di 28 hari terakhir. Kartunya muncul di HP peserta dan layar host setiap habis satu game.'}</p>
    <div class="checks">
      ${check('Prediksi keluhan', f.forecast.status, complaintText(f.forecast))}
      ${check('Pilihan game host', c.status, c.percentile == null ? waiting(c, 'room') : `Campuran game yang dipilih bergeser ${pct(c.distance)} dari 12 minggu sebelumnya.`)}
      ${check('Tren cocok sama selera', t.status, t.rho == null ? `Baru ${t.games} game yang punya minimal ${t.min_n} penilaian. Butuh ${t.min_games} game.` : `Korelasi urutan menu sama nilai pemain: ${num(t.rho, 2)}. Makin minus, makin kebalik: yang lagi tren malah ga disukai. Alarm nyala kalau minusnya kecil kemungkinan cuma kebetulan.`)}
    </div>
    ${f.tags.length ? `<h3>Keluhan paling sering</h3>${bars(f.tags.map((x) => ({ label: x.name, value: x.n })), { head: ['Keluhan', 'Jumlah'] })}` : ''}
    ${f.games.length ? `<h3>Per game, 16 minggu terakhir</h3>${table(['Game', 'Penilaian', 'Rata-rata', 'Ngeluh', 'Perbaikan soal aktif'], f.games.map((g) => [g.name, num(g.n), num(g.average, 1), num(g.complaints), num(g.fixes)]))}` : ''}
    ${f.label_check.n ? `<p>Bacaan AI cocok sama keluhan yang dipilih pemain di ${num(f.label_check.match)} dari ${num(f.label_check.n)} komentar.</p>` : ''}
    ${f.comments.length ? `<h3>Komentar terbaru</h3><ul class="comments">${f.comments.map((x) => `<li>${esc(x.text)}<br><small>${esc(x.game)}, nilai ${x.rating}, ${x.role}${x.tags.length ? `, ${esc(x.tags.join(', ').toLowerCase())}` : ''}</small></li>`).join('')}</ul>` : ''}
  </div>
  <div class="card"><h2>Pemakaian AI</h2>
    <p>Urutan model sekarang: ${esc(ai.order.join(', lalu ') || 'ga ada, semua pakai generator cadangan')}.</p>
    <p>${ai.openai_on ? `OpenAI bulan ini $${num(ai.openai_usd, 3)} dari batas $${num(ai.openai_cap, 2)}, hari ini ${ai.openai_today} dari ${ai.openai_daily} panggilan. Kalau batasnya kena, OpenAI berhenti sendiri.` : 'OpenAI belum nyala. Isi OPENAI_API_KEY di Railway.'}</p>
    <div class="checks">${check('AI gagal jawab', ai.failures.status, ai.failures.p_up == null ? waiting(ai.failures, 'panggilan') : `Peluang gagalnya beneran naik: ${chance(ai.failures.p_up)}. Sekarang ${pct(ai.failures.rate_now, 1)}, sebelumnya ${pct(ai.failures.rate_before, 1)}.`)}</div>
    ${ai.models.length ? `<h3>Per model, 28 hari</h3>${table(['Model', 'Panggilan', 'Berhasil', 'Biasanya', 'Paling lambat (p95)', 'Biaya'], ai.models.map((m) => [m.model, num(m.calls), pct(m.ok / m.calls), num(m.p50_ms / 1000, 1) + ' dtk', num(m.p95_ms / 1000, 1) + ' dtk', '$' + num(m.usd, 3)]))}` : ''}
    ${ai.quality.length ? `<h3>Kualitas soal buatan AI, 28 hari</h3>${table(['Model', 'Diminta', 'Lolos aturan', 'Jawaban ada di materi'], ai.quality.map((q) => [q.model, num(q.asked), pct(q.kept / q.asked), q.checked ? pct(q.grounded / q.checked) : 'ga dinilai']))}` : ''}
  </div>`;
}

export const monitorHtml = (m) => `<h2 id="pantau">Pantau model</h2>
  <p class="muted">Cara kerjanya ada di <a href="../jeroan/">halaman jeroan</a>.</p>${weeklyHtml(m.weekly)}${liveHtml(m.live)}`;
