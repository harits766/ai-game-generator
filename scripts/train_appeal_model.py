"""Latih model daya tarik / cold start (RQ2) di bgg_appeal.csv dari Data Engineering.

Target utama `average` (rating rata-rata BGG). `bayes_average` juga dilaporkan, tapi nilainya
ditarik ke rata-rata untuk game yang ratingnya sedikit, jadi kecampur popularitas.
Evaluasi: holdout 20% (test) + 5-fold CV di 80% sisanya. Pilih model dari MAE CV.
Target mentor: MAE >= 10% lebih baik dari baseline rata-rata dan R^2 > 0,2.

    python scripts/train_appeal_model.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold, cross_validate, train_test_split
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.appeal import APPEAL_PATH, APPEAL_REPORT, TARGET, feature_cols, load_bgg, load_profiles  # noqa: E402
from core.config import MODELS_DIR  # noqa: E402

SEED = 42
TARGET_MAE_GAIN = 0.10
TARGET_R2 = 0.20


def models() -> dict:
    return {
        "Baseline rata-rata": DummyRegressor(strategy="mean"),
        "Ridge Regression": make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
        "Random Forest": RandomForestRegressor(n_estimators=400, min_samples_leaf=5, max_features=0.4,
                                               random_state=SEED, n_jobs=-1),
        "Gradient Boosting (HistGB)": HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05,
                                                                    min_samples_leaf=20, l2_regularization=1.0,
                                                                    random_state=SEED),
        "MLP (Neural Net)": make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(64, 32), alpha=1e-2,
                                                                         max_iter=1500, early_stopping=True,
                                                                         random_state=SEED)),
    }


def evaluate(df: pd.DataFrame, target: str) -> tuple[pd.DataFrame, dict]:
    feats = feature_cols()
    Xtr, Xte, ytr, yte = train_test_split(df[feats], df[target], test_size=0.2, random_state=SEED)
    cv = KFold(5, shuffle=True, random_state=SEED)
    rows, fitted = [], {}
    for name, m in models().items():
        s = cross_validate(m, Xtr, ytr, cv=cv, scoring=("neg_mean_absolute_error", "r2"))
        m.fit(Xtr, ytr)
        p = m.predict(Xte)
        fitted[name] = m
        rows.append({"model": name, "cv_mae": round(-s["test_neg_mean_absolute_error"].mean(), 4),
                     "cv_r2": round(s["test_r2"].mean(), 3), "test_mae": round(mean_absolute_error(yte, p), 4),
                     "test_r2": round(r2_score(yte, p), 3)})
    return pd.DataFrame(rows), {"Xte": Xte, "yte": yte}


def main() -> dict:
    df = load_bgg()
    feats = feature_cols()
    res, _ = evaluate(df, TARGET)
    base = res[res["model"] == "Baseline rata-rata"].iloc[0]
    best = res[res["model"] != "Baseline rata-rata"].sort_values("cv_mae").iloc[0]
    gain = 1 - best["test_mae"] / base["test_mae"]
    alt, _ = evaluate(df, "bayes_average")
    final = models()[best["model"]]
    final.fit(df[feats], df[TARGET])
    from sklearn.inspection import permutation_importance
    sample = df.sample(min(len(df), 800), random_state=SEED)
    imp = permutation_importance(final, sample[feats], sample[TARGET], n_repeats=5, random_state=SEED,
                                 scoring="neg_mean_absolute_error")
    fi = pd.Series(imp.importances_mean, index=feats).sort_values(ascending=False).head(12)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": final, "features": feats, "target": TARGET}, APPEAL_PATH)
    prof = load_profiles()
    prof_pred = dict(zip(prof["game_id"], np.round(final.predict(prof[feats].fillna(0)), 3)))
    report = {
        "task": "regresi rating rata-rata BGG dari profil game (cold start game baru / custom)",
        "target": TARGET, "n_games": int(len(df)), "n_features": len(feats),
        "best_model": best["model"], "selection_metric": "MAE 5-fold CV terkecil (di 80% data latih)",
        "test_mae_gain_vs_mean": round(float(gain), 3), "test_r2": float(best["test_r2"]),
        "targets": {"mae_gain_min": TARGET_MAE_GAIN, "r2_min": TARGET_R2,
                    "mae_target_met": bool(gain >= TARGET_MAE_GAIN), "r2_target_met": bool(best["test_r2"] > TARGET_R2)},
        "results": res.to_dict("records"),
        "results_bayes_average": alt.to_dict("records"),
        "library_predictions": prof_pred,
        "feature_importance": {k: round(float(v), 5) for k, v in fi.items()},
    }
    APPEAL_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"[appeal] {best['model']} · gain MAE test vs rata-rata {gain:+.1%} · R2 {best['test_r2']}")
    print(res.to_string(index=False))
    return report


if __name__ == "__main__":
    main()
