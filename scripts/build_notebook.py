"""Bangun notebooks/capstone_analysis.ipynb (lalu eksekusi dengan nbconvert).

python scripts/build_notebook.py && jupyter nbconvert --to notebook --execute --inplace notebooks/capstone_analysis.ipynb
"""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
nb = nbf.v4.new_notebook()
C = []


def md(s):
    C.append(nbf.v4.new_markdown_cell(s.strip()))


def code(s):
    C.append(nbf.v4.new_code_cell(s.strip()))


md("""
# AI Game Generator: Data, Model, GenAI, dan Evaluasi
**Capstone Project Data Science & Generative AI (Celerates)**

**Masalah.** Pas kumpul (kantor, kelas, kajian, keluarga, komunitas), orang-orang sering sibuk sama HP masing-masing.
Game ice breaking yang ada (Kahoot, Quizizz, Undercover) kaku: harus disiapin manual sama admin dan susah
disesuaikan sama tema/materi acara. Ini juga masalah nyata tim HC/HR yang sering kesulitan nyiapin ice breaking.

**Solusi.** Host cukup cerita acaranya (jumlah orang, durasi, jenis acara, topik) atau upload materi (PDF/DOCX/TXT/MD).
Sistem (1) milih game dari library 5 game + 1 slot custom berdasarkan **tren nyata** dan **daya tarik**,
(2) bikin konten game dari materi pakai **GenAI**, lalu (3) buka room yang dimainin bareng: layar host di laptop,
peserta di HP masing-masing (realtime, Firebase).

| Peran | Bagian notebook |
|---|---|
| Data Engineer | 1. Data & validasi, 2. EDA |
| ML Engineer | 3. RQ1 model tren, 4. RQ2 model daya tarik, 5. skor library |
| PM & QA | 6. Ground truth & backtest ranking |
| GenAI Engineer | 7. Chain konten + agent (mode offline, tanpa API key) |
""")
code("""
import sys, json, warnings
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()
sys.path.insert(0, str(ROOT))
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, matplotlib.pyplot as plt
pd.set_option('display.max_columns', 30); pd.set_option('display.width', 160)
DE = ROOT / 'data_engineering'
plt.rcParams.update({'figure.figsize': (10, 4), 'axes.spines.top': False, 'axes.spines.right': False})
""")

md("""
## 1. Data (Data Engineer)
Semua data **asli** dari sumber publik gratis, dikumpulin pipeline `data_engineering/` (fetch -> ETL -> fitur -> 29 cek validasi),
di-refresh tiap Senin oleh GitHub Actions dan masuk lewat Pull Request.

| Sumber | Isi | Dipakai buat |
|---|---|---|
| Wikipedia Pageviews API | view mingguan artikel yang mewakili tiap game (proksi minat global) | fitur + target RQ1 |
| Google Trends Indonesia (pytrends) | indeks minat pencarian mingguan, 1 keyword per game, anchor `kahoot` | fitur + target RQ1 |
| BoardGameGeek (TidyTuesday 2022) | 4.312 game party (>= 30 rating): pemain, durasi, umur, kategori, mekanik, rating | RQ2 cold start |
""")
code("""
src = json.loads((DE / 'catalog/sources.json').read_text())
pd.DataFrame([{'game_id': s['game_id'], 'peran': s['role'], 'wikipedia': ', '.join(s.get('wiki', [])),
               'google_trends': s.get('gtrends'), 'analog_bgg': ', '.join(s.get('bgg_analogs', []))} for s in src['series']])
""")
code("""
v = json.loads((DE / 'reports/validation_report.json').read_text())
res = pd.DataFrame(v['results'])
print(f"Validasi {v['run_at']}: {res['lolos'].sum()}/{len(res)} lolos, "
      f"{(~res['lolos'] & (res['level']=='wajib')).sum()} gagal wajib, {(~res['lolos'] & (res['level']=='peringatan')).sum()} peringatan")
res[~res['lolos']]
""")

