# GROUND TRUTH: Library Game AI Game Generator

> Dokumen ini di-generate otomatis oleh `core/ground_truth.py`. Jangan edit manual;
> jalankan `python scripts/update_ground_truth.py` atau tombol **Update Ground Truth** di app.

- Diperbarui: **2026-12-07T09:38:55+00:00**
- Minggu data terakhir: **2026-11-30**
- Model prediksi: **Gradient Boosting (HistGB)**
- Status Top-10: **STABIL** (overlap 8/10 dengan versi sebelumnya, Kendall tau = 0.429)
- Integritas: **LULUS**

## 1. Library aktif (Top-10)

Skor = (1 - w) x [0,65 x tren real + 0,35 x daya tarik BGG] + w x request in-app, w = 0.32 (naik otomatis seiring data request in-app bertambah).

| # | Game | Mekanik | Skor | Wikipedia views/minggu | Momentum | Google Trends ID | Daya tarik BGG | Request in-app 28 hari |
|---|---|---|---|---|---|---|---|---|
| 1 | Caption Meme (`voting_meme`) | open_vote | 87.9 | 13,937 | +0.044 | 86 | 0.39 | 13 |
| 2 | Adu Receh (`adu_receh`) | open_vote | 49.2 | 2,187 | +0.119 | 25 | 0.39 | 1 |
| 3 | Survival Kuis (`survival_kuis`) | quiz | 50.9 | 14,265 | -0.111 | 1 | 0.34 | 4 |
| 4 | Cerita Berantai (`cerita_berantai`) | open_vote | 50.7 | 1,804 | -0.042 | 51 | 0.39 | 0 |
| 5 | Harga Pas (`harga_pas`) | estimate | 47.3 | 5,403 | -0.148 | 39 | 0.41 | 0 |
| 6 | Fakta atau Hoaks (`fakta_hoaks`) | truefalse | 46.6 | 708 | +0.006 | 100 | 0.35 | 0 |
| 7 | Tebak Angka (`tebak_angka`) | estimate | 44.5 | 1,192 | -0.285 | 51 | 0.41 | 3 |
| 8 | Satu Frekuensi (`satu_frekuensi`) | majority | 33.6 | 7,878 | -0.095 | 26 | 0.32 | 1 |
| 9 | Siapa Paling (`siapa_paling`) | majority | 32.4 | 554 | -0.056 | 71 | 0.32 | 0 |
| 10 | Kubu vs Kubu (`tim_vs_tim`) | quiz | 31.8 | 284 | -0.014 | 10 | 0.32 | 0 |

## 2. Slot multiverse (eksperimen)

Aturan: game baru masuk slot ini (skor awal dari model daya tarik BGG). Dipromosikan ke Top-10 jika skornya >= game peringkat 10 dan sudah >= 5 request; dihapus jika setelah 7 hari request < 5.

- (kosong)

## 3. Validasi

**a. Perubahan vs snapshot sebelumnya:** masuk = ['siapa_paling', 'tim_vs_tim'], keluar = ['emoji_tebak', 'tebak_kata_kunci'].

**b. Backtest model:** Top-10 momentum prediksi untuk minggu 2026-11-30 cocok 80% dengan aktual, arah naik/turun benar 87% (terlewat: ['cerita_berantai', 'tim_vs_tim']; salah masuk: ['harga_pas', 'kuis_kilat']).

**c. Cek integritas:**

- [x] Library berisi tepat 10 game
- [x] Tidak ada game ganda
- [x] Semua game Top-10 terdaftar di katalog/custom
- [x] Slot multiverse maksimal 1
- [x] Game custom aktif lolos aturan kunci

## 4. Aturan kunci game custom

- Jumlah aturan main: 4-7
- Peran wajib: host, peserta
- Pemain: 2-30
- Ronde: 3-15, 10-120 detik/ronde
- Total sesi maks 60 menit
- Mekanik harus salah satu: quiz, truefalse, majority, estimate, open_vote

## 5. Performa model tren (MAE_log (test 20 minggu terakhir))

| Model | MAE log | MAPE views | Akurasi arah | Precision@10 momentum |
|---|---|---|---|---|
| Baseline (naive: = minggu ini) | 0.1121 | 0.1145 | 0.0 | 0.83 |
| Baseline (rata-rata 4 minggu) | 0.1245 | 0.1268 | 0.5786 | 0.795 |
| Ridge Regression | 0.1113 | 0.1141 | 0.5333 | 0.84 |
| Huber Regression (robust) | 0.1071 | 0.1082 | 0.581 | 0.84 |
| Random Forest | 0.1072 | 0.1086 | 0.5357 | 0.85 |
| Gradient Boosting (HistGB) | 0.1052 | 0.1053 | 0.5786 | 0.845 |
| MLP (Neural Net) | 0.1185 | 0.1229 | 0.5262 | 0.835 |

## Sumber data

- Wikipedia Pageviews API (Wikimedia), artikel per jenis game: `core/real_sources.py`
- Google Trends Indonesia (pytrends), 1 keyword per game
- BoardGameGeek via TidyTuesday 2022-01-25 (4.911 game party) untuk model daya tarik
- Log request in-app (mulai dari nol, disimpan di branch `data`)
- TikTok/X tidak dipakai: tidak ada API gratis yang stabil

## 6. Riwayat update

| Waktu | Verdict | Overlap | Backtest P@10 | Multiverse |
|---|---|---|---|---|
| 2026-12-07T09:38:55+00:00 | STABIL | 8 | 0.8 | - |
| 2026-11-30T09:40:35+00:00 | STABIL | 9 | 0.8 | - |
| 2026-11-26T12:32:48+00:00 | STABIL | 10 | 0.9 | - |
| 2026-11-26T12:20:58+00:00 | BASELINE | 0 | 0.9 | - |
