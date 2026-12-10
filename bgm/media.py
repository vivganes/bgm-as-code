"""FFmpeg wrappers: extract audio, encode MP3, probe, put the mix back on the original video."""
import json
import subprocess
from pathlib import Path

from .config import title_font


def run(cmd):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, cmd)], check=True)


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    return float(d["format"]["duration"]), {s["codec_type"] for s in d.get("streams", [])}


def extract_audio(src, dst, sr=48000):
    """Lossless 24-bit WAV copy of the first audio stream (no processing)."""
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    run(["-i", src, "-vn", "-map", "0:a:0", "-ar", sr, "-c:a", "pcm_s24le", dst])


def mp3(src, dst, bitrate="256k"):
    run(["-i", src, "-c:a", "libmp3lame", "-b:a", bitrate, dst])


def video_with_mix(video_src, mix_wav, dst, total, v):
    """Mix on the original picture. `v` = song.toml [video] table: the picture fades in from black over
    fade_in_dur (0 = no fade-in), fades to black at
    fade_start, an optional title fades in on black (title_in = [start, full]) and out (title_out = [start, gone]),
    then the screen stays blank until the audio ends. Without a title it simply fades to black."""
    vf = f"tpad=stop_mode=clone:stop_duration={max(0.0, total - v['video_end']):.1f},fade=t=out:st={v['fade_start']}:d={v['fade_dur']}:color=black"
    if v.get("fade_in_dur", 0) > 0:
        vf += f",fade=t=in:st=0:d={v['fade_in_dur']}:color=black"
    if v.get("title_text"):
        (a0, a1), (b0, b1) = v["title_in"], v["title_out"]
        alpha = f"if(lt(t,{a0}),0,if(lt(t,{a1}),(t-{a0})/{a1 - a0:.2f},if(lt(t,{b0}),1,if(lt(t,{b1}),({b1}-t)/{b1 - b0:.2f},0))))"
        font = title_font(v.get("font")).replace("\\", "/").replace(":", "\\:")
        vf += (f",drawtext=fontfile='{font}':text='{v['title_text']}':fontsize={v.get('fontsize', 84)}:"
               f"fontcolor={v.get('fontcolor', '0xF3EEE6')}:x=(w-text_w)/2:y=(h-text_h)/2:alpha='{alpha}'")
    run(["-i", video_src, "-i", mix_wav, "-map", "0:v:0", "-map", "1:a:0", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", f"{total}", "-movflags", "+faststart", dst])