md("## 2. EDA")
code("""
panel = pd.read_csv(DE / 'data/features/trend_panel.csv', parse_dates=['week_start'])
print(panel.shape, '| minggu:', panel['week_start'].min().date(), 's/d', panel['week_start'].max().date())
print(panel.groupby('split')['week_start'].agg(['min', 'max', 'count']))
lib = panel[panel['role'] == 'library']
fig, ax = plt.subplots(1, 2, figsize=(14, 4))
for g, d in lib.groupby('game_id'):
    ax[0].plot(d['week_start'], d['wiki_views'], label=g)
    ax[1].plot(d['week_start'], d['gtrends'], label=g)
ax[0].set_yscale('log'); ax[0].set_title('Wikipedia views / minggu (log)'); ax[1].set_title('Google Trends ID (100 = rata-rata kahoot)')
for split_day in ['2026-05-04', '2026-08-31']:
    for a in ax: a.axvline(pd.Timestamp(split_day), ls='--', c='grey', lw=1)
ax[0].legend(fontsize=8); plt.tight_layout(); plt.show()
""")
md("""
**Temuan EDA.** (1) Minat Wikipedia per game stabil dengan noise mingguan; mirip random walk, jadi baseline naif kuat.
(2) Google Trends ID kuat untuk `kahoot` dan `tebak kata`, tapi `wavelength game` nol semua minggu (volume di bawah ambang Google),
`undercover game` dan `family 100` kecil. Ini jadi peringatan validasi dan alasan sinyal Google Trends cuma dipakai sebagai fitur.
(3) Split waktu dikunci DE (garis putus-putus): train < 4 Mei 2026 <= valid < 31 Agu 2026 <= test.
""")
code("""
bgg = pd.read_csv(DE / 'data/features/bgg_appeal.csv')
bgg = bgg[bgg['bayes_average'] > 0]
fig, ax = plt.subplots(1, 3, figsize=(15, 3.6))
ax[0].hist(bgg['average'], bins=40, color='#46178F'); ax[0].set_title('Rating rata-rata (target RQ2)')
ax[1].hist(bgg['playingtime'].clip(upper=120), bins=24, color='#E21B3C'); ax[1].set_title('Durasi main (menit, dipotong 120)')
cats = bgg.filter(like='cat_').sum().sort_values(ascending=False).head(10)
ax[2].barh(cats.index.str.replace('cat_', ''), cats.values, color='#1368CE'); ax[2].invert_yaxis(); ax[2].set_title('10 kategori terbanyak')
plt.tight_layout(); plt.show()
bgg[['minplayers', 'maxplayers', 'playingtime', 'minage', 'average', 'bayes_average']].describe().round(2)
""")

md("""
## 3. RQ1: Model tren mingguan (ML Engineer)
**Pertanyaan:** bisa ga kita memprediksi minat minggu depan tiap game (dan arah naik/turunnya) dari data tren?
Target selisih (`minggu depan - minggu ini`), 2 baseline + 5 model, pilih di VALID, nilai sekali di TEST.
**Target mentor:** MAE >= 5% lebih baik dari baseline naif, akurasi arah > 55%, ROC-AUC arah > 0,55.
""")
code("""
import subprocess
print(subprocess.run([sys.executable, str(ROOT / 'scripts/train_model.py')], capture_output=True, text=True, cwd=ROOT).stdout)
rep = json.loads((ROOT / 'models/model_report.json').read_text())
for sig, r in rep['signals'].items():
    print(f"\\n=== {r['label']} | dipakai: {r['best_model']} | gain MAE test vs naif {r['test_mae_gain_vs_naive']:+.1%} | target: {r['targets']}")
    display(pd.DataFrame(r['results']))
""")
code("""
r = rep['signals']['wiki_log']
fi = pd.Series(r['feature_importance']).sort_values()
fi.plot.barh(color='#E21B3C', title=f"Permutation importance: {r['best_model']} (Wikipedia)"); plt.show()
""")
md("""
**Interpretasi.** Untuk sinyal Wikipedia, model dipilih dengan aturan yang ditetapkan sebelum lihat test: MAE valid terkecil
di antara model yang akurasi arahnya di valid >= 55% (ranking butuh arah, baseline naif ga bisa nebak arah).
Untuk Google Trends ID, ga ada model yang ngalahin baseline naif di valid (sinyal kecil/banyak nol), jadi produksi
pakai baseline naif. Ini dilaporin apa adanya sebagai keterbatasan data.
""")

