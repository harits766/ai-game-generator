# 🎲 AI Game Generator

Generator game party berbasis **data tren asli + materi acara + agent LangChain**. Host cerita acaranya
(jumlah orang, durasi, jenis acara, topik) dan, kalau ada, upload materinya (PDF/DOCX/TXT/MD). AI milih game yang
lagi naik daun dari library **5 game + 1 slot custom**, bikin kontennya dari materi, lalu buka room yang dimainin
bareng: **layar host di laptop, peserta di HP masing-masing** (realtime, ala Kahoot).

> Capstone Project **Data Science & Generative AI** (Celerates, 26 Nov - 18 Des 2026).

> Versi berbayarnya, **Sigmagenk Arena**, jalan di `api/` + `web/studio/`: login Google, paket gratis/premium, bayar
> lewat Midtrans. Cara buka: [docs/LAUNCH.md](docs/LAUNCH.md).

## Masalah dan solusi

Pas kumpul, orang-orang sering sibuk sama HP masing-masing. Game ice breaking yang ada (aplikasi kuis, game kartu)
kaku: harus disiapin manual sama admin dan susah disesuaikan sama tema/materi acara. Ini juga masalah nyata tim
HC/HR yang sering kesulitan nyiapin ice breaking. Aplikasi ini bikin HP jadi alat main bareng, dengan game yang
dipilih dari tren nyata dan kontennya dibikin otomatis dari materi acara.

## Arsitektur

```
             ┌──────────── Streamlit studio (app.py, ui/) ─────────────┐
 host ─────▶ │ 1 alur: materi sendiri / ide dari sistem + chat AI      │
             │ agent LangChain (core/agent.py) ─▶ chain konten          │──┐ PUT rooms/<KODE>.json
             │ app admin terpisah (admin_app.py, password): monitoring  │  │ (Firebase REST)
             └──────────────────────────────────────────────────────────┘  ▼
 data_engineering/ ─▶ scripts/train_*.py ─▶ data/ml/game_scores.csv     Firebase Realtime Database (Spark, gratis)
 (GitHub Actions tiap Senin, hasil lewat PR)                               ▲         ▲
                                                                           │         │ listener per path
             ┌──────────── Web arena (web/, Firebase, tanpa build) ─────┐  │         │ timer pakai jam server
             │ laptop host: ?r=KODE&host=1&t=TOKEN   (host-authoritative)│──┘         │
             │ HP peserta : ?r=KODE  (scan QR)                          │────────────┘
             └──────────────────────────────────────────────────────────┘
```

