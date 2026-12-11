"""Latih model tren (RQ1) di trend_panel.csv dari Data Engineering.

Untuk tiap sinyal (Wikipedia log views, Google Trends ID):
  2 baseline (naif = minggu ini, rata-rata 4 minggu) + 5 model (Ridge, Huber, Random Forest,
  HistGradientBoosting, MLP). Model dipilih dari MAE di VALID, lalu dilatih ulang di train+valid
  dan dinilai SEKALI di TEST. Target mentor: MAE >= 5% lebih baik dari baseline naif dan
  akurasi arah (naik/turun) > 55%.

    python scripts/train_model.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import mean_absolute_error, roc_auc_score
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.config import MODEL_PATH, MODEL_REPORT, MODELS_DIR  # noqa: E402
from core.trend_model import SIGNALS, X, feature_cols, load_panel, training_frame  # noqa: E402

TARGET_MAE_GAIN = 0.05
TARGET_DIRECTION = 0.55
TARGET_AUC = 0.55


def candidates() -> dict:
    return {
        "Ridge Regression": make_pipeline(StandardScaler(), Ridge(alpha=3.0)),
        "Huber Regression": make_pipeline(StandardScaler(), HuberRegressor(alpha=1e-3, max_iter=2000)),
        "Random Forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=5, max_features=0.5,
                                               random_state=42, n_jobs=-1),
        "Gradient Boosting (HistGB)": HistGradientBoostingRegressor(max_iter=250, learning_rate=0.05,
                                                                    max_leaf_nodes=15, min_samples_leaf=15,
                                                                    l2_regularization=1.0, random_state=42),
        "MLP (Neural Net)": make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(32, 16), alpha=1e-2,
                                                                         max_iter=2000, early_stopping=True,
                                                                         random_state=42)),
    }


def score(df: pd.DataFrame, cur: str, pred: np.ndarray, up_col: str) -> dict:
    true = df[SIGNALS[cur]["target"]].to_numpy()
    mae = mean_absolute_error(true, pred)
    pred_up = (pred - df[cur].to_numpy()) > 0
    actual_up = df[up_col].astype(int).to_numpy() == 1
    delta = pred - df[cur].to_numpy()
    try:
        auc = roc_auc_score(actual_up, delta) if len(set(actual_up)) > 1 and np.ptp(delta) > 0 else 0.5
    except ValueError:
        auc = 0.5
    return {"mae": round(float(mae), 4), "direction_acc": round(float(np.mean(pred_up == actual_up)), 3),
            "roc_auc": round(float(auc), 3)}


def train_signal(panel: pd.DataFrame, sig: str) -> tuple[dict, object, object]:
    meta = SIGNALS[sig]
    d = training_frame(panel, sig)
    tr, va, te = (d[d["split"] == s] for s in ("train", "valid", "test"))
    trva = pd.concat([tr, va])
    rows = []
    # baseline: naif (minggu depan = minggu ini) & rata-rata 4 minggu
    for name, ev, col in [("Baseline naif (= minggu ini)", None, sig), ("Baseline rata-rata 4 minggu", None, meta["roll"])]:
        v = score(va, sig, va[col].fillna(va[sig]).to_numpy(), meta["up"])
        t = score(te, sig, te[col].fillna(te[sig]).to_numpy(), meta["up"])
        rows.append({"model": name, "valid_mae": v["mae"], "test_mae": t["mae"],
                     "valid_direction_acc": v["direction_acc"], "test_direction_acc": t["direction_acc"],
                     "test_roc_auc": t["roc_auc"]})
    fitted = {}
    for name, m in candidates().items():
        m.fit(X(tr), tr["delta"])
        v = score(va, sig, va[sig].to_numpy() + m.predict(X(va)), meta["up"])
        m2 = candidates()[name]
        m2.fit(X(trva), trva["delta"])
        t = score(te, sig, te[sig].to_numpy() + m2.predict(X(te)), meta["up"])
        fitted[name] = m2
        rows.append({"model": name, "valid_mae": v["mae"], "test_mae": t["mae"],
                     "valid_direction_acc": v["direction_acc"], "test_direction_acc": t["direction_acc"],
                     "test_roc_auc": t["roc_auc"]})
    res = pd.DataFrame(rows)
    models_only = res[~res["model"].str.startswith("Baseline")]
    # Aturan pilih (dinilai di VALID, bukan test): ranking library butuh ARAH (naik/turun), dan baseline
    # naif ga bisa nebak arah. Jadi: MAE valid terkecil di antara model yang akurasi arah valid >= target.
    # Kalau ga ada yang lolos arah, ambil MAE valid terkecil, dan kalau itu pun kalah dari baseline naif,
    # produksi pakai baseline naif (selisih = 0).
    naive = res.iloc[0]
    ok_dir = models_only[models_only["valid_direction_acc"] >= TARGET_DIRECTION]
    best = (ok_dir if len(ok_dir) else models_only).sort_values("valid_mae").iloc[0]
    use_naive = bool(not len(ok_dir) and best["valid_mae"] >= naive["valid_mae"])
    if use_naive:
        best = naive
    gain = 1 - best["test_mae"] / naive["test_mae"] if naive["test_mae"] else 0.0
    # model produksi: dilatih ulang di SEMUA baris berlabel
    eval_model = None if use_naive else fitted[best["model"]]   # dilatih train+valid, buat backtest jujur di test
    if use_naive:
        final, imp = None, {}
    else:
        final = candidates()[best["model"]]
        final.fit(X(d), d["delta"])
        imp = _importance(final, d, sig)
    report = {
        "signal": sig, "label": meta["label"], "target": meta["target"],
        "n_rows": {"train": len(tr), "valid": len(va), "test": len(te)},
        "test_weeks": [str(te["week_start"].min().date()), str(te["week_start"].max().date())] if len(te) else [],
        "best_model": best["model"], "uses_naive": use_naive,
        "selection_metric": f"MAE valid terkecil di antara model dengan akurasi arah valid >= {TARGET_DIRECTION:.0%}; "
                            "kalau ga ada yang lolos dan semuanya kalah dari baseline naif di valid, pakai baseline naif",
        "valid_mae_gain_vs_naive": round(float(1 - best["valid_mae"] / naive["valid_mae"]), 3) if naive["valid_mae"] else 0.0,
        "test_mae_gain_vs_naive": round(float(gain), 3),
        "targets": {"mae_gain_min": TARGET_MAE_GAIN, "direction_acc_min": TARGET_DIRECTION,
                    "mae_target_met": bool(gain >= TARGET_MAE_GAIN),
                    "direction_target_met": bool(best["test_direction_acc"] > TARGET_DIRECTION),
                    "roc_auc_min": TARGET_AUC, "roc_auc_target_met": bool(best["test_roc_auc"] > TARGET_AUC)},
        "results": res.to_dict("records"),
        "feature_importance": imp,
    }
    return report, final, eval_model


def _importance(model, d: pd.DataFrame, sig: str) -> dict:
    from sklearn.inspection import permutation_importance
    sample = d.tail(min(len(d), 400))
    r = permutation_importance(model, X(sample), sample["delta"], n_repeats=5, random_state=42,
                               scoring="neg_mean_absolute_error")
    s = pd.Series(r.importances_mean, index=feature_cols()).sort_values(ascending=False)
    return {k: round(float(v), 5) for k, v in s.head(12).items()}


def main() -> dict:
    panel = load_panel()
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    reports, models, eval_models = {}, {}, {}
    for sig in SIGNALS:
        rep, m, em = train_signal(panel, sig)
        reports[sig], models[sig], eval_models[sig] = rep, m, em
        row = next(r for r in rep["results"] if r["model"] == rep["best_model"])
        print(f"[{sig}] dipakai: {rep['best_model']} · gain MAE test vs naif {rep['test_mae_gain_vs_naive']:+.1%}"
              f" · arah {row['test_direction_acc']} · ROC-AUC {row['test_roc_auc']}")
    data_weeks = [str(panel["week_start"].min().date()), str(panel["week_start"].max().date())]
    bundle = {"models": models, "eval_models": eval_models, "features": feature_cols(), "target": "delta",
              "data_weeks": data_weeks}
    joblib.dump(bundle, MODEL_PATH)
    out = {"task": "prediksi minat minggu depan per game (regresi selisih, split waktu dari Data Engineer)",
           "data_weeks": data_weeks, "n_series": int(panel["game_id"].nunique()),
           "split_rule": "train < 2026-05-04 <= valid < 2026-08-31 <= test", "signals": reports}
    MODEL_REPORT.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    return out


if __name__ == "__main__":
    main()
