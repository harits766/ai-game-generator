"""Bikin notebooks/eda.ipynb (tanpa output). Jalanin notebook-nya manual di Jupyter/VS Code/Colab."""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
    md("# EDA Data — AI Game Generator\n\nProfil data hasil pipeline Data Engineer: cakupan, nilai kosong, distribusi, dan hubungan antar sumber. "
       "Notebook ini cuma eksplorasi data, bukan model atau rekomendasi.\n\nJalanin dari root repo setelah `python data_engineering/run_pipeline.py`."),
    code("import json\nfrom pathlib import Path\nimport pandas as pd\nimport matplotlib.pyplot as plt\n\n"
         "D = Path('data_engineering/data') if Path('data_engineering').exists() else Path('../data')\n"
         "wiki = pd.read_csv(D/'clean/wiki_weekly.csv', parse_dates=['week_start'])\n"
         "gt = pd.read_csv(D/'clean/gtrends_weekly.csv', parse_dates=['week_start'])\n"
         "bgg = pd.read_csv(D/'clean/bgg_games.csv')\n"
         "panel = pd.read_csv(D/'features/trend_panel.csv', parse_dates=['week_start'])\n"
         "appeal = pd.read_csv(D/'features/bgg_appeal.csv')"),
    md("## 1. Ukuran & rentang waktu"),
    code("pd.DataFrame({\n"
         "    'baris': [len(wiki), len(gt), len(bgg), len(panel), len(appeal)],\n"
         "    'mulai': [wiki.week_start.min(), gt.week_start.min(), None, panel.week_start.min(), None],\n"
         "    'akhir': [wiki.week_start.max(), gt.week_start.max(), None, panel.week_start.max(), None],\n"
         "}, index=['wiki_weekly', 'gtrends_weekly', 'bgg_games', 'trend_panel', 'bgg_appeal'])"),
    md("## 2. Cakupan minggu per seri"),
    code("cov = pd.DataFrame({\n"
         "    'minggu_wiki': wiki.groupby('game_id').week_start.nunique(),\n"
         "    'minggu_gtrends': gt.groupby('game_id').week_start.nunique(),\n"
         "    'porsi_gtrends_nol': gt.groupby('game_id').interest_raw.apply(lambda s: (s == 0).mean()).round(2),\n"
         "})\ncov"),
    md("## 3. Nilai kosong di trend_panel"),
    code("panel.isna().mean().round(3).sort_values(ascending=False).head(15)"),
    md("## 4. Deret waktu per sumber"),
    code("fig, ax = plt.subplots(2, 1, figsize=(12, 8), sharex=True)\n"
         "for gid, g in panel.groupby('game_id'):\n"
         "    ax[0].plot(g.week_start, g.wiki_log, label=gid)\n"
         "    ax[1].plot(g.week_start, g.gtrends, label=gid)\n"
         "ax[0].set_title('Wikipedia pageviews mingguan (log1p)'); ax[1].set_title('Google Trends ID (diskalakan ke jangkar)')\n"
         "ax[0].legend(ncol=5, fontsize=8); plt.tight_layout()"),
    md("## 5. Hubungan Wikipedia vs Google Trends per seri"),
    code("panel.groupby('game_id')[['wiki_log', 'gtrends']].corr().xs('gtrends', level=1)['wiki_log'].round(2)"),
    md("## 6. Autokorelasi (seberapa mirip minggu ini dengan minggu lalu)"),
    code("pd.DataFrame({c: panel.groupby('game_id')[c].apply(lambda s: s.autocorr(1)).round(2) for c in ['wiki_log', 'gtrends']})"),
    md("## 7. BoardGameGeek: distribusi"),
    code("fig, ax = plt.subplots(1, 3, figsize=(14, 3.5))\n"
         "appeal.bayes_average.hist(bins=40, ax=ax[0]); ax[0].set_title('bayes_average')\n"
         "appeal.playingtime.clip(upper=180).hist(bins=36, ax=ax[1]); ax[1].set_title('playingtime (menit, clip 180)')\n"
         "appeal.maxplayers.clip(upper=30).hist(bins=30, ax=ax[2]); ax[2].set_title('maxplayers (clip 30)')\n"
         "plt.tight_layout()"),
    code("tags = [c for c in appeal.columns if c.startswith(('cat_', 'mech_'))]\n"
         "appeal[tags].mean().sort_values(ascending=False).round(3).head(20)"),
    md("## 8. Catatan kualitas\n\nLihat juga `data_engineering/reports/etl_report.json` dan `validation_report.json`."),
    code("json.loads(Path(D.parent/'reports/validation_report.json').read_text())['results']"),
]
nb = nbf.v4.new_notebook(); nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
(ROOT / "notebooks").mkdir(exist_ok=True)
nbf.write(nb, ROOT / "notebooks" / "eda.ipynb")
print("notebooks/eda.ipynb ok")
