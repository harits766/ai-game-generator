# GROUND TRUTH: Library Game AI Game Generator

> Dokumen ini di-generate otomatis oleh `core/ground_truth.py`. Jangan edit manual;
> jalankan `python scripts/update_ground_truth.py` atau tombol **Update Ground Truth** di app.

- Diperbarui: **2026-11-30T09:40:35+00:00**
- Minggu data terakhir: **2026-11-23**
- Model prediksi: **Gradient Boosting (HistGB)**
- Status Top-10: **STABIL** (overlap 9/10 dengan versi sebelumnya, Kendall tau = 0.444)
- Integritas: **LULUS**

## 1. Library aktif (Top-10)

Skor = (1 - w) x [0,65 x tren real + 0,35 x daya tarik BGG] + w x request in-app, w = 0.31 (naik otomatis seiring data request in-app bertambah).

| # | Game | Mekanik | Skor | Wikipedia views/minggu | Momentum | Google Trends ID | Daya tarik BGG | Request in-app 28 hari |
|---|---|---|---|---|---|---|---|---|
| 1 | Caption Meme (`voting_meme`) | open_vote | 81.7 | 12,417 | -0.047 | 81 | 0.39 | 12 |
| 2 | Harga Pas (`harga_pas`) | estimate | 57.0 | 5,918 | -0.080 | 32 | 0.41 | 0 |
| 3 | Survival Kuis (`survival_kuis`) | quiz | 56.6 | 14,497 | -0.095 | 1 | 0.34 | 4 |
| 4 | Adu Receh (`adu_receh`) | open_vote | 50.8 | 2,405 | +0.123 | 27 | 0.39 | 1 |
| 5 | Tebak Angka (`tebak_angka`) | estimate | 44.5 | 1,121 | -0.357 | 52 | 0.41 | 3 |
| 6 | Tebak Emoji (`emoji_tebak`) | quiz | 41.8 | 8,354 | -0.028 | 20 | 0.31 | 0 |
| 7 | Satu Frekuensi (`satu_frekuensi`) | majority | 41.6 | 11,376 | +0.119 | 28 | 0.32 | 1 |
| 8 | Cerita Berantai (`cerita_berantai`) | open_vote | 39.0 | 1,512 | -0.183 | - | 0.39 | 0 |
| 9 | Tebak Kata Kunci (`tebak_kata_kunci`) | quiz | 35.9 | 96,037 | -0.007 | 11 | 0.31 | 1 |
| 10 | Fakta atau Hoaks (`fakta_hoaks`) | truefalse | 34.3 | 555 | -0.149 | - | 0.35 | 0 |

## 2. Slot multiverse (eksperimen)

Aturan: game baru masuk slot ini (skor awal dari model daya tarik BGG). Dipromosikan ke Top-10 jika skornya >= game peringkat 10 dan sudah >= 5 request; dihapus jika setelah 7 hari request < 5.

- (kosong)

## 3. Validasi

**a. Perubahan vs snapshot sebelumnya:** masuk = ['satu_frekuensi'], keluar = ['debat_kilat'].

**b. Backtest model:** Top-10 momentum prediksi untuk minggu 2026-11-23 cocok 80% dengan aktual, arah naik/turun benar 80% (terlewat: ['harga_pas', 'siapa_paling']; salah masuk: ['fakta_hoaks', 'tim_vs_tim']).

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
| Baseline (naive: = minggu ini) | 0.1107 | 0.1126 | 0.0 | 0.835 |
| Baseline (rata-rata 4 minggu) | 0.1252 | 0.1268 | 0.5714 | 0.79 |
| Ridge Regression | 0.1109 | 0.1133 | 0.5286 | 0.84 |
| Huber Regression (robust) | 0.1065 | 0.1071 | 0.5738 | 0.85 |
| Random Forest | 0.1082 | 0.1097 | 0.5262 | 0.845 |
| Gradient Boosting (HistGB) | 0.1054 | 0.105 | 0.5595 | 0.85 |
| MLP (Neural Net) | 0.1143 | 0.1184 | 0.55 | 0.845 |

## Sumber data

- Wikipedia Pageviews API (Wikimedia), artikel per jenis game: `core/real_sources.py`
- Google Trends Indonesia (pytrends), 1 keyword per game
- BoardGameGeek via TidyTuesday 2022-01-25 (4.911 game party) untuk model daya tarik
- Log request in-app (mulai dari nol, disimpan di branch `data`)
- TikTok/X tidak dipakai: tidak ada API gratis yang stabil

## 6. Riwayat update

| Waktu | Verdict | Overlap | Backtest P@10 | Multiverse |
|---|---|---|---|---|
| 2026-11-30T09:40:35+00:00 | STABIL | 9 | 0.8 | - |
| 2026-11-26T12:32:48+00:00 | STABIL | 10 | 0.9 | - |
| 2026-11-26T12:20:58+00:00 | BASELINE | 0 | 0.9 | - |
