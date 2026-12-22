"""Chat "Game Master": host ngobrol, AI ngusulin game. Room baru dibuat setelah host klik tombolnya.

Satu pesan = satu panggilan AI, jadi hemat kuota. AI cuma milih game dan parameter; kalau AI penuh atau mati,
aturan sederhana di _offline() yang jawab. Isi chat ga disimpan di server.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from core import brands, library
from core.agent import (ASK_DETAILS, conversation_params, is_game_request, normalize_params, wants_alt, wants_design)
from core.catalog import MENU_GAMES, get_game
from core.config import EVENT_TYPES
from core.llm import provider_names, structured

from . import entitlements, feedback, settings
from .db import ChatUse, CustomGame, Session, User

log = logging.getLogger("arena")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)


class ChatIn(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=12)
    players: int = Field(12, ge=2, le=60)
    duration_min: int = Field(20, ge=5, le=60)
    event_type: str = Field("komunitas", max_length=40)
    topic: str = Field("", max_length=80)
    material: str = Field("", max_length=120)          # nama file yang dilampirin, isinya dikirim waktu bikin room


class Turn(BaseModel):
    """Jawaban terstruktur dari AI."""
    reply: str = Field(description="jawaban ke host, 1-3 kalimat, bahasa Indonesia santai")
    action: Literal["chat", "room", "custom"] = Field(
        description="room = usulin satu game yang ada; custom = host mau game baru yang belum ada; chat = cuma jawab")
    game_id: str = Field("", description="id dari daftar game, wajib kalau action=room")
    idea: str = Field("", description="ringkasan ide game baru, wajib kalau action=custom")
    players: int | None = Field(None, description="jumlah pemain kalau host nyebut")
    duration_min: int | None = Field(None, description="durasi dalam menit kalau host nyebut")
    event_type: str | None = Field(None, description="salah satu jenis acara kalau host nyebut")
    topic: str | None = Field(None, description="topik materi kalau host nyebut, maks 80 karakter")


SYSTEM = f"""Kamu Game Master di Sigmagenk Arena. Kamu bantu host acara milih game party yang dimainkan peserta dari HP.
- Kalau host minta game atau ngasih info acara, langsung usulin SATU game dari daftar (action=room). Jangan nanya lebih
  dari sekali; info yang kosong pakai nilai form. Sebut nama gamenya dan alasan singkat.
