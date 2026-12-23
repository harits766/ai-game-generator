"""Library game: 5 game tetap (urutan dari model ML) + 1 slot game custom dari GenAI.

Alur:
1. compute_scores()   -> skor tiap game = skor dasar ML (data/ml/game_scores.csv: tren + daya tarik)
                         + request in-app (bobot mulai 0, naik seiring room yang dibuat)
2. refresh_library()  -> urutkan 5 game, nilai game custom di slot ke-6 (tetap / dikosongkan), simpan state
3. recommend()        -> ranking game untuk parameter acara user (skor library x kecocokan acara)
"""
from __future__ import annotations

import csv
import json
import math
import re
import threading
import uuid
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .catalog import GAMES, MENU_GAMES, get_game
from .config import (GAME_SCORES, LIBRARY_STATE, MENU_TREND, MULTIVERSE_GRACE_DAYS, MULTIVERSE_MIN_REQUESTS, RUNTIME_DIR,
                     RUNTIME_REQUESTS)
from .llm import _secret

_lock = threading.RLock()
_cache: dict = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# state
# ---------------------------------------------------------------------------
def _empty_state() -> dict:
    return {"top": [], "multiverse": None, "queue": [], "custom_games": {}, "archive": [],
            "updated_at": None, "events": []}


def load_state() -> dict:
    with _lock:
        if LIBRARY_STATE.exists():
            try:
                return {**_empty_state(), **json.loads(LIBRARY_STATE.read_text())}
            except Exception:
                pass
        return _empty_state()


def save_state(state: dict) -> None:
    with _lock:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        state["events"] = state.get("events", [])[-50:]
        LIBRARY_STATE.write_text(json.dumps(state, indent=2, default=str))
        _cache.clear()


def _log(state: dict, msg: str) -> None:
    state.setdefault("events", []).append({"at": _now().isoformat(timespec="seconds"), "msg": msg})


# ---------------------------------------------------------------------------
# request logging (sinyal in-app)
# ---------------------------------------------------------------------------
FIELDS = ["request_id", "timestamp", "game_id", "players", "duration_min", "event_type", "mode", "location",
          "topic", "doc_type", "rating"]


def log_request(game_id: str, params: dict) -> None:
    """Setiap room yang dibuat dicatat -> jadi data untuk ranking berikutnya."""
    with _lock:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        new = not RUNTIME_REQUESTS.exists()
        with RUNTIME_REQUESTS.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            if new:
                w.writeheader()
            w.writerow({"request_id": "U" + uuid.uuid4().hex[:10],
                        "timestamp": datetime.now().isoformat(timespec="seconds"), "game_id": game_id,
                        "players": params.get("players", 10), "duration_min": params.get("duration_min", 20),
                        "event_type": params.get("event_type", ""), "mode": params.get("mode", ""),
                        "location": params.get("location", ""), "topic": params.get("topic", ""),
                        "doc_type": params.get("doc_type", "topic"), "rating": ""})
        _cache.clear()
    from .storage import schedule_sync
    schedule_sync()


def load_runtime_requests() -> pd.DataFrame:
    from .storage import pull_once
    pull_once()
    if RUNTIME_REQUESTS.exists():
        try:
            return pd.read_csv(RUNTIME_REQUESTS)
        except Exception:
            pass
    return pd.DataFrame(columns=FIELDS)


def runtime_counts(days: int | None = None) -> dict:
    rt = load_runtime_requests()
    if not len(rt):
        return {}
    if days:
        ts = pd.to_datetime(rt["timestamp"], errors="coerce")
        rt = rt[ts >= pd.Timestamp.now() - pd.Timedelta(days=days)]
    return rt["game_id"].value_counts().to_dict()


# ---------------------------------------------------------------------------
# skor: output ML (tren + daya tarik) + request in-app
# ---------------------------------------------------------------------------
REQ_HALF_WEIGHT = 50     # saat ada 50 request in-app (28 hari), bobotnya 50% dari maks
REQ_MAX_WEIGHT = 0.5     # request in-app maksimal menentukan 50% skor


def ml_scores() -> pd.DataFrame:
    """game_scores.csv dari scripts/score_library.py. Kalau belum ada, dibuat sekarang (~1 detik)."""
    if "ml" not in _cache:
        if not GAME_SCORES.exists():
            from scripts.score_library import main as build
            build()
        ml = pd.read_csv(GAME_SCORES)
        _cache["ml"] = _wikipedia_only(ml) if _secret("COMMERCIAL_MODE") == "1" else ml
    return _cache["ml"]


