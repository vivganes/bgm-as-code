"""Command line:

    python -m bgm setup                              download FluidSynth (Windows) + GeneralUser GS into tools/;
                                                     on Linux/macOS, report missing system packages
    python -m bgm new <slug> <recording> [--tonic A] copy a recording into songs/<slug>/, analyze it, write a starter v1
    python -m bgm analyze <song> [--tonic A]         (re)run pitch / phrase / tonic analysis
    python -m bgm render <song> [version]            audio only (wav + mp3); NO video until the singer approves the mp3
    python -m bgm video <song> [version]             build the video from the approved mix (run only after approval)
    python -m bgm inspect <song> [version]           level-over-time + notes-vs-voice plot of a render
"""
import argparse
import re
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

from .config import SONGS, TOOLS
from .song import PITCH_CLASSES, Song

FLUIDSYNTH_ZIP = "https://github.com/FluidSynth/fluidsynth/releases/download/v2.6.3/fluidsynth-v2.6.3-win10-x64-cpp11.zip"
GENERALUSER = "https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/main/"  # the author's official repository


def cmd_setup(args):
    sfdir = TOOLS / "soundfonts"
    sfdir.mkdir(parents=True, exist_ok=True)
    for f, dst in [("GeneralUser-GS.sf2", "GeneralUser-GS.sf2"), ("documentation/LICENSE.txt", "GeneralUser-GS_LICENSE.txt")]:
        if not (sfdir / dst).exists():
            print(f"downloading {f} ...")
            urllib.request.urlretrieve(GENERALUSER + f, sfdir / dst)
    if sys.platform == "win32":
        if not list((TOOLS / "fluidsynth").glob("**/fluidsynth.exe")):
            z = TOOLS / "fluidsynth.zip"
            print("downloading FluidSynth ...")
            urllib.request.urlretrieve(FLUIDSYNTH_ZIP, z)
            zipfile.ZipFile(z).extractall(TOOLS / "fluidsynth")
            z.unlink()
    missing = [t for t in ("fluidsynth", "ffmpeg", "ffprobe") if not shutil.which(t)]
    if sys.platform != "win32" and not shutil.which("fc-match"):
        missing.append("fc-match")
    if missing:
        print("missing on PATH:", ", ".join(missing))
        if sys.platform == "darwin":
            print("  install: brew install fluid-synth ffmpeg")
        elif sys.platform != "win32":
            print("  install (Ubuntu/Debian): sudo apt install fluidsynth ffmpeg fontconfig fonts-liberation")
    print("tools ready in", TOOLS)


def _analyze(song):
    from . import analysis

    analysis.analyze(song)
    cands = analysis.tonic_candidates(song)
    analysis.phrase_summary(song)
    return cands


def cmd_new(args):
    from . import media

    d = SONGS / args.slug
    if d.exists():
        sys.exit(f"{d} already exists")
    src = Path(args.recording)
    (d / "input").mkdir(parents=True)
    (d / "versions").mkdir()
    shutil.copy2(src, d / "input" / src.name)  # copy: the original stays where it was, untouched
    media.extract_audio(d / "input" / src.name, d / "input" / "vocal_48k_stereo.wav")
    dur = media.probe(d / "input" / src.name)[0]
    tonic = args.tonic or "A"
    toml = (Path(__file__).parent / "templates" / "song.toml").read_text(encoding="utf-8")
    toml = toml.replace("{slug}", args.slug).replace("{source}", f"input/{src.name}").replace("{tonic}", tonic)
    toml = toml.replace("{title}", args.slug).replace("{video_end}", f"{dur:.2f}")
    (d / "song.toml").write_text(toml, encoding="utf-8")
    song = Song(d)
    cands = _analyze(song)
    if not args.tonic:  # adopt the best-fitting tonic, then redo the phrase summary with it
        best = cands[0][0]
        (d / "song.toml").write_text(re.sub(r'^tonic = ".*"', f'tonic = "{best}"', toml, flags=re.M), encoding="utf-8")
        song = Song(d)
        from .analysis import phrase_summary

        phrase_summary(song)
        print(f"\ntonic set to {best} (best fit; CHECK IT by ear and with the phrase endings above, then edit song.toml)")
    shutil.copy2(Path(__file__).parent / "templates" / "starter_version.py", d / "versions" / "v1.py")
    print(f"\ncreated {d}\nnext: look at {d / 'analysis' / 'pitch.png'}, write analysis/notes.md, edit versions/v1.py,\n"
          f"      then: python -m bgm render {args.slug} v1")


def cmd_analyze(args):
    song = Song(args.song)
    if args.tonic:
        assert args.tonic in PITCH_CLASSES
        p = song.dir / "song.toml"
        p.write_text(re.sub(r'^tonic = ".*"', f'tonic = "{args.tonic}"', p.read_text(encoding="utf-8"), flags=re.M), encoding="utf-8")
        song = Song(args.song)
    _analyze(song)


def cmd_render(args):
    from .render import render

    song = Song(args.song)
    render(song, args.version or song.current_version)


def cmd_video(args):
    from .render import render_video

    song = Song(args.song)
    render_video(song, args.version or song.current_version)


def cmd_inspect(args):
    from .checks import plot_render

    song = Song(args.song)
    plot_render(song, args.version or song.current_version)


def main():
    ap = argparse.ArgumentParser(prog="python -m bgm", description="Arrange backing music around an a cappella recording.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup").set_defaults(fn=cmd_setup)
    p = sub.add_parser("new")
    p.add_argument("slug")
    p.add_argument("recording")
    p.add_argument("--tonic", choices=PITCH_CLASSES)
    p.set_defaults(fn=cmd_new)
    p = sub.add_parser("analyze")
    p.add_argument("song")
    p.add_argument("--tonic", choices=PITCH_CLASSES)
    p.set_defaults(fn=cmd_analyze)
    p = sub.add_parser("render")
    p.add_argument("song")
    p.add_argument("version", nargs="?")
    p.set_defaults(fn=cmd_render)
    p = sub.add_parser("video")
    p.add_argument("song")
    p.add_argument("version", nargs="?")
    p.set_defaults(fn=cmd_video)
    p = sub.add_parser("inspect")
    p.add_argument("song")
    p.add_argument("version", nargs="?")
    p.set_defaults(fn=cmd_inspect)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
