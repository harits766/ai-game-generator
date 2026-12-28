# Buka Sigmagenk Arena versi berbayar

Selama `API_URL` di `web/js/config.js` kosong, web tetap jalan seperti biasa (studio Streamlit, tanpa batas pemain).
Studio berbayar baru kebuka setelah langkah 4.

| Bagian | Tempat | Biaya awal |
|---|---|---|
| Studio host + arena | Firebase Hosting (`web/`) | Rp0 |
| API | Railway Free, dari `Dockerfile` | Rp0 tanpa kartu (jatah $5/bulan, tidur setelah 5-10 menit sepi; jatah habis = mati sampai bulan depan) |
| Database akun & pembayaran | Neon Postgres | Rp0 |
| Login + room realtime | Firebase Spark | Rp0 (maks 100 HP/laptop nyambung barengan, total semua room) |
| Pembayaran | Lynk.id (otomatis). Cadangan: QRIS manual, Midtrans Snap | Lynk.id gratis: 5% per transaksi, tarik dana Rp5.000 (min Rp100.000) |

## 1. Login Google
Firebase Console, project `ai-game-arena-capstone`, menu Authentication:
- **Sign-in method**: Enable **Google**. Anonymous tetap nyala (dipakai pemain).
- **Settings > Authorized domains**: `sigmagenk.web.app`.

Nambah provider lain: Enable di sini, lalu tambahin namanya ke `LOGIN_PROVIDERS` di `web/js/config.js`.

## 2. Database
Neon: bikin project region Singapore, salin connection string-nya. Tabel dibuat otomatis waktu API pertama nyala.

## 3. API
Railway: **Add > GitHub Repository** > repo ini, lalu di service-nya:

**Settings**
- Builder: Dockerfile
- Healthcheck Path: `/api/health`
- Watch Paths: `/api/**`, `/core/**`, `/data/ml/**`, `/data_engineering/catalog/**`, `/Dockerfile`, `/requirements-api.txt`
- Networking: Generate Domain

**Variables**
- `DATABASE_URL`: dari langkah 2
- `GEMINI_API_KEY`: dari Google AI Studio
- `MIDTRANS_SERVER_KEY`: Server Key **Sandbox** dulu. Kalau belum ada, tombol beli jadi "segera dibuka".
- `MIDTRANS_PRODUCTION`: `0`
- `LYNK_MERCHANT_KEY`, `LYNK_URL_TICKET`, `LYNK_URL_MONTHLY`: dari langkah 7
- `ADMIN_EMAILS`: akun Google yang boleh buka halaman admin, pisah pakai koma
- `WEB_URL`: `https://sigmagenk.web.app`
- `ALLOWED_ORIGINS` (opsional, bawaannya sama dengan `WEB_URL`): dipisah koma kalau ada lebih dari satu alamat
- `FIREBASE_PROJECT_ID`: `ai-game-arena-capstone`
- `FIREBASE_DB_URL`: sama dengan `databaseURL` di `web/js/config.js`
- `GEMINI_MODEL`: `gemini-3.5-flash-lite`, `GEMINI_FALLBACK_MODEL`: `gemini-3.8-flash`
- `OPENAI_API_KEY`: opsional, cadangan kalau Gemini penuh, dan yang baca komentar pemain. Pasang setelah versi yang ada
  batas biayanya kepasang (`/api/admin/monitor` udah ada).
- `OPENAI_MONTHLY_USD`: batas biaya OpenAI per bulan, default `1`. `OPENAI_DAILY_CALLS`: default `150`.
  Dua-duanya dihitung dari tabel `ai_calls`, jadi ga balik ke nol waktu server restart.
- `PORT`: `8080`

Cek `https://ai-game-generator-production.up.railway.app/api/health` balikin `{"ok":true}`.

## 4. Nyalain studio
Isi `API_URL` dan `SUPPORT_WA` di `web/js/config.js`, push. Kalau domain web ganti: tambah domainnya di Firebase (Authorized domains), `WEB_URL`, dan `ALLOWED_ORIGINS` di Railway.

Web di-deploy `.github/workflows/deploy-web.yml` ke Firebase Hosting tiap `web/` di main berubah. GitHub masuk pakai Workload Identity Federation: cuma branch main repo ini yang boleh, dan izinnya cuma Hosting.

## 5. QRIS manual
Login di studio pakai akun yang ada di `ADMIN_EMAILS`, klik **Admin**, terus upload gambar QRIS merchant. Begitu
kepasang, tombol beli langsung kebuka dan itu **uang beneran**, jadi beresin dulu daftar "Sebelum terima uang beneran".

Tiap pesanan nominalnya beda (harga dikurangi 1-499 rupiah). Cocokin angka itu sama uang masuk di aplikasi merchant,
baru klik **Aktifkan**. Refund: klik **Refund** buat nyabut paketnya, uangnya transfer balik sendiri.

