// Studio host: login, pilih game, bikin room AI, beli paket. Semua aturan paket & harga ada di server (api/);
// halaman ini cuma nampilin dan ngirim permintaan.
import { FIREBASE_CONFIG, API_URL, LOGIN_PROVIDERS, SUPPORT_WA } from '../js/config.js';
import { loadMonitor, monitorHtml } from './pantau.js';

const FB = 'https://www.gstatic.com/firebasejs/10.12.2/';
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const rupiah = (n) => 'Rp' + n.toLocaleString('id-ID');
const tanggal = (ts) => new Date(ts * 1000).toLocaleString('id-ID', { dateStyle: 'medium', timeStyle: 'short' });
const STATUS = { pending: 'Belum dibayar', review: 'Lagi dicek', paid: 'Lunas', failed: 'Batal', refunded: 'Dikembalikan' };
const PROVIDERS = {
  google: ['Google', (a) => new a.GoogleAuthProvider()],
  microsoft: ['Microsoft', (a) => new a.OAuthProvider('microsoft.com')],
  facebook: ['Facebook', (a) => new a.FacebookAuthProvider()],
  github: ['GitHub', (a) => new a.GithubAuthProvider()],
};

let A, auth;                 // modul Firebase Auth + instance-nya
let plans, options, me = null, games = [], room = null;
let payId = '';              // pesanan QRIS yang lagi dibuka
let admin = null;            // { orders, proofs, monitor } waktu halaman admin (#admin) kebuka
const form = { players: 12, duration_min: 20, event_type: 'kantor', topic: '', text: '', game_id: '' };
let file = null;
let chat = [], draft = '', thinking = false;   // obrolan Game Master, cuma ada di halaman ini
let editId = '';             // game custom yang lagi dibuka editornya

function notice(text, bad = false) {
  const el = $('notice');
  el.hidden = !text;
  el.textContent = text || '';
  el.className = 'notice' + (bad ? ' bad' : '');
  if (text) el.scrollIntoView({ block: 'nearest' });
}

async function api(path, { method = 'GET', json, body, blob } = {}) {
  const headers = {};
  if (auth?.currentUser) headers.Authorization = 'Bearer ' + (await auth.currentUser.getIdToken());
  if (json) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(json); }
  let r;
  try { r = await fetch(API_URL + '/api' + path, { method, headers, body }); } catch { throw new Error('Server ga bisa dihubungi. Cek internet lu terus coba lagi.'); }
  if (blob && r.ok) return r.blob();
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Ada isian yang belum pas. Cek lagi ya.');
  return data;
}

// ---------------- tampilan ----------------
function render() {
  $('account').innerHTML = me ? `<span>${esc(me.name || me.email)}</span>${me.admin ? (admin ? '<a class="btn sm" href="#">Studio</a>' : '<a class="btn sm" href="#admin">Admin</a>') : ''}<button class="btn sm" data-act="logout">Keluar</button>` : '';
  $('main').innerHTML = !me ? loginHtml() : admin ? adminHtml() : !me.consented ? consentHtml() : payHtml() + (room ? roomHtml() : '') + planHtml() + chatHtml() + createHtml() + customHtml() + ordersHtml();
  $('harga').innerHTML = admin ? '' : pricingHtml();
}

const loginHtml = () => `
  <h1>Bikin game dari materi acara lu sendiri</h1>
  <p class="lead">Upload materinya, AI bikin soalnya, peserta main dari HP tanpa install.</p>
  <div class="card">
    <h2>Masuk sebagai host</h2>
    <p class="muted">Peserta ga perlu akun, cukup kode room.</p>
    ${LOGIN_PROVIDERS.map((p) => `<button class="btn primary xl" data-act="login" data-arg="${p}">Masuk dengan ${PROVIDERS[p][0]}</button>`).join('')}
  </div>`;

const consentHtml = () => `
  <form class="card" data-form="consent">
    <h2>Sebelum mulai</h2>
    <label class="consent"><input type="checkbox" required><span>Umur gua 18 tahun ke atas, dan gua setuju sama <a href="../syarat.html" target="_blank">syarat, privasi, dan refund</a>.</span></label>
    <button class="btn primary xl">Lanjut</button>
  </form>`;

