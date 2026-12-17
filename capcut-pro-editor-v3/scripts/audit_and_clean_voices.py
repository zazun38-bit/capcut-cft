#!/usr/bin/env python3
"""Audit speech segments/levels across footage/ and export denoised/normalized copies.

Rules:
- Never modifies original files in footage/.
- Files under footage/00_Broll_Chung/ default to KHONG_THOAI_BROLL (no voice filtering).
- Measures remaining videos with FFmpeg:
    highpass=f=85,lowpass=f=14000,volumedetect,silencedetect=noise=-32dB:d=0.6
- Classifies each video:
    * THOAI_OK: clean_speech >= 1.5s and mean_volume >= -28 dB (and max_volume >= -38 dB)
    * THOAI_NHO_DA_KICH: clean_speech >= 1.5s and mean_volume < -28 dB (and max_volume >= -38 dB)
    * KHONG_THOAI_BROLL: clean_speech < 1.5s or max_volume < -38 dB (or no audio / 00_Broll_Chung)
- Cleans 100% of THOAI_OK and THOAI_NHO_DA_KICH clips into editor_assets/voice_cleaned/<ten_file>.mp4
  using -c:v copy and:
    highpass=f=85,lowpass=f=14000,afftdn=nf=-25,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,loudnorm=I=-16:TP=-1.5:LRA=11
- Writes reports to editor_assets/voice_audit_report.md and editor_assets/voice_audit_report.json.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v", ".avi", ".webm"}
MEASURE_AF = "highpass=f=85,lowpass=f=14000,volumedetect,silencedetect=noise=-32dB:d=0.6"
CLEAN_AF = (
    "highpass=f=85,lowpass=f=14000,afftdn=nf=-25,"
    "acompressor=threshold=-20dB:ratio=3:attack=5:release=80,"
    "loudnorm=I=-16:TP=-1.5:LRA=11"
)
# Ignore sub-quarter-second transient clicks between silence blocks when counting clean speech.
MIN_SPEECH_SEGMENT_SEC = 0.25

RE_DURATION = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
RE_MEAN_VOL = re.compile(r"mean_volume:\s*(-?\d+(?:\.\d+)?|-inf)\s*dB")
RE_MAX_VOL = re.compile(r"max_volume:\s*(-?\d+(?:\.\d+)?|-inf)\s*dB")
RE_SILENCE_START = re.compile(r"silence_start:\s*(-?\d+(?:\.\d+)?)")
RE_SILENCE_END = re.compile(r"silence_end:\s*(-?\d+(?:\.\d+)?)")


def configure_console_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def resolve_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise RuntimeError(
            "Không tìm thấy FFmpeg trên PATH hoặc imageio-ffmpeg trong .cft-editor-venv."
        ) from exc


def natural_key(text: str):
    return [int(tok) if tok.isdigit() else tok.casefold() for tok in re.split(r"(\d+)", text)]


def list_videos(footage_dir: Path) -> list[Path]:
    files = [
        p for p in footage_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS
    ]
    files.sort(
        key=lambda p: (
            len(p.relative_to(footage_dir).parts) > 1,
            natural_key(p.relative_to(footage_dir).as_posix()),
        )
    )
    return files


def probe_duration_pycapcut(path: Path) -> float | None:
    try:
        import pycapcut as cc
        mat = cc.VideoMaterial(str(path))
        return round(mat.duration / 1e6, 2)
    except Exception:
        return None


def parse_ffmpeg_duration(stderr: str) -> float:
    m = RE_DURATION.search(stderr)
    if not m:
        return 0.0
    hours, minutes, seconds = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return round(hours * 3600 + minutes * 60 + seconds, 2)


def parse_db(match: re.Match[str] | None) -> float | None:
    if not match:
        return None
    raw = match.group(1)
    if raw == "-inf":
        return -91.0
    return round(float(raw), 1)


def compute_speech_segments(
    stderr: str, duration: float, min_seg: float = MIN_SPEECH_SEGMENT_SEC
) -> tuple[list[tuple[float, float]], float]:
    """Invert silencedetect intervals over [0, duration] to obtain non-silent speech intervals."""
    silences: list[tuple[float, float]] = []
    open_start: float | None = None
    for line in stderr.splitlines():
        if "silencedetect" not in line:
            continue
        m_start = RE_SILENCE_START.search(line)
        if m_start:
            open_start = max(0.0, float(m_start.group(1)))
            continue
        m_end = RE_SILENCE_END.search(line)
        if m_end:
            end_val = min(duration, max(0.0, float(m_end.group(1))))
            start_val = 0.0 if open_start is None else min(open_start, end_val)
            if end_val > start_val:
                silences.append((start_val, end_val))
            open_start = None
    if open_start is not None and duration > open_start:
        silences.append((open_start, duration))

    silences.sort()
    merged_silences: list[tuple[float, float]] = []
    for a, b in silences:
        if merged_silences and a <= merged_silences[-1][1] + 1e-3:
            merged_silences[-1] = (merged_silences[-1][0], max(merged_silences[-1][1], b))
        else:
            merged_silences.append((a, b))

    raw_segments: list[tuple[float, float]] = []
    cursor = 0.0
    for a, b in merged_silences:
        if a > cursor:
            raw_segments.append((cursor, a))
        cursor = max(cursor, b)
    if duration > cursor:
        raw_segments.append((cursor, duration))

    raw_total = round(sum(b - a for a, b in raw_segments), 2)
    clean_segments = [(round(a, 2), round(b, 2)) for a, b in raw_segments if (b - a) >= min_seg]
    return clean_segments, raw_total


def format_speech_timestamps(segments: list[tuple[float, float]]) -> str:
    if not segments:
        return "—"
    return ", ".join(f"{a:.1f}–{b:.1f}s" for a, b in segments)


def audit_single_video(path: Path, footage_dir: Path, ffmpeg_exe: str) -> dict:
    rel_path = path.relative_to(footage_dir)
    rel_posix = rel_path.as_posix()
    in_broll_folder = any(part.casefold() == "00_broll_chung" for part in rel_path.parts[:-1])
    duration = probe_duration_pycapcut(path)

    if in_broll_folder:
        if duration is None:
            probe = subprocess.run(
                [ffmpeg_exe, "-hide_banner", "-nostdin", "-i", str(path)],
                capture_output=True, text=True, errors="replace", timeout=120,
            )
            duration = parse_ffmpeg_duration(probe.stderr)
        return {
            "file": rel_posix,
            "source_path": str(path),
            "duration_sec": duration,
            "has_audio": None,
            "clean_speech_sec": 0.0,
            "raw_non_silent_sec": 0.0,
            "speech_segments": [],
            "speech_timestamps": "— (00_Broll_Chung)",
            "mean_volume_db": None,
            "max_volume_db": None,
            "status": "KHONG_THOAI_BROLL",
            "cleaned_file": None,
            "note": "Mặc định đánh dấu KHONG_THOAI_BROLL theo thư mục 00_Broll_Chung",
        }

    cmd = [
        ffmpeg_exe, "-hide_banner", "-nostdin", "-vn",
        "-i", str(path),
        "-af", MEASURE_AF,
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=600)
    stderr = proc.stderr
    if duration is None or duration <= 0:
        duration = parse_ffmpeg_duration(stderr)

    has_audio = ("Audio:" in stderr) and (proc.returncode == 0)
    if not has_audio:
        return {
            "file": rel_posix,
            "source_path": str(path),
            "duration_sec": duration,
            "has_audio": False,
            "clean_speech_sec": 0.0,
            "raw_non_silent_sec": 0.0,
            "speech_segments": [],
            "speech_timestamps": "— (Không kênh âm thanh)",
            "mean_volume_db": None,
            "max_volume_db": None,
            "status": "KHONG_THOAI_BROLL",
            "cleaned_file": None,
            "note": "Video không có stream âm thanh",
        }

    # Use the last volumedetect summary block (post-filter output).
    mean_matches = list(RE_MEAN_VOL.finditer(stderr))
    max_matches = list(RE_MAX_VOL.finditer(stderr))
    mean_db = parse_db(mean_matches[-1]) if mean_matches else None
    max_db = parse_db(max_matches[-1]) if max_matches else None

    segments, raw_total = compute_speech_segments(stderr, duration)
    clean_speech_sec = round(sum(b - a for a, b in segments), 2)

    if (
        mean_db is None
        or max_db is None
        or clean_speech_sec < 1.5
        or max_db < -38.0
    ):
        status = "KHONG_THOAI_BROLL"
    elif mean_db >= -28.0:
        status = "THOAI_OK"
    else:
        status = "THOAI_NHO_DA_KICH"

    return {
        "file": rel_posix,
        "source_path": str(path),
        "duration_sec": duration,
        "has_audio": True,
        "clean_speech_sec": clean_speech_sec,
        "raw_non_silent_sec": raw_total,
        "speech_segments": [
            {"start": a, "end": b, "duration": round(b - a, 2)} for a, b in segments
        ],
        "speech_timestamps": format_speech_timestamps(segments),
        "mean_volume_db": mean_db,
        "max_volume_db": max_db,
        "status": status,
        "cleaned_file": None,
        "note": "",
    }


def clean_single_video(record: dict, footage_dir: Path, out_dir: Path, ffmpeg_exe: str) -> str:
    rel_path = Path(record["file"])
    if len(rel_path.parts) == 1:
        target_rel = Path(f"{rel_path.stem}.mp4")
    else:
        target_rel = rel_path.with_suffix(".mp4")
    target = out_dir / target_rel
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_target = target.with_suffix(".part.mp4")

    cmd = [
        ffmpeg_exe, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-i", record["source_path"],
        "-map", "0:v:0", "-map", "0:a:0",
        "-c:v", "copy",
        "-af", CLEAN_AF,
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
        str(temp_target),
    ]
    try:
        subprocess.run(cmd, check=True, timeout=1800)
        if not temp_target.is_file() or temp_target.stat().st_size < 1024:
            raise RuntimeError(f"File xuất rỗng hoặc lỗi: {target}")
        os.replace(temp_target, target)
    finally:
        if temp_target.exists():
            temp_target.unlink(missing_ok=True)
    return target.relative_to(ROOT).as_posix()


def build_markdown_table(records: list[dict]) -> str:
    lines = [
        "| STT | Tên file | Thời lượng | Thoại sạch | Mốc thoại | Mean dB | Trạng thái |",
        "|---:|:---|---:|---:|:---|---:|:---|",
    ]
    for idx, r in enumerate(records, 1):
        mean_str = f"{r['mean_volume_db']:.1f} dB" if r["mean_volume_db"] is not None else "—"
        lines.append(
            f"| {idx} | `{r['file']}` | {r['duration_sec']:.2f}s | {r['clean_speech_sec']:.2f}s "
            f"| {r['speech_timestamps']} | {mean_str} | `{r['status']}` |"
        )
    return "\n".join(lines)


def build_markdown_report(records: list[dict], summary: dict) -> str:
    table = build_markdown_table(records)
    header = [
        "# Báo cáo Kiểm toán & Làm sạch Thoại (`footage/`)",
        "",
        f"- **Thời điểm chạy**: {summary['generated_at']}",
        f"- **Tổng số video quét**: **{summary['total_videos']}**",
        f"  - `THOAI_OK` (thoại sạch >= 1.5s, `mean_volume >= -28 dB`): **{summary['counts']['THOAI_OK']}**",
        f"  - `THOAI_NHO_DA_KICH` (thoại sạch >= 1.5s, `mean_volume < -28 dB`): **{summary['counts']['THOAI_NHO_DA_KICH']}**",
        f"  - `KHONG_THOAI_BROLL` (thoại sạch < 1.5s, `max_volume < -38 dB`, hoặc `00_Broll_Chung`): **{summary['counts']['KHONG_THOAI_BROLL']}**",
        f"- **Số file đã khử ồn & chuẩn hóa âm lượng (`-16 LUFS`)**: **{summary['cleaned_count']}** -> `editor_assets/voice_cleaned/`",
        f"- **Chuỗi lọc đo**: `{MEASURE_AF}`",
        f"- **Chuỗi lọc làm sạch**: `{CLEAN_AF}` (`-c:v copy`)",
        "",
        "## Bảng kết quả chi tiết",
        "",
        table,
        "",
    ]
    return "\n".join(header)


def main(argv=None) -> int:
    configure_console_utf8()
    parser = argparse.ArgumentParser(description="Audit and clean voices for all videos in footage/.")
    parser.add_argument("--footage", type=Path, default=ROOT / "footage")
    parser.add_argument("--assets", type=Path, default=ROOT / "editor_assets")
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 2))
    args = parser.parse_args(argv)

    footage_dir = args.footage.resolve()
    assets_dir = args.assets.resolve()
    cleaned_dir = assets_dir / "voice_cleaned"
    assets_dir.mkdir(parents=True, exist_ok=True)

    if not footage_dir.is_dir():
        raise FileNotFoundError(f"Không tìm thấy thư mục footage: {footage_dir}")

    ffmpeg_exe = resolve_ffmpeg()
    videos = list_videos(footage_dir)
    if not videos:
        raise ValueError(f"Không có video nào trong {footage_dir}")

    print(f"[1/3] Đang đo âm thanh {len(videos)} video trong {footage_dir} ...", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        records = list(pool.map(lambda p: audit_single_video(p, footage_dir, ffmpeg_exe), videos))

    for idx, rec in enumerate(records, 1):
        rec["stt"] = idx

    to_clean = [r for r in records if r["status"] in ("THOAI_OK", "THOAI_NHO_DA_KICH")]
    print(
        f"[2/3] Đang khử ồn & kích giọng {len(to_clean)}/{len(records)} clip sang {cleaned_dir} (-c:v copy) ...",
        file=sys.stderr,
    )
    cleaned_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=max(1, min(3, args.workers))) as pool:
        cleaned_paths = list(
            pool.map(lambda r: clean_single_video(r, footage_dir, cleaned_dir, ffmpeg_exe), to_clean)
        )
    for rec, cpath in zip(to_clean, cleaned_paths):
        rec["cleaned_file"] = cpath

    counts = {
        "THOAI_OK": sum(1 for r in records if r["status"] == "THOAI_OK"),
        "THOAI_NHO_DA_KICH": sum(1 for r in records if r["status"] == "THOAI_NHO_DA_KICH"),
        "KHONG_THOAI_BROLL": sum(1 for r in records if r["status"] == "KHONG_THOAI_BROLL"),
    }
    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "ffmpeg": ffmpeg_exe,
        "measure_filter": MEASURE_AF,
        "clean_filter": CLEAN_AF,
        "min_speech_segment_sec": MIN_SPEECH_SEGMENT_SEC,
        "total_videos": len(records),
        "counts": counts,
        "cleaned_count": len(to_clean),
        "cleaned_dir": "editor_assets/voice_cleaned",
        "records": [
            {k: v for k, v in r.items() if k != "source_path"}
            for r in records
        ],
    }

    json_report = assets_dir / "voice_audit_report.json"
    md_report = assets_dir / "voice_audit_report.md"
    json_report.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_report.write_text(build_markdown_report(records, summary), encoding="utf-8")

    print(f"[3/3] Đã lưu báo cáo: {md_report} & {json_report}\n", file=sys.stderr)
    print(build_markdown_table(records))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
