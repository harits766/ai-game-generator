"""Studio Streamlit lama ditutup buat umum, kecuali STUDIO_OPEN = "1"."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_default_tertutup(monkeypatch):
    monkeypatch.setenv("STUDIO_OPEN", "")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert at.title[0].value == "Studio pindah ke Sigmagenk Arena"
    assert not at.chat_input and not at.button and not at.text_area


def test_bisa_dibuka_lagi(monkeypatch):
    monkeypatch.setenv("STUDIO_OPEN", "1")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert not any(t.value == "Studio pindah ke Sigmagenk Arena" for t in at.title)
    assert at.button or at.chat_input
