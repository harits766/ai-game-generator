import { bars, columns, day, driftBars, modelLines, num, pct, sparks, status } from '../js/charts.js';

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

// ---------------- diagram ----------------
// Kotak: [id, x, y, judul, keterangan, jenis]. Panah: [titik-titik "x,y ...", label, x label, y label]. Ukuran kotak W x H.
const W = 200, H = 70;
const FLOWS = {
  sistem: {
    size: [900, 440], label: 'Diagram sistem: browser, Firebase, Railway, Neon, Gemini, OpenAI, dan GitHub',
    boxes: [
      ['studio', 0, 0, 'Studio host', 'Laptop, login Google'],
      ['arena', 0, 170, 'Arena', 'HP peserta + layar host'],
      ['github', 0, 350, 'GitHub', 'Kode + job tiap Senin'],
      ['rtdb', 350, 170, 'Firebase', 'Room realtime + login', 'out'],
      ['netlify', 350, 350, 'Firebase Hosting', 'Halaman web statis', 'out'],
      ['api', 350, 0, 'Railway', 'API FastAPI, Docker', 'out'],
      ['gemini', 700, 0, 'Gemini', 'AI utama, gratis', 'ai'],
      ['openai', 700, 90, 'OpenAI', 'AI cadangan, ada batas', 'ai'],
      ['neon', 700, 180, 'Neon Postgres', 'Akun, kuota, penilaian'],
    ],
    arrows: [
      ['200,35 350,35', 'materi, chat', 275, 26], ['550,35 700,35', 'soal', 625, 26], ['550,50 640,50 640,125 700,125', '', 0, 0],
      ['550,60 610,60 610,215 700,215', 'data akun', 655, 206], ['450,70 450,170', 'tulis room', 450, 125],
      ['200,205 350,205', 'jawaban, skor', 275, 196], ['350,220 200,220', '', 0, 0], ['100,170 100,120 390,120 390,70', 'penilaian', 235, 112],
      ['200,385 350,385', 'web/', 275, 376], ['100,420 100,434 590,434 590,110 520,110 520,70', 'api/, tiap merge', 590, 300],
    ],
  },
  data: {
    size: [900, 270], label: 'Alur data mingguan dari Wikipedia sampai urutan menu',
    boxes: [
      ['a', 0, 0, 'Wikipedia', 'Kunjungan harian 13 artikel'], ['b', 233, 0, 'Bersihin', 'Jumlahin per minggu utuh'],
      ['c', 467, 0, '10 fitur', 'Perubahan, musim, gejolak'], ['d', 700, 0, 'Latih 4 model', 'Uji maju minggu ke minggu'],
      ['e', 700, 130, 'Cek drift', 'Data dan error model', 'out'], ['f', 467, 130, 'Urutan menu', 'Pakai prediksi kalau aman', 'out'],
      ['g', 233, 130, 'Tes + PR', 'Dicek orang, baru merge'], ['h', 0, 130, 'Live', 'Firebase dan Railway', 'out'],
    ],
    arrows: [['200,35 233,35'], ['433,35 467,35'], ['667,35 700,35'], ['800,70 800,130'], ['700,165 667,165'], ['467,165 433,165'], ['233,165 200,165'],
      ['850,200 850,245 567,245 567,200', 'drift: balik ke data asli, prediksi ga dipakai', 710, 240]],
  },
  feedback: {
    size: [900, 244], label: 'Alur penilaian pemain sampai balik ke pembuat soal',
    boxes: [
      ['a', 0, 0, 'Peserta dan host', 'Nilai, keluhan, komentar'], ['b', 233, 0, 'API', 'Cek orangnya ada di room', 'out'],
      ['c', 467, 0, 'Neon Postgres', 'Disimpan tanpa nama'], ['d', 700, 0, 'OpenAI', 'Kelompokin isi komentar', 'ai'],
      ['e', 0, 170, 'Pembuat soal', 'Instruksi perbaikan', 'ai'], ['f', 350, 170, 'Rekomendasi', 'Geser urutan dikit', 'out'], ['g', 700, 170, 'Pantau model', 'Peluang keluhan naik', 'out'],
    ],
    arrows: [['200,35 233,35'], ['433,35 467,35'], ['667,26 700,26'], ['700,46 667,46'],
      ['567,70 567,115 100,115 100,170', 'min. 8 penilaian, 2 room', 260, 107], ['567,115 450,115 450,170'], ['567,115 800,115 800,170', 'min. 20 per jendela', 700, 107]],
  },
};

function flow({ size, label, boxes, arrows }) {
  return `<svg viewBox="-2 -2 ${size[0] + 4} ${size[1] + 4}" role="img" aria-label="${esc(label)}">
    <defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L8 4L0 8z"/></marker></defs>
    ${arrows.map(([p]) => `<path d="M${p.replaceAll(' ', 'L')}" marker-end="url(#tip)"/>`).join('')}
    ${boxes.map(([, x, y, t, s, kind]) => `<g class="${kind || ''}"><rect x="${x}" y="${y}" width="${W}" height="${H}" rx="6"/><text class="t" x="${x + 14}" y="${y + 30}">${esc(t)}</text><text class="s" x="${x + 14}" y="${y + 51}">${esc(s)}</text></g>`).join('')}
    ${arrows.filter((a) => a[1]).map(([, t, x, y]) => `<text class="l" x="${x}" y="${y}" text-anchor="middle">${esc(t)}</text>`).join('')}</svg>`;
}
document.querySelectorAll('[data-flow]').forEach((el) => { el.innerHTML = flow(FLOWS[el.dataset.flow]); });

