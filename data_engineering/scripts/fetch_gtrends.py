"""Tarik Google Trends (geo=ID, mingguan) per keyword di catalog/sources.json -> data/raw/gtrends_weekly.csv

Google Trends ngasih indeks 0-100 yang RELATIF dalam satu request. Biar antar-keyword bisa dibandingin,
tiap request = maks 4 keyword + 1 keyword jangkar ("kahoot"). Nilai jangkar ikut disimpan (anchor_value)
supaya bisa diskalakan ulang di ETL. Sedikit request juga ngurangin kena limit (HTTP 429).
Jalankan: python data_engineering/scripts/fetch_gtrends.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone

import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _common import RAW, REPORTS, START, load_sources  # noqa: E402


def main():
    from pytrends.request import TrendReq
    RAW.mkdir(parents=True, exist_ok=True); REPORTS.mkdir(parents=True, exist_ok=True)
    src = load_sources()
    anchor = src["anchor_gtrends"]
    end = datetime.now(timezone.utc).date() - timedelta(days=1)
    items = [(s["game_id"], s["gtrends"]) for s in src["series"] if s.get("gtrends") and s["gtrends"] != anchor]
    anchor_gid = next(s["game_id"] for s in src["series"] if s.get("gtrends") == anchor)
    batches = [items[i:i + 4] for i in range(0, len(items), 4)]
    py = TrendReq(hl="id-ID", tz=420, timeout=(10, 30))
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d")
    rows, log, anchor_done = [], {}, False

    def pull(bi, b):
        nonlocal anchor_done
        kws = [k for _, k in b]
        py.build_payload(kws + [anchor], timeframe=f"{START} {end}", geo="ID")
        df = py.interest_over_time()
        if df.empty:
            raise ValueError("kosong")
        bid = f"{run_id}-{bi}"
        for t, x in df.iterrows():
            wk = pd.Timestamp(t).date().isoformat()
            part = bool(x.get("isPartial", False))
            for g, k in b:
                rows.append({"week_start": wk, "game_id": g, "keyword": k, "batch": bid,
                             "interest": float(x[k]), "anchor_value": float(x[anchor]), "is_partial": part})
            if not anchor_done:  # seri jangkar cukup disimpan dari batch pertama yang sukses
                rows.append({"week_start": wk, "game_id": anchor_gid, "keyword": anchor, "batch": bid,
                             "interest": float(x[anchor]), "anchor_value": float(x[anchor]), "is_partial": part})
        anchor_done = True
        for k in kws:
            log[k] = "ok"

    pending = list(enumerate(batches))
    for rnd in range(3):  # 3 putaran; batch yang gagal dicoba lagi di putaran berikutnya
        failed = []
        for bi, b in pending:
            try:
                pull(bi, b)
            except Exception as e:
                for _, k in b:
                    log[k] = f"gagal: {type(e).__name__}"
                failed.append((bi, b))
            time.sleep(25)
        pending = failed
        if not pending:
            break
        time.sleep(120 * (rnd + 1))

    # keyword yang tetap gagal: pakai data dari tarikan sebelumnya (kalau ada), ditandai di log
    old_path = RAW / "gtrends_weekly.csv"
    if old_path.exists():
        old = pd.read_csv(old_path)
        got = {r["keyword"] for r in rows}
        keep = old[~old["keyword"].isin(got)]
        if not anchor_done:
            keep = old[~old["keyword"].isin(got - {anchor})]
        for k in keep["keyword"].unique():
            log[k] = log.get(k, "") + " -> pakai data lama"
        rows += keep.to_dict("records")
    if rows:
        pd.DataFrame(rows).to_csv(RAW / "gtrends_weekly.csv", index=False)
    (REPORTS / "fetch_gtrends_log.json").write_text(json.dumps(
        {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "anchor": anchor, "keywords": log}, indent=2))
    ok = sum(v == "ok" for v in log.values())
    if not anchor_done:
        ok = 0
    print(f"gtrends: {len(rows)} baris, ok {ok}/{len(log)} keyword")
    if ok == 0:
        print("Google Trends gagal semua (kemungkinan diblokir). File lama ga ditimpa.")
        sys.exit(2)


if __name__ == "__main__":
    main()
