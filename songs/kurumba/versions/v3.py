"""kurumba v3: intimate arrangement. Sa = A; phrases P1-P16 from analysis/phrases.json.

Tanpura (synth) + slow strings + piano (first half) -> nylon guitar (second half) + a sitar figure in the one
real rest. See arrangement/v3/plan.md for the musical reasoning and the feedback history (v1 -> v2 -> v3).
"""

# ---- per-layer sound and mix settings (dict order = MIDI track order; see bgm/render.py for the keys)
EXPR_PAD = [(0, 0), (0.2, 0), (1.8, 66), (20.3, 66), (22.5, 84), (27.5, 96), (30.3, 72), (36.4, 66), (37.0, 42),
            (38.1, 64), (43.5, 68), (48.7, 74), (53.7, 82), (59.4, 84), (60.6, 86), (62.0, 66),
            (63.4, 30), (64.2, 0)]  # strings swell to the P6-P7 climax, dip in the rest, carry and fade the ending

# sitar: three plucked notes in the rest (36.87-38.36 s), descending from the last sung note
# Re -> Sa -> komal Ni (B3 A3 G3), stopping just below the Sa on which the voice re-enters.
SOLO = [(36.92, 0.36, 59, 60), (37.28, 0.34, 57, 56), (37.62, 0.66, 55, 52)]


def solo_meend(t):
    """Notes after the first slide down into pitch from 40 c above over 110 ms."""
    c = 0.0
    for k, (s, d, n, v) in enumerate(SOLO):
        if k > 0 and s <= t < s + 0.11:
            c += 40 * (1 - (t - s) / 0.11)
    return c


INSTRUMENTS = {
    "tanpura": dict(kind="tanpura", program=104, pan=64, sa_note=45, string_pan={40: -0.35, 45: 0.1, 33: 0.3},
                    jawari=2.5, target=-21.0, send=0.18),
    "pad": dict(program=49, pan=64, expression=EXPR_PAD, eq=[(2500, -2.0, 1.0)], target=-14.0, send=0.30),
    "piano": dict(program=0, pan=52, eq=[(2500, -2.0, 1.0), (4500, -3.0, 0.7)], target=-15.0, send=0.26),
    "guitar": dict(program=24, pan=76, eq=[(2500, -2.0, 1.0)], target=-12.9, send=0.20),
    "sitar": dict(program=104, pan=56, highpass=90, bend_step=0.01, bend_extra=solo_meend, target=-12.0, send=0.26,
                  # the last note fades smoothly (roughly even in dB) instead of a hard damp
                  expression=[(0, 110), (37.66, 110), (37.80, 92), (37.95, 70), (38.08, 48), (38.18, 26), (38.25, 0), (38.5, 0)]),
}

# ---- voicings
PAD = dict(A5=[45, 64, 69], A=[45, 64, 69, 73], G=[43, 67, 71, 74], Em=[40, 67, 71, 76], E5=[40, 71, 76],
           G5=[43, 67, 74], Afin=[45, 64, 69])
PIANO_LOW = dict(A=[45, 52], G=[43, 50], E=[40, 47])
GV = dict(A5=[45, 52, 57, 64], A=[45, 52, 57, 61, 64], G=[43, 50, 55, 59, 62], Aup=[57, 61, 64], A5up=[57, 64, 69])
PAIRS = [(9, 10), (11, 12), (13, 14), (15, 16)]  # question / answer phrases of the second half


