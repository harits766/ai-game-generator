"""Hitungan drift. Fungsi murni, dipakai job mingguan (scripts/monitor.py) dan API (api/monitor.py).

Batas alarmnya diambil dari riwayat data sendiri, bukan angka hafalan (PSI 0,1 / 0,25). Jendela kita kecil, dan di
sampel kecil PSI udah di atas 0,1 walaupun datanya ga berubah.
"""
from __future__ import annotations

import numpy as np
from scipy import stats

ALERT, WATCH = 0.95, 0.80          # persentil riwayat atau peluang, dipakai semua pengecekan


def level(p: float) -> str:
    return "drift" if p >= ALERT else "pantau" if p >= WATCH else "aman"


def psi(ref: np.ndarray, cur: np.ndarray, bins: int = 5) -> float:
    """Population Stability Index, bin dari kuantil data acuan."""
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)[1:-1]))
    p = np.bincount(np.searchsorted(edges, ref), minlength=len(edges) + 1) + 0.5
    q = np.bincount(np.searchsorted(edges, cur), minlength=len(edges) + 1) + 0.5
    p, q = p / p.sum(), q / q.sum()
    return float(np.sum((q - p) * np.log(q / p)))


def percentile_of(value: float, history: list[float]) -> float:
    """Seberapa ga biasa nilai sekarang dibanding riwayatnya (0-1)."""
    return float(np.mean(np.asarray(history) < value)) if len(history) else 0.0


def complaint_forecast(bad_now: int, n_now: int, bad_before: int, n_before: int, min_n: int = 20) -> dict:
    """Peluang tingkat keluhan beneran naik (Beta-Binomial), plus perkiraan tingkatnya ke depan.

    Di bawah min_n ulasan per jendela, statusnya "belum cukup data" dan ga ada angka yang ditebak.
    """
    if n_now < min_n or n_before < min_n:
        return {"status": "belum cukup data", "n_now": n_now, "n_before": n_before, "min_n": min_n}
    now, before = stats.beta(1 + bad_now, 1 + n_now - bad_now), stats.beta(1 + bad_before, 1 + n_before - bad_before)
    x = np.linspace(0, 1, 4001)
    p_up = float(np.clip(np.trapezoid(now.pdf(x) * before.cdf(x), x), 0, 1))
    low, high = now.interval(0.9)
    return {"status": level(p_up), "n_now": n_now, "n_before": n_before, "rate_now": bad_now / n_now,
            "rate_before": bad_before / n_before, "p_up": round(p_up, 3), "expected": round(float(now.mean()), 3),
            "low": round(float(low), 3), "high": round(float(high), 3)}


def mix_drift(now: dict[str, int], before: dict[str, int], min_n: int = 30, rounds: int = 2000) -> dict:
    """Apa campuran kategorinya (mis. game yang dipilih host) berubah? Uji permutasi, aman buat hitungan kecil."""
    keys = sorted(set(now) | set(before))
    a, b = np.array([now.get(k, 0) for k in keys]), np.array([before.get(k, 0) for k in keys])
    if a.sum() < min_n or b.sum() < min_n:
        return {"status": "belum cukup data", "n_now": int(a.sum()), "n_before": int(b.sum()), "min_n": min_n}
    total, n = a + b, int(a.sum())

    def distance(x):
        return np.abs(x / n - (total - x) / b.sum()).sum(axis=-1) / 2
    fake = np.random.default_rng(0).multivariate_hypergeometric(total, n, size=rounds)
    p = float(np.mean(distance(fake) < distance(a) - 1e-12))
    return {"status": level(p), "n_now": n, "n_before": int(b.sum()), "distance": round(float(distance(a)), 3),
            "percentile": round(p, 3)}


def taste_match(menu_score: dict[str, float], rating: dict[str, tuple[float, int]], min_n: int = 5, min_games: int = 5) -> dict:
    """Concept drift: apa game yang ranking-nya tinggi (dari Wikipedia) juga yang disukai pemain?"""
    ids = [g for g in menu_score if rating.get(g, (0, 0))[1] >= min_n]
    if len(ids) < min_games:
        return {"status": "belum cukup data", "games": len(ids), "min_games": min_games, "min_n": min_n}
    x, y = [menu_score[g] for g in ids], [rating[g][0] for g in ids]
    if len(set(x)) < 2 or len(set(y)) < 2:
        return {"status": "aman", "games": len(ids), "rho": 0.0}
    r = stats.spearmanr(x, y, alternative="less")       # yang dicari cuma hubungan kebalik, bukan yang lemah
    return {"status": level(1 - float(r.pvalue)), "games": len(ids), "rho": round(float(r.statistic), 2)}
