"""Catatan pemakaian AI, dan laporan buat bagian "Pantau model" di halaman admin.

Drift dari data mingguan (Wikipedia) dihitung GitHub Actions dan disimpan di web/jeroan/monitor.json. Yang dihitung di
sini cuma yang butuh database: penilaian pemain, pilihan host, dan panggilan AI.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime

import numpy as np
from sqlalchemy import func, select

from core import complaints, library, llm
from core.catalog import MENU_BY_ID
from core.drift import complaint_forecast, mix_drift, taste_match

from . import feedback
from .db import AiCall, ContentCheck, Session, Usage, now
from .entitlements import WIB, month_start
from .plans import DAY

NOW_DAYS, BEFORE_DAYS = 28, 112          # jendela sekarang, dan 12 minggu sebelumnya sebagai pembanding


class Ledger:
    """Dipasang ke core.llm waktu API nyala, jadi batas biaya OpenAI tetap kehitung walaupun server restart."""

    def add(self, call: llm.Call) -> None:
        with Session.begin() as s:
            s.add(AiCall(purpose=call.purpose, provider=call.provider, model=call.model[:60], ok=call.ok, ms=call.ms,
                         tokens_in=call.tokens_in, tokens_out=call.tokens_out, usd=call.usd, error=call.error))

    def _openai(self, what, since: int):
        with Session() as s:
            return s.scalar(select(what).where(AiCall.provider == "openai", AiCall.created_at >= since)) or 0

    def openai_today(self) -> int:
        day = datetime.now(WIB).replace(hour=0, minute=0, second=0, microsecond=0)
        return self._openai(func.count(), int(day.timestamp()))

    def openai_month_usd(self) -> float:
        return float(self._openai(func.sum(AiCall.usd), month_start(now())))


def _name(game_id: str) -> str:
    return MENU_BY_ID[game_id]["name"] if game_id in MENU_BY_ID else "Game custom"


def _bad(row) -> bool:
    return row.rating <= 2 or bool(feedback.all_tags(row))


def _ai(t: int) -> dict:
    with Session() as s:
        calls = s.execute(select(AiCall.provider, AiCall.model, AiCall.ok, AiCall.ms, AiCall.usd, AiCall.created_at)
                          .where(AiCall.created_at > t - BEFORE_DAYS * DAY)).all()
        checks = s.scalars(select(ContentCheck).where(ContentCheck.created_at > t - NOW_DAYS * DAY)).all()
    recent = [c for c in calls if c.created_at > t - NOW_DAYS * DAY]
    before = [c for c in calls if c.created_at <= t - NOW_DAYS * DAY]
    groups = defaultdict(list)
    for c in recent:
        groups[c.provider, c.model].append(c)
    quality = defaultdict(lambda: [0, 0, 0, 0])
    for c in checks:
        q = quality[c.model.removesuffix(" + offline")]
        q[0] += c.asked
        q[1] += c.kept
        if c.grounded is not None:
            q[2] += c.kept
            q[3] += c.grounded
    models = [{"provider": p, "model": m, "calls": len(cs), "ok": sum(c.ok for c in cs),
               "p50_ms": int(np.median([c.ms for c in cs])), "p95_ms": int(np.percentile([c.ms for c in cs], 95)),
               "usd": round(sum(c.usd for c in cs), 4)} for (p, m), cs in groups.items()]
    return {
        "openai_on": "openai" in llm.provider_names(), "order": [m for _, m in llm.model_names()],
        "openai_usd": round(llm.ledger.openai_month_usd(), 4), "openai_cap": llm.openai_monthly_usd(),
        "openai_today": llm.ledger.openai_today(), "openai_daily": llm.openai_daily_limit(),
        "models": sorted(models, key=lambda m: -m["calls"]),
        "quality": [{"model": m, "asked": a, "kept": k, "checked": c, "grounded": g}
                    for m, (a, k, c, g) in sorted(quality.items())],
        "failures": complaint_forecast(sum(not c.ok for c in recent), len(recent), sum(not c.ok for c in before), len(before)),
    }


def _feedback() -> dict:
    now_rows, before = feedback.recent(NOW_DAYS), feedback.recent(BEFORE_DAYS, NOW_DAYS)
    rows, games = now_rows + before, defaultdict(list)
    for r in rows:
        games[r.game_id if r.game_id in MENU_BY_ID else "custom"].append(r)
    both = [r for r in rows if r.tags and r.comment and r.auto_by and r.auto_by != "aturan"]
    return {
        "reviews": len(now_rows), "average": round(float(np.mean([r.rating for r in now_rows])), 2) if now_rows else None,
        "rooms": len({r.room_code for r in now_rows}),
        "forecast": complaint_forecast(sum(map(_bad, now_rows)), len(now_rows), sum(map(_bad, before)), len(before)),
        "tags": [{"name": complaints.TAGS[t], "n": n} for t, n in Counter(t for r in now_rows for t in feedback.all_tags(r)).most_common()],
        "games": sorted(({"name": _name(gid), "n": len(rs), "average": round(sum(r.rating for r in rs) / len(rs), 2),
                          "complaints": sum(map(_bad, rs)), "fixes": len(feedback.hints(gid))} for gid, rs in games.items()),
                        key=lambda g: -g["n"]),
        # seberapa cocok bacaan AI sama keluhan yang dipilih sendiri sama pemainnya
        "label_check": {"n": len(both), "match": sum(bool(set(r.tags) & set(r.auto_tags)) for r in both)},
        "comments": [{"game": _name(r.game_id), "rating": r.rating, "role": r.role, "text": r.comment, "at": r.created_at,
                      "tags": [complaints.TAGS[t] for t in complaints.TAGS if t in feedback.all_tags(r)]}
                     for r in now_rows if r.comment][:20],
    }


def report() -> dict:
    t = now()
    with Session() as s:
        def picks(since: int, until: int) -> dict:
            return dict(s.execute(select(Usage.game_id, func.count()).where(
                Usage.created_at > since, Usage.created_at <= until, Usage.room_code != "",
                Usage.game_id.in_(list(MENU_BY_ID))).group_by(Usage.game_id)).all())
        chosen = mix_drift(picks(t - NOW_DAYS * DAY, t), picks(t - BEFORE_DAYS * DAY, t - NOW_DAYS * DAY))
    score = {r["id"]: r["score"] for r in library.menu_trend()["ranked"]}
    return {"now_days": NOW_DAYS, "before_days": BEFORE_DAYS - NOW_DAYS, "ai": _ai(t), "feedback": _feedback(),
            "choices": chosen, "taste": taste_match(score, feedback.ratings())}
