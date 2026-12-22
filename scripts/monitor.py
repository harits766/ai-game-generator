"""Latih, evaluasi, dan pantau model minat mingguan -> web/jeroan/monitor.json.

Dibaca dua halaman: web/jeroan/ (umum) dan Admin di studio. Dijalanin otomatis sama scripts/menu_trend.py tiap Senin
(GitHub Actions), setelah data Wikipedia terbaru ditarik.

    python scripts/monitor.py        # hitung ulang dari CSV yang ada, tanpa ngubah urutan menu
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import forecast  # noqa: E402
from core.catalog import MENU_GAMES  # noqa: E402

WEEKLY = ROOT / "data_engineering" / "data" / "menu" / "wiki_weekly.csv"
OUT = ROOT / "web" / "jeroan" / "monitor.json"


def run(weekly: pd.DataFrame) -> dict:
    d = forecast.build_features(weekly)
    bt = forecast.backtest(d)
    ev = forecast.evaluate(bt)
    drift = forecast.data_drift(d)
    model = forecast.model_drift(bt, ev["champion"])
    alarms = sum(r["status"] == "drift" for r in drift)
    wide = weekly.pivot_table(index="week", columns="article", values="views", aggfunc="sum").sort_index()
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "Wikipedia pageviews (CC0)",
        "data": {"from": wide.index[0], "to": wide.index[-1], "weeks": len(wide), "rows": len(weekly),
                 "articles": wide.shape[1], "training_rows": int(d["target"].notna().sum()), "features": len(forecast.FEATURES)},
        "evaluation": ev,
        # 1 fitur dari 8 gampang kelewat batas kebetulan, jadi alarm datanya baru nyala kalau minimal 2
        "data_drift": {"status": "drift" if alarms >= 2 else "pantau" if alarms else "aman",
                       "window_weeks": forecast.WINDOW, "features": drift},
        "model_drift": model,
        "in_use": model["status"] != "drift" and ev["gain_select"] > 0 and ev["gain_test"] > 0,
        "next_week": forecast.predict_next(d, ev["champion"]),
        "weeks": list(wide.index),
        "series": [{"name": g["name"], "views": [int(v) for v in wide[g["wiki"]].fillna(0).sum(axis=1)]}
                   for g in MENU_GAMES if g["wiki"]],
    }


def save(report: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    r = run(pd.read_csv(WEEKLY))
    save(r)
    print(f"model {r['evaluation']['champion']}: {r['evaluation']['gain_test']:+.1%} vs naif · data {r['data_drift']['status']}"
          f" · model {r['model_drift']['status']} · dipakai di menu: {r['in_use']}")
