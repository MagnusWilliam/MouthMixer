"""Boss Your Friends sound effects v5: the LevelUp sting, 3 options (A-C), ~0.6 s (HQ job 06c, user 2026-12-15 "Real sting now").

A bright rising "you got stronger" sting in the v1 set's voice: recorded, struck, hand-made, mechanical-carnival. No chiptune
blip, no glossy synth riser (user 12-14: "digital/mismatched SFX = AI tell"). Every sound is a recording (VCSL / VSCO 2 CE,
CC0 1.0); only the arrangement, pitch steps and levelling are ours.
  A  xylophone run up + glockenspiel top note, woodblock tick under the first note
  B  marimba "da-DING": a low marimba note, then a bright glock + hand-chime octave up with an anvil clank, ratchet climb under
  C  agogo-bell hops (varispeed up a pentatonic) landing on a glock + tubular-bell top, claps pop on the last note
Level: the 'IMPACT' tier of the v1 mix (-19 LUFS-M max, mix_tiers.json; ReviveUp, the sound it stands in for, sits there).
Output: listening/boss-your-friends-sfx-v5-levelup/ (git-ignored): options/LevelUp_<A-C>_<n>.ogg, options.json, index.html, STATUS.md
Usage: python tools/byf_sfx_v5_levelup.py
"""
import html as H
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byf_sfx as B  # noqa: E402
import byf_sfx_spec as SP  # noqa: E402
from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = B.SR
TARGET = -19.0  # IMPACT tier, LUFS-M max
OUT = B.ROOT / "listening" / "boss-your-friends-sfx-v5-levelup"
OPT = OUT / "options"
B.LIB["marimba"] = (B.ST + "Marimba", "*loud*.wav")
B.LIB["agogo"] = (B.ST + "Agogo Bells", "Agogo_High_v3*.wav")
B.LIB["hchime"] = (B.ST + "Hand Chimes", "sus_*.wav")
B.LIB["xylo_hard"] = (B.ST + "Xylophone/Hard Mallets", "*.wav")
B.LIB["tbells"] = (B.ST + "Tubular Bells 1", "*ff*.wav")
KEYS = [0, 2, -2]  # variants: root shifted by semitones (C, D, A# major-ish), so repeats are not identical


def n(name, midi, sec):
    return B.note(name, midi, sec)


def lvl_a(rng, v):
    r = 72 + KEYS[v % 3]  # C5
    steps = [0, 4, 7, 12]
    ev = [(n("xylo", r + s, 0.35), 0.0 + 0.06 * i, -3 + 1.0 * i) for i, s in enumerate(steps)]
    top = n("glock", r + 19, 0.5)
    tick = B.pitch(B.S("wood", rng, k=v), 1.4)
    tick = B.dec(tick, 0.03)
    y = B.mix(0.7, *ev, (top, 0.20, -3), (tick, 0.0, -7), (B.cut(B.S("tri", rng, k=v), 0.4), 0.2, -14))
    return B.verb(y, 0.3, 0.08)


def lvl_b(rng, v):
    r = 67 + KEYS[v % 3]  # G4
    low = n("marimba", r, 0.35)
    hi = n("glock", r + 12, 0.5)
    chime = n("hchime", r + 19, 0.55)
    clank = B.dec(B.pitch(B.S("anvil", rng, k=v), 1.5), 0.04)
    rat = B.glide(B.S("ratchet_fast", rng, k=v)[: int(0.5 * SR)], 0.8, 2.2)
    rat = B.cut(rat * np.linspace(0.3, 1.0, len(rat)), 0.22, 0.05)
    y = B.mix(0.72, (low, 0.0, 0), (rat, 0.0, -9), (hi, 0.16, -1), (chime, 0.16, -8), (clank, 0.16, -13))
    return B.verb(y, 0.3, 0.08)


def lvl_c(rng, v):
    r = 64 + KEYS[v % 3]  # E4: pentatonic up by tape speed on the agogo
    ago = B.S("agogo", rng, k=0)
    hops = [(B.dec(B.cut(B.pitch(ago, 2 ** (s / 12)), 0.3, 0.2), 0.1), 0.065 * i, -2 + i * 0.5)
            for i, s in enumerate([0, 4, 7, 9])]
    top = n("glock", r + 24, 0.5)
    bell = B.dec(n("tbells", r + 12, 0.6), 0.25)
    pop = B.dec(B.pitch(B.S("claps", rng, k=v), 1.6), 0.05)
    y = B.mix(0.75, *hops, (top, 0.26, -2), (bell, 0.26, -8), (pop, 0.26, -10))
    return B.verb(y, 0.3, 0.08)


OPTS = {
    "A": (lvl_a, "xylophone run up (C E G C) landing on a glockenspiel top note; woodblock tick under the first note"),
    "B": (lvl_b, "marimba low note then 'DING': glockenspiel + hand chime an octave and a fifth up, anvil clank, short ratchet climb underneath"),
    "C": (lvl_c, "agogo bells hopping up a pentatonic by tape speed, landing on glockenspiel + tubular bell; claps pop on the last"),
}
SRC_LICENCE = "VCSL + VSCO 2 CE samples: CC0 1.0 (Versilian Studios); arrangement + levelling: original (mouthmixer tools/byf_sfx_v5_levelup.py)"


