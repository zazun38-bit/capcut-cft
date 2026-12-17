#!/usr/bin/env python3
"""Render Studio Portrait + Studio Broadcast Voice single-take for Ban Giám đốc V7."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import capcut_editor as editor  # noqa: E402

SRC = ROOT / "footage" / "DJI_20261216_115545_824_video.mp4"
OUT = ROOT / "editor_assets" / "ban_giam_doc_single_take_v7.mp4"
SOURCE_IN = 60.60
N_FRAMES = 688  # exact 22.9333s @ 30fps
DUR = N_FRAMES / 30.0
FADE_OUT_ST = round(DUR - 0.30, 3)

VF = (
    "fps=30,setpts=PTS-STARTPTS,"
    "hqdn3d=1.5:1.5:4:4,"
    "curves=m='0/0 0.18/0.15 0.50/0.53 0.82/0.84 1/0.97':r='0/0 0.5/0.525 1/1':b='0/0 0.5/0.48 1/0.98',"
    "colorbalance=rs=0.02:gs=0.005:bs=-0.025:rm=0.045:gm=0.015:bm=-0.035:rh=0.01:gh=0.005:bh=-0.015,"
    "eq=contrast=1.07:brightness=0.01:saturation=1.14:gamma=1.03,"
    "vignette=PI/7,unsharp=5:5:0.40:5:5:0.0"
)


def make_af(loud_i: float = -15.5, limit: float = 0.83, gain_db: float = 7.0) -> str:
    return (
        "highpass=f=95,lowpass=f=13500,"
        "afftdn=nf=-22:tn=1,"
        "compand=attacks=0.015:decays=0.18:points=-80/-80|-45/-53|-32/-32|0/0:soft-knee=6,"
        "equalizer=f=150:t=q:w=1.2:g=2.2,"
        "equalizer=f=300:t=q:w=1.4:g=-3.2,"
        "equalizer=f=2800:t=q:w=1.4:g=2.6,"
        "equalizer=f=6500:t=q:w=2.0:g=-1.8,"
        "highshelf=f=9500:g=1.5,"
        "acompressor=threshold=-22dB:ratio=2.5:attack=12:release=160:makeup=1.5,"
        f"loudnorm=I={loud_i}:TP=-1.5:LRA=9,"
        f"volume={gain_db:.1f}dB,"
        f"alimiter=limit={limit}:level=disabled,"
        f"aresample=48000:async=1:first_pts=0,"
        f"afade=t=in:st=0:d=0.25,afade=t=out:st={FADE_OUT_ST:.3f}:d=0.30"
    )


def verify_output(ff: str) -> tuple[float, float, str, float]:
    p1 = subprocess.run([ff, "-hide_banner", "-i", str(OUT), "-vf", "vfrdet", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    p2 = subprocess.run([ff, "-hide_banner", "-i", str(OUT), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    fps_m = re.search(r"(\d+(?:\.\d+)?)\s*fps,\s*(\d+(?:\.\d+)?)\s*tbr", p1.stderr)
    vfr_m = re.search(r"VFR:([0-9.]+)", p1.stderr)
    mean_m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", p2.stderr)
    max_m = re.search(r"max_volume:\s*([-\d.]+)\s*dB", p2.stderr)
    fps_str = f"{fps_m.group(1)} fps / {fps_m.group(2)} tbr" if fps_m else "UNKNOWN"
    vfr = float(vfr_m.group(1)) if vfr_m else -1.0
    mean_db = float(mean_m.group(1)) if mean_m else -99.0
    max_db = float(max_m.group(1)) if max_m else 0.0
    return mean_db, max_db, fps_str, vfr


def render_once(ff: str, loud_i: float, limit: float, gain_db: float = 7.0, remux_video: bool = False) -> tuple[float, float, str, float]:
    if remux_video and OUT.exists():
        tmp_v = OUT.with_suffix(".tmp_v.mp4")
        OUT.replace(tmp_v)
        cmd = [
            ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
            "-i", str(tmp_v),
            "-ss", f"{SOURCE_IN:.3f}", "-i", str(SRC),
            "-t", f"{DUR + 0.10:.3f}",
            "-af", make_af(loud_i, limit, gain_db),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-t", f"{DUR:.4f}", "-movflags", "+faststart",
            str(OUT),
        ]
        subprocess.run(cmd, check=True, timeout=300)
        tmp_v.unlink(missing_ok=True)
        return verify_output(ff)

    cmd = [
        ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-ss", f"{SOURCE_IN:.3f}", "-i", str(SRC),
        "-t", f"{DUR + 0.10:.3f}",
        "-vf", VF, "-af", make_af(loud_i, limit, gain_db),
        "-map", "0:v:0", "-map", "0:a:0",
        "-r", "30", "-frames:v", str(N_FRAMES),
        "-c:v", "libx264", "-crf", "16", "-preset", "medium",
        "-g", "15", "-keyint_min", "15", "-sc_threshold", "0", "-bf", "0",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-t", f"{DUR:.4f}", "-movflags", "+faststart",
        str(OUT),
    ]
    subprocess.run(cmd, check=True, timeout=300)
    return verify_output(ff)


def main() -> int:
    editor.bootstrap(no_install=True)
    ff = editor.ffmpeg_executable()
    remux = "--remux-audio" in sys.argv
    loud_i, limit, gain_db = -15.5, 0.83, 7.0
    mean_db, max_db, fps_str, vfr = render_once(ff, loud_i, limit, gain_db, remux_video=remux)
    print(f"BGD_V7 try1 (I={loud_i}, gain={gain_db}dB, limit={limit}): mean={mean_db} dB | max={max_db} dB | {fps_str} | VFR={vfr:.6f}")

    if max_db > -1.0 or mean_db < -19.0 or mean_db > -14.0:
        if max_db > -1.0:
            limit = 0.78
        if mean_db < -19.0:
            gain_db += 2.0
        elif mean_db > -14.0:
            gain_db -= 2.0
        mean_db, max_db, fps_str, vfr = render_once(ff, loud_i, limit, gain_db, remux_video=True)
        print(f"BGD_V7 try2 (I={loud_i}, gain={gain_db}dB, limit={limit}): mean={mean_db} dB | max={max_db} dB | {fps_str} | VFR={vfr:.6f}")

    assert -19.0 <= mean_db <= -14.0, f"mean_db out of range: {mean_db}"
    assert max_db <= -1.0, f"max_db > -1.0: {max_db}"
    assert fps_str == "30 fps / 30 tbr" and vfr == 0.0, f"Non-CFR: {fps_str} VFR={vfr}"
    print(f"BGD_V7 OK: {OUT} ({DUR:.4f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