def _wikipedia_only(ml: pd.DataFrame) -> pd.DataFrame:
    """Skor buat produk berbayar: cuma dari pageviews Wikipedia.

    Data BoardGameGeek dilarang dipakai komersial dan dilarang buat melatih AI, jadi model daya tarik (RQ2)
    ga boleh ikut. Google Trends diambil lewat jalur ga resmi, jadi model tren yang fiturnya campur juga ga dipakai.
    """
    def norm(s):
        rng = s.max() - s.min()
        return (s - s.min()) / rng if rng > 0 else s * 0 + 0.5
    roll4 = ml["pred_wiki_log_next"] - ml["wiki_momentum"]
    ml = ml.drop(columns=["appeal_pred", "appeal_score", "gtrends", "pred_gtrends_next", "gtrends_momentum"])
    ml["trend_score"] = 0.5 * norm(ml["wiki_log"] - roll4) + 0.5 * norm(ml["wiki_log"])
    ml["base_score"] = ml["trend_score"]
    return ml


def compute_scores() -> pd.DataFrame:
    """Skor 0-1 tiap game (library + custom aktif). Kolom 'pred' = skor x 100 (untuk tampilan)."""
    if "scores" in _cache:
        return _cache["scores"]
    from .appeal import appeal_score
    state = load_state()
    ml = ml_scores()
    customs = [g for g in state["custom_games"].values() if g.get("status") in ("multiverse", "antri")]
    games = list(GAMES) + customs
    df = pd.DataFrame({"game_id": [g["id"] for g in games], "name": [g["name"] for g in games],
                       "custom": [bool(g.get("custom")) for g in games]})
    df = df.merge(ml, on="game_id", how="left")
    if customs:
        lo, hi = ml["appeal_pred"].min(), ml["appeal_pred"].max()
        for g in customs:
            a = appeal_score(g)
            i = df.index[df["game_id"] == g["id"]]
            df.loc[i, "appeal_pred"] = a
            df.loc[i, "appeal_score"] = float(np.clip((a - lo) / (hi - lo), 0, 1)) if hi > lo else 0.5
            df.loc[i, "trend_score"] = np.nan          # game baru: belum punya riwayat tren (cold start)
            df.loc[i, "base_score"] = df.loc[i, "appeal_score"]
    counts = runtime_counts(days=28)
    n = sum(counts.values())
    w_req = min(REQ_MAX_WEIGHT, n / (n + REQ_HALF_WEIGHT)) if n else 0.0
    df["req_28d"] = df["game_id"].map(counts).fillna(0).astype(int)
    df["req_part"] = df["req_28d"] / max(df["req_28d"].max(), 1)
    df["w_req"] = round(w_req, 3)
    df["score"] = (1 - w_req) * df["base_score"].fillna(0) + w_req * df["req_part"]
    df["pred"] = (100 * df["score"]).round(1)
    df = df.sort_values("score", ascending=False).reset_index(drop=True)
    _cache["scores"] = df
    return df


predict_demand = compute_scores   # nama lama


# ---------------------------------------------------------------------------
# library refresh + slot custom
# ---------------------------------------------------------------------------
def refresh_library() -> dict:
    with _lock:
        _cache.clear()
        state = load_state()
        sc = compute_scores()
        pool = {g["id"] for g in GAMES}
        top = [g for g in sc["game_id"] if g in pool]
        old_top = list(state.get("top", []))
        counts = runtime_counts()
        mv = state.get("multiverse")
        if mv:
            gid = mv["id"]
            age_days = (_now() - datetime.fromisoformat(mv["created_at"])).total_seconds() / 86400
            n_req = int(counts.get(gid, 0))
            p = float(sc.set_index("game_id")["score"].get(gid, 0))
            mv.update({"requests": n_req, "pred": round(p, 3), "age_days": round(age_days, 2)})
            if age_days >= MULTIVERSE_GRACE_DAYS and n_req < MULTIVERSE_MIN_REQUESTS:
                state["custom_games"][gid]["status"] = "evicted"
                state["archive"].append({"id": gid, "reason": f"sepi peminat ({n_req} request)",
                                         "at": _now().isoformat(timespec="seconds")})
                _log(state, f"HAPUS: '{mv['name']}' dikeluarkan dari slot custom (sepi peminat).")
                state["multiverse"] = None
        if state["multiverse"] is None and state["queue"]:
            _occupy(state, state["queue"].pop(0))
        if old_top and old_top != top:
            _log(state, "Urutan library berubah: " + " > ".join(top))
        state["top"] = top
        state["updated_at"] = _now().isoformat(timespec="seconds")
        save_state(state)
        return state


