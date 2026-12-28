"""Tes API produk berbayar: login, kuota, paket, dan alur bayar Midtrans (Midtrans-nya dipalsukan)."""
import hashlib
import hmac
import json
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qsl, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from sqlalchemy import select

from api import auth, billing, chat, db, entitlements, feedback, lynk, main, settings
from core import agent, library, llm
from core.catalog import get_game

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
    feedback._cache.clear()
    monkeypatch.setattr(auth._jwks, "get_signing_key_from_jwt", lambda t: type("K", (), {"key": KEY.public_key()}))
    monkeypatch.setattr(settings, "MIDTRANS_SERVER_KEY", "server-key")
    mt = FakeMidtrans()
    monkeypatch.setattr(billing, "_call", mt.call)
    # pura-pura AI jalan, biar kuota kepotong
    monkeypatch.setattr(main, "generate_rounds", lambda doc, game, n, topic, use_llm, hints=(): ([{"q": "x"}] * n, {"provider": "gemini"}))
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
    assert env.get("/api/plans").json()["payments"] == ""
    assert env.post("/api/checkout", headers=h(), json={"product": "ticket"}).status_code == 503
    assert notify(env, "x", key="").status_code == 403


def test_delete_account_removes_personal_data(env):
    buy(env, "ticket")
    env.delete("/api/me", headers=h())
    with db.Session() as s:
        u = s.get(db.User, "host1")
        assert (u.email, u.name, u.consent_at) == ("", "", None) and s.scalar(select(db.Order)) is not None


# ------------------------------------------------------------------ QRIS manual
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


def admin_h(**over):
    return {"Authorization": f"Bearer {token('bos', email='Bos@contoh.id', email_verified=True, **over)}"}


@pytest.fixture
def shop(env, monkeypatch):
    """Studio dengan QRIS terpasang; Midtrans masih Sandbox."""
    monkeypatch.setattr(settings, "ADMIN_EMAILS", {"bos@contoh.id"})
    assert env.post("/api/admin/qris", headers=admin_h(), files={"file": ("q.png", PNG)}).status_code == 200
    return env


def order_qris(c, product="ticket", uid="host1"):
    c.post("/api/me/consent", headers=h(uid))
    r = c.post("/api/checkout", headers=h(uid), json={"product": product}).json()
    assert r["pay_url"] == ""
    return r["order_id"]


def proof(c, oid, uid="host1", data=PNG):
    return c.post(f"/api/orders/{oid}/proof", headers=h(uid), files={"file": ("b.png", data)})


def admin(c, oid, act, **kw):
    return c.post(f"/api/admin/orders/{oid}/{act}", headers=admin_h(), **kw)


def test_admin_needs_verified_listed_email(shop):
    oid = order_qris(shop)
    for hd in (h(), {}, {"Authorization": f"Bearer {token('x', email='bos@contoh.id')}"},
               {"Authorization": f"Bearer {token('x', email='bos@contoh.id', email_verified=False)}"}):
        assert shop.get("/api/admin/orders", headers=hd).status_code in (401, 403)
        assert shop.get(f"/api/admin/orders/{oid}/proof", headers=hd).status_code in (401, 403)
        assert shop.post("/api/admin/qris", headers=hd, files={"file": ("q.png", PNG)}).status_code in (401, 403)
        assert shop.delete("/api/admin/qris", headers=hd).status_code in (401, 403)
        for act in ("approve", "reject", "refund"):
            assert shop.post(f"/api/admin/orders/{oid}/{act}", headers=hd, json={}).status_code in (401, 403)
    assert me(shop)["admin"] is False and shop.get("/api/me", headers=admin_h()).json()["admin"] is True


def test_qris_beats_sandbox_but_not_production(shop, monkeypatch):
    p = shop.get("/api/plans").json()
    assert p["payments"] == "qris" and p["test_mode"] is False          # uang beneran, jangan ada label mode uji
    assert shop.get("/api/qris").content == PNG
    monkeypatch.setattr(settings, "MIDTRANS_PRODUCTION", True)
    assert shop.get("/api/plans").json()["payments"] == "midtrans"
    monkeypatch.setattr(settings, "MIDTRANS_PRODUCTION", False)
    shop.delete("/api/admin/qris", headers=admin_h())
    assert shop.get("/api/plans").json()["payments"] == "midtrans"


