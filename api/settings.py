"""Konfigurasi API dari environment variable."""
from __future__ import annotations

import os

FIREBASE_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "ai-game-arena-capstone")
WEB_URL = os.environ.get("WEB_URL", "http://localhost:8000").rstrip("/")
# Alamat web yang boleh manggil API dari browser. Bisa lebih dari satu, pisah pakai koma.
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.environ.get("ALLOWED_ORIGINS", WEB_URL).split(",") if o.strip()]
# Akun Google yang boleh buka halaman admin. Bisa lebih dari satu, pisah pakai koma.
ADMIN_EMAILS = {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}
# Total pesan chat per hari (semua host) yang boleh pakai AI. Lewat dari itu dijawab tanpa AI, biar jatah Gemini
# gratis tetap kesisa buat bikin room. Satu pesan biasanya 2 panggilan AI (nyari data, terus milih).
CHAT_DAILY_TOTAL = int(os.environ.get("CHAT_DAILY_TOTAL", "100"))
MIDTRANS_SERVER_KEY = os.environ.get("MIDTRANS_SERVER_KEY", "")
MIDTRANS_PRODUCTION = os.environ.get("MIDTRANS_PRODUCTION", "0") == "1"
# Lynk.id: Merchant Key dari Settings > Integrations > Webhook, dan link produk buat tiap paket di api/plans.py.
LYNK_MERCHANT_KEY = os.environ.get("LYNK_MERCHANT_KEY", "").strip()
LYNK_URLS = {"ticket": os.environ.get("LYNK_URL_TICKET", "").strip(),
             "monthly": os.environ.get("LYNK_URL_MONTHLY", "").strip()}


def database_url() -> str:
    url = os.environ.get("DATABASE_URL", "sqlite:///data/runtime/arena.db")
    # Neon/Supabase ngasih "postgresql://"; SQLAlchemy perlu nama driver-nya.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url
