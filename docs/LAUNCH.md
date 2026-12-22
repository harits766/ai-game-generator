# Buka Sigmagenk Arena versi berbayar

Selama `API_URL` di `web/js/config.js` kosong, web tetap jalan seperti biasa (studio Streamlit, tanpa batas pemain).
Studio berbayar baru kebuka setelah langkah 4.

| Bagian | Tempat | Biaya awal |
|---|---|---|
| Studio host + arena | Netlify (`web/`) | Rp0 |
| API | Render, dari `Dockerfile` + `render.yaml` | Rp0 (tidur setelah 15 menit sepi, bangun ±1 menit) |
| Database akun & pembayaran | Neon Postgres | Rp0 |
| Login + room realtime | Firebase Spark | Rp0 (maks 100 HP/laptop nyambung barengan, total semua room) |
| Pembayaran | Midtrans Snap | Potongan per transaksi |

## 1. Login Google
Firebase Console, project `ai-game-arena-capstone`, menu Authentication:
- **Sign-in method**: Enable **Google**. Anonymous tetap nyala (dipakai pemain).
- **Settings > Authorized domains**: tambah domain Netlify.

Nambah provider lain: Enable di sini, lalu tambahin namanya ke `LOGIN_PROVIDERS` di `web/js/config.js`.

## 2. Database
Neon: bikin project region Singapore, salin connection string-nya. Tabel dibuat otomatis waktu API pertama nyala.

## 3. API
Render > New > Blueprint > pilih repo ini. Isi:
- `DATABASE_URL`: dari langkah 2
- `GEMINI_API_KEY`: dari Google AI Studio
- `MIDTRANS_SERVER_KEY`: Server Key **Sandbox** dulu. Boleh dikosongin; tombol beli jadi "segera dibuka".

Cek `https://<nama>.onrender.com/api/health` balikin `{"ok":true}`.

## 4. Nyalain studio
Isi `API_URL` dan `SUPPORT_CONTACT` di `web/js/config.js`, push. Kalau domain web ganti, ubah juga `WEB_URL` di Render.

## 5. Midtrans
Dashboard > Settings > Payment > Notification URL: `https://<nama>.onrender.com/api/webhooks/midtrans`

Tes di Sandbox: beli tiket, bayar pakai simulator Midtrans, pastiin tiketnya muncul di studio. Setelah akun produksi
disetujui, ganti `MIDTRANS_SERVER_KEY` ke key Production dan `MIDTRANS_PRODUCTION` ke `1`, terus set Notification URL
yang sama di dashboard Production.

Sebelum terima uang beneran:
- Tutup studio Streamlit (`app.py`) buat umum. Di sana semua fitur masih gratis tanpa login.
- Baca lagi `web/syarat.html`, itu janji lu ke pembeli (terutama bagian refund).

## Aturan main
- Harga dan kuota cuma diatur di `api/plans.py`.
- Premium dikasih setelah API ngecek status langsung ke Midtrans. Satu order cuma bisa ngasih premium sekali.
- Kuota ga kepotong kalau AI gagal dan room pakai konten cadangan.
- `COMMERCIAL_MODE=1` (default di Docker): ranking game cuma pakai pageviews Wikipedia. Data BoardGameGeek ga boleh
  dipakai komersial, jadi model daya tarik ga ikut.
- Batas pemain dicek di browser peserta waktu join. Host yang jago ngoprek masih bisa nembus; kuota room dan game
  custom dicek di server.

## Tes
```bash
pip install -r requirements-dev.txt
python -m pytest -q
uvicorn api.main:app --reload --port 8080     # pakai SQLite lokal kalau DATABASE_URL kosong
```