def test_qris_full_flow_grants_once(shop):
    oid = order_qris(shop)
    assert proof(shop, oid).status_code == 200
    o = me(shop)["orders"][0]
    assert o["status"] == "review" and o["qris"] and me(shop)["tickets"] == []
    row = shop.get("/api/admin/orders", headers=admin_h()).json()["orders"][0]
    assert row["id"] == oid and 39_000 - 499 <= row["amount"] < 39_000 and row["proof_at"]
    assert shop.get(f"/api/admin/orders/{oid}/proof", headers=admin_h()).content == PNG
    with ThreadPoolExecutor(4) as ex:
        codes = list(ex.map(lambda _: admin(shop, oid, "approve").status_code, range(4)))
    assert sorted(codes) == [200, 409, 409, 409]
    assert len(me(shop)["tickets"]) == 1 and me(shop)["orders"][0]["status"] == "paid"
    assert proof(shop, oid).status_code == 409


def test_qris_amounts_unique_and_order_reused(shop):
    first = order_qris(shop)
    assert order_qris(shop) == first
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda i: order_qris(shop, uid=f"p{i}"), range(20)))
    amounts = [o["amount"] for o in shop.get("/api/admin/orders", headers=admin_h()).json()["orders"]]
    assert len(amounts) == len(set(amounts)) == 21


def test_qris_reject_then_resend(shop):
    oid = order_qris(shop, "monthly")
    proof(shop, oid)
    assert admin(shop, oid, "reject", json={"note": "Uangnya belum masuk"}).status_code == 200
    o = me(shop)["orders"][0]
    assert o["status"] == "failed" and o["note"] == "Uangnya belum masuk"
    assert proof(shop, oid).status_code == 200
    assert me(shop)["orders"][0]["note"] == ""
    admin(shop, oid, "approve")
    assert me(shop)["plan"]["id"] == "monthly"
    admin(shop, oid, "refund")
    assert me(shop)["plan"]["id"] == "free" and me(shop)["orders"][0]["status"] == "refunded"
    assert admin(shop, oid, "approve").status_code == 409


def test_qris_proof_is_checked(shop):
    oid = order_qris(shop)
    assert proof(shop, oid, uid="orang-lain").status_code == 404
    assert proof(shop, oid, data=b"<svg onload=alert(1)>").status_code == 422
    assert proof(shop, oid, data=PNG + b"0" * 2 * 1024 * 1024).status_code == 413
    with db.Session.begin() as s:
        s.get(db.Order, oid).created_at -= 8 * 86400
    assert proof(shop, oid).status_code == 409
    assert order_qris(shop) != oid


def test_qris_order_ignores_midtrans(shop):
    oid = order_qris(shop)
    shop.mt.settle(oid, 39_000)
    assert notify(shop, oid).json()["status"] == "pending"
    assert shop.post(f"/api/orders/{oid}/sync", headers=h()).json()["status"] == "pending"
    # sebaliknya, order Midtrans ga bisa diaktifin dari halaman admin
    shop.delete("/api/admin/qris", headers=admin_h())
    assert admin(shop, buy(shop, "ticket", pay=False), "approve").status_code == 404


def test_qris_delete_account(shop):
    oid = order_qris(shop)
    proof(shop, oid)
    assert shop.delete("/api/me", headers=h()).status_code == 409
    admin(shop, oid, "approve")
    assert shop.delete("/api/me", headers=h()).status_code == 200
    with db.Session() as s:
        assert s.get(db.Proof, oid) is None and s.get(db.Order, oid) is not None


# ------------------------------------------------------------------ Lynk.id
@pytest.fixture
def lynk_shop(shop, monkeypatch):
    monkeypatch.setattr(settings, "LYNK_MERCHANT_KEY", "kunci-toko")
    monkeypatch.setattr(settings, "LYNK_URLS", {"ticket": "https://lynk.id/toko/abc?x=1&utm_source=lama", "monthly": "https://lynk.id/toko/def"})
    return shop


