"""Halaman studio Streamlit (untuk host/pembuat acara).

Game-nya sendiri dimainkan di web arena (folder web/, model Sigmagenk Arena: laptop host + HP peserta,
Firebase Realtime Database). Streamlit cuma: pilih/buat game, bikin konten, buka room, dan nampilin
data, model, dan ground truth.
"""
from __future__ import annotations

import json
from html import escape as _e

import pandas as pd
import plotly.express as px
import streamlit as st

from core import library
from core.agent import AgentContext, chat, create_room_service, design_game, sample_doc_for
from core.appeal import APPEAL_REPORT
from core.catalog import BASE_GAMES, GAME_BY_ID, GAMES
from core.config import (DURATIONS, EVENT_TYPES, GROUND_TRUTH_MD, KEY_RULES, LOCATIONS, MODEL_REPORT, MODES, ROOT)
from core.documents import DocumentError, from_text, parse_bytes
from core.ground_truth import load_history, update_ground_truth
from core.rules import TEMPLATE, validate

from .common import is_admin, qr_png

PALETTE = ["#46178F", "#E21B3C", "#1368CE", "#D89E00", "#26890C", "#864CBF", "#0891B2", "#333333"]
DE = ROOT / "data_engineering"


def _ctx() -> AgentContext:
    return AgentContext(doc=st.session_state.get("doc"), use_llm=st.session_state.get("use_llm", True),
                        ai_log=st.session_state.setdefault("ai_log", []))


def hero(title: str, sub: str):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{sub}</p></div>', unsafe_allow_html=True)


def game_chips():
    names = [_e(f"{g['emoji']} {g['name']}") for g in GAMES] + ["🧪 Slot custom"]
    st.markdown('<div class="gamechips">' + "".join(f"<span>{n}</span>" for n in names) + "</div>",
                unsafe_allow_html=True)


def room_card(info: dict, key: str):
    if "error" in info:
        st.error(info["error"])
        return
    with st.container(border=True):
        c1, c2 = st.columns([1, 2])
        with c1:
            st.image(qr_png(info["player_url"]), caption="Scan buat join (peserta)", width=180)
        with c2:
            st.markdown(f'<div class="muted">KODE ROOM</div><div class="code">{info["room_code"]}</div>',
                        unsafe_allow_html=True)
            st.markdown(f"**{info['game']}** · {info['rounds']} item konten"
                        + (f" · konten dari {info.get('provider')}" if is_admin() else ""))
            st.link_button("💻 Buka layar HOST (laptop)", info["host_url"], type="primary", use_container_width=True)
            st.code(info["player_url"], language=None)
            st.caption("Bagikan link di atas ke peserta, atau suruh scan QR. Game jalan realtime di web arena.")
            if str(info.get("backend", "")).startswith("mock"):
                st.info("Mode mock: buka link host & peserta di browser yang sama (tab beda). "
                        "Set FIREBASE_DB_URL biar bisa main dari banyak HP.")
        if info.get("preview"):
            with st.expander("👀 Intip konten yang dibuat (jangan dibuka di depan peserta)"):
                st.json(info["preview"], expanded=True)


