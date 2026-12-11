"""Satu dokumen GROUND TRUTH: sumber kebenaran isi & urutan library 5 game (+1 slot custom).

Setiap update:
1. refresh library (skor = model tren + model daya tarik + request in-app)
2. bandingkan urutan baru dengan snapshot sebelumnya -> overlap Top-3, korelasi Spearman, naik/turun
3. backtest ranking di periode TEST: urutan momentum prediksi model vs aktual -> Precision@3 & Spearman,
   dibanding baseline naif (momentum minggu ini dianggap berlanjut) dan acak (P@3 = 0,6)
4. cek integritas (5 game library, slot custom <= 1, aturan kunci, data DE lolos validasi)
5. tulis ulang docs/GROUND_TRUTH.md + tambah riwayat di docs/ground_truth_history.json
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from . import library
from .catalog import GAME_BY_ID, get_game
from .config import (GROUND_TRUTH_HISTORY, GROUND_TRUTH_MD, KEY_RULES, MODEL_PATH, MODEL_REPORT,
                     MULTIVERSE_GRACE_DAYS, MULTIVERSE_MIN_REQUESTS, ROOT, TOP_K_STABLE, TOP_N,
                     TOP10_STABLE_OVERLAP)
from .trend_model import X, load_panel

VALIDATION_REPORT = ROOT / "data_engineering" / "reports" / "validation_report.json"


def load_history() -> list[dict]:
    if GROUND_TRUTH_HISTORY.exists():
        try:
            return json.loads(GROUND_TRUTH_HISTORY.read_text())
        except Exception:
            pass
    return []


def _rank_metrics(pred: pd.Series, actual: pd.Series, k: int = TOP_K_STABLE) -> tuple[float, float]:
    top_p = set(pred.nlargest(k).index)
    top_a = set(actual.nlargest(k).index)
    rho = spearmanr(pred, actual).statistic if pred.nunique() > 1 and actual.nunique() > 1 else 0.0
    return len(top_p & top_a) / k, (0.0 if np.isnan(rho) else float(rho))


def backtest(panel: pd.DataFrame | None = None) -> dict:
    """Ranking 5 game per minggu di periode TEST (model dilatih train+valid, ga lihat test)."""
    panel = load_panel() if panel is None else panel
    b = joblib.load(MODEL_PATH)
    m = (b.get("eval_models") or {}).get("wiki_log")
    d = panel[(panel["role"] == "library") & (panel["split"] == "test")].dropna(
        subset=["target_wiki_log_next", "wiki_log_lag4"]).copy()
    if d.empty:
        return {"weeks": 0}
    d["pred_next"] = d["wiki_log"] + (m.predict(X(d)) if m is not None else 0.0)
    d["mom_pred"] = d["pred_next"] - d["wiki_log_roll4"]
    d["mom_naive"] = d["wiki_log"] - d["wiki_log_roll4"]
    d["mom_actual"] = d["target_wiki_log_next"] - d["wiki_log_roll4"]
    rows = []
    for wk, g in d.groupby("week_start"):
        g = g.set_index("game_id")
        p3, rho = _rank_metrics(g["mom_pred"], g["mom_actual"])
        n3, nrho = _rank_metrics(g["mom_naive"], g["mom_actual"])
        rows.append({"week": str(wk.date()), "p3": p3, "rho": rho, "p3_naive": n3, "rho_naive": nrho})
    r = pd.DataFrame(rows)
    last = r.iloc[-1]
    return {"weeks": int(len(r)), "period": [r["week"].min(), r["week"].max()],
            "precision_at_3": round(float(r["p3"].mean()), 3), "spearman": round(float(r["rho"].mean()), 3),
            "precision_at_3_naive": round(float(r["p3_naive"].mean()), 3),
            "spearman_naive": round(float(r["rho_naive"].mean()), 3), "precision_at_3_random": 0.6,
            "last_week": {"week": last["week"], "precision_at_3": float(last["p3"]), "spearman": round(float(last["rho"]), 3)}}


def compare(prev: list[str], new: list[str]) -> dict:
    """Bandingkan urutan library sekarang dengan snapshot sebelumnya (Top-3 + Spearman seluruh urutan)."""
    k = TOP_K_STABLE
    overlap = len(set(prev[:k]) & set(new[:k])) if prev else 0
    rho = None
    common = [g for g in new if g in prev]
    if len(common) >= 3:
        r = spearmanr([prev.index(g) for g in common], [new.index(g) for g in common]).statistic
        rho = None if np.isnan(r) else round(float(r), 3)
    if not prev:
        verdict = "BASELINE"
    elif overlap >= TOP10_STABLE_OVERLAP:
        verdict = "STABIL"
    else:
        verdict = "BERUBAH"
    return {"overlap": overlap, "spearman": rho, "masuk": [g for g in new[:k] if g not in prev[:k]],
            "keluar": [g for g in prev[:k] if g not in new[:k]], "verdict": verdict}


def integrity(state: dict) -> list[dict]:
    from .rules import validate
    top = state.get("top", [])
    checks = [
        {"cek": f"Library berisi tepat {TOP_N} game", "ok": len(top) == TOP_N},
        {"cek": "Tidak ada game ganda", "ok": len(set(top)) == len(top)},
        {"cek": "Semua game library ada di katalog Data Engineer", "ok": all(g in GAME_BY_ID for g in top)},
        {"cek": "Slot custom maksimal 1 game", "ok": state.get("multiverse") is None or isinstance(state["multiverse"], dict)},
        {"cek": "Game custom aktif lolos aturan kunci",
         "ok": all(validate(g)[0] for g in state.get("custom_games", {}).values() if g.get("status") == "multiverse")},
    ]
    if VALIDATION_REPORT.exists():
        v = json.loads(VALIDATION_REPORT.read_text())
        fail = [r["cek"] for r in v.get("results", []) if not r.get("lolos") and r.get("level") == "wajib"]
        checks.append({"cek": "Data Engineer: validasi data tanpa GAGAL", "ok": not fail})
    return checks


def update_ground_truth() -> dict:
    hist = load_history()
    prev = hist[-1]["top"] if hist else []
    state = library.refresh_library()
    sc = library.compute_scores().set_index("game_id")
    cmp = compare(prev, state["top"])
    bt = backtest()
    checks = integrity(state)
    report = json.loads(MODEL_REPORT.read_text()) if MODEL_REPORT.exists() else {}
    snap = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_week": str(sc["week_start"].dropna().max()) if "week_start" in sc else None,
        "top": state["top"],
        "pred": {g: round(float(sc.loc[g, "pred"]), 2) for g in state["top"] if g in sc.index},
        "multiverse": state.get("multiverse"),
        "compare": cmp, "backtest": bt,
        "integrity_ok": all(c["ok"] for c in checks),
        "model": (report.get("signals", {}).get("wiki_log") or {}).get("best_model"),
    }
    hist.append(snap)
    GROUND_TRUTH_HISTORY.parent.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_HISTORY.write_text(json.dumps(hist[-100:], indent=2, default=str))
    GROUND_TRUTH_MD.write_text(render_md(state, sc, snap, checks, report, hist))
    return snap


def render_md(state, sc, snap, checks, report, hist) -> str:
    cg = state.get("custom_games", {})
    c, bt = snap["compare"], snap["backtest"]

    def f(v, fmt):
        return "-" if v is None or pd.isna(v) else format(v, fmt)
    L = ["# GROUND TRUTH: Library Game AI Game Generator", "",
         "> Di-generate otomatis oleh `core/ground_truth.py`. Jangan edit manual;",
         "> jalankan `python scripts/update_ground_truth.py` atau tombol **Update Ground Truth** di app.", "",
         f"- Diperbarui: **{snap['at']}**",
         f"- Minggu data terakhir: **{snap['data_week']}**",
         f"- Model tren dipakai: **{snap['model']}**",
         f"- Status Top-{TOP_K_STABLE}: **{c['verdict']}** (overlap {c['overlap']}/{TOP_K_STABLE} dengan versi "
         f"sebelumnya, Spearman urutan = {c['spearman']})",
         f"- Integritas: **{'LULUS' if snap['integrity_ok'] else 'GAGAL'}**", "",
         f"## 1. Library ({TOP_N} game, urut skor)", "",
         f"Skor = (1 - w) x [0,65 x tren + 0,35 x daya tarik] + w x request in-app, "
         f"w = {float(sc['w_req'].iloc[0]):.2f} (naik otomatis seiring request in-app).", "",
         "| # | Game | Skor | Wikipedia views/minggu | Momentum Wikipedia (prediksi) | Google Trends ID | Prediksi rating BGG | Request 28 hari |",
         "|---|---|---|---|---|---|---|---|"]
    for i, gid in enumerate(state["top"], 1):
        g = get_game(gid, cg) or {"name": gid}
        r = sc.loc[gid] if gid in sc.index else None
        if r is None:
            L.append(f"| {i} | {g['name']} | - | - | - | - | - | - |")
            continue
        L.append(f"| {i} | {g['name']} (`{gid}`) | {f(r['pred'], '.1f')} | {f(r['wiki_views'], ',.0f')} | "
                 f"{f(r['wiki_momentum'], '+.3f')} | {f(r['gtrends'], '.1f')} | {f(r['appeal_pred'], '.2f')} | "
                 f"{int(r['req_28d'])} |")
    mv = state.get("multiverse")
    L += ["", "## 2. Slot game custom (ke-6)", "",
          f"Game buatan GenAI masuk slot ini dengan skor awal dari model daya tarik (cold start). Slot dikosongkan "
          f"kalau setelah {MULTIVERSE_GRACE_DAYS} hari request < {MULTIVERSE_MIN_REQUESTS}.", ""]
    L.append(f"- **{mv['name']}** (`{mv['id']}`): {mv.get('requests', 0)} request, skor {mv.get('pred', 0)}, "
             f"umur {mv.get('age_days', 0)} hari" if mv else "- (kosong)")
    if state.get("queue"):
        L.append(f"- Antrian: {', '.join(cg[q]['name'] for q in state['queue'] if q in cg)}")
    L += ["", "## 3. Validasi", "",
          f"**a. Perubahan Top-{TOP_K_STABLE} vs snapshot sebelumnya:** masuk = {c['masuk'] or '-'}, keluar = {c['keluar'] or '-'}.", ""]
    if bt.get("weeks"):
        L += [f"**b. Backtest ranking di periode test** ({bt['period'][0]} s/d {bt['period'][1]}, {bt['weeks']} minggu): "
              f"Precision@3 rata-rata **{bt['precision_at_3']:.2f}** (baseline naif {bt['precision_at_3_naive']:.2f}, acak 0,60), "
              f"Spearman **{bt['spearman']:+.2f}** (naif {bt['spearman_naive']:+.2f}).", ""]
    L += ["**c. Cek integritas:**", ""] + [f"- [{'x' if x['ok'] else ' '}] {x['cek']}" for x in checks]
    L += ["", "## 4. Aturan kunci game custom", "",
          f"- Jumlah aturan main: {KEY_RULES['min_rules']}-{KEY_RULES['max_rules']}",
          f"- Peran wajib: {', '.join(KEY_RULES['required_roles'])}",
          "- Game dasar: salah satu dari 5 game library (engine web yang sudah ada, AI tidak menulis kode)",
          f"- Pemain: {KEY_RULES['min_players']}-{KEY_RULES['max_players']}",
          f"- Ronde: {KEY_RULES['min_rounds']}-{KEY_RULES['max_rounds']}, "
          f"{KEY_RULES['min_seconds_per_round']}-{KEY_RULES['max_seconds_per_round']} detik/ronde",
          f"- Total sesi maks {KEY_RULES['max_session_minutes']} menit"]
    for sig, rep in (report.get("signals") or {}).items():
        L += ["", f"## 5. Model tren: {rep['label']} (dipakai: {rep['best_model']})", "",
              "| Model | MAE valid | MAE test | Akurasi arah test | ROC-AUC test |", "|---|---|---|---|---|"]
        L += [f"| {r['model']} | {r['valid_mae']} | {r['test_mae']} | {r['test_direction_acc']} | {r['test_roc_auc']} |"
              for r in rep["results"]]
    L += ["", "## Sumber data (folder `data_engineering/`)", "",
          "- Wikipedia Pageviews API, artikel per game: `data_engineering/catalog/sources.json`",
          "- Google Trends Indonesia (pytrends), 1 keyword per game, anchor `kahoot`",
          "- BoardGameGeek via TidyTuesday 2022-01-25 (4.312 game party) untuk model daya tarik",
          "- Log request in-app (mulai dari nol, disimpan di branch `data`)"]
    L += ["", "## 6. Riwayat update", "", "| Waktu | Verdict | Overlap Top-3 | Backtest P@3 | Slot custom |",
          "|---|---|---|---|---|"]
    for h in hist[-10:][::-1]:
        L.append(f"| {h['at']} | {h['compare']['verdict']} | {h['compare']['overlap']} | "
                 f"{(h.get('backtest') or {}).get('precision_at_3', '-')} | {(h.get('multiverse') or {}).get('name', '-')} |")
    if state.get("archive"):
        L += ["", "## 7. Arsip", ""]
        for a in state["archive"][-10:]:
            L.append(f"- {a['at']}: {(get_game(a['id'], cg) or {'name': a['id']})['name']} ({a['reason']})")
    return "\n".join(L) + "\n"
