"""Tes menu 15 game: katalog, urutan trend, konten, dan kecocokan sama engine di web."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from core import library
from core.catalog import GAMES, MENU_GAMES, get_game
from core.documents import from_text
from core.generator import _clean_item, generate_rounds
from core.rooms import TIMER_KEY, build_payload
from scripts import menu_trend, monitor

ROOT = Path(__file__).resolve().parents[1]
DOC = from_text((ROOT / "samples" / "literasi_digital_hoaks.md").read_text(), name="materi", doc_type="md")
WITH_CONTENT = [g for g in MENU_GAMES if g["content"]]


def test_fifteen_games_with_real_engines():
    assert len({g["id"] for g in MENU_GAMES}) == 15 and len(GAMES) == 5
    for g in MENU_GAMES:
        js = (ROOT / "web/js/games" / f"{g['engine']}.js").read_text()
        assert f"id: '{g['engine']}'" in js and f"k: '{TIMER_KEY[g['engine']]}'" in js
        assert get_game(g["id"])["name"] == g["name"]


def test_web_order_matches_data():
    report = json.loads(monitor.OUT.read_text())
    t = menu_trend.build(pd.read_csv(menu_trend.WEEKLY), report["next_week"] if report["in_use"] else None)
    assert report["data"]["to"] == t["week"]
    web = json.loads(re.search(r"TREND = (\{.*\});", menu_trend.WEB.read_text(), re.S)[1])
    assert [r["engine"] for r in t["ranked"]] == [r["engine"] for r in web["ranked"]]
    assert [r["id"] for r in library.menu_trend()["ranked"]] == [r["id"] for r in t["ranked"]]
    assert {r["engine"] for r in web["ranked"]} | set(web["picks"]) == {g["engine"] for g in MENU_GAMES}


def test_jeroan_examples_match_the_real_recommender():
    saved = json.loads(menu_trend.EXAMPLES.read_text())
    assert saved == json.loads(json.dumps(menu_trend.examples(library.menu_trend()["week"])))
    for s in saved["scenarios"]:
        assert len(s["games"]) + len(s["dropped"]) == 15 and len(s["games"]) >= 3
        assert all(not d["min"] <= s["need"]["players"] <= d["max"] for d in s["dropped"])
        for g in s["games"]:
            score = saved["trend_weight"] * g["trend_score"] / 100 + saved["fit_weight"] * min(g["fit"], saved["fit_max"]) / saved["fit_max"]
            assert g["score"] == pytest.approx(score, abs=0.002)


def test_one_week_spike_does_not_decide_order():
    d = pd.read_csv(menu_trend.WEEKLY)
    last = d["week"].max()
    before = [r["id"] for r in menu_trend.build(d)["ranked"]]
    d.loc[(d["week"] == last) & (d["article"] == "en:Pictionary"), "views"] *= 50
    after = [r["id"] for r in menu_trend.build(d)["ranked"]]
    assert abs(before.index("tebak_gambar") - after.index("tebak_gambar")) <= 2


@pytest.mark.parametrize("g", WITH_CONTENT, ids=lambda g: g["id"])
def test_offline_content_is_valid(g):
    n, sec = library.rounds_for(20, g)
    items, _ = generate_rounds(DOC, g, n, "hoaks", use_llm=False)
    assert items and len(items) <= n
    if g["id"] not in {x["id"] for x in GAMES}:
        assert all(_clean_item(g["content"], it) for it in items)
    if g["content"] in ("bingo", "tts", "gambar"):
        assert len({it["w"].lower() for it in items}) == len(items)
    if g["content"] == "tod":
        assert {it["k"] for it in items} == {"T", "D"}
    p = build_payload(g, items, sec, {}, {}, now_ms=1)
    assert p["content"] == {g["content"]: items} and p["meta"]["ai"]["game"] == g["engine"]


@pytest.mark.parametrize("kind,bad", [
    ("tts", {"word": "daur ulang", "clue": "x"}), ("tts", {"word": "Hoaks", "clue": "hoaks itu apa"}),
    ("kibul", {"q": "tanpa bagian kosong", "answer": "x"}), ("kibul", {"q": "Ibu kota adalah ___", "answer": ""}),
    ("tod", {"kind": "X", "q": "halo"}), ("bingo", {"word": "kata", "clue": ""}),
])
def test_broken_items_dropped(kind, bad):
    assert _clean_item(kind, bad) is None