md("""
## 4. RQ2: Model daya tarik / cold start (ML Engineer)
**Pertanyaan:** dari profil game (pemain, durasi, umur, kategori, mekanik), seberapa disukai game itu?
Dipakai buat game yang belum punya riwayat tren: 5 game library + game custom slot ke-6.
**Target mentor:** MAE >= 10% lebih baik dari baseline rata-rata, R² > 0,2.
""")
code("""
print(subprocess.run([sys.executable, str(ROOT / 'scripts/train_appeal_model.py')], capture_output=True, text=True, cwd=ROOT).stdout.split('\\n')[0])
ap = json.loads((ROOT / 'models/appeal_report.json').read_text())
print('Target:', ap['targets'])
display(pd.DataFrame(ap['results']))
print('Pembanding target bayes_average:'); display(pd.DataFrame(ap['results_bayes_average']))
pd.Series(ap['library_predictions'], name='prediksi rating').to_frame()
""")

md("""
## 5. Skor library (output ML -> app)
`skor = 0,65 x tren + 0,35 x daya tarik` (dinormalisasi di antara 5 game), lalu saat runtime dicampur request in-app
dengan bobot `w = n / (n + 50)` (maks 0,5). Log in-app mulai dari nol, jadi awalnya `w = 0`.
""")
code("""
print(subprocess.run([sys.executable, str(ROOT / 'scripts/score_library.py')], capture_output=True, text=True, cwd=ROOT).stdout)
pd.read_csv(ROOT / 'data/ml/game_scores.csv')
""")

md("""
## 6. Ground truth & backtest ranking (PM & QA)
Library cuma 5 game, jadi kualitas ranking diukur pakai **Precision@3** dan **Spearman** per minggu di periode test:
urutan momentum prediksi vs urutan momentum aktual. Pembanding: baseline naif (momentum minggu ini dianggap berlanjut)
dan acak (P@3 = 3/5 = 0,6).
""")
code("""
from core.ground_truth import backtest
bt = backtest(); bt
""")

md("""
## 7. GenAI: chain konten + agent (GenAI Engineer)
Tanpa API key, semua jalan di mode offline (ekstraktif + template), jadi demo tetap aman. Dengan key, urutan model:
Gemini 2.5 Flash -> Flash-Lite -> OpenAI gpt-4o-mini (batas harian) -> offline. Output LLM dipaksa ke skema Pydantic,
divalidasi lagi, dan di-cache TTL 30 menit.
""")
code("""
import os
for k in ['GEMINI_API_KEY', 'OPENAI_API_KEY', 'GITHUB_TOKEN', 'FIREBASE_DB_URL']: os.environ[k] = ''
from core.agent import sample_doc_for
from core.catalog import GAMES
from core.generator import generate_rounds
doc = sample_doc_for('literasi digital hoaks')
for g in GAMES:
    items, meta = generate_rounds(doc, g, 2, 'hoaks', use_llm=False)
    print(f"{g['name']:18s} [{meta['kind']}] -> {items}")
""")
code("""
from core.agent import AgentContext, chat
ctx = AgentContext(doc=doc, use_llm=False)
for msg in ['halo', 'Gathering kantor 25 orang, 20 menit, topik literasi digital', 'tolong buatin kode python']:
    answer, trace, engine = chat(ctx, [{'role': 'user', 'content': msg}])
    print(f'USER: {msg}\\nENGINE: {engine} | tools: {[t["tool"] for t in trace]}\\nAI: {answer[:300]}\\n')
""")

md("""
## 8. Kesimpulan & keterbatasan
- **Data:** 3 sumber asli, pipeline otomatis mingguan + 29 cek validasi; Google Trends lemah untuk keyword lokal yang kecil.
- **RQ1:** lihat tabel bagian 3 (target MAE, arah, ROC-AUC per sinyal). Data web mingguan mirip random walk, jadi keuntungan atas baseline naif kecil.
- **RQ2:** model daya tarik ngalahin baseline rata-rata dengan margin jelas (bagian 4); dipakai buat cold start game custom.
- **Ranking:** backtest Precision@3 & Spearman di bagian 6, dibandingin baseline naif & acak.
- **Keterbatasan / rencana lanjut (saran mentor):** sumber tren lokal Indonesia (mis. game arisan, tebak gambar) belum tertangkap
  BoardGameGeek/Google Trends; perlu sumber/API lokal tambahan. Log request in-app baru mulai, bobotnya naik otomatis seiring pemakaian.
""")

nb["cells"] = C
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = ROOT / "notebooks" / "capstone_analysis.ipynb"
out.parent.mkdir(exist_ok=True)
nbf.write(nb, out)
print("ditulis:", out)
