"""Tes rules Firebase (database.rules.json) di emulator resmi. Di-skip kalau emulator ga jalan.

Jalanin:
  npm i -g firebase-tools   # butuh Java
  firebase emulators:start --only database --project demo-arena   # dari folder yang ada firebase.json
  FIREBASE_DATABASE_EMULATOR_HOST=127.0.0.1:9000 pytest tests/test_firebase_rules.py -q
"""
import base64
import json
import os
from pathlib import Path

import pytest
import requests

EMU = os.environ.get("FIREBASE_DATABASE_EMULATOR_HOST")
pytestmark = pytest.mark.skipif(not EMU, reason="emulator Firebase ga jalan (set FIREBASE_DATABASE_EMULATOR_HOST)")
DB = f"http://{EMU}"
NS = {"ns": "demo-arena"}
OWNER = {"Authorization": "Bearer owner"}
RULES = Path(__file__).resolve().parents[1] / "database.rules.json"


def jwt(uid):
    b = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")  # noqa: E731
    return b({"alg": "none", "typ": "JWT"}) + "." + b({
        "iss": "https://securetoken.google.com/demo-arena", "aud": "demo-arena", "iat": 1, "exp": 9999999999,
        "auth_time": 1, "sub": uid, "user_id": uid, "firebase": {"sign_in_provider": "anonymous", "identities": {}}}) + "."


def req(m, path, uid=None, body=None):
    p = dict(NS)
    if uid:
        p["auth"] = jwt(uid)
    return requests.request(m, f"{DB}/{path}.json", params=p, json=body, timeout=10).status_code


