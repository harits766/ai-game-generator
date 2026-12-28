"""Pilih jalur bayar, dan jalur Midtrans Snap: bikin transaksi, terima notifikasi, cocokin status.

Di jalur Midtrans, premium cuma dikasih setelah status dicek langsung ke server Midtrans. Isi notifikasi dan halaman
"pembayaran sukses" di browser cuma jadi tanda buat ngecek, bukan bukti bayar.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets

import requests
from fastapi import HTTPException
from sqlalchemy import func, select

from . import lynk, qris, settings
from .db import Grant, Order, Session, User, now
from .entitlements import grant_product
from .plans import HOUR, PRODUCTS

TIMEOUT = 10
MAX_PENDING_PER_HOUR = 10


def _host(kind: str) -> str:
    env = "" if settings.MIDTRANS_PRODUCTION else "sandbox."
    return f"https://{kind}.{env}midtrans.com"


def _call(method: str, url: str, **kw) -> dict:
    r = requests.request(method, url, auth=(settings.MIDTRANS_SERVER_KEY, ""), timeout=TIMEOUT,
                         headers={"Accept": "application/json"}, **kw)
    r.raise_for_status()
    return r.json()


def method() -> str:
    """Jalur bayar yang lagi dibuka: midtrans, lynk, qris, atau kosong.

    Yang otomatis duluan. Midtrans Sandbox paling belakang karena bukan uang beneran.
    """
    if settings.MIDTRANS_SERVER_KEY and settings.MIDTRANS_PRODUCTION:
        return "midtrans"
    if lynk.ready():
        return "lynk"
    if qris.image_version():
        return "qris"
    return "midtrans" if settings.MIDTRANS_SERVER_KEY else ""


def checkout(user: User, product_id: str) -> Order:
    via = method()
    if not via:
        raise HTTPException(503, "Pembayaran belum dibuka.")
    p = PRODUCTS.get(product_id)
    if p is None:
        raise HTTPException(404, "Paket ga ketemu.")
    if via == "qris":
        return qris.checkout(user, p)
    if via == "lynk":
        return lynk.checkout(user, p)
    with Session.begin() as s:
        recent = s.scalar(select(func.count()).select_from(Order).where(
            Order.user_id == user.id, Order.status == "pending", Order.created_at > now() - HOUR))
        if recent >= MAX_PENDING_PER_HOUR:
            raise HTTPException(429, "Kebanyakan bikin tagihan. Bayar yang udah ada atau coba sejam lagi.")
        order = Order(id=f"SGA-{secrets.token_hex(10)}", user_id=user.id, product=p.id, amount=p.price)
        s.add(order)
    try:
        snap = _call("POST", _host("app") + "/snap/v1/transactions", json={
            "transaction_details": {"order_id": order.id, "gross_amount": p.price},
            "item_details": [{"id": p.id, "price": p.price, "quantity": 1, "name": p.name}],
            "customer_details": {"first_name": user.name or "Host", "email": user.email},
            "callbacks": {"finish": f"{settings.WEB_URL}/studio/?order={order.id}"},
        })
        pay_url = snap["redirect_url"]
    except (requests.RequestException, KeyError) as e:
        with Session.begin() as s:
            s.get(Order, order.id).status = "failed"
        raise HTTPException(502, "Midtrans lagi gangguan, coba lagi sebentar.") from e
    with Session.begin() as s:
        order = s.get(Order, order.id)
        order.pay_url = pay_url
    return order


def valid_signature(n: dict) -> bool:
    raw = f"{n.get('order_id')}{n.get('status_code')}{n.get('gross_amount')}{settings.MIDTRANS_SERVER_KEY}"
    want = hashlib.sha512(raw.encode()).hexdigest()
    return bool(settings.MIDTRANS_SERVER_KEY) and hmac.compare_digest(want.encode(), str(n.get("signature_key")).encode())


def sync_order(order_id: str) -> str:
    """Tanya status terbaru ke Midtrans lalu terapkan. Aman dipanggil berkali-kali. Return status order."""
    with Session() as s:
        order = s.get(Order, order_id)
    if order is not None and order.payment_type in (qris.METHOD, lynk.METHOD):   # ditentuin admin atau webhook Lynk.id
        return order.status
    try:
        st = _call("GET", f"{_host('api')}/v2/{order_id}/status")
    except (requests.RequestException, ValueError) as e:
        raise HTTPException(503, "Belum bisa ngecek pembayaran, coba lagi sebentar.") from e
    return apply_status(order_id, st)


def apply_status(order_id: str, st: dict) -> str:
    tx = st.get("transaction_status")
    with Session.begin() as s:
        owner = s.scalar(select(Order.user_id).where(Order.id == order_id))
        # Kunci user dulu: dua perpanjangan yang lunas barengan harus nyambung, bukan numpuk.
        s.execute(select(User.id).where(User.id == owner).with_for_update())
        order = s.scalar(select(Order).where(Order.id == order_id).with_for_update())
        if order is None:
            raise HTTPException(404, "Order ga ketemu.")
        if tx is None:             # belum milih metode bayar: transaksinya belum ada di Midtrans
            return order.status
        same = (st.get("order_id") == order.id and st.get("currency", "IDR") == "IDR"
                and float(st.get("gross_amount") or 0) == order.amount)
        paid = same and (tx == "settlement" or (tx == "capture" and st.get("fraud_status") == "accept"))
        order.payment_type = st.get("payment_type", "")[:40]
        if paid and order.status in ("pending", "failed"):
            order.status, order.paid_at = "paid", now()
            grant_product(s, order)
        elif tx in ("refund", "chargeback") and order.status == "paid":
            order.status = "refunded"
            s.scalar(select(Grant).where(Grant.order_id == order.id)).revoked = True
        elif tx in ("deny", "cancel", "expire", "failure") and order.status == "pending":
            order.status = "failed"
        return order.status
