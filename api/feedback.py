"""Penilaian dari arena, dan apa yang dilakuin sama penilaian itu.

Penilaian dipakai di tiga tempat: urutan rekomendasi (ratings), instruksi pembuat soal (hints), dan pantauan drift
(api/monitor.py). Semuanya nunggu jumlah minimal dari beberapa room dulu, jadi satu room iseng ga ngubah apa-apa.
"""
from __future__ import annotations

import hashlib
import logging
import threading
from collections import defaultdict
from urllib.parse import quote

import requests
from cachetools import TTLCache, cached
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from core import complaints
from core.catalog import MENU_GAMES
from core.rooms import db_url

from .db import Feedback, Session, now
from .plans import DAY

log = logging.getLogger("arena")
KEEP_COMMENT = 180 * DAY
MAX_PER_ROOM, MAX_PER_DAY = 200, 3000        # rem spam: login anonim gratis dibikin
MIN_REVIEWS, MIN_ROOMS = 8, 2                # sebelum keluhan boleh ngubah pembuat soal
HINT_SHARE = 0.25                            # minimal segini bagian penilai yang ngeluhin hal yang sama
GAME_OF_ENGINE = {g["engine"]: g["id"] for g in MENU_GAMES}
_cache: TTLCache = TTLCache(maxsize=1, ttl=300)


class FeedbackIn(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9]{4,6}$")
    game: str = Field(max_length=20)                 # id engine di web/js/games
    rating: int = Field(ge=1, le=5)
    tags: list[str] = Field([], max_length=len(complaints.TAGS))
    comment: str = Field("", max_length=300)


def _room(code: str, uid: str, token: str) -> tuple[str, dict]:
    """(peran, info room) dibaca langsung dari Firebase pakai token orangnya. Yang ga ada di room itu ditolak."""
    def get(path: str):
        r = requests.get(f"{db_url()}/rooms/{code}/{path}.json", params={"auth": token}, timeout=8)
        r.raise_for_status()
        return r.json()
    try:
        me = quote(uid, safe="")
        role = "peserta" if get(f"players/{me}/joinedAt") else "host" if get(f"hosts/{me}") else ""
        ai = (get("meta/ai") or {}) if role else {}
    except requests.RequestException as e:           # pesan error-nya bisa berisi token, jadi cuma jenisnya yang dicatat
        log.warning("cek room buat penilaian gagal: %s", type(e).__name__)
        raise HTTPException(503, "Penilaiannya belum kekirim. Coba lagi sebentar.") from None
    if not role:
        raise HTTPException(403, "Penilaian cuma bisa dari orang yang ada di room.")
    return role, ai


def drop_old_comments() -> None:
    """Janji di web/syarat.html. Dipanggil tiap server nyala dan tiap ada penilaian masuk."""
    with Session.begin() as s:
        s.execute(update(Feedback).where(Feedback.created_at < now() - KEEP_COMMENT, Feedback.comment != "").values(comment=""))


def save(body: FeedbackIn, uid: str, token: str) -> str:
    if body.game not in GAME_OF_ENGINE:
        raise HTTPException(422, "Game ga dikenal.")
    if not db_url():
        raise HTTPException(503, "Penilaian belum bisa dikirim.")
    role, ai = _room(body.code, uid, token)
    from_studio = ai.get("game") == body.game        # selain itu room manual, pakai soal bawaan web
    values = {
        "room_code": body.code, "role": role, "rating": body.rating, "comment": body.comment.strip(),
        "game_id": str(ai.get("game_id") or "")[:40] if from_studio else GAME_OF_ENGINE[body.game],
        "content_by": str(ai.get("provider") or "")[:80] if from_studio else "bawaan",
        "tags": [t for t in complaints.TAGS if t in body.tags], "auto_tags": [], "auto_by": "", "created_at": now(),
    }
    key = hashlib.sha256(f"{uid}:{body.code}:{body.game}".encode()).hexdigest()
    drop_old_comments()
    try:
        with Session.begin() as s:
            row = s.get(Feedback, key)
            if row is None:
                count = select(func.count()).select_from(Feedback)
                if s.scalar(count.where(Feedback.room_code == body.code, Feedback.created_at > now() - DAY)) >= MAX_PER_ROOM \
                        or s.scalar(count.where(Feedback.created_at > now() - DAY)) >= MAX_PER_DAY:
                    raise HTTPException(429, "Penilaian hari ini udah penuh. Makasih ya!")
                s.add(Feedback(id=key, **values))
            else:
                for k, v in values.items():
                    setattr(row, k, v)
    except IntegrityError:                           # dipencet dua kali barengan, yang pertama udah masuk
        pass
    return key


def read_comment(row_id: str) -> None:
    with Session() as s:
        row = s.get(Feedback, row_id)
    if row is None or not row.comment:
        return
    tags, by = complaints.read(row.comment)
    with Session.begin() as s:                       # komentarnya bisa aja udah diganti orangnya selama AI baca
        s.execute(update(Feedback).where(Feedback.id == row_id, Feedback.comment == row.comment)
                  .values(auto_tags=tags, auto_by=by[:60]))


def recent(days: int, until_days: int = 0) -> list[Feedback]:
    t = now()
    with Session() as s:
        return list(s.scalars(select(Feedback).where(Feedback.created_at > t - days * DAY,
                                                     Feedback.created_at <= t - until_days * DAY)
                              .order_by(Feedback.created_at.desc())))


def all_tags(row: Feedback) -> set[str]:
    return set(row.tags) | set(row.auto_tags)


@cached(_cache, lock=threading.Lock())
def _summary() -> dict[str, dict]:
    """Per game, 90 hari terakhir: rata-rata, jumlah penilai, jumlah room, hitungan keluhan."""
    out: dict[str, dict] = defaultdict(lambda: {"sum": 0, "n": 0, "rooms": set(), "tags": defaultdict(int)})
    for r in recent(90):
        g = out[r.game_id]
        g["sum"] += r.rating
        g["n"] += 1
        g["rooms"].add(r.room_code)
        for t in all_tags(r):
            g["tags"][t] += 1
    return out


def ratings() -> dict[str, tuple[float, int]]:
    return {gid: (g["sum"] / g["n"], g["n"]) for gid, g in _summary().items() if len(g["rooms"]) >= MIN_ROOMS}


def hints(game_id: str) -> tuple[str, ...]:
    """Instruksi tambahan buat pembuat soal, kalau keluhan yang sama udah cukup banyak."""
    g = _summary().get(game_id)
    if not g or g["n"] < MIN_REVIEWS or len(g["rooms"]) < MIN_ROOMS:
        return ()
    often = {t for t in complaints.HINTS if g["tags"][t] >= HINT_SHARE * g["n"]}
    if {"susah", "gampang"} <= often:                # dua-duanya rame: berarti campur, jangan digeser ke mana-mana
        often -= {"susah", "gampang"}
    return tuple(complaints.HINTS[t] for t in complaints.HINTS if t in often)
