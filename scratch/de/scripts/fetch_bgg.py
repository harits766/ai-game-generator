"""Unduh dataset BoardGameGeek (TidyTuesday 2022-01-25) -> data/raw/bgg_party_games.csv

Cuma game dengan kategori party/trivia/deduksi/bluffing/kata/humor (buat model daya tarik / cold start).
Dataset ini statis (snapshot 2022), jadi cukup ditarik sekali; workflow mingguan ga ngulang.
Jalankan: python data_engineering/scripts/fetch_bgg.py [folder_lokal_berisi_details.csv_ratings.csv]
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _common import RAW  # noqa: E402

BASE = "https://raw.githubusercontent.com/rfordatascience/tidytuesday/master/data/2022/2022-01-25/"
PARTY = {"Party Game", "Trivia", "Deduction", "Bluffing", "Word Game", "Humor"}


def _list(x):
    try:
        return ast.literal_eval(x) if isinstance(x, str) else []
    except (ValueError, SyntaxError):
        return []


def main(local: str | None = None):
    def load(name):
        if local:
            return pd.read_csv(Path(local) / f"{name}.csv")
        r = requests.get(BASE + f"{name}.csv", timeout=180); r.raise_for_status()
        return pd.read_csv(io.StringIO(r.text))
    det, rat = load("details"), load("ratings")
    det["categories"] = det["boardgamecategory"].map(_list)
    det["mechanics"] = det["boardgamemechanic"].map(_list)
    det = det[det["categories"].map(lambda c: bool(PARTY & set(c)))]
    df = det.merge(rat[["id", "users_rated", "average", "bayes_average", "rank"]], on="id", how="left")
    df = df.rename(columns={"primary": "name"})
    df["categories"] = df["categories"].map("|".join)
    df["mechanics"] = df["mechanics"].map("|".join)
    cols = ["id", "name", "yearpublished", "minplayers", "maxplayers", "playingtime", "minplaytime", "maxplaytime",
            "minage", "categories", "mechanics", "owned", "wishing", "users_rated", "average", "bayes_average", "rank"]
    RAW.mkdir(parents=True, exist_ok=True)
    df[cols].to_csv(RAW / "bgg_party_games.csv", index=False)
    print(f"bgg: {len(df):,} game party")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