def order_lynk(c, product="ticket", uid="host1"):
    c.post("/api/me/consent", headers=h(uid))
    r = c.post("/api/checkout", headers=h(uid), json={"product": product}).json()
    q = dict(parse_qsl(urlsplit(r["pay_url"]).query))
    assert q["utm_content"] == r["order_id"] and q["utm_source"] == "sigmagenk"
    return r["order_id"]


def lynk_event(oid, price=39_000, ref="ref1", fee=0, **data):
    utm = {"utm_source": "sigmagenk", "utm_content": oid} if oid else None
    return {"event": "payment.received", "data": {
        "message_action": "SUCCESS", "message_code": "0", "message_id": "API_1", "message_title": "", **data,
        "message_data": {"refId": ref, "customer": {"email": "Beda@contoh.id", "name": "Siti"},
                         "items": [{"title": "Tiket", "price": price, "qty": 1, "utm_params": utm}],
                         "totals": {"grandTotal": price, "customerPay": price + fee, "convenienceFee": fee, "totalPrice": price}}}}


def send_lynk(c, event, key="kunci-toko", ts=None, body=None):
    raw = json.dumps(event, indent=1).encode()
    ts = str(int(time.time()) if ts is None else ts)
    sig = hmac.new(key.encode(), ts.encode() + b"\n" + raw, hashlib.sha256).hexdigest()
    return c.post("/api/webhooks/lynk", content=body or raw, headers={"X-Lynk-Timestamp": ts, "X-Lynk-Signature-V2": sig})


def test_lynk_signature_matches_official_vector(monkeypatch):
    """Contoh resmi dari api.lynk.id/docs, bagian Verify webhooks."""
    raw = (b'{"event": "payment.received", "data": {"message_id": "API_CALL_1795400000000000_1234567", "message_data": '
           b'{"refId": "0481f96ff032bb60b704c9f140f93c91", "totals": {"grandTotal": 59000}}}}')
    monkeypatch.setattr(settings, "LYNK_MERCHANT_KEY", "lynk-test-merchant-key")
    monkeypatch.setattr(lynk, "now", lambda: 1795400001)
    sig = "89bd033c4cb5f854981e321a91eca5cb19bc100de09df73358dc6d1b0c9f8f0a"
    assert lynk.valid_signature(raw, "1795400000", sig)
    assert not lynk.valid_signature(raw + b" ", "1795400000", sig)
    monkeypatch.setattr(lynk, "now", lambda: 1795400301)
    assert not lynk.valid_signature(raw, "1795400000", sig)


def test_lynk_replaces_qris_only_when_complete(lynk_shop, monkeypatch):
    assert lynk_shop.get("/api/plans").json()["payments"] == "lynk"
    monkeypatch.setattr(settings, "LYNK_URLS", {"ticket": "https://lynk.id/toko/abc", "monthly": ""})
    assert lynk_shop.get("/api/plans").json()["payments"] == "qris"


def test_lynk_pays_and_grants_once(lynk_shop):
    oid = order_lynk(lynk_shop)
    assert order_lynk(lynk_shop) == oid                                    # klik beli lagi = pesanan yang sama
    assert lynk_shop.post(f"/api/orders/{oid}/sync", headers=h()).json()["status"] == "pending"
    with ThreadPoolExecutor(4) as ex:
        got = sorted(r.json()["status"] for r in ex.map(lambda _: send_lynk(lynk_shop, lynk_event(oid, fee=4400)), range(4)))
    assert got == ["duplicate", "duplicate", "duplicate", "matched"]
    assert len(me(lynk_shop)["tickets"]) == 1
    assert lynk_shop.post(f"/api/orders/{oid}/sync", headers=h()).json()["status"] == "paid"
    with db.Session() as s:
        assert s.get(db.LynkPayment, "ref1").email == ""                   # data pembeli ga disimpan kalau cocok
    assert admin(lynk_shop, oid, "refund").status_code == 200 and me(lynk_shop)["tickets"] == []


