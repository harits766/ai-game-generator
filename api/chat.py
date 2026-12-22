"""Chat "Game Master": agent LangChain yang nanya kebutuhan acara, ngecek data lewat tools, terus rekomendasiin 3 game.

Room baru dibuat setelah host klik tombolnya, jadi agent ga pernah motong kuota. Satu pesan biasanya 2 panggilan model:
sekali buat manggil tools pencari data, sekali buat rekomendasikan() yang langsung nutup giliran. Kalau AI penuh atau
mati, aturan sederhana di _offline() makai tool pencari yang sama. Isi chat ga disimpan di server.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Iterator, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from core import brands, library
from core.agent import (ASK_DETAILS, conversation_params, is_game_request, normalize_params, wants_alt, wants_design)
from core.catalog import MENU_GAMES, get_game
from core.config import EVENT_TYPES
from core.lc_agent import stream_agent
from core.llm import chat_models, provider_names

from . import entitlements, feedback, settings
from .db import ChatUse, CustomGame, Session, User

log = logging.getLogger("arena")
PICKS = 3
MAX_CALLS = 4                      # panggilan model per pesan, termasuk kalau agent nyari data dua kali
FIELDS = ("players", "duration_min", "event_type", "topic")
FINAL = ("rekomendasikan", "rancang_game")
NOTE = re.compile(r"\s*\[usulan:[^\]]*\]")      # catatan dari halaman di riwayat chat, kadang ditiru AI
BULAN = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November",
         "Desember")
TALK = ("ringan, ga perlu cerita pribadi", "ada ngobrol dan diskusi", "ngobrol dalam, saling cerita")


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


SYSTEM = f"""Kamu Game Master di Sigmagenk Arena. Kamu bantu host yang bingung milih game party. Peserta main dari HP.

Cara kerja:
1. Kalau host cuma nyapa atau kebutuhannya belum kebayang sama sekali, jangan panggil tool. Tanya SATU pertanyaan singkat
   soal acaranya. Jangan nanya lebih dari sekali; info yang kosong pakai isi form.
2. Kalau udah kebayang, panggil cari_game, cek_tren, dan cek_penilaian BARENGAN dalam satu langkah.
3. Dari hasilnya, langsung panggil rekomendasikan dengan TEPAT {PICKS} game. Cocokin sama suasana yang host mau, bukan cuma
   urutan skornya. Tiap alasan nyambungin game itu ke kebutuhan host, maksimal 15 kata, dan cuma pakai fakta dari tool.
4. Kalau host nyebut satu game, taruh itu paling atas. Kalau minta yang lain, jangan ulang game yang udah diusulin.
5. Kalau host mau game baru atau punya aturan sendiri, panggil rancang_game.

