"""Locations of external tools and global constants."""
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
SONGS = ROOT / "songs"
SR = 48000  # every WAV in the project uses this rate


def fluidsynth_exe() -> str:
    """BGM_FLUIDSYNTH env var, else tools/fluidsynth (from `python -m bgm setup`), else PATH."""
    env = os.environ.get("BGM_FLUIDSYNTH")
    if env:
        return env
    for p in sorted((TOOLS / "fluidsynth").glob("**/bin/fluidsynth*")):
        if p.suffix in ("", ".exe"):
            return str(p)
    found = shutil.which("fluidsynth")
    if found:
        return found
    raise FileNotFoundError("FluidSynth not found: run `python -m bgm setup`, install it, or set BGM_FLUIDSYNTH")


def soundfont(name: str = "GeneralUser-GS.sf2") -> str:
    """BGM_SOUNDFONT env var, else tools/soundfonts/<name>."""
    p = Path(os.environ.get("BGM_SOUNDFONT", TOOLS / "soundfonts" / name))
    if not p.exists():
        raise FileNotFoundError(f"SoundFont {p} not found: run `python -m bgm setup` or set BGM_SOUNDFONT")
    return str(p)
