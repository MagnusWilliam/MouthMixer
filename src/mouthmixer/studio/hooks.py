"""Hook sketches for the trial-and-error loop (the user, 2026-10-17: "try a bunch of different attempts, then I'll give a
short take on what I like and don't, and that should help you learn").

A hook is built the way catchy hooks usually are, so a keep/drop note says something about *which* choice worked:
- a one-bar motif (a syncopated rhythm and a contour of scale steps, mostly steps with an occasional leap, starting on
  a chord tone);
- bar 2 answers it: the motif moved up or down a step (a sequence), or the same rhythm with a new contour;
- bar 3 repeats the motif exactly (repetition is what sticks);
- bar 4 lands: a cadence rhythm ending on a long chord tone;
- bars 5-8 repeat the phrase with a different, resolving ending (on the tonic).
Every choice is recorded in the sketch's `traits`, so the user's verdicts can be read back against them.
"""

from __future__ import annotations

import numpy as np

# one-bar rhythms (16 steps): x = a note starts, - = it holds, . = rest
MOTIF_RHYTHMS = {
    "push": "x.x.x..x-.x.x...", "long-short": "x--.x.x.x--.x...", "offbeat": "..x.x.x-x.x.x--.",
    "stab": "x.xx.x..x--.....", "triplet-feel": "x--x--x-x-x.x...", "pickup": ".x.x.x-xx--.....",
    "call": "x..x..x.x.x.x--.", "glide": "x-x-x--.x.x.x...", "sparse": "x-----x.x-------", "busy": "xxx.x.xxx.x.x.x.",
}
CADENCES = {"held": "x--.x--.x-------", "short-long": "x.x.x---x-------", "late": "x---x---..x-----"}
STEP_P = {0: 0.12, 1: 0.22, -1: 0.26, 2: 0.13, -2: 0.13, 3: 0.05, -3: 0.05, 4: 0.02, -4: 0.02}


def _tok(i: int) -> str:
    """Scale index (0 = the tonic) to a refkit melody token."""
    deg, octv = i % 7 + 1, i // 7
    return str(deg) + ("'" * octv if octv > 0 else "," * -octv)


def _bar(rhythm: str, pitches: list[int]) -> str:
    out, k = [], 0
    for c in rhythm:
        if c == "x":
            out.append(_tok(pitches[min(k, len(pitches) - 1)]))
            k += 1
        else:
            out.append(c)
    return " ".join(out)


def _contour(rng, n: int, start: int, lo: int = -2, hi: int = 9) -> list[int]:
    steps, probs = zip(*STEP_P.items())
    out = [start]
    for _ in range(n - 1):
        nxt = out[-1] + int(rng.choice(steps, p=np.array(probs) / sum(probs)))
        out.append(int(np.clip(nxt, lo, hi)))
    return out


def make(seed: int) -> dict:
    """One 8-bar hook: {"text": refkit melody text, "traits": the choices made}."""
    rng = np.random.default_rng(seed)
    rname = list(MOTIF_RHYTHMS)[int(rng.integers(len(MOTIF_RHYTHMS)))]
    r = MOTIF_RHYTHMS[rname]
    n = r.count("x")
    start = int(rng.choice([0, 2, 4, 7]))  # a chord tone: the tonic, 3rd, 5th or the octave
    motif = _contour(rng, n, start)
    answer_kind = str(rng.choice(["sequence up", "sequence down", "new contour"]))
    if answer_kind == "sequence up":
        answer = [p + 1 for p in motif]
    elif answer_kind == "sequence down":
        answer = [p - 1 for p in motif]
    else:
        answer = _contour(rng, n, motif[-1])
    cname = list(CADENCES)[int(rng.integers(len(CADENCES)))]
    c = CADENCES[cname]
    m = c.count("x")
    land1 = _contour(rng, m - 1, motif[-1]) + [int(rng.choice([4, 2]))]  # first phrase lands on the 5th or 3rd
    land2 = _contour(rng, m - 1, motif[-1]) + [int(rng.choice([0, 7]))]  # the second resolves to the tonic
    bars = [_bar(r, motif), _bar(r, answer), _bar(r, motif), _bar(c, land1),
            _bar(r, motif), _bar(r, answer), _bar(r, motif), _bar(c, land2)]
    leaps = sum(1 for a, b in zip(motif, motif[1:]) if abs(b - a) >= 3)
    return {"text": " | ".join(bars), "traits": {"rhythm": rname, "notes per bar": n, "answer": answer_kind,
                                                  "cadence": cname, "range (steps)": max(motif) - min(motif),
                                                  "leaps": leaps, "starts on": _tok(start)}}