function planHtml() {
  const p = me.plan;
  const name = p.id === 'free' ? 'Gratis' : plans.products.find((x) => x.id === p.id).name;
  return `<div class="card">
    <h2>Paket lu: ${esc(name)}</h2>
    <p>Sisa <b>${p.left} dari ${p.rooms}</b> room AI${p.id === 'free' ? ' bulan ini' : ''}, maksimal ${p.players} pemain per room.${p.ends_at ? ` Aktif sampai <b>${tanggal(p.ends_at)}</b>.` : ''}</p>
    ${me.tickets.map((t) => `<div class="row"><button class="btn gold" data-act="activate" data-arg="${t.id}">Aktifkan ${esc(t.name)}</button></div>`).join('')}
    ${me.tickets.length ? '<p class="muted">Tiket mulai dihitung 24 jam sejak diaktifkan, jadi aktifin pas hari acaranya.</p>' : ''}
  </div>`;
}

const createHtml = () => `
  <form class="card" data-form="room">
    <h2>Bikin room</h2>
    <div class="fields">
      <div><label for="f-players">Jumlah pemain</label><input id="f-players" name="players" type="number" min="2" max="${me.plan.players}" required value="${form.players}"></div>
      <div><label for="f-dur">Durasi (menit)</label><input id="f-dur" name="duration_min" type="number" min="5" max="60" required value="${form.duration_min}"></div>
      <div><label for="f-event">Jenis acara</label><select id="f-event" name="event_type">${options.event_types.map((e) => `<option value="${esc(e)}" ${e === form.event_type ? 'selected' : ''}>${esc(e === 'kelas/sekolah' ? 'kelas/kampus' : e)}</option>`).join('')}</select></div>
    </div>
    <label for="f-topic">Topik</label><input id="f-topic" name="topic" maxlength="80" placeholder="mis. onboarding karyawan baru" value="${esc(form.topic)}">
    <label for="f-file">Materi (opsional: PDF, DOCX, TXT, MD, maks 5 MB)</label><input id="f-file" name="file" type="file" accept=".pdf,.docx,.txt,.md">
    ${file ? `<p class="muted">Dipakai: ${esc(file.name)}</p>` : ''}
    <label for="f-text">Atau tempel teksnya</label><textarea id="f-text" name="text" maxlength="60000">${esc(form.text)}</textarea>
    <p class="muted">Materi diproses AI Google. Jangan masukin dokumen rahasia atau data pribadi orang.</p>
    <label>Pilih game</label>
    <div class="choices">${choicesHtml()}</div>
    <button class="btn primary xl">Bikin room</button>
  </form>`;

const choicesHtml = () => games.map((g, i) => choice(g.id, g.name, (i === 0 ? 'Rekomendasi utama: ' : '') + g.reasons.join(', '))).join('')
  + me.custom_games.map((g) => choice(g.id, g.name, g.desc)).join('');
const choice = (id, name, sub) => `<label class="choice"><input type="radio" name="game_id" value="${esc(id)}" required ${id === form.game_id ? 'checked' : ''}><span>${esc(name)}<small>${esc(sub)}</small></span></label>`;

const roomHtml = () => `
  <div class="card center" id="room">
    <h2>Room ${esc(room.game)} siap</h2>
    <div class="code"><span class="codetiles" role="img" aria-label="${esc(room.code)}">${[...room.code].map((c) => `<i ${/\d/.test(c) ? 'class="num"' : ''} aria-hidden="true">${esc(c)}</i>`).join('')}</span></div>
    <p>${room.items ? `${room.items} konten, maksimal` : 'Maksimal'} ${room.max_players} pemain.</p>
    ${!room.items ? '<p class="muted">Game ini ga butuh soal, jadi kuota lu ga kepotong.</p>' : room.by_ai ? '' : '<p class="muted">AI lagi penuh, jadi kontennya dari generator cadangan yang lebih sederhana. Kuota lu ga kepotong, boleh coba bikin lagi nanti.</p>'}
    <a class="btn primary xl" href="${esc(room.host_url)}" target="_blank" rel="noopener">Buka layar host</a>
    <div class="row"><button class="btn" data-act="copy">Salin link peserta</button></div>
  </div>`;

