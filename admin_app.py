"""AI Game Generator: app ADMIN (terpisah dari app user).

Deploy sebagai app Streamlit kedua dari repo yang sama (main file: admin_app.py).
Isinya monitoring + data/ML: Monitoring, Tren & Library, Ground Truth, Data & Model.
Masuk pakai password dari secret ADMIN_PASSWORD.
"""
import streamlit as st

st.set_page_config(page_title="Admin · AI Game Generator", page_icon="🔐", layout="wide")

from ui.common import admin_gate, inject_css, sidebar_status  # noqa: E402

inject_css()
admin_gate()

from ui import studio  # noqa: E402

sidebar_status()
pages = [
    st.Page(studio.page_monitor, title="Monitoring", icon="📊", default=True),
    st.Page(studio.page_trends, title="Tren & Library", icon="📈", url_path="tren"),
    st.Page(studio.page_ground_truth, title="Ground Truth", icon="✅", url_path="ground-truth"),
    st.Page(studio.page_model, title="Data & Model", icon="🧠", url_path="model"),
]
st.navigation(pages).run()
