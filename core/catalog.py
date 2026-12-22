"""Katalog game library: 5 game dari Data Engineering + 1 slot game custom.

Sumber kebenaran: data_engineering/catalog/games_catalog.json (dibuat Data Engineer).
Tiap game dimainkan di web arena (folder web/, model Sigmagenk Arena) dengan engine-nya sendiri.
Game custom (slot ke-6) WAJIB memakai salah satu dari 5 engine ini sebagai game dasar, jadi AI
tidak pernah menulis kode: AI cuma mengisi nama, aturan, dan konten yang lolos validasi.
"""
from __future__ import annotations

import json
from functools import lru_cache

from .config import ROOT

CATALOG_PATH = ROOT / "data_engineering" / "catalog" / "games_catalog.json"

# game_id (katalog) -> engine di web/js/games/*.js + jenis konten yang dibuat generator
ENGINES: dict[str, dict] = {
    "kuis_kilat":        {"engine": "kuis",       "emoji": "⚡", "content": "quiz",
                          "content_desc": "soal pilihan ganda 4 opsi dari materi"},
    "tabu_kilat":        {"engine": "tabu",       "emoji": "🚫", "content": "tabu",
                          "content_desc": "kata rahasia + 4 kata terlarang"},
    "satu_frekuensi":    {"engine": "frekuensi",  "emoji": "🧠", "content": "herd",
                          "content_desc": "pertanyaan terbuka, jawaban mayoritas menang"},
    "undercover":        {"engine": "undercover", "emoji": "🕵️", "content": "undercover",
                          "content_desc": "pasangan kata mirip (warga vs penyusup)"},
    "gelombang_pikiran": {"engine": "gelombang",  "emoji": "🎚️", "content": "spectrum",
                          "content_desc": "spektrum dua kutub (kiri vs kanan)"},
}
BASE_GAMES = {gid: f"{e['emoji']} {e['content_desc']}" for gid, e in ENGINES.items()}
MECHANICS = BASE_GAMES   # nama lama, dipakai validator & UI


@lru_cache(maxsize=1)
def _raw() -> dict:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def _to_game(g: dict) -> dict:
    e = ENGINES[g["game_id"]]
    return {"id": g["game_id"], "name": g["name"], "desc": g["description"], "how_to_play": g["how_to_play"],
            "mechanic": g["game_id"], "engine": e["engine"], "emoji": e["emoji"], "content": e["content"],
            "min_players": g["players_min"], "max_players": g["players_max"],
            "ideal_min": g["players_ideal_min"], "ideal_max": g["players_ideal_max"],
            "duration_min": g["duration_min"], "team_based": g["team_based"],
            "conversation_depth": g["conversation_depth"], "physical_intensity": g["physical_intensity"],
            "from_material": g["customizable_from_material"], "timers": g["default_timers_s"],
            "modes": ["offline", "online", "hybrid"]}


@lru_cache(maxsize=1)
def games() -> tuple[dict, ...]:
    return tuple(_to_game(g) for g in _raw()["games"] if g["game_id"] in ENGINES)


GAMES: list[dict] = list(games())
GAME_BY_ID = {g["id"]: g for g in GAMES}


# Menu 15 game (arena + studio berbayar): 5 game library di atas + 10 game tambahan yang engine-nya juga beneran ada.
# GAMES sengaja tetap 5, karena skor ML, ground truth, dan game dasar buat game custom dikunci ke situ.
def _to_menu_game(m: dict) -> dict:
    if m["game_id"] in GAME_BY_ID:
        return {**GAME_BY_ID[m["game_id"]], "wiki": m["wiki"]}
    return {"id": m["game_id"], "name": m["name"], "desc": m["description"], "engine": m["engine"], "emoji": m["emoji"],
            "content": m["content"], "min_players": m["players_min"], "max_players": m["players_max"],
            "ideal_min": m["players_ideal_min"], "ideal_max": m["players_ideal_max"], "duration_min": m["duration_min"],
            "team_based": m["team_based"], "conversation_depth": m["conversation_depth"],
            "from_material": m["customizable_from_material"], "event_prior": m["event_prior"], "wiki": m["wiki"],
            "modes": ["offline", "online", "hybrid"]}


MENU_GAMES: tuple[dict, ...] = tuple(
    _to_menu_game(m) for m in json.loads(CATALOG_PATH.with_name("menu_games.json").read_text(encoding="utf-8"))["games"])
MENU_BY_ID = {g["id"]: g for g in MENU_GAMES}


def get_game(game_id: str, extra: dict | None = None) -> dict | None:
    """Cari game di library, atau di dict tambahan (game custom slot ke-6)."""
    if game_id in GAME_BY_ID:
        return GAME_BY_ID[game_id]
    if game_id in MENU_BY_ID:
        return MENU_BY_ID[game_id]
    if extra and game_id in extra:
        return extra[game_id]
    return None


def engine_of(game: dict) -> dict:
    """Engine web + jenis konten untuk game library atau custom (custom ikut game dasarnya)."""
    gid = game.get("base_game") or game["id"]
    return ENGINES.get(gid) or MENU_BY_ID[gid]
