# Setup & Deploy

Semua gratis: Firebase (plan Spark) + Netlify + Streamlit Community Cloud + Gemini API (OpenAI opsional sebagai cadangan).

Sistemnya dua bagian:

- **Studio (Streamlit, `app.py`)**: tempat host upload materi / ngobrol sama agent, lihat tren, ground truth, data & model. Studio yang bikin room dan nulis isi game-nya ke Firebase.
- **Arena (web statis, folder `web/`)**: tempat game dimainin di HP peserta + laptop host. Di-deploy ke Netlify.

## 1. Firebase (Realtime Database + Anonymous Auth)

Pakai project Firebase **khusus capstone** (jangan dipakai bareng app lain), karena rules-nya dikunci ketat.

1. Firebase Console → bikin project (Analytics boleh off) → **Realtime Database** → Create database, lokasi Singapore, **locked mode**.
2. **Authentication → Sign-in method → Anonymous → Enable** (boleh centang Auto clean-up 30 hari).
3. **Project settings → Your apps → Web** → register app → copy `firebaseConfig` ke [`web/js/config.js`](../web/js/config.js) (`FIREBASE_CONFIG`). apiKey web Firebase bukan rahasia, memang dikirim ke browser.
4. Realtime Database → tab **Rules** → tempel isi [`database.rules.json`](../database.rules.json) → **Publish**.

Yang dijaga rules ([tes emulator](../tests/test_firebase_rules.py), 42 skenario):
- Semua orang wajib login anonim. Tanpa login ga bisa baca/tulis apa pun.
- Room cuma bisa dibikin bareng token host rahasia (`roomsecrets/<KODE>`, ga bisa dibaca siapa pun). Yang boleh ngubah room cuma uid di `rooms/<KODE>/hosts`; laptop lain bisa jadi host kalau pegang link host (tokennya dicek rules).
- Pemain cuma bisa nulis profilnya sendiri (nama, avatar, online) dan jawabannya sendiri. Poin, kubu, soal, stage, skor tim: host doang.
- Kata rahasia (Undercover dll.) cuma kebaca pemiliknya.

## 2. Netlify (arena)

1. Netlify → **Add new site → Import from GitHub** → pilih repo ini.
2. Build command kosongin. Publish directory udah diatur `web` di [`netlify.toml`](../netlify.toml).
3. Deploy. Catat URL-nya, misal `https://ai-game-arena.netlify.app`.
4. Push yang ga ngubah `web/` ga bakal deploy ulang (hemat kredit Netlify).

## 3. Streamlit Community Cloud (studio)

1. share.streamlit.io → **New app** → repo ini, branch `main`, file `app.py`.
2. **Settings → Secrets**, isi (lihat [`.streamlit/secrets.toml.example`](../.streamlit/secrets.toml.example)). Tanpa `STUDIO_OPEN = "1"`, app ini cuma nampilin link ke studio baru:

```toml
GEMINI_API_KEY = "..."        # Google AI Studio
OPENAI_API_KEY = "..."        # opsional, cadangan kalau Gemini limit
GITHUB_TOKEN = "..."          # fine-grained, Contents read/write repo ini (log request ke branch data)
FIREBASE_DB_URL = "https://...firebasedatabase.app"   # SAMA dengan databaseURL di web/js/config.js
FIREBASE_API_KEY = "AIza..."  # apiKey web dari config yang sama (studio login anonim buat nulis room)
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
FIREBASE_API_KEY = "AIza..."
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
STUDIO_OPEN=1 streamlit run app.py           # studio, :8501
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
