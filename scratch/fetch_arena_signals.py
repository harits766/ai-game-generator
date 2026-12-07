"""Cek sinyal REAL (Wikipedia pageviews + Google Trends ID) buat game-game arena + game klasik pembanding.
Output: out/wiki_weekly.csv, out/gtrends_weekly.csv, out/fetch_log.json"""
import json, time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
import pandas as pd, requests

OUT = Path("out"); OUT.mkdir(exist_ok=True)
START = date(2024, 12, 2)
UA = "ai-game-generator-capstone/1.0 (educational project; github.com/harits766/ai-game-generator)"
SRC = {
 # arena
 "kuis_kilat": (["en:Kahoot!", "en:Quiz"], ["kahoot", "kuis online"]),
 "tabu_kilat": (["en:Taboo_(game)"], ["tebak kata", "taboo game"]),
 "satu_frekuensi": (["en:Family_Feud"], ["family 100"]),
 "kibul": (["en:Balderdash", "en:Fibbage"], ["balderdash", "fibbage"]),
 "adu_receh": (["en:Quiplash", "en:Cards_Against_Humanity"], ["quiplash", "jokes bapak bapak"]),
 "siapa_nih": (["en:Two_truths_and_a_lie", "en:Guess_Who%3F"], ["two truths and a lie", "tebak siapa"]),
 "undercover": (["en:Werewolf_(social_deduction_game)", "en:Mafia_(party_game)", "en:Spyfall"], ["undercover game", "werewolf game"]),
 "gelombang_pikiran": (["en:Wavelength_(game)"], ["wavelength game"]),
 "si_paling": (["en:Never_have_I_ever"], ["most likely to", "never have i ever"]),
 "kata_host": (["en:Simon_Says"], ["simon says"]),
 "gajah_orang_semut": (["en:Rock_paper_scissors", "id:Suit_(permainan)"], ["gajah orang semut", "suit jepang"]),
 "kartu_gerak": (["en:Charades", "en:Tug_of_war"], ["charades", "ular naga"]),
 "hp_6_ronde": (["en:Squid_Game", "en:Red_Light,_Green_Light_(game)"], ["squid game", "lampu merah lampu hijau"]),
 "bedah_buku": (["en:Book_discussion_club", "id:Resensi"], ["bedah buku", "book club"]),
 "life_update": (["en:Icebreaker_(facilitation)"], ["deep talk", "pertanyaan deep talk"]),
 # pembanding klasik
 "c_truth_or_dare": (["en:Truth_or_dare%3F"], ["truth or dare"]),
 "c_pictionary": (["en:Pictionary"], ["tebak gambar"]),
 "c_musical_chairs": (["en:Musical_chairs"], ["kursi musik"]),
 "c_chinese_whispers": (["en:Chinese_whispers"], ["pesan berantai"]),
 "c_bingo": (["en:Bingo_(American_version)"], ["bingo"]),
 "c_karaoke": (["en:Karaoke"], ["karaoke"]),
 "c_sack_race": (["en:Sack_race"], ["balap karung"]),
 "c_scavenger_hunt": (["en:Scavenger_hunt"], ["scavenger hunt"]),
 "c_hot_potato": (["en:Hot_potato_(game)"], ["hot potato game"]),
 "c_twenty_questions": (["en:Twenty_questions"], ["tebak kata di dahi"]),
 "c_crossword": (["en:Crossword"], ["teka teki silang"]),
 "c_codenames": (["en:Codenames_(board_game)"], ["codenames"]),
 "c_among_us": (["en:Among_Us"], ["among us"]),
 "c_jackbox": (["en:The_Jackbox_Party_Pack"], ["jackbox"]),
}

def wk(idx): return pd.Series(idx).dt.to_period("W-SUN").dt.start_time.values

end = datetime.now(timezone.utc).date() - timedelta(days=1)
log = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "wiki": {}, "gtrends": {}}
rows = []
for gid, (arts, _) in SRC.items():
    for ref in arts:
        proj, art = ref.split(":", 1)
        url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{proj}.wikipedia/all-access/user/"
               f"{quote(art, safe='%')}/daily/{START:%Y%m%d}00/{end:%Y%m%d}00")
        try:
            for a in range(5):
                r = requests.get(url, headers={"User-Agent": UA}, timeout=30)
                if r.status_code != 429: break
                time.sleep(5 * (a + 1))
            r.raise_for_status()
            s = pd.Series({pd.Timestamp(i["timestamp"][:8]): i["views"] for i in r.json()["items"]})
            df = s.rename("views").to_frame(); df["week"] = wk(df.index)
            g = df.groupby("week")["views"].agg(["sum", "count"]).reset_index(); g = g[g["count"] == 7]
            for _, x in g.iterrows():
                rows.append({"week": x["week"].date().isoformat(), "game_id": gid, "article": ref, "views": int(x["sum"])})
            log["wiki"][ref] = f"ok {int(s.sum())}"
        except Exception as e:
            log["wiki"][ref] = f"gagal {type(e).__name__} {str(e)[:60]}"
        time.sleep(1.0)
pd.DataFrame(rows).to_csv(OUT / "wiki_weekly.csv", index=False)

rows = []
from pytrends.request import TrendReq
py = TrendReq(hl="id-ID", tz=420, timeout=(10, 30))
fails = 0
for gid, (_, kws) in SRC.items():
    for kw in kws:
        if fails >= 4:
            log["gtrends"][kw] = "dilewati (diblokir)"; continue
        ok = False
        for a in range(2):
            try:
                py.build_payload([kw, "kahoot"] if kw != "kahoot" else [kw], timeframe=f"{START} {end}", geo="ID")
                df = py.interest_over_time()
                if not df.empty:
                    for t, x in df.iterrows():
                        rows.append({"week": pd.Timestamp(t).date().isoformat(), "game_id": gid, "keyword": kw,
                                     "interest": float(x[kw]), "kahoot_ref": float(x["kahoot"])})
                log["gtrends"][kw] = "ok" if not df.empty else "kosong"; ok = True; break
            except Exception as e:
                log["gtrends"][kw] = f"gagal {type(e).__name__}"; time.sleep(20)
        fails = 0 if ok else fails + 1
        time.sleep(8)
pd.DataFrame(rows).to_csv(OUT / "gtrends_weekly.csv", index=False)
(OUT / "fetch_log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
print(json.dumps(log, indent=1))
