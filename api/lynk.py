"""Pembayaran otomatis lewat Lynk.id: pembeli bayar di halaman produk Lynk.id, Lynk.id ngabarin lewat webhook.

Nomor pesanan dititipin di link bayar (utm_content) dan dibalikin Lynk.id di webhook, jadi nyocokinnya ga dari email.
Pembeli bisa ngubah link itu, makanya nominalnya tetap dicek. Uang masuk yang ga cocok ga pernah dibuang: masuk ke
halaman admin buat dipasangin manual. Aturan webhook: https://api.lynk.id/docs (Verify webhooks).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import secrets
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from . import settings
from .db import LynkPayment, Order, Session, User, now
from .entitlements import grant_product
from .plans import DAY, PRODUCTS, Product

log = logging.getLogger("arena")
METHOD = "lynk"                  # isi Order.payment_type
MAX_AGE = 300                    # detik; webhook yang lebih tua dari ini dianggap kiriman ulang orang iseng
REUSE = DAY                      # klik beli lagi sebelum ini = lanjutin pesanan yang sama
ORDER_ID = re.compile(r"SGL-[0-9a-f]{20}")


def ready() -> bool:
    """Kebuka cuma kalau kuncinya ada dan SEMUA paket punya link produk."""
    return bool(settings.LYNK_MERCHANT_KEY) and all(
        settings.LYNK_URLS.get(p, "").startswith("https://") for p in PRODUCTS)


# ------------------------------------------------------------------ pembeli
def _pay_url(product_id: str, order_id: str) -> str:
    u = urlsplit(settings.LYNK_URLS[product_id])
    query = [(k, v) for k, v in parse_qsl(u.query) if not k.startswith("utm_")]
    return urlunsplit(u._replace(query=urlencode([*query, ("utm_source", "sigmagenk"), ("utm_content", order_id)])))


def checkout(user: User, p: Product) -> Order:
    with Session.begin() as s:
        s.execute(select(User.id).where(User.id == user.id).with_for_update())
        order = s.scalar(select(Order).where(
            Order.user_id == user.id, Order.product == p.id, Order.payment_type == METHOD, Order.amount == p.price,
            Order.status == "pending", Order.created_at > now() - REUSE).order_by(Order.created_at.desc()))
        if order is None:
            order = Order(id=f"SGL-{secrets.token_hex(10)}", user_id=user.id, product=p.id, amount=p.price,
                          payment_type=METHOD)
            s.add(order)
        order.pay_url = _pay_url(p.id, order.id)
    return order


# ------------------------------------------------------------------ webhook
def valid_signature(raw: bytes, timestamp: str, signature: str) -> bool:
    if not settings.LYNK_MERCHANT_KEY or not re.fullmatch(r"[0-9]{1,12}", timestamp):
        return False
    if abs(now() - int(timestamp)) > MAX_AGE:
        return False
    want = hmac.new(settings.LYNK_MERCHANT_KEY.encode(), timestamp.encode() + b"\n" + raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want.encode(), signature.encode())


def _rupiah(v) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError, OverflowError):
        return 0


def _order_id(items: list) -> str:
    for item in items:
        utm = item.get("utm_params") if isinstance(item, dict) else None
        if isinstance(utm, str):
            try:
                utm = json.loads(utm)
            except ValueError:
                continue
        found = str(utm.get("utm_content", "")) if isinstance(utm, dict) else ""
        if ORDER_ID.fullmatch(found):
            return found
    return ""


def receive(n: dict) -> str:
    """Terapkan satu webhook yang tanda tangannya udah dicek. Aman dikirim berkali-kali."""
    data = n.get("data") if isinstance(n.get("data"), dict) else {}
    if n.get("event") != "payment.received" or data.get("message_title") == "TEST Webhook POST":
        return "ignored"
    msg = data.get("message_data") if isinstance(data.get("message_data"), dict) else {}
    ref = str(msg.get("refId") or "")[:64]
    if not ref or data.get("message_action") != "SUCCESS":
        return "ignored"
    totals = msg.get("totals") if isinstance(msg.get("totals"), dict) else {}
    items = msg.get("items") if isinstance(msg.get("items"), list) else []
    customer = msg.get("customer") if isinstance(msg.get("customer"), dict) else {}
    # customerPay bisa ketambahan biaya metode bayar, jadi harga barangnya juga harus cukup.
    paid = min(_rupiah(totals.get("customerPay")), _rupiah(totals.get("totalPrice")))
    row = LynkPayment(ref_id=ref, amount=_rupiah(totals.get("customerPay")), order_id=_order_id(items),
                      title=", ".join(str(i.get("title", "")) for i in items if isinstance(i, dict))[:200])
    try:
        with Session.begin() as s:
            if s.get(LynkPayment, ref) is not None:
                return "duplicate"
            row.note = _apply(s, row.order_id, paid)
            row.status = "unmatched" if row.note else "matched"
            if row.note:             # data pembeli cuma disimpan kalau perlu buat nyari orangnya
                row.email, row.name = str(customer.get("email") or "")[:320], str(customer.get("name") or "")[:200]
            s.add(row)
    except IntegrityError:           # webhook yang sama masuk barengan, yang satu lagi udah nyatet
        return "duplicate"
    if row.note:
        log.warning("pembayaran Lynk.id %s perlu dicek: %s", ref, row.note)
    return row.status


def _apply(s, order_id: str, paid: int) -> str:
    """Lunasin pesanannya. Return alasan kalau ga bisa, kosong kalau beres."""
    if not order_id:
        return "Ga ada nomor pesanannya."
    order = _lock(s, order_id)
    if order is None:
        return "Pesanannya ga ketemu."
    if order.status in ("paid", "refunded"):
        return "Pesanan ini udah pernah diproses. Mungkin kebayar dua kali."
    if paid < order.amount:
        return f"Yang dibayar kurang dari harga paket (Rp{order.amount:,}).".replace(",", ".")
    order.status, order.paid_at = "paid", now()
    grant_product(s, order)
    return ""


def _lock(s, order_id: str) -> Order | None:
    """Kunci user dulu baru order, urutannya sama dengan jalur bayar lain."""
    owner = s.scalar(select(Order.user_id).where(Order.id == order_id, Order.payment_type == METHOD))
    if owner is None:
        return None
    s.execute(select(User.id).where(User.id == owner).with_for_update())
    return s.scalar(select(Order).where(Order.id == order_id).with_for_update())


# ------------------------------------------------------------------ admin
def unmatched() -> list[dict]:
    with Session() as s:
        rows = s.scalars(select(LynkPayment).where(LynkPayment.status == "unmatched")
                         .order_by(LynkPayment.created_at)).all()
    return [{"ref": r.ref_id, "amount": r.amount, "title": r.title, "email": r.email, "name": r.name, "note": r.note,
             "created_at": r.created_at} for r in rows]


def _take(s, ref: str) -> LynkPayment:
    row = s.scalar(select(LynkPayment).where(LynkPayment.ref_id == ref).with_for_update())
    if row is None:
        raise HTTPException(404, "Pembayarannya ga ketemu.")
    if row.status != "unmatched":
        raise HTTPException(409, "Pembayaran ini udah diproses.")
    row.email = row.name = ""
    return row


def assign(ref: str, email: str, product_id: str) -> None:
    """Pasangin uang masuk ke akun host, terus paketnya langsung dikasih."""
    p = PRODUCTS.get(product_id)
    if p is None:
        raise HTTPException(404, "Paket ga ketemu.")
    with Session.begin() as s:
        row = _take(s, ref)
        users = s.scalars(select(User.id).where(func.lower(User.email) == email.strip().lower(), User.email != "")).all()
        if len(users) != 1:
            raise HTTPException(404, "Ga ada akun studio dengan email itu. Minta emailnya ke pembeli.")
        s.execute(select(User.id).where(User.id == users[0]).with_for_update())
        order = s.scalar(select(Order).where(
            Order.user_id == users[0], Order.product == p.id, Order.payment_type == METHOD, Order.status == "pending")
            .order_by(Order.created_at.desc()).limit(1).with_for_update())
        if order is None:
            order = Order(id=f"SGL-{secrets.token_hex(10)}", user_id=users[0], product=p.id, amount=row.amount,
                          payment_type=METHOD)
            s.add(order)
        order.status, order.paid_at = "paid", now()
        s.flush()
        grant_product(s, order)
        row.status, row.order_id = "matched", order.id


def dismiss(ref: str) -> None:
    """Udah diurus di luar studio, misalnya uangnya dibalikin."""
    with Session.begin() as s:
        _take(s, ref).status = "dismissed"
