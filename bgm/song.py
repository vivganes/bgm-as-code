"""A song = a folder under songs/<slug>/ with a song.toml, the original media and per-version arrangements.

    songs/<slug>/
        song.toml            settings (tonic, tail, loudness, video ending, ...)
        versions/vN.py       bespoke arrangement for each version (INSTRUMENTS + arrange())
        input/               original recording (never modified) + 48 kHz working WAV   [git-ignored]
        analysis/            pitch.csv, annotations.json, phrases.json/.txt, pitch.png, notes.md
        arrangement/vN/      arrangement.mid, events.csv, plan.md, build/ (intermediates)
        output/vN/           mixes, backing, stems, video, render_check plot           [git-ignored]
"""
import tomllib
from pathlib import Path

from .config import SONGS

PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


class Song:
    def __init__(self, ref):
        d = Path(ref)
        if not d.exists():
            d = SONGS / str(ref)
        self.dir = d.resolve()
        self.cfg = tomllib.loads((self.dir / "song.toml").read_text(encoding="utf-8"))
        self.slug = self.cfg.get("slug", self.dir.name)

    # ---- settings
    def get(self, key, default=None):
        return self.cfg.get(key, default)

    @property
    def tonic_pc(self) -> int:
        return PITCH_CLASSES.index(self.cfg.get("tonic", "A"))

    @property
    def source(self) -> Path:
        return self.dir / self.cfg["source"]

    # ---- paths
    @property
    def work_audio(self) -> Path:
        return self.dir / "input" / "vocal_48k_stereo.wav"

    @property
    def analysis(self) -> Path:
        return self.dir / "analysis"

    def arrangement_dir(self, version: str) -> Path:
        return self.dir / "arrangement" / version

    def output_dir(self, version: str) -> Path:
        return self.dir / "output" / version

    def version_file(self, version: str) -> Path:
        return self.dir / "versions" / f"{version}.py"

    @property
    def current_version(self) -> str:
        return self.cfg.get("current_version", "v1")
