"""API Sigmagenk Arena: login host, paket premium, bikin room.

Jalan lokal:  uvicorn api.main:app --reload --port 8080
"""
from __future__ import annotations

import json
import logging
import threading
import uuid
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from core import brands, library, llm, rooms
from core.agent import design_game, normalize_params
from core.catalog import BASE_GAMES, GAME_BY_ID, get_game
from core.config import EVENT_TYPES, MAX_UPLOAD_MB
from core.documents import DocumentError, from_text, parse_bytes
from core.generator import generate_rounds
from core.llm import chat_models, provider_names
from core.rules import validate

from . import billing, chat, entitlements, feedback, lynk, monitor, plans, qris, settings
from .auth import admin_user, consented_user, current_user, guest
from .db import Asset, ContentCheck, CustomGame, Grant, Order, Proof, Session, User, connect, now

log = logging.getLogger("arena")
MAX_CUSTOM_GAMES = 20


def _warm_up() -> None:
    """Library AI lama dimuat. Dicicil waktu server bangun, biar pesan atau room pertama ga nunggu."""
    if provider_names():
        chat_models()


@asynccontextmanager
async def lifespan(_: FastAPI):
    connect()
    feedback.drop_old_comments()
    llm.ledger = monitor.Ledger()
    threading.Thread(target=_warm_up, daemon=True).start()
    yield
    llm.ledger = None


app = FastAPI(title="Sigmagenk Arena API", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS, allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"])


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/plans")
def get_plans():
    via = billing.method()
    return {**plans.public(), "payments": via, "test_mode": via == "midtrans" and not settings.MIDTRANS_PRODUCTION,
            "qris_version": qris.image_version()}


# ------------------------------------------------------------------ akun
@app.get("/api/me")
def me(user: User = Depends(current_user)):
    with Session() as s:
        plan = entitlements.current_plan(s, user.id)
        tickets = s.scalars(select(Grant).where(Grant.user_id == user.id, Grant.starts_at.is_(None),
                                                Grant.revoked.is_(False)).order_by(Grant.id)).all()
        orders = s.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(20)).all()
        games = s.scalars(select(CustomGame).where(CustomGame.user_id == user.id)
                          .order_by(CustomGame.created_at.desc())).all()
        notes = dict(s.execute(select(Proof.order_id, Proof.note).join(Order).where(Order.user_id == user.id)).all())
    return {
        "name": user.name, "email": user.email, "consented": bool(user.consent_at),
        "admin": user.is_admin,
        "plan": {"id": plan.id, "rooms": plan.limits.rooms, "left": plan.left, "players": plan.limits.players,
                 "custom_games": plan.limits.custom_games, "ends_at": plan.ends_at},
        "tickets": [{"id": g.id, "name": plans.PRODUCTS[g.product].name} for g in tickets],
        "orders": [{"id": o.id, "name": plans.PRODUCTS[o.product].name, "amount": o.amount, "status": o.status,
                    "created_at": o.created_at, "pay_url": o.pay_url if o.status == "pending" else "",
                    "qris": o.payment_type == qris.METHOD, "lynk": o.payment_type == lynk.METHOD,
                    "note": notes.get(o.id, "")} for o in orders],
        "custom_games": [g.spec for g in games],
    }


@app.post("/api/me/consent")
def consent(user: User = Depends(current_user)):
    with Session.begin() as s:
        s.get(User, user.id).consent_at = now()
    return {"ok": True}


@app.delete("/api/me")
def delete_me(user: User = Depends(current_user)):
    """Hapus data pribadi. Catatan pembayaran disimpan (tanpa nama & email) buat pembukuan."""
    with Session.begin() as s:
        if qris.in_review(s, user.id):
            raise HTTPException(409, "Masih ada pembayaran yang lagi dicek. Hapus akunnya setelah itu selesai ya.")
        s.execute(delete(Proof).where(Proof.order_id.in_(select(Order.id).where(Order.user_id == user.id))))
        s.execute(delete(CustomGame).where(CustomGame.user_id == user.id))
        row = s.get(User, user.id)
        row.email = row.name = ""
        row.consent_at = None
    return {"ok": True}


# ------------------------------------------------------------------ game
class EventIn(BaseModel):
    players: int = Field(12, ge=2, le=60)
    duration_min: int = Field(20, ge=5, le=60)
    event_type: str = "komunitas"
    topic: str = Field("", max_length=80)


