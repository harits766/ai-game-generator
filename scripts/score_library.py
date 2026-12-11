"""Skor library 5 game (output ML -> game_scores.csv, dibaca app & agent).

skor_dasar = 0,65 x tren + 0,35 x daya_tarik, semua dinormalisasi 0-1 di antara 5 game library.
  tren       = 0,40 momentum Wikipedia (prediksi minggu depan - rata-rata 4 minggu, model RQ1)
             + 0,30 momentum Google Trends ID (minggu ini vs rata-rata 4 minggu)
             + 0,30 level minat Wikipedia minggu ini
  daya_tarik = prediksi rating BGG dari profil game (model RQ2)
Request in-app ditambahkan saat runtime di core/library.py (bobotnya mulai 0).

    python scripts/score_library.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.appeal import predict_rating, load_profiles  # noqa: E402
from core.config import GAME_SCORES, MODEL_PATH  # noqa: E402
from core.trend_model import X, latest_rows, load_panel  # noqa: E402

W_TREND, W_APPEAL = 0.65, 0.35


def minmax(s: pd.Series) -> pd.Series:
    s = s.astype(float).fillna(0.0)
    rng = s.max() - s.min()
    return (s - s.min()) / rng if rng > 0 else pd.Series(0.5, index=s.index)


def predict_next(cur: pd.DataFrame) -> pd.DataFrame:
    b = joblib.load(MODEL_PATH)
    out = cur.copy()
    for sig, m in b["models"].items():
        delta = m.predict(X(out)) if m is not None else np.zeros(len(out))
        out[f"pred_{sig}_next"] = out[sig] + delta
    return out


def build_scores(panel: pd.DataFrame | None = None) -> pd.DataFrame:
    panel = load_panel() if panel is None else panel
    cur = predict_next(latest_rows(panel))
    cur = cur[cur["role"] == "library"].copy()
    cur["wiki_momentum"] = cur["pred_wiki_log_next"] - cur["wiki_log_roll4"]
    cur["gtrends_momentum"] = (cur["gtrends"] - cur["gtrends_roll4"]) / (cur["gtrends_roll4"].abs() + 1.0)
    prof = load_profiles()
    appeal = dict(zip(prof["game_id"], predict_rating(prof)))
    cur["appeal_pred"] = cur["game_id"].map(appeal)
    cur["trend_score"] = (0.40 * minmax(cur["wiki_momentum"]) + 0.30 * minmax(cur["gtrends_momentum"])
                          + 0.30 * minmax(cur["wiki_log"]))
    cur["appeal_score"] = minmax(cur["appeal_pred"])
    cur["base_score"] = W_TREND * cur["trend_score"] + W_APPEAL * cur["appeal_score"]
    cur = cur.sort_values("base_score", ascending=False)
    cur["rank"] = range(1, len(cur) + 1)
    cols = ["rank", "game_id", "week_start", "wiki_views", "wiki_log", "pred_wiki_log_next", "wiki_momentum",
            "gtrends", "pred_gtrends_next", "gtrends_momentum", "appeal_pred", "trend_score", "appeal_score",
            "base_score"]
    cur["week_start"] = cur["week_start"].dt.strftime("%Y-%m-%d")
    return cur[cols].round(4).reset_index(drop=True)


def main() -> pd.DataFrame:
    s = build_scores()
    GAME_SCORES.parent.mkdir(parents=True, exist_ok=True)
    s.to_csv(GAME_SCORES, index=False)
    print(s[["rank", "game_id", "trend_score", "appeal_score", "base_score"]].to_string(index=False))
    return s


if __name__ == "__main__":
    main()
