"""Boss Your Friends: Scrapyard Lounge v5, an OPTIONAL carnival-coloured take on the lobby loop (v4 request, music
check 2026-12-14). Same song, tempo, length and loop as musicLobby (the user likes it); only the colours that point at
the old scrapyard swap for the new carnival sky dock: the chip lead's pass goes to a button accordion (boardwalk),
the anvil pings become glockenspiel pings, the four-bar scrap clank becomes a xylophone ding. Everything else is the
v1 render. A/B it against musicLobby.ogg; v1 stays the shipped pick unless the user prefers this.
Usage: python tools/byf_lobby_v5.py
"""
import json
import sys
from pathlib import Path

sys.argv = sys.argv[:1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import boss_your_friends_music as B  # noqa: E402

bpm, beats, parts, desc = B.lounge()
new = []
for inst, notes, gain in parts:
    if inst == "synth:chip_pulse":
        new.append(("sfz:accordion", [(b, l * 0.9, p - 12, v) for b, l, p, v in notes], -10))
    elif inst is B.anvil:
        new.append(("sfz:glockenspiel", notes, -15))
    elif inst is B.clank:
        new.append(("sfz:xylophone", [(b, l, 84, v) for b, l, p, v in notes], -14))
    else:
        new.append((inst, notes, gain))
y = B.render_loop(new, bpm, beats)
out = B.OUT / "musicLobby_v5.ogg"
tmp = B.OUT / ".musicLobby_v5.tmp.ogg"
B.write_audio(y, tmp)
tmp.replace(out)
B.C.midi(new, bpm, 4, B.OUT / "musicLobby_v5.mid")
_, pk, jump = B.C.check(y, True)
row = {"name": "musicLobby_v5", "title": "Scrapyard Lounge (carnival colour, optional)", "kind": "music", "bpm": bpm,
       "seconds": round(y.shape[1] / B.SR, 3), "samples": int(y.shape[1]), "loop": True, "loop_jump": jump,
       "loop_jump_ogg": B.ogg_jump(out), "lufs": round(float(B.loudness(y)), 1), "peak_db": pk,
       "desc": "v1 with accordion for the chip pass, glockenspiel pings for the anvils, a xylophone ding for the clank"}
(B.OUT / "musicLobby_v5.json").write_text(json.dumps(row, indent=1, default=float))
print(row)