def test_lynk_rejects_forged_old_or_test_events(lynk_shop, monkeypatch):
    oid = order_lynk(lynk_shop)
    ev = lynk_event(oid)
    assert send_lynk(lynk_shop, ev, key="salah").status_code == 403
    assert send_lynk(lynk_shop, ev, ts=int(time.time()) - 400).status_code == 403
    assert send_lynk(lynk_shop, ev, body=json.dumps(lynk_event(oid, ref="x")).encode()).status_code == 403
    assert lynk_shop.post("/api/webhooks/lynk", json=ev).status_code == 403
    assert send_lynk(lynk_shop, lynk_event(oid, message_title="TEST Webhook POST")).json()["status"] == "ignored"
    assert send_lynk(lynk_shop, {**ev, "event": "payment.expired"}).json()["status"] == "ignored"
    assert send_lynk(lynk_shop, {"event": "payment.received", "data": []}).json()["status"] == "ignored"
    monkeypatch.setattr(settings, "LYNK_MERCHANT_KEY", "")
    assert send_lynk(lynk_shop, ev, key="").status_code == 403
    assert me(lynk_shop)["tickets"] == []


def test_lynk_odd_payments_wait_for_admin(lynk_shop):
    month = order_lynk(lynk_shop, "monthly")
    # bayar tiket murah tapi nempelin nomor pesanan paket mahal; biaya metode bayar ga boleh nutupin kurangnya
    assert send_lynk(lynk_shop, lynk_event(month, 39_000, "murah", fee=60_000)).json()["status"] == "unmatched"
    assert send_lynk(lynk_shop, lynk_event("", 39_000, "polos")).json()["status"] == "unmatched"
    assert send_lynk(lynk_shop, lynk_event("SGL-" + "0" * 20, 39_000, "ngarang")).json()["status"] == "unmatched"
    assert me(lynk_shop)["plan"]["id"] == "free"
    act = lambda ref, what, hd=None, **j: lynk_shop.post(f"/api/admin/lynk/{ref}/{what}", headers=hd or admin_h(), json=j).status_code
    assert act("polos", "assign", h(), email="host1@contoh.id", product="ticket") == 403
    assert act("polos", "assign", email="gaada@contoh.id", product="ticket") == 404
    assert act("polos", "assign", email="", product="ticket") == 404
    rows = lynk_shop.get("/api/admin/orders", headers=admin_h()).json()["unmatched"]
    assert {r["ref"] for r in rows} == {"murah", "polos", "ngarang"} and rows[0]["email"] == "Beda@contoh.id"
    assert act("polos", "assign", email="Host1@contoh.id", product="ticket") == 200
    assert act("polos", "assign", email="host1@contoh.id", product="ticket") == 409
    assert act("murah", "dismiss") == 200 and act("ngarang", "dismiss") == 200
    assert lynk_shop.get("/api/admin/orders", headers=admin_h()).json()["unmatched"] == []
    assert len(me(lynk_shop)["tickets"]) == 1


def test_lynk_paid_twice_is_flagged(lynk_shop):
    oid = order_lynk(lynk_shop, "monthly")
    assert send_lynk(lynk_shop, lynk_event(oid, 99_000, "a")).json()["status"] == "matched"
    assert send_lynk(lynk_shop, lynk_event(oid, 99_000, "b")).json()["status"] == "unmatched"
    assert me(lynk_shop)["plan"]["id"] == "monthly"


def test_old_qris_orders_survive_the_switch(shop, monkeypatch):
    oid = order_qris(shop)
    monkeypatch.setattr(settings, "LYNK_MERCHANT_KEY", "k")
    monkeypatch.setattr(settings, "LYNK_URLS", {"ticket": "https://lynk.id/a", "monthly": "https://lynk.id/b"})
    assert shop.get("/api/qris").status_code == 200 and proof(shop, oid).status_code == 200
    assert admin(shop, oid, "approve").status_code == 200 and len(me(shop)["tickets"]) == 1


def test_admin_can_activate_lynk_order_if_webhook_lost(lynk_shop):
    oid = order_lynk(lynk_shop)
    assert admin(lynk_shop, oid, "reject", json={}).status_code == 404
    assert admin(lynk_shop, oid, "approve").status_code == 200 and len(me(lynk_shop)["tickets"]) == 1


