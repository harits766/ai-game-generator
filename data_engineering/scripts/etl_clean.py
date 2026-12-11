"""ETL: data/raw -> data/clean (+ reports/etl_report.json)

  games.csv          : katalog game library (flatten)
  wiki_weekly.csv    : pageviews harian -> mingguan (Senin-Minggu), cuma minggu lengkap 7 hari, dijumlah per game
  gtrends_weekly.csv : skala ulang antar-batch pakai keyword jangkar, buang minggu parsial
  bgg_games.csv      : BGG party games, tipe numerik, buang duplikat & data ga masuk akal
  bgg_analogs.csv    : game library -> id BGG analognya

Jalankan: python data_engineering/scripts/etl_clean.py
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _common import CLEAN, RAW, REPORTS, load_catalog, load_sources  # noqa: E402

report: dict = {}


def week_start(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s).dt.to_period("W-SUN").dt.start_time


def clean_games() -> pd.DataFrame:
    df = pd.DataFrame(load_catalog())
    for col in ("mechanics", "how_to_play", "props"):
        df[col] = df[col].apply("|".join)
    df["default_timers_s"] = df["default_timers_s"].apply(lambda d: json.dumps(d, ensure_ascii=False))
    df["bgg_profile"] = df["bgg_profile"].apply(lambda d: json.dumps(d, ensure_ascii=False))
    report["games"] = {"rows": len(df)}
    return df


def clean_wiki() -> pd.DataFrame:
    d = pd.read_csv(RAW / "wiki_daily.csv")
    r = {"raw_rows": len(d)}
    d = d.drop_duplicates(["date", "article"])
    d["views"] = pd.to_numeric(d["views"], errors="coerce")
    d = d[d["views"].notna() & (d["views"] >= 0)]
    # API Wikimedia ga ngirim hari dengan 0 view (artikel sepi) -> isi 0 di rentang tanggal yang ditarik
    d["date"] = pd.to_datetime(d["date"])
    rng = pd.date_range(d["date"].min(), d["date"].max(), freq="D")
    filled = []
    for (gid, art), x in d.groupby(["game_id", "article"]):
        x = x.set_index("date")["views"].reindex(rng, fill_value=0)
        filled.append(pd.DataFrame({"date": rng, "game_id": gid, "article": art, "views": x.values}))
    n_before = len(d)
    d = pd.concat(filled, ignore_index=True)
    r["zero_days_filled"] = len(d) - n_before
    d["week_start"] = week_start(d["date"])
    per_art = d.groupby(["game_id", "article", "week_start"]).agg(views=("views", "sum"), days=("views", "size")).reset_index()
    full = per_art[per_art["days"] == 7]
    r["incomplete_article_weeks_dropped"] = int((per_art["days"] < 7).sum())
    wk = full.groupby(["game_id", "week_start"]).agg(wiki_views=("views", "sum"), n_articles=("article", "nunique")).reset_index()
    # pastiin tiap minggu jumlah artikelnya sama (kalau 1 artikel bolong, minggu itu ga dibandingin apel-jeruk)
    expected = {s["game_id"]: len(s["wiki"]) for s in load_sources()["series"]}
    wk["articles_complete"] = wk["n_articles"] == wk["game_id"].map(expected)
    r["weeks_with_missing_article"] = int((~wk["articles_complete"]).sum())
    r["clean_rows"] = len(wk)
    report["wiki"] = r
    return wk.sort_values(["game_id", "week_start"]).reset_index(drop=True)


def clean_gtrends() -> pd.DataFrame:
    g = pd.read_csv(RAW / "gtrends_weekly.csv")
    r = {"raw_rows": len(g)}
    # Google Trends minggu mulai Minggu; geser +1 hari biar sejajar minggu Senin-Minggu Wikipedia
    g["week_start"] = week_start(pd.to_datetime(g["week_start"]) + pd.Timedelta(days=1))
    g["batch"] = g["batch"].astype(str)
    g["is_partial"] = g["is_partial"].astype(str).str.lower().isin(["true", "1"])
    r["partial_rows_dropped"] = int(g["is_partial"].sum())
    g = g[~g["is_partial"]].drop_duplicates(["week_start", "game_id"])
    # skala ulang: tiap batch dibagi rata-rata nilai jangkar di batch itu -> 100 = rata-rata minat "kahoot"
    factor = g.groupby("batch")["anchor_value"].transform("mean")
    g["interest_scaled"] = (g["interest"] / factor.replace(0, np.nan) * 100).round(3)
    g = g.rename(columns={"interest": "interest_raw"})
    r["clean_rows"] = len(g)
    report["gtrends"] = r
    return g[["week_start", "game_id", "keyword", "batch", "interest_raw", "anchor_value", "interest_scaled"]] \
        .sort_values(["game_id", "week_start"]).reset_index(drop=True)


def clean_bgg() -> tuple[pd.DataFrame, pd.DataFrame]:
    b = pd.read_csv(RAW / "bgg_party_games.csv")
    r = {"raw_rows": len(b)}
    b = b.drop_duplicates("id")
    num = ["yearpublished", "minplayers", "maxplayers", "playingtime", "minplaytime", "maxplaytime", "minage",
           "owned", "wishing", "users_rated", "average", "bayes_average", "rank"]
    for c in num:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    bad = (b["minplayers"] <= 0) | (b["maxplayers"] < b["minplayers"]) | (b["playingtime"] <= 0) | (b["playingtime"] > 600) | \
          (b["yearpublished"] < 1900) | b["average"].isna()
    r["implausible_dropped"] = int(bad.sum())
    b = b[~bad].copy()
    b["categories"] = b["categories"].fillna("")
    b["mechanics"] = b["mechanics"].fillna("")
    r["clean_rows"] = len(b)
    rows = []
    for s in load_sources()["series"]:
        for n in s["bgg_analogs"]:
            m = b[b["name"] == n]
            rows.append({"game_id": s["game_id"], "bgg_name": n, "bgg_id": int(m["id"].iloc[0]) if len(m) else None})
    an = pd.DataFrame(rows)
    r["analogs_unresolved"] = an.loc[an["bgg_id"].isna(), "bgg_name"].tolist()
    report["bgg"] = r
    return b, an


def main():
    CLEAN.mkdir(parents=True, exist_ok=True); REPORTS.mkdir(parents=True, exist_ok=True)
    clean_games().to_csv(CLEAN / "games.csv", index=False)
    clean_wiki().to_csv(CLEAN / "wiki_weekly.csv", index=False)
    clean_gtrends().to_csv(CLEAN / "gtrends_weekly.csv", index=False)
    b, an = clean_bgg()
    b.to_csv(CLEAN / "bgg_games.csv", index=False)
    an.to_csv(CLEAN / "bgg_analogs.csv", index=False)
    (REPORTS / "etl_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