// Chat Game Master: AI cuma ngusulin. Room atau game custom baru dibuat setelah tombol di usulannya diklik.
const CONTOH = ['Gathering kantor 12 orang, 20 menit, topik keamanan data', 'Kuis buat kelas 15 orang soal sejarah kemerdekaan', 'Gua punya ide game sendiri'];
const chatHtml = () => `
  <form class="card" data-form="chat" id="chat">
    <h2>Ngobrol sama Game Master</h2>
    <p class="muted">Ceritain acaranya, nanti dipilihin game yang cocok. Atau isi sendiri form di bawah.</p>
    ${chat.length ? `<div class="msgs" role="log">${chat.map((m, i) => `<div class="msg ${m.role}">${esc(m.content)}</div>${m.proposal ? proposalHtml(m.proposal, i) : ''}`).join('')}${thinking ? '<div class="msg assistant muted">Lagi mikir...</div>' : ''}</div>`
    : `<div class="row">${CONTOH.map((c) => `<button type="button" class="btn sm" data-act="contoh" data-arg="${esc(c)}">${esc(c)}</button>`).join('')}</div>`}
    <label for="f-chat">Pesan</label><textarea id="f-chat" name="message" maxlength="1000" rows="2" required placeholder="mis. arisan keluarga 10 orang, 30 menit, topik masakan daerah">${esc(draft)}</textarea>
    <label for="f-chatfile">Lampirin materi (opsional)</label><input id="f-chatfile" type="file" accept=".pdf,.docx,.txt,.md">
    ${file ? `<p class="muted">Dipakai: ${esc(file.name)}</p>` : ''}
    <button class="btn primary xl" ${thinking ? 'disabled' : ''}>Kirim</button>
  </form>`;

function proposalHtml(p, i) {
  if (p.kind === 'custom') {
    return `<div class="proposal"><b>Game baru</b><p>${esc(p.idea)}</p>${me.plan.custom_games
      ? `<button type="button" class="btn gold" data-act="chatCustom" data-arg="${i}">Rancang game ini</button>`
      : '<p class="muted">Game custom ada di paket premium. <a href="#harga">Lihat harga</a></p>'}</div>`;
  }
  const over = p.players > me.plan.players;
  return `<div class="proposal"><b>${esc(p.name)}</b><p>${p.players} pemain, ${p.duration_min} menit, ${esc(p.event_type)}${p.topic ? `, topik ${esc(p.topic)}` : ''}${file ? `, materi ${esc(file.name)}` : ''}</p>
    ${over ? `<p class="muted">Paket lu maksimal ${me.plan.players} pemain. <a href="#harga">Lihat harga</a></p>` : `<button type="button" class="btn gold" data-act="chatRoom" data-arg="${i}">Bikin room ini</button>`}</div>`;
}

const customHtml = () => (me.plan.custom_games ? `
  <form class="card" data-form="custom">
    <h2>Game custom</h2>
    <label for="f-idea">Ceritain ide game lu</label><input id="f-idea" name="idea" maxlength="500" required placeholder="mis. tebak istilah kantor, kubu lawan boleh nyuri poin">
    <button class="btn xl">Rancang game</button>
    ${me.custom_games.map((g) => `<div class="row"><span style="flex:1">${esc(g.name)}</span><button type="button" class="btn sm del" data-act="editGame" data-arg="${esc(g.id)}">Ubah</button><button type="button" class="btn sm del" data-act="delGame" data-arg="${esc(g.id)}">Hapus</button></div>`).join('')}
  </form>${editorHtml()}` : `
  <div class="card">
    <h2>Game custom</h2>
    <p>Tulis ide game lu, AI rancang aturannya, terus lu bisa ubah sebelum dimainin.</p>
    <p class="muted">Ada di paket premium. <a href="#harga">Lihat harga</a></p>
  </div>`);

