"""Jalanin pipeline data: tarik data -> ETL -> tabel fitur -> validasi.

    python data_engineering/run_pipeline.py               # lengkap (butuh internet)
    python data_engineering/run_pipeline.py --skip-fetch  # olah ulang dari data/raw yang udah ada

Kalau Google Trends lagi diblokir (exit 2), pipeline lanjut pakai file gtrends lama.
BGG cuma diunduh kalau file-nya belum ada (dataset statis).
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "data" / "raw"


def run(script, *args, ok_codes=(0,)):
    print(f"\n=== {script} ===", flush=True)
    r = subprocess.run([sys.executable, str(HERE / "scripts" / script), *args])
    if r.returncode not in ok_codes:
        sys.exit(r.returncode)
    return r.returncode


run("render_catalog_md.py")
if "--skip-fetch" not in sys.argv:
    run("fetch_wiki.py")
    code = run("fetch_gtrends.py", ok_codes=(0, 2))
    if code == 2 and not (RAW / "gtrends_weekly.csv").exists():
        sys.exit("Google Trends diblokir dan belum ada file lama.")
    if not (RAW / "bgg_party_games.csv").exists():
        run("fetch_bgg.py")
run("etl_clean.py")
run("build_features.py")
run("validate.py")
print("\nPipeline selesai ✅")
# rerun 1796651783