def arrange(a, perf, song):
    P, VOX, TOTAL = perf.P, a.vox_len, a.total
    hum = a.hum

    # ---- pad: chords change ~0.3 s before phrase starts / landings (strings swell slowly)
    seg = [
        (0.20, P[2]["land"] - 0.4, "A5"),
        (P[2]["land"] - 0.4, P[4]["start"] - 0.3, "A"),
        (P[4]["start"] - 0.3, P[5]["start"] - 0.3, "A5"),
        (P[5]["start"] - 0.3, P[6]["start"] - 0.35, "A"),
        (P[6]["start"] - 0.35, P[7]["start"] - 0.3, "G"),      # P6 climbs around komal Ni
        (P[7]["start"] - 0.3, P[8]["start"] - 0.3, "Em"),      # P7 peak (no D: the voice touches C#4)
        (P[8]["start"] - 0.3, P[8]["land"] - 0.3, "A5"),
        (P[8]["land"] - 0.3, P[9]["start"] - 0.25, "E5"),      # Pa pedal under the hanging low Re
    ]
    for q, ans in PAIRS:
        seg += [
            (P[q]["start"] - 0.25, P[q]["land"] - 0.3, "A5"),
            (P[q]["land"] - 0.3, P[ans]["start"] - 0.25, "G5"),
            (P[ans]["start"] - 0.25, (P[ans + 1]["start"] - 0.25) if ans < 16 else VOX + 0.05, "A" if ans == 14 else "A5"),
        ]
    seg.append((VOX + 0.05, TOTAL - 0.6, "Afin"))
    a.held_chords("pad", seg, PAD)
    # ending: over the held A chord the top voice moves P -> G (E5 -> C#5) and everything fades
    for s, e, n, v in [(VOX + 0.05, 61.35, 76, 44), (61.15, TOTAL - 0.35, 73, 42)]:
        a.note("pad", s, e - s, n, v, "legato")

    # ---- piano (first half): soft low dyads at some phrase starts, rolled chords on Ga landings, gap answers
    a.note("piano", hum(P[1]["start"]), 3.2, 45, 34); a.note("piano", hum(P[1]["start"]) + 0.015, 3.2, 52, 29)
    a.note("piano", hum(P[1]["end"] + 0.06), 1.6, 76, 25, "answer")          # E5 in the gap
    a.roll("piano", hum(P[2]["land"]), [45, 52, 61], 30, 2.6)                # Ga landing: A E C#
    a.note("piano", hum(P[3]["end"] + 0.08), 1.4, 73, 22, "answer")          # C#5 in the gap
    for n, v in zip(PIANO_LOW["A"], (31, 27)):
        a.note("piano", hum(P[4]["start"]) + (0.015 if n == 52 else 0), 3.5, n, v)
    a.note("piano", hum(P[4]["end"] + 0.05), 1.3, 76, 24, "answer")
    a.roll("piano", hum(P[5]["land"]), [45, 52, 61], 28, 2.4)
    for n, v in zip(PIANO_LOW["G"], (31, 27)):
        a.note("piano", hum(P[6]["start"]) + (0.015 if n == 50 else 0), 3.8, n, v)
    a.note("piano", hum(P[6]["end"] + 0.06), 1.4, 74, 24, "answer")          # D5 (m) in the gap
    for n, v in zip(PIANO_LOW["E"], (34, 29)):
        a.note("piano", hum(P[7]["start"]) + (0.015 if n == 47 else 0), 3.8, n, v)
    for n, v in zip(PIANO_LOW["A"], (34, 29)):
        a.note("piano", hum(P[8]["start"]) + (0.015 if n == 52 else 0), 3.6, n, v)
    a.roll("piano", hum(P[8]["land"]), [40, 47], 28, 2.4)                    # Pa pedal under hanging Re

    # ---- sitar in the rest
    for t, d, n, v in SOLO:
        a.note("sitar", t, d, n, v, "pluck+meend")

    # ---- guitar (second half): strums at phrase start and landing / midpoint
    for q, ans in PAIRS:
        late = q >= 13  # last two pairs: the guitar steps back
        lift = -13 if late else 0  # keeps velocities below the soundfont's brighter layer (~40)
        sp = 0.034 if late else 0.018  # slower rolled strum = softer attack
        top = slice(None, -1) if late else slice(None)  # drop the bright top string, which sits on the voice
        a.strum("guitar", P[q]["start"], GV["A5"][top], 52 + lift, P[q]["land"] - P[q]["start"] + 0.2, spread=sp)
        a.strum("guitar", P[q]["land"], GV["G"][top], 46 + lift, P[ans]["start"] - P[q]["land"] + 0.15, spread=sp)
        ach = "A" if ans == 14 else "A5"
        mid = P[ans]["start"] + 0.5 * P[ans]["dur"]
        if late:  # one soft rolled chord per answer phrase, left to ring
            a.strum("guitar", P[ans]["start"], GV[ach][top], 50 + lift, P[ans]["dur"] + 0.4, spread=sp)
        else:
            a.strum("guitar", P[ans]["start"], GV[ach], 50 + lift, mid - P[ans]["start"] + 0.2)
            a.strum("guitar", mid, GV["Aup"] if ach == "A" else GV["A5up"], 38 + lift, P[ans]["end"] - mid + 0.4, spread=0.022)
    a.strum("guitar", VOX + 0.03, GV["A"] + [69], 40, 4.6, spread=0.034)  # final slow strum; the strings lead the ending

    # ---- tanpura: P. S S S. (lower Pa, two Sa, kharaj Sa), free cycle ~3.6 s
    a.tanpura_pattern([(40, 0.80), (45, 0.80), (45, 0.80), (33, 1.20)], vel=lambda n: 70 if n == 33 else 64)