# ------------------------------------------------------------------ data komersial
def test_commercial_scores_use_wikipedia_only(env):
    ml = library.ml_scores()
    assert not [c for c in ml.columns if "appeal" in c or "gtrends" in c]


# ------------------------------------------------------------------ menu 15 game
def test_recommend_offers_menu_games(env):
    recs = env.post("/api/recommend", headers=h(), json={"players": 12}).json()["games"]
    assert len(recs) == 15 and all(r["reasons"] for r in recs)
    few = {r["id"] for r in env.post("/api/recommend", headers=h(), json={"players": 2}).json()["games"]}
    assert "werewolf" not in few and "bingo" in few


def test_game_without_content_is_free(env):
    r = room(env, game_id="werewolf")
    assert r.status_code == 200 and r.json()["items"] == 0
    assert me(env)["plan"]["left"] == 3


# ------------------------------------------------------------------ chat Game Master & editor game custom
def post_chat(c, *texts, uid="host1", **form):
    msgs = [{"role": "user" if i % 2 == 0 else "assistant", "content": t} for i, t in enumerate(texts)]
    return c.post("/api/chat", headers={**h(uid), "Accept": "application/x-ndjson"}, json={"messages": msgs, **form})


def ask(c, *texts, **kw):
    """Return (langkah, jawaban) dari baris-baris NDJSON."""
    lines = [json.loads(x) for x in post_chat(c, *texts, **kw).text.splitlines()]
    assert [set(x) for x in lines] == [{"step"}] * (len(lines) - 1) + [{"done"}]
    return [x["step"] for x in lines[:-1]], lines[-1]["done"]


class FakeModel(GenericFakeChatModel):
    bound: list = []

    def bind_tools(self, tools, **kw):
        self.bound.append(({t.name for t in tools}, kw.get("tool_choice")))
        return self


def fake_ai(monkeypatch, *turns):
    """Model palsu, tapi agent, middleware, dan tools-nya asli. Tiap turn = teks, atau daftar (tool, argumen)."""
    calls = []

    def replies():
        for t in turns:
            calls.append(t)
            yield AIMessage(t) if isinstance(t, str) else AIMessage("", tool_calls=[
                {"name": n, "args": a, "id": f"{len(calls)}-{i}"} for i, (n, a) in enumerate(t)])
        raise RuntimeError("model mati")
    model = FakeModel(messages=replies())
    monkeypatch.setattr(chat, "provider_names", lambda: ["gemini"])
    monkeypatch.setattr(chat, "chat_models", lambda *a, **k: [model])
    fake_ai.bound = model.bound
    return calls


def search(**need):
    return [("cari_game", need), ("cek_tren", {}), ("cek_penilaian", {})]


def pick(*ids, **more):
    return [("rekomendasikan", {"balasan": "Ini tiga pilihannya.", "pilihan": [{"game_id": i, "alasan": f"alasan {i}"} for i in ids], **more})]


def ids(answer):
    return [g["game_id"] for g in answer["proposal"]["games"]]


def test_chat_agent_recommends_three_but_never_creates_room(env, monkeypatch):
    calls = fake_ai(monkeypatch, search(players=14, duration_min=30, event_type="keluarga"), pick("tabu_kilat", "kibul", "bingo"))
    steps, r = ask(env, "arisan 14 orang", topic="masakan")
    assert r["by_ai"] and len(calls) == 2                        # tool penutup ga manggil model lagi
    assert [choice for _, choice in fake_ai.bound] == [None, "any"]            # habis nyari, model wajib milih
    assert fake_ai.bound[1][0] == {"rekomendasikan", "rancang_game"}
    steps = sorted(steps)                                        # tiga tools jalan barengan, urutan selesainya bebas
    assert len(steps) == 3 and "banyak dicari" in steps[0] and "penilaian" in steps[1]
    assert steps[2].startswith("Nyaring 15 game buat 14 pemain, 30 menit")
    p = r["proposal"]
    assert ids(r) == ["tabu_kilat", "kibul", "bingo"] and p["games"][0]["name"] == "Kata Terlarang"
    assert p["games"][0]["why"] == "alasan tabu_kilat" and (p["players"], p["duration_min"], p["event_type"], p["topic"]) == (14, 30, "keluarga", "masakan")
    assert me(env)["plan"]["left"] == 3


