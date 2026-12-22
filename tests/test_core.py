"""Tes inti: aturan kunci, generator konten 5 game, library 5+1, room Firebase, agent, ground truth.

Jalankan: pytest -q
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core import library
from core.agent import AgentContext, chat, extract_params
from core.catalog import GAME_BY_ID
from core.documents import from_text, parse_bytes
from core.generator import generate_rounds
from core.ground_truth import compare
from core.rules import TEMPLATE, validate

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = parse_bytes("materi_pemilahan_sampah.md", (ROOT / "samples/materi_pemilahan_sampah.md").read_bytes())


@pytest.fixture(autouse=True)
def isolated_runtime(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "RUNTIME_DIR", tmp_path)
    monkeypatch.setattr(library, "LIBRARY_STATE", tmp_path / "state.json")
    monkeypatch.setattr(library, "RUNTIME_REQUESTS", tmp_path / "req.csv")
    import core.storage as S
    monkeypatch.setattr(S, "RUNTIME_REQUESTS", tmp_path / "req.csv")
    monkeypatch.setenv("GITHUB_TOKEN", "")
    library._cache.clear()
    monkeypatch.setenv("FIREBASE_DB_URL", "")
    monkeypatch.setenv("WEB_URL", "https://x.app")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    yield


# ------------------------------------------------------------------ rules
def test_template_is_valid():
    ok, errs, _ = validate(TEMPLATE)
    assert ok, errs


@pytest.mark.parametrize("patch,msg", [
    ({"rules": ["a", "b", "c"]}, "Jumlah aturan"),
    ({"rules": list("abcdefgh")}, "Jumlah aturan"),
    ({"roles": {"host": "x"}}, "peserta"),
    ({"base_game": "catur"}, "Game dasar"),
    ({"max_players": 99}, "Maks pemain"),
    ({"rounds": 15, "seconds_per_round": 120, "base_game": "satu_frekuensi"}, "melebihi batas"),
])
def test_rules_reject(patch, msg):
    ok, errs, _ = validate({**TEMPLATE, **patch})
    assert not ok and any(msg in e for e in errs)


def test_participant_alias():
    ok, _, clean = validate({**TEMPLATE, "roles": {"host": "a", "participant": "b"}})
    assert ok and clean["roles"]["peserta"] == "b"


# --------------------------------------------------------------- generator
KINDS = {"kuis_kilat": "quiz", "tabu_kilat": "tabu", "satu_frekuensi": "herd", "undercover": "undercover",
         "gelombang_pikiran": "spectrum"}


@pytest.mark.parametrize("gid", list(KINDS))
def test_offline_items_schema_matches_web_banks(gid):
    items, meta = generate_rounds(SAMPLE, GAME_BY_ID[gid], 6, "sampah", use_llm=False)
    assert len(items) == 6 and meta["kind"] == KINDS[gid]
    for it in items:
        if gid == "kuis_kilat":
            assert it["q"] and len(it["o"]) == 4 and 0 <= it["a"] < 4
        elif gid == "tabu_kilat":
            assert it["w"] and len(it["ban"]) >= 3
        elif gid == "satu_frekuensi":
            assert it["q"]
        elif gid == "undercover":
            assert it["w"] and it["u"] and it["w"].lower() != it["u"].lower()
        else:
            assert it["l"] and it["r"]


def test_generation_cache_hit():
    g = GAME_BY_ID["kuis_kilat"]
    _, m1 = generate_rounds(SAMPLE, g, 4, "sampah", use_llm=False)
    _, m2 = generate_rounds(SAMPLE, g, 4, "sampah", use_llm=False)
    assert m1["source"] == "generated" and m2["source"] == "cache"


def test_clean_item_rejects_broken_llm_output():
    from core.generator import _clean_item
    assert _clean_item("quiz", {"q": "x?", "options": ["a", "b", "c"], "answer_index": 0}) is None
    assert _clean_item("quiz", {"q": "x?", "options": ["a", "a", "b", "c"], "answer_index": 0}) is None
    assert _clean_item("quiz", {"q": "x?", "options": list("abcd"), "answer_index": 7}) is None
    made = [_clean_item("quiz", {"q": "x?", "options": list("abcd"), "answer_index": 0}) for _ in range(200)]
    assert all(m["o"][m["a"]] == "a" for m in made)
    assert min(sum(m["a"] == i for m in made) for i in range(4)) > 20       # posisi jawaban ga numpuk di A
    keep = {"q": "x?", "options": ["a", "b", "c", "Semua benar"], "answer_index": 3}
    assert _clean_item("quiz", keep)["o"] == keep["options"]
    assert _clean_item("undercover", {"civilian": "Kopi", "undercover": "kopi"}) is None
    assert _clean_item("tabu", {"word": "Daur ulang", "banned": ["sampah", "plastik", "Daur ulang", "olah"]}) == \
        {"w": "Daur ulang", "ban": ["sampah", "plastik", "olah"]}


# ----------------------------------------------------------------- library
def test_library_five_games_and_recommend():
    s = library.refresh_library()
    assert sorted(s["top"]) == sorted(KINDS) and len(s["top"]) == 5
    recs = library.recommend({"players": 12, "duration_min": 20, "event_type": "kantor", "mode": "offline"})
    assert recs and all(r["game_id"] in s["top"] for r in recs)


def test_recommend_respects_player_limits():
    recs = library.recommend({"players": 3, "duration_min": 20}, k=5)
    ids = {r["game_id"] for r in recs}
    assert "undercover" not in ids and "tabu_kilat" not in ids      # minimal 4 orang
    assert "kuis_kilat" in ids


def test_custom_slot_queue_and_evict():
    spec = validate(TEMPLATE)[2]
    gid, status = library.add_custom_game(spec)
    assert status == "multiverse"
    gid2, status2 = library.add_custom_game({**spec, "name": "Game Kedua"})
    assert status2 == "antri"
    st = library.load_state()
    st["multiverse"]["created_at"] = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    library.save_state(st)
    st = library.refresh_library()
    assert st["custom_games"][gid]["status"] == "evicted"
    assert st["multiverse"]["id"] == gid2
    assert len(st["top"]) == 5                                  # library tetap 5 game


def test_cold_start_weight_grows_with_requests():
    s0 = library.compute_scores()
    assert s0["w_req"].iloc[0] == 0                              # log in-app mulai dari nol
    last = s0["game_id"].iloc[-1]
    for _ in range(50):
        library.log_request(last, {"players": 8})
    s1 = library.compute_scores()
    assert 0.4 < s1["w_req"].iloc[0] <= 0.5
    assert s1.index[s1["game_id"] == last][0] < s0.index[s0["game_id"] == last][0]


def test_custom_game_gets_cold_start_score():
    spec = validate({**TEMPLATE, "base_game": "undercover"})[2]
    gid, _ = library.add_custom_game(spec)
    sc = library.compute_scores().set_index("game_id")
    assert gid in sc.index and 0 <= sc.loc[gid, "base_score"] <= 1 and sc.loc[gid, "appeal_pred"] > 1


def test_storage_merge_dedupes():
    from core.storage import _merge
    remote = "request_id,game_id\nA,x\nB,y\n"
    local = "request_id,game_id\nB,y\nC,z\n"
    assert _merge(remote, local) == "request_id,game_id\nA,x\nB,y\nC,z\n"


# ------------------------------------------------------------------- agent
def test_extract_params():
    p = extract_params("Kajian 15 orang di Bogor, online 30 menit, topik zakat")
    assert p == {"players": 15, "duration_min": 30, "mode": "online", "event_type": "kajian",
                 "location": "Jawa Barat", "topic": "zakat"}


def test_offline_agent_creates_room():
    ctx = AgentContext(doc=SAMPLE, use_llm=False)
    answer, trace, eng = chat(ctx, [{"role": "user", "content": "sosialisasi desa 20 warga 30 menit"}])
    tools = [t["tool"] for t in trace]
    assert "recommend_games" in tools and "create_room" in tools
    assert "https://x.app/?r=" in answer and "host=1" in answer
    assert eng.startswith("offline")


# ------------------------------------------------------------ ground truth
def test_langchain_agent_with_fake_model():
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    from core.agent import SYSTEM, build_tools
    from core.lc_agent import run_agent

    class Fake(GenericFakeChatModel):
        def bind_tools(self, tools, **kw):
            return self

    msgs = iter([
        AIMessage("", tool_calls=[{"name": "recommend_games", "args": {"players": 12}, "id": "1"}]),
        AIMessage("", tool_calls=[{"name": "create_room", "args": {"game_id": "kuis_kilat"}, "id": "2"},
                                  {"name": "create_room", "args": {"game_id": "kuis_kilat"}, "id": "3"}]),
        AIMessage("Room siap"),
    ])
    ctx = AgentContext(doc=SAMPLE, use_llm=False)
    answer, trace = run_agent([Fake(messages=msgs)], build_tools(ctx), SYSTEM,
                              [{"role": "user", "content": "kajian 12 orang"}])
    assert answer == "Room siap"
    assert [t["tool"] for t in trace] == ["recommend_games", "create_room"]   # create_room dibatasi 1x
    assert len(ctx.rooms) == 1


def test_design_game_offline_passes_rules():
    from core.agent import design_game
    spec, prov = design_game("tebak ayat tentang sabar", use_llm=False)
    assert validate(spec)[0] and prov == "bank ide offline"


def test_compare_verdicts():
    a = ["a", "b", "c", "d", "e"]
    assert compare([], a)["verdict"] == "BASELINE"
    assert compare(a, a)["verdict"] == "STABIL" and compare(a, a)["spearman"] == 1.0
    assert compare(a, ["b", "a", "d", "c", "e"])["verdict"] == "STABIL"
    c = compare(a, ["d", "e", "a", "b", "c"])
    assert c["verdict"] == "BERUBAH" and c["overlap"] == 1 and c["masuk"] == ["d", "e"]


# ------------------------------------------------------- regresi bug live
def _fake_agent_run(monkeypatch, scripted):
    """Jalankan chat() lewat jalur LangChain dengan model palsu (meniru perilaku Gemini)."""
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel

    import core.agent as A

    class Fake(GenericFakeChatModel):
        def bind_tools(self, tools, **kw):
            return self

    monkeypatch.setattr(A, "chat_models", lambda temperature=0.2: [Fake(messages=iter(scripted))])
    monkeypatch.setattr(A, "status_label", lambda: "fake")
    return A


def test_agent_that_only_recommends_still_gets_room(monkeypatch):
    from langchain_core.messages import AIMessage
    A = _fake_agent_run(monkeypatch, [
        AIMessage("", tool_calls=[{"name": "recommend_games",
                                   "args": {"players": 10, "mode": "offline"}, "id": "1"}]),
        AIMessage('Aku rekomendasikan "Kata Terlarang". Mau langsung main "Kata Terlarang"?'),
    ])
    ctx = A.AgentContext(use_llm=True)
    answer, trace, eng = A.chat(ctx, [{"role": "user", "content": "Buat sebuah Game offline utk 10 orang"}])
    assert eng.startswith("LangChain")
    assert "host=1" in answer and "https://x.app/?r=" in answer
    assert "Mau langsung" not in answer
    assert any(t["tool"] == "create_room" and "room_code" in t["result"] for t in trace)


def test_agent_display_name_resolves(monkeypatch):
    from langchain_core.messages import AIMessage
    A = _fake_agent_run(monkeypatch, [
        AIMessage("", tool_calls=[{"name": "create_room", "args": {"game_id": "Kata Terlarang"}, "id": "1"}]),
        AIMessage("Room siap"),
    ])
    ctx = A.AgentContext(use_llm=True)
    answer, trace, _ = A.chat(ctx, [{"role": "user", "content": "tabu kilat"}])
    assert trace[0]["result"]["game"] == "Kata Terlarang"
    assert "host=1" in answer


def test_agent_denies_named_game_but_room_still_made(monkeypatch):
    from langchain_core.messages import AIMessage
    A = _fake_agent_run(monkeypatch, [
        AIMessage('Maaf, game "Kata Terlarang" belum terdaftar di library.'),
    ])
    ctx = A.AgentContext(use_llm=True)
    hist = [{"role": "user", "content": "Buat game offline 10 orang"},
            {"role": "assistant", "content": 'Aku rekomendasikan "Kata Terlarang". Mau langsung main?'},
            {"role": "user", "content": "tabu kilat"}]
    answer, trace, _ = A.chat(ctx, hist)
    assert "belum terdaftar" not in answer and "host=1" in answer
    assert ctx.rooms and ctx.rooms[0]["game"] == "Kata Terlarang"


def test_trend_question_does_not_force_room(monkeypatch):
    from langchain_core.messages import AIMessage
    A = _fake_agent_run(monkeypatch, [
        AIMessage("", tool_calls=[{"name": "get_trends", "args": {}, "id": "1"}]),
        AIMessage("Yang lagi rame: Kuis Kilat"),
    ])
    ctx = A.AgentContext(use_llm=True)
    answer, trace, _ = A.chat(ctx, [{"role": "user", "content": "game apa yang lagi rame minggu ini?"}])
    assert not ctx.rooms


def test_find_game_by_name():
    assert library.find_game("Kata Terlarang")["id"] == "tabu_kilat"
    assert library.find_game("tabu-kilat")["id"] == "tabu_kilat"
    assert library.find_game("tabu_kilat")["id"] == "tabu_kilat"
    assert library.find_game("catur") is None


def test_tes_does_not_create_room_even_if_llm_tries(monkeypatch):
    from langchain_core.messages import AIMessage
    A = _fake_agent_run(monkeypatch, [
        AIMessage("", tool_calls=[{"name": "recommend_games", "args": {}, "id": "1"}]),
        AIMessage("", tool_calls=[{"name": "create_room", "args": {"game_id": "tabu_kilat"}, "id": "2"}]),
        AIMessage(""),
    ])
    ctx = A.AgentContext(use_llm=True)
    answer, trace, _ = A.chat(ctx, [{"role": "user", "content": "tes"}])
    assert not ctx.rooms and "host=1" not in answer
    assert "jumlah orang" in answer


@pytest.mark.parametrize("msg", ["tes", "halo", "p", "assalamualaikum", "test 123"])
def test_vague_messages_offline_ask_for_details(msg):
    ctx = AgentContext(use_llm=False)
    answer, trace, _ = chat(ctx, [{"role": "user", "content": msg}])
    assert not ctx.rooms and "jumlah orang" in answer


@pytest.mark.parametrize("msg", ["Buat sebuah Game offline utk 10 orang", "kajian 15 orang", "bikinin kuis dong",
                                 "tabu kilat", "gathering kantor online"])
def test_real_requests_pass_gate(msg):
    from core.agent import is_game_request
    assert is_game_request(msg)


def test_confirmation_after_recommendation_creates_room():
    from core.agent import is_game_request
    prev = 'Aku rekomendasikan "Kuis Kilat". Mau langsung main?'
    assert is_game_request("gas", prev) and not is_game_request("gas", "")
    ctx = AgentContext(use_llm=False)
    answer, _, _ = chat(ctx, [{"role": "user", "content": "kajian 10 orang"},
                              {"role": "assistant", "content": prev},
                              {"role": "user", "content": "gas"}])
    assert ctx.rooms and "host=1" in answer


# ------------------------------------------------- "yang lain" + ide baru + kuota
def test_offline_yang_lain_gives_different_game():
    ctx = AgentContext(use_llm=False)
    h = [{"role": "user", "content": "arisan keluarga 8 orang 20 menit"}]
    a1, _, _ = chat(ctx, h)
    first = ctx.rooms[-1]["game"]
    seen = {first}
    h += [{"role": "assistant", "content": a1}]
    for _ in range(3):
        h += [{"role": "user", "content": "yang lain dong"}]
        ctx = AgentContext(use_llm=False)
        a, _, _ = chat(ctx, h)
        g = ctx.rooms[-1]["game"]
        assert g not in seen, (g, seen)
        assert ctx.rooms[-1]["host_url"] in a
        seen.add(g)
        h += [{"role": "assistant", "content": a}]


def test_offline_new_idea_creates_custom_room():
    ctx = AgentContext(use_llm=False)
    a, trace, _ = chat(ctx, [{"role": "user", "content": "kajian 12 orang, kasih ide game baru yang beda"}])
    tools = [t["tool"] for t in trace]
    assert "design_custom_game" in tools and "register_custom_game" in tools
    assert ctx.rooms and "host=1" in a and "Aturan" in a
    st = library.load_state()
    assert any(g["name"] == ctx.rooms[-1]["game"] for g in st["custom_games"].values())


def test_new_ideas_do_not_repeat():
    from core.agent import design_game
    names = set()
    for _ in range(4):
        spec, _ = design_game("", use_llm=False)
        assert validate(spec)[0]
        library.add_custom_game(validate(spec)[2])
        names.add(spec["name"])
    assert len(names) == 4


def test_llm_alt_request_excludes_shown(monkeypatch):
    from langchain_core.messages import AIMessage
    A = _fake_agent_run(monkeypatch, [
        AIMessage("", tool_calls=[{"name": "recommend_games", "args": {"players": 8}, "id": "1"}]),
        AIMessage("Coba yang ini"),
    ])
    ctx = A.AgentContext(use_llm=True)
    hist = [{"role": "user", "content": "keluarga 8 orang"},
            {"role": "assistant", "content": "Room siap (Kuis Kilat). Alternatif: Satu Frekuensi"},
            {"role": "user", "content": "yang lain"}]
    answer, trace, _ = A.chat(ctx, hist)
    recs = trace[0]["result"]["recommendations"]
    assert recs and all(r["game_id"] not in ("kuis_kilat", "satu_frekuensi") for r in recs)
    assert ctx.rooms and ctx.rooms[-1]["game"] not in ("Kuis Kilat", "Satu Frekuensi")


def test_rate_limit_cooldown_switches_model(monkeypatch):
    from core import llm
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(llm, "_COOLDOWN", {})
    assert [n for _, n in llm.model_names()] == ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    llm.mark_rate_limited("Error calling model 'gemini-2.5-flash' (RESOURCE_EXHAUSTED): 429")
    assert [n for _, n in llm.model_names()] == ["gemini-2.5-flash-lite"]
    monkeypatch.setenv("OPENAI_API_KEY", "y")
    llm.mark_rate_limited("429", "gemini-2.5-flash-lite")
    assert [n for _, n in llm.model_names()] == ["gpt-6-luna"]


def test_session_rate_limit_falls_back_offline(monkeypatch):
    import core.agent as A
    monkeypatch.setattr("core.config.AI_MSGS_PER_HOUR", 2)
    monkeypatch.setattr(A, "chat_models", lambda temperature=0.2: [])
    log: list[float] = []
    for i in range(3):
        ctx = A.AgentContext(use_llm=True, ai_log=log)
        answer, _, eng = A.chat(ctx, [{"role": "user", "content": "kajian 10 orang"}])
    assert "batas 2 pesan AI per jam" in eng and "Mode hemat" in answer and "host=1" in answer
    assert len(log) == 2


def test_openai_daily_budget(monkeypatch, tmp_path):
    from core import llm
    monkeypatch.setattr(llm, "_budget_file", lambda: tmp_path / "u.json")
    monkeypatch.setattr(llm, "_COOLDOWN", {})
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "y")
    monkeypatch.setenv("OPENAI_DAILY_CALLS", "3")
    assert [n for _, n in llm.model_names()] == ["gpt-6-luna"]
    for _ in range(3):
        llm.record_openai_call()
    assert not llm.openai_budget_ok() and llm.model_names() == []


# ----------------------------------------------------- room di web arena (Firebase)
def test_room_payload_matches_web_contract():
    from core.rooms import build_payload
    g = GAME_BY_ID["kuis_kilat"]
    items, meta = generate_rounds(SAMPLE, g, 5, "sampah", use_llm=False)
    p = build_payload(g, items, 15, {"topic": "sampah"}, meta, now_ms=1)
    assert "host" not in p["meta"] and "hosts" not in p and p["meta"]["ai"]["game"] == "kuis" and p["meta"]["ai"]["rounds"] == 5
    assert p["meta"]["timers"] == {"kuis": {"q": 15}}
    assert p["stage"]["g"] == "menu" and p["teams"] == {"A": 0, "B": 0}
    assert p["content"]["quiz"] == items


def test_custom_room_payload_carries_rules():
    from core.rooms import build_payload
    spec = validate({**TEMPLATE, "base_game": "undercover"})[2]
    gid, _ = library.add_custom_game(spec)
    g = library.find_game(gid)
    p = build_payload(g, [{"w": "a", "u": "b"}], 60, {}, {}, now_ms=1)
    assert p["meta"]["ai"]["game"] == "undercover" and p["meta"]["ai"]["custom"]["steps"] == spec["rules"]
    assert "undercover" in p["content"]


def test_mock_room_link_embeds_payload():
    import base64
    import json as _j
    from core.rooms import create_room
    info = create_room(GAME_BY_ID["tabu_kilat"], [{"w": "X", "ban": ["a", "b", "c"]}], 60, {}, {})
    assert info["backend"].startswith("mock") and info["player_url"] == f"https://x.app/?r={info['room_code']}&mock=1"
    b64 = info["host_url"].split("#init=")[1]
    payload = _j.loads(base64.urlsafe_b64decode(b64 + "=" * (-len(b64) % 4)))
    assert payload["content"]["tabu"][0]["w"] == "X"


def test_firebase_room_written_with_auth(monkeypatch):
    import core.rooms as R
    monkeypatch.setenv("FIREBASE_DB_URL", "https://demo-default-rtdb.firebaseio.com/")
    monkeypatch.setenv("FIREBASE_API_KEY", "test-web-key")
    R._AUTH.clear()
    calls = []

    class Resp:
        def __init__(self, data=None, status=200):
            self.data, self.status_code = data, status

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    def post(url, params=None, json=None, data=None, timeout=None):
        calls.append(("POST", url, params))
        return Resp({"localId": "studioUid", "idToken": "idtok", "refreshToken": "rt", "expiresIn": "3600"})

    monkeypatch.setattr(R.requests, "post", post)
    monkeypatch.setattr(R.requests, "get", lambda url, params, timeout: calls.append(("GET", url, params)) or Resp(None))
    monkeypatch.setattr(R.requests, "patch", lambda url, params, json, timeout: calls.append(("PATCH", url, params, json)) or Resp({}))
    info = R.create_room(GAME_BY_ID["kuis_kilat"], [{"q": "x", "o": list("abcd"), "a": 0}], 15, {}, {})
    code = info["room_code"]
    assert calls[0][1] == R.SIGNUP_URL and calls[0][2] == {"key": "test-web-key"}
    patch = [c for c in calls if c[0] == "PATCH"][0]
    assert patch[1] == "https://demo-default-rtdb.firebaseio.com/.json" and patch[2] == {"auth": "idtok"}
    room, tok = patch[3][f"rooms/{code}"], patch[3][f"roomsecrets/{code}"]
    assert room["hosts"] == {"studioUid": tok} and len(tok) >= 8 and "host" not in room["meta"]
    assert room["meta"]["createdAt"] == {".sv": "timestamp"}
    assert info["host_url"] == f"https://x.app/?r={code}&host=1&t={tok}"
    # room kedua pakai token login yang sama (ga bikin akun anonim baru)
    R.create_room(GAME_BY_ID["kuis_kilat"], [{"q": "x", "o": list("abcd"), "a": 0}], 15, {}, {})
    assert sum(1 for c in calls if c[0] == "POST") == 1


def test_firebase_room_retries_when_code_rejected(monkeypatch):
    import core.rooms as R
    monkeypatch.setenv("FIREBASE_DB_URL", "https://demo-default-rtdb.firebaseio.com")
    monkeypatch.setenv("FIREBASE_API_KEY", "")
    R._AUTH.clear()
    st = iter([403, 200])

    class Resp:
        def __init__(self, status=200):
            self.status_code = status

        def raise_for_status(self):
            pass

        def json(self):
            return None

    monkeypatch.setattr(R.requests, "get", lambda url, params, timeout: Resp())
    patches = []
    monkeypatch.setattr(R.requests, "patch", lambda url, params, json, timeout: patches.append(params) or Resp(next(st)))
    info = R.create_room(GAME_BY_ID["kuis_kilat"], [{"q": "x", "o": list("abcd"), "a": 0}], 15, {}, {})
    assert len(patches) == 2 and patches[0] == {} and info["backend"] == "firebase"


# ------------------------------------------------ kontrak data DE + hasil ML
def test_data_engineering_contract():
    import json as _j

    import pandas as pd
    spec = _j.loads((ROOT / "data_engineering/data/features/feature_spec.json").read_text())
    panel = pd.read_csv(ROOT / "data_engineering/data/features/trend_panel.csv")
    tp = spec["trend_panel.csv"]
    assert set(tp["numeric"] + tp["target"]) <= set(panel.columns)
    assert set(panel.loc[panel["role"] == "library", "game_id"]) == set(KINDS)
    order = panel.groupby("split")["week_start"].agg(["min", "max"])
    assert order.loc["train", "max"] < order.loc["valid", "min"] <= order.loc["valid", "max"] < order.loc["test", "min"]
    prof = pd.read_csv(ROOT / "data_engineering/data/features/game_profiles.csv")
    bgg = pd.read_csv(ROOT / "data_engineering/data/features/bgg_appeal.csv", nrows=5)
    assert set(spec["game_profiles.csv"]["numeric"]) <= set(prof.columns) & set(bgg.columns)


def test_model_reports_and_targets():
    import json as _j
    rep = _j.loads((ROOT / "models/model_report.json").read_text())
    wiki = rep["signals"]["wiki_log"]
    assert len(wiki["results"]) == 7                         # 2 baseline + 5 model
    assert wiki["n_rows"]["test"] > 0
    ap = _j.loads((ROOT / "models/appeal_report.json").read_text())
    assert len(ap["results"]) == 5 and ap["best_model"] != "Baseline rata-rata"
    assert set(ap["library_predictions"]) == set(KINDS)


def test_feature_cols_exclude_targets_and_leaks():
    from core.appeal import feature_cols as ap_cols
    from core.trend_model import feature_cols as tr_cols
    assert not any(c.startswith("target_") for c in tr_cols())
    assert not {"users_rated", "log_users_rated", "average", "bayes_average", "yearpublished"} & set(ap_cols())


def test_game_scores_cover_library():
    import pandas as pd
    from core.config import GAME_SCORES
    sc = pd.read_csv(GAME_SCORES)
    assert set(sc["game_id"]) == set(KINDS) and sc["base_score"].between(0, 1).all()
    assert list(sc["rank"]) == [1, 2, 3, 4, 5]


def test_backtest_runs_on_test_period():
    from core.ground_truth import backtest
    bt = backtest()
    assert bt["weeks"] > 0 and 0 <= bt["precision_at_3"] <= 1 and -1 <= bt["spearman"] <= 1


def test_guardrail_offtopic_offline():
    ctx = AgentContext(use_llm=False)
    answer, trace, _ = chat(ctx, [{"role": "user", "content": "buatin kode python buat scraping dong"}])
    assert not ctx.rooms
