"""Tabel siap-olah dari data/clean -> data/features. Script ini CUMA nyiapin data (fitur + kolom target),
ga ngelatih model, ga bikin ranking/rekomendasi. Itu bagian ML Engineer & App Developer.

  trend_panel.csv     : 1 baris per (game, minggu): sinyal Wikipedia + Google Trends, lag, rolling, kolom target minggu depan, split waktu
  bgg_appeal.csv      : 1 baris per game BGG: fitur (pemain, durasi, umur, kategori/mekanik multi-hot) + kolom target rating
  game_profiles.csv   : game library dalam fitur yang SAMA dengan bgg_appeal (buat diskor model cold start); game custom ikut format ini
  feature_spec.json   : peran tiap kolom (id / fitur / target / jangan-dipakai), aturan split, versi skema

Jalankan: python data_engineering/scripts/build_features.py
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _common import CLEAN, FEAT, load_catalog, load_sources  # noqa: E402

SCHEMA_VERSION = "2.0"
SPLIT_VALID = "2026-05-04"   # train: minggu < tanggal ini
SPLIT_TEST = "2026-08-31"    # valid: < tanggal ini; test: sisanya (nambah tiap refresh)
LAGS = [1, 2, 3, 4]
TOP_TAGS = 30                # kategori & mekanik BGG terbanyak yang dijadiin kolom 0/1
MIN_BGG_RATINGS = 30         # game BGG dengan rating < 30 orang dibuang (rata-ratanya belum stabil)


def build_trend_panel() -> pd.DataFrame:
    w = pd.read_csv(CLEAN / "wiki_weekly.csv", parse_dates=["week_start"])
    g = pd.read_csv(CLEAN / "gtrends_weekly.csv", parse_dates=["week_start"])
    roles = {s["game_id"]: s["role"] for s in load_sources()["series"]}
    p = w[["game_id", "week_start", "wiki_views", "articles_complete"]].merge(
        g[["game_id", "week_start", "keyword", "interest_scaled"]].rename(columns={"interest_scaled": "gtrends"}),
        on=["game_id", "week_start"], how="outer")
    p["role"] = p["game_id"].map(roles)
    p = p.sort_values(["game_id", "week_start"]).reset_index(drop=True)
    p["wiki_log"] = np.log1p(p["wiki_views"])
    grp = p.groupby("game_id")
    for col in ("wiki_log", "gtrends"):
        for k in LAGS:
            p[f"{col}_lag{k}"] = grp[col].shift(k)
        p[f"{col}_roll4"] = grp[col].transform(lambda s: s.shift(1).rolling(4).mean())
        p[f"{col}_diff1"] = p[col] - p[f"{col}_lag1"]
        # target = nilai minggu DEPAN (dari baris berikutnya; minggu terakhir kosong)
        p[f"target_{col}_next"] = grp[col].shift(-1)
        up = (p[f"target_{col}_next"] > p[col]).astype("Int64")
        p[f"target_{col}_up_next"] = up.where(p[f"target_{col}_next"].notna())
    p["week_of_year"] = p["week_start"].dt.isocalendar().week.astype(int)
    p["month"] = p["week_start"].dt.month
    p["split"] = np.where(p["week_start"] < SPLIT_VALID, "train", np.where(p["week_start"] < SPLIT_TEST, "valid", "test"))
    num = p.select_dtypes("float").columns
    p[num] = p[num].round(4)
    return p


def tag_cols(series: pd.Series, prefix: str, vocab: list[str]) -> pd.DataFrame:
    sets = series.fillna("").str.split("|").apply(set)
    return pd.DataFrame({f"{prefix}{t.lower().replace(' ', '_').replace('/', '_')}": sets.apply(lambda s, t=t: int(t in s)) for t in vocab},
                        index=series.index)


def build_bgg():
    b = pd.read_csv(CLEAN / "bgg_games.csv")
    b = b[b["users_rated"] >= MIN_BGG_RATINGS].copy()
    cats = pd.Series([t for s in b["categories"].fillna("") for t in s.split("|") if t]).value_counts().head(TOP_TAGS).index.tolist()
    mechs = pd.Series([t for s in b["mechanics"].fillna("") for t in s.split("|") if t]).value_counts().head(TOP_TAGS).index.tolist()
    base = ["minplayers", "maxplayers", "playingtime", "minage"]
    feat = pd.concat([b[["id", "name", "yearpublished"] + base],
                      tag_cols(b["categories"], "cat_", cats), tag_cols(b["mechanics"], "mech_", mechs),
                      b[["users_rated", "average", "bayes_average"]]], axis=1)
    feat["log_users_rated"] = np.log1p(feat["users_rated"]).round(4)

    rows = []
    for g in load_catalog():
        pr = g["bgg_profile"]
        rows.append({"game_id": g["game_id"], "name": g["name"], **{k: pr[k] for k in base},
                     "categories": "|".join(pr["categories"]), "mechanics": "|".join(pr["mechanics"])})
    gp = pd.DataFrame(rows)
    gp = pd.concat([gp[["game_id", "name"] + base], tag_cols(gp["categories"], "cat_", cats),
                    tag_cols(gp["mechanics"], "mech_", mechs)], axis=1)
    return feat, gp, cats, mechs


def main():
    FEAT.mkdir(parents=True, exist_ok=True)
    panel = build_trend_panel()
    bgg, profiles, cats, mechs = build_bgg()
    panel.to_csv(FEAT / "trend_panel.csv", index=False)
    bgg.to_csv(FEAT / "bgg_appeal.csv", index=False)
    profiles.to_csv(FEAT / "game_profiles.csv", index=False)

    tag_feats = [c for c in bgg.columns if c.startswith(("cat_", "mech_"))]
    spec = {
        "schema_version": SCHEMA_VERSION,
        "trend_panel.csv": {
            "grain": "1 baris = 1 game x 1 minggu (Senin)",
            "id": ["game_id", "week_start", "keyword"],
            "categorical": ["game_id", "role"],
            "numeric": [f"{c}_lag{k}" for c in ("wiki_log", "gtrends") for k in LAGS] +
                       ["wiki_log_roll4", "gtrends_roll4", "wiki_log_diff1", "gtrends_diff1", "week_of_year", "month",
                        "wiki_log", "gtrends"],
            "target": ["target_wiki_log_next", "target_gtrends_next", "target_wiki_log_up_next", "target_gtrends_up_next"],
            "info_only": ["wiki_views", "articles_complete"],
            "split_column": "split",
            "split_rule": f"train < {SPLIT_VALID} <= valid < {SPLIT_TEST} <= test (week_start). Test nambah tiap refresh mingguan.",
            "notes": [
                "role=library: game yang bisa direkomendasikan; role=context: game pembanding, boleh dipakai buat training model tren.",
                "gtrends = interest_scaled (100 = rata-rata minat kahoot). Nilai 0 = volume di bawah ambang Google, bukan data hilang.",
                "Baris paling awal punya lag kosong (NaN) dan baris terakhir punya target kosong; filter sesuai kebutuhan.",
            ],
        },
        "bgg_appeal.csv": {
            "grain": f"1 baris = 1 game party di BoardGameGeek (users_rated >= {MIN_BGG_RATINGS})",
            "id": ["id", "name"],
            "numeric": ["minplayers", "maxplayers", "playingtime", "minage"] + tag_feats,
            "target": ["bayes_average", "average"],
            "do_not_use_as_feature": ["users_rated", "log_users_rated", "yearpublished"],
            "notes": ["users_rated / log_users_rated = popularitas; bisa jadi target alternatif atau bobot sampel, jangan jadi fitur buat prediksi rating."],
        },
        "game_profiles.csv": {
            "grain": "1 baris = 1 game library, kolom fitur sama persis dengan bgg_appeal.csv",
            "id": ["game_id", "name"],
            "numeric": ["minplayers", "maxplayers", "playingtime", "minage"] + tag_feats,
            "notes": ["Game custom (slot ke-6) dibikin dalam format bgg_profile yang sama di games_catalog.json, lalu diubah ke kolom ini."],
        },
        "bgg_tag_vocab": {"categories": cats, "mechanics": mechs},
    }
    (FEAT / "feature_spec.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False))
    print(f"trend_panel {panel.shape} split {panel['split'].value_counts().to_dict()} | bgg_appeal {bgg.shape} | game_profiles {profiles.shape}")


if __name__ == "__main__":
    main()
