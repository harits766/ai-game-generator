"""AI Game Generator: studio Streamlit (host / pembuat acara).

Game-nya dimainkan di web arena (folder web/, Netlify + Firebase), bukan di Streamlit.
Link room lama (?room=...) diarahkan ke web arena.
"""
import streamlit as st

st.set_page_config(page_title="AI Game Generator", page_icon="🎲", layout="wide", initial_sidebar_state="auto")

from core.rooms import web_url  # noqa: E402
from ui.common import admin_login, inject_css, is_admin, sidebar_status, sidebar_user  # noqa: E402

inject_css()

if st.query_params.get("room"):
    st.info("Game sekarang dimainkan di web arena.")
    st.link_button("Buka web arena", f"{web_url()}/?r={st.query_params.get('room')}", type="primary")
    st.stop()

from ui import studio  # noqa: E402

# Sisi USER: cuma alur bikin game. Sisi ADMIN (login password di sidebar): monitoring, tren, ground truth, model.
user_pages = [
    st.Page(studio.page_home, title="Buat Game", icon="🎲", default=True),
    st.Page(studio.page_custom, title="Game Custom", icon="🧪", url_path="custom"),
]
admin_login()
if is_admin():
    sidebar_status()
    pages = {
        "Buat game": user_pages,
        "Admin": [
            st.Page(studio.page_monitor, title="Monitoring", icon="📊", url_path="monitoring"),
            st.Page(studio.page_trends, title="Tren & Library", icon="📈", url_path="tren"),
            st.Page(studio.page_ground_truth, title="Ground Truth", icon="✅", url_path="ground-truth"),
            st.Page(studio.page_model, title="Data & Model", icon="🧠", url_path="model"),
        ],
    }
else:
    sidebar_user()
    pages = user_pages
st.navigation(pages).run()
