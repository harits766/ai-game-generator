# GROUND TRUTH: Library Game AI Game Generator

> Di-generate otomatis oleh `core/ground_truth.py`. Jangan edit manual;
> jalankan `python scripts/update_ground_truth.py` atau tombol **Update Ground Truth** di app.

- Diperbarui: **2026-12-11T07:25:56+00:00**
- Minggu data terakhir: **2026-11-30**
- Model tren dipakai: **Gradient Boosting (HistGB)**
- Status Top-3: **STABIL** (overlap 2/3 dengan versi sebelumnya, Spearman urutan = 0.4)
- Integritas: **LULUS**

## 1. Library (5 game, urut skor)

Skor = (1 - w) x [0,65 x tren + 0,35 x daya tarik] + w x request in-app, w = 0.00 (naik otomatis seiring request in-app).

| # | Game | Skor | Wikipedia views/minggu | Momentum Wikipedia (prediksi) | Google Trends ID | Prediksi rating BGG | Request 28 hari |
|---|---|---|---|---|---|---|---|
| 1 | Penyusup (`undercover`) | 68.9 | 4,050 | -0.410 | 1.8 | 6.46 | 0 |
| 2 | Gelombang Pikiran (`gelombang_pikiran`) | 51.8 | 625 | +0.096 | 0.0 | 5.98 | 0 |
| 3 | Kuis Kilat (`kuis_kilat`) | 50.9 | 4,639 | +0.011 | 75.8 | 6.11 | 0 |
| 4 | Satu Frekuensi (`satu_frekuensi`) | 46.0 | 7,878 | -0.215 | 5.3 | 5.88 | 0 |
| 5 | Kata Terlarang (`tabu_kilat`) | 35.8 | 632 | -0.172 | 15.9 | 6.06 | 0 |

## 2. Slot game custom (ke-6)

Game buatan GenAI masuk slot ini dengan skor awal dari model daya tarik (cold start). Slot dikosongkan kalau setelah 7 hari request < 5.

- (kosong)

## 3. Validasi

**a. Perubahan Top-3 vs snapshot sebelumnya:** masuk = ['kuis_kilat'], keluar = ['satu_frekuensi'].

**b. Backtest ranking di periode test** (2026-08-31 s/d 2026-11-23, 13 minggu): Precision@3 rata-rata **0.74** (baseline naif 0.80, acak 0,60), Spearman **+0.53** (naif +0.52).

**c. Cek integritas:**

- [x] Library berisi tepat 5 game
- [x] Tidak ada game ganda
- [x] Semua game library ada di katalog Data Engineer
- [x] Slot custom maksimal 1 game
- [x] Game custom aktif lolos aturan kunci
- [x] Data Engineer: validasi data tanpa GAGAL

## 4. Aturan kunci game custom

- Jumlah aturan main: 4-7
- Peran wajib: host, peserta
- Game dasar: salah satu dari 5 game library (engine web yang sudah ada, AI tidak menulis kode)
- Pemain: 2-60
- Ronde: 3-15, 10-120 detik/ronde
- Total sesi maks 60 menit

## 5. Model tren: Wikipedia (log views) (dipakai: Gradient Boosting (HistGB))

| Model | MAE valid | MAE test | Akurasi arah test | ROC-AUC test |
|---|---|---|---|---|
| Baseline naif (= minggu ini) | 0.0917 | 0.1419 | 0.562 | 0.5 |
| Baseline rata-rata 4 minggu | 0.1299 | 0.1515 | 0.608 | 0.672 |
| Ridge Regression | 0.0963 | 0.1382 | 0.562 | 0.691 |
| Huber Regression | 0.0921 | 0.1372 | 0.585 | 0.693 |
| Random Forest | 0.091 | 0.1328 | 0.538 | 0.662 |
| Gradient Boosting (HistGB) | 0.0978 | 0.1299 | 0.569 | 0.683 |
| MLP (Neural Net) | 0.1121 | 0.1396 | 0.577 | 0.677 |

## 5. Model tren: Google Trends ID (dipakai: Baseline naif (= minggu ini))

| Model | MAE valid | MAE test | Akurasi arah test | ROC-AUC test |
|---|---|---|---|---|
| Baseline naif (= minggu ini) | 2.376 | 2.1573 | 0.854 | 0.5 |
| Baseline rata-rata 4 minggu | 4.7312 | 2.6491 | 0.723 | 0.707 |
| Ridge Regression | 3.1113 | 2.6013 | 0.392 | 0.433 |
| Huber Regression | 2.5656 | 2.1233 | 0.408 | 0.313 |
| Random Forest | 2.4678 | 2.2608 | 0.377 | 0.688 |
| Gradient Boosting (HistGB) | 2.6018 | 2.2855 | 0.5 | 0.654 |
| MLP (Neural Net) | 2.4273 | 2.6296 | 0.477 | 0.356 |

## Sumber data (folder `data_engineering/`)

- Wikipedia Pageviews API, artikel per game: `data_engineering/catalog/sources.json`
- Google Trends Indonesia (pytrends), 1 keyword per game, anchor `kahoot`
- BoardGameGeek via TidyTuesday 2022-01-25 (4.312 game party) untuk model daya tarik
- Log request in-app (mulai dari nol, disimpan di branch `data`)

## 6. Riwayat update

| Waktu | Verdict | Overlap Top-3 | Backtest P@3 | Slot custom |
|---|---|---|---|---|
| 2026-12-11T07:25:56+00:00 | STABIL | 2 | 0.744 | - |
| 2026-12-11T07:16:19+00:00 | BASELINE | 0 | 0.744 | - |
