"""Urutan menu 15 game dari data trend -> data/ml/menu_trend.json (API) + web/js/trend.js (arena).

Cuma pakai pageviews Wikipedia, karena menu ini dipakai di produk berbayar: data BoardGameGeek dilarang buat
komersial, dan Google Trends di repo ini diambil lewat jalur ga resmi (pytrends).

    python scripts/menu_trend.py            # hitung ulang dari CSV yang ada
    python scripts/menu_trend.py --fetch    # tarik data terbaru dulu (butuh internet)

Skor = 0,5 x level (median 4 minggu terakhir) + 0,5 x momentum (dibanding median 13 minggu sebelumnya), dua-duanya
log dan dinormalisasi 0-1. Median dipakai biar lonjakan 1 minggu ga ngacak urutan.

"4 minggu terakhir" = 3 minggu terakhir + prediksi minggu depan (scripts/monitor.py), jadi menunya setengah langkah lebih
cepat dari datanya. Kalau modelnya lagi drift atau kalah dari baseline, prediksinya ga dipakai: balik ke 4 minggu asli.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "data_engineering" / "scripts")]
from core.catalog import MENU_GAMES  # noqa: E402
from core.config import MENU_TREND  # noqa: E402

WEEKLY = ROOT / "data_engineering" / "data" / "menu" / "wiki_weekly.csv"
WEB = ROOT / "web" / "js" / "trend.js"
EXAMPLES = ROOT / "web" / "jeroan" / "rekomendasi.json"
SCENARIOS = {            # contoh hitungan di halaman jeroan, dihitung ulang tiap minggu pakai kode rekomendasi yang asli
    "Kajian, 20 orang, 30 menit, bawa materi": {"players": 20, "duration_min": 30, "event_type": "kajian", "has_material": True},
    "Kumpul keluarga, 6 orang, 20 menit": {"players": 6, "duration_min": 20, "event_type": "keluarga"},
    "Acara kantor, 40 orang, 15 menit": {"players": 40, "duration_min": 15, "event_type": "kantor"},
}
STEADY = 0.10            # berubah di bawah 10% = "stabil"


def fetch() -> None:
    """Tarik semua artikel. Satu aja gagal -> berhenti, file lama ga ditimpa (daripada urutannya ngaco)."""
    from fetch_wiki import fetch as pull
    today = datetime.now(timezone.utc).date()
    end = today - timedelta(days=today.weekday() + 1)      # Minggu terakhir yang udah lengkap
    rows = []
    for art in sorted({a for g in MENU_GAMES for a in g["wiki"] or []}):
        proj, name = art.split(":", 1)
        rows += [{"date": it["timestamp"][:8], "article": art, "views": it["views"]} for it in pull(proj, name, end)]
        time.sleep(1)
    d = pd.DataFrame(rows)
    day = pd.to_datetime(d["date"])
    d["week"] = (day - pd.to_timedelta(day.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    WEEKLY.parent.mkdir(parents=True, exist_ok=True)
    d.groupby(["week", "article"], as_index=False)["views"].sum().to_csv(WEEKLY, index=False)


def build(weekly: pd.DataFrame, pred: dict[str, float] | None = None) -> dict:
    w = weekly.pivot_table(index="week", columns="article", values="views", aggfunc="sum").sort_index().fillna(0)
    rows = []
    for g in MENU_GAMES:
        if not g["wiki"]:
            continue
        v = w[g["wiki"]].sum(axis=1)
        actual, before = v.iloc[-4:].median(), v.iloc[-17:-4].median()
        now = np.median([*v.iloc[-3:], sum(pred[a] for a in g["wiki"])]) if pred else actual
        rows.append({"id": g["id"], "engine": g["engine"], "views": int(actual), "level": np.log1p(now),
                     "change": float((now + 1) / (before + 1) - 1)})
    d = pd.DataFrame(rows)
    norm = lambda s: (s - s.min()) / (s.max() - s.min()) if s.max() > s.min() else s * 0 + 0.5  # noqa: E731
    d["score"] = 0.5 * norm(d["level"]) + 0.5 * norm(np.log1p(d["change"]))
    d = d.sort_values(["score", "id"], ascending=[False, True], kind="stable").reset_index(drop=True)
    ranked = [{"rank": i + 1, "id": r.id, "engine": r.engine, "score": round(r.score, 3), "views": r.views,
               "change": round(r.change, 3), "dir": "naik" if r.change > STEADY else "turun" if r.change < -STEADY else "stabil"}
              for i, r in enumerate(d.itertuples())]
    return {"week": w.index[-1], "source": "Wikipedia pageviews (CC0)", "ranked": ranked,
            "picks": [g["engine"] for g in MENU_GAMES if not g["wiki"]]}


def examples(week: str) -> dict:
    """Hitungan skor tiap game buat beberapa acara contoh, tanpa penilaian pemain."""
    from core import library
    library._cache.clear()               # urutan trennya barusan ditulis ulang
    out = []
    for name, need in SCENARIOS.items():
        recs = library.recommend_menu(need)
        kept = {r["game_id"] for r in recs}
        out.append({"name": name, "need": need,
                    "games": [{k: r[k] for k in ("name", "score", "trend_score", "fit", "factors")} for r in recs],
                    "dropped": [{"name": g["name"], "min": g["min_players"], "max": g["max_players"]}
                                for g in MENU_GAMES if g["id"] not in kept]})
    return {"week": week, "trend_weight": library.TREND_WEIGHT, "fit_weight": library.FIT_WEIGHT, "fit_max": library.FIT_MAX,
            "rating_max": library.RATING_MAX, "scenarios": out}


def main() -> None:
    if "--fetch" in sys.argv:
        fetch()
    from scripts import monitor
    weekly = pd.read_csv(WEEKLY)
    report = monitor.run(weekly)
    monitor.save(report)
    t = build(weekly, report["next_week"] if report["in_use"] else None)
    MENU_TREND.write_text(json.dumps(t, indent=1) + "\n")
    web = {"week": t["week"], "ranked": [{k: r[k] for k in ("rank", "engine", "dir")} for r in t["ranked"]], "picks": t["picks"]}
    WEB.write_text("// Dibuat otomatis oleh scripts/menu_trend.py, jangan diedit manual.\n"
                   f"export const TREND = {json.dumps(web, indent=1)};\n")
    EXAMPLES.write_text(json.dumps(examples(t["week"]), ensure_ascii=False, separators=(",", ":")) + "\n")
    for r in t["ranked"]:
        print(f"{r['rank']:>2} {r['id']:<18} {r['score']:.3f} {r['views']:>6}/minggu {r['change']:+.0%} {r['dir']}")


if __name__ == "__main__":
    main()