function editorHtml() {
  const g = me.custom_games.find((x) => x.id === editId);
  if (!g) return '';
  const num = (name, label, min, max) => `<div><label for="g-${name}">${label}</label><input id="g-${name}" name="${name}" type="number" min="${min}" max="${max}" required value="${g[name]}"></div>`;
  return `<form class="card" id="editor" data-form="spec">
    <h2>Ubah ${esc(g.name)}</h2>
    <label for="g-name">Nama game</label><input id="g-name" name="name" maxlength="40" required value="${esc(g.name)}">
    <label for="g-desc">Deskripsi</label><input id="g-desc" name="desc" maxlength="200" value="${esc(g.desc)}">
    <label for="g-base">Cara main dasarnya</label><select id="g-base" name="base_game">${options.base_games.map((b) => `<option value="${esc(b.id)}" ${b.id === g.base_game ? 'selected' : ''}>${esc(b.name)}</option>`).join('')}</select>
    <label for="g-host">Tugas host</label><input id="g-host" name="host" maxlength="300" required value="${esc(g.roles.host)}">
    <label for="g-peserta">Tugas peserta</label><input id="g-peserta" name="peserta" maxlength="300" required value="${esc(g.roles.peserta)}">
    <label for="g-rules">Aturan main (4 sampai 7, satu per baris)</label><textarea id="g-rules" name="rules" rows="7" required>${esc(g.rules.join('\n'))}</textarea>
    <div class="fields">${num('max_players', 'Maks pemain', 2, 60)}${num('rounds', 'Jumlah ronde', 3, 15)}${num('seconds_per_round', 'Detik per ronde', 10, 120)}</div>
    <button class="btn primary xl">Simpan</button>
    <button type="button" class="btn sm" data-act="closeEditor">Tutup</button>
  </form>`;
}

const ordersHtml = () => `
  ${me.orders.length ? `<div class="card"><h2>Pembelian</h2><table class="orders">${me.orders.map((o) => `<tr><td>${esc(o.name)}<br><small>${tanggal(o.created_at)}</small></td><td>${rupiah(o.amount)}</td><td>${STATUS[o.status]}${o.note ? `<br><small>${esc(o.note)}</small>` : ''}${o.qris && (o.status === 'pending' || (o.status === 'failed' && o.note)) ? `<br><button class="btn sm" data-act="pay" data-arg="${esc(o.id)}">${o.status === 'pending' ? 'Bayar' : 'Kirim bukti lagi'}</button>` : ''}${o.pay_url ? `<br><a href="${esc(o.pay_url)}">Bayar</a> <button class="btn sm" data-act="sync" data-arg="${esc(o.id)}">Cek status</button>` : ''}</td></tr>`).join('')}</table></div>` : ''}
  <p class="center"><button class="btn sm" data-act="deleteMe">Hapus akun</button></p>`;

// Bayar QRIS manual: nominalnya unik per pesanan, itu yang dipakai admin buat nyocokin uang masuk.
function payHtml() {
  const o = me.orders.find((x) => x.id === payId);
  if (!o) return '';
  return `<form class="card center" id="pay" data-form="proof">
    <h2>Bayar ${esc(o.name)}</h2>
    <img class="qris" src="${API_URL}/api/qris?v=${plans.qris_version}" alt="QRIS buat pembayaran">
    <p>Scan pakai GoPay, DANA, BSI, atau aplikasi lain yang ada QRIS-nya.</p>
    <p class="muted">Bayar dari HP ini juga? <a href="${API_URL}/api/qris?v=${plans.qris_version}" target="_blank" rel="noopener">Buka gambarnya</a>, simpan, terus pilih dari galeri di aplikasi bayar lu.</p>
    <p class="muted">Transfer persis segini, sampai angka terakhir:</p>
    <div class="price">${rupiah(o.amount)}</div>
    <div class="row"><button type="button" class="btn sm" data-act="copyAmount" data-arg="${o.amount}">Salin nominal</button></div>
    <label for="f-proof">Screenshot bukti bayar</label><input id="f-proof" name="proof" type="file" accept="image/*" required>
    <button class="btn gold xl">Kirim bukti bayar</button>
    <p class="muted">Pembayaran dicek manual, jadi paketnya ga langsung aktif. Bayar jangan mepet jam acara ya. Ada masalah? <a href="https://wa.me/${SUPPORT_WA}?text=${encodeURIComponent('Halo, mau tanya soal pesanan ' + o.id)}" target="_blank" rel="noopener">Chat WhatsApp</a>.</p>
    <button type="button" class="btn sm" data-act="closePay">Nanti aja</button>
  </form>`;
}

