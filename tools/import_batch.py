"""One import batch for the user (HQ v7, 2026-11-04): every new pipeline SFX file in one flat folder to drag into Roblox,
an import manifest (file -> inventory name -> game -> code slot) as CSV and JSON, and one listening page with the
sounds that most need the user's ears first. Reads the info.json that tools/pond_sfx.py and tools/candy_core_sfx.py
write; the file names carry the game's prefix (Pond..., Candy...), so every inventory name is unique.
Usage: python tools/import_batch.py [batch name]   (default listening/import-2026-11-04/)
"""
import csv
import html
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "listening"
NAME = sys.argv[1] if len(sys.argv) > 1 else "import-2026-11-04"
OUT = ROOT / NAME
SETS = [ROOT / "pond-patrol" / "sfx", ROOT / "candy-core" / "sfx", ROOT / "breakout-lab" / "sfx"]
# the riskiest synthesized sounds, listened to first
FIRST = {"CandyGiantYum": "the giant's synthesized \"mmm\": cute, or creepy?",
         "CandyCatapultLaunch": "the spoon's thwang: springy, or harsh and metallic?",
         "PondTongue_1": "the frog tongue thwip: cute, or gross? (_2 and _3 are variants)",
         "PondNetCatch_3": "the heaviest net catch: weighty and juicy enough?",
         "PondBonk_1": "the shell bonk: funny, or just odd?"}
WHERE = {"Pond Patrol": "src/client/Audio.luau (Audio.sounds): variants _1.._N go in one slot as `ids = { ... }`",
         "Candy Core": "src/client/Sfx.luau (DEFS): one id per key; new keys need a call (see the note)",
         "Breakout": "src/shared/Sounds.luau: the RankUp key (bl-feel-2, claude/bl-feel10), a one-line id swap"}


def rows():
    out = []
    for d in SETS:
        for r in json.loads((d / "info.json").read_text()):
            out.append({**r, "src": d})
    return out


def page(rs):
    def tr(r, why=""):
        f = html.escape(r["name"]) + ".ogg"
        extra = f'<br><b class="w">Listen for: {html.escape(why)}</b>' if why else ""
        return (f'<tr><td><b>{html.escape(r["name"])}</b>{extra}<br><span class="m">{html.escape(r["desc"])}</span></td>'
                f'<td>{html.escape(r["game"])}<br><code>{html.escape(r["slot"])}</code></td>'
                f'<td>{r["seconds"]} s{" loop" if r["loop"] else ""}<br><span class="m">{r["lufs"]} LUFS, peak '
                f'{r["peak_db"]}</span></td><td><audio controls preload="metadata" {"loop " if r["loop"] else ""}src="{f}">'
                f'</audio></td></tr>')
    by = {r["name"]: r for r in rs}
    first = "".join(tr(by[k], v) for k, v in FIRST.items())
    games = ""
    for g in ("Pond Patrol", "Candy Core", "Breakout"):
        games += (f'<h2>{g}</h2><p class="m">Slots: {html.escape(WHERE[g])}</p><table id="{g[:4]}">'
                  + "".join(tr(r) for r in rs if r["game"] == g) + "</table>")
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>SFX import batch</title>\n<style>:root{--bg:#f6f4ef;--fg:#1f1d1a;--line:#ddd6c9;--m:#6f685c;--w:#a2482a}'
            '@media (prefers-color-scheme:dark){:root{--bg:#151412;--fg:#ece8e1;--line:#36322c;--m:#a39b8e;--w:#e48b6a}}'
            'body{font:15px/1.5 system-ui;background:var(--bg);color:var(--fg);max-width:1000px;margin:24px auto;'
            'padding:0 16px}table{border-collapse:collapse;width:100%}td{border:1px solid var(--line);padding:8px;'
            'vertical-align:top}.m{color:var(--m);font-size:.9em}.w{color:var(--w);font-size:.9em}'
            'audio{width:240px;max-width:100%}code{font-size:.9em}@media (max-width:640px){td{display:block}}</style>\n'
            f'<h1>SFX import batch ({len(rs)} files)</h1><p class="m">Pond Patrol, Candy Core and Breakout\'s own sounds, replacing '
            'the Roblox stand-ins. Every .ogg in this folder is ready to upload; the inventory name is the file name. '
            '<code>manifest.csv</code> lists each file\'s game and code slot. Made by sound-lead in mouthmixer; all '
            'synthesized or from mouthmixer\'s free sample libraries (no Pixabay downloads).</p>'
            '<h2>Listen to these first</h2><table>' + first + '</table>' + games + '\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rs = rows()
    names = [r["name"] for r in rs]
    assert len(names) == len(set(names)), "duplicate inventory names"
    for r in rs:
        tmp = OUT / f".{r['name']}.tmp.ogg"
        shutil.copyfile(r["src"] / f"{r['name']}.ogg", tmp)
        os.replace(tmp, OUT / f"{r['name']}.ogg")
    cols = ["file", "inventory_name", "game", "slot", "seconds", "loop", "lufs", "peak_db", "description"]
    man = [{"file": r["name"] + ".ogg", "inventory_name": r["name"], "game": r["game"], "slot": r["slot"],
            "seconds": r["seconds"], "loop": r["loop"], "lufs": r["lufs"], "peak_db": r["peak_db"],
            "description": r["desc"]} for r in rs]
    with open(OUT / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(man)
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    (OUT / "index.html").write_text(page(rs), encoding="utf-8")
    print(len(rs), "files ->", OUT)
