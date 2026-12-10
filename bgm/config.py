"""Locations of external tools and global constants."""
import os
import shutil
import subprocess
import sys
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
    if sys.platform == "win32":  # the Windows build `setup` downloads; elsewhere use the system package
        for p in sorted((TOOLS / "fluidsynth").glob("**/bin/fluidsynth.exe")):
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


# Title-card font: a serif italic. Windows ships Georgia Italic; on Linux, fontconfig picks one
# (Ubuntu: Liberation Serif Italic from fonts-liberation, or DejaVu Serif Italic).
_FONT_CANDIDATES = [
    "C:/Windows/Fonts/georgiai.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
]


def title_font(requested: str | None = None) -> str:
    """Font file for the video title: `requested` (song.toml [video] font) if it exists on this machine,
    else Georgia Italic on Windows, else a serif italic from fontconfig or the usual locations."""
    if requested and Path(requested).exists():
        return str(requested)
    found = None
    if sys.platform != "win32" and shutil.which("fc-match"):
        r = subprocess.run(["fc-match", "-f", "%{file}", "serif:italic"], capture_output=True, text=True)
        if r.returncode == 0 and Path(r.stdout.strip() or "/nonexistent").is_file():
            found = r.stdout.strip()
    found = found or next((f for f in _FONT_CANDIDATES if Path(f).exists()), None)
    if not found:
        raise FileNotFoundError("no title font found: set [video] font in song.toml to a .ttf/.otf file")
    if requested:
        print(f"title font {requested} not found on this machine, using {found}")
    return found
