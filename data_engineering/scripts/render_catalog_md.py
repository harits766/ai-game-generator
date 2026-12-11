"""Render catalog/games_catalog.json -> catalog/GAME_CATALOG.md (versi enak dibaca)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
cat = json.loads((ROOT / "catalog" / "games_catalog.json").read_text(encoding="utf-8"))
yn = lambda b: "✅" if b else "—"
lines = ["# Katalog Game", "", f"{cat['n_games']} game. Sumber kebenaran: `games_catalog.json` (file ini di-generate, jangan diedit manual).", "",
         "| game_id | Nama | Kategori | Mekanik utama | Pemain (ideal) | Durasi | Setup | Pakai HP | Skor realtime | Kubu | Partisipasi |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
for g in cat["games"]:
    lines.append(f"| `{g['game_id']}` | {g['name']} | {g['category']} | {g['mechanic_primary']} | {g['players_min']}–{g['players_max']} ({g['players_ideal_min']}–{g['players_ideal_max']}) "
                 f"| {g['duration_min']} mnt | {g['setup_min']} mnt | {yn(g['needs_phone'])} | {yn(g['realtime_scoring'])} | {yn(g['team_based'])} | {g['participation_expected']:.2f} |")
lines += ["", "## Detail per game", ""]
for g in cat["games"]:
    lines += [f"### {g['name']} (`{g['game_id']}`)", "", g["description"], "",
              f"- Mekanik: {', '.join(g['mechanics'])}",
              f"- Properti: {', '.join(g['props']) if g['props'] else 'tidak ada'}",
              f"- Indoor/outdoor: {yn(g['indoor_ok'])} / {yn(g['outdoor_ok'])} · Intensitas fisik: {g['physical_intensity']} · Kedalaman obrolan: {g['conversation_depth']}",
              f"- Sumber konten: {g['content_source']} · Bisa diisi dari materi acara: {yn(g['customizable_from_material'])} · Dibantu AI: {yn(g['ai_assisted'])}"]
    if g["default_timers_s"]:
        lines.append("- Timer default (detik): " + ", ".join(f"{k} {v}" for k, v in g["default_timers_s"].items()))
    lines += ["", "Cara main:"] + [f"{i + 1}. {s}" for i, s in enumerate(g["how_to_play"])] + [""]
(ROOT / "catalog" / "GAME_CATALOG.md").write_text("\n".join(lines), encoding="utf-8")
print("GAME_CATALOG.md ok")
