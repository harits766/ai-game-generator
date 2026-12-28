"""Tabel dan koneksi database. Postgres di produksi, SQLite buat lokal dan tes.

Semua waktu disimpan sebagai epoch detik (UTC) biar sama persis di dua database itu.
"""
from __future__ import annotations

import time
from pathlib import Path

from sqlalchemy import JSON, BigInteger, Float, ForeignKey, Integer, LargeBinary, String, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .settings import database_url


def now() -> int:
    return int(time.time())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)      # uid Firebase Auth
    email: Mapped[str] = mapped_column(String(320), default="")
    name: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)
    consent_at: Mapped[int | None] = mapped_column(BigInteger)          # setuju syarat + umur 18+
    is_admin = False      # bukan kolom: diisi api/auth.py dari token login


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    product: Mapped[str] = mapped_column(String(20))
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | review | paid | failed | refunded
    payment_type: Mapped[str] = mapped_column(String(40), default="")
    pay_url: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)
    paid_at: Mapped[int | None] = mapped_column(BigInteger)


class Grant(Base):
    """Hak premium. order_id unik, jadi satu pembayaran ga mungkin ngasih premium dua kali."""
    __tablename__ = "grants"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), unique=True)
    product: Mapped[str] = mapped_column(String(20))
    starts_at: Mapped[int | None] = mapped_column(BigInteger)           # None = tiket belum diaktifkan
    ends_at: Mapped[int | None] = mapped_column(BigInteger)
    revoked: Mapped[bool] = mapped_column(default=False)


class Proof(Base):
    """Bukti bayar QRIS manual. Satu per pesanan; kirim ulang = ganti yang lama."""
    __tablename__ = "proofs"
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    mime: Mapped[str] = mapped_column(String(20))
    uploaded_at: Mapped[int] = mapped_column(BigInteger)
    note: Mapped[str] = mapped_column(String(200), default="")          # alasan kalau ditolak


class LynkPayment(Base):
    """Uang masuk dari webhook Lynk.id. ref_id unik, jadi webhook yang dikirim ulang ga ngasih premium dua kali."""
    __tablename__ = "lynk_payments"
    ref_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(50), default="")       # bukan ForeignKey: isinya dari link pembeli
    amount: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200), default="")
    email: Mapped[str] = mapped_column(String(320), default="")         # email & nama cuma diisi selama belum cocok
    name: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), index=True)         # matched | unmatched | dismissed
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)


class Asset(Base):
    """Gambar yang dipasang admin. Sekarang cuma "qris"."""
    __tablename__ = "assets"
    key: Mapped[str] = mapped_column(String(20), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    mime: Mapped[str] = mapped_column(String(20))
    updated_at: Mapped[int] = mapped_column(BigInteger)


class Usage(Base):
    """Satu baris per room. charged=False: ga motong kuota (AI gagal, room pakai mode hemat)."""
    __tablename__ = "usage"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    grant_id: Mapped[int | None] = mapped_column(ForeignKey("grants.id"))
    game_id: Mapped[str] = mapped_column(String(40), default="")
    room_code: Mapped[str] = mapped_column(String(10), default="")
    charged: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)


class ChatUse(Base):
    """Jumlah pesan chat per host per hari (WIB). Isi pesannya ga disimpan."""
    __tablename__ = "chat_use"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    n: Mapped[int] = mapped_column(Integer)


class CustomGame(Base):
    __tablename__ = "custom_games"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    spec: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)


class AiCall(Base):
    """Satu baris per panggilan AI. Isi prompt dan jawabannya ga disimpan."""
    __tablename__ = "ai_calls"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    purpose: Mapped[str] = mapped_column(String(20))                    # soal | chat | desain | keluhan
    provider: Mapped[str] = mapped_column(String(10))
    model: Mapped[str] = mapped_column(String(60))
    ok: Mapped[bool] = mapped_column()
    ms: Mapped[int] = mapped_column(Integer)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    usd: Mapped[float] = mapped_column(Float, default=0.0)
    error: Mapped[str] = mapped_column(String(160), default="")
    created_at: Mapped[int] = mapped_column(BigInteger, default=now, index=True)


class ContentCheck(Base):
    """Nilai otomatis soal buatan AI: berapa yang diminta, berapa yang lolos aturan, berapa yang jawabannya ada di materi."""
    __tablename__ = "content_checks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_id: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(60))
    asked: Mapped[int] = mapped_column(Integer)
    kept: Mapped[int] = mapped_column(Integer)
    grounded: Mapped[int | None] = mapped_column(Integer)               # None = ga ada materi, atau game tanpa jawaban
    created_at: Mapped[int] = mapped_column(BigInteger, default=now, index=True)


class Feedback(Base):
    """Penilaian peserta atau host. id = hash dari uid + room + game: bisa diganti orangnya, tapi uid-nya ga disimpan."""
    __tablename__ = "feedback"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    room_code: Mapped[str] = mapped_column(String(10), index=True)
    game_id: Mapped[str] = mapped_column(String(40))
    role: Mapped[str] = mapped_column(String(10))                       # host | peserta
    rating: Mapped[int] = mapped_column(Integer)
    tags: Mapped[list] = mapped_column(JSON)                            # keluhan yang dipilih orangnya
    auto_tags: Mapped[list] = mapped_column(JSON)                       # keluhan yang dibaca dari komentar
    auto_by: Mapped[str] = mapped_column(String(60), default="")        # nama model, atau "aturan"
    comment: Mapped[str] = mapped_column(String(300), default="")       # dikosongin setelah 180 hari
    content_by: Mapped[str] = mapped_column(String(80), default="")     # model pembuat soalnya, atau "bawaan"
    created_at: Mapped[int] = mapped_column(BigInteger, default=now, index=True)


Session = sessionmaker(expire_on_commit=False)


def connect(url: str | None = None):
    url = url or database_url()
    if url.startswith("sqlite:///"):
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url)
        # SQLite ga kenal SELECT ... FOR UPDATE, jadi transaksinya langsung ngunci buat nulis.
        event.listen(engine, "connect", lambda c, _: setattr(c, "isolation_level", None))
        event.listen(engine, "begin", lambda c: c.exec_driver_sql("BEGIN IMMEDIATE"))
    else:
        engine = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)
    Base.metadata.create_all(engine)
    Session.configure(bind=engine)
    return engine