def test_chat_steps_only_show_tools_that_ran(env, monkeypatch):
    fake_ai(monkeypatch, [("cek_tren", {})], pick("kibul", "bingo", "adu_receh"))
    steps, _ = ask(env, "yang lagi rame dong")
    assert len(steps) == 1 and "banyak dicari" in steps[0]
    fake_ai(monkeypatch, "Acaranya buat siapa?")
    steps, r = ask(env, "halo")
    assert steps == [] and r["reply"] == "Acaranya buat siapa?" and r["by_ai"] and r["proposal"] is None


def test_chat_replaces_games_that_dont_exist_or_dont_fit(env, monkeypatch):
    fake_ai(monkeypatch, pick("c_punya_orang", "undercover", "kuis_kilat", "kuis_kilat", players=9999, event_type="konser"))
    _, r = ask(env, "bikin game")
    p = r["proposal"]
    assert ids(r)[0] == "kuis_kilat" and len(set(ids(r))) == 3
    assert all(get_game(g)["max_players"] >= 60 for g in ids(r)) and p["players"] == 60 and p["event_type"] == "komunitas"


def test_chat_asking_for_others_never_repeats(env, monkeypatch):
    fake_ai(monkeypatch, search(), pick("si_paling", "kibul", "satu_frekuensi"))
    steps, r = ask(env, "arisan", "Coba ini. [usulan: Adu Receh, Si Paling..., Kibul]", "yang lain dong")
    assert not set(ids(r)) & {"adu_receh", "si_paling", "kibul"} and len(ids(r)) == 3 and ids(r)[0] == "satu_frekuensi"
    assert any("12 cocok" in s for s in steps)
    fake_ai(monkeypatch)                                         # cuma 4 game yang muat buat 2 orang
    assert len(ids(ask(env, "berdua", "[usulan: Kuis Kilat, Bingo, Teka-Teki Silang]", "yang lain dong", players=2)[1])) == 3


def test_chat_custom_idea(env, monkeypatch):
    fake_ai(monkeypatch, [("rancang_game", {"balasan": "Gas", "ide": "balapan istilah kantor"})])
    _, r = ask(env, "gua punya ide")
    assert r["proposal"] == {"kind": "custom", "idea": "balapan istilah kantor"}


def test_chat_agent_stuck_or_dead_falls_back(env, monkeypatch):
    calls = fake_ai(monkeypatch, *[search()] * 9)                # nyari terus, ga pernah milih
    steps, r = ask(env, "gathering 12 orang")
    assert len(calls) <= chat.MAX_CALLS and not r["by_ai"] and len(ids(r)) == 3 and steps
    fake_ai(monkeypatch)                                         # langsung mati
    steps, r = ask(env, "gathering 12 orang")
    assert len(steps) == 1 and not r["by_ai"] and len(ids(r)) == 3


def test_chat_works_without_ai(env):
    _, r = ask(env, "gathering kantor 12 orang 30 menit topik keamanan data")
    p = r["proposal"]
    assert not r["by_ai"] and (p["duration_min"], p["topic"]) == (30, "keamanan data") and len(ids(r)) == 3
    p = ask(env, "anak magang 9 orang, setengah jam. temanya budaya kerja")[1]["proposal"]
    assert (p["duration_min"], p["topic"]) == (30, "budaya kerja")
    shown = f"{r['reply']} [usulan: {', '.join(g['name'] for g in r['proposal']['games'])}]"
    assert not set(ids(ask(env, "kantor 12 orang", shown, "yang lain dong")[1])) & set(ids(r))
    assert ask(env, "halo")[1]["proposal"] is None
    assert ask(env, "gua punya ide game baru, balapan jawab")[1]["proposal"]["kind"] == "custom"
    assert len(ids(ask(env, "bikin game dong", players=2)[1])) == 3
    for said, gid in (("main werewolf dong", "werewolf"), ("mau truth or dare", "truth_or_dare"), ("bikin undercover", "undercover"),
                      ("gas kata terlarang", "tabu_kilat"), ("main tts yuk", "teka_teki_silang")):
        assert ids(ask(env, said)[1])[0] == gid
    assert env.post("/api/chat", headers=h(), json={"messages": [{"role": "user", "content": " "}]}).status_code == 422


