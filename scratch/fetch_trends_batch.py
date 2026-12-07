"""Google Trends ID, 4 keyword + jangkar 'kahoot' per request (biar skalanya sebanding & request sedikit)."""
import json, time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import pandas as pd
from pytrends.request import TrendReq

OUT = Path("out"); OUT.mkdir(exist_ok=True)
KW = {"kuis_kilat": "kahoot", "tabu_kilat": "tebak kata", "satu_frekuensi": "family 100", "kibul": "balderdash",
      "adu_receh": "jokes bapak bapak", "siapa_nih": "tebak siapa", "undercover": "undercover game",
      "gelombang_pikiran": "wavelength game", "si_paling": "most likely to", "kata_host": "simon says",
      "gajah_orang_semut": "gajah orang semut", "kartu_gerak": "charades", "hp_6_ronde": "squid game",
      "bedah_buku": "bedah buku", "life_update": "deep talk",
      "c_truth_or_dare": "truth or dare", "c_pictionary": "tebak gambar", "c_musical_chairs": "kursi musik",
      "c_chinese_whispers": "pesan berantai", "c_bingo": "bingo", "c_karaoke": "karaoke", "c_sack_race": "balap karung",
      "c_scavenger_hunt": "scavenger hunt", "c_twenty_questions": "tebak kata di dahi", "c_crossword": "teka teki silang",
      "c_codenames": "codenames", "c_among_us": "among us", "c_werewolf": "werewolf game"}
ANCHOR = "kahoot"
START = date(2024, 12, 2); end = datetime.now(timezone.utc).date() - timedelta(days=1)
items = [(g, k) for g, k in KW.items() if k != ANCHOR]
batches = [items[i:i + 4] for i in range(0, len(items), 4)]
py = TrendReq(hl="id-ID", tz=420, timeout=(10, 30), retries=2, backoff_factor=2)
rows, log = [], {}
time.sleep(30)
for b in batches:
    kws = [k for _, k in b]
    for attempt in range(4):
        try:
            py.build_payload(kws + [ANCHOR], timeframe=f"{START} {end}", geo="ID")
            df = py.interest_over_time()
            for t, x in df.iterrows():
                for g, k in b:
                    rows.append({"week": pd.Timestamp(t).date().isoformat(), "game_id": g, "keyword": k,
                                 "interest": float(x[k]), "anchor_kahoot": float(x[ANCHOR])})
            for k in kws: log[k] = "ok"
            break
        except Exception as e:
            for k in kws: log[k] = f"gagal {type(e).__name__}"
            time.sleep(60 * (attempt + 1))
    pd.DataFrame(rows).to_csv(OUT / "gtrends_batch.csv", index=False)
    time.sleep(25)
(OUT / "gtrends_batch_log.json").write_text(json.dumps(log, indent=1))
print(json.dumps(log, indent=1))