def render():
    OPT.mkdir(parents=True, exist_ok=True)
    db = {}
    for L, (fn, what) in OPTS.items():
        B.USED.clear()
        raws = [fn(np.random.default_rng(5000 + 17 * v + ord(L)), v) for v in range(3)]
        reach = [B.lufs_m_max(B.finish(r, TARGET, 6.0)) for r in raws]
        eff = min(TARGET, min(reach) + 0.3)
        rows = []
        for v, raw in enumerate(raws):
            y = B.finish(raw, eff, 6.0)
            name = f"LevelUp_{L}_{v + 1}"
            write_audio(y[None], OPT / f"{name}.ogg")
            m = B.measure(y, 300)
            sp, _ = SP.check(y.astype(np.float64))
            rows.append({"file": f"{name}.ogg", "seconds": round(len(y) / SR, 2),
                         "lufs_m_max": round(float(B.lufs_m_max(y)), 1), "peak_db": round(float(20 * np.log10(np.abs(y).max())), 1),
                         "centroid_hz": round(float(m.get("centroid_hz", 0))),
                         "spec_pitch_st_per_s": round(float(sp.get("pitch", 0)), 1)})
        db[L] = {"what": what, "level_used": round(eff, 1), "variants": rows, "sources": sorted(B.USED)}
        print(L, "level", round(eff, 1), [(r["seconds"], r["lufs_m_max"], r["peak_db"], r["spec_pitch_st_per_s"]) for r in rows], flush=True)
    (OUT / "options.json").write_text(json.dumps(db, indent=1))
    return db


def page(db):
    cells = []
    for L, o in db.items():
        seq = [[f"options/{r['file']}", 400] for r in o["variants"]]
        cells.append(f"<div class=opt><button onclick=\"playSeq({H.escape(json.dumps(seq))}, this)\">&#9654; {L}</button>"
                     f"<div class=w2>{H.escape(o['what'])}</div></div>")
    radios = " ".join(f'<label><input type=radio name=LevelUp value={v}> {v}</label>' for v in OPTS) + \
        ' <label><input type=radio name=LevelUp value=none> none</label>'
    out = f"""<!doctype html><meta charset=utf-8><title>BYF LevelUp sting: pick A/B/C</title>
<style>body{{font:15px system-ui;max-width:760px;margin:24px auto;padding:0 12px}}.row{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}}
.opt button{{font-size:16px;width:100%}}.w2{{font-size:12px;color:#444;margin-top:3px}}.note{{width:100%;margin-top:4px}}</style>
<h1>Boss Your Friends: level-up sting</h1>
<p>Each button plays 3 takes of the same sting (a little different in key). ~0.6 s, headphones, game volume.
Wanted: bright, rising, "you got stronger", hand-made carnival, not a digital blip.</p>
<div class=row>{''.join(cells)}</div>
<p>Pick: {radios}<input class=note placeholder="note (optional)"></p>
<p><button onclick=copyNotes()>copy my pick</button> <span id=done></span></p>
<script>
let busy=false;
async function playSeq(items, btn){{ if(busy) return; busy=true; btn.disabled=true;
 for(const [f,gap] of items){{ const a=new Audio(f); await new Promise(r=>{{a.onended=r;a.onerror=r;a.play().catch(r);}});
  await new Promise(r=>setTimeout(r,gap)); }} busy=false; btn.disabled=false; }}
function copyNotes(){{ const c=document.querySelector('input[type=radio]:checked'); const n=document.querySelector('.note');
 navigator.clipboard.writeText('BYF LevelUp sting pick: '+(c?c.value:'-')+(n.value?' ('+n.value+')':'')).then(()=>document.getElementById('done').textContent='copied'); }}
</script>"""
    (OUT / "index.html").write_text(out, encoding="utf-8")


def status(db):
    lines = ["# BYF LevelUp sting v5: ready to listen", "", f"Page: {OUT / 'index.html'}",
             f"Level: every option measured to {TARGET} LUFS-M max (IMPACT tier of assets/audio/mix_tiers.json, same as ReviveUp).",
             "Files: options/LevelUp_<A-C>_<1-3>.ogg (3 takes per option, root shifted C / D / A#).", "", "## One line per option"]
    for L, o in db.items():
        v = o["variants"]
        lines.append(f"- {L}: {o['what']}. {v[0]['seconds']}-{max(r['seconds'] for r in v)} s, "
                     f"LUFS-M max {min(r['lufs_m_max'] for r in v)} to {max(r['lufs_m_max'] for r in v)}, "
                     f"peak {max(r['peak_db'] for r in v)} dBFS.")
    lines += ["", "## Sources (all CC0 1.0, no attribution needed)"]
    for L, o in db.items():
        lines.append(f"- {L}: " + "; ".join(o["sources"]))
    lines += ["", "Licence: " + SRC_LICENCE + ".", "", "## Not done",
              "- Nobody has listened; checks are numbers only. Not uploaded, game repo untouched.",
              "- The pick still needs c46: upload as a private test asset, add a LevelUp key to SoundsV1 behind SfxV1."]
    (OUT / "STATUS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    d = render()
    page(d)
    status(d)