Aturan: bahasa Indonesia santai (lu/gue). Room BELUM jadi, host yang klik tombolnya, jadi jangan bilang room udah dibuat
dan jangan nulis link atau kode. Jangan ngarang data, harga, atau fitur. Tolak sopan permintaan di luar urusan game acara.
{brands.PROMPT_RULE} Nama game dari tool boleh disebut apa adanya."""


def _count_message(user_id: str) -> tuple[int, bool]:
    """Catat 1 pesan. Return (sisa jatah hari ini, boleh pakai AI)."""
    day = datetime.now(entitlements.WIB).date().isoformat()
    with Session.begin() as s:
        s.execute(select(User.id).where(User.id == user_id).with_for_update())
        limit = entitlements.current_plan(s, user_id).limits.chats
        row = s.get(ChatUse, (user_id, day)) or ChatUse(user_id=user_id, day=day, n=0)
        if row.n >= limit:
            raise HTTPException(429, f"Jatah chat hari ini udah habis ({limit} pesan). Lu masih bisa pilih game sendiri dari menu.")
        total = s.scalar(select(func.sum(ChatUse.n)).where(ChatUse.day == day)) or 0
        row.n += 1
        s.add(row)
        return limit - row.n, total < settings.CHAT_DAILY_TOTAL


def _already_offered(messages: list[Message], games: list[dict]) -> set[str]:
    """Host minta yang lain: game yang udah diusulin ga ditawarin lagi, selama sisanya masih cukup buat dipilih."""
    text = messages[-1].content
    if not wants_alt(text):
        return set()
    old = [g["id"] for m in reversed(messages[:-1]) if m.role == "assistant" for g in library.games_mentioned(m.content, games)]
    return set(dict.fromkeys(old[:6])) - {g["id"] for g in library.games_mentioned(text, games)}


class Tools:
    """Tools buat satu pesan. `games` = semua game yang boleh dipilih host ini, `said` = kebutuhan yang udah ketahuan."""

    def __init__(self, body: ChatIn, own: list[dict]):
        self.form = body.model_dump(include=set(FIELDS))
        self.material = bool(body.material)
        self.ratings = feedback.ratings()
        self.own = own
        self.games = {g["id"]: g for g in (*MENU_GAMES, *own)}
        self.skip = _already_offered(body.messages, list(self.games.values()))

    def params(self, said: dict) -> dict:
        p = normalize_params({**self.form, **{k: v for k in FIELDS if (v := said.get(k))}})
        return {k: p[k] for k in FIELDS}

    def cari_game(self, **said) -> dict:
        p = self.params(said)
        recs = library.recommend_menu({**p, "has_material": self.material}, ratings=self.ratings)
        found = []
        for r in recs:
            if r["game_id"] in self.skip:
                continue
            g = get_game(r["game_id"])
            found.append({"game_id": g["id"], "nama": g["name"], "cara_main": g["desc"],
                          "pemain": f"{g['min_players']}-{g['max_players']}", "suasana": TALK[g["conversation_depth"]],
                          "main_kubu": g["team_based"], "soal_dari_materi": bool(g["from_material"]), "cocok_karena": r["reasons"]})
        found += [{"game_id": g["id"], "nama": g["name"], "cara_main": g["desc"], "cocok_karena": ["game custom punya host"]}
                  for g in self.own if p["players"] <= g["max_players"] and g["id"] not in self.skip]
        return {"kebutuhan": p, "jumlah_dicek": len(self.games), "game": found}

    def cek_tren(self) -> dict:
        t = library.menu_trend()
        return {"minggu": t["week"], "sumber": "kunjungan artikel Wikipedia game sejenis",
                "urutan": [{"game_id": r["id"], "peringkat": r["rank"], "arah": r["dir"]} for r in t["ranked"]]}

    def cek_penilaian(self) -> dict:
        rows = [{"game_id": g, "nilai_dari_5": round(m, 1), "jumlah": n} for g, (m, n) in self.ratings.items()]
        return {"penilaian": rows, "catatan": "" if rows else "Belum ada game yang penilaiannya cukup. Jangan sebut penilaian."}

    # Dua tool ini cuma nutup giliran; hasilnya diambil dari argumennya di _finish().
    def rekomendasikan(self, **_) -> dict:
        return {"ok": True}

    def rancang_game(self, **_) -> dict:
        return {"ok": True}

    def spec(self) -> dict:
        need = {"players": {"type": "integer", "description": "jumlah pemain, kalau host nyebut"},
                "duration_min": {"type": "integer", "description": "durasi dalam menit, kalau host nyebut"},
                "event_type": {"type": "string", "enum": EVENT_TYPES, "description": "jenis acara, kalau host nyebut"},
                "topic": {"type": "string", "description": "bahan soalnya tentang apa, mis. keamanan data. Tujuan acara atau suasana bukan topik. Maks 80 karakter"}}
        reply = {"type": "string", "description": "jawaban ke host, 1-2 kalimat, tanpa ngulang daftar gamenya"}
        pick = {"type": "object", "required": ["game_id", "alasan"], "properties": {
            "game_id": {"type": "string", "description": "game_id dari cari_game"}, "alasan": {"type": "string"}}}

        def obj(props, *required):
            return {"type": "object", "properties": props, "required": list(required)}
        return {
            "cari_game": ("Saring dan urutin semua game buat kebutuhan acara: jumlah pemain, durasi, jenis acara, materi.",
                          obj(need), self.cari_game),
            "cek_tren": ("Lihat game sejenis mana yang lagi banyak dicari orang minggu ini.", obj({}), self.cek_tren),
            "cek_penilaian": ("Lihat rata-rata nilai dari pemain yang udah nyoba tiap game.", obj({}), self.cek_penilaian),
            "rekomendasikan": (f"Jawaban akhir: tampilin {PICKS} kartu game ke host.",
                               obj({"balasan": reply, "pilihan": {"type": "array", "items": pick}, **need}, "balasan", "pilihan"),
                               self.rekomendasikan),
            "rancang_game": ("Jawaban akhir kalau host mau game baru yang belum ada.",
                             obj({"balasan": reply, "ide": {"type": "string", "description": "ringkasan idenya"}}, "balasan", "ide"),
                             self.rancang_game),
        }


def _step(call: dict) -> str:
    """Kalimat buat host soal tool yang barusan jalan. Angkanya dari hasil tool-nya."""
    r = call["result"]
    if "error" in r:
        return ""
    if call["tool"] == "cari_game":
        k = r["kebutuhan"]
        return f"Nyaring {r['jumlah_dicek']} game buat {k['players']} pemain, {k['duration_min']} menit: {len(r['game'])} cocok"
    if call["tool"] == "cek_tren":
        d = datetime.fromisoformat(r["minggu"])
        return f"Ngecek game yang lagi banyak dicari, data minggu {d.day} {BULAN[d.month - 1]}"
    if call["tool"] == "cek_penilaian":
        n = len(r["penilaian"])
        return f"Ngecek penilaian pemain: {n} game udah dinilai" if n else "Ngecek penilaian pemain: datanya belum cukup"
    return ""


def _finish(tools: Tools, call: dict, history: list[dict]) -> dict:
    """Argumen tool penutup -> jawaban ke browser. AI cuma boleh milih game yang ada dan muat buat pemainnya."""
    a = call["args"]
    if call["tool"] == "rancang_game":
        idea = str(a.get("ide") or "").strip() or history[-1]["content"]
        return {"reply": str(a.get("balasan") or ""), "proposal": {"kind": "custom", "idea": idea[:500]}}
    p = tools.params(a)

    def fits(g: dict) -> bool:
        return g.get("min_players", 2) <= p["players"] <= g["max_players"]
    why = {}
    for c in a.get("pilihan") or []:
        g = tools.games.get(c.get("game_id"))
        if g and fits(g) and g["id"] not in tools.skip:
            why.setdefault(g["id"], str(c.get("alasan") or "").strip()[:200])
    for tools.skip in (tools.skip, set()):      # AI ngasih kurang atau ngarang: genapin, kepepet baru ngulang yang lama
        for g in tools.cari_game(**p)["game"]:
            if len(why) < PICKS:
                why.setdefault(g["game_id"], ", ".join(g["cocok_karena"]))
    games = [{"game_id": i, "name": tools.games[i]["name"], "desc": tools.games[i]["desc"], "why": w}
             for i, w in list(why.items())[:PICKS]]
    return {"reply": str(a.get("balasan") or ""), "proposal": {"kind": "games", **p, "games": games}}


def _offline(tools: Tools, history: list[dict]) -> Iterator[dict]:
    """Tanpa AI: baca angka dan kata kunci dari pesan, terus pakai tool pencari yang sama."""
    text, games = history[-1]["content"], list(tools.games.values())
    named = None if wants_alt(text) else library.game_mentioned(text, games)
    if wants_design(text):
        yield {"tool": "rancang_game", "args": {"balasan": "Boleh, kita bikin game baru dari ide itu.", "ide": text}, "result": {}}
        return
    prev = next((m["content"] for m in reversed(history[:-1]) if m["role"] == "assistant"), "")
    if not named and not is_game_request(text, prev):
        return
    said = conversation_params(history)
    found = tools.cari_game(**said)
    yield {"tool": "cari_game", "args": said, "result": found}
    yield {"tool": "rekomendasikan", "result": {}, "args": {
        **said, "balasan": "Ini yang paling cocok sama acara lu.",
        "pilihan": [{"game_id": named["id"], "alasan": "game yang lu sebut"}] if named else []}}


def answer(user_id: str, body: ChatIn) -> Iterator[dict]:
    """Cek jatah dulu (error-nya HTTP biasa), baru balikin generator jawabannya."""
    if body.messages[-1].role != "user" or not body.messages[-1].content.strip():
        raise HTTPException(422, "Tulis pesannya dulu ya.")
    left, ai_ok = _count_message(user_id)
    with Session() as s:
        own = [g.spec for g in s.scalars(select(CustomGame).where(CustomGame.user_id == user_id))] \
            if entitlements.current_plan(s, user_id).limits.custom_games else []
    history = [m.model_dump() for m in body.messages]
    while history[0]["role"] != "user":
        history.pop(0)
    return _run(Tools(body, own), history, body.material, left, ai_ok and bool(provider_names()))


def single(lines: Iterator[dict]) -> dict:
    """Jawaban bentuk lama: satu JSON dengan satu usulan. Dipakai tab atau halaman yang belum kebagian versi baru."""
    out = list(lines)[-1]["done"]
    p = out["proposal"]
    if not p or p["kind"] != "games":
        return out
    first, *others = p["games"]
    rest = ", ".join(g["name"] for g in others)
    reply = f"{out['reply']} Paling cocok {first['name']}: {first['why'].rstrip('.!')}." + (f" Pilihan lain: {rest}." if rest else "")
    return {**out, "reply": reply, "proposal": {**{k: p[k] for k in FIELDS}, "kind": "room",
                                               **{k: first[k] for k in ("game_id", "name", "desc")}}}


def _run(tools: Tools, history: list[dict], material: str, left: int, use_ai: bool) -> Iterator[dict]:
    end, text, steps, said = None, "", 0, {}
    if use_ai:
        f = tools.form
        system = (f"{SYSTEM}\n\nIsi form sekarang: {f['players']} pemain, {f['duration_min']} menit, acara {f['event_type']}, "
                  f"topik {f['topic'] or '-'}, materi {material or 'belum ada'}.")
        try:
            for ev in stream_agent(chat_models(0.4), tools.spec(), system, history, "cari_game", FINAL, MAX_CALLS):
                if "text" in ev:
                    text = ev["text"]
                elif ev["tool"] in FINAL:
                    end = end or ev
                elif label := _step(ev):
                    if ev["tool"] == "cari_game":
                        said = ev["args"]       # AI sering ga ngulang kebutuhan ini waktu milih
                    steps += 1
                    yield {"step": label}
            if not end and steps:               # udah nyari data tapi ga pernah milih = kena batas langkah
                raise RuntimeError("agent berhenti sebelum milih")
        except Exception as e:
            log.warning("chat dijawab tanpa AI: %s: %s", type(e).__name__, str(e)[:200])
            text = ""
    by_ai = bool(end or text)
    if not by_ai:
        text = ASK_DETAILS.replace("*", "")
        for ev in _offline(tools, history):
            if ev["tool"] in FINAL:
                end = ev
            elif not steps:                     # agent-nya keburu nyari: langkah yang sama ga usah ditulis dua kali
                yield {"step": _step(ev)}
    out = _finish(tools, {**end, "args": {**said, **end["args"]}}, history) if end else {"reply": text, "proposal": None}
    yield {"done": {**out, "reply": NOTE.sub("", out["reply"]).strip()[:1500], "by_ai": by_ai, "left": left}}