def test_chat_old_studio_page_still_gets_one_json(env):
    def old(text):
        return env.post("/api/chat", headers=h(), json={"messages": [{"role": "user", "content": text}]}).json()
    r = old("main werewolf dong")
    assert r["proposal"]["kind"] == "room" and r["proposal"]["game_id"] == "werewolf" and "Malam Serigala" in r["reply"]
    assert r["left"] == 14 and old("halo")["proposal"] is None and old("gua punya ide game baru")["proposal"]["kind"] == "custom"


def test_chat_search_result_fits_in_the_prompt():
    own = [{**agent.TEMPLATE, "id": f"c_{i}", "name": f"Game {i}"} for i in range(3)]
    found = chat.Tools(chat.ChatIn(messages=[{"role": "user", "content": "x"}]), own).cari_game()
    assert len(found["game"]) == 18 and len(json.dumps(found, ensure_ascii=False)) < 6000      # batas di to_langchain_tools


def test_chat_limits(env, monkeypatch):
    used = []
    monkeypatch.setattr(chat, "provider_names", lambda: ["gemini"])
    monkeypatch.setattr(chat, "chat_models", lambda *a: [])
    monkeypatch.setattr(chat, "stream_agent", lambda *a: iter([used.append(1) or {"text": "hai"}]))
    monkeypatch.setattr(settings, "CHAT_DAILY_TOTAL", 5)
    with ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(lambda _: post_chat(env, "halo").status_code, range(20)))
    assert codes.count(200) == 15 and codes.count(429) == 5
    assert len(used) == 5                          # sisanya dijawab tanpa AI
    assert post_chat(env, "halo", uid="baru").status_code == 403


def test_options_list_every_menu_game(env):
    o = env.get("/api/options").json()
    assert len(o["games"]) == 15 and [g["rank"] for g in o["games"][:3]] == [1, 2, 3] and o["games"][-1]["rank"] is None
    assert [g["id"] for g in o["games"] if not g["needs_content"]] == ["werewolf"]
    assert room(env, game_id="werewolf", players=2).status_code == 422


def test_edit_custom_game(env):
    buy(env, "monthly")
    gid = env.post("/api/custom-games", headers=h(), json={"idea": "tebak istilah"}).json()["id"]
    spec = me(env)["custom_games"][0]
    new = {**spec, "name": "Balap Istilah", "rounds": 5}
    assert env.post(f"/api/custom-games/{gid}", headers=h(), json=new).status_code == 200
    saved = me(env)["custom_games"][0]
    assert saved["name"] == "Balap Istilah" and saved["rounds"] == 5 and saved["id"] == gid and saved["custom"]
    assert room(env, game_id=gid).json()["items"] == 5
    assert env.post(f"/api/custom-games/{gid}", headers=h(), json={**new, "rules": ["satu"]}).status_code == 422
    env.post("/api/me/consent", headers=h("lain"))
    assert env.post(f"/api/custom-games/{gid}", headers=h("lain"), json=new).status_code == 402
    buy(env, "monthly", uid="lain")
    assert env.post(f"/api/custom-games/{gid}", headers=h("lain"), json=new).status_code == 404


def test_custom_games_avoid_other_brands(env, monkeypatch):
    buy(env, "monthly")
    spec = {**agent.TEMPLATE, "name": "Undercover Kantor", "rules": ["a", "b", "c", "d"]}
    monkeypatch.setattr(agent, "library_has_llm", lambda: True)
    monkeypatch.setattr(agent, "structured", lambda *a, **k: (agent.GameSpec(**spec), "gemini"))
    made = env.post("/api/custom-games", headers=h(), json={"idea": "cari penyusup"}).json()
    assert "undercover" not in made["name"].lower()          # AI ngeyel: pakai bank ide sendiri
    saved = me(env)["custom_games"][0]
    for name, code in (("Kahoot Kantor", 422), ("Cari Mr. White", 422), ("Unorganized", 200)):
        assert env.post(f"/api/custom-games/{made['id']}", headers=h(), json={**saved, "name": name}).status_code == code
