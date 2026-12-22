"""Tes API produk berbayar: login, kuota, paket, dan alur bayar Midtrans (Midtrans-nya dipalsukan)."""
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import select

from api import auth, billing, db, entitlements, main, settings
from core import library

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PROJECT = settings.FIREBASE_PROJECT_ID


def token(uid="host1", key=KEY, **over):
    t = int(time.time())
    claims = {"iss": f"https://securetoken.google.com/{PROJECT}", "aud": PROJECT, "sub": uid, "iat": t, "exp": t + 3600,
              "email": f"{uid}@contoh.id", "name": uid, "firebase": {"sign_in_provider": "google.com"}, **over}
    return jwt.encode(claims, key, algorithm="RS256")


def h(uid="host1"):
    return {"Authorization": f"Bearer {token(uid)}"}


class FakeMidtrans:
    """Pengganti server Midtrans: nyimpen status per order."""
    def __init__(self):
        self.status, self.created = {}, []

    def call(self, method, url, json=None):
        if method == "POST":
            self.created.append(json)
            oid = json["transaction_details"]["order_id"]
            return {"token": "t", "redirect_url": f"https://pay.test/{oid}"}
        return self.status.get(url.split("/v2/")[1].split("/")[0], {"status_code": "404"})

    def settle(self, oid, amount, tx="settlement", **kw):
        self.status[oid] = {"order_id": oid, "transaction_status": tx, "gross_amount": f"{amount}.00", "currency": "IDR",
                            "payment_type": "qris", "fraud_status": "accept", **kw}


