// Grafik SVG kecil tanpa library, dipakai halaman jeroan dan Admin. Tiap grafik punya tabel angkanya.
// Warna: data = var(--data), pembanding = var(--mut). Hijau dan emas dipakai buat kubu, jadi ga dipakai di sini.
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export const num = (v, d = 0) => (v == null ? '-' : v.toLocaleString('id-ID', { minimumFractionDigits: d, maximumFractionDigits: d }));
export const pct = (v, d = 0) => (v == null ? '-' : num(v * 100, d) + '%');
export const day = (iso, year = false) => new Date(iso + 'T00:00:00').toLocaleDateString('id-ID', { day: 'numeric', month: 'short', ...(year ? { year: 'numeric' } : {}) });

export const table = (head, rows) => `<div class="tablewrap"><table class="nums"><thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead>
  <tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const more = (head, rows) => `<details class="datatable"><summary>Lihat angkanya</summary>${table(head, rows)}</details>`;

/** Baris batang mendatar. rows: [{ label, value, mark? }], mark = batas yang digambar sebagai garis tegak. */
export function bars(rows, { format = num, markName = '', head = ['Nama', 'Nilai'] } = {}) {
  const max = Math.max(...rows.flatMap((r) => [r.value, r.mark || 0])) || 1;
  return `<div class="bars">${rows.map((r) => `<div class="brow" title="${esc(r.label)}: ${format(r.value)}${r.mark != null ? `, ${markName} ${format(r.mark)}` : ''}">
      <span class="blabel">${esc(r.label)}</span>
      <span class="btrack"><i style="width:${(100 * r.value) / max}%"></i>${r.mark != null ? `<b style="left:${(100 * r.mark) / max}%"></b>` : ''}</span>
      <span class="bval">${format(r.value)}</span></div>`).join('')}</div>
    ${rows[0]?.mark != null ? `<p class="legend"><span><i class="kmark"></i>${esc(markName)}</span></p>` : ''}
    ${more([...head, ...(rows[0]?.mark != null ? [markName] : [])], rows.map((r) => [r.label, format(r.value), ...(r.mark != null ? [format(r.mark)] : [])]))}`;
}

/** Garis waktu. series: [{ name, values, base? }], base = pembanding (abu-abu). x = tanggal ISO. */
export function lines(x, series, { format = num, label }) {
  const W = 720, H = 240, L = 62, R = 12, T = 12, B = 32;
  const top = Math.max(...series.flatMap((s) => s.values)) * 1.1;
  const step = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5].find((s) => top / s <= 6) || top / 5;
  const px = (i) => L + (i * (W - L - R)) / (x.length - 1), py = (v) => H - B - (v / top) * (H - T - B);
  const ticks = Array.from({ length: Math.floor(top / step) + 1 }, (_, i) => i * step);
  const dates = [0, 1, 2, 3].map((i) => Math.round((i * (x.length - 1)) / 3));
  return `<div class="chart" data-lines="${esc(JSON.stringify({ x, series, L, R, W }))}">
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">
      ${ticks.map((t) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${py(t)}" y2="${py(t)}"/><text x="${L - 8}" y="${py(t) + 4}" text-anchor="end">${format(t)}</text>`).join('')}
      ${dates.map((i, k) => `<text x="${px(i)}" y="${H - 6}" text-anchor="${k === 0 ? 'start' : k === 3 ? 'end' : 'middle'}">${day(x[i])}</text>`).join('')}
      ${series.map((s) => `<polyline class="${s.base ? 'base' : 'data'}" points="${s.values.map((v, i) => `${px(i).toFixed(1)},${py(v).toFixed(1)}`).join(' ')}"/>`).join('')}
      <line class="cursor" y1="${T}" y2="${H - B}" hidden/>
    </svg><div class="tip" hidden></div></div>
    <p class="legend">${series.map((s) => `<span><i class="${s.base ? 'kbase' : 'kdata'}"></i>${esc(s.name)}</span>`).join('')}</p>
    ${more(['Minggu', ...series.map((s) => s.name)], x.map((d, i) => [day(d, true), ...series.map((s) => format(s.values[i]))]))}`;
}

/** Satu kotak kecil per seri, skalanya sendiri-sendiri. */
export const sparks = (x, items) => `<div class="sparks">${items.map(({ name, views }) => {
  const top = Math.max(...views), last = views[views.length - 1];
  return `<figure title="${esc(name)}: paling tinggi ${num(top)}, terakhir ${num(last)}"><figcaption>${esc(name)}<small>${num(last)} per minggu</small></figcaption>
    <svg viewBox="0 0 200 56" preserveAspectRatio="none" role="img" aria-label="Kunjungan mingguan ${esc(name)}"><polyline class="data" points="${views.map((v, i) => `${((i * 200) / (views.length - 1)).toFixed(1)},${(54 - (52 * v) / top).toFixed(1)}`).join(' ')}"/></svg></figure>`;
}).join('')}</div>`;

/** Histogram kolom. bins: [{ label, n }] */
export function columns(bins, label) {
  const max = Math.max(...bins.map((b) => b.n));
  return `<div class="cols" role="img" aria-label="${esc(label)}">${bins.map((b) => `<div title="${esc(b.label)}: ${num(b.n)}"><i style="height:${(100 * b.n) / max}%"></i><small>${esc(b.label)}</small></div>`).join('')}</div>
    ${more(['Rentang', 'Jumlah'], bins.map((b) => [b.label, num(b.n)]))}`;
}

const WORD = { aman: 'Aman', pantau: 'Pantau', drift: 'Drift', 'belum cukup data': 'Belum cukup data' };
export const status = (s) => `<span class="state ${s === 'drift' ? 'bad' : s === 'pantau' ? 'watch' : ''}">${WORD[s] || esc(s)}</span>`;

// Garis bantu + angka waktu disentuh atau disorot.
document.addEventListener('pointermove', (e) => {
  const box = e.target.closest?.('[data-lines]');
  document.querySelectorAll('[data-lines]').forEach((c) => { if (c !== box) { c.querySelector('.tip').hidden = true; c.querySelector('.cursor').setAttribute('hidden', ''); } });
  if (!box) return;
  const { x, series, L, R, W } = JSON.parse(box.dataset.lines), r = box.getBoundingClientRect();
  const at = ((e.clientX - r.left) / r.width) * W;
  const i = Math.max(0, Math.min(x.length - 1, Math.round(((at - L) / (W - L - R)) * (x.length - 1))));
  const cx = L + (i * (W - L - R)) / (x.length - 1), line = box.querySelector('.cursor'), tip = box.querySelector('.tip');
  line.setAttribute('x1', cx); line.setAttribute('x2', cx); line.removeAttribute('hidden');
  tip.hidden = false;
  tip.innerHTML = `<b>${day(x[i], true)}</b>${series.map((s) => `<br>${esc(s.name)}: ${num(s.values[i], 3)}`).join('')}`;
  tip.style.left = `${Math.max(0, Math.min((cx / W) * r.width + 8, r.width - tip.offsetWidth))}px`;
});

// ---------------- isi monitor.json, dipakai di dua halaman ----------------
export const modelLines = (m) => lines(m.model_drift.history.map((h) => h.week), [
  { name: `Model (${m.evaluation.champion})`, values: m.model_drift.history.map((h) => h.model) },
  { name: 'Nebak "sama kayak minggu ini"', values: m.model_drift.history.map((h) => h.naive), base: true },
], { format: (v) => num(v, 2), label: 'Rata-rata error 8 minggu, model dibanding tebakan naif' });
export const driftBars = (m) => bars(m.data_drift.features.map((f) => ({ label: f.name, value: f.psi, mark: f.limit })),
  { format: (v) => num(v, 2), markName: 'Batas alarm', head: ['Fitur', 'PSI'] });
