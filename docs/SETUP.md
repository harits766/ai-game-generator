# Setup & Deploy

Semua gratis: Firebase (plan Spark) + Netlify + Streamlit Community Cloud + Gemini API (OpenAI opsional sebagai cadangan).

Sistemnya dua bagian:

- **Studio (Streamlit, `app.py`)**: tempat host upload materi / ngobrol sama agent, lihat tren, ground truth, data & model. Studio yang bikin room dan nulis isi game-nya ke Firebase.
- **Arena (web statis, folder `web/`)**: tempat game dimainin di HP peserta + laptop host. Di-deploy ke Netlify.

## 1. Firebase Realtime Database

1. Firebase Console → bikin project → **Realtime Database** → Create database (plan Spark cukup).
2. Copy URL database-nya (contoh `https://nama-project-default-rtdb.asia-southeast1.firebasedatabase.app`).
3. Tempel URL itu di [`web/js/config.js`](../web/js/config.js) (`FIREBASE_DB_URL`).
4. Tab **Rules** → tempel isi [`database.rules.json`](../database.rules.json) → **Publish**.

## 2. Netlify (arena)

1. Netlify → **Add new site → Import from GitHub** → pilih repo ini.
2. Build command kosongin. Publish directory udah diatur `web` di [`netlify.toml`](../netlify.toml).
3. Deploy. Catat URL-nya, misal `https://ai-game-arena.netlify.app`.
4. Push yang ga ngubah `web/` ga bakal deploy ulang (hemat kredit Netlify).

## 3. Streamlit Community Cloud (studio)

1. share.streamlit.io → **New app** → repo ini, branch `main`, file `app.py`.
2. **Settings → Secrets**, isi (lihat [`.streamlit/secrets.toml.example`](../.streamlit/secrets.toml.example)):

```toml
GEMINI_API_KEY = "..."        # Google AI Studio
OPENAI_API_KEY = "..."        # opsional, cadangan kalau Gemini limit
GITHUB_TOKEN = "..."          # fine-grained, Contents read/write repo ini (log request ke branch data)
FIREBASE_DB_URL = "https://...firebasedatabase.app"   # SAMA dengan web/js/config.js
WEB_URL = "https://ai-game-arena.netlify.app"         # URL Netlify dari langkah 2
```

App ini cuma sisi **user** (Buat Game + Game Custom).

### 3b. App admin (terpisah)

1. share.streamlit.io → **Create app** → repo yang sama, branch `main`, file **`admin_app.py`**.
2. Secrets app admin:

```toml
ADMIN_PASSWORD = "..."        # password masuk admin
GITHUB_TOKEN = "..."          # sama kayak app user, biar log request kebaca
FIREBASE_DB_URL = "https://...firebasedatabase.app"
WEB_URL = "https://ai-game-arena.netlify.app"
GEMINI_API_KEY = "..."        # opsional, cuma buat nampilin status LLM
```

Isinya: Monitoring, Tren & Library, Ground Truth, Data & Model.

3. Setelah dapet URL Streamlit, isi `STUDIO_URL` di `web/js/config.js` biar arena punya tombol balik ke studio (opsional), lalu push.

## 4. GitHub Actions (refresh data mingguan)

Workflow [`refresh-data.yml`](../.github/workflows/refresh-data.yml) jalan tiap Senin: ambil data baru (Wikipedia + Google Trends + BGG), latih ulang model, hitung ulang `game_scores.csv` + ground truth, terus buka PR `data-refresh/<tanggal>`.

Biar bisa buka PR: repo **Settings → Actions → General → Workflow permissions** → pilih **Read and write** dan centang **Allow GitHub Actions to create and approve pull requests**. Bisa juga dijalanin manual dari tab Actions (**Run workflow**).

## 5. Main

1. Buka studio → pilih **📄 Materi sendiri** (upload PDF/teks) atau **💡 Ide dari sistem** → agent milih game + bikin konten → klik **link host**.
2. Laptop host kebuka di arena, tampil QR. Peserta scan pakai HP, isi nama & avatar.
3. Host mulai game dari menu (tile ⭐ = pilihan AI).

## Coba lokal tanpa Firebase (mode mock)

```bash
pip install -r requirements.txt
streamlit run app.py                         # studio, :8501
python3 -m http.server 8000 --directory web  # arena, :8000
```

Di `.streamlit/secrets.toml` lokal kosongin `FIREBASE_DB_URL` dan set `WEB_URL = "http://localhost:8000"`. Studio bakal bikin link host yang bawa isi room di URL (`#init=...`) dan nambahin `mock=1`. Buka link host di satu tab, terus link peserta `http://localhost:8000/?r=KODE&mock=1&as=1`, `&as=2`, dst. di tab lain. Mode mock nyimpen data di browser, cuma buat ngetes.

Tanpa API key sama sekali, agent tetap jalan pakai mode offline (konten dari materi/template, kualitas lebih rendah).

## Tes & pipeline

```bash
pytest -q                                          # unit test
python data_engineering/run_pipeline.py --skip-fetch
python scripts/train_model.py && python scripts/train_appeal_model.py && python scripts/score_library.py
python scripts/update_ground_truth.py
python scripts/build_notebook.py                   # notebook analisis
```
