"""Note events with explicit timing, and their conversion to MIDI with tuning-following pitch bends.

An arrangement version module (songs/<slug>/versions/vN.py) defines

    INSTRUMENTS = {name: spec, ...}     # see `bgm.render` for the spec keys
    def arrange(a: Arrangement, perf: Performance, song: Song): ...   # adds events with a.note/strum/roll/...

Events are dicts: inst, start (s), dur (s), note (MIDI), vel, art (articulation label).
All randomness goes through `a.rng` (seeded from song.toml), so renders are reproducible.
"""
import numpy as np
import pretty_midi as pm


class Arrangement:
    def __init__(self, rng, total, vox_len):
        self.rng = rng
        self.total = total
        self.vox_len = vox_len
        self.events = []

    # ---- primitives
    def hum(self, t, amt=0.010):
        """Small reproducible timing variation."""
        return t + float(self.rng.uniform(-amt, amt))

    def note(self, inst, t, dur, n, vel, art="normal"):
        vel = int(np.clip(vel + self.rng.integers(-3, 4), 1, 127))
        self.events.append(dict(inst=inst, start=max(0.0, t), dur=dur, note=int(n), vel=vel, art=art))

    def strum(self, inst, t, notes, vel, dur, spread=0.018, down=True, art="strum"):
        seq = notes if down else notes[::-1]
        for k, n in enumerate(seq):
            self.note(inst, self.hum(t, 0.004) + k * spread, dur - k * spread, n, vel - 2 * k, art)

    def roll(self, inst, t, notes, vel, dur, spread=0.06):
        for k, n in enumerate(notes):
            self.note(inst, t + k * spread, dur - k * spread, n, vel - 3 * k, "rolled")

    # ---- larger building blocks
    def held_chords(self, inst, segments, voicings, vel=lambda n: 50 if n < 50 else 46, overlap=0.25):
        """Sustained chords: segments = [(start, end, voicing_name)]. Pitches shared by consecutive chords are
        tied (re-striking the same pitch on one MIDI channel lets the old note-off cut the new note); other
        notes overlap by `overlap` s to crossfade."""
        active = {}
        for k, (s, e, v) in enumerate(segments):
            nxt = set(voicings[segments[k + 1][2]]) if k + 1 < len(segments) else set()
            for n in voicings[v]:
                active.setdefault(n, s)
                if n not in nxt:
                    start = active.pop(n)
                    self.note(inst, start, e + overlap - start, n, vel(n), "legato")

    def tanpura_pattern(self, cycle, inst="tanpura", start=0.05, stop_before_end=3.0, ring=5.0, vel=lambda n: 64):
        """Free (unmetered) tanpura plucks: cycle = [(midi_note, gap_s), ...], with ±2% gap and ±20 ms jitter."""
        t = start
        end = self.total - stop_before_end
        while t < end:
            for n, gap in cycle:
                if t >= end:
                    break
                self.note(inst, t + float(self.rng.uniform(-0.02, 0.02)), ring, n, vel(n), "pluck")
                t += gap * float(self.rng.uniform(0.98, 1.02))

    def of(self, inst):
        return [e for e in self.events if e["inst"] == inst]

    def write_csv(self, path):
        with open(path, "w") as fh:
            fh.write("instrument,start_s,dur_s,midi_note,note_name,velocity,articulation\n")
            for e in sorted(self.events, key=lambda e: (e["start"], e["inst"])):
                fh.write(f"{e['inst']},{e['start']:.3f},{e['dur']:.3f},{e['note']},{pm.note_number_to_name(e['note'])},"
                         f"{e['vel']},{e['art']}\n")


def keyframes(points, step, total):
    """Linear keyframe curve sampled every `step` s; yields (t, value) only when the integer value changes."""
    kt, kv = zip(*points)
    last = None
    for t in np.arange(0, total, step):
        v = int(round(np.interp(t, kt, kv)))
        if v != last:
            yield float(t), v
            last = v


def bend_value(cents, bend_range_semitones=2):
    return int(np.clip(round(cents / (bend_range_semitones * 100.0) * 8192), -8192, 8191))


def build_instrument(name, spec, events, tuning_cents, total):
    """pretty_midi Instrument for one layer: notes (same-pitch overlaps trimmed), pan, volume, expression (CC11)
    keyframes, and pitch bends = tuning curve + optional per-instrument extra bend (e.g. meend)."""
    drum = spec.get("drum", False)  # General MIDI percussion (channel 10): note = kit piece, no pitch bend
    ins = pm.Instrument(spec["program"], is_drum=drum, name=name)
    evs = sorted([e for e in events if e["inst"] == name], key=lambda e: (e["note"], e["start"]))
    for k, e in enumerate(evs):
        end = e["start"] + e["dur"]
        if k + 1 < len(evs) and evs[k + 1]["note"] == e["note"] and evs[k + 1]["start"] < end + 0.005:
            end = evs[k + 1]["start"] - 0.005  # same pitch re-struck: end the old note first
        ins.notes.append(pm.Note(e["vel"], e["note"], e["start"], end))
    ins.notes.sort(key=lambda n: n.start)
    ins.control_changes.append(pm.ControlChange(10, spec.get("pan", 64), 0.0))
    ins.control_changes.append(pm.ControlChange(7, 100, 0.0))
    if spec.get("expression"):
        for t, v in keyframes(spec["expression"], 0.02, total):
            ins.control_changes.append(pm.ControlChange(11, v, t))
    else:
        ins.control_changes.append(pm.ControlChange(11, 110, 0.0))
    extra = spec.get("bend_extra")
    last = None
    for t in np.arange(0, total if not drum else 0, spec.get("bend_step", 0.1)):
        b = bend_value(tuning_cents(t) + (extra(t) if extra else 0))
        if b != last:
            ins.pitch_bends.append(pm.PitchBend(b, float(t)))
            last = b
    ins.control_changes.append(pm.ControlChange(91, 0, total))  # end marker so renders run to `total`
    return ins
