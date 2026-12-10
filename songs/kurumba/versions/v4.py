"""kurumba v4: intimate arrangement. Sa = A; phrases P1-P16 from analysis/phrases.json.

Tanpura (synth) + slow strings + piano (first half) -> nylon guitar (second half) + a bowed violin figure in the
one real rest. v4 = v3 with the strings flattened and pulled back (especially 21-36 s), the whole backing further
behind the voice, and the sitar figure moved to violin. See arrangement/v4/plan.md.
"""

# ---- per-layer sound and mix settings (dict order = MIDI track order; see bgm/render.py for the keys)
# v4: v3 swelled 66 -> 96 at the P6-P7 climax (~+6.5 dB); now only a gentle lift, the P8 descent (where the
# voice is low and soft) is held down, and the strings come forward only after the voice ends.
EXPR_PAD = [(0, 0), (0.2, 0), (1.8, 64), (20.3, 62), (22.5, 68), (27.5, 72), (30.3, 60), (33.0, 54), (36.4, 52),
            (37.0, 40), (38.1, 58), (43.5, 60), (48.7, 62), (53.7, 64), (59.4, 66), (60.6, 80), (62.0, 64),
            (63.4, 30), (64.2, 0)]

# violin: the same three notes in the rest (36.87-38.36 s), Re -> Sa -> komal Ni (B3 A3 G3), now bowed legato
# (each note overlaps the next by 40 ms so the bow never stops), stopping just below the Sa on which the voice
# re-enters. Starts 20 ms earlier than the sitar did because a bowed attack speaks more slowly.
SOLO = [(36.90, 0.40, 59, 72), (37.26, 0.40, 57, 68), (37.62, 0.70, 55, 64)]


def solo_meend(t):
    """Notes after the first slide down into pitch from 30 c above over 90 ms (a light finger slide)."""
    c = 0.0
    for k, (s, d, n, v) in enumerate(SOLO):
        if k > 0 and s <= t < s + 0.09:
            c += 30 * (1 - (t - s) / 0.09)
    return c


INSTRUMENTS = {
    # v4: every backing layer further behind the voice; a wider 1-4 kHz presence dip on the strings
    "tanpura": dict(kind="tanpura", program=104, pan=64, sa_note=45, string_pan={40: -0.35, 45: 0.1, 33: 0.3},
                    jawari=2.5, target=-22.5, send=0.18),
    "pad": dict(program=49, pan=64, expression=EXPR_PAD, eq=[(1200, -2.0, 0.9), (2800, -4.0, 0.8)], target=-17.5,
                send=0.30),
    "piano": dict(program=0, pan=52, eq=[(2500, -2.0, 1.0), (4500, -3.0, 0.7)], target=-16.5, send=0.26),
    "guitar": dict(program=24, pan=76, eq=[(2500, -3.0, 1.0)], target=-14.5, send=0.20),
    "violin": dict(program=40, pan=58, highpass=150, bend_step=0.01, bend_extra=solo_meend, target=-12.5, send=0.30,
                   eq=[(3000, -2.0, 1.0)],
                   # the bow swells in, holds, then the last note fades smoothly before the voice re-enters
                   expression=[(0, 70), (36.90, 70), (37.05, 108), (37.66, 108), (37.80, 92), (37.95, 70),
                               (38.08, 48), (38.18, 26), (38.25, 0), (38.5, 0)]),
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

    # ---- violin in the rest (bowed legato)
    for t, d, n, v in SOLO:
        a.note("violin", t, d, n, v, "bowed+meend")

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