// ---------------- angka dari monitor.json ----------------
const facts = (rows) => `<dl class="facts">${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;

function eda(m) {
  const edges = [-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3], n = Array(edges.length + 1).fill(0);
  let all = 0, calm = 0;
  m.series.forEach(({ views }) => views.slice(1).forEach((v, i) => {
    if (!views[i]) return;
    const c = v / views[i] - 1;
    n[edges.filter((e) => c >= e).length] += 1; all += 1; calm += Math.abs(c) < 0.1;
  }));
  const names = ['<-30%', '-25%', '-15%', '-5%', '+5%', '+15%', '+25%', '>+30%'];
  return `${facts([['Rentang data', `${num(m.data.weeks)} minggu`], ['Baris mingguan', num(m.data.rows)], ['Artikel', num(m.data.articles)], ['Baris siap latih', num(m.data.training_rows)]])}
    <h3>Minat tiap game dari waktu ke waktu</h3>
    <p>Kunjungan mingguan ke artikel game sejenis, ${day(m.data.from, true)} sampai ${day(m.data.to, true)}. Tinggi grafiknya ga bisa dibandingin antar game, tiap kotak punya skala sendiri.</p>
    ${sparks(m.weeks, m.series)}
    <p class="muted">Penyusup dan Malam Serigala bentuknya mirip karena ngambil dari artikel yang sama. Tiga game lain ga punya artikel yang cocok, jadi ga ikut diurutin.</p>
    <h3>Seberapa sering minatnya loncat</h3>
    <p>${pct(calm / all)} perubahan mingguan di bawah 10%. Itu sebabnya tebakan "minggu depan sama kayak minggu ini" susah dikalahin, dan itu yang jadi pembandingnya. Lebar tiap batang 10%, labelnya titik tengah.</p>
    ${columns(names.map((label, i) => ({ label, n: n[i] })), 'Sebaran perubahan kunjungan per minggu')}`;
}

function model(m) {
  const e = m.evaluation, naive = e.models[0].test.mae, best = e.models.find((x) => x.name === e.champion);
  const beats = e.gain_test > 0;
  return `<p>Yang ditebak: perubahan kunjungan minggu depan. Tiap minggu uji cuma ditebak pakai data sebelum minggu itu, sama kayak kondisi aslinya. Model dipilih dari minggu-minggu awal, terus dinilai di 13 minggu terakhir yang belum pernah dipakai buat milih.</p>
    ${facts([['Model terpilih', esc(e.champion)], [beats ? 'Error lebih kecil dari naif' : 'Error lebih besar dari naif', pct(Math.abs(e.gain_test), 1)], ['Arah naik atau turun benar', pct(best.test.direction, 1)]])}
    <p>Untungnya ${beats ? 'ada tapi tipis' : 'lagi ga ada'}. ${m.in_use ? 'Makanya prediksinya cuma jadi satu dari empat angka penentu tren di menu, bukan penentu sendirian.' : 'Makanya prediksinya lagi ga dipakai di menu.'}</p>
    <h3>Error di 13 minggu terakhir, makin pendek makin bagus</h3>
    ${bars(e.models.map((x) => ({ label: x.name, value: x.test.mae, mark: naive })), { format: (v) => num(v, 3), markName: 'Error tebakan naif', head: ['Model', 'MAE (log)'] })}
    <h3>Konsisten atau cuma hoki</h3><p>Rata-rata error 8 minggu. Garis model di bawah garis abu-abu berarti dia lagi berguna.</p>${modelLines(m)}`;
}

function drift(m) {
  const d = m.data_drift, md = m.model_drift;
  return `<div class="checks">
      <div><b>Data drift</b>${status(d.status)}<p>Bentuk data 8 minggu terakhir dibandingin sama semua minggu sebelumnya pakai PSI. Batas tiap fitur diambil dari riwayatnya sendiri: 95% jendela 8 minggu di masa lalu ada di bawah angka itu. Alarm nyala kalau minimal 2 fitur lewat.</p></div>
      <div><b>Model drift</b>${status(md.status)}<p>Error model sekarang ${num(md.ratio * 100)}% dari tebakan naif. Kalau nyampe 100%, prediksinya otomatis dicopot dari menu sampai modelnya bener lagi.</p></div>
    </div>
    <h3>Pergeseran tiap fitur minggu ini</h3>${driftBars(m)}
    <p>Model selalu dilatih ulang tiap Senin, ada drift atau ngga. Yang ditentuin drift itu boleh ngganya hasilnya dipakai.</p>
    <p class="muted">Terakhir dihitung ${new Date(m.generated_at).toLocaleDateString('id-ID', { dateStyle: 'long' })}.</p>`;
}

const set = (id, html) => { document.getElementById(id).innerHTML = html; };
try {
  const r = await fetch('monitor.json', { cache: 'no-cache' });
  if (!r.ok) throw new Error(r.status);
  const m = await r.json();
  set('eda', eda(m)); set('modelbox', model(m)); set('driftbox', drift(m));
} catch (e) {
  console.error(e);
  ['eda', 'modelbox', 'driftbox'].forEach((id) => set(id, '<p>Angkanya gagal dimuat. Coba muat ulang halaman ini.</p>'));
}