@pytest.fixture
def env(tmp_path, monkeypatch):
    for k in ("GITHUB_TOKEN", "FIREBASE_DB_URL", "GEMINI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.setenv(k, "")
    monkeypatch.setenv("COMMERCIAL_MODE", "1")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/t.db")
    monkeypatch.setattr(library, "LIBRARY_STATE", tmp_path / "state.json")
    monkeypatch.setattr(library, "RUNTIME_REQUESTS", tmp_path / "req.csv")
    library._cache.clear()
    monkeypatch.setattr(auth._jwks, "get_signing_key_from_jwt", lambda t: type("K", (), {"key": KEY.public_key()}))
    monkeypatch.setattr(settings, "MIDTRANS_SERVER_KEY", "server-key")
    mt = FakeMidtrans()
    monkeypatch.setattr(billing, "_call", mt.call)
    # pura-pura AI jalan, biar kuota kepotong
    monkeypatch.setattr(main, "generate_rounds", lambda doc, game, n, topic, use_llm: ([{"q": "x"}] * n, {"provider": "gemini"}))
    with TestClient(main.app) as c:
        c.mt = mt
        c.post("/api/me/consent", headers=h())
        yield c
    library._cache.clear()


def room(c, uid="host1", **form):
    return c.post("/api/rooms", headers=h(uid), data={"game_id": "kuis_kilat", "players": 10, "topic": "kopi", **form})


def buy(c, product, uid="host1", pay=True):
    oid = c.post("/api/checkout", headers=h(uid), json={"product": product}).json()["order_id"]
    if pay:
        c.mt.settle(oid, c.mt.created[-1]["transaction_details"]["gross_amount"])
        assert notify(c, oid).status_code == 200
    return oid


def notify(c, oid, key="server-key", **kw):
    n = {"order_id": oid, "status_code": "200", "gross_amount": "39000.00", "transaction_status": "settlement", **kw}
    n["signature_key"] = hashlib.sha512(f"{oid}200{n['gross_amount']}{key}".encode()).hexdigest()
    return c.post("/api/webhooks/midtrans", json=n)


def me(c, uid="host1"):
    return c.get("/api/me", headers=h(uid)).json()


# ------------------------------------------------------------------ login
@pytest.mark.parametrize("tok", [
    "ngasal",
    token(key=rsa.generate_private_key(public_exponent=65537, key_size=2048)),
    token(aud="project-lain"),
    token(iss="https://securetoken.google.com/project-lain"),
    token(exp=int(time.time()) - 10),
    token(firebase={"sign_in_provider": "anonymous"}),
])
def test_bad_tokens_rejected(env, tok):
    assert env.get("/api/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_must_login_and_consent(env):
    assert env.get("/api/me").status_code == 401
    assert room(env, "baru").status_code == 403
    assert env.post("/api/checkout", headers=h("baru"), json={"product": "ticket"}).status_code == 403


# ------------------------------------------------------------------ kuota
def test_free_quota_and_limits(env):
    assert room(env, players=16).status_code == 402
    r = room(env)
    assert r.status_code == 200 and r.json()["max_players"] == 15
    room(env), room(env)
    assert me(env)["plan"]["left"] == 0
    assert room(env).status_code == 402
    env.post("/api/me/consent", headers=h("host2"))
    assert room(env, "host2").status_code == 200          # kuota per akun


def test_double_click_cannot_exceed_quota(env):
    with ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(lambda _: room(env).status_code, range(8)))
    assert codes.count(200) == 3 and codes.count(402) == 5


def test_quota_kept_when_ai_fails_or_room_fails(env, monkeypatch):
    monkeypatch.setattr(main, "generate_rounds", lambda *a, **k: ([{"q": "x"}], {"provider": "offline"}))
    assert room(env).json()["by_ai"] is False

    def boom(*a, **k):
        raise RuntimeError("firebase mati")
    monkeypatch.setattr(main.rooms, "create_room", boom)
    assert room(env).status_code == 502
    assert me(env)["plan"]["left"] == 3


def test_free_quota_resets_monthly(env):
    room(env)
    with db.Session.begin() as s:
        for u in s.scalars(select(db.Usage)):
            u.created_at = entitlements.month_start(db.now()) - 1
    assert me(env)["plan"]["left"] == 3


def test_room_payload_carries_player_limit():
    from core.catalog import GAME_BY_ID
    from core.rooms import build_payload
    g = GAME_BY_ID["kuis_kilat"]
    assert build_payload(g, [], 15, {"limit": 15}, {})["meta"]["limit"] == 15
    assert "limit" not in build_payload(g, [], 15, {}, {})["meta"]      # studio Streamlit lama ga berubah


def test_bad_document(env):
    r = env.post("/api/rooms", headers=h(), data={"game_id": "kuis_kilat"}, files={"file": ("a.pdf", b"bukan pdf")})
    assert r.status_code == 422 and me(env)["plan"]["left"] == 3


# ------------------------------------------------------------------ game custom
def test_custom_games_are_premium_and_private(env):
    assert env.post("/api/custom-games", headers=h(), json={"idea": "kuis"}).status_code == 402
    buy(env, "monthly")
    gid = env.post("/api/custom-games", headers=h(), json={"idea": "kuis"}).json()["id"]
    assert room(env, game_id=gid).status_code == 200
    env.post("/api/me/consent", headers=h("host2"))
    assert room(env, "host2", game_id=gid).status_code == 404
    env.delete(f"/api/custom-games/{gid}", headers=h("host2"))
    assert len(me(env)["custom_games"]) == 1


# ------------------------------------------------------------------ bayar
def test_ticket_is_saved_then_activated(env):
    buy(env, "ticket")
    m = me(env)
    assert m["plan"]["id"] == "free" and len(m["tickets"]) == 1
    tid = m["tickets"][0]["id"]
    assert env.post(f"/api/tickets/{tid}/activate", headers=h("host2")).status_code == 404
    assert env.post(f"/api/tickets/{tid}/activate", headers=h()).status_code == 200
    assert env.post(f"/api/tickets/{tid}/activate", headers=h()).status_code == 409
    p = me(env)["plan"]
    assert p["id"] == "ticket" and p["left"] == 10 and p["players"] == 60
    assert abs(p["ends_at"] - time.time() - 86400) < 5
    assert room(env, players=60).status_code == 200


def test_price_comes_from_server(env):
    buy(env, "ticket", pay=False)
    assert env.mt.created[-1]["transaction_details"]["gross_amount"] == 39_000
    assert env.post("/api/checkout", headers=h(), json={"product": "gratisan"}).status_code == 404


def test_duplicate_notifications_grant_once(env):
    oid = buy(env, "ticket")
    for _ in range(3):
        notify(env, oid)
    env.post(f"/api/orders/{oid}/sync", headers=h())
    assert len(me(env)["tickets"]) == 1


def test_forged_or_unconfirmed_payment_gives_nothing(env):
    oid = buy(env, "ticket", pay=False)
    assert notify(env, oid, key="kunci-palsu").status_code == 403
    assert notify(env, oid).status_code == 200                       # signature benar tapi Midtrans bilang belum ada
    env.mt.settle(oid, 1_000)
    notify(env, oid)                                                 # nominal ga cocok
    env.mt.settle(oid, 39_000, tx="capture", fraud_status="challenge")
    notify(env, oid)
    assert me(env)["tickets"] == [] and me(env)["orders"][0]["status"] == "pending"


def test_unknown_order_notification_is_acknowledged(env):
    assert notify(env, "payment_notif_test_1").status_code == 200


def test_paid_after_expire_still_counts_and_late_pending_ignored(env):
    oid = buy(env, "ticket", pay=False)
    env.mt.settle(oid, 39_000, tx="expire")
    notify(env, oid)
    assert me(env)["orders"][0]["status"] == "failed"
    env.mt.settle(oid, 39_000)
    notify(env, oid)
    env.mt.settle(oid, 39_000, tx="pending")
    notify(env, oid)
    assert me(env)["orders"][0]["status"] == "paid" and len(me(env)["tickets"]) == 1


def test_refund_revokes(env):
    oid = buy(env, "monthly")
    assert me(env)["plan"]["id"] == "monthly"
    env.mt.settle(oid, 99_000, tx="refund")
    notify(env, oid)
    assert me(env)["plan"]["id"] == "free"


def test_monthly_renewal_extends(env):
    buy(env, "monthly")
    first = me(env)["plan"]["ends_at"]
    buy(env, "monthly")
    with db.Session() as s:
        g = s.scalars(select(db.Grant).order_by(db.Grant.id)).all()
    assert g[1].starts_at == first and g[1].ends_at == first + 30 * 86400


def test_others_cannot_see_order(env):
    oid = buy(env, "ticket", pay=False)
    assert env.post(f"/api/orders/{oid}/sync", headers=h("host2")).status_code == 404


def test_payment_closed_without_key(env, monkeypatch):
    monkeypatch.setattr(settings, "MIDTRANS_SERVER_KEY", "")
    assert env.get("/api/plans").json()["payments"] is False
    assert env.post("/api/checkout", headers=h(), json={"product": "ticket"}).status_code == 503
    assert notify(env, "x", key="").status_code == 403


def test_delete_account_removes_personal_data(env):
    buy(env, "ticket")
    env.delete("/api/me", headers=h())
    with db.Session() as s:
        u = s.get(db.User, "host1")
        assert (u.email, u.name, u.consent_at) == ("", "", None) and s.scalar(select(db.Order)) is not None


# ------------------------------------------------------------------ data komersial
def test_commercial_scores_use_wikipedia_only(env):
    ml = library.ml_scores()
    assert not [c for c in ml.columns if "appeal" in c or "gtrends" in c]
    recs = env.post("/api/recommend", headers=h(), json={"players": 12}).json()["games"]
    assert len(recs) == 5
