# Sigmagenk Arena

Game bareng untuk satu ruangan, dimainkan dari HP masing-masing. Host cukup menceritakan acaranya, lalu AI memilihkan
game yang cocok dan membuat soalnya dari materi acara. Peserta masuk lewat QR atau kode room, tanpa instal aplikasi dan
tanpa daftar akun.

**[Buka Sigmagenk Arena](https://sigmagenk.web.app)** · [Studio host](https://sigmagenk.web.app/studio/) · [Cara kerjanya, lengkap dengan grafik](https://sigmagenk.web.app/jeroan/)

<table>
  <tr>
    <td width="50%"><img src="docs/img/studio-chat.png" alt="Chat di studio: host minta game untuk 12 orang, agent menampilkan langkahnya lalu 3 rekomendasi game"></td>
    <td width="25%"><img src="docs/img/kuis-hp.png" alt="Kuis Kilat di HP peserta: soal, timer, dan empat pilihan jawaban"></td>
    <td width="25%"><img src="docs/img/penyusup-hp.png" alt="Penyusup di HP peserta: kartu kata rahasia dan urutan bicara"></td>
  </tr>
  <tr>
    <td>Host bercerita, agent merekomendasikan 3 game</td>
    <td>Kuis Kilat di HP peserta</td>
    <td>Penyusup di HP peserta</td>
  </tr>
</table>

## Cara pakai

1. Host login dengan Google di [studio](https://sigmagenk.web.app/studio/), lalu menulis kebutuhannya di chat, misalnya
   "gathering kantor 12 orang, 20 menit, biar tim baru cepat akrab". Materi (PDF, DOCX, TXT, atau MD) boleh dilampirkan.
2. Agent memberi 3 pilihan game beserta alasannya. Host juga bisa memilih sendiri dari menu 15 game.
3. Room jadi. Layar host menampilkan QR, peserta memindainya dari HP, lalu permainan mulai.

Peserta selalu gratis. Host punya paket gratis (3 room AI per bulan, 15 pemain per room). Tiket acara dan paket bulanan
menaikkan batasnya sampai 60 pemain dan membuka game custom. Harga dan kuota diatur di [`api/plans.py`](api/plans.py).

## 15 game

| Game | Pemain | Soal dari materi | Cara main singkat |
|---|---|---|---|
| Kuis Kilat | 2-60 | Ya | Pilihan ganda. Makin cepat benar, makin besar poinnya |
| Satu Frekuensi | 3-60 | Ya | Jawab sama seperti kebanyakan orang |
| Kata Terlarang | 4-40 | Ya | Jelaskan sebuah kata tanpa menyebut kata terlarangnya |
| Penyusup | 4-20 | Ya | Cari orang yang kata rahasianya berbeda |
| Gambar Kilat | 3-40 | Ya | Satu orang menggambar di HP, yang lain adu cepat menebak |
| Bingo | 2-60 | Ya | Cari kata dari petunjuk sampai satu garis penuh |
| Teka-Teki Silang | 2-60 | Ya | Satu TTS diisi bersama, kotaknya direbut antar kubu |
| Kibul | 3-40 | Ya | Karang jawaban palsu, lalu tebak yang asli |
| Gelombang Pikiran | 4-30 | | Tebak posisi rahasia di antara dua kutub dari satu petunjuk |
| Malam Serigala | 5-30 | | Diskusi dan voting mencari serigala yang menyamar |
| Adu Receh | 3-40 | | Dua orang menjawab pertanyaan yang sama, sisanya memilih yang paling lucu |
| Jujur atau Berani | 3-30 | | Roda memilih orangnya, yang lain jadi juri |
| Si Paling... | 3-40 | | Voting rahasia siapa yang "si paling" |
| Siapa Nih? | 3-30 | | Tebak pemilik sebuah fakta rahasia |
| Life Update | 2-20 | | Bercerita bergilir, yang lain menyimak dan bertanya |

Selain itu ada game custom: host menulis idenya, AI menyusun aturannya di atas mesin game yang sudah ada, lalu kode
memeriksa batas aturannya. AI tidak pernah menulis kode yang dijalankan.

![Menu game di layar host, diurutkan dari yang paling dicari](docs/img/menu.png)

## Arsitektur

```mermaid
flowchart TB
    studio["Studio host<br/>web/studio"] -->|chat, materi| api["API FastAPI<br/>Railway"]
    api -->|agent dan soal| llm["Gemini<br/>cadangan: OpenAI"]
    api -->|akun, kuota, penilaian| db[("Neon Postgres")]
    api -->|tulis room| rtdb[("Firebase<br/>Realtime Database")]
    arena["Arena<br/>layar host dan HP peserta"] <-->|jawaban, skor| rtdb
    arena -->|penilaian| api
    job["GitHub Actions<br/>tiap Senin"] -->|urutan menu, laporan drift| web["Firebase Hosting"]
    web -->|halaman web| studio & arena
```

Permainan yang sedang berjalan tidak lewat API. HP dan layar host terhubung langsung ke Firebase, jadi API hanya bekerja
saat membuat room, menerima penilaian, dan mengurus pembayaran. Halaman web memakai JavaScript biasa tanpa proses build.

## Bagian AI

| Bagian | Cara kerja | Kode |
|---|---|---|
| Agent Game Master | Agent LangChain dengan 3 tool pencari data (`cari_game`, `cek_tren`, `cek_penilaian`) dan 2 tool penutup (`rekomendasikan`, `rancang_game`). Maksimal 4 panggilan model per pesan | [`api/chat.py`](api/chat.py), [`core/lc_agent.py`](core/lc_agent.py) |
| Pembuat soal | Materi dipotong, TF-IDF mengambil maksimal 4 potongan yang paling relevan, lalu model mengisi skema Pydantic sesuai jenis game | [`core/documents.py`](core/documents.py), [`core/generator.py`](core/generator.py) |
| Pemeriksa soal | Soal yang formatnya salah dibuang, lalu dihitung berapa jawaban yang memang ada di materi | [`core/generator.py`](core/generator.py) |
| Urutan model | Gemini utama, Gemini cadangan, lalu OpenAI dengan batas biaya bulanan. Kalau semuanya gagal, aplikasi tetap jalan tanpa AI | [`core/llm.py`](core/llm.py) |

Agent hanya mengusulkan. Room baru dibuat setelah host menekan tombolnya, dan langkah yang tampil di chat berasal dari
tool yang benar-benar dijalankan. Pengurutan, kuota, dan pemeriksaan aturan memakai kode biasa.

## Data dan model

Urutan menu berasal dari jumlah kunjungan artikel Wikipedia tentang game sejenis. Setiap Senin,
[GitHub Actions](.github/workflows/refresh-data.yml) menarik data baru, melatih ulang model, memeriksa drift, menjalankan
tes, lalu membuka pull request.

- **Prediksi.** Empat model dibandingkan dengan dua tebakan sederhana lewat backtest walk-forward. Pada latihan 22 Desember
  2026, model terpilih (Huber) punya error 5,3% lebih kecil daripada tebakan "minggu depan sama dengan minggu ini" di 13
  minggu terakhir. Angka terbaru ada di [halaman cara kerja](https://sigmagenk.web.app/jeroan/#model).
- **Drift.** Perubahan data diukur dengan PSI, dan batas alarmnya diambil dari riwayat data sendiri. Kalau model tidak lagi
  lebih baik daripada tebakan sederhana, prediksinya otomatis tidak dipakai di menu.
- **Penilaian pemain.** Nilai dan keluhan setelah main ikut menggeser rekomendasi dan memperbaiki instruksi pembuat soal,
  setelah jumlahnya cukup.

## Menjalankan di komputer sendiri

Butuh Python 3.12 atau lebih baru.

**Arena saja**, tanpa akun atau API key:

```bash
python -m http.server 8000 --directory web
```

Buka `http://localhost:8000/?host=1&mock=1`, buat room, lalu buka `http://localhost:8000/?r=KODE&mock=1&as=1` di tab lain
sebagai peserta. Ganti angka di `as` untuk menambah peserta. Mode ini menyimpan data di browser, jadi semua tab harus di
browser yang sama.

**API dan tes:**

```bash
pip install -r requirements-dev.txt
python -m pytest -q
uvicorn api.main:app --reload --port 8080
```

Tanpa `DATABASE_URL`, API memakai SQLite lokal. Tanpa `GEMINI_API_KEY`, soal dibuat tanpa AI. Studio memanggil alamat
`API_URL` di [`web/js/config.js`](web/js/config.js), jadi ganti ke `http://localhost:8080` untuk mencobanya dengan API lokal.
Daftar variabel dan langkah rilis ada di [docs/LAUNCH.md](docs/LAUNCH.md).

## Isi repo

| Folder | Isi |
|---|---|
| [`web/`](web) | Arena, studio, dan halaman cara kerja. Satu file per game di `web/js/games/` |
| [`api/`](api) | API FastAPI: login, chat, room, kuota, pembayaran, penilaian, admin |
| [`core/`](core) | Agent, pembuat soal, urutan model, rekomendasi, prediksi, drift |
| [`scripts/`](scripts) | Latihan model, urutan menu, laporan drift |
| [`data_engineering/`](data_engineering) | Katalog game, data, dan pipeline pengambilannya |
| [`tests/`](tests) | Tes API, inti, menu, drift, dan aturan Firebase |
| [`DESIGN.md`](DESIGN.md) | Arah desain dan alasannya |

`app.py`, `admin_app.py`, `ui/`, dan `models/` berasal dari versi awal berbasis Streamlit. Model di versi itu juga memakai
data Google Trends dan BoardGameGeek, yang tidak dipakai untuk urutan menu produk ini.

## Keamanan

- Peserta masuk sebagai pengguna anonim dan hanya bisa menulis profil serta jawabannya sendiri. Kata rahasia hanya bisa
  dibaca pemiliknya. Semua ini dijaga oleh [`database.rules.json`](database.rules.json), bukan oleh kode di browser.
- Kuota room, izin game custom, dan harga diperiksa di server. API key tidak pernah dikirim ke browser.
- Komentar pemain tidak dimasukkan ke prompt pembuat soal, jadi isinya tidak bisa menyetir AI.

## Batasan

- Data tren berasal dari Wikipedia bahasa Inggris, jadi belum menggambarkan minat khusus di Indonesia. Tiga game tidak
  punya artikel yang cocok dan masuk "Pilihan kami" tanpa peringkat.
- Paket gratis Firebase membatasi 100 perangkat terhubung bersamaan untuk semua room.
- Materi diproses lewat Gemini paket gratis, yang isinya boleh dipakai Google. Jangan unggah dokumen rahasia.
