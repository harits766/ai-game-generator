# GROUND TRUTH: Library Game AI Game Generator

> Di-generate otomatis oleh `core/ground_truth.py`. Jangan edit manual;
> jalankan `python scripts/update_ground_truth.py` atau tombol **Update Ground Truth** di app.

- Diperbarui: **2026-12-22T16:04:20+00:00**
- Minggu data terakhir: **2026-12-14**
- Model tren dipakai: **Gradient Boosting (HistGB)**
- Status Top-3: **STABIL** (overlap 2/3 dengan versi sebelumnya, Spearman urutan = -0.1)
- Integritas: **LULUS**

## 1. Library (5 game, urut skor)

Skor = (1 - w) x [0,65 x tren + 0,35 x daya tarik] + w x request in-app, w = 0.41 (naik otomatis seiring request in-app).

| # | Game | Skor | Wikipedia views/minggu | Momentum Wikipedia (prediksi) | Google Trends ID | Prediksi rating BGG | Request 28 hari |
|---|---|---|---|---|---|---|---|
| 1 | Kuis Kilat (`kuis_kilat`) | 65.0 | 5,384 | +0.029 | 54.5 | 6.11 | 5 |
| 2 | Satu Frekuensi (`satu_frekuensi`) | 51.0 | 6,159 | -0.022 | 5.4 | 5.88 | 3 |
| 3 | Penyusup (`undercover`) | 47.4 | 4,395 | -0.219 | 1.8 | 6.46 | 1 |
| 4 | Kata Terlarang (`tabu_kilat`) | 41.5 | 994 | +0.521 | 21.8 | 6.06 | 1 |
| 5 | Gelombang Pikiran (`gelombang_pikiran`) | 28.4 | 1,022 | +0.525 | 0.0 | 5.98 | 0 |

## 2. Slot game custom (ke-6)

Game buatan GenAI masuk slot ini dengan skor awal dari model daya tarik (cold start). Slot dikosongkan kalau setelah 7 hari request < 5.

- (kosong)

## 3. Validasi

**a. Perubahan Top-3 vs snapshot sebelumnya:** masuk = ['satu_frekuensi'], keluar = ['gelombang_pikiran'].

**b. Backtest ranking di periode test** (2026-08-31 s/d 2026-12-07, 15 minggu): Precision@3 rata-rata **0.80** (baseline naif 0.80, acak 0,60), Spearman **+0.61** (naif +0.56).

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
| Baseline naif (= minggu ini) | 0.0917 | 0.1441 | 0.54 | 0.5 |
| Baseline rata-rata 4 minggu | 0.1299 | 0.169 | 0.567 | 0.62 |
| Ridge Regression | 0.0962 | 0.1432 | 0.547 | 0.649 |
| Huber Regression | 0.092 | 0.1412 | 0.587 | 0.643 |
| Random Forest | 0.092 | 0.1368 | 0.54 | 0.661 |
| Gradient Boosting (HistGB) | 0.0956 | 0.1381 | 0.593 | 0.671 |
| MLP (Neural Net) | 0.1099 | 0.1517 | 0.553 | 0.616 |

## 5. Model tren: Google Trends ID (dipakai: Baseline naif (= minggu ini))

| Model | MAE valid | MAE test | Akurasi arah test | ROC-AUC test |
|---|---|---|---|---|
| Baseline naif (= minggu ini) | 2.3078 | 1.6589 | 0.847 | 0.5 |
| Baseline rata-rata 4 minggu | 4.685 | 2.8395 | 0.78 | 0.787 |
| Ridge Regression | 3.1269 | 2.3824 | 0.4 | 0.416 |
| Huber Regression | 2.5169 | 1.6345 | 0.5 | 0.398 |
| Random Forest | 2.5206 | 1.7105 | 0.433 | 0.729 |
| Gradient Boosting (HistGB) | 2.7217 | 1.8935 | 0.5 | 0.661 |
| MLP (Neural Net) | 2.3956 | 1.9866 | 0.547 | 0.338 |

## Sumber data (folder `data_engineering/`)

- Wikipedia Pageviews API, artikel per game: `data_engineering/catalog/sources.json`
- Google Trends Indonesia (pytrends), 1 keyword per game, anchor `kahoot`
- BoardGameGeek via TidyTuesday 2022-01-25 (4.312 game party) untuk model daya tarik
- Log request in-app (mulai dari nol, disimpan di branch `data`)

## 6. Riwayat update

| Waktu | Verdict | Overlap Top-3 | Backtest P@3 | Slot custom |
|---|---|---|---|---|
| 2026-12-22T16:04:20+00:00 | STABIL | 2 | 0.8 | - |
| 2026-12-11T07:25:56+00:00 | STABIL | 2 | 0.744 | - |
| 2026-12-11T07:16:19+00:00 | BASELINE | 0 | 0.744 | - |
