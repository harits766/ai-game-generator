"""Nama game/aplikasi milik pihak lain yang ga boleh dipakai buat nama game custom.

Cara main boleh mirip, tapi nama, istilah khas, teks aturan, dan daftar kata harus bikinan sendiri.
Daftar ini cuma jaring pengaman buat nama yang paling umum, bukan pengecekan merek yang lengkap.
"""
from __future__ import annotations

import re

NAMES = ("undercover", "mr. white", "mr white", "spyfall", "taboo", "kahoot", "quizizz", "jackbox", "quiplash", "fibbage",
         "wavelength", "herd mentality", "codenames", "among us", "gartic", "skribbl", "psych!", "heads up!", "pictionary",
         "scrabble", "wordle", "monopoly", "jenga", "uno", "cards against humanity", "exploding kittens", "dixit",
         "family feud", "family 100", "who wants to be a millionaire", "cluedo", "trivial pursuit")
_RE = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, NAMES)) + r")(?!\w)", re.I)

PROMPT_RULE = ("Jangan pakai nama, istilah khas, tokoh, atau kalimat aturan dari game, aplikasi, atau acara TV yang udah ada "
               "(mis. Undercover, Mr. White, Kahoot, Taboo), termasuk plesetannya. Kalau host nyebut salah satunya, ambil "
               "cara mainnya aja terus pakai nama dan kalimat baru.")


def find(*texts: str) -> str:
    """Nama merek pertama yang ketemu, atau ''."""
    m = _RE.search(" \n ".join(t or "" for t in texts))
    return m.group(1) if m else ""
