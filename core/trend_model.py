"""Model tren mingguan (RQ1) dari data Data Engineering.

Input : data_engineering/data/features/trend_panel.csv (1 baris = 1 game x 1 minggu).
Target: nilai minggu depan untuk dua sinyal real:
        - wiki_log  = log(1 + Wikipedia pageviews)  (proksi minat global)
        - gtrends   = Google Trends Indonesia, skala 100 = rata-rata minat "kahoot"
Model belajar SELISIH (target - nilai minggu ini), lalu prediksi = nilai minggu ini + selisih.
Split waktu dikunci oleh Data Engineer (kolom `split`): train < 4 Mei 2026 <= valid < 31 Agu 2026 <= test.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .config import ROOT

DE_DIR = ROOT / "data_engineering"
FEATURES_DIR = DE_DIR / "data" / "features"
PANEL_PATH = FEATURES_DIR / "trend_panel.csv"
SPEC_PATH = FEATURES_DIR / "feature_spec.json"

SIGNALS = {
    "wiki_log": {"target": "target_wiki_log_next", "up": "target_wiki_log_up_next",
                 "roll": "wiki_log_roll4", "label": "Wikipedia (log views)"},
    "gtrends": {"target": "target_gtrends_next", "up": "target_gtrends_up_next",
                "roll": "gtrends_roll4", "label": "Google Trends ID"},
}


def feature_spec() -> dict:
    return json.loads(SPEC_PATH.read_text())


def feature_cols() -> list[str]:
    """Kolom fitur numerik dari kontrak data (feature_spec.json) + flag role."""
    return list(feature_spec()["trend_panel.csv"]["numeric"]) + ["is_library"]


def load_panel() -> pd.DataFrame:
    p = pd.read_csv(PANEL_PATH, parse_dates=["week_start"])
    p["is_library"] = (p["role"] == "library").astype(int)
    return p.sort_values(["game_id", "week_start"]).reset_index(drop=True)


def training_frame(panel: pd.DataFrame, signal: str) -> pd.DataFrame:
    """Baris yang lag-nya lengkap dan target-nya ada (anti-bocor: lag cuma minggu lalu)."""
    t = SIGNALS[signal]["target"]
    need = [c for c in feature_cols() if c.endswith("lag4")] + [t]
    d = panel.dropna(subset=need).copy()
    d["delta"] = d[t] - d[signal]
    return d


def latest_rows(panel: pd.DataFrame) -> pd.DataFrame:
    """Minggu terakhir tiap game (target belum ada): dasar prediksi minggu depan."""
    last = panel.groupby("game_id")["week_start"].transform("max")
    return panel[panel["week_start"] == last].copy()


def X(df: pd.DataFrame) -> pd.DataFrame:
    return df[feature_cols()].fillna(0.0)