# ---------------------------------------------------------------------------
# 1. Buat Game: satu alur (materi sendiri ATAU ide dari sistem) + chat Game Master
# ---------------------------------------------------------------------------
def _material_input():
    st.markdown('<div class="step">1 · Kontennya mau dari mana?</div>', unsafe_allow_html=True)
    src = st.segmented_control("Sumber konten", ["📄 Materi sendiri", "💡 Ide dari sistem"],
                               default="💡 Ide dari sistem", key="src", label_visibility="collapsed")
    if src == "📄 Materi sendiri":
        c1, c2 = st.columns([3, 2])
        with c1:
            up = st.file_uploader("Upload materi (PDF teks, DOCX, TXT, MD · maks 5 MB)",
                                  type=["pdf", "docx", "txt", "md"], key="doc_upload")
            if up is not None and st.session_state.get("doc_name") != up.name:
                try:
                    st.session_state["doc"] = parse_bytes(up.name, up.getvalue())
                    st.session_state["doc_name"] = up.name
                except DocumentError as e:
                    st.error(str(e))
        with c2:
            txt = st.text_area("...atau tempel teks materi", height=110, key="doc_text")
            b1, b2 = st.columns(2)
            if b1.button("Pakai teks", use_container_width=True) and txt.strip():
                st.session_state["doc"] = from_text(txt, name="teks-tempel", doc_type="txt")
                st.session_state["doc_name"] = "teks-tempel"
            if b2.button("Contoh materi", use_container_width=True):
                st.session_state["doc"] = sample_doc_for("literasi digital hoaks")
                st.session_state["doc_name"] = "contoh"
        doc = st.session_state.get("doc")
        if doc:
            c = st.columns([4, 1])
            c[0].success(f"📄 **{doc.name}** · {doc.doc_type.upper()} · {len(doc.text):,} karakter"
                         + (" (dipotong)" if doc.truncated else ""))
            if c[1].button("Hapus", use_container_width=True):
                for k in ("doc", "doc_name"):
                    st.session_state.pop(k, None)
                st.rerun()
        else:
            st.caption("Belum ada materi. Upload atau tempel dulu, nanti soalnya dibikin dari situ.")
    else:
        if st.session_state.get("doc"):
            st.session_state.pop("doc", None)
            st.session_state.pop("doc_name", None)
        st.caption("Tulis aja topik/ide acaranya di chat. AI yang nyari game dan bikin kontennya.")


