# GROUND TRUTH: Library Game AI Game Generator

> Di-generate otomatis oleh `core/ground_truth.py`. Jangan edit manual;
> jalankan `python scripts/update_ground_truth.py` atau tombol **Update Ground Truth** di app.

- Diperbarui: **2026-12-28T07:55:55+00:00**
- Minggu data terakhir: **2026-12-21**
- Model tren dipakai: **Random Forest**
- Status Top-3: **STABIL** (overlap 2/3 dengan versi sebelumnya, Spearman urutan = 0.1)
- Integritas: **LULUS**

## 1. Library (5 game, urut skor)

Skor = (1 - w) x [0,65 x tren + 0,35 x daya tarik] + w x request in-app, w = 0.21 (naik otomatis seiring request in-app).

| # | Game | Skor | Wikipedia views/minggu | Momentum Wikipedia (prediksi) | Google Trends ID | Prediksi rating BGG | Request 28 hari |
|---|---|---|---|---|---|---|---|
| 1 | Penyusup (`undercover`) | 77.1 | 5,301 | +0.242 | 1.9 | 6.46 | 1 |
| 2 | Kata Terlarang (`tabu_kilat`) | 52.3 | 1,509 | +0.501 | 22.7 | 6.06 | 1 |
| 3 | Satu Frekuensi (`satu_frekuensi`) | 46.4 | 6,089 | -0.184 | 5.7 | 5.88 | 2 |
| 4 | Kuis Kilat (`kuis_kilat`) | 39.3 | 2,512 | -0.635 | 28.4 | 6.11 | 5 |
| 5 | Gelombang Pikiran (`gelombang_pikiran`) | 35.6 | 1,051 | +0.417 | 0.0 | 5.98 | 0 |

## 2. Slot game custom (ke-6)

Game buatan GenAI masuk slot ini dengan skor awal dari model daya tarik (cold start). Slot dikosongkan kalau setelah 7 hari request < 5.

- (kosong)

## 3. Validasi

**a. Perubahan Top-3 vs snapshot sebelumnya:** masuk = ['tabu_kilat'], keluar = ['kuis_kilat'].

**b. Backtest ranking di periode test** (2026-08-31 s/d 2026-12-14, 16 minggu): Precision@3 rata-rata **0.81** (baseline naif 0.79, acak 0,60), Spearman **+0.61** (naif +0.56).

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

## 5. Model tren: Wikipedia (log views) (dipakai: Random Forest)

| Model | MAE valid | MAE test | Akurasi arah test | ROC-AUC test |
|---|---|---|---|---|
| Baseline naif (= minggu ini) | 0.0917 | 0.1523 | 0.525 | 0.5 |
| Baseline rata-rata 4 minggu | 0.1299 | 0.1863 | 0.544 | 0.585 |
| Ridge Regression | 0.0962 | 0.1517 | 0.55 | 0.623 |
| Huber Regression | 0.0918 | 0.1496 | 0.569 | 0.624 |
| Random Forest | 0.0916 | 0.1469 | 0.562 | 0.666 |
| Gradient Boosting (HistGB) | 0.0977 | 0.1462 | 0.606 | 0.669 |
| MLP (Neural Net) | 0.1112 | 0.1557 | 0.562 | 0.611 |

## 5. Model tren: Google Trends ID (dipakai: Baseline naif (= minggu ini))

| Model | MAE valid | MAE test | Akurasi arah test | ROC-AUC test |
|---|---|---|---|---|
| Baseline naif (= minggu ini) | 2.1626 | 2.1201 | 0.806 | 0.5 |
| Baseline rata-rata 4 minggu | 4.7126 | 3.5858 | 0.725 | 0.732 |
| Ridge Regression | 2.9689 | 2.7138 | 0.431 | 0.504 |
| Huber Regression | 2.3542 | 2.1514 | 0.519 | 0.507 |
| Random Forest | 2.4166 | 2.2695 | 0.481 | 0.599 |
| Gradient Boosting (HistGB) | 2.6782 | 2.2638 | 0.512 | 0.606 |
| MLP (Neural Net) | 2.2433 | 2.4318 | 0.338 | 0.367 |

## Sumber data (folder `data_engineering/`)

- Wikipedia Pageviews API, artikel per game: `data_engineering/catalog/sources.json`
- Google Trends Indonesia (pytrends), 1 keyword per game, anchor `kahoot`
- BoardGameGeek via TidyTuesday 2022-01-25 (4.312 game party) untuk model daya tarik
- Log request in-app (mulai dari nol, disimpan di branch `data`)

## 6. Riwayat update

| Waktu | Verdict | Overlap Top-3 | Backtest P@3 | Slot custom |
|---|---|---|---|---|
| 2026-12-28T07:55:55+00:00 | STABIL | 2 | 0.812 | - |
| 2026-12-22T16:04:20+00:00 | STABIL | 2 | 0.8 | - |
| 2026-12-11T07:25:56+00:00 | STABIL | 2 | 0.744 | - |
| 2026-12-11T07:16:19+00:00 | BASELINE | 0 | 0.744 | - |
