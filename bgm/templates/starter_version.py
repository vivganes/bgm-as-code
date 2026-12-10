"""Starter arrangement (generic first draft): tanpura on Sa + Pa, and slow strings holding an open Sa-Pa
that breathes with the phrases. It is a starting point, not an arrangement: listen, read analysis/phrases.txt,
then make it bespoke (chords from the phrase landings, answers in the rests, piano/guitar, ...).
See songs/kurumba/versions/v3.py for a complete example.
"""
def _sa(song):
    sa = 36 + song.tonic_pc  # Sa in the 2nd octave
    return sa + 12 if sa < 43 else sa


# Levels follow the project's voice-first rule (CLAUDE.md): targets are LU relative to the vocal, the strings
# carry a 1-4 kHz presence dip, and swells stay gentle. Starting points from kurumba v4: tanpura -22.5,
# strings -17.5, piano -16.5, guitar -14.5, a solo answer in a rest -12.5.
INSTRUMENTS = {
    "tanpura": dict(kind="tanpura", program=104, pan=64, sa_note=None, jawari=2.5, target=-22.5, send=0.18),
    "pad": dict(program=49, pan=64, eq=[(1200, -2.0, 0.9), (2800, -4.0, 0.8)], target=-17.5, send=0.30,
                expression=None),
}


def arrange(a, perf, song):
    sa = _sa(song)
    P, total = perf.P, a.total
    # tanpura strings: lower Pa, Sa, Sa, kharaj (low) Sa
    INSTRUMENTS["tanpura"].update(sa_note=sa, string_pan={sa - 5: -0.35, sa: 0.1, sa - 12: 0.3})
    a.tanpura_pattern([(sa - 5, 0.80), (sa, 0.80), (sa, 0.80), (sa - 12, 1.20)], vel=lambda n: 70 if n == sa - 12 else 64)

    # pad: low Sa + Pa and Sa above the voice, held throughout; louder inside phrases, dips in long rests
    a.held_chords("pad", [(0.2, total - 0.6, "S5")], {"S5": [sa, sa + 19, sa + 24]})
    expr = [(0, 0), (0.2, 0), (min(P[1]["start"], 2.0), 66)]
    for k in sorted(P):
        expr += [(P[k]["start"], 64), (P[k]["end"], 64)]
        if k + 1 in P and P[k + 1]["start"] - P[k]["end"] > 1.0:  # a real rest
            mid = (P[k]["end"] + P[k + 1]["start"]) / 2
            expr += [(mid, 50)]
    expr += [(a.vox_len + 1.0, 72)  # the strings may come forward only once the voice is done, (total - 0.3, 0)]
    INSTRUMENTS["pad"]["expression"] = sorted(expr)