// ---------------- halaman admin ----------------
function adminHtml() {
  const wait = admin.orders.filter((o) => o.status === 'review');
  const rest = admin.orders.filter((o) => o.status !== 'review');
  const btn = (act, id, text, cls = '') => `<button type="button" class="btn sm ${cls}" data-act="${act}" data-arg="${esc(id)}">${text}</button>`;
  const product = (o) => plans.products.find((p) => p.id === o.product)?.name || o.product;
  return `<h1>Admin</h1>
  <p><a href="#pantau" data-act="toMonitor">Langsung ke Pantau model</a></p>
  <div class="card"><h2>Perlu dicek (${wait.length})</h2>
    <p class="muted">Cocokin nominalnya sama uang masuk di aplikasi merchant lu. Jangan cuma percaya screenshot.</p>
    ${wait.map((o) => `<div class="check">
      <div><div class="price">${rupiah(o.amount)}</div><p>${esc(product(o))}<br>${esc(o.name)} <small>${esc(o.email)}</small><br><small>Bukti dikirim ${tanggal(o.proof_at)}</small></p>
        <div class="row">${btn('approve', o.id, 'Aktifkan', 'gold')}${btn('reject', o.id, 'Tolak')}</div></div>
      ${admin.proofs[o.id] ? `<a href="${admin.proofs[o.id]}" target="_blank"><img src="${admin.proofs[o.id]}" alt="Bukti bayar ${esc(o.name)}"></a>` : '<p class="muted">Bukti gagal dimuat.</p>'}
    </div>`).join('') || '<p>Ga ada yang nunggu.</p>'}
    <div class="row"><button type="button" class="btn" data-act="reloadAdmin">Muat ulang</button></div>
  </div>
  <form class="card" data-form="qris"><h2>QRIS toko</h2>
    ${plans.qris_version ? `<img class="qris" src="${API_URL}/api/qris?v=${plans.qris_version}" alt="QRIS yang kepasang">` : '<p>Belum dipasang, jadi pembayaran QRIS masih tutup.</p>'}
    <label for="f-qris">${plans.qris_version ? 'Ganti gambar QRIS' : 'Gambar QRIS'}</label><input id="f-qris" name="qris" type="file" accept="image/*" required>
    <button class="btn primary xl">Simpan QRIS</button>
    ${plans.qris_version ? `<div class="row">${btn('removeQris', '', 'Copot QRIS dan tutup pembayaran')}</div>` : ''}
  </form>
  ${rest.length ? `<div class="card"><h2>Pesanan lain</h2><table class="orders">${rest.map((o) => `<tr><td>${esc(o.name || 'Akun dihapus')}<br><small>${esc(o.email)}</small><br><small>${esc(product(o))}, ${tanggal(o.created_at)}</small></td><td>${rupiah(o.amount)}</td><td>${STATUS[o.status]}<br>${o.status === 'paid' ? btn('refund', o.id, 'Refund') : o.status === 'refunded' ? '' : btn('approve', o.id, 'Aktifkan')}</td></tr>`).join('')}</table></div>` : ''}
  ${monitorHtml(admin.monitor)}`;
}

async function loadAdmin() {
  Object.values(admin?.proofs || {}).forEach((u) => URL.revokeObjectURL(u));
  const [{ orders }, monitor] = await Promise.all([api('/admin/orders'), loadMonitor(api)]);
  const proofs = {};
  await Promise.all(orders.filter((o) => o.status === 'review').map(async (o) => {
    try { proofs[o.id] = URL.createObjectURL(await api(`/admin/orders/${o.id}/proof`, { blob: true })); } catch (e) { console.error(e); }
  }));
  admin = { orders, proofs, monitor };
}
const syncView = async () => { if (me?.admin && location.hash === '#admin') await loadAdmin(); else admin = null; };