- Kalau host minta game lain, pilih yang belum diusulin.
- Kalau host mau game baru atau punya ide aturan sendiri, action=custom dan tulis idenya di idea.
- Kalau cuma nyapa atau nanya, action=chat.
- Room BELUM jadi. Host harus klik tombol di bawah jawabanmu. Jangan bilang room udah dibuat, jangan nulis link atau kode.
- Jenis acara yang ada: {", ".join(EVENT_TYPES)}.
- {brands.PROMPT_RULE} Nama game di daftar boleh disebut apa adanya.
- Jangan ngarang data, harga, atau fitur. Tolak sopan permintaan di luar urusan game acara."""


def _count_message(user_id: str) -> tuple[int, bool]:
    """Catat 1 pesan. Return (sisa jatah hari ini, boleh pakai AI)."""
    day = datetime.now(entitlements.WIB).date().isoformat()
    with Session.begin() as s:
        s.execute(select(User.id).where(User.id == user_id).with_for_update())
        limit = entitlements.current_plan(s, user_id).limits.chats
        row = s.get(ChatUse, (user_id, day)) or ChatUse(user_id=user_id, day=day, n=0)
        if row.n >= limit:
            raise HTTPException(429, f"Jatah chat hari ini udah habis ({limit} pesan). Lu masih bisa bikin room lewat form.")
        total = s.scalar(select(func.sum(ChatUse.n)).where(ChatUse.day == day)) or 0
        row.n += 1
        s.add(row)
        return limit - row.n, total < settings.CHAT_DAILY_TOTAL


def _prompt(body: ChatIn, games: list[dict]) -> str:
    daftar = "\n".join(f"- {g['id']}: {g['name']}. {g['desc']} ({g['why']})" for g in games)
    obrolan = "\n".join(f"{'HOST' if m.role == 'user' else 'KAMU'}: {m.content}" for m in body.messages)
    return (f"Daftar game, urut dari yang paling cocok:\n{daftar}\n\n"
            f"Isi form sekarang: {body.players} pemain, {body.duration_min} menit, acara {body.event_type}, "
            f"topik {body.topic or '-'}, materi {body.material or 'belum ada'}.\n\nObrolan:\n{obrolan}")


def _offline(body: ChatIn, games: list[dict]) -> Turn:
    history = [m.model_dump() for m in body.messages]
    text = history[-1]["content"]
    prev = next((m["content"] for m in reversed(history[:-1]) if m["role"] == "assistant"), "")
    if not is_game_request(text, prev) and not library.game_mentioned(text, games):
        return Turn(reply=ASK_DETAILS.replace("*", ""), action="chat")
    if wants_design(text):
        return Turn(reply="Boleh, kita bikin game baru dari ide itu.", action="custom", idea=text[:500])
    named = None if wants_alt(text) else library.game_mentioned(text, games) or library.game_mentioned(prev, games)
    seen = {g["id"] for m in history[:-1] if m["role"] == "assistant" for g in library.games_mentioned(m["content"], games)}
    pick = next((g for g in games if named and g["id"] == named["id"]), None) \
        or next((g for g in games if g["id"] not in seen), games[0])
    p = conversation_params(history)
    return Turn(reply=f"Coba {pick['name']}: {pick['desc']}", action="room", game_id=pick["id"],
                **{k: p.get(k) for k in ("players", "duration_min", "event_type", "topic")})


def answer(user_id: str, body: ChatIn) -> dict:
    if body.messages[-1].role != "user" or not body.messages[-1].content.strip():
        raise HTTPException(422, "Tulis pesannya dulu ya.")
    left, ai_ok = _count_message(user_id)
    with Session() as s:
        limits = entitlements.current_plan(s, user_id).limits
        own = [g.spec for g in s.scalars(select(CustomGame).where(CustomGame.user_id == user_id))] \
            if limits.custom_games else []
    form = body.model_dump(include={"players", "duration_min", "event_type", "topic"})
    recs = library.recommend_menu({**normalize_params(form), "has_material": bool(body.material)}, ratings=feedback.ratings())
    games = [{"id": r["game_id"], "name": r["name"], "desc": game["desc"], "why": ", ".join(r["reasons"])}
             for r in recs if (game := get_game(r["game_id"]))]
    if not games:              # isi form ga cocok buat game mana pun, mis. cuma 2 pemain
        games = [{"id": g["id"], "name": g["name"], "desc": g["desc"], "why": f"mulai {g['min_players']} pemain"}
                 for g in MENU_GAMES]
    games += [{"id": g["id"], "name": g["name"], "desc": g["desc"], "why": "game custom punya host"} for g in own]

    turn = None
    if ai_ok and provider_names():
        turn, info = structured(Turn, SYSTEM, _prompt(body, games), temperature=0.4, purpose="chat")
        if turn is None:
            log.warning("chat dijawab tanpa AI: %s", info)
    by_ai = turn is not None
    turn = turn or _offline(body, games)

    out = {"reply": turn.reply.strip()[:1500], "by_ai": by_ai, "left": left, "proposal": None}
    if turn.action == "custom":
        out["proposal"] = {"kind": "custom", "idea": (turn.idea.strip() or body.messages[-1].content)[:500]}
    elif turn.action == "room":
        # AI cuma boleh milih dari daftar; id ngarang diganti rekomendasi teratas
        game = next((g for g in games if g["id"] == turn.game_id), games[0])
        said = {k: v for k in form if (v := getattr(turn, k))}
        p = normalize_params({**form, **said})
        out["proposal"] = {"kind": "room", "game_id": game["id"], "name": game["name"], "desc": game["desc"],
                           **{k: p[k] for k in form}}
    return out