def _occupy(state: dict, gid: str) -> None:
    g = state["custom_games"][gid]
    g["status"] = "multiverse"
    state["multiverse"] = {"id": gid, "name": g["name"], "created_at": _now().isoformat(),
                           "requests": 0, "pred": 0.0, "age_days": 0.0}
    _log(state, f"SLOT CUSTOM: '{g['name']}' masuk slot ke-6.")


def add_custom_game(spec: dict) -> tuple[str, str]:
    """Daftarkan game custom yang SUDAH lolos validasi aturan kunci.

    Return (game_id, status): 'multiverse' (masuk slot ke-6) atau 'antri' (slot sedang terisi;
    tetap bisa dimainkan sekarang).
    """
    with _lock:
        state = load_state()
        gid = "c_" + uuid.uuid4().hex[:8]
        spec = {**spec, "id": gid, "custom": True, "status": "baru",
                "created_at": _now().isoformat(timespec="seconds")}
        spec.setdefault("min_players", 3)
        spec.setdefault("modes", ["offline", "online", "hybrid"])
        state["custom_games"][gid] = spec
        if state.get("multiverse") is None:
            _occupy(state, gid)
            status = "multiverse"
        else:
            state["queue"] = (state.get("queue", []) + [gid])[-3:]
            spec["status"] = "antri"
            status = "antri"
            _log(state, f"ANTRI: '{spec['name']}' menunggu slot custom.")
        save_state(state)
        return gid, status


def active_games(state: dict | None = None) -> list[dict]:
    state = state or load_state()
    if not state.get("top"):
        state = refresh_library()
    out = [get_game(gid, state["custom_games"]) for gid in state["top"]]
    if state.get("multiverse"):
        out.append(state["custom_games"][state["multiverse"]["id"]])
    return [g for g in out if g]


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s or "").lower()).strip("_")


def all_games() -> list[dict]:
    return list(GAMES) + list(load_state()["custom_games"].values())


def find_game(game_id: str) -> dict | None:
    """Cari game dari id ATAU nama tampilan (LLM sering kirim 'Kuis Kilat' bukan 'kuis_kilat')."""
    state = load_state()
    g = get_game(game_id, state["custom_games"])
    if g:
        return g
    key = _norm(game_id)
    if not key:
        return None
    games = all_games()
    for g in games:
        if key in (_norm(g["id"]), _norm(g["name"])):
            return g
    for g in games:
        if key in _norm(g["name"]) or _norm(g["name"]) in key:
            return g
    return None


# Sebutan umum yang mungkin DIKETIK host. Cuma buat ngerti maksudnya, ga pernah ditampilin.
SAID_AS = {"tabu_kilat": ("tabu", "taboo"), "undercover": ("undercover",), "werewolf": ("werewolf", "mafia", "serigala"),
           "truth_or_dare": ("truth or dare", "truth and dare", "tod"), "tebak_gambar": ("tebak gambar",),
           "teka_teki_silang": ("tts",), "kuis_kilat": ("kahoot",)}


def games_mentioned(text: str, games: list[dict] | None = None) -> list[dict]:
    """Semua game yang namanya disebut di teks (urut posisi kemunculan)."""
    t = _norm(text)
    hits = []
    for g in all_games() if games is None else games:
        at = [t.find(_norm(g["name"]))] if _norm(g["name"]) else []
        at += [f"_{t}_".find(f"_{_norm(a)}_") for a in SAID_AS.get(g["id"], ())]
        if any(i >= 0 for i in at):
            hits.append((min(i for i in at if i >= 0), g))
    return [g for _, g in sorted(hits, key=lambda x: x[0])]


def game_mentioned(text: str, games: list[dict] | None = None) -> dict | None:
    hits = games_mentioned(text, games)
    return hits[0] if hits else None


