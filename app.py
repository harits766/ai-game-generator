"""AI Game Generator: studio Streamlit untuk USER (host / pembuat acara).

Sisi admin (monitoring, tren, ground truth, model) ada di app terpisah: admin_app.py.

Game-nya dimainkan di web arena (folder web/, Netlify + Firebase), bukan di Streamlit.
Link room lama (?room=...) diarahkan ke web arena.

Sejak studio berlogin jalan di web arena, app ini ditutup buat umum dan cuma nampilin link ke sana.
Buat buka lagi (lokal atau di Streamlit Cloud), isi secret STUDIO_OPEN = "1".
"""
import streamlit as st

st.set_page_config(page_title="AI Game Generator", page_icon="🎲", layout="wide", initial_sidebar_state="auto")

from core.llm import _secret  # noqa: E402
from core.rooms import web_url  # noqa: E402
from ui.common import inject_css, sidebar_user  # noqa: E402

inject_css()

if st.query_params.get("room"):
    st.info("Game sekarang dimainkan di web arena.")
    st.link_button("Buka web arena", f"{web_url()}/?r={st.query_params.get('room')}", type="primary")
    st.stop()

if _secret("STUDIO_OPEN") != "1":
    st.title("Studio pindah ke Sigmagenk Arena")
    st.write("Bikin game buat acara lu sekarang dari studio baru. Login pakai akun Google.")
    st.link_button("Buka studio baru", "https://ai-game-arena-capstone.netlify.app/studio/", type="primary")
    st.stop()

from ui import studio  # noqa: E402

pages = [
    st.Page(studio.page_home, title="Buat Game", icon="🎲", default=True),
    st.Page(studio.page_custom, title="Game Custom", icon="🧪", url_path="custom"),
]
sidebar_user()
st.navigation(pages).run()
