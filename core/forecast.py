"""Model minat minggu depan buat menu 15 game, cuma dari pageviews Wikipedia (CC0, aman buat produk berbayar).

Beda dari core/trend_model.py (model capstone, pakai Google Trends dan BoardGameGeek, ga dipakai di produk).
Satu baris = satu artikel x satu minggu. Target = perubahan log views minggu depan, jadi nebak 0 = baseline naif.

Evaluasinya walk-forward: tiap minggu uji cuma ditebak pakai minggu-minggu sebelumnya, persis kayak pemakaian aslinya.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .drift import level, percentile_of, psi

FEATURES = {
    "d1": "Perubahan 1 minggu", "d2": "Perubahan 2 minggu", "d3": "Perubahan 3 minggu", "d4": "Perubahan 4 minggu",
    "r4": "Selisih dari rata-rata 4 minggu", "r13": "Selisih dari rata-rata 13 minggu", "vol": "Naik-turun 8 minggu",
    "mkt": "Gerak semua game", "sin": "Musim (sin)", "cos": "Musim (cos)",
}
DRIFT_FEATURES = [f for f in FEATURES if f not in ("sin", "cos")]      # musim pasti berubah, itu bukan drift
START, STEP, WINDOW, HOLDOUT = 39, 4, 8, 13      # minggu latih awal, jarak latih ulang, jendela drift, minggu uji akhir
MODELS = {
    "Ridge": lambda: make_pipeline(StandardScaler(), Ridge(10)),
    "Huber": lambda: make_pipeline(StandardScaler(), HuberRegressor(alpha=0.01, max_iter=1000)),
    "Random Forest": lambda: RandomForestRegressor(200, min_samples_leaf=10, max_features=0.5, random_state=0, n_jobs=-1),
    "Gradient Boosting": lambda: HistGradientBoostingRegressor(max_iter=100, learning_rate=0.05, max_leaf_nodes=8,
                                                               min_samples_leaf=20, l2_regularization=5, random_state=0),
}
NAIVE, MEAN4 = "Naif (sama kayak minggu ini)", "Rata-rata 4 minggu"


def build_features(weekly: pd.DataFrame) -> pd.DataFrame:
    d = weekly.assign(week=pd.to_datetime(weekly["week"])).sort_values(["article", "week"]).reset_index(drop=True)
    d["y"] = np.log1p(d["views"])
    g = d.groupby("article")["y"]
    for k in (1, 2, 3, 4):
        d[f"d{k}"] = d["y"] - g.shift(k)
    d["r4"] = d["y"] - g.transform(lambda s: s.rolling(4).mean())
    d["r13"] = d["y"] - g.transform(lambda s: s.rolling(13).mean())
    d["vol"] = g.transform(lambda s: s.diff().rolling(8).std())
    d["mkt"] = d["week"].map(d.groupby("week")["d1"].mean())
    angle = 2 * np.pi * d["week"].dt.day_of_year / 365.25
    d["sin"], d["cos"] = np.sin(angle), np.cos(angle)
    d["target"] = g.shift(-1) - d["y"]
    return d.dropna(subset=list(FEATURES))


def backtest(d: pd.DataFrame) -> pd.DataFrame:
    """Tebakan tiap model di tiap minggu uji. Model dilatih ulang tiap 4 minggu, cuma dari masa lalu."""
    rows, cols = d.dropna(subset=["target"]), list(FEATURES)
    weeks, out, fitted = sorted(rows["week"].unique()), [], {}
    for i in range(START, len(weeks)):
        if (i - START) % STEP == 0:
            # target minggu terakhir baru ketahuan di minggu yang lagi ditebak, jadi aman dipakai latihan
            past = rows[rows["week"] < weeks[i]]
            fitted = {name: make().fit(past[cols], past["target"]) for name, make in MODELS.items()}
        now = rows[rows["week"] == weeks[i]]
        r = now[["week", "article", "target"]].assign(**{NAIVE: 0.0, MEAN4: -now["r4"]})
        for name, m in fitted.items():
            r[name] = m.predict(now[cols])
        out.append(r)
    return pd.concat(out, ignore_index=True)


def _score(bt: pd.DataFrame) -> dict:
    res = {}
    for name in (NAIVE, MEAN4, *MODELS):
        hit = None if name == NAIVE else round(float((np.sign(bt[name]) == np.sign(bt["target"])).mean()), 3)
        res[name] = {"mae": round(float((bt[name] - bt["target"]).abs().mean()), 4), "direction": hit}
    return res


def evaluate(bt: pd.DataFrame) -> dict:
    """Pilih model di minggu-minggu awal, nilai di 13 minggu terakhir yang ga ikut dipakai milih."""
    cut = sorted(bt["week"].unique())[-HOLDOUT]
    pick, test = _score(bt[bt["week"] < cut]), _score(bt[bt["week"] >= cut])
    best = min(MODELS, key=lambda m: pick[m]["mae"])
    return {"champion": best, "test_from": str(pd.Timestamp(cut).date()),
            "gain_select": round(1 - pick[best]["mae"] / pick[NAIVE]["mae"], 3),
            "gain_test": round(1 - test[best]["mae"] / test[NAIVE]["mae"], 3),
            "models": [{"name": n, "select": pick[n], "test": test[n]} for n in pick]}


def data_drift(d: pd.DataFrame) -> list[dict]:
    """PSI tiap fitur di 8 minggu terakhir, dibanding PSI semua jendela 8 minggu di masa lalu."""
    weeks, out = sorted(d["week"].unique()), []
    cur, ref = d[d["week"].isin(weeks[-WINDOW:])], d[d["week"].isin(weeks[:-WINDOW])]
    past = weeks[:-WINDOW]
    for f in DRIFT_FEATURES:
        history = [psi(ref.loc[~ref["week"].isin(w), f].to_numpy(), ref.loc[ref["week"].isin(w), f].to_numpy())
                   for w in (past[i:i + WINDOW] for i in range(len(past) - WINDOW + 1))]
        value = psi(ref[f].to_numpy(), cur[f].to_numpy())
        p = percentile_of(value, history)
        out.append({"id": f, "name": FEATURES[f], "psi": round(value, 3), "limit": round(float(np.quantile(history, 0.95)), 3),
                    "percentile": round(p, 3), "status": level(p)})
    return sorted(out, key=lambda r: -r["percentile"])


def model_drift(bt: pd.DataFrame, name: str) -> dict:
    """Rasio error model terhadap baseline naif, dirata-rata 8 minggu. Di atas 1 = kalah dari nebak "sama aja"."""
    err = bt.assign(model=(bt[name] - bt["target"]).abs(), naive=bt["target"].abs()).groupby("week")[["model", "naive"]].mean()
    roll = err.rolling(WINDOW).mean().dropna()
    ratio = roll["model"] / roll["naive"]
    p = percentile_of(ratio.iloc[-1], ratio.iloc[:-1].tolist())
    status = "drift" if ratio.iloc[-1] >= 1 else "pantau" if p >= 0.95 else "aman"
    return {"status": status, "ratio": round(float(ratio.iloc[-1]), 3), "percentile": round(p, 3), "window_weeks": WINDOW,
            "history": [{"week": str(w.date()), "model": round(float(r.model), 4), "naive": round(float(r.naive), 4)} for w, r in roll.iterrows()]}


def predict_next(d: pd.DataFrame, name: str) -> dict[str, float]:
    """Pageviews minggu depan per artikel, dari model yang dilatih ulang di semua data."""
    cols, rows = list(FEATURES), d.dropna(subset=["target"])
    m = MODELS[name]().fit(rows[cols], rows["target"])
    last = d[d["week"] == d["week"].max()]
    return dict(zip(last["article"], np.expm1(last["y"] + m.predict(last[cols])).clip(lower=0).round(1).tolist()))
