"""Tarik Wikipedia Pageviews (harian) per artikel di catalog/sources.json -> data/raw/wiki_daily.csv

API: Wikimedia REST pageviews (gratis, tanpa key). Cuma agent=user (bukan bot).
Jalankan: python data_engineering/scripts/fetch_wiki.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import pandas as pd
import requests

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _common import RAW, REPORTS, START, UA, load_sources  # noqa: E402


def fetch(project: str, article: str, end) -> list[dict]:
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"{project}.wikipedia/all-access/user/{quote(article, safe='%')}/daily/{START:%Y%m%d}00/{end:%Y%m%d}00")
    for attempt in range(5):
        r = requests.get(url, headers={"User-Agent": UA}, timeout=30)
        if r.status_code != 429:
            break
        time.sleep(5 * (attempt + 1))
    r.raise_for_status()
    return r.json()["items"]


def main():
    RAW.mkdir(parents=True, exist_ok=True); REPORTS.mkdir(parents=True, exist_ok=True)
    end = datetime.now(timezone.utc).date() - timedelta(days=1)
    rows, log = [], {}
    for s in load_sources()["series"]:
        for ref in s["wiki"]:
            proj, art = ref.split(":", 1)
            try:
                for it in fetch(proj, art, end):
                    rows.append({"date": f"{it['timestamp'][:4]}-{it['timestamp'][4:6]}-{it['timestamp'][6:8]}",
                                 "game_id": s["game_id"], "article": ref, "views": it["views"]})
                log[ref] = "ok"
            except Exception as e:  # artikel salah/404 -> dicatat, lanjut
                log[ref] = f"gagal: {type(e).__name__} {str(e)[:80]}"
            time.sleep(1.0)
    pd.DataFrame(rows).to_csv(RAW / "wiki_daily.csv", index=False)
    (REPORTS / "fetch_wiki_log.json").write_text(json.dumps(
        {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "articles": log}, indent=2))
    print(f"wiki: {len(rows)} baris, ok {sum(v == 'ok' for v in log.values())}/{len(log)} artikel")


if __name__ == "__main__":
    main()
