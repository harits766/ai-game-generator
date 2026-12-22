"""Tes API produk berbayar: login, kuota, paket, dan alur bayar Midtrans (Midtrans-nya dipalsukan)."""
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import select

from api import auth, billing, chat, db, entitlements, feedback, main, settings
from core import agent, library, llm
from core.catalog import MENU_GAMES, get_game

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
def ask(c, *texts, uid="host1", **form):
    msgs = [{"role": "user" if i % 2 == 0 else "assistant", "content": t} for i, t in enumerate(texts)]
    return c.post("/api/chat", headers=h(uid), json={"messages": msgs, **form})


def fake_ai(monkeypatch, **turn):
    calls = []
    monkeypatch.setattr(chat, "provider_names", lambda: ["gemini"])
    monkeypatch.setattr(chat, "structured", lambda schema, system, prompt, **kw: (
        calls.append(prompt), (chat.Turn(**turn) if turn else None, "gemini"))[1])
    return calls


def test_chat_proposes_but_never_creates_room(env, monkeypatch):
    calls = fake_ai(monkeypatch, reply="Coba Kata Terlarang", action="room", game_id="tabu_kilat", players=14)
    r = ask(env, "arisan 14 orang", topic="masakan").json()
    assert r["by_ai"] and len(calls) == 1
    assert r["proposal"] | {"desc": ""} == {"kind": "room", "game_id": "tabu_kilat", "name": "Kata Terlarang", "desc": "",
                                            "players": 14, "duration_min": 20, "event_type": "komunitas", "topic": "masakan"}
    assert me(env)["plan"]["left"] == 3


def test_chat_ignores_made_up_game_and_bad_numbers(env, monkeypatch):
    fake_ai(monkeypatch, reply="ok", action="room", game_id="c_punya_orang", players=9999, event_type="konser")
    p = ask(env, "bikin game").json()["proposal"]
    assert get_game(p["game_id"]) and p["players"] == 60 and p["event_type"] == "komunitas"


def test_chat_when_no_game_fits_the_form(env):
    assert ask(env, "bikin game dong", players=2).json()["proposal"]["kind"] == "room"


def test_chat_works_without_ai(env, monkeypatch):
    fake_ai(monkeypatch)                          # AI dipanggil tapi gagal
    r = ask(env, "gathering kantor 12 orang 30 menit topik keamanan data").json()
    assert not r["by_ai"] and r["proposal"]["duration_min"] == 30 and r["proposal"]["topic"] == "keamanan data"
    p = ask(env, "anak magang 9 orang, setengah jam. temanya budaya kerja").json()["proposal"]
    assert (p["duration_min"], p["topic"]) == (30, "budaya kerja")
    other = ask(env, "kantor 12 orang", r["reply"], "yang lain dong").json()
    assert other["proposal"]["game_id"] != r["proposal"]["game_id"]
    assert ask(env, "halo").json()["proposal"] is None
    assert ask(env, "gua punya ide game baru, balapan jawab").json()["proposal"]["kind"] == "custom"


def test_chat_offers_menu_games(env, monkeypatch):
    calls = fake_ai(monkeypatch, reply="Coba Malam Serigala", action="room", game_id="werewolf")
    p = ask(env, "game buat 12 orang").json()["proposal"]
    assert p["game_id"] == "werewolf" and p["name"] == "Malam Serigala"
    assert all(g["name"] in calls[0] for g in MENU_GAMES)
    fake_ai(monkeypatch)                          # tanpa AI, nama umum yang diketik host tetap nyambung
    for said, gid in (("main werewolf dong", "werewolf"), ("mau truth or dare", "truth_or_dare"),
                      ("bikin undercover", "undercover"), ("gas kata terlarang", "tabu_kilat"), ("main tts yuk", "teka_teki_silang")):
        r = ask(env, said).json()
        assert r["proposal"]["game_id"] == gid
    assert "undercover" not in ask(env, "bikin undercover").json()["reply"].lower()


def test_chat_limits(env, monkeypatch):
    calls = fake_ai(monkeypatch, reply="hai", action="chat")
    monkeypatch.setattr(settings, "CHAT_DAILY_TOTAL", 5)
    with ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(lambda _: ask(env, "halo").status_code, range(20)))
    assert codes.count(200) == 15 and codes.count(429) == 5
    assert len(calls) == 5                         # sisanya dijawab tanpa AI
    assert ask(env, "halo", uid="baru").status_code == 403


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