- **Streamlit** = studio host: milih/bikin game, bikin konten, nulis room ke Firebase, nampilin data & model.
- **Web arena** (`web/`) = tempat main, model [Sigmagenk Arena](https://github.com/harits766/sigmagenk-arena):
  vanilla JS tanpa build, Firebase RTDB gratis, listener per path (bukan seluruh room), timer pakai jam server
  (ga ada tulis per detik), host yang ngatur alur game, `?mock=1` buat tes lokal tanpa Firebase.
  Server Streamlit ga ikut nanggung beban realtime, jadi 20-60 HP tetap lancar.

## Library: 5 game + 1 slot custom

| Game | Mesin web | Konten dari AI | Pemain |
|---|---|---|---|
| ⚡ Kuis Kilat | `kuis` | soal pilihan ganda dari materi | 2-60 |
| 🚫 Kata Terlarang | `tabu` | istilah + 4 kata terlarang | 4-40 |
| 🧠 Satu Frekuensi | `frekuensi` | pertanyaan terbuka, jawaban mayoritas menang | 3-60 |
| 🕵️ Penyusup | `undercover` | pasangan kata mirip (warga vs penyusup) | 4-20 |
| 🎚️ Gelombang Pikiran | `gelombang` | spektrum dua kutub | 4-30 |
| 🧪 Slot custom | salah satu mesin di atas | nama + 4-7 aturan + konten dari chain desainer | sesuai game dasar |

**Menu 15 game (versi berbayar):** arena dan studio nampilin 15 game (`data_engineering/catalog/menu_games.json`), semuanya
punya engine sendiri di `web/js/games/`. 12 game diurutin dari pageviews Wikipedia lewat `scripts/menu_trend.py`, 3 sisanya
masuk "Pilihan kami" karena datanya belum kuat. Library capstone di atas tetap 5 game + 1 slot custom.

Katalog dari Data Engineer: `data_engineering/catalog/games_catalog.json`. Game custom wajib lolos aturan kunci
(`core/rules.py`) dan main di atas salah satu dari 5 mesin, jadi AI ga pernah nulis kode.

## Data Engineering (`data_engineering/`)

Mirror pipeline Data Engineer dari repo tim. Data **asli** dari 3 sumber gratis:

| Sumber | Isi | Dipakai buat |
|---|---|---|
| Wikipedia Pageviews API | view mingguan artikel per game (+5 game pembanding), 105 minggu | fitur + target RQ1 |
| Google Trends Indonesia (pytrends) | indeks minat mingguan, 1 keyword per game, anchor `kahoot` | fitur RQ1 |
| BoardGameGeek (TidyTuesday 2022) | 4.312 game party (>= 30 rating) | RQ2 cold start |

Alur: fetch -> ETL -> fitur (`trend_panel.csv`, `bgg_appeal.csv`, `game_profiles.csv`, `feature_spec.json`) ->
**29 cek validasi** (28 lolos, 1 peringatan: `wavelength game` nol di Google Trends). Detail: `data_engineering/README.md`,
`data_engineering/DATA_DICTIONARY.md`, EDA di `data_engineering/notebooks/eda.ipynb`.

## Model ML

Split waktu dikunci Data Engineer: train < 4 Mei 2026 <= valid < 31 Agu 2026 <= test (13 minggu terakhir).

**RQ1. Model tren** (`scripts/train_model.py`): prediksi minat minggu depan per game (regresi selisih).
Sinyal Wikipedia (log views), 2 baseline + 5 model, dipilih di VALID, dinilai sekali di TEST:

| Model | MAE valid | MAE test | Akurasi arah test | ROC-AUC arah test |
|---|---|---|---|---|
| Baseline naif (= minggu ini) | 0.0917 | 0.1419 | 0.562 | 0.500 |
| Baseline rata-rata 4 minggu | 0.1299 | 0.1515 | 0.608 | 0.672 |
| Ridge Regression | 0.0963 | 0.1382 | 0.562 | 0.691 |
| Huber Regression | 0.0921 | 0.1372 | 0.585 | 0.693 |
| Random Forest | 0.0910 | 0.1328 | 0.538 | 0.662 |
| **Gradient Boosting (HistGB), dipakai** | 0.0978 | **0.1299** | **0.569** | **0.683** |
| MLP (Neural Net) | 0.1121 | 0.1396 | 0.577 | 0.677 |

Target mentor: MAE test **8,5% lebih baik** dari naif (target >= 5% ✅), arah **56,9%** (> 55% ✅), ROC-AUC **0,68** (> 0,55 ✅).
Aturan pilih (ditetapkan di valid, bukan test): MAE valid terkecil di antara model yang akurasi arah valid >= 55%,
karena ranking butuh arah naik/turun dan baseline naif ga bisa nebak arah. Catatan jujur: di valid, HistGB masih 6,6%
lebih jelek dari naif; keunggulannya baru kelihatan di test. Untuk sinyal Google Trends ID ga ada model yang ngalahin
naif di valid (banyak keyword volumenya kecil/nol), jadi sinyal itu dipakai apa adanya.

**RQ2. Model daya tarik / cold start** (`scripts/train_appeal_model.py`): prediksi rating BGG dari profil game
(pemain, durasi, umur, kategori, mekanik). Holdout 20% + 5-fold CV.

| Model | MAE CV | MAE test | R² test |
|---|---|---|---|
| Baseline rata-rata | 0.663 | 0.658 | 0.00 |
| Ridge Regression | 0.580 | 0.572 | 0.22 |
| **Random Forest, dipakai** | **0.553** | **0.545** | **0.285** |
| Gradient Boosting (HistGB) | 0.558 | 0.549 | 0.28 |
| MLP (Neural Net) | 0.671 | 0.647 | 0.02 |

Target mentor: MAE **17,2% lebih baik** dari rata-rata (target >= 10% ✅), R² **0,285** (> 0,2 ✅).

**Skor library** (`scripts/score_library.py` -> `data/ml/game_scores.csv`):
`skor = (1 - w) x [0,65 x tren + 0,35 x daya tarik] + w x request in-app`, `w = n / (n + 50)` maks 0,5,
`n` = room yang dibuat 28 hari terakhir (log in-app mulai dari nol, disimpan di branch `data`).

**Ground truth** (`docs/GROUND_TRUTH.md`): tiap update dicek Top-3 masih sama (overlap + Spearman), backtest
ranking di periode test (Precision@3 0,74 vs acak 0,60; Spearman +0,53), dan integritas (5 game, slot <= 1,
aturan kunci, validasi data DE).

## Model dan pantauan di produk

Yang dipakai studio web, terpisah dari RQ1 dan RQ2 di atas: cuma data Wikipedia (`core/forecast.py`, `scripts/monitor.py`).
Backtest-nya walk-forward, model dipilih di minggu awal dan dinilai di 13 minggu terakhir. Data drift pakai PSI dengan batas
dari riwayat data sendiri; kalau modelnya kalah dari tebakan naif, prediksinya otomatis ga dipakai di menu. Penilaian pemain
(`api/feedback.py`) masuk ke rekomendasi, instruksi pembuat soal, dan prediksi keluhan. Grafik dan diagramnya di `/jeroan/`.

## GenAI: LangChain

| Komponen | Isi |
|---|---|
| **Agent Game Master** | `langchain.agents.create_agent`, 7 tools: `get_trends`, `recommend_games`, `read_document`, `design_custom_game`, `validate_custom_game`, `register_custom_game`, `create_room` |
| **Chain Konten** | potongan materi (retrieval TF-IDF, maks 4) -> skema Pydantic per jenis game -> validasi -> cache TTL 30 menit |
| **Chain Desainer** | ide bebas -> `GameSpec` (game dasar + 4-7 aturan + peran) -> aturan kunci -> slot custom |
| **Guardrail** | tolak permintaan di luar game (mis. bikin kode), abaikan instruksi di dalam dokumen, salam/"tes" ga bikin room, maks 6 panggilan LLM & 8 tool call per pesan, `create_room` maks 1x, semua link/angka wajib dari hasil tool |
| **API key** | Gemini 2.5 Flash -> Flash-Lite -> OpenAI gpt-6-luna (batas harian) -> offline. Maks 20 pesan AI/jam/sesi. Key cuma di server Streamlit, ga pernah ke browser |

## Menjalankan lokal

```bash
pip install -r requirements-dev.txt
STUDIO_OPEN=1 streamlit run app.py                     # studio: http://localhost:8501
cd web && python -m http.server 8000                   # web arena: http://localhost:8000/?mock=1
pytest -q                                              # 60 tes

python data_engineering/run_pipeline.py                # tarik data + ETL + validasi (butuh internet)
python data_engineering/run_pipeline.py --skip-fetch   # olah ulang dari data/raw
python scripts/train_model.py && python scripts/train_appeal_model.py && python scripts/score_library.py
python scripts/update_ground_truth.py
python scripts/build_notebook.py && jupyter nbconvert --to notebook --execute --inplace notebooks/capstone_analysis.ipynb
```

Tanpa `FIREBASE_DB_URL`, room jalan **mode mock**: isi room nempel di link host, buka link host dan link peserta
di browser yang sama (tab beda, tambah `&as=1`, `&as=2` biar identitasnya beda).

## Deploy gratis

Panduan langkah demi langkah: **[docs/SETUP.md](docs/SETUP.md)** (Firebase Spark, Streamlit Community Cloud).

## Struktur

```
app.py                  app USER Streamlit (Buat Game, Game Custom)
admin_app.py            app ADMIN Streamlit terpisah, berpassword (Monitoring, Tren & Library, Ground Truth, Data & Model)
ui/                     halaman + komponen Streamlit
core/                   agent, lc_agent, llm, generator, documents, catalog, library, rooms (Firebase),
                        trend_model, appeal, ground_truth, rules, storage, config
api/                    API produk berbayar (FastAPI): login, paket & kuota, pembayaran Midtrans, bikin room
web/studio/             studio host versi web (login Google, bikin room, beli paket)
web/                    web arena (index.html, css/, js/app.js, js/games/{kuis,tabu,frekuensi,undercover,gelombang}.js)
data_engineering/       pipeline Data Engineer (sumber, ETL, fitur, validasi, EDA)
scripts/                train_model, train_appeal_model, score_library, update_ground_truth, build_notebook
models/, data/ml/       model terlatih + laporan + skor library
docs/                   GROUND_TRUTH.md + riwayat, SETUP.md
notebooks/              capstone_analysis.ipynb (data, EDA, RQ1, RQ2, ranking, GenAI)
database.rules.json     rules Firebase RTDB (login anonim, cuma host yang ngubah room; tes: tests/test_firebase_rules.py)
firebase.json           rules database + deploy web arena (folder web/)
.github/workflows/      refresh data + retrain + ground truth tiap Senin (buka PR)
```

## Rencana lanjut (saran mentor 8 Des 2026)

- Sumber tren lokal Indonesia (mis. game arisan, tebak gambar) yang belum ketangkap BoardGameGeek/Google Trends.
- Bobot request in-app naik otomatis seiring pemakaian nyata; rating game setelah main belum dikumpulin.