Yang dipakai kalau keisi lebih dari satu: Midtrans Production, Lynk.id, QRIS, lalu Midtrans Sandbox.
Jadi buat tes Sandbox, kosongin dulu yang lain.

## 6. Midtrans
Dashboard > Settings > Payment > Notification URL: `https://ai-game-generator-production.up.railway.app/api/webhooks/midtrans`

Tes di Sandbox: beli tiket, bayar pakai simulator Midtrans, pastiin tiketnya muncul di studio. Setelah akun produksi
disetujui, ganti `MIDTRANS_SERVER_KEY` ke key Production dan `MIDTRANS_PRODUCTION` ke `1`, terus set Notification URL
yang sama di dashboard Production.

Sebelum terima uang beneran:
- Pastiin `SUPPORT_WA` di `web/js/config.js` nomor yang aktif. Pembeli harus bisa ngehubungin lu.
- Pastiin secret `STUDIO_OPEN` ga diisi di Streamlit Cloud. Kalau diisi `1`, studio lama kebuka lagi dan semua fiturnya gratis tanpa login.
- Baca lagi `web/syarat.html`, itu janji lu ke pembeli (terutama bagian refund).

## 7. Lynk.id
1. Bikin dua produk digital di Lynk.id, harganya **sama persis** dengan `api/plans.py`: Tiket Acara (24 jam) Rp39.000 dan
   Premium 30 hari Rp99.000. Isi produknya link balik ke `https://sigmagenk.web.app/studio/`. Jangan pasang batas beli
   sekali per orang.
2. **Settings > Integrations > Webhook**: isi `https://ai-game-generator-production.up.railway.app/api/webhooks/lynk`,
   klik **Save URL**, terus salin **Merchant Key** yang muncul.
3. Railway > Variables: isi `LYNK_MERCHANT_KEY`, `LYNK_URL_TICKET`, dan `LYNK_URL_MONTHLY` (link halaman tiap produk).
   Begitu tiga-tiganya keisi, tombol beli pindah ke Lynk.id. Ngosongin salah satunya balikin ke QRIS manual.
4. Klik **Test URL** di Lynk.id, hasilnya harus 200. Terus beli satu tiket beneran dan pastiin tiketnya muncul di studio.

Lynk.id ga ngirim ulang webhook yang gagal. Kalau ada pembeli yang udah bayar tapi paketnya belum masuk, buka
**Webhook History** di Lynk.id dan klik **Resend**. Uang masuk yang ga cocok sama pesanan muncul di halaman **Admin**.
Ganti harga berarti ganti di dua tempat: `api/plans.py` dan produk Lynk.id.

## Aturan main
- Harga dan kuota cuma diatur di `api/plans.py`.
- Premium dikasih setelah API ngecek status langsung ke Midtrans, setelah webhook Lynk.id yang tanda tangan dan nominalnya cocok, atau setelah admin klik Aktifkan. Satu order cuma bisa ngasih premium sekali.
- Kuota ga kepotong kalau AI gagal dan room pakai konten cadangan.
- `COMMERCIAL_MODE=1` (default di Docker): ranking game cuma pakai pageviews Wikipedia. Data BoardGameGeek ga boleh
  dipakai komersial, jadi model daya tarik ga ikut.
- Urutan menu 15 game (`scripts/menu_trend.py`) juga cuma dari Wikipedia. Diperbarui tiap Senin lewat PR `data-refresh/...`,
  dan merge PR itu bikin web ke-deploy ulang.
- Batas pemain dicek di browser peserta waktu join. Host yang jago ngoprek masih bisa nembus; kuota room dan game
  custom dicek di server.

## Pantau model
Studio > **Admin** > **Pantau model**. Drift data dan model dihitung GitHub Actions tiap Senin (`scripts/monitor.py`),
penilaian pemain dan pemakaian AI dibaca langsung dari database (`api/monitor.py`). Kalau laporannya lebih dari 10 hari,
halamannya ngasih tau, biasanya karena job mingguannya gagal atau PR-nya belum di-merge.

Ga pakai Grafana atau Prometheus: datanya berubah mingguan, sedangkan Prometheus narik tiap beberapa detik. Itu juga bakal
bikin server Railway ga pernah tidur dan jatah gratisnya cepat abis.

- Penilaian baru ngubah sesuatu setelah cukup: 8 penilaian dari 2 room buat instruksi soal, 20 per jendela buat prediksi keluhan.
- Komentar pemain cuma dibaca OpenAI atau aturan kata (`core/complaints.py`), ga pernah dikirim ke Gemini gratis.
- Job mingguan yang dijalanin dari branch selain main ga bikin PR, hasilnya di-commit ke branch itu.

## Tes
```bash
pip install -r requirements-dev.txt
python -m pytest -q
uvicorn api.main:app --reload --port 8080     # pakai SQLite lokal kalau DATABASE_URL kosong
```
