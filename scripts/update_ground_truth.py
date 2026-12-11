"""Regenerate docs/GROUND_TRUTH.md dan cek apakah urutan library (Top-3) masih sama.

Jalankan: python scripts/update_ground_truth.py
Exit code 0 = integritas lulus (verdict STABIL/BERUBAH/BASELINE hanya informasi).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.ground_truth import update_ground_truth  # noqa: E402

if __name__ == "__main__":
    snap = update_ground_truth()
    c, bt = snap["compare"], snap["backtest"]
    print(f"Urutan: {' > '.join(snap['top'])}")
    print(f"Verdict Top-3: {c['verdict']} | overlap {c['overlap']}/3 | Spearman {c['spearman']}")
    if bt.get("weeks"):
        print(f"Backtest test ({bt['weeks']} minggu): P@3 {bt['precision_at_3']:.2f} (naif {bt['precision_at_3_naive']:.2f}, "
              f"acak 0.60) | Spearman {bt['spearman']:+.2f} (naif {bt['spearman_naive']:+.2f})")
    print(f"Integritas: {snap['integrity_ok']}")
    sys.exit(0 if snap["integrity_ok"] else 1)
