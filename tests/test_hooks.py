"""Hook sketches: well-formed, repeating motif, resolving ending, reproducible."""

from mouthmixer.studio import hooks as H
from mouthmixer.studio import refkit as K


def test_hooks_are_well_formed_and_repeat_their_motif():
    plan = K.Plan(95, 10, "minor", [("Hook", "verse", 8, 2)], {"verse": ["Bbm7"] * 4})
    for seed in range(20):
        h = H.make(seed)
        bars = h["text"].split(" | ")
        assert len(bars) == 8 and all(len(b.split()) == 16 for b in bars)
        assert bars[0] == bars[2] == bars[4] == bars[6]  # the motif comes back
        notes = K.melody(plan, 0, h["text"], base=60, grid=0.25)
        assert notes and (notes[-1][2] - 58) % 12 == 0  # ends on the tonic (Bb)
        assert H.make(seed) == h