function pricingHtml() {
  const free = plans.free;
  const buy = (p) => (!plans.payments ? '<p class="muted">Pembayaran segera dibuka.</p>'
    : me?.consented ? `<button class="btn gold xl" data-act="buy" data-arg="${p.id}">Beli</button>` : '<p class="muted">Masuk dulu buat beli.</p>');
  const desc = { ticket: 'Buat sekali acara. Beli sekarang, aktifin pas hari H.', monthly: 'Buat yang sering bikin acara. Ga diperpanjang otomatis.' };
  const row = (name, about, price, items, action = '') => `<div class="plan">
      <div><h3>${esc(name)}</h3><p class="muted">${about}</p></div>
      <ul>${items.map((x) => `<li>${x}</li>`).join('')}</ul>
      <div class="pbuy"><div class="price">${rupiah(price)}</div>${action}</div>
    </div>`;
  return `<h2>Harga</h2>
  <p class="muted">Semua paket dapet 15 game dan bisa upload materi. Yang beda kuotanya.</p>
  ${plans.payments && plans.test_mode ? '<p class="notice">Mode uji: pembayaran belum pakai uang beneran.</p>' : ''}
  <div class="plans">
    ${row('Gratis', 'Buat nyoba atau acara kecil.', 0, [`${free.rooms} room AI per bulan`, `Sampai ${free.players} pemain`, `${free.chats} pesan chat Game Master per hari`])}
    ${plans.products.map((p) => row(p.name, desc[p.id], p.price, [`${p.limits.rooms} room AI`, `Sampai ${p.limits.players} pemain (tergantung game)`, `${p.limits.chats} pesan chat Game Master per hari`, 'Bikin game custom'], buy(p))).join('')}
  </div>`;
}

// ---------------- aksi ----------------
const formData = (f) => Object.fromEntries(new FormData(f));

function keepForm() {
  draft = $('f-chat')?.value ?? draft;
  const f = document.querySelector('[data-form=room]');
  if (!f) return;
  const { file: up, ...rest } = formData(f);
  Object.assign(form, rest);
  if (up && up.size) file = up;
}

async function refresh() {
  me = await api('/me');
  form.players = Math.min(form.players, me.plan.players);
  if (!games.length) await recommend();
}
async function recommend() {
  games = (await api('/recommend', { method: 'POST', json: { players: +form.players || 2, duration_min: +form.duration_min || 20, event_type: form.event_type } })).games;
  if (!me.custom_games.some((g) => g.id === form.game_id)) form.game_id = games[0]?.id || '';
}

// Kecilin gambar di HP dulu biar upload cepat. Hasilnya selalu JPG, format apa pun yang dipilih.
async function shrink(img) {
  let bmp;
  try { bmp = await createImageBitmap(img); } catch { throw new Error('Gambarnya ga bisa dibaca. Coba screenshot atau foto lain.'); }
  const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
  const c = Object.assign(document.createElement('canvas'), { width: Math.round(bmp.width * k), height: Math.round(bmp.height * k) });
  const g = c.getContext('2d');
  g.fillStyle = '#fff';
  g.fillRect(0, 0, c.width, c.height);
  g.drawImage(bmp, 0, 0, c.width, c.height);
  const body = new FormData();
  body.append('file', await new Promise((ok) => c.toBlob(ok, 'image/jpeg', 0.85)), 'gambar.jpg');
  return body;
}

const forms = {
  async proof(d) {
    await api(`/orders/${payId}/proof`, { method: 'POST', body: await shrink(d.proof) });
    payId = '';
    await refresh();
    notice('Bukti kekirim. Paket lu aktif setelah pembayarannya dicek. Statusnya ada di bagian Pembelian.');
  },
  async qris(d) {
    await api('/admin/qris', { method: 'POST', body: await shrink(d.qris) });
    plans = await api('/plans');
    notice('QRIS kepasang. Coba scan sekali pakai HP buat mastiin kebaca.');
  },
  async consent() { await api('/me/consent', { method: 'POST' }); await refresh(); },
  async room() {
    const body = new FormData();
    Object.entries(form).forEach(([k, v]) => body.append(k, v));
    if (file) body.append('file', file);
    room = await api('/rooms', { method: 'POST', body });
    await refresh();
  },
  async custom(d) {
    const g = await api('/custom-games', { method: 'POST', json: d });
    form.game_id = editId = g.id;
    await refresh();
    notice(`Game "${g.name}" siap dan udah kepilih di form. Aturannya bisa lu ubah di bawah.`);
    toView('editor');
  },
  async spec({ host, peserta, rules, ...d }) {
    await api('/custom-games/' + editId, { method: 'POST', json: { ...d, roles: { host, peserta }, rules: rules.split('\n').filter((r) => r.trim()) } });
    form.game_id = editId;
    editId = '';
    await refresh();
    notice('Game disimpan dan udah kepilih di form.');
  },
  async chat({ message }) {
    chat.push({ role: 'user', content: message });
    draft = ''; thinking = true;
    render();
    toView('f-chat', 'nearest');
    try {
      const messages = chat.slice(-10).map((m) => ({ role: m.role, content: m.content + (m.proposal?.name ? ` [usulan: ${m.proposal.name}]` : '') }));
      const r = await api('/chat', { method: 'POST', json: { messages, players: +form.players || 12, duration_min: +form.duration_min || 20, event_type: form.event_type, topic: form.topic, material: (file?.name || '').slice(0, 120) } });
      chat.push({ role: 'assistant', content: r.reply, proposal: r.proposal });
      if (r.left <= 3) notice(r.left ? `Sisa ${r.left} pesan chat hari ini.` : 'Jatah chat hari ini habis. Lu masih bisa bikin room lewat form.');
    } catch (e) { chat.pop(); draft = message; throw e; } finally { thinking = false; render(); toView('f-chat', 'nearest'); }
  },
};