# ---------------------------------------------------------------------------
# rekomendasi berdasarkan parameter acara
# ---------------------------------------------------------------------------
# Prior pakar: kecocokan game x jenis acara (lift, 1 = netral). Dipakai selama data in-app masih
# sedikit, lalu otomatis tergeser data nyata (rata-rata berbobot jumlah request).
EVENT_PRIOR = {
    "kuis_kilat":        {"kajian": 1.3, "kelas/sekolah": 1.4, "kantor": 1.1, "keluarga": 0.9, "komunitas": 1.0,
                          "sosialisasi desa": 1.3, "seminar": 1.3},
    "tabu_kilat":        {"kajian": 1.0, "kelas/sekolah": 1.2, "kantor": 1.3, "keluarga": 1.3, "komunitas": 1.2,
                          "sosialisasi desa": 0.9, "seminar": 0.9},
    "satu_frekuensi":    {"kajian": 0.9, "kelas/sekolah": 1.0, "kantor": 1.3, "keluarga": 1.4, "komunitas": 1.3,
                          "sosialisasi desa": 1.0, "seminar": 1.0},
    "undercover":        {"kajian": 0.8, "kelas/sekolah": 1.0, "kantor": 1.2, "keluarga": 1.2, "komunitas": 1.4,
                          "sosialisasi desa": 0.7, "seminar": 0.6},
    "gelombang_pikiran": {"kajian": 0.9, "kelas/sekolah": 0.9, "kantor": 1.3, "keluarga": 1.1, "komunitas": 1.3,
                          "sosialisasi desa": 0.7, "seminar": 0.8},
}
PRIOR_STRENGTH = 20


def _affinity(game: dict, col: str, value: str, rt: pd.DataFrame) -> float:
    key = game.get("base_game") or game["id"]
    prior = EVENT_PRIOR.get(key, game.get("event_prior", {})).get(value, 1.0) if col == "event_type" else 1.0
    if not len(rt) or col not in rt:
        return prior
    base = (rt[col] == value).mean()
    sub = rt[rt["game_id"] == game["id"]]
    n = len(sub)
    if n == 0 or base == 0:
        return prior
    lift = (sub[col] == value).mean() / base
    return (prior * PRIOR_STRENGTH + lift * n) / (PRIOR_STRENGTH + n)


def menu_trend() -> dict:
    """Urutan menu 15 game dari scripts/menu_trend.py (pageviews Wikipedia, aman buat komersial)."""
    if "menu" not in _cache:
        _cache["menu"] = json.loads(MENU_TREND.read_text())
    return _cache["menu"]


def menu() -> list[dict]:
    """15 game buat dipilih sendiri: yang ada data trennya duluan, sisanya rank None ("Pilihan kami")."""
    rank = {r["id"]: r["rank"] for r in menu_trend()["ranked"]}
    return [{"id": g["id"], "name": g["name"], "desc": g["desc"], "min": g["min_players"], "max": g["max_players"],
             "needs_content": bool(g["content"]), "rank": rank.get(g["id"])}
            for g in sorted(MENU_GAMES, key=lambda g: rank.get(g["id"], 99))]


RATING_PRIOR = 10            # penilaian baru kerasa pengaruhnya setelah belasan, bukan dari 1-2 orang
RATING_MAX = 0.1             # geseran skor paling besar, jadi penilaian ga bisa ngalahin kecocokan acara


def rating_shift(ratings: dict[str, tuple[float, int]]) -> dict[str, float]:
    """Geseran skor per game dari penilaian (rata-rata, jumlah), ditarik ke rata-rata semua game kalau datanya dikit."""
    total = sum(n for _, n in ratings.values())
    if not total:
        return {}
    mid = sum(m * n for m, n in ratings.values()) / total
    return {g: float(np.clip((m - mid) * n / (RATING_PRIOR + n) * RATING_MAX, -RATING_MAX, RATING_MAX))
            for g, (m, n) in ratings.items()}


def recommend_menu(params: dict, k: int = 15, ratings: dict[str, tuple[float, int]] | None = None) -> list[dict]:
    """Ranking 15 game menu buat 1 acara. Bentuk hasilnya sama dengan recommend().

    ratings = {game_id: (rata-rata 1-5, jumlah)} dari pemain, dipakai buat ngegeser urutan sedikit.
    """
    ranked = {r["id"]: r for r in menu_trend()["ranked"]}
    recs = recommend(params, k, games=list(MENU_GAMES), pred={gid: r["score"] for gid, r in ranked.items()},
                     rt=pd.DataFrame())           # log request itu punya studio lama, bukan pemain produk ini
    for r in recs:
        t = ranked.get(r["game_id"])
        r["reasons"] = [x for x in r["reasons"] if x not in (RISING, NEUTRAL)]
        if t and (t["rank"] <= 3 or t["dir"] == "naik"):
            r["reasons"].append(f"peringkat {t['rank']} paling dicari" if t["rank"] <= 3 else "lagi naik dicari orang")
        if not t:
            r["reasons"].append("pilihan kami")
        mean, n = (ratings or {}).get(r["game_id"], (0, 0))
        if n >= RATING_PRIOR and mean >= 4.2:
            r["reasons"].append(f"dinilai {mean:.1f} dari 5 sama {n} orang".replace(".", ","))
        r["reasons"] = r["reasons"] or [NEUTRAL]
    shift = rating_shift(ratings or {})
    for r in recs:
        r["score"] = round(r["score"] + shift.get(r["game_id"], 0), 3)
    return sorted(recs, key=lambda r: -r["score"])


