"""Siapa boleh ngapain: paket aktif, sisa kuota, aktivasi tiket."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func, select

from .db import Grant, Session, Usage, User, now
from .plans import FREE, HOUR, PRODUCTS, Limits

WIB = timezone(timedelta(hours=7))
ROOMS_PER_HOUR = 20      # rem anti-spam, termasuk room yang ga motong kuota


@dataclass(frozen=True)
class Plan:
    id: str                    # free | ticket | monthly
    limits: Limits
    used: int
    ends_at: int | None = None
    grant_id: int | None = None

    @property
    def left(self) -> int:
        return max(0, self.limits.rooms - self.used)


def month_start(ts: int) -> int:
    d = datetime.fromtimestamp(ts, WIB)
    return int(d.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp())


def _count(s, *where) -> int:
    return s.scalar(select(func.count()).select_from(Usage).where(*where)) or 0


def current_plan(s, user_id: str) -> Plan:
    """Paket yang dipakai sekarang. Kalau punya beberapa yang aktif, pilih yang kuotanya masih ada."""
    t = now()
    grants = s.scalars(select(Grant).where(
        Grant.user_id == user_id, Grant.revoked.is_(False), Grant.starts_at <= t, Grant.ends_at > t,
    ).order_by(Grant.ends_at)).all()
    plans = [Plan(g.product, PRODUCTS[g.product].limits,
                  _count(s, Usage.grant_id == g.id, Usage.charged.is_(True)), g.ends_at, g.id) for g in grants]
    if plans:
        return next((p for p in plans if p.left), plans[-1])
    return Plan("free", FREE, _count(s, Usage.user_id == user_id, Usage.grant_id.is_(None),
                                     Usage.charged.is_(True), Usage.created_at >= month_start(t)))


def reserve_room(user_id: str, players: int, game_id: str, custom: bool) -> tuple[int, Plan]:
    """Potong 1 kuota SEBELUM manggil AI. Baris user dikunci, jadi klik dobel ga bisa nembus kuota."""
    with Session.begin() as s:
        s.execute(select(User.id).where(User.id == user_id).with_for_update())
        plan = current_plan(s, user_id)
        if custom and not plan.limits.custom_games:
            raise HTTPException(402, "Game custom cuma ada di paket premium.")
        if players > plan.limits.players:
            raise HTTPException(402, f"Paket lu maksimal {plan.limits.players} pemain. Upgrade buat sampai 60 pemain.")
        if not plan.left:
            raise HTTPException(402, "Kuota room lu udah habis. Upgrade atau beli tiket acara buat lanjut.")
        if _count(s, Usage.user_id == user_id, Usage.created_at > now() - HOUR) >= ROOMS_PER_HOUR:
            raise HTTPException(429, "Kebanyakan bikin room dalam sejam. Istirahat bentar ya.")
        row = Usage(user_id=user_id, grant_id=plan.grant_id, game_id=game_id)
        s.add(row)
        s.flush()
        return row.id, plan


def finish_room(usage_id: int, room_code: str, charged: bool) -> None:
    with Session.begin() as s:
        row = s.get(Usage, usage_id)
        row.room_code, row.charged = room_code, charged


def activate_ticket(user_id: str, grant_id: int) -> None:
    with Session.begin() as s:
        g = s.scalar(select(Grant).where(Grant.id == grant_id, Grant.user_id == user_id).with_for_update())
        if g is None or g.revoked:
            raise HTTPException(404, "Tiket ga ketemu.")
        if g.starts_at is not None:
            raise HTTPException(409, "Tiket ini udah diaktifkan.")
        g.starts_at = now()
        g.ends_at = g.starts_at + PRODUCTS[g.product].seconds


def grant_product(s, order) -> None:
    """Kasih premium buat order yang baru lunas. Bulanan yang diperpanjang nyambung dari masa aktif terakhir."""
    p = PRODUCTS[order.product]
    start = None
    if not p.manual_start:
        last = s.scalar(select(func.max(Grant.ends_at)).where(
            Grant.user_id == order.user_id, Grant.product == p.id, Grant.revoked.is_(False)))
        start = max(now(), last or 0)
    s.add(Grant(user_id=order.user_id, order_id=order.id, product=p.id, starts_at=start,
                ends_at=start + p.seconds if start else None))
