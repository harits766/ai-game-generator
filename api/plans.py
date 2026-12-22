"""Paket dan harga. SATU-SATUNYA tempat ngatur harga, kuota, dan isi paket.

Harga selalu diambil dari sini waktu checkout; angka dari browser ga pernah dipercaya.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

HOUR = 3600
DAY = 24 * HOUR


@dataclass(frozen=True)
class Limits:
    rooms: int            # jumlah room AI per periode
    players: int          # maks pemain per room
    custom_games: bool    # boleh bikin game custom
    chats: int            # pesan chat Game Master per hari (WIB)


@dataclass(frozen=True)
class Product:
    id: str
    name: str
    price: int            # rupiah, sudah termasuk semua
    seconds: int          # lama aktif
    limits: Limits
    manual_start: bool    # True = tiket disimpan dulu, aktif pas host klik "Aktifkan"


FREE = Limits(rooms=3, players=15, custom_games=False, chats=15)      # per bulan kalender (WIB)

PRODUCTS: dict[str, Product] = {p.id: p for p in (
    Product("ticket", "Tiket Acara (24 jam)", 39_000, DAY,
            Limits(rooms=10, players=60, custom_games=True, chats=60), manual_start=True),
    Product("monthly", "Premium 30 hari", 99_000, 30 * DAY,
            Limits(rooms=40, players=60, custom_games=True, chats=60), manual_start=False),
)}


def public() -> dict:
    return {"free": asdict(FREE), "products": [asdict(p) for p in PRODUCTS.values()]}