TREND_WEIGHT, FIT_WEIGHT, FIT_MAX = 0.45, 0.55, 1.8      # kecocokan acara lebih nentuin daripada tren
RISING, NEUTRAL = "lagi naik daun minggu ini", "cocok sama parameter acara"


def recommend(params: dict, k: int = 3, games: list[dict] | None = None, pred=None,
              rt: pd.DataFrame | None = None) -> list[dict]:
    games = active_games() if games is None else games
    pred = compute_scores().set_index("game_id")["score"] if pred is None else pred
    rt = load_runtime_requests() if rt is None else rt
    players = int(params.get("players") or 10)
    duration = int(params.get("duration_min") or 20)
    has_material = bool(params.get("has_material"))
    res = []
    for g in games:
        base = get_game(g.get("base_game")) if g.get("custom") else g
        if not (base["min_players"] <= players <= g.get("max_players", base["max_players"])):
            continue
        reasons = []
        demand = float(pred.get(g["id"], 0))
        factors = []            # (nama, pengali), ditampilin di halaman jeroan
        if base["ideal_min"] <= players <= base["ideal_max"]:
            factors.append(("orang", 1.15))
            reasons.append(f"pas buat {players} orang")
        if duration < base["duration_min"]:
            factors.append(("durasi", 0.75))
        for col in ("event_type", "location", "topic", "mode"):
            v = params.get(col)
            if v:
                lift = _affinity(g, col, v, rt)
                factors.append((col, float(np.clip(lift, 0.6, 1.6)) ** (1.0 if col == "event_type" else 0.5)))
                if col == "event_type" and lift > 1.15:
                    reasons.append(f"cocok buat acara {v}")
        if has_material:
            factors.append(("materi", 1.25 if base["from_material"] else 0.8))
            if base["from_material"]:
                reasons.append("kontennya bisa dibikin dari materi lu")
        if g.get("custom"):
            reasons.append("game custom di slot ke-6")
        if demand >= 0.6:
            reasons.append(RISING)
        fit = math.prod(x for _, x in factors)
        score = TREND_WEIGHT * demand + FIT_WEIGHT * min(fit, FIT_MAX) / FIT_MAX
        res.append({"game_id": g["id"], "name": g["name"], "base_game": base["id"], "score": round(score, 3),
                    "trend_score": round(100 * demand, 1), "fit": round(fit, 3), "factors": factors,
                    "reasons": reasons or [NEUTRAL]})
    return sorted(res, key=lambda r: -r["score"])[:k]


def rounds_for(duration_min: int, game: dict) -> tuple[int, int]:
    """(jumlah konten yang dibuat, detik per ronde) dari durasi acara, di dalam batas aturan kunci."""
    key = game.get("base_game") or game["id"]
    if game.get("custom"):
        return int(game["rounds"]), int(game["seconds_per_round"])
    fixed = {"werewolf": (0, 120), "tebak_gambar": (20, 75), "bingo": (25, 15), "teka_teki_silang": (16, 300),
             "truth_or_dare": (20, 60), "adu_receh": (12, 60), "si_paling": (12, 12), "siapa_nih": (5, 90),
             "life_update": (10, 180)}
    if key in fixed:
        return fixed[key]
    if key == "kibul":
        return int(np.clip(duration_min // 3, 3, 8)), 45
    per = {"kuis_kilat": (15, 30), "tabu_kilat": (60, 0), "satu_frekuensi": (25, 60),
           "undercover": (60, 0), "gelombang_pikiran": (45, 0)}[key]
    sec, cycle = per
    if key == "tabu_kilat":
        return 20, sec          # kartu kata (1 giliran ~6 kartu)
    if key == "undercover":
        return 4, sec           # pasangan kata (1 ronde = 1 pasangan)
    if key == "gelombang_pikiran":
        return 8, sec           # spektrum (1 giliran = 1 spektrum)
    n = int(np.clip(duration_min * 60 * 0.6 // cycle, 3, 15))
    return n, sec
