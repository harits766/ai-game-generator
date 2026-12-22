// Studio host: login, pilih game, bikin room AI, beli paket. Semua aturan paket & harga ada di server (api/);
// halaman ini cuma nampilin dan ngirim permintaan.
import { FIREBASE_CONFIG, API_URL, LOGIN_PROVIDERS } from '../js/config.js';

const FB = 'https://www.gstatic.com/firebasejs/10.12.2/';
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const rupiah = (n) => 'Rp' + n.toLocaleString('id-ID');
const tanggal = (ts) => new Date(ts * 1000).toLocaleString('id-ID', { dateStyle: 'medium', timeStyle: 'short' });
const STATUS = { pending: 'Belum dibayar', paid: 'Lunas', failed: 'Batal', refunded: 'Dikembalikan' };
const PROVIDERS = {
  google: ['Google', (a) => new a.GoogleAuthProvider()],
  microsoft: ['Microsoft', (a) => new a.OAuthProvider('microsoft.com')],
  facebook: ['Facebook', (a) => new a.FacebookAuthProvider()],
  github: ['GitHub', (a) => new a.GithubAuthProvider()],
};

let A, auth;                 // modul Firebase Auth + instance-nya
let plans, options, me = null, games = [], room = null;
const form = { players: 12, duration_min: 20, event_type: 'kantor', topic: '', text: '', game_id: '' };
let file = null;

function notice(text, bad = false) {
  const el = $('notice');
  el.hidden = !text;
  el.textContent = text || '';
  el.className = 'notice' + (bad ? ' bad' : '');
  if (text) el.scrollIntoView({ block: 'nearest' });
}

async function api(path, { method = 'GET', json, body } = {}) {
  const headers = {};
  if (auth?.currentUser) headers.Authorization = 'Bearer ' + (await auth.currentUser.getIdToken());
  if (json) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(json); }
  let r;
  try { r = await fetch(API_URL + '/api' + path, { method, headers, body }); } catch { throw new Error('Server ga bisa dihubungi. Cek internet lu terus coba lagi.'); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Ada isian yang belum pas. Cek lagi ya.');
  return data;
}

// ---------------- tampilan ----------------
function render() {
  $('account').innerHTML = me ? `<span>${esc(me.name || me.email)}</span><button class="btn sm" data-act="logout">Keluar</button>` : '';
  $('main').innerHTML = !me ? loginHtml() : !me.consented ? consentHtml() : (room ? roomHtml() : '') + planHtml() + createHtml() + customHtml() + ordersHtml();
  $('harga').innerHTML = pricingHtml();
}

const loginHtml = () => `
  <h1>Bikin game dari materi acara lu sendiri</h1>
  <p>Upload materinya, AI bikin soalnya, peserta main dari HP tanpa install.</p>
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
  + me.custom_games.map((g) => choice(g.id, '🧪 ' + g.name, g.desc)).join('');
const choice = (id, name, sub) => `<label class="choice"><input type="radio" name="game_id" value="${esc(id)}" required ${id === form.game_id ? 'checked' : ''}><span>${esc(name)}<small>${esc(sub)}</small></span></label>`;

const roomHtml = () => `
  <div class="card center" id="room">
    <h2>Room ${esc(room.game)} siap</h2>
    <div class="code">${esc(room.code)}</div>
    <p>${room.items} konten, maksimal ${room.max_players} pemain.</p>
    ${room.by_ai ? '' : '<p class="muted">AI lagi penuh, jadi kontennya dari generator cadangan yang lebih sederhana. Kuota lu ga kepotong, boleh coba bikin lagi nanti.</p>'}
    <a class="btn primary xl" href="${esc(room.host_url)}" target="_blank" rel="noopener">Buka layar host</a>
    <div class="row"><button class="btn" data-act="copy">Salin link peserta</button></div>
  </div>`;

const customHtml = () => (me.plan.custom_games ? `
  <form class="card" data-form="custom">
    <h2>Game custom</h2>
    <label for="f-idea">Ceritain ide game lu</label><input id="f-idea" name="idea" maxlength="500" required placeholder="mis. tebak istilah kantor, kubu lawan boleh nyuri poin">
    <button class="btn xl">Rancang game</button>
    ${me.custom_games.map((g) => `<div class="row"><span style="flex:1">🧪 ${esc(g.name)}</span><button type="button" class="btn sm del" data-act="delGame" data-arg="${esc(g.id)}">Hapus</button></div>`).join('')}
  </form>` : '');

const ordersHtml = () => `
  ${me.orders.length ? `<div class="card"><h2>Pembelian</h2><table class="orders">${me.orders.map((o) => `<tr><td>${esc(o.name)}<br><small>${tanggal(o.created_at)}</small></td><td>${rupiah(o.amount)}</td><td>${STATUS[o.status]}${o.pay_url ? `<br><a href="${esc(o.pay_url)}">Bayar</a> • <button class="btn sm" data-act="sync" data-arg="${esc(o.id)}">Cek status</button>` : ''}</td></tr>`).join('')}</table></div>` : ''}
  <p class="center"><button class="btn sm" data-act="deleteMe">Hapus akun</button></p>`;

function pricingHtml() {
  const free = plans.free;
  const buy = (p) => (!plans.payments ? '<p class="muted">Pembayaran segera dibuka.</p>'
    : me?.consented ? `<button class="btn gold xl" data-act="buy" data-arg="${p.id}">Beli</button>` : '<p class="muted">Masuk dulu buat beli.</p>');
  const desc = { ticket: 'Buat sekali acara. Beli sekarang, aktifin pas hari H.', monthly: 'Buat yang sering bikin acara. Ga diperpanjang otomatis.' };
  return `<h2>Harga</h2>
  ${plans.payments && plans.test_mode ? '<p class="notice">Mode uji: pembayaran belum pakai uang beneran.</p>' : ''}
  <div class="plans">
    <div class="card plan"><h3>Gratis</h3><div class="price">Rp0</div><ul><li>${free.rooms} room AI per bulan</li><li>Sampai ${free.players} pemain</li><li>Semua 5 game</li><li>Upload materi</li></ul></div>
    ${plans.products.map((p) => `<div class="card plan"><h3>${esc(p.name)}</h3><div class="price">${rupiah(p.price)}</div><ul><li>${p.limits.rooms} room AI</li><li>Sampai ${p.limits.players} pemain (tergantung game)</li><li>Semua 5 game</li><li>Upload materi</li><li>Bikin game custom</li></ul><p class="muted">${desc[p.id]}</p>${buy(p)}</div>`).join('')}
  </div>`;
}

// ---------------- aksi ----------------
const formData = (f) => Object.fromEntries(new FormData(f));

function keepForm() {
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

const forms = {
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
    form.game_id = g.id;
    await refresh();
    notice(`Game "${g.name}" siap dan udah kepilih di form.`);
  },
};

const acts = {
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
  async buy(product) { location.href = (await api('/checkout', { method: 'POST', json: { product } })).pay_url; },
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
  if (busy || !['players', 'duration_min', 'event_type'].includes(e.target.name) || !e.target.checkValidity()) return;
  keepForm();
  try { await recommend(); } catch (err) { console.error(err); return; }
  const list = document.querySelector('.choices');
  if (list && !busy) list.innerHTML = choicesHtml();
});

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
    me = null; games = []; room = null; file = null;
    try {
      if (user) {
        await refresh();
        const order = new URLSearchParams(location.search).get('order');   // balik dari halaman bayar Midtrans
        if (order) { history.replaceState(null, '', './'); await checkOrder(order); }
      }
    } catch (e) { console.error(e); notice(e.message, true); }
    render();
  });
}
boot();
