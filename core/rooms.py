"""Room game di web arena (folder web/, model Sigmagenk Arena): Streamlit cuma MENULIS room ke Firebase.

Alur: agent/form -> konten dibuat (core/generator.py) -> room ditulis ke Firebase Realtime Database
lewat REST (PUT rooms/<KODE>.json) -> link HOST (laptop) + link PESERTA (HP) + QR.
Selama game jalan, semua realtime terjadi antara browser & Firebase (listener per path, timer pakai jam
server, host-authoritative). Server Streamlit ga ikut nanggung beban realtime.

Secrets (Streamlit secrets / env):
  FIREBASE_DB_URL  URL Realtime Database (Spark/gratis), mis. https://xxx-default-rtdb.asia-southeast1.firebasedatabase.app
  WEB_URL          alamat web arena di Netlify, mis. https://ai-game-arena.netlify.app
Tanpa FIREBASE_DB_URL: mode MOCK. Isi room ditempel di link host (#init=...), lalu web ?mock=1 menyimpannya
di localStorage. Cocok buat coba lokal di 1 browser (tab host + tab peserta).
"""
from __future__ import annotations

import base64
import json
import random
import secrets as pysecrets
import string
import time
from urllib.parse import urlencode

import requests

from .llm import _secret

CODE_WORDS = ["KUIS", "SERU", "GASS", "MABAR", "KOPI", "CILOK", "TAHU", "BAKSO", "RAME", "HORE", "JUARA",
              "KUBU", "SAMBA", "GURU", "OTAK"]
TIMEOUT = 10
# engine web -> kunci timer yang diatur dari detik per ronde (lihat `timers` di web/js/games/*.js)
TIMER_KEY = {"kuis": "q", "frekuensi": "q", "tabu": "turn", "undercover": "vote", "gelombang": "guess"}


def db_url() -> str:
    return (_secret("FIREBASE_DB_URL") or "").strip().rstrip("/")


def web_url() -> str:
    return (_secret("WEB_URL") or "http://localhost:8000").strip().rstrip("/")


def is_mock() -> bool:
    return not db_url()


def _new_code(rnd: random.Random) -> str:
    w = rnd.choice(CODE_WORDS)
    code = (w + "".join(rnd.choice(string.digits) for _ in range(5)))[:5]
    return code


def _exists(code: str) -> bool:
    r = requests.get(f"{db_url()}/rooms/{code}/meta/createdAt.json", timeout=TIMEOUT)
    r.raise_for_status()
    return r.json() is not None


def build_payload(game: dict, items: list[dict], sec: int, params: dict, meta: dict, token: str,
                  now_ms: int | None = None) -> dict:
    """Isi 1 room persis seperti yang dibaca web/js/app.js."""
    from .catalog import engine_of, get_game
    eng = engine_of(game)
    now = now_ms if now_ms is not None else {".sv": "timestamp"}
    ai = {"game": eng["engine"], "game_id": game["id"], "name": game["name"], "rounds": len(items),
          "sec": int(sec), "topic": params.get("topic", ""), "provider": meta.get("provider", ""),
          "doc": meta.get("doc", "")}
    if game.get("custom"):
        base = get_game(game["base_game"])
        ai["custom"] = {"name": game["name"], "emoji": "🧪", "blurb": game.get("desc", ""),
                        "steps": list(game.get("rules", []))[:7], "base": base["name"]}
    return {
        "meta": {"host": token, "createdAt": now, "ai": ai, "timers": {eng["engine"]: {TIMER_KEY[eng["engine"]]: int(sec)}},
                 "say": {"text": f"Room {game['name']} siap! Scan QR atau ketik kode room di HP.", "ts": now}},
        "stage": {"g": "menu", "k": "menu_0", "at": now},
        "teams": {"A": 0, "B": 0},
        "content": {eng["content"]: items},
    }


def links(code: str, token: str, payload: dict | None = None) -> tuple[str, str]:
    base = web_url() + "/"
    if is_mock():
        host = base + "?" + urlencode({"r": code, "host": 1, "t": token, "mock": 1})
        if payload is not None:
            raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
            host += "#init=" + base64.urlsafe_b64encode(raw).decode().rstrip("=")
        return host, base + "?" + urlencode({"r": code, "mock": 1})
    return base + "?" + urlencode({"r": code, "host": 1, "t": token}), base + "?" + urlencode({"r": code})


def create_room(game: dict, items: list[dict], sec: int, params: dict, meta: dict) -> dict:
    """Tulis room ke Firebase (atau siapkan link mock). Return info room untuk agent & UI."""
    rnd = random.Random(pysecrets.randbits(64))
    token = pysecrets.token_urlsafe(8)
    if is_mock():
        code = _new_code(rnd)
        payload = build_payload(game, items, sec, params, meta, token, now_ms=int(time.time() * 1000))
        host, player = links(code, token, payload)
        backend = "mock (tanpa Firebase, 1 browser)"
    else:
        code = None
        for _ in range(8):
            c = _new_code(rnd)
            if not _exists(c):
                code = c
                break
        if code is None:
            raise RuntimeError("Gagal dapet kode room yang kosong, coba lagi.")
        payload = build_payload(game, items, sec, params, meta, token)
        r = requests.put(f"{db_url()}/rooms/{code}.json", json=payload, timeout=TIMEOUT)
        r.raise_for_status()
        host, player = links(code, token)
        backend = "firebase"
    return {"room_code": code, "host_url": host, "player_url": player, "backend": backend}