def test_rules_lock_room_to_host_and_players():
    requests.put(f"{DB}/.settings/rules.json", params=NS, headers=OWNER, data=RULES.read_text(), timeout=10).raise_for_status()
    requests.put(f"{DB}/.json", params=NS, headers=OWNER, data="null", timeout=10).raise_for_status()
    fails = []

    def chk(name, got, want):
        if (got == 200) != want:
            fails.append(f"{name}: {got}")
    room = {"meta": {"createdAt": 1}, "stage": {"g": "menu", "k": "menu_0"}, "teams": {"A": 0, "B": 0}, "content": {"quiz": [1]}}
    chk("anon tanpa login ga bisa baca meta", req("GET", "rooms/KUIS1/meta"), False)
    chk("bikin room tanpa hosts ditolak", req("PATCH", "", "evil", {"rooms/KUIS1": room}), False)
    chk("bikin room token ga cocok ditolak", req("PATCH", "", "evil", {"rooms/KUIS1": {**room, "hosts": {"evil": "aaaaaaaaaa"}}, "roomsecrets/KUIS1": "bbbbbbbbbb"}), False)
    chk("studio bikin room (hosts+secret atomik)", req("PATCH", "", "studio", {"rooms/KUIS1": {**room, "hosts": {"studio": "TOKEN12345"}}, "roomsecrets/KUIS1": "TOKEN12345"}), True)
    chk("bikin ulang room yg udah ada ditolak", req("PATCH", "", "evil", {"rooms/KUIS1": {**room, "hosts": {"evil": "x" * 10}}, "roomsecrets/KUIS1": "x" * 10}), False)
    chk("pemain baca meta", req("GET", "rooms/KUIS1/meta", "p1"), True)
    chk("pemain baca content", req("GET", "rooms/KUIS1/content", "p1"), True)
    chk("pemain ga bisa baca roomsecrets", req("GET", "roomsecrets/KUIS1", "p1"), False)
    chk("pemain ga bisa baca hosts", req("GET", "rooms/KUIS1/hosts", "p1"), False)
    chk("pemain ga bisa baca hostdata/root room", req("GET", "rooms/KUIS1", "p1"), False)
    chk("pemain ga bisa daftar jadi host pakai token palsu", req("PUT", "rooms/KUIS1/hosts/p1", "p1", "salahsalah"), False)
    chk("laptop host baru klaim pakai token benar", req("PUT", "rooms/KUIS1/hosts/laptop", "laptop", "TOKEN12345"), True)
    chk("host baru baca semua", req("GET", "rooms/KUIS1", "laptop"), True)
    chk("pemain join (pts 0)", req("PUT", "rooms/KUIS1/players/p1", "p1", {"name": "Ana", "av": "x", "pts": 0, "team": "A", "joinedAt": 1, "on": True}), True)
    chk("pemain join dgn pts 999 ditolak", req("PUT", "rooms/KUIS1/players/p2", "p2", {"name": "B", "pts": 999, "team": "A"}), False)
    chk("pemain ubah pts sendiri ditolak", req("PUT", "rooms/KUIS1/players/p1/pts", "p1", 50), False)
    chk("pemain pindah kubu sendiri ditolak", req("PUT", "rooms/KUIS1/players/p1/team", "p1", "B"), False)
    chk("pemain update on", req("PATCH", "rooms/KUIS1/players/p1", "p1", {"on": False}), True)
    chk("pemain nulis data pemain lain ditolak", req("PATCH", "rooms/KUIS1/players/p1", "p2", {"name": "hack"}), False)
    chk("field aneh ditolak", req("PATCH", "rooms/KUIS1/players/p1", "p1", {"admin": True}), False)
    chk("nama kepanjangan ditolak", req("PATCH", "rooms/KUIS1/players/p1", "p1", {"name": "x" * 40}), False)
    chk("host kasih poin", req("PATCH", "rooms/KUIS1", "laptop", {"players/p1/pts": 30, "teams/A": 30}), True)
    chk("pemain kirim jawaban sendiri", req("PUT", "rooms/KUIS1/in/q1/p1", "p1", 2), True)
    chk("pemain kirim tebakan/coretan per anak", req("PUT", "rooms/KUIS1/in/q2/p1/g/n1", "p1", {"t": "kucing", "at": 1}), True)
    chk("pemain hapus coretan sendiri", req("PUT", "rooms/KUIS1/in/q2/p1/g", "p1", None), True)
    chk("pemain nyoret di gambar orang ditolak", req("PUT", "rooms/KUIS1/in/q2/p2/s/s1", "p1", {"p": "1,1"}), False)
    chk("pemain kirim jawaban atas nama orang ditolak", req("PUT", "rooms/KUIS1/in/q1/p9", "p1", 2), False)
    chk("bukan pemain kirim jawaban ditolak", req("PUT", "rooms/KUIS1/in/q1/p3", "p3", 2), False)
    chk("pemain ubah stage ditolak", req("PATCH", "rooms/KUIS1/stage", "p1", {"g": "menu"}), False)
    chk("pemain ubah teams ditolak", req("PUT", "rooms/KUIS1/teams/A", "p1", 999), False)
    chk("pemain ubah meta ditolak", req("PUT", "rooms/KUIS1/meta/say", "p1", {"text": "x"}), False)
    chk("pemain ubah content ditolak", req("PUT", "rooms/KUIS1/content", "p1", {"quiz": []}), False)
    chk("pemain reaksi fx", req("POST", "rooms/KUIS1/fx", "p1", {"e": "x", "n": "Ana", "ts": 1}), True)
    chk("fx sampah ditolak", req("POST", "rooms/KUIS1/fx", "p1", {"e": "x" * 50, "ts": 1}), False)
    chk("host tulis secret", req("PUT", "rooms/KUIS1/secret", "laptop", {"p1": {"w": "kata"}, "p2": {"w": "lain"}}), True)
    chk("pemain baca secret sendiri", req("GET", "rooms/KUIS1/secret/p1", "p1"), True)
    chk("pemain baca secret orang ditolak", req("GET", "rooms/KUIS1/secret/p2", "p1"), False)
    chk("host stage tabu", req("PUT", "rooms/KUIS1/stage", "laptop", {"g": "tabu", "k": "tabu_1", "phase": "turn", "explainer": "p1", "buzzer": "p2", "ci": 0}), True)
    chk("explainer tabu update stage (tx)", req("PUT", "rooms/KUIS1/stage", "p1", {"g": "tabu", "k": "tabu_1", "phase": "turn", "explainer": "p1", "buzzer": "p2", "ci": 1}), True)
    chk("pemain lain ubah stage tabu ditolak", req("PUT", "rooms/KUIS1/stage", "p3", {"g": "tabu", "k": "tabu_1", "ci": 5}), False)
    chk("explainer ganti k ditolak", req("PUT", "rooms/KUIS1/stage", "p1", {"g": "tabu", "k": "lain", "explainer": "p1"}), False)
    chk("pemain kick orang ditolak", req("DELETE", "rooms/KUIS1/players/p1", "p2"), False)
    chk("host kick", req("DELETE", "rooms/KUIS1/players/p1", "laptop"), True)
    chk("nulis di luar rooms ditolak", req("PUT", "spam", "p1", "x"), False)
    chk("room ga ada: pemain ga bisa join", req("PUT", "rooms/NOPE1/players/p1", "p1", {"name": "A", "pts": 0, "team": "A"}), False)
    assert not fails, fails