@app.get("/api/options")
def options():
    return {"event_types": EVENT_TYPES,
            "games": library.menu(), "trend_week": library.menu_trend()["week"],
            "base_games": [{"id": g, "name": GAME_BY_ID[g]["name"]} for g in BASE_GAMES if g in GAME_BY_ID]}


@app.post("/api/chat")
def chat_message(body: chat.ChatIn, request: Request, user: User = Depends(consented_user)):
    """Jawabannya NDJSON: baris {"step"} tiap tool selesai jalan, ditutup satu baris {"done"}."""
    lines = chat.answer(user.id, body)
    if "application/x-ndjson" not in request.headers.get("accept", ""):      # halaman studio versi lama, nunggu satu JSON
        return chat.single(lines)
    return StreamingResponse((json.dumps(x, ensure_ascii=False) + "\n" for x in lines), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.post("/api/recommend")
def recommend(body: EventIn, _: User = Depends(current_user)):
    recs = library.recommend_menu(normalize_params(body.model_dump()), ratings=feedback.ratings())
    return {"games": [{"id": r["game_id"], "name": r["name"], "reasons": r["reasons"]} for r in recs]}


class IdeaIn(BaseModel):
    idea: str = Field("", max_length=500)


@app.post("/api/custom-games")
def create_custom_game(body: IdeaIn, user: User = Depends(consented_user)):
    with Session() as s:
        if not entitlements.current_plan(s, user.id).limits.custom_games:
            raise HTTPException(402, "Game custom cuma ada di paket premium.")
        names = {g.spec["name"] for g in s.scalars(select(CustomGame).where(CustomGame.user_id == user.id))}
    if len(names) >= MAX_CUSTOM_GAMES:
        raise HTTPException(409, f"Maksimal {MAX_CUSTOM_GAMES} game custom. Hapus yang lama dulu ya.")
    spec, _ = design_game(body.idea, avoid=names)
    ok, errs, clean = validate(spec)
    if not ok:
        raise HTTPException(422, "Ide gamenya belum lolos aturan: " + "; ".join(errs))
    gid = "c_" + uuid.uuid4().hex[:12]
    with Session.begin() as s:
        s.add(CustomGame(id=gid, user_id=user.id, spec={**clean, "id": gid, "custom": True}))
    return {"id": gid, "name": clean["name"]}


class Roles(BaseModel):
    host: str = Field(max_length=300)
    peserta: str = Field(max_length=300)


class SpecIn(BaseModel):
    name: str = Field(max_length=100)
    base_game: str = Field(max_length=40)
    desc: str = Field("", max_length=200)
    roles: Roles
    rules: list[str] = Field(max_length=20)
    max_players: int
    rounds: int
    seconds_per_round: int


@app.post("/api/custom-games/{game_id}")
def edit_custom_game(game_id: str, body: SpecIn, user: User = Depends(consented_user)):
    ok, errs, clean = validate(body.model_dump())
    if not ok:
        raise HTTPException(422, "Belum bisa disimpan: " + " ".join(errs))
    if brand := brands.find(clean["name"]):
        raise HTTPException(422, f'Belum bisa disimpan: "{brand}" itu nama game punya orang lain. Pakai nama bikinan lu sendiri ya.')
    with Session.begin() as s:
        if not entitlements.current_plan(s, user.id).limits.custom_games:
            raise HTTPException(402, "Game custom cuma ada di paket premium.")
        row = s.get(CustomGame, game_id)
        if row is None or row.user_id != user.id:
            raise HTTPException(404, "Game ga ketemu.")
        row.spec = {**clean, "id": game_id, "custom": True}
    return {"ok": True}


@app.delete("/api/custom-games/{game_id}")
def delete_custom_game(game_id: str, user: User = Depends(current_user)):
    with Session.begin() as s:
        s.execute(delete(CustomGame).where(CustomGame.id == game_id, CustomGame.user_id == user.id))
    return {"ok": True}


def _find_game(game_id: str, user_id: str) -> dict:
    if game_id.startswith("c_"):
        with Session() as s:
            row = s.get(CustomGame, game_id)
        if row is None or row.user_id != user_id:
            raise HTTPException(404, "Game ga ketemu.")
        return row.spec
    game = get_game(game_id)
    if game is None:
        raise HTTPException(404, "Game ga ketemu.")
    return game


def _material(file: UploadFile | None, text: str, topic: str):
    try:
        if file is not None:
            return parse_bytes(file.filename or "materi.txt", file.file.read(MAX_UPLOAD_MB * 1024 * 1024 + 1))
        if text.strip():
            return from_text(text, name="materi", doc_type="txt")
    except DocumentError as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:      # PDF/DOCX rusak: parser-nya bisa lempar macam-macam error
        log.warning("dokumen gagal dibaca: %s", type(e).__name__)
        raise HTTPException(422, "Filenya ga bisa dibaca. Coba file lain atau tempel teksnya.") from e
    topic = topic.strip() or "pengetahuan umum"
    return from_text(f"Topik: {topic}. Buat pertanyaan seputar {topic} yang umum diketahui masyarakat Indonesia.",
                     name=topic)


@app.post("/api/rooms")
def create_room(game_id: str = Form(...), players: int = Form(12, ge=2, le=60), duration_min: int = Form(20, ge=5, le=60),
                event_type: str = Form("komunitas"), topic: str = Form("", max_length=80),
                text: str = Form("", max_length=60_000), file: UploadFile | None = File(None),
                user: User = Depends(consented_user)):
    game = _find_game(game_id, user.id)
    doc = _material(file, text, topic)
    if players < game.get("min_players", 2):
        raise HTTPException(422, f"{game['name']} minimal {game['min_players']} pemain.")
    params = normalize_params({"players": players, "duration_min": duration_min, "event_type": event_type, "topic": topic})
    usage_id, plan = entitlements.reserve_room(user.id, players, game_id, bool(game.get("custom")))
    try:
        n, sec = library.rounds_for(params["duration_min"], game)
        if n:
            items, meta = generate_rounds(doc, game, n, params["topic"], use_llm=bool(provider_names()),
                                          hints=feedback.hints(game_id))
        else:                       # game tanpa konten (Malam Serigala): ga manggil AI, ga makan kuota
            items, meta = [], {"provider": "offline"}
        if n and not items:
            raise HTTPException(422, "Kontennya ga bisa dibuat dari materi ini. Coba materi yang lebih panjang.")
        room = rooms.create_room(game, items, sec, {**params, "limit": plan.limits.players}, {**meta, "doc": doc.name})
    except Exception as e:
        entitlements.finish_room(usage_id, "", charged=False)
        if isinstance(e, HTTPException):
            raise
        log.exception("gagal bikin room")
        raise HTTPException(502, "Room gagal dibuat. Kuota lu ga kepotong, coba lagi ya.") from e
    by_ai = meta["provider"] != "offline"      # AI gagal total = konten cadangan, jangan makan kuota orang
    entitlements.finish_room(usage_id, room["room_code"], charged=by_ai)
    if meta.get("check") and meta.get("source") != "cache":
        with Session.begin() as s:
            s.add(ContentCheck(game_id=game_id, model=meta["provider"][:60], **meta["check"]))
    return {"code": room["room_code"], "host_url": room["host_url"], "player_url": room["player_url"],
            "game": game["name"], "items": len(items), "by_ai": by_ai, "max_players": plan.limits.players}


# ------------------------------------------------------------------ penilaian dari arena
@app.post("/api/feedback")
def send_feedback(body: feedback.FeedbackIn, tasks: BackgroundTasks, who: tuple[str, str] = Depends(guest)):
    row_id = feedback.save(body, *who)
    if body.comment.strip():
        tasks.add_task(feedback.read_comment, row_id)      # pemain ga perlu nunggu AI
    return {"ok": True}


# ------------------------------------------------------------------ pembayaran
class CheckoutIn(BaseModel):
    product: str


@app.post("/api/checkout")
def checkout(body: CheckoutIn, user: User = Depends(consented_user)):
    order = billing.checkout(user, body.product)
    return {"order_id": order.id, "pay_url": order.pay_url}      # pay_url kosong = bayar pakai QRIS di studio


@app.post("/api/orders/{order_id}/sync")
def sync_order(order_id: str, user: User = Depends(current_user)):
    with Session() as s:
        order = s.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(404, "Order ga ketemu.")
    return {"status": billing.sync_order(order_id)}


def _image(row) -> Response:
    if row is None:
        raise HTTPException(404, "Gambarnya ga ada.")
    return Response(row.data, media_type=row.mime, headers={"X-Content-Type-Options": "nosniff"})


@app.get("/api/qris")
def qris_image():
    with Session() as s:
        return _image(s.get(Asset, "qris"))


@app.post("/api/orders/{order_id}/proof")
def upload_proof(order_id: str, file: UploadFile = File(...), user: User = Depends(current_user)):
    qris.submit_proof(user.id, order_id, *qris.read_image(file))
    return {"ok": True}


@app.post("/api/tickets/{grant_id}/activate")
def activate(grant_id: int, user: User = Depends(current_user)):
    entitlements.activate_ticket(user.id, grant_id)
    return {"ok": True}


@app.post("/api/webhooks/midtrans")
async def midtrans_webhook(request: Request):
    try:
        n = await request.json()
    except ValueError as e:
        raise HTTPException(400, "bukan JSON") from e
    if not isinstance(n, dict) or not billing.valid_signature(n):
        raise HTTPException(403, "signature salah")
    return await run_in_threadpool(_handle_notification, str(n["order_id"]))


@app.post("/api/webhooks/lynk")
async def lynk_webhook(request: Request):
    raw = await request.body()
    if not lynk.valid_signature(raw, request.headers.get("X-Lynk-Timestamp", ""),
                                request.headers.get("X-Lynk-Signature-V2", "")):
        raise HTTPException(403, "signature salah")
    try:
        n = json.loads(raw)
    except ValueError as e:
        raise HTTPException(400, "bukan JSON") from e
    if not isinstance(n, dict):
        raise HTTPException(400, "bentuknya salah")
    return {"ok": True, "status": await run_in_threadpool(lynk.receive, n)}


def _handle_notification(order_id: str) -> dict:
    with Session() as s:
        known = s.get(Order, order_id) is not None
    if not known:              # tombol "tes notifikasi" di dashboard Midtrans pakai order palsu
        return {"ok": True, "ignored": True}
    return {"ok": True, "status": billing.sync_order(order_id)}


# ------------------------------------------------------------------ admin (pembayaran)
class NoteIn(BaseModel):
    note: str = Field("", max_length=200)


@app.get("/api/admin/monitor")
def admin_monitor(_: User = Depends(admin_user)):
    return monitor.report()


@app.get("/api/admin/orders")
def admin_orders(_: User = Depends(admin_user)):
    return {"orders": qris.admin_orders(), "unmatched": lynk.unmatched()}


class AssignIn(BaseModel):
    email: str = Field(max_length=320)
    product: str


@app.post("/api/admin/lynk/{ref}/assign")
def admin_lynk_assign(ref: str, body: AssignIn, _: User = Depends(admin_user)):
    lynk.assign(ref, body.email, body.product)
    return {"ok": True}


@app.post("/api/admin/lynk/{ref}/dismiss")
def admin_lynk_dismiss(ref: str, _: User = Depends(admin_user)):
    lynk.dismiss(ref)
    return {"ok": True}


@app.get("/api/admin/orders/{order_id}/proof")
def admin_proof(order_id: str, _: User = Depends(admin_user)):
    with Session() as s:
        return _image(s.get(Proof, order_id))


@app.post("/api/admin/orders/{order_id}/approve")
def admin_approve(order_id: str, _: User = Depends(admin_user)):
    qris.approve(order_id)
    return {"ok": True}


@app.post("/api/admin/orders/{order_id}/reject")
def admin_reject(order_id: str, body: NoteIn, _: User = Depends(admin_user)):
    qris.reject(order_id, body.note.strip())
    return {"ok": True}


@app.post("/api/admin/orders/{order_id}/refund")
def admin_refund(order_id: str, _: User = Depends(admin_user)):
    qris.refund(order_id)
    return {"ok": True}


@app.post("/api/admin/qris")
def admin_set_qris(file: UploadFile = File(...), _: User = Depends(admin_user)):
    qris.set_image(*qris.read_image(file))
    return {"ok": True}


@app.delete("/api/admin/qris")
def admin_remove_qris(_: User = Depends(admin_user)):
    qris.remove_image()
    return {"ok": True}