def page_home():
    hero("🎲 AI Game Generator",
         "Cerita acaranya, kasih materi kalau ada. AI milih game yang lagi naik daun, bikin kontennya, "
         "terus kasih link HOST (laptop) + PESERTA (HP).")
    game_chips()
    _material_input()
    st.markdown('<div class="step">2 · Ceritain acaranya ke Game Master</div>', unsafe_allow_html=True)
    st.session_state.setdefault("chat", [])
    examples = ["Gathering kantor 25 orang, 20 menit, offline, bikin yang seru",
                "Kajian 15 orang, 30 menit, topik literasi digital",
                "Game apa yang lagi rame minggu ini?",
                "Bikin ide game baru buat kelas 30 siswa dari materi yang aku upload"]
    if not st.session_state["chat"]:
        cols = st.columns(2)
        for i, ex in enumerate(examples):
            if cols[i % 2].button(ex, key=f"ex{i}", use_container_width=True):
                st.session_state["pending"] = ex
                st.rerun()
    for i, m in enumerate(st.session_state["chat"]):
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("trace"):
                _trace(m["trace"], m.get("engine", ""), f"h{i}")
    prompt = st.chat_input("Contoh: arisan keluarga 12 orang, 20 menit, topik sejarah kemerdekaan")
    prompt = prompt or st.session_state.pop("pending", None)
    if prompt:
        st.session_state["chat"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Mikir + manggil tools..."):
                hist = [{"role": m["role"], "content": m["content"]} for m in st.session_state["chat"]]
                answer, trace, engine = chat(_ctx(), hist)
            st.markdown(answer)
            _trace(trace, engine, "new")
        st.session_state["chat"].append({"role": "assistant", "content": answer, "trace": trace, "engine": engine})
    if st.session_state["chat"] and st.button("Mulai chat baru"):
        st.session_state["chat"] = []
        st.rerun()
    with st.expander("⚡ Ga mau chat? Pakai form cepat"):
        _quick_form()


def _trace(trace: list[dict], engine: str, key: str):
    rooms = [t["result"] for t in trace if t["tool"] == "create_room" and "room_code" in t["result"]]
    for i, r in enumerate(rooms):
        room_card(r, key=f"{key}_{r['room_code']}_{i}")
    if not is_admin():
        return
    with st.expander(f"🔧 Jejak agent · {engine} · {len(trace)} tool call"):
        for t in trace:
            st.markdown(f"**{t['tool']}**({json.dumps(t['args'], ensure_ascii=False)[:200]})")
            st.json(t["result"], expanded=False)


def _quick_form():
    with st.form("params"):
        c1, c2, c3 = st.columns(3)
        players = c1.number_input("Jumlah pemain", 2, KEY_RULES["max_players"], 12)
        duration = c2.selectbox("Durasi main (menit)", DURATIONS, index=3)
        event = c3.selectbox("Jenis acara", EVENT_TYPES)
        c4, c5, c6 = st.columns(3)
        mode = c4.selectbox("Mode", MODES)
        loc = c5.selectbox("Lokasi", ["(tidak diisi)"] + LOCATIONS)
        topic = c6.text_input("Topik", placeholder="mis. onboarding karyawan")
        go = st.form_submit_button("Cari game yang cocok", type="primary", use_container_width=True)
    if go:
        st.session_state["manual_params"] = {"players": players, "duration_min": duration, "event_type": event,
                                             "mode": mode, "location": "" if loc.startswith("(") else loc,
                                             "topic": topic}
    params = st.session_state.get("manual_params")
    if not params:
        return
    recs = library.recommend({**params, "has_material": bool(st.session_state.get("doc"))}, k=5)
    if not recs:
        st.warning("Ga ada game yang cocok. Ubah jumlah pemain.")
        return
    for r in recs:
        pills = (f' <span class="pill">skor {r["score"]:.2f}</span><span class="pill">tren {r["trend_score"]}</span>'
                 if is_admin() else "")
        st.markdown(f'<div class="card"><h4>{_e(r["name"])}{pills}</h4>'
                    f'<span class="muted">{_e("; ".join(r["reasons"]))}</span></div>', unsafe_allow_html=True)
    choice = st.radio("Pilih game", [r["game_id"] for r in recs], horizontal=True,
                      format_func=lambda g: next(r["name"] for r in recs if r["game_id"] == g))
    if st.button("🚀 Buat room", type="primary", use_container_width=True):
        with st.spinner("Bikin konten game..."):
            st.session_state["manual_room"] = create_room_service(_ctx(), choice, params)
    if st.session_state.get("manual_room"):
        room_card(st.session_state["manual_room"], "manual")


# ---------------------------------------------------------------------------
# 2. Game custom (slot ke-6)
# ---------------------------------------------------------------------------
def page_custom():
    hero("🧪 Game Custom (slot ke-6)",
         "Rancang game sendiri (atau minta AI) di atas salah satu dari 5 mesin game. Wajib lolos aturan kunci, "
         "lalu masuk slot custom dan langsung bisa dimainkan.")
    with st.expander("📏 Aturan kunci", expanded=False):
        st.markdown(
            f"- {KEY_RULES['min_rules']}-{KEY_RULES['max_rules']} aturan main, maks {KEY_RULES['max_rule_chars']} "
            f"karakter/aturan\n- Wajib ada peran **host** dan **peserta**\n"
            f"- Game dasar: salah satu dari {', '.join(g['name'] for g in GAMES)}\n"
            f"- Pemain {KEY_RULES['min_players']}-{KEY_RULES['max_players']}, ronde {KEY_RULES['min_rounds']}-"
            f"{KEY_RULES['max_rounds']}, {KEY_RULES['min_seconds_per_round']}-{KEY_RULES['max_seconds_per_round']} "
            f"dtk/ronde, total maks {KEY_RULES['max_session_minutes']} menit")
    idea = st.text_input("Ide game (opsional, biar AI bikinin draft)",
                         placeholder="mis. cari penyusup istilah K3 buat onboarding karyawan")
    if st.button("✨ Draft pakai AI") and idea:
        with st.spinner("Chain desainer kerja..."):
            spec, prov = design_game(idea, st.session_state.get("use_llm", True))
        st.session_state["draft"] = spec
        st.toast(f"Draft dari {prov}")
    d = {**TEMPLATE, **st.session_state.get("draft", {})}
    ids = list(BASE_GAMES)
    with st.form("custom"):
        c1, c2 = st.columns([2, 1])
        name = c1.text_input("Nama game", d.get("name", ""))
        base = c2.selectbox("Game dasar", ids, index=ids.index(d.get("base_game")) if d.get("base_game") in ids else 0,
                            format_func=lambda g: GAME_BY_ID[g]["name"])
        desc = st.text_input("Deskripsi", d.get("desc", ""))
        roles = d.get("roles") or {}
        c3, c4 = st.columns(2)
        host = c3.text_area("Peran HOST", roles.get("host", ""), height=80)
        peserta = c4.text_area("Peran PESERTA", roles.get("peserta", ""), height=80)
        rules = st.text_area("Aturan main (1 baris = 1 aturan)", "\n".join(d.get("rules", [])), height=140)
        c5, c6, c7 = st.columns(3)
        maxp = c5.number_input("Maks pemain", 1, 100, int(d.get("max_players", 20)))
        rounds = c6.number_input("Jumlah ronde", 1, 50, int(d.get("rounds", 8)))
        sec = c7.number_input("Detik per ronde", 5, 300, int(d.get("seconds_per_round", 20)))
        submitted = st.form_submit_button("Validasi & daftarkan ke slot custom", type="primary", use_container_width=True)
    if submitted:
        spec = {"name": name, "base_game": base, "desc": desc, "roles": {"host": host, "peserta": peserta},
                "rules": rules.splitlines(), "max_players": maxp, "rounds": rounds, "seconds_per_round": sec}
        ok, errs, clean = validate(spec)
        if not ok:
            st.error("Belum lolos aturan kunci:\n\n" + "\n".join(f"- {e}" for e in errs))
        else:
            gid, status = library.add_custom_game(clean)
            st.session_state["custom_gid"] = gid
            st.success(f"Lolos! **{clean['name']}** " + ("masuk slot custom." if status == "multiverse"
                                                         else "masuk antrian (slot lagi terisi), tapi tetap bisa dimainkan."))
    gid = st.session_state.get("custom_gid")
    if gid:
        if st.button("🚀 Buat room untuk game ini", use_container_width=True):
            with st.spinner("Bikin konten..."):
                st.session_state["custom_room"] = create_room_service(
                    _ctx(), gid, {"players": 10, "duration_min": 20, "topic": idea})
        if st.session_state.get("custom_room"):
            room_card(st.session_state["custom_room"], "custom")


# ---------------------------------------------------------------------------
# ADMIN · Monitoring
# ---------------------------------------------------------------------------
def page_monitor():
    from core.generator import cache_stats
    from core.llm import status_label
    from core.rooms import db_url, is_mock, web_url
    from core.storage import status as storage_status

    hero("📊 Monitoring (admin)", "Kesehatan sistem + pemakaian: LLM, Firebase, cache, log request, dan event library.")
    rt = library.load_runtime_requests()
    ts = pd.to_datetime(rt["timestamp"], errors="coerce") if len(rt) else pd.Series(dtype="datetime64[ns]")
    now = pd.Timestamp.now()
    c = st.columns(4)
    c[0].metric("Total room dibuat", len(rt))
    c[1].metric("Room 7 hari terakhir", int((ts >= now - pd.Timedelta(days=7)).sum()) if len(rt) else 0)
    c[2].metric("Room hari ini", int((ts.dt.date == now.date()).sum()) if len(rt) else 0)
    cs = cache_stats()
    hit = cs["hit"] / max(1, cs["hit"] + cs["miss"])
    c[3].metric("Cache hit rate", f"{hit:.0%}", f"{cs['size']}/{cs['maxsize']} entri", delta_color="off")

    st.subheader("Status layanan")
    stg = storage_status()
    svc = pd.DataFrame([
        {"Layanan": "LLM", "Status": status_label(), "Catatan": "rantai fallback, offline kalau semua gagal"},
        {"Layanan": "Firebase RTDB", "Status": "MOCK (belum di-set)" if is_mock() else "terhubung",
         "Catatan": db_url() or "-"},
        {"Layanan": "Web arena", "Status": "aktif", "Catatan": web_url()},
        {"Layanan": "Log request", "Status": stg.get("backend"),
         "Catatan": f"sync terakhir {stg.get('last_sync') or '-'}"
                    + (f" · error: {stg['last_error']}" if stg.get("last_error") else "")},
    ])
    st.dataframe(svc, hide_index=True, use_container_width=True)

    st.subheader("Request in-app")
    if not len(rt):
        st.info("Belum ada room yang dibuat.")
    else:
        names = {g.get("id"): g.get("name") for g in library.all_games()}
        rt = rt.assign(game=rt["game_id"].map(lambda g: names.get(g, g)), _ts=ts)
        a, b = st.columns(2)
        per_game = rt["game"].value_counts().rename_axis("game").reset_index(name="room")
        a.plotly_chart(px.bar(per_game, x="room", y="game", orientation="h", color="game",
                              color_discrete_sequence=PALETTE, title="Room per game")
                       .update_layout(showlegend=False, height=300, margin=dict(l=0, r=0, t=40, b=0)),
                       use_container_width=True)
        daily = rt.dropna(subset=["_ts"]).groupby(rt["_ts"].dt.date).size().rename_axis("tanggal").reset_index(name="room")
        b.plotly_chart(px.line(daily, x="tanggal", y="room", markers=True, title="Room per hari",
                               color_discrete_sequence=PALETTE)
                       .update_layout(height=300, margin=dict(l=0, r=0, t=40, b=0)), use_container_width=True)
        cols = [k for k in ["timestamp", "game", "players", "duration_min", "event_type", "mode", "location"]
                if k in rt.columns]
        st.dataframe(rt.sort_values("timestamp", ascending=False)[cols].head(50), hide_index=True,
                     use_container_width=True)
        st.download_button("⬇️ Unduh log request (CSV)", rt.drop(columns=["_ts"]).to_csv(index=False),
                           "runtime_requests.csv", "text/csv")

    st.subheader("Event library")
    ev = library.load_state().get("events", [])
    if ev:
        st.dataframe(pd.DataFrame(ev[::-1]), hide_index=True, use_container_width=True)
    else:
        st.caption("Belum ada event (refresh library, game custom masuk/keluar slot).")


# ---------------------------------------------------------------------------
# 3. Tren & Library
# ---------------------------------------------------------------------------
def page_trends():
    hero("📈 Tren & Library", "Urutan 5 game library = model tren (Wikipedia + Google Trends ID) + model daya "
                              "tarik (BoardGameGeek) + request in-app.")
    state = library.load_state()
    if not state.get("top"):
        state = library.refresh_library()
    if st.button("🔄 Refresh library sekarang"):
        state = library.refresh_library()
        st.toast("Library diperbarui")
    sc = library.compute_scores()
    w = float(sc["w_req"].iloc[0]) if len(sc) else 0.0
    c = st.columns(4)
    c[0].metric("Game aktif", f"{len(state['top'])} + {1 if state.get('multiverse') else 0} custom")
    c[1].metric("Minggu data tren", str(sc["week_start"].dropna().max()))
    c[2].metric("Request in-app (28 hari)", int(sc["req_28d"].sum()))
    c[3].metric("Bobot request in-app", f"{w:.0%}")
    lib = sc[sc["game_id"].isin(state["top"]) | sc["custom"]].copy()
    lib["Tren (model RQ1)"] = (1 - w) * 0.65 * lib["trend_score"].fillna(0) * 100
    lib["Daya tarik (model RQ2)"] = (1 - w) * lib.apply(lambda r: 1.0 if r["custom"] else 0.35, axis=1) \
        * lib["appeal_score"].fillna(0) * 100
    lib["Request in-app"] = w * lib["req_part"] * 100
    long = lib.melt(id_vars="name", value_vars=["Tren (model RQ1)", "Daya tarik (model RQ2)", "Request in-app"],
                    var_name="komponen", value_name="poin")
    order = lib.sort_values("score")["name"].tolist()
    fig = px.bar(long, x="poin", y="name", color="komponen", orientation="h", height=330,
                 category_orders={"name": order[::-1]}, color_discrete_sequence=PALETTE[:3],
                 labels={"poin": "Skor (0-100)", "name": ""})
    fig.update_layout(margin=dict(l=0, r=10, t=10, b=0), plot_bgcolor="rgba(0,0,0,0)", legend_title=None,
                      legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, use_container_width=True)
    show = lib[["name", "pred", "wiki_views", "wiki_momentum", "gtrends", "appeal_pred", "req_28d"]].rename(
        columns={"name": "Game", "pred": "Skor", "wiki_views": "Wikipedia views/minggu",
                 "wiki_momentum": "Momentum (prediksi)", "gtrends": "Google Trends ID", "appeal_pred": "Prediksi rating BGG",
                 "req_28d": "Request 28 hari"})
    st.dataframe(show, hide_index=True, use_container_width=True)
    mv = state.get("multiverse")
    st.markdown("#### 🧪 Slot custom")
    if mv:
        st.markdown(f'<div class="card"><h4>{_e(mv["name"])}</h4><span class="muted">{mv.get("requests", 0)} request · '
                    f'skor {mv.get("pred", 0)} · umur {mv.get("age_days", 0)} hari</span></div>', unsafe_allow_html=True)
    else:
        st.caption("Kosong. Bikin di halaman Game Custom, atau minta 'ide game baru' ke Game Master.")

    st.markdown("#### Sinyal tren real per game (data Data Engineer)")
    from core.trend_model import load_panel
    panel = load_panel()
    names = {g["id"]: g["name"] for g in GAMES}
    ctx_names = {g: g.replace("ctx_", "").replace("_", " ").title() + " (pembanding)"
                 for g in panel["game_id"].unique() if g.startswith("ctx_")}
    pick = st.multiselect("Game", list(names) + list(ctx_names), default=list(names),
                          format_func=lambda g: names.get(g) or ctx_names.get(g, g))
    metric = st.radio("Sinyal", ["wiki_views", "gtrends"], horizontal=True,
                      format_func={"wiki_views": "Wikipedia views/minggu",
                                   "gtrends": "Google Trends ID (100 = rata-rata kahoot)"}.get)
    s = panel[panel["game_id"].isin(pick)].assign(game=lambda d: d["game_id"].map(names | ctx_names))
    fig2 = px.line(s, x="week_start", y=metric, color="game", color_discrete_sequence=PALETTE, height=330,
                   log_y=metric == "wiki_views", labels={"week_start": "minggu"})
    fig2.update_layout(margin=dict(l=0, r=10, t=10, b=0), legend_title=None, plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig2, use_container_width=True)
    st.caption("Sumber: Wikimedia Pageviews API + Google Trends (pytrends, geo=ID), ditarik ulang tiap Senin "
               "oleh GitHub Actions (hasilnya masuk lewat Pull Request).")


# ---------------------------------------------------------------------------
# 4. Ground truth
# ---------------------------------------------------------------------------
def page_ground_truth():
    hero("✅ Ground Truth", "Satu dokumen acuan isi & urutan library. Tiap update dicek: Top-3 masih sama? "
                            "Backtest ranking di periode test. Integritas data & aturan.")
    if st.button("🔁 Update Ground Truth", type="primary"):
        with st.spinner("Refresh library, backtest, cek integritas..."):
            snap = update_ground_truth()
        c, bt = snap["compare"], snap["backtest"]
        (st.success if snap["integrity_ok"] else st.error)(
            f"Verdict: **{c['verdict']}** · overlap Top-3 {c['overlap']}/3 · backtest P@3 {bt.get('precision_at_3', 0):.2f}")
    hist = load_history()
    if len(hist) > 1:
        h = pd.DataFrame([{"waktu": x["at"], "overlap Top-3": x["compare"]["overlap"],
                           "backtest P@3 x3": (x.get("backtest") or {}).get("precision_at_3", 0) * 3} for x in hist])
        fig = px.line(h, x="waktu", y=["overlap Top-3", "backtest P@3 x3"], markers=True, height=260,
                      color_discrete_sequence=PALETTE, labels={"value": "dari 3", "variable": ""})
        fig.update_layout(margin=dict(l=0, r=10, t=10, b=0), plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)
    if GROUND_TRUTH_MD.exists():
        md = GROUND_TRUTH_MD.read_text()
        st.download_button("⬇️ Unduh GROUND_TRUTH.md", md.encode(), "GROUND_TRUTH.md")
        st.markdown(md)


# ---------------------------------------------------------------------------
# 5. Data & Model
# ---------------------------------------------------------------------------
def _target_badge(ok: bool) -> str:
    return "✅ tercapai" if ok else "❌ belum"


def page_model():
    hero("🧠 Data & Model", "Data Engineer -> ML Engineer -> GenAI -> App. Semua data asli, semua angka dari file "
                            "hasil pipeline & training di repo.")
    t0, t1, t2, t3 = st.tabs(["🛠️ Data Engineering", "📈 RQ1 Model tren", "🎲 RQ2 Model daya tarik", "🔌 Alur sistem"])
    with t0:
        _page_de()
    with t1:
        rep = json.loads(MODEL_REPORT.read_text()) if MODEL_REPORT.exists() else {}
        if rep:
            st.markdown(f"**Tugas:** {rep['task']}  \n**Data:** {rep['data_weeks'][0]} s/d {rep['data_weeks'][1]} · "
                        f"{rep['n_series']} seri (5 game library + 5 pembanding) · split: {rep['split_rule']}")
            for sig, r in rep["signals"].items():
                st.markdown(f"##### {r['label']} → dipakai: **{r['best_model']}**")
                tg = r["targets"]
                row = next(x for x in r["results"] if x["model"] == r["best_model"])
                c = st.columns(3)
                c[0].metric("MAE test vs naif", f"{r['test_mae_gain_vs_naive']:+.1%}",
                            help=f"target >= {tg['mae_gain_min']:.0%} · {_target_badge(tg['mae_target_met'])}")
                c[1].metric("Akurasi arah test", f"{row['test_direction_acc']:.1%}",
                            help=f"target > {tg['direction_acc_min']:.0%} · {_target_badge(tg['direction_target_met'])}")
                c[2].metric("ROC-AUC arah test", f"{row['test_roc_auc']:.2f}",
                            help=f"target > {tg['roc_auc_min']:.2f} · {_target_badge(tg['roc_auc_target_met'])}")
                st.caption(f"Target: MAE {_target_badge(tg['mae_target_met'])} · arah "
                           f"{_target_badge(tg['direction_target_met'])} · ROC-AUC {_target_badge(tg['roc_auc_target_met'])}. "
                           f"Aturan pilih: {r['selection_metric']}.")
                st.dataframe(pd.DataFrame(r["results"]), hide_index=True, use_container_width=True)
                if r.get("feature_importance"):
                    _importance(r["feature_importance"], f"fi_{sig}")
    with t2:
        ap = json.loads(APPEAL_REPORT.read_text()) if APPEAL_REPORT.exists() else {}
        if ap:
            tg = ap["targets"]
            st.markdown(f"**Tugas:** {ap['task']}. Data asli: {ap['n_games']:,} game party BoardGameGeek, "
                        f"{ap['n_features']} fitur. **Model terpilih:** {ap['best_model']} ({ap['selection_metric']}).")
            c = st.columns(2)
            c[0].metric("MAE test vs baseline rata-rata", f"{ap['test_mae_gain_vs_mean']:+.1%}",
                        help=f"target >= {tg['mae_gain_min']:.0%} · {_target_badge(tg['mae_target_met'])}")
            c[1].metric("R² test", f"{ap['test_r2']:.3f}", help=f"target > {tg['r2_min']} · {_target_badge(tg['r2_target_met'])}")
            st.dataframe(pd.DataFrame(ap["results"]), hide_index=True, use_container_width=True)
            st.caption("Pembanding: target `bayes_average` (rating yang ditarik ke rata-rata kalau rating sedikit).")
            st.dataframe(pd.DataFrame(ap["results_bayes_average"]), hide_index=True, use_container_width=True)
            st.markdown("**Prediksi rating 5 game library** (dipakai buat skor daya tarik & cold start game custom)")
            st.dataframe(pd.DataFrame([{"game": GAME_BY_ID[k]["name"], "prediksi rating": v}
                                       for k, v in ap["library_predictions"].items()]), hide_index=True)
            _importance(ap["feature_importance"], "fi_appeal")
    with t3:
        st.markdown("""
| Peran | Isi di repo ini |
|---|---|
| **Data Engineer** | `data_engineering/`: tarik Wikipedia Pageviews + Google Trends ID + BGG, ETL, fitur (`trend_panel`, `bgg_appeal`, `game_profiles`, `feature_spec.json`), 29 cek validasi, EDA, refresh tiap Senin lewat PR |
| **ML Engineer** | `scripts/train_model.py` (RQ1: 2 baseline + 5 model), `scripts/train_appeal_model.py` (RQ2: baseline + 4 model), `scripts/score_library.py` -> `data/ml/game_scores.csv`, `notebooks/capstone_analysis.ipynb` |
| **GenAI Engineer** | `core/agent.py` + `core/lc_agent.py` (LangChain agent, 7 tools, guardrail), `core/generator.py` (chain konten 5 jenis), chain desainer game custom, `core/llm.py` (Gemini -> OpenAI -> offline, rate limit) |
| **App Developer** | Streamlit studio (`app.py`, `ui/`) + web arena realtime (`web/`, Firebase RTDB + Hosting) |
| **PM & QA** | `tests/` (pytest), ground truth mingguan (`docs/GROUND_TRUTH.md`), aturan kunci (`core/config.py`, `core/rules.py`) |

**Alur sistem**
1. Host pilih sumber konten: materi sendiri (PDF/DOCX/TXT/MD) atau ide dari sistem, lalu cerita acaranya.
2. Skor library = model tren + model daya tarik + request in-app -> 5 game urut + 1 slot custom.
3. Agent LangChain (Gemini -> OpenAI -> offline) milih game lewat tools; chain konten bikin soal dari potongan
   dokumen (retrieval TF-IDF), output dipaksa ke skema Pydantic, di-cache TTL 30 menit.
4. Room ditulis ke Firebase Realtime Database -> link HOST (laptop) + PESERTA (HP) + QR.
5. Game jalan di web arena: listener per path, timer pakai jam server, host yang ngatur (host-authoritative).
6. Tiap room = 1 request in-app (disimpan di branch `data`). GitHub Actions tiap Senin: tarik data, ETL,
   validasi, latih ulang, ground truth -> Pull Request.
""")
        from core.storage import status as storage_status
        stt = storage_status()
        st.caption(f"Penyimpanan log: {stt['backend']} · sinkron terakhir: {stt['last_sync'] or '-'}"
                   + (f" · error: {stt['last_error']}" if stt.get("last_error") else ""))


def _page_de():
    v = json.loads((DE / "reports" / "validation_report.json").read_text())
    res = pd.DataFrame(v["results"])
    ok, warn = int(res["lolos"].sum()), int((~res["lolos"] & (res["level"] == "peringatan")).sum())
    fail = int((~res["lolos"] & (res["level"] == "wajib")).sum())
    c = st.columns(4)
    c[0].metric("Cek validasi lolos", f"{ok}/{len(res)}")
    c[1].metric("Peringatan", warn)
    c[2].metric("Gagal", fail)
    c[3].metric("Validasi terakhir", v["run_at"][:10])
    st.dataframe(res.rename(columns={"cek": "Cek", "lolos": "Lolos", "level": "Level", "detail": "Detail"}),
                 hide_index=True, use_container_width=True, height=260)
    src = json.loads((DE / "catalog" / "sources.json").read_text())
    st.markdown("**Pemetaan game -> sumber data** (`data_engineering/catalog/sources.json`)")
    st.dataframe(pd.DataFrame([{"game_id": s["game_id"], "peran": s["role"], "Wikipedia": ", ".join(s.get("wiki", [])),
                                "Google Trends": s.get("gtrends", ""), "Analog BGG": ", ".join(s.get("bgg_analogs", []))}
                               for s in src["series"]]), hide_index=True, use_container_width=True)
    bgg = pd.read_csv(DE / "data" / "features" / "bgg_appeal.csv", usecols=["playingtime", "maxplayers", "average"])
    c1, c2 = st.columns(2)
    f1 = px.histogram(bgg, x="average", nbins=40, height=260, color_discrete_sequence=[PALETTE[0]],
                      title="Distribusi rating BGG (target RQ2)")
    f2 = px.histogram(bgg[bgg["playingtime"] <= 120], x="playingtime", nbins=24, height=260,
                      color_discrete_sequence=[PALETTE[1]], title="Durasi main game party BGG (menit)")
    for f in (f1, f2):
        f.update_layout(margin=dict(l=0, r=10, t=40, b=0), plot_bgcolor="rgba(0,0,0,0)")
    c1.plotly_chart(f1, use_container_width=True)
    c2.plotly_chart(f2, use_container_width=True)
    st.caption("Kamus data lengkap: `data_engineering/DATA_DICTIONARY.md`. EDA: `data_engineering/notebooks/eda.ipynb`.")


def _importance(fi: dict, key: str):
    s = pd.Series(fi).head(10).sort_values()
    fig = px.bar(s, orientation="h", labels={"value": "permutation importance (MAE)", "index": ""},
                 color_discrete_sequence=[PALETTE[1]], height=300)
    fig.update_layout(showlegend=False, margin=dict(l=0, r=10, t=10, b=0), plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True, key=key)
