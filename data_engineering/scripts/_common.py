"""Konstanta & helper bareng buat semua script data engineering."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog" / "games_catalog.json"
SOURCES = ROOT / "catalog" / "sources.json"
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
FEAT = ROOT / "data" / "features"
REPORTS = ROOT / "reports"
START = date(2024, 12, 2)   # Senin; ±2 tahun data mingguan
UA = "ai-game-generator-capstone/1.0 (educational project; github.com/harits766/capstone-ai-game-generator)"


def load_sources() -> dict:
    return json.loads(SOURCES.read_text(encoding="utf-8"))


def load_catalog() -> list[dict]:
    return json.loads(CATALOG.read_text(encoding="utf-8"))["games"]
