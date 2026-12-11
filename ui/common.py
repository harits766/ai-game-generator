"""Komponen UI bersama Streamlit (studio host): CSS ala game show, QR, status mesin."""
from __future__ import annotations

import io

import segno
import streamlit as st

from core.generator import cache_stats
from core.llm import status_label
from core.rooms import is_mock, web_url

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Baloo+2:wght@600;800&display=swap');
:root { --ink:#1B1035; --muted:#6B6385; --line:#E4DDF7; --brand:#46178F; --pink:#E21B3C; --blue:#1368CE;
        --gold:#D89E00; --green:#26890C; }
.block-container { padding-top: 1.4rem; max-width: 1150px; }
h1, h2, h3, .hero h1 { font-family: 'Baloo 2', system-ui, sans-serif; }
.hero { padding: 20px 22px; border-radius: 20px; color: #fff; margin-bottom: 14px; position: relative; overflow: hidden;
        background: radial-gradient(circle at 85% 20%, rgba(255,255,255,.18) 0 60px, transparent 61px),
                    linear-gradient(120deg, #46178F 0%, #864CBF 55%, #E21B3C 120%); box-shadow: 0 8px 24px rgba(70,23,143,.25); }
.hero h1 { color:#fff; margin:0; font-size: 1.9rem; letter-spacing:.5px; }
.hero p { margin: 4px 0 0; opacity:.95; }
.card { background:#fff; border:1px solid var(--line); border-radius:16px; padding:14px 16px; margin-bottom:10px;
        box-shadow: 0 2px 0 var(--line); }
.card h4 { margin:0 0 4px; }
.pill { display:inline-block; padding:2px 10px; border-radius:999px; background:#EFEAFE; color:var(--brand);
        font-size:.78rem; font-weight:700; margin-right:4px; }
.muted { color: var(--muted); font-size:.9rem; }
.code { font-family:'Baloo 2', ui-monospace, monospace; font-size:2.6rem; font-weight:800; letter-spacing:.3rem;
        color:var(--brand); line-height:1; }
.gamechips { display:flex; gap:8px; flex-wrap:wrap; margin:6px 0 10px; }
.gamechips span { padding:6px 12px; border-radius:12px; color:#fff; font-weight:700; font-size:.9rem; }
.gamechips span:nth-child(1){background:var(--pink)} .gamechips span:nth-child(2){background:var(--blue)}
.gamechips span:nth-child(3){background:var(--gold)} .gamechips span:nth-child(4){background:var(--green)}
.gamechips span:nth-child(5){background:#864CBF} .gamechips span:nth-child(6){background:#333}
.step { font-weight:800; color:var(--brand); font-size:1.05rem; margin:8px 0 2px; }
div[data-testid="stLinkButton"] a[kind="primary"], .stButton button[kind="primary"] {
        background: var(--brand); border-color: var(--brand); font-weight:800; border-radius:12px; }
@media (max-width: 640px) { .block-container { padding-left:14px; padding-right:14px; } .code { font-size:2rem; } }
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def qr_png(url: str, scale: int = 6) -> bytes:
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="png", scale=scale, border=2)
    return buf.getvalue()


def sidebar_status():
    with st.sidebar:
        st.markdown("### ⚙️ Mesin")
        st.caption(f"LLM: **{status_label()}**")
        st.toggle("Pakai AI (matikan = mode offline)", value=True, key="use_llm")
        st.caption(f"Web arena: {web_url()}")
        if is_mock():
            st.warning("Firebase belum di-set: room jalan mode **mock** (host & peserta di 1 browser). "
                       "Isi `FIREBASE_DB_URL` + `WEB_URL` di secrets buat main beneran di HP.")
        cs = cache_stats()
        st.caption(f"Cache konten: {cs['size']}/{cs['maxsize']} · hit {cs['hit']} · miss {cs['miss']} · "
                   f"TTL {cs['ttl_sec'] // 60} menit")