const toView = (id, block = 'start') => setTimeout(() => $(id)?.scrollIntoView({ behavior: 'smooth', block }), 0);

const acts = {
  contoh(text) { draft = text; setTimeout(() => $('f-chat')?.focus(), 0); },
  async chatRoom(i) {
    const { game_id, players, duration_min, event_type, topic } = chat[i].proposal;
    Object.assign(form, { game_id, players, duration_min, event_type, topic });
    await forms.room();
    toView('room');
  },
  chatCustom: (i) => forms.custom({ idea: chat[i].proposal.idea }),
  editGame(id) { editId = id; toView('editor'); },
  closeEditor() { editId = ''; },
  async login(p) {
    try { await A.signInWithPopup(auth, PROVIDERS[p][1](A)); } catch (e) {
      if (['auth/popup-closed-by-user', 'auth/cancelled-popup-request'].includes(e.code)) return;
      if (e.code === 'auth/popup-blocked') throw new Error('Popup login diblokir browser. Izinin popup buat situs ini terus coba lagi.');
      if (e.code === 'auth/account-exists-with-different-credential') throw new Error('Email ini udah terdaftar pakai cara masuk yang lain. Pakai cara yang sebelumnya ya.');
      throw new Error('Gagal masuk. Coba lagi ya.');
    }
  },
  logout: () => A.signOut(auth),
  async activate(id) {
    if (!confirm('Aktifin tiket sekarang? Masa aktif 24 jam langsung jalan.')) return;
    await api(`/tickets/${id}/activate`, { method: 'POST' });
    await refresh();
  },
  async buy(product) {
    const { order_id, pay_url } = await api('/checkout', { method: 'POST', json: { product } });
    if (pay_url) { location.href = pay_url; return; }
    await refresh();
    acts.pay(order_id);
  },
  pay(id) { payId = id; setTimeout(() => $('pay')?.scrollIntoView({ behavior: 'smooth' }), 0); },
  closePay() { payId = ''; },
  async copyAmount(n) { await navigator.clipboard.writeText(n); notice('Nominal disalin.'); },
  reloadAdmin: loadAdmin,
  toMonitor: () => toView('pantau'),
  async approve(id) {
    const o = admin.orders.find((x) => x.id === id);
    if (!confirm(`Uang ${rupiah(o.amount)} dari ${o.name} udah masuk di aplikasi merchant lu?`)) return;
    await api(`/admin/orders/${id}/approve`, { method: 'POST' });
    await loadAdmin();
  },
  async reject(id) {
    const note = prompt('Alasannya apa? Ini dibaca pembeli.', 'Uangnya belum masuk. Cek lagi lalu kirim ulang buktinya.');
    if (note === null) return;
    await api(`/admin/orders/${id}/reject`, { method: 'POST', json: { note: note.slice(0, 200) || 'Pembayaran ga ketemu.' } });
    await loadAdmin();
  },
  async refund(id) {
    if (!confirm('Paketnya langsung dicabut. Uangnya tetap harus lu transfer balik sendiri. Lanjut?')) return;
    await api(`/admin/orders/${id}/refund`, { method: 'POST' });
    await loadAdmin();
  },
  async removeQris() {
    if (!confirm('Copot QRIS? Pembeli ga bisa bayar pakai QRIS sampai lu pasang lagi.')) return;
    await api('/admin/qris', { method: 'DELETE' });
    plans = await api('/plans');
  },
  sync: checkOrder,
  async copy() { await navigator.clipboard.writeText(room.player_url); notice('Link peserta disalin.'); },
  async delGame(id) { await api('/custom-games/' + id, { method: 'DELETE' }); await refresh(); },
  async deleteMe() {
    if (!confirm('Hapus akun? Nama, email, dan game custom lu dihapus. Paket yang masih aktif ga bisa dikembalikan.')) return;
    await api('/me', { method: 'DELETE' });
    await A.signOut(auth);
  },
};

