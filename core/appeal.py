"""Model daya tarik / cold start (RQ2) dari data BoardGameGeek hasil Data Engineering.

Input : data_engineering/data/features/bgg_appeal.csv (4.312 game party BGG, fitur pemain, durasi,
        umur, kategori, mekanik) -> target rating rata-rata (`average`, juga dilaporkan `bayes_average`).
Skor  : game_profiles.csv (5 game library, kolom fitur sama persis) + game custom slot ke-6
        (profil diturunkan dari game dasar + jumlah pemain/durasi custom).
"""
from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd

from .config import MODELS_DIR, ROOT

FEATURES_DIR = ROOT / "data_engineering" / "data" / "features"
BGG_PATH = FEATURES_DIR / "bgg_appeal.csv"
PROFILES_PATH = FEATURES_DIR / "game_profiles.csv"
SPEC_PATH = FEATURES_DIR / "feature_spec.json"
APPEAL_PATH = MODELS_DIR / "appeal_model.joblib"
APPEAL_REPORT = MODELS_DIR / "appeal_report.json"
TARGET = "average"


def feature_cols() -> list[str]:
    spec = json.loads(SPEC_PATH.read_text())["bgg_appeal.csv"]
    bad = set(spec.get("do_not_use_as_feature", [])) | set(spec.get("target", []))
    return [c for c in spec["numeric"] if c not in bad]


def load_bgg() -> pd.DataFrame:
    d = pd.read_csv(BGG_PATH)
    return d[d["bayes_average"] > 0].reset_index(drop=True)


def load_profiles() -> pd.DataFrame:
    return pd.read_csv(PROFILES_PATH)


_bundle = None


def _load():
    global _bundle
    if _bundle is None:
        _bundle = joblib.load(APPEAL_PATH)
    return _bundle


def custom_profile(spec: dict) -> pd.DataFrame:
    """Profil game custom = profil game dasarnya, ditimpa jumlah pemain & durasi custom."""
    prof = load_profiles().set_index("game_id")
    base = spec.get("base_game") if spec.get("base_game") in prof.index else prof.index[0]
    row = prof.loc[[base]].copy()
    if spec.get("max_players"):
        row["maxplayers"] = int(spec["max_players"])
    if spec.get("rounds") and spec.get("seconds_per_round"):
        row["playingtime"] = max(5, int(int(spec["rounds"]) * (int(spec["seconds_per_round"]) + 15) / 60))
    return row.reset_index()


def predict_rating(df: pd.DataFrame) -> np.ndarray:
    b = _load()
    return b["model"].predict(df[b["features"]].fillna(0))


def appeal_score(game: dict) -> float:
    """Prediksi rating (skala BGG 1-10) game library / custom. 0 kalau model belum ada."""
    try:
        if game.get("custom"):
            return float(predict_rating(custom_profile(game))[0])
        prof = load_profiles()
        row = prof[prof["game_id"] == game.get("id", game.get("game_id"))]
        return float(predict_rating(row)[0]) if len(row) else 0.0
    except Exception:
        return 0.0
