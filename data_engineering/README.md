# 🛠️ Data Engineering

Ngumpulin dan nyiapin **data asli** buat AI Game Generator: katalog 5 game library, sinyal tren (Wikipedia Pageviews + Google Trends Indonesia), dan dataset BoardGameGeek, lengkap dengan ETL, tabel siap-olah, cek kualitas, dan refresh otomatis tiap Senin.

**Batas peran:** folder ini **cuma nyediain data**. Ga ada model, ranking, rekomendasi, atau tampilan hasil. Yang ngolah: ML Engineer (model tren, model daya tarik, skor library) dan App Developer (nampilin ke pengguna).

## Isi folder

```
data_engineering/
├── catalog/
│   ├── games_catalog.json   ← 5 game library + atribut + bgg_profile
│   ├── GAME_CATALOG.md      ← versi enak dibaca (generated)
│   └── sources.json         ← game → artikel Wikipedia, keyword Google Trends, analog BGG
├── data/
│   ├── raw/                 ← hasil tarik apa adanya
│   ├── clean/               ← hasil ETL
│   └── features/            ← trend_panel, bgg_appeal, game_profiles, feature_spec.json
├── reports/                 ← log tarik data, etl_report, validation_report
├── scripts/                 ← fetch_wiki, fetch_gtrends, fetch_bgg, etl_clean, build_features, validate, render_catalog_md
├── notebooks/eda.ipynb      ← EDA (profil data: cakupan, kosong, distribusi). Dijalanin manual (`pip install jupyter matplotlib`), disimpan tanpa output.
├── run_pipeline.py
├── DATA_DICTIONARY.md       ← arti tiap kolom + batasan data
└── requirements.txt
```

## Game library (5) + slot custom

| game_id | Wikipedia (proksi) | Google Trends ID | Analog BGG |
|---|---|---|---|
| kuis_kilat | Kahoot! | kahoot | Wits & Wagers, Trivial Pursuit |
| tabu_kilat | Taboo (game) | tebak kata | Taboo, Codenames |
| satu_frekuensi | Family Feud | family 100 | Herd Mentality, Family Feud, Scattergories |
| undercover | Mafia, Werewolf, Spyfall | undercover game | Spyfall, One Night Ultimate Werewolf, The Resistance |
| gelombang_pikiran | Wavelength (game) | wavelength game | Wavelength |

Catatan: "wavelength game" volumenya 0 di Google Trends ID (semua minggu), jadi buat Gelombang Pikiran sinyal tren cuma dari Wikipedia. Kolomnya tetap ada (isi 0) biar skema sama.

Ditambah 5 seri **context** (Codenames, Among Us, Jackbox, Pictionary/"tebak gambar", Truth or Dare). Seri ini bukan buat direkomendasiin, cuma nambah data latih model tren.

Slot ke-6 = game custom dari GenAI. Data yang disiapin buat slot ini: format `bgg_profile` di katalog + `bgg_appeal.csv` (buat model cold start).

## Jalanin

```bash
pip install -r data_engineering/requirements.txt
python data_engineering/run_pipeline.py               # tarik data + olah (butuh internet)
python data_engineering/run_pipeline.py --skip-fetch  # olah ulang dari data/raw yang udah ada
```

Otomatis: `.github/workflows/refresh-data.yml` jalan tiap Senin 08:00 WIB (atau manual lewat tab Actions → Run workflow). Hasilnya **dibuka jadi Pull Request** `data-refresh/<tanggal>` → `main`, ga push langsung ke main.

---

## 🤝 Hand-off

### ML Engineer
| File | Buat apa |
|---|---|
| `features/trend_panel.csv` | Model tren (RQ1): prediksi minat minggu depan. Fitur lag/rolling udah ada, target `target_*_next` (regresi) & `target_*_up_next` (arah), kolom `split` urut waktu. |
| `features/bgg_appeal.csv` | Model daya tarik / cold start (RQ2): fitur pemain, durasi, umur, kategori & mekanik → target `bayes_average`. |
| `features/game_profiles.csv` | 5 game library dalam kolom fitur yang sama dengan `bgg_appeal.csv`, tinggal diskor. |
| `features/feature_spec.json` | Daftar kolom fitur / target / jangan-dipakai + aturan split + `schema_version`. |

Kontrak data:
- Skema stabil. Kolom ga berubah tanpa naik `schema_version` + kabar di grup.
- Split waktu tetap (train < 4 Mei 2026 ≤ valid < 31 Agu 2026 ≤ test). Jangan diacak.
- Lag & rolling cuma pakai minggu sebelumnya (anti-bocor). Baris awal lag-nya kosong, baris terakhir target-nya kosong.
- `role=context` boleh dipakai buat training, tapi yang direkomendasiin cuma `role=library`.

Langkah lanjut ML: baseline (naif minggu lalu & rata-rata 4 minggu) → 5 model tren → evaluasi di test (MAE, akurasi arah) → model daya tarik di `bgg_appeal` → skor `game_profiles` + game custom → rumus skor library.

### App Developer
| File | Buat apa |
|---|---|
| `catalog/games_catalog.json` | Nama, deskripsi, cara main, jumlah pemain, durasi, timer default tiap game. |
| `data/clean/trend_*` / `features/trend_panel.csv` | Kalau perlu nampilin grafik minat (opsional, keputusan app). |

Skor/ranking yang ditampilin di app datang dari output ML, bukan dari folder ini.

### Butuh kolom atau sumber tambahan?
Bilang ke Data Engineer. Ditambahin di `build_features.py` / `sources.json`, terus `run_pipeline.py` harus tetap lolos validasi.
