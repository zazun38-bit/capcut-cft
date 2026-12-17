#!/usr/bin/env python3
"""Prepare V4 cleaned clips (NDFI4765, KUTH9719, WDIT4469, expanded Ketoan) and ban_giam_doc_hoan_chinh.mp4."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import capcut_editor as editor  # noqa: E402
import transcribe_and_group as tg  # noqa: E402

RE_MEAN = re.compile(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")
RE_MAX = re.compile(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")

SMOOTH_AF = (
    "highpass=f=85,lowpass=f=14000,afftdn=nf=-20,"
    "acompressor=threshold=-22dB:ratio=2.5:attack=10:release=120,"
    "loudnorm=I=-16:TP=-1.5:LRA=9"
)
# Tighter LRA/compressor target for sparse speech slices so mean_volume stays cleanly in [-20, -14] dB.
SLICE_KETOAN_AF = (
    "highpass=f=85,lowpass=f=14000,afftdn=nf=-20,"
    "acompressor=threshold=-24dB:ratio=3.5:attack=8:release=100,"
    "loudnorm=I=-13:TP=-1.0:LRA=7"
)


def volumedetect(ff: str, path: Path) -> tuple[float, float]:
    res = subprocess.run(
        [ff, "-hide_banner", "-nostdin", "-vn", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace", check=True, timeout=120,
    )
    mean_db = float(RE_MEAN.search(res.stderr).group(1))
    max_db = float(RE_MAX.search(res.stderr).group(1))
    return mean_db, max_db


def clean_slice(ff: str, src: Path, dst: Path, t_in: float | None, dur: float | None, af: str) -> tuple[float, float]:
    tmp = dst.with_suffix(".part.mp4")
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
    if t_in is not None:
        cmd += ["-ss", f"{t_in:.3f}"]
    cmd += ["-i", str(src)]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    # Re-encode video only when slicing mid-GOP so A/V start exactly at 0.0s with 0 freeze; full clip uses -c:v copy.
    if t_in is None and dur is None:
        cmd += ["-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(tmp)]
    else:
        cmd += [
            "-map", "0:v:0", "-map", "0:a:0",
            "-r", "30", "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p",
            "-vf", "scale='min(1920,iw)':'min(1080,ih)':force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1",
            "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(tmp),
        ]
    subprocess.run(cmd, check=True, timeout=600)
    os.replace(tmp, dst)
    return volumedetect(ff, dst)


def build_bgd_complete(ff: str) -> tuple[Path, float, float, float]:
    src = ROOT / "footage" / "DJI_20261216_115117_593_video.mp4"
    lut = ROOT / "luts" / "clean_contrast_rec709.cube"
    out = ROOT / "editor_assets" / "ban_giam_doc_hoan_chinh.mp4"
    # Full-hall framing: 3 standout statements with xfade=0.45 / acrossfade=0.35 -> ~30.05s total.
    segs = [
        (0.66, 6.56),   # dur=5.90s
        (25.85, 35.80), # dur=9.95s
        (64.45, 79.55), # dur=15.10s
    ]
    durs = [round(b - a, 3) for a, b in segs]
    with tempfile.TemporaryDirectory(prefix="bgd_v4_") as td:
        td_path = Path(td)
        part_files = []
        v_grade = (
            "scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,"
            "colorbalance=rs=0.03:gs=0.01:bs=-0.03:rm=0.04:gm=0.01:bm=-0.03,"
            "eq=contrast=1.08:brightness=-0.01:saturation=1.12:gamma=1.02,"
            "vignette=PI/6,unsharp=5:5:0.35:5:5:0.0"
        )
        for i, ((t_a, t_b), d) in enumerate(zip(segs, durs), 1):
            p = td_path / f"seg_{i}.mp4"
            cmd = [
                ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                "-ss", f"{t_a:.3f}", "-i", str(src), "-t", f"{d:.3f}",
                "-vf", v_grade,
                "-af", "highpass=f=85,lowpass=f=14000,afftdn=nf=-20,acompressor=threshold=-22dB:ratio=2.5:attack=10:release=120",
                "-r", "30", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "256k", "-ar", "48000", str(p),
            ]
            subprocess.run(cmd, check=True, timeout=300)
            part_files.append(p)

        # Concat with xfade (d=0.45) and acrossfade (d=0.35).
        # Offsets: off1 = d0 - 0.45; off2 = off1 + d1 - 0.45 = d0 + d1 - 0.90; total video = sum(durs) - 0.90
        off1 = round(durs[0] - 0.45, 3)
        off2 = round(off1 + durs[1] - 0.45, 3)
        v_total = round(sum(durs) - 0.90, 3)
        a_total = round(sum(durs) - 0.70, 3)
        # Pad audio or trim slightly at end so audio & video match cleanly; afade out near min(v_total, a_total).
        fade_out_st = round(min(v_total, a_total) - 0.25, 3)
        filter_complex = (
            f"[0:v][1:v]xfade=transition=fade:duration=0.45:offset={off1}[v01];"
            f"[v01][2:v]xfade=transition=fade:duration=0.45:offset={off2},format=yuv420p[vout];"
            f"[0:a][1:a]acrossfade=d=0.35:c1=tri:c2=tri[a01];"
            f"[a01][2:a]acrossfade=d=0.35:c1=tri:c2=tri,"
            f"loudnorm=I=-16:TP=-1.5:LRA=9,afade=t=in:st=0:d=0.18,afade=t=out:st={fade_out_st}:d=0.25[aout]"
        )
        tmp_out = td_path / "bgd_final.mp4"
        cmd_join = [
            ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
            "-i", str(part_files[0]), "-i", str(part_files[1]), "-i", str(part_files[2]),
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart",
            str(tmp_out),
        ]
        subprocess.run(cmd_join, check=True, timeout=300)
        shutil.move(str(tmp_out), out)

    # Extract 3 preview frames (at 2s, 10s, 22s) into a side-by-side preview strip.
    from PIL import Image, ImageDraw
    prev_out = ROOT / "editor_assets" / "broll_previews" / "bgd_hoan_chinh_preview.jpg"
    canvas = Image.new("RGB", (1920, 360), (20, 20, 20))
    draw = ImageDraw.Draw(canvas)
    with tempfile.TemporaryDirectory(prefix="bgd_p_") as td2:
        for idx, ts in enumerate((2, 10, 22)):
            fp = Path(td2) / f"f_{ts}.jpg"
            subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-ss", str(ts), "-i", str(out), "-frames:v", "1", "-vf", "scale=640:-2", str(fp)], check=True)
            canvas.paste(Image.open(fp).convert("RGB").resize((640, 360)), (idx * 640, 0))
            draw.rectangle([idx * 640, 0, idx * 640 + 260, 26], fill=(0, 0, 0))
            draw.text((idx * 640 + 8, 6), f"ban_giam_doc_hoan_chinh @ {ts}s", fill=(255, 230, 120))
    canvas.save(prev_out, quality=90)

    mean_db, max_db = volumedetect(ff, out)
    dur = editor.media_info(out)["duration"]
    return out, dur, mean_db, max_db


def main() -> int:
    editor.bootstrap(no_install=True)
    ff = editor.ffmpeg_executable()
    vc = ROOT / "editor_assets" / "voice_cleaned"

    # 1. Clean NDFI4765.MP4 (-c:v copy, smooth -16 LUFS without agate) & transcribe it.
    ndfi_src = ROOT / "footage" / "NDFI4765.MP4"
    ndfi_dst = vc / "NDFI4765.mp4"
    m_ndfi, mx_ndfi = clean_slice(ff, ndfi_src, ndfi_dst, None, None, SMOOTH_AF)
    print(f"NDFI4765 cleaned -> {ndfi_dst.name} | mean={m_ndfi:.1f} dB, max={mx_ndfi:.1f} dB")

    model, _ = tg.load_whisper_model("small", ROOT / "editor_assets" / "models")
    arr = tg.decode_audio_16k_f32(ndfi_dst, ff)
    segs_raw, _ = model.transcribe(
        arr, language="vi", beam_size=3, vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=350, speech_pad_ms=200),
        condition_on_previous_text=False, word_timestamps=True,
        initial_prompt="CFT Vina Copper, Uy tín, Chất lượng, Đồng tiến, Sản xuất, Kỹ thuật, Dây đồng Rod",
    )
    ndfi_segs = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": tg.normalize_phonetics(s.text)} for s in segs_raw]
    (ROOT / "editor_assets" / "ndfi4765_transcript.json").write_text(json.dumps(ndfi_segs, ensure_ascii=False, indent=2), encoding="utf-8")
    print("NDFI4765_CLEAN_TRANSCRIPT:", json.dumps(ndfi_segs, ensure_ascii=False))

    # 2. Clean KUTH9719, WDIT4469, and slice-normalized Ketoan clips so volumedetect sits in [-20, -14] dB.
    specs = [
        ("KUTH9719.MP4", "KUTH9719_v4.mp4", 5.05, 9.95, SLICE_KETOAN_AF),
        ("WDIT4469.MP4", "WDIT4469_v4.mp4", 43.00, 15.65, SLICE_KETOAN_AF),
        ("TPVQ2738.MP4", "ketoan_tpvq_v4.mp4", 75.55, 11.00, SLICE_KETOAN_AF),
        ("TUUE2808.MP4", "ketoan_tuue_v4.mp4", 59.60, 11.35, SLICE_KETOAN_AF),
    ]
    for src_name, dst_name, t_in, dur, af in specs:
        m_db, mx_db = clean_slice(ff, ROOT / "footage" / src_name, vc / dst_name, t_in, dur, af)
        print(f"SLICE_CLEANED: {dst_name:22s} | dur={dur:5.2f}s | mean={m_db:5.1f} dB | max={mx_db:5.1f} dB")

    # Also update full KUTH9719.mp4 & WDIT4469.mp4 in voice_cleaned without agate.
    for fn in ("KUTH9719.MP4", "WDIT4469.MP4"):
        m_db, mx_db = clean_slice(ff, ROOT / "footage" / fn, vc / f"{Path(fn).stem}.mp4", None, None, SMOOTH_AF)
        print(f"FULL_CLEANED: {Path(fn).stem}.mp4 | mean={m_db:5.1f} dB | max={mx_db:5.1f} dB")

    # 3. Build ban_giam_doc_hoan_chinh.mp4.
    bgd_out, bgd_dur, bgd_mean, bgd_max = build_bgd_complete(ff)
    print(f"BGD_COMPLETE: {bgd_out} | dur={bgd_dur:.2f}s | mean={bgd_mean:.1f} dB | max={bgd_max:.1f} dB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
