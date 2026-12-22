"""Room game di web arena (folder web/, model Sigmagenk Arena): Streamlit cuma MENULIS room ke Firebase.

Alur: agent/form -> konten dibuat (core/generator.py) -> room ditulis ke Firebase Realtime Database
lewat REST (PUT rooms/<KODE>.json) -> link HOST (laptop) + link PESERTA (HP) + QR.
Selama game jalan, semua realtime terjadi antara browser & Firebase (listener per path, timer pakai jam
server, host-authoritative). Server Streamlit ga ikut nanggung beban realtime.

Keamanan: database dikunci rules (database.rules.json) + Firebase Anonymous Auth. Studio login anonim lewat REST
(identitytoolkit), lalu nulis room + token host rahasia (roomsecrets/<KODE>, ga bisa dibaca siapa pun) dalam satu
PATCH atomik. Cuma uid yang terdaftar di rooms/<KODE>/hosts yang boleh ngubah room.

Secrets (Streamlit secrets / env):
  FIREBASE_DB_URL  URL Realtime Database (Spark/gratis), mis. https://xxx-default-rtdb.asia-southeast1.firebasedatabase.app
  FIREBASE_API_KEY Web API key project Firebase (bukan rahasia, sama dengan apiKey di web/js/config.js).
                   Kosong + DB_URL = DB capstone -> pakai apiKey publik bawaan di bawah.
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
SIGNUP_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signUp"
REFRESH_URL = "https://securetoken.googleapis.com/v1/token"
# Config web publik project capstone (sama dengan web/js/config.js). apiKey web Firebase memang dikirim ke browser.
CAPSTONE_DB = "https://ai-game-arena-capstone-default-rtdb.asia-southeast1.firebasedatabase.app"
CAPSTONE_WEB_API_KEY = "AIzaSyB_KpS5VAqxzPAQsgFSpIqnR_6X6pogvFI"
_AUTH: dict = {}
# engine web -> kunci timer yang diatur dari detik per ronde (lihat `timers` di web/js/games/*.js)
TIMER_KEY = {"kuis": "q", "frekuensi": "q", "tabu": "turn", "undercover": "vote", "gelombang": "guess",
             "werewolf": "day", "gambar": "draw", "bingo": "clue", "tts": "total", "tod": "do", "kibul": "write",
             "receh": "write", "sipaling": "vote", "siapa": "collect", "life": "talk"}


def db_url() -> str:
    return (_secret("FIREBASE_DB_URL") or "").strip().rstrip("/")


def web_url() -> str:
    return (_secret("WEB_URL") or "http://localhost:8000").strip().rstrip("/")


def is_mock() -> bool:
    return not db_url()


def api_key() -> str:
    k = (_secret("FIREBASE_API_KEY") or "").strip()
    if not k and db_url() == CAPSTONE_DB:
        k = CAPSTONE_WEB_API_KEY
    return k


def _auth() -> dict | None:
    """Login anonim studio ke Firebase Auth (REST). Token di-cache & di-refresh, jadi ga bikin akun tiap room."""
    key = api_key()
    if not key:
        return None                       # DB lama tanpa auth (rules terbuka)
    now = time.time()
    if _AUTH.get("key") == key and _AUTH.get("exp", 0) > now + 120:
        return _AUTH
    if _AUTH.get("key") == key and _AUTH.get("refresh"):
        try:
            r = requests.post(REFRESH_URL, params={"key": key}, timeout=TIMEOUT,
                              data={"grant_type": "refresh_token", "refresh_token": _AUTH["refresh"]})
            r.raise_for_status()
            d = r.json()
            _AUTH.update(uid=d["user_id"], tok=d["id_token"], refresh=d["refresh_token"],
                         exp=now + int(d.get("expires_in", 3600)))
            return _AUTH
        except Exception:
            pass
    r = requests.post(SIGNUP_URL, params={"key": key}, json={"returnSecureToken": True}, timeout=TIMEOUT)
    r.raise_for_status()
    d = r.json()
    _AUTH.clear()
    _AUTH.update(key=key, uid=d["localId"], tok=d["idToken"], refresh=d["refreshToken"],
                 exp=now + int(d.get("expiresIn", 3600)))
    return _AUTH


def _params(a: dict | None) -> dict:
    return {"auth": a["tok"]} if a else {}


def _new_code(rnd: random.Random) -> str:
    w = rnd.choice(CODE_WORDS)
    code = (w + "".join(rnd.choice(string.digits) for _ in range(5)))[:5]
    return code


def _exists(code: str, a: dict | None = None) -> bool:
    r = requests.get(f"{db_url()}/rooms/{code}/meta/createdAt.json", params=_params(a), timeout=TIMEOUT)
    r.raise_for_status()
    return r.json() is not None


def build_payload(game: dict, items: list[dict], sec: int, params: dict, meta: dict,
                  now_ms: int | None = None) -> dict:
    """Isi 1 room persis seperti yang dibaca web/js/app.js. Token host TIDAK ikut (disimpan terpisah, rahasia)."""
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
    limit = {"limit": int(params["limit"])} if params.get("limit") else {}      # maks pemain dari paket host
    return {
        "meta": {**limit, "createdAt": now, "ai": ai, "timers": {eng["engine"]: {TIMER_KEY[eng["engine"]]: int(sec)}},
                 "say": {"text": f"Room {game['name']} siap! Scan QR atau ketik kode room di HP.", "ts": now}},
        "stage": {"g": "menu", "k": "menu_0", "at": now},
        "teams": {"A": 0, "B": 0},
        "content": {eng["content"]: items} if items else None,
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
    token = pysecrets.token_urlsafe(12)
    if is_mock():
        code = _new_code(rnd)
        payload = build_payload(game, items, sec, params, meta, now_ms=int(time.time() * 1000))
        host, player = links(code, token, payload)
        backend = "mock (tanpa Firebase, 1 browser)"
    else:
        a = _auth()
        payload = build_payload(game, items, sec, params, meta)
        if a:
            payload["hosts"] = {a["uid"]: token}
        code = None
        for _ in range(8):
            c = _new_code(rnd)
            if _exists(c, a):
                continue
            # 1 PATCH atomik dari root: isi room + token rahasia. Rules nolak kalau kode udah dipakai orang.
            r = requests.patch(f"{db_url()}/.json", params=_params(a), timeout=TIMEOUT,
                               json={f"rooms/{c}": payload, f"roomsecrets/{c}": token})
            if r.status_code in (401, 403):
                continue
            r.raise_for_status()
            code = c
            break
        if code is None:
            raise RuntimeError("Gagal dapet kode room yang kosong / ditolak database, coba lagi.")
        host, player = links(code, token)
        backend = "firebase"
    return {"room_code": code, "host_url": host, "player_url": player, "backend": backend}
