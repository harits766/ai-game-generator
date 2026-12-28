"""Pembayaran QRIS manual: pembeli scan QRIS toko, kirim bukti, admin cocokin sama uang masuk lalu aktifin.

Nominal tiap pesanan dibikin beda beberapa rupiah, jadi admin bisa nyocokin pembayaran dari angkanya aja.
Bukti transfer cuma petunjuk (gampang dipalsuin); yang dicek admin tetap uang masuk di aplikasi merchant.
"""
from __future__ import annotations

import secrets

from fastapi import HTTPException, UploadFile
from sqlalchemy import delete, func, or_, select

from . import lynk
from .db import Asset, Grant, Order, Proof, Session, User, now
from .entitlements import grant_product
from .plans import DAY, Product

METHOD = "qris_manual"           # isi Order.payment_type
MAX_CODE = 499                   # potongan unik: 1-499 rupiah di bawah harga
PAY_WINDOW = 7 * DAY             # selama ini nominalnya ga dipakai pesanan lain
KEEP_PROOF = 90 * DAY
MAX_IMAGE = 2 * 1024 * 1024
OPEN = ("pending", "review")
ADMIN_METHODS = (METHOD, lynk.METHOD)      # yang bisa diaktifin dan direfund dari halaman admin


def read_image(file: UploadFile) -> tuple[bytes, str]:
    data = file.file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        raise HTTPException(413, "Gambarnya kegedean, maksimal 2 MB.")
    if data.startswith(b"\xff\xd8\xff"):
        return data, "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return data, "image/png"
    raise HTTPException(422, "Filenya harus gambar JPG atau PNG.")


# ------------------------------------------------------------------ gambar QRIS toko
def image_version() -> int:
    """0 = QRIS belum dipasang."""
    with Session() as s:
        return s.scalar(select(Asset.updated_at).where(Asset.key == "qris")) or 0


def set_image(data: bytes, mime: str) -> None:
    with Session.begin() as s:
        s.merge(Asset(key="qris", data=data, mime=mime, updated_at=now()))


def remove_image() -> None:
    with Session.begin() as s:
        s.execute(delete(Asset).where(Asset.key == "qris"))


# ------------------------------------------------------------------ pembeli
def checkout(user: User, p: Product) -> Order:
    with Session.begin() as s:
        # Baris QRIS dikunci: dua pembeli barengan ga boleh dapat nominal yang sama.
        if s.scalar(select(Asset.key).where(Asset.key == "qris").with_for_update()) is None:
            raise HTTPException(503, "Pembayaran belum dibuka.")
        t = now()
        mine = s.scalar(select(Order).where(
            Order.user_id == user.id, Order.product == p.id, Order.payment_type == METHOD,
            Order.status == "pending", Order.created_at > t - PAY_WINDOW + DAY))
        if mine is not None:           # klik beli lagi = lanjutin pesanan yang belum dibayar
            return mine
        used = set(s.scalars(select(Order.amount).where(
            Order.payment_type == METHOD, or_(Order.status == "review", Order.created_at > t - PAY_WINDOW))))
        free = [a for a in range(p.price - MAX_CODE, p.price) if a not in used]
        if not free:
            raise HTTPException(503, "Lagi banyak pesanan yang belum selesai. Coba lagi besok ya.")
        order = Order(id=f"SGQ-{secrets.token_hex(10)}", user_id=user.id, product=p.id,
                      amount=secrets.choice(free), payment_type=METHOD)
        s.add(order)
    return order


def submit_proof(user_id: str, order_id: str, data: bytes, mime: str) -> None:
    with Session.begin() as s:
        order = _lock(s, order_id)
        if order.user_id != user_id:
            raise HTTPException(404, "Order ga ketemu.")
        if order.status not in (*OPEN, "failed"):
            raise HTTPException(409, "Pesanan ini udah selesai diproses.")
        if order.status != "review" and order.created_at < now() - PAY_WINDOW:
            raise HTTPException(409, "Pesanan ini udah kedaluwarsa. Kalau udah terlanjur bayar, hubungi kami.")
        s.merge(Proof(order_id=order.id, data=data, mime=mime, uploaded_at=now(), note=""))
        order.status = "review"


# ------------------------------------------------------------------ admin
def _lock(s, order_id: str, methods=(METHOD,)) -> Order:
    """Kunci user dulu baru order, urutannya sama dengan jalur bayar lain."""
    owner = s.scalar(select(Order.user_id).where(Order.id == order_id, Order.payment_type.in_(methods)))
    if owner is None:
        raise HTTPException(404, "Order ga ketemu.")
    s.execute(select(User.id).where(User.id == owner).with_for_update())
    return s.scalar(select(Order).where(Order.id == order_id).with_for_update())


def approve(order_id: str) -> None:
    """Pesanan Lynk.id juga bisa, buat jaga-jaga kalau webhook-nya ga nyampe."""
    with Session.begin() as s:
        order = _lock(s, order_id, ADMIN_METHODS)
        if order.status not in (*OPEN, "failed"):
            raise HTTPException(409, "Pesanan ini udah diproses.")
        order.status, order.paid_at = "paid", now()
        grant_product(s, order)


def reject(order_id: str, note: str) -> None:
    with Session.begin() as s:
        order = _lock(s, order_id)
        if order.status not in OPEN:
            raise HTTPException(409, "Pesanan ini udah diproses.")
        order.status = "failed"
        proof = s.get(Proof, order_id)
        if proof is not None:
            proof.note = note


def refund(order_id: str) -> None:
    """Catat refund dan cabut paketnya. Uangnya ditransfer balik sendiri sama admin."""
    with Session.begin() as s:
        order = _lock(s, order_id, ADMIN_METHODS)
        if order.status != "paid":
            raise HTTPException(409, "Cuma pesanan lunas yang bisa direfund.")
        order.status = "refunded"
        s.scalar(select(Grant).where(Grant.order_id == order.id)).revoked = True


def admin_orders() -> list[dict]:
    """Yang nunggu dicek duluan, sisanya dari yang terbaru."""
    with Session.begin() as s:
        s.execute(delete(Proof).where(Proof.uploaded_at < now() - KEEP_PROOF, Proof.order_id.in_(
            select(Order.id).where(Order.status != "review"))))
        rows = s.execute(
            select(Order, User.name, User.email, Proof.uploaded_at)
            .join(User, User.id == Order.user_id).outerjoin(Proof, Proof.order_id == Order.id)
            .where(Order.payment_type.in_(ADMIN_METHODS))
            .order_by((Order.status != "review"), Order.created_at.desc()).limit(100)).all()
    return [{"id": o.id, "product": o.product, "amount": o.amount, "status": o.status, "created_at": o.created_at,
             "name": name, "email": email, "proof_at": proof_at, "lynk": o.payment_type == lynk.METHOD} for o, name, email, proof_at in rows]


def in_review(s, user_id: str) -> bool:
    return bool(s.scalar(select(func.count()).select_from(Order).where(
        Order.user_id == user_id, Order.status == "review")))
