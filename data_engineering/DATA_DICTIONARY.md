# Data Dictionary

Semua data di sini **data asli** dari sumber publik gratis. Folder ini cuma ngumpulin, bersihin, dan nyiapin data. Ga ada model, ranking, atau rekomendasi di sini.

## Sumber

| Sumber | Apa | Akses | Frekuensi |
|---|---|---|---|
| Wikipedia Pageviews (Wikimedia REST API) | Jumlah view harian artikel Wikipedia game sejenis (proksi minat global) | gratis, tanpa key | tiap Senin |
| Google Trends (pytrends, geo=ID) | Indeks minat pencarian mingguan di Indonesia per keyword | gratis, tanpa key (kadang diblokir Google) | tiap Senin |
| BoardGameGeek via TidyTuesday 2022-01-25 | Detail & rating ±21 ribu board game, diambil yang party/trivia/deduksi/bluffing/kata/humor | gratis (GitHub raw) | sekali (snapshot statis) |

Pemetaan game → artikel / keyword / analog BGG ada di `catalog/sources.json`.

Periode tren: mulai 2 Des 2024 (Senin), bertambah tiap refresh.

## Alur

```
catalog/sources.json ─► fetch_wiki.py ────► data/raw/wiki_daily.csv
                     ─► fetch_gtrends.py ─► data/raw/gtrends_weekly.csv
                        fetch_bgg.py ─────► data/raw/bgg_party_games.csv
                                  ▼
                           etl_clean.py ──► data/clean/*.csv  (+ reports/etl_report.json)
                                  ▼
                        build_features.py ► data/features/*.csv + feature_spec.json
                                  ▼
                            validate.py ──► reports/validation_report.json
```

---

## Katalog

### `catalog/games_catalog.json` → `data/clean/games.csv`
5 game library. Kolom:
- **Identitas & deskripsi:** `game_id`, `name`, `category`, `mechanic_primary`, `mechanics`, `description`, `how_to_play`.
- **Pemain & waktu:** `players_min/max`, `players_ideal_min/max`, `duration_min`, `setup_min`, `default_timers_s`.
- **Kebutuhan main:** `props`, `needs_phone`, `realtime_scoring`, `team_based`, `indoor_ok`, `outdoor_ok`.
- **Karakter game:** `participation_expected` (0–1, porsi pemain yang aktif ikut menurut aturan), `physical_intensity` (0–2), `conversation_depth` (0–2).
- **Konten:** `content_source`, `customizable_from_material`, `ai_assisted`.
- **`bgg_profile`:** pemain, durasi, umur minimal, kategori & mekanik dalam istilah BGG, buat dicocokin ke data BGG.

### `catalog/sources.json`
| Field | Keterangan |
|---|---|
| anchor_gtrends | keyword jangkar Google Trends (`kahoot`) |
| series[].game_id | id seri |
| series[].role | `library` = game yang bisa direkomendasikan; `context` = game party populer pembanding (seri tambahan buat model tren) |
| series[].wiki | artikel Wikipedia (`en:Judul`), boleh lebih dari 1 (dijumlah) |
| series[].gtrends | keyword Google Trends ID |
| series[].bgg_analogs | nama game BGG yang mekaniknya mirip |

---

## Raw (`data/raw/`)

| File | Kolom |
|---|---|
| wiki_daily.csv | date, game_id, article, views |
| gtrends_weekly.csv | week_start, game_id, keyword, batch, interest (0–100 relatif dalam batch), anchor_value (nilai `kahoot` di batch itu), is_partial |
| bgg_party_games.csv | id, name, yearpublished, minplayers, maxplayers, playingtime, minplaytime, maxplaytime, minage, categories, mechanics (dipisah `\|`), owned, wishing, users_rated, average, bayes_average, rank |

## Clean (`data/clean/`)

### `wiki_weekly.csv`
| Kolom | Keterangan |
|---|---|
| game_id | seri |
| week_start | Senin |
| wiki_views | jumlah view seminggu (semua artikel seri itu), cuma minggu lengkap 7 hari |
| n_articles | berapa artikel yang lengkap minggu itu |
| articles_complete | True kalau semua artikel seri lengkap |

### `gtrends_weekly.csv`
| Kolom | Keterangan |
|---|---|
| week_start, game_id, keyword, batch | identitas |
| interest_raw | indeks asli Google 0–100 (relatif dalam batch) |
| anchor_value | nilai keyword jangkar di batch & minggu itu |
| interest_scaled | interest_raw dibagi rata-rata nilai jangkar di batch-nya × 100 (100 = rata-rata minat "kahoot"), jadi bisa dibandingin antar keyword & antar tarikan |

Minggu parsial (minggu berjalan) dibuang. Nilai 0 = volume di bawah ambang Google, bukan data hilang.

### `bgg_games.csv`
Sama dengan raw, tipe numerik dirapikan. Yang dibuang: duplikat dan data ga masuk akal (pemain ≤ 0, durasi ≤ 0 / > 600 menit, tahun < 1900, rating kosong).

### `bgg_analogs.csv`
game_id, bgg_name, bgg_id: game di sources.json → id BGG analognya.

---

## Features (`data/features/`)

Peran tiap kolom (id / fitur / target / jangan-dipakai) ada di `feature_spec.json`.

### `trend_panel.csv` — 1 baris per (game, minggu)
| Kolom | Keterangan |
|---|---|
| game_id, role, keyword, week_start | identitas |
| wiki_views, wiki_log | view mingguan & log1p-nya |
| gtrends | interest_scaled |
| wiki_log_lag1..4, gtrends_lag1..4 | nilai 1–4 minggu sebelumnya |
| wiki_log_roll4, gtrends_roll4 | rata-rata 4 minggu sebelumnya (ga termasuk minggu ini) |
| wiki_log_diff1, gtrends_diff1 | selisih dengan minggu lalu |
| week_of_year, month | musiman |
| target_wiki_log_next, target_gtrends_next | nilai minggu depan (target regresi) |
| target_wiki_log_up_next, target_gtrends_up_next | 1 kalau minggu depan naik (target klasifikasi arah) |
| split | train (< 4 Mei 2026), valid (< 31 Agu 2026), test (sisanya, nambah tiap refresh) |

### `bgg_appeal.csv` — 1 baris per game party BGG (rating ≥ 30 orang)
| Kolom | Keterangan |
|---|---|
| id, name, yearpublished | identitas |
| minplayers, maxplayers, playingtime, minage | fitur dasar |
| cat_* , mech_* | 0/1 untuk 30 kategori & 30 mekanik BGG terbanyak |
| bayes_average, average | target (rating) |
| users_rated, log_users_rated | popularitas (jangan jadi fitur buat prediksi rating) |

### `game_profiles.csv`
5 game library dalam kolom fitur yang **sama persis** dengan `bgg_appeal.csv` (dari `bgg_profile` di katalog). Game custom ikut format ini.

---

## Batasan data (buat bab Data)

- Wikipedia & BGG mencerminkan minat **global** (kebanyakan berbahasa Inggris), bukan khusus Indonesia. Sinyal Indonesia datang dari Google Trends.
- Artikel/keyword adalah **proksi** jenis game, bukan game kita sendiri (misal Kahoot! buat Kuis Kilat). Keyword umum (misal "tebak kata") bisa ketarik pencarian non-game.
- Google Trends relatif dan bisa beda sedikit tiap kali ditarik. Keyword bervolume kecil sering 0 (contoh: "wavelength game").
- BGG snapshot Januari 2022, ga ikut update.