async function checkOrder(id) {
  const { status } = await api(`/orders/${encodeURIComponent(id)}/sync`, { method: 'POST' });
  await refresh();
  notice({ paid: 'Pembayaran masuk, makasih! Paket lu udah siap.', pending: 'Pembayaran belum masuk. Kalau baru bayar, tunggu sebentar terus klik Cek status.' }[status] || 'Pembayaran ini dibatalkan atau kedaluwarsa.', status === 'failed');
}

// Satu pintu buat semua aksi: kunci tombol, tampilkan error, render ulang.
let busy = false;
async function run(fn, btn) {
  if (busy) return;
  busy = true;
  notice('');
  const label = btn?.textContent;
  if (btn) { btn.disabled = true; btn.textContent = 'Sebentar...'; }
  try { keepForm(); await fn(); render(); } catch (e) {
    console.error(e);
    notice(e.message, true);
    if (btn) { btn.disabled = false; btn.textContent = label; }
  } finally { busy = false; }
}

document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-act]');
  if (b?.tagName === 'A') e.preventDefault();
  if (b) run(() => acts[b.dataset.act](b.dataset.arg), b);
});
document.addEventListener('submit', (e) => {
  e.preventDefault();
  const f = e.target;
  run(async () => {
    await forms[f.dataset.form](formData(f));
    if (f.dataset.form === 'room') setTimeout(() => $('room')?.scrollIntoView({ behavior: 'smooth' }), 0);
  }, f.querySelector('button:not([type=button])'));
});
// Jumlah pemain, durasi, dan jenis acara nentuin urutan rekomendasi game.
// Cuma daftar game yang diganti, bukan seluruh form, biar klik "Bikin room" yang memicu change ini ga hilang.
document.addEventListener('change', async (e) => {
  if (e.target.id === 'f-chatfile' && e.target.files[0]) { file = e.target.files[0]; if (!busy) { keepForm(); render(); } return; }
  if (busy || !['players', 'duration_min', 'event_type'].includes(e.target.name) || !e.target.checkValidity()) return;
  keepForm();
  try { await recommend(); } catch (err) { console.error(err); return; }
  const list = document.querySelector('.choices');
  if (list && !busy) list.innerHTML = choicesHtml();
});

window.addEventListener('hashchange', () => { if (me && location.hash !== '#harga') run(syncView); });

// ---------------- mulai ----------------
async function boot() {
  if (!API_URL) { $('main').innerHTML = '<div class="card center"><h2>Studio belum dibuka</h2><p>Balik lagi sebentar ya.</p></div>'; return; }
  const slow = setTimeout(() => { $('loading').textContent = 'Server lagi bangun, bisa sampai 1 menit...'; }, 4000);
  try {
    // App Firebase terpisah dari arena ('studio'), biar logout di sini ga mutusin room yang lagi main di tab lain.
    const [appMod, authMod, p, o] = await Promise.all([import(FB + 'firebase-app.js'), import(FB + 'firebase-auth.js'), api('/plans'), api('/options')]);
    A = authMod; plans = p; options = o;
    auth = A.getAuth(appMod.initializeApp(FIREBASE_CONFIG, 'studio'));
  } catch (e) {
    console.error(e);
    $('main').innerHTML = '<div class="card center"><h2>Studio lagi ga bisa dibuka</h2><p>Coba muat ulang halaman ini sebentar lagi.</p></div>';
    return;
  } finally { clearTimeout(slow); }
  A.onAuthStateChanged(auth, async (user) => {
    me = null; games = []; room = null; file = null; payId = ''; admin = null; chat = []; draft = ''; editId = '';
    try {
      if (user) {
        await refresh();
        await syncView();
        const order = new URLSearchParams(location.search).get('order');   // balik dari halaman bayar Midtrans
        if (order) { history.replaceState(null, '', './'); await checkOrder(order); }
      }
    } catch (e) { console.error(e); notice(e.message, true); }
    render();
  });
}
boot();
