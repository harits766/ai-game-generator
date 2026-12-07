"""Cek kualitas data clean + features. Exit 1 kalau ada cek WAJIB yang gagal (peringatan ga bikin gagal).
Hasil juga disimpan ke reports/validation_report.json.

Jalankan: python data_engineering/scripts/validate.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _common import CLEAN, FEAT, REPORTS, load_catalog, load_sources  # noqa: E402

results: list[dict] = []


def check(name: str, ok: bool, detail: str = "", level: str = "wajib"):
    results.append({"cek": name, "lolos": bool(ok), "level": level, "detail": detail if not ok else ""})


def main():
    games = pd.read_csv(CLEAN / "games.csv")
    wiki = pd.read_csv(CLEAN / "wiki_weekly.csv", parse_dates=["week_start"])
    gt = pd.read_csv(CLEAN / "gtrends_weekly.csv", parse_dates=["week_start"])
    bgg = pd.read_csv(CLEAN / "bgg_games.csv")
    an = pd.read_csv(CLEAN / "bgg_analogs.csv")
    panel = pd.read_csv(FEAT / "trend_panel.csv", parse_dates=["week_start"])
    appeal = pd.read_csv(FEAT / "bgg_appeal.csv")
    prof = pd.read_csv(FEAT / "game_profiles.csv")
    spec = json.loads((FEAT / "feature_spec.json").read_text())
    series = load_sources()["series"]
    lib = [s["game_id"] for s in series if s["role"] == "library"]

    # katalog
    check("katalog: game_id unik", games["game_id"].is_unique)
    check("katalog: semua game library ada di sources.json", set(games["game_id"]) == set(lib), f"{set(games['game_id']) ^ set(lib)}")
    check("katalog: players_min <= ideal_min <= ideal_max <= players_max",
          ((games.players_min <= games.players_ideal_min) & (games.players_ideal_min <= games.players_ideal_max)
           & (games.players_ideal_max <= games.players_max)).all())
    # wikipedia
    check("wiki: (game, minggu) unik", not wiki.duplicated(["game_id", "week_start"]).any())
    check("wiki: views >= 0", (wiki["wiki_views"] >= 0).all())
    check("wiki: semua minggu hari Senin", (wiki["week_start"].dt.weekday == 0).all())
    n_weeks = wiki["week_start"].nunique()
    for gid in lib:
        cov = wiki.loc[wiki.game_id == gid, "week_start"].nunique() / n_weeks
        check(f"wiki: cakupan minggu {gid} >= 90%", cov >= 0.9, f"{cov:.0%}")
    miss = wiki.loc[~wiki["articles_complete"].astype(bool), "game_id"].value_counts().to_dict()
    check("wiki: tiap minggu semua artikel lengkap", not miss, str(miss), level="peringatan")
    # google trends
    check("gtrends: (game, minggu) unik", not gt.duplicated(["game_id", "week_start"]).any())
    check("gtrends: interest_raw 0..100", gt["interest_raw"].between(0, 100).all())
    got = set(gt["game_id"])
    check("gtrends: semua game library ada datanya", set(lib) <= got, f"kurang: {set(lib) - got}")
    zero = gt.groupby("game_id")["interest_raw"].apply(lambda s: (s == 0).mean())
    sparse = zero[zero > 0.5].round(2).to_dict()
    check("gtrends: keyword ga kebanyakan nol (>50% minggu)", not sparse, str(sparse), level="peringatan")
    # kesegaran data
    today = pd.Timestamp(datetime.now(timezone.utc).date())
    lag_w = (today - wiki["week_start"].max()).days
    lag_g = (today - gt["week_start"].max()).days
    check("segar: minggu wiki terakhir <= 14 hari lalu", lag_w <= 14, f"{lag_w} hari", level="peringatan")
    check("segar: minggu gtrends terakhir <= 14 hari lalu", lag_g <= 14, f"{lag_g} hari", level="peringatan")
    # bgg
    check("bgg: id unik", bgg["id"].is_unique)
    check("bgg: average 1..10", bgg["average"].between(1, 10).all())
    check("bgg: semua analog ketemu", an["bgg_id"].notna().all(), str(an.loc[an.bgg_id.isna(), "bgg_name"].tolist()))
    # features
    check("panel: (game, minggu) unik", not panel.duplicated(["game_id", "week_start"]).any())
    sp = spec["trend_panel.csv"]
    missing = [c for c in sp["numeric"] + sp["target"] + sp["categorical"] if c not in panel.columns]
    check("panel: kolom di feature_spec ada semua", not missing, str(missing))
    check("panel: target bukan fitur", not set(sp["numeric"]) & set(sp["target"]))
    s = panel.groupby("split")["week_start"]
    check("panel: split urut waktu", set(panel.split) >= {"train", "valid"} and s.max()["train"] < s.min()["valid"]
          and ("test" not in s.groups or s.max()["valid"] < s.min()["test"]))
    feat_cols = [c for c in spec["bgg_appeal.csv"]["numeric"]]
    check("bgg_appeal & game_profiles kolom fitur sama", set(feat_cols) <= set(prof.columns) and set(feat_cols) <= set(appeal.columns))
    check("bgg_appeal: fitur ga ada NaN", appeal[feat_cols].notna().all().all())
    check("game_profiles: 1 baris per game library", sorted(prof["game_id"]) == sorted(lib))
    check("katalog: tiap game punya bgg_profile", all("bgg_profile" in g for g in load_catalog()))

    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "validation_report.json").write_text(json.dumps(
        {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "results": results}, indent=2, ensure_ascii=False))
    w = max(len(r["cek"]) for r in results)
    for r in results:
        mark = "✅" if r["lolos"] else ("❌" if r["level"] == "wajib" else "⚠️ ")
        print(f"{mark} {r['cek'].ljust(w)} {r['detail']}")
    fail = [r for r in results if not r["lolos"] and r["level"] == "wajib"]
    warn = [r for r in results if not r["lolos"] and r["level"] != "wajib"]
    print(f"\n{len(results) - len(fail) - len(warn)}/{len(results)} lolos, {len(warn)} peringatan, {len(fail)} gagal")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
