#!/usr/bin/env python3
"""CapCut Pro Editor 3.0 — Python -> editable CapCut draft, never final export.

Place this file beside footage/, then run: python capcut_editor.py
An agent can embed a reviewed, footage-specific plan in EDIT_PLAN below so the
user only runs this one file. --auto creates a mechanical rough cut, not a
semantic assessment of footage. See README_VI.md for the plan format.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import importlib.util
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unicodedata
from datetime import datetime

ROOT = Path(__file__).resolve().parent
VERSION = "3.0.1"
# Skill replaces this with the actual edit decision list after viewing footage.
# No API key, account name, Windows username, or absolute source path belongs here.
EDIT_PLAN = None

PRESETS = {
    "corporate": dict(shot=5.0, transitions=["叠化"], transition=0.45,
                      title_in="向上滑动", filter="暖阳", strength=25, accent="#F5AB4D", bars=False),
    "cinematic": dict(shot=5.5, transitions=["叠化", "闪黑"], transition=0.65,
                      title_in="渐显", filter="橙蓝", strength=25, accent="#E7D4AD", bars=True),
    "product": dict(shot=3.0, transitions=["推近", "叠化"], transition=0.3,
                    title_in="弹出", filter="清晰", strength=22, accent="#FFCC66", bars=False),
    "event": dict(shot=3.5, transitions=["叠化", "White_Flash"], transition=0.3,
                  title_in="向上滑动", filter="自然", strength=20, accent="#FFB38A", bars=False),
    "social": dict(shot=2.2, transitions=["推近", "右移"], transition=0.22,
                   title_in="弹出", filter="质感", strength=20, accent="#CCFF66", bars=False),
    "travel": dict(shot=4.5, transitions=["叠化", "右移"], transition=0.4,
                   title_in="向上滑动", filter="暖黄", strength=20, accent="#FFE4AC", bars=False),
    "education": dict(shot=7.0, transitions=["叠化"], transition=0.25,
                      title_in="打字机", filter="净透", strength=15, accent="#8EDBFF", bars=False),
    "real_estate": dict(shot=6.0, transitions=["叠化"], transition=0.55,
                        title_in="渐显", filter="自然", strength=20, accent="#EEDDC1", bars=False),
}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v", ".avi", ".webm"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac"}
cc = None
WARNINGS: list[str] = []


def warn(message):
    WARNINGS.append(str(message))
    print(f"[WARN] {message}", file=sys.stderr)


def bootstrap(no_install=False):
    """First run installs only into a venv beside this script, never system Python."""
    global cc
    missing = []
    for package, module, version in (("pycapcut", "pycapcut", "0.0.4"), ("Pillow", "PIL", "11.3.0")):
        try:
            if importlib.util.find_spec(module) is None or importlib.metadata.version(package) != version:
                missing.append(package)
        except importlib.metadata.PackageNotFoundError:
            missing.append(package)
    if missing:
        if no_install:
            raise RuntimeError("Cần pycapcut==0.0.4, Pillow==11.3.0. Bỏ --no-install hoặc cài requirements.txt.")
        import venv
        target = ROOT / ".cft-editor-venv"
        exe = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not exe.exists():
            print("[SETUP] Tạo môi trường Python riêng; lần đầu cần Internet.")
            venv.EnvBuilder(with_pip=True).create(target)
        subprocess.run([str(exe), "-m", "pip", "install", "pycapcut==0.0.4", "Pillow==11.3.0"], check=True)
        raise SystemExit(subprocess.call([str(exe), str(Path(__file__).resolve()), *sys.argv[1:], "--no-install"]))
    import pycapcut
    cc = pycapcut


def finite(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < minimum:
        raise ValueError(f"{name} phải là số hữu hạn >= {minimum}")
    return float(value)


def us(seconds):
    return round(seconds * 1_000_000)


def frames(seconds, fps):
    return round(seconds * fps)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve_media(base, name):
    path = Path(name).expanduser()
    path = path if path.is_absolute() else Path(base) / path
    if path.is_file():
        return path.resolve()
    # Match decomposed Vietnamese names and case without rewriting the user's files.
    if path.parent.is_dir():
        key = unicodedata.normalize("NFC", path.name).casefold()
        matches = [p for p in path.parent.iterdir() if p.is_file() and unicodedata.normalize("NFC", p.name).casefold() == key]
        if len(matches) == 1:
            return matches[0].resolve()
    raise FileNotFoundError(f"Không tìm thấy tư liệu: {path}")


def resolve_project_media(base, name):
    """Resolve media, LUT (.cube), or voice_cleaned asset across media_dir, project ROOT, and fixture parent."""
    raw = Path(name).expanduser()
    if raw.is_absolute():
        return resolve_media(base, raw)
    candidates = [Path(base), ROOT, Path(base).parent]
    seen = []
    for root in candidates:
        resolved_root = root.resolve()
        if resolved_root in seen:
            continue
        seen.append(resolved_root)
        try:
            return resolve_media(resolved_root, raw)
        except FileNotFoundError:
            continue
    return resolve_media(base, name)


def media_info(path):
    path = Path(path)
    if path.suffix.lower() in IMAGE_EXTS:
        from PIL import Image
        with Image.open(path) as image:
            return dict(width=image.width, height=image.height, duration=None, image=True)
    material = cc.VideoMaterial(str(path))
    return dict(width=material.width, height=material.height, duration=material.duration / 1e6, image=False)


def choose_enum(group, name, fallback=None):
    enum = getattr(cc, group, None)
    item = getattr(enum, name, None) if enum is not None and name else None
    if item is None and name:
        warn(f"{group}.{name} không có trong pycapcut; dùng {fallback or 'không hiệu ứng'}.")
    return item or (getattr(enum, fallback, None) if enum and fallback else None)


def optional_effect(label, action):
    try:
        action()
    except (AttributeError, ValueError, TypeError) as exc:
        warn(f"Không áp dụng được {label}: {exc}")


def detect_ranges(path):
    try:
        from scenedetect import detect, ContentDetector
    except ImportError as exc:
        raise RuntimeError("Tách cảnh cần requirements-scenes.txt: pip install -r requirements-scenes.txt") from exc
    scenes = detect(str(path), ContentDetector(threshold=27.0), start_in_scene=True)
    return [(a.get_seconds(), b.get_seconds()) for a, b in scenes]


def auto_plan(folder, genre, duration, ratio, title, detect_scenes=False):
    """Deterministic rough cut: each source interval is used at most once."""
    folder = Path(folder).resolve()
    files = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS],
                   key=lambda p: [int(t) if t.isdigit() else t.casefold() for t in re.split(r"(\d+)", p.name)])
    if not files:
        raise ValueError(f"Không có video trong {folder}. Đặt clip trong footage/ hoặc dùng --footage.")
    fps, shot = 30, PRESETS[genre]["shot"]
    candidates = []
    for path in files:
        info = media_info(path)
        ranges = detect_ranges(path) if detect_scenes else [(0.0, info["duration"])]
        for start, end in ranges:
            # Avoid camera start/stop; this is not a shake/quality/semantic detector.
            trim = min(0.35, (end - start) * 0.05)
            cursor, end = math.ceil((start + trim) * fps), math.floor((end - trim) * fps)
            shots = []
            while end - cursor >= fps // 2:
                length = min(round(shot * fps), end - cursor)
                shots.append(dict(file=path.name, source_in=cursor / fps, duration=length / fps))
                cursor += length
            candidates.append(shots)
    clips, remaining = [], round(duration * fps)
    # Round robin covers all sources before taking a second shot from the same range.
    while remaining > 0 and any(candidates):
        for shots in candidates:
            if not shots or remaining <= 0:
                continue
            clip = dict(shots.pop(0))
            length = min(round(clip["duration"] * fps), remaining)
            clip["duration"] = length / fps
            clips.append(clip)
            remaining -= length
    if not clips:
        raise ValueError("Footage quá ngắn để tạo timeline.")
    actual = sum(x["duration"] for x in clips)
    if remaining:
        warn(f"Chỉ có {actual:.2f}s tư liệu dùng được; không kéo dài/nhân bản để đủ {duration}s.")
    audio = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS)
    voices = [p for p in audio if any(k in p.stem.casefold() for k in ("voice", "vbee", "thuyet_minh"))]
    music = [p for p in audio if any(k in p.stem.casefold() for k in ("music", "bgm", "nhac"))]
    plan = dict(version=3, title=title, genre=genre, ratio=ratio, fps=fps,
                media_dir=str(folder), source_volume=0.0, clips=clips,
                texts=[dict(start=0.2 if actual > 1 else 0, duration=min(3.5, actual - 0.2) if actual > 1 else actual,
                            title=title, subtitle="", position="center")], overlays=[],
                voice=voices[0].name if len(voices) == 1 else None,
                music=music[0].name if len(music) == 1 else None,
                voice_start=0.0, auto_rough_cut=True)
    if len(voices) > 1 or len(music) > 1:
        warn("Nhiều voice/BGM: không tự đoán. Điền voice/music vào edit_plan.json.")
    if not plan["voice"] and not plan["music"]:
        plan["source_volume"] = 1.0
    return plan


def validate_plan(plan, base):
    if not isinstance(plan, dict):
        raise ValueError("Edit plan phải là JSON object.")
    plan = json.loads(json.dumps(plan))
    if plan.get("genre", "corporate") not in PRESETS:
        raise ValueError("Genre không hỗ trợ.")
    if plan.get("ratio", "16:9") not in ("16:9", "9:16", "1:1"):
        raise ValueError("ratio phải là 16:9, 9:16 hoặc 1:1.")
    if plan.get("fps", 30) != 30:
        raise ValueError("Bản này cố định timeline 30fps, tốc độ nguồn 1.0x.")
    if not isinstance(plan.get("clips"), list) or not plan["clips"]:
        raise ValueError("Plan cần ít nhất 1 clip.")
    directory = Path(plan.get("media_dir", "footage"))
    directory = directory if directory.is_absolute() else Path(base) / directory
    plan["media_dir"] = str(directory.resolve())
    total_frames = 0
    metadata = {}
    for clip in plan["clips"]:
        path = resolve_project_media(directory, clip["file"])
        info = metadata.setdefault(str(path), media_info(path))
        start = finite(clip.get("source_in", 0), "source_in")
        duration = finite(clip["duration"], "duration", 1 / 30)
        # Snap once to project frame boundaries, then use the same time for every track.
        start, duration = round(start * 30) / 30, round(duration * 30) / 30
        if info["duration"] is not None and start + duration > info["duration"] + 0.0005:
            raise ValueError(f"Clip vượt thời lượng nguồn: {path.name}, {start}+{duration} > {info['duration']}")
        if info["image"] and start:
            raise ValueError("Ảnh tĩnh cần source_in=0.")
        clip.update(file=str(path), source_in=start, duration=duration, start=total_frames / 30)
        clip_volume = finite(clip.get("volume", plan.get("source_volume", 0)), "volume")
        is_voice_cleaned = path.parent.name == "voice_cleaned" and path.parent.parent.name == "editor_assets"
        is_interview = clip.get("role") == "interview" or (is_voice_cleaned and clip.get("role") != "broll")
        if is_interview:
            if not is_voice_cleaned:
                raise ValueError(f"Clip phỏng vấn phải trỏ tới editor_assets/voice_cleaned/: {path.name}")
            if abs(clip_volume - 1.0) > 1e-6:
                raise ValueError(f"Clip phỏng vấn bắt buộc có volume=1.0: {path.name} (nhận {clip_volume}).")
            clip["volume"] = 1.0
        if clip.get("transition_duration") is not None:
            finite(clip["transition_duration"], "clip.transition_duration", 1 / 30)
        if clip.get("lut"):
            clip["lut"] = str(resolve_project_media(directory, clip["lut"]))
            if Path(clip["lut"]).suffix.lower() != ".cube":
                raise ValueError("Clip LUT phải là file .cube.")
        total_frames += round(duration * 30)
    total = total_frames / 30
    for kind in ("texts", "overlays", "subtitles"):
        last_end = 0.0
        for item in sorted(plan.get(kind, []), key=lambda x: x["start"]):
            start = finite(item["start"], f"{kind}.start")
            duration = finite(item["duration"], f"{kind}.duration", 1 / 30)
            if start + duration > total + 0.001:
                raise ValueError(f"{kind} vượt cuối timeline ({total:.3f}s).")
            if kind in ("texts", "subtitles") and start < last_end - 0.001:
                raise ValueError(f"{kind} chồng nhau trên cùng track.")
            last_end = start + duration
            if kind in ("texts", "subtitles"):
                if "line_spacing" in item:
                    finite(item["line_spacing"], f"{kind}.line_spacing")
                if "letter_spacing" in item:
                    finite(item["letter_spacing"], f"{kind}.letter_spacing", -50)
            if kind == "overlays":
                item["file"] = str(resolve_project_media(directory, item["file"]))
                finite(item.get("scale", 0.5), "overlay.scale", 0.01)
                ov_start = finite(item.get("source_in", 0), "overlay.source_in")
                ov_start = round(ov_start * 30) / 30
                item["source_in"] = ov_start
                if "volume" in item:
                    finite(item["volume"], "overlay.volume")
                if item.get("lut"):
                    item["lut"] = str(resolve_project_media(directory, item["lut"]))
                    if Path(item["lut"]).suffix.lower() != ".cube":
                        raise ValueError("Overlay LUT phải là file .cube.")
                ov_info = media_info(item["file"])
                if ov_info["duration"] is not None and ov_start + duration > ov_info["duration"] + 0.001:
                    raise ValueError("Overlay video ngắn hơn thời gian xuất hiện.")
    finite(plan.get("voice_start", 0), "voice_start")
    for field in ("source_volume", "voice_volume", "music_volume", "music_duck_volume", "line_spacing"):
        if field in plan:
            finite(plan[field], field)
    if "letter_spacing" in plan:
        finite(plan["letter_spacing"], "letter_spacing", -50)
    for start, end in plan.get("speech_blocks", []):
        finite(start, "speech_blocks.start")
        finite(end, "speech_blocks.end")
        if end <= start or end > total:
            raise ValueError("speech_blocks phải nằm trong timeline.")
    for field in ("voice", "music"):
        if plan.get(field):
            plan[field] = str(resolve_project_media(directory, plan[field]))
            audio_duration = cc.AudioMaterial(plan[field]).duration / 1e6
            if audio_duration <= 0:
                raise ValueError(f"Audio rỗng: {field}")
            if field == "voice" and plan.get("voice_start", 0) + audio_duration > total + 0.01:
                raise ValueError("Voice dài hơn timeline. Thêm cảnh hoặc cắt voice có chủ đích; không tự cắt mất lời.")
    if plan.get("lut"):
        plan["lut"] = str(resolve_project_media(directory, plan["lut"]))
        if Path(plan["lut"]).suffix.lower() != ".cube":
            raise ValueError("LUT phải là file .cube.")
    plan["duration"] = total
    return plan, metadata


def ffmpeg_executable():
    executable = shutil.which("ffmpeg")
    if executable:
        return executable
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise RuntimeError("LUT cần FFmpeg trên PATH hoặc pip install imageio-ffmpeg==0.6.0") from exc


VOICE_CLEAN_AF = (
    "highpass=f=85,lowpass=f=14000,afftdn=nf=-20,"
    "acompressor=threshold=-22dB:ratio=2.8:attack=10:release=120,loudnorm=I=-13:TP=-1.0:LRA=7"
)
ARESAMPLE_AF = "aresample=48000:async=1:first_pts=0"


def bake_lut(path, start, duration, lut, cache, dehaze=False, voice_enhance=False, audio_fade=False):
    """Bake only the chosen slice (CFR 30fps, LUT, dehaze, optional voice enhance/audio fade), never modify source."""
    if not lut and not dehaze and not voice_enhance and not audio_fade:
        raise ValueError("Cần file LUT, dehaze=True, voice_enhance=True hoặc audio_fade=True.")
    source = Path(path).resolve()
    lut_bytes = Path(lut).read_bytes() if lut else b""
    key = hashlib.sha256((str(source) + str(source.stat().st_mtime_ns) + str(source.stat().st_size)
                          + f"{start}|{duration}|dehaze={int(bool(dehaze))}|ve={int(bool(voice_enhance))}|afade={int(bool(audio_fade))}|cfr_v6b|{VERSION}").encode() + lut_bytes).hexdigest()[:20]
    out = cache / f"lut_{key}.mp4"
    if out.exists():
        return str(out), 0.0
    with tempfile.TemporaryDirectory(prefix="lut_", dir=cache) as temporary:
        temporary = Path(temporary)
        is_img = source.suffix.lower() in IMAGE_EXTS
        n_frames = max(1, round(float(duration) * 30))
        filters = []
        if dehaze:
            # Mild contrast/black-level lift + local micro-contrast to clear haze.
            filters.append("eq=contrast=1.12:brightness=-0.03:saturation=1.08,unsharp=5:5:0.5:5:5:0.0")
        if lut:
            shutil.copyfile(lut, temporary / "grade.cube")
            filters.append("lut3d=file=grade.cube:interp=tetrahedral")
        scale_filter = "scale='min(1920,iw)':'min(1080,ih)':force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1"
        if is_img:
            filters.append(f"{scale_filter},fps=30,setpts=PTS-STARTPTS")
        else:
            filters.append(f"{scale_filter},tpad=stop_mode=clone:stop_duration=0.10,fps=30,setpts=PTS-STARTPTS")
        result = temporary / "graded.mp4"
        # Relative ASCII filter path avoids FFmpeg escaping issues on Windows/Vietnamese paths.
        base_cmd = [ffmpeg_executable(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
        if is_img:
            base_cmd += ["-framerate", "30", "-loop", "1", "-i", str(source), "-ss", str(start)]
        else:
            base_cmd += ["-ss", str(start), "-i", str(source)]
        base_cmd += ["-vf", ",".join(filters),
                     "-map", "0:v:0", "-map", "0:a?", "-r", "30", "-c:v", "libx264", "-crf", "18",
                     "-preset", "fast", "-g", "15", "-keyint_min", "15", "-sc_threshold", "0", "-bf", "0",
                     "-pix_fmt", "yuv420p", "-frames:v", str(n_frames)]
        if is_img:
            img_cmd = base_cmd + ["-t", str(duration), "-c:a", "copy", "-movflags", "+faststart", str(result)]
            subprocess.run(img_cmd, cwd=temporary, check=True, timeout=3600)
        else:
            fade_chain = f"afade=t=in:st=0:d=0.12,afade=t=out:st={max(0.0, float(duration) - 0.15):.3f}:d=0.15"
            af_parts = []
            if voice_enhance:
                af_parts.append(VOICE_CLEAN_AF)
            af_parts.append(ARESAMPLE_AF)
            if audio_fade:
                af_parts.append(fade_chain)
            af_parts.append(f"apad,atrim=0:{float(duration):.4f}")
            af_cmd = base_cmd + ["-af", ",".join(af_parts), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(result)]
            try:
                subprocess.run(af_cmd, cwd=temporary, check=True, timeout=3600)
            except subprocess.CalledProcessError:
                if result.exists():
                    result.unlink()
                # Fallback for video-only clips lacking an audio stream.
                no_audio_cmd = base_cmd + ["-an", "-t", str(duration), "-movflags", "+faststart", str(result)]
                subprocess.run(no_audio_cmd, cwd=temporary, check=True, timeout=3600)
        if not result.exists() or result.stat().st_size < 128:
            raise RuntimeError("FFmpeg không tạo được file LUT.")
        shutil.move(str(result), out)
    return str(out), 0.0


def rgb(value):
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"Mã màu không hợp lệ: {value}")
    return tuple(int(value[i:i+2], 16) / 255 for i in (1, 3, 5))


def frame_image(source, cache, kind="cert"):
    """Static brand frame stays available in the one-file workflow, without Node."""
    from PIL import Image, ImageDraw, ImageFilter
    if kind not in ("cert", "logo"):
        raise ValueError("frame phải là cert hoặc logo")
    source = Path(source)
    key = hashlib.sha256(source.read_bytes() + (kind + "#25408f" + VERSION).encode()).hexdigest()[:20]
    output = cache / f"framed_{key}.png"
    if output.exists():
        return str(output)
    with Image.open(source) as opened:
        image = opened.convert("RGBA")
    image.thumbnail((1000, 860 if kind == "cert" else 340))
    width, height = image.width + 112, image.height + 112
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((24, 30, width-24, height-18), radius=24, fill=(4, 10, 20, 160))
    canvas = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(10)))
    fill = (37, 64, 143, 245) if kind == "cert" else (248, 250, 252, 245)
    ImageDraw.Draw(canvas).rounded_rectangle((24, 24, width-24, height-24), radius=24, fill=fill,
                                             outline=(217, 155, 82, 255), width=5)
    canvas.alpha_composite(image, (56, 56))
    canvas.save(output)
    return str(output)


def wrap(text, width):
    return "\n".join("\n".join(textwrap.wrap(line, width=width, break_long_words=False, break_on_hyphens=False))
                     for line in str(text).splitlines())


def add_text(script, text, start, duration, track, y, size, color, animation, bold=False, line_width=34,
             line_spacing=8, letter_spacing=0):
    if not text:
        return
    text = wrap(text, line_width)
    if len(text.splitlines()) > 2:
        # Keep layout safe; the editor should shorten copy in a reviewed plan.
        raise ValueError(f"Chữ quá dài (>2 dòng): {text!r}. Rút gọn nội dung hoặc chia thành nhiều cảnh chữ.")
    segment = cc.TextSegment(text, cc.Timerange(us(start), us(duration)),
                             style=cc.TextStyle(size=size, bold=bold, color=rgb(color), align=1,
                                                auto_wrapping=False,
                                                letter_spacing=int(round(letter_spacing)),
                                                line_spacing=int(round(line_spacing))),
                             border=cc.TextBorder(alpha=0.65, color=(0, 0, 0), width=12),
                             shadow=cc.TextShadow(alpha=0.65, diffuse=10, distance=3),
                             clip_settings=cc.ClipSettings(transform_y=y))
    entry = choose_enum("TextIntro", animation, "渐显")
    outro = choose_enum("TextOutro", "渐隐")
    for effect in (entry, outro):
        if effect:
            optional_effect("text animation", lambda e=effect: segment.add_animation(e, duration=f"{min(0.4, duration / 4)}s"))
    script.add_segment(segment, track)


def duck_envelope(total, blocks, normal=0.35, low=0.12):
    """Merge nearby speech before ramps; all points are sorted and within the timeline."""
    merged = []
    for a, b in sorted(blocks):
        a, b = max(0.0, a), min(total, b)
        if b <= a:
            continue
        if merged and a <= merged[-1][1] + 0.65:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    points = {0.0: normal, total: normal}
    for a, b in merged:
        points[max(0, a - 0.3)] = normal
        points[a] = low
        points[b] = low
        if b < total:
            points[min(total, b + 0.35)] = normal
    return sorted(points.items())


def volume_at(points, t):
    index = bisect.bisect_right([x[0] for x in points], t) - 1
    if index < 0:
        return points[0][1]
    if index == len(points) - 1:
        return points[index][1]
    a, x = points[index]
    b, y = points[index + 1]
    return x + (y - x) * (t - a) / (b - a)


def transcribe(path, cache, model_name="small", language="vi"):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Phụ đề cần pip install -r requirements-whisper.txt") from exc
    path = Path(path)
    key = hashlib.sha256((str(path.resolve()) + str(path.stat().st_mtime_ns) + str(path.stat().st_size)
                          + model_name + language).encode()).hexdigest()[:20]
    result = cache / f"whisper_{key}.json"
    if result.exists():
        return json.loads(result.read_text(encoding="utf-8"))
    model = WhisperModel(model_name, device="cpu", compute_type="int8", download_root=str(cache / "models"))
    segments, _ = model.transcribe(str(path), language=language, word_timestamps=True, vad_filter=True)
    # Chunk by word timestamps; captions stay editable and avoid huge multi-line sentences.
    cues = []
    for segment in segments:
        words = list(segment.words or [])
        if not words and segment.text.strip():
            cues.append(dict(start=segment.start, duration=segment.end-segment.start, text=segment.text.strip()))
        chunk = []
        for word in words:
            if chunk and (len(" ".join(w.word.strip() for w in chunk)) + len(word.word) > 48 or word.end - chunk[0].start > 3.5):
                cues.append(dict(start=chunk[0].start, duration=chunk[-1].end-chunk[0].start,
                                 text=" ".join(w.word.strip() for w in chunk)))
                chunk = []
            chunk.append(word)
        if chunk:
            cues.append(dict(start=chunk[0].start, duration=chunk[-1].end-chunk[0].start,
                             text=" ".join(w.word.strip() for w in chunk)))
    cues = [c for c in cues if c["duration"] >= 1/30]
    write_json(result, cues)
    return cues


def srt_text(cues):
    def stamp(t):
        ms = round(t * 1000)
        seconds, ms = divmod(ms, 1000)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"
    return "\n".join(f"{i}\n{stamp(c['start'])} --> {stamp(c['start']+c['duration'])}\n{c['text']}\n" for i, c in enumerate(cues, 1))


def create_draft(plan, drafts, name, cache, transcript=False):
    preset = PRESETS[plan.get("genre", "corporate")]
    width, height = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080)}[plan.get("ratio", "16:9")]
    total = plan["duration"]
    # Build in memory, commit a new draft only after ALL media/effects have been prepared.
    script = cc.ScriptFile(width, height, 30, maintrack_adsorb=False)
    has_cutaways = any(ov.get("role") == "cutaway" for ov in plan.get("overlays", []))
    base_tracks = [(cc.TrackType.video, "Footage", 0)]
    if has_cutaways:
        base_tracks.append((cc.TrackType.video, "B-roll cutaways", 1))
    base_tracks += [(cc.TrackType.video, "Cinema bars", 2 if has_cutaways else 1),
                    (cc.TrackType.text, "Titles", 5), (cc.TrackType.text, "Lower thirds", 4),
                    (cc.TrackType.text, "Captions", 6), (cc.TrackType.audio, "Voice", 0),
                    (cc.TrackType.audio, "Music", 1), (cc.TrackType.filter, "Color grade", 0)]
    for kind, track, index in base_tracks:
        script.add_track(kind, track, relative_index=index)
    applied = dict(transitions=0, text_segments=0, filters=0, scene_effects=0, lut_clips=0, motion_overlays=0)
    lut = plan.get("lut")
    any_lut = bool(lut) or any(c.get("lut") for c in plan["clips"]) or any(ov.get("lut") for ov in plan.get("overlays", []))
    native_filter = choose_enum("FilterType", plan.get("filter", preset["filter"]), "自然") if not any_lut and plan.get("filter_enabled", True) else None
    clip_speech = []
    for index, item in enumerate(plan["clips"]):
        path, source_in = item["file"], item["source_in"]
        clip_lut = item.get("lut", lut)
        clip_dehaze = bool(item.get("dehaze", plan.get("dehaze", False)))
        clip_voice_enhance = bool(item.get("voice_enhance", False))
        clip_audio_fade = bool(item.get("audio_fade", False))
        if clip_lut or clip_dehaze or clip_voice_enhance or clip_audio_fade:
            path, source_in = bake_lut(
                path, source_in, item["duration"], clip_lut, cache,
                dehaze=clip_dehaze, voice_enhance=clip_voice_enhance, audio_fade=clip_audio_fade,
            )
            applied["lut_clips"] += 1
        info = media_info(path)
        clip_volume = item.get("volume", plan.get("source_volume", 0.0))
        if not info["image"] and clip_volume > 0:
            clip_speech.append((item["start"], item["start"] + item["duration"]))
        # pycapcut's base fit is contain. Cover uses a single constant scale (no jittery keyframes).
        base_fit = min(width / info["width"], height / info["height"])
        cover = max(width / info["width"], height / info["height"]) / base_fit
        fit = item.get("fit", plan.get("fit", "cover"))
        if fit not in ("cover", "contain"):
            raise ValueError("fit phải là cover hoặc contain.")
        scale = cover if fit == "cover" else 1.0
        clip = cc.VideoSegment(path, cc.Timerange(us(item["start"]), us(item["duration"])),
                               source_timerange=None if info["image"] else cc.Timerange(us(source_in), us(item["duration"])),
                               volume=clip_volume,
                               clip_settings=cc.ClipSettings(scale_x=scale, scale_y=scale,
                                                           transform_x=item.get("x", 0.0), transform_y=item.get("y", 0.0)))
        # Deliberate mix of clean cuts and transitions. A per-shot override wins.
        transition_name = item.get("transition", preset["transitions"][index % len(preset["transitions"])] if index % 3 == 2 else None)
        if index < len(plan["clips"]) - 1 and transition_name:
            transition = choose_enum("TransitionType", transition_name, "叠化")
            if transition:
                tr_target = finite(item.get("transition_duration", preset["transition"]), "transition_duration", 1 / 30)
                length = min(tr_target, item["duration"] / 3, plan["clips"][index+1]["duration"] / 3)
                clip.add_transition(transition, duration=f"{length:.6f}s")
                applied["transitions"] += 1
        if index == 0 or index == len(plan["clips"]) - 1:
            for group, effect_name in (([("IntroType", "渐显")] if index == 0 else []) +
                                       ([("OutroType", "渐隐")] if index == len(plan["clips"])-1 else [])):
                effect = choose_enum(group, effect_name)
                if effect:
                    optional_effect("clip fade", lambda e=effect: clip.add_animation(e, duration=f"{min(0.5, item['duration']/4)}s"))
        for effect_spec in item.get("effects", []):
            effect = choose_enum("VideoSceneEffectType", effect_spec["name"])
            if effect:
                clip.add_effect(effect, params=effect_spec.get("params"))
                applied["scene_effects"] += 1
        script.add_segment(clip, "Footage")
    if native_filter:
        strength = finite(plan.get("filter_strength", preset["strength"]), "filter_strength")
        if strength > 100:
            raise ValueError("filter_strength phải <= 100.")
        script.add_filter(native_filter, cc.Timerange(0, us(total)), track_name="Color grade", intensity=strength)
        applied["filters"] += 1
    if plan.get("cinema_bars", preset["bars"]) and width > height:
        from PIL import Image, ImageDraw
        bars = cache / f"cinema_bars_{width}x{height}.png"
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        band = max(0, round((height - width / 2.39) / 2))
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((0, 0, width, band), fill=(0, 0, 0, 255))
        draw.rectangle((0, height-band, width, height), fill=(0, 0, 0, 255))
        canvas.save(bars)
        script.add_segment(cc.VideoSegment(str(bars), cc.Timerange(0, us(total))), "Cinema bars")
    vertical = width < height
    for scene in plan.get("texts", []):
        center = scene.get("position", "lower") == "center"
        default_ty, default_sy = (0.12, -0.18) if center else (-0.54, -0.70)
        title_y = scene.get("title_y", default_ty)
        subtitle_y = scene.get("subtitle_y", default_sy)
        l_spacing = scene.get("line_spacing", plan.get("line_spacing", 8))
        c_spacing = scene.get("letter_spacing", plan.get("letter_spacing", 0))
        t_size = finite(scene.get("title_size", 5.2 if vertical else 6.2), "texts.title_size", 1.0)
        s_size = finite(scene.get("subtitle_size", 3.6 if vertical else 4.2), "texts.subtitle_size", 1.0)
        add_text(script, scene.get("title", ""), scene["start"], scene["duration"], "Titles", title_y,
                 t_size, scene.get("color", preset["accent"]),
                 scene.get("animation", preset["title_in"]), True, 25 if vertical else 38,
                 line_spacing=l_spacing, letter_spacing=c_spacing)
        add_text(script, scene.get("subtitle", ""), scene["start"], scene["duration"], "Lower thirds", subtitle_y,
                 s_size, scene.get("subtitle_color", "#FFFFFF"), "渐显", False, 28 if vertical else 44,
                 line_spacing=l_spacing, letter_spacing=c_spacing)
        applied["text_segments"] += bool(scene.get("title")) + bool(scene.get("subtitle"))
    regular_ov_idx = 0
    for overlay in plan.get("overlays", []):
        path = overlay["file"]
        source_in = overlay.get("source_in", 0.0)
        mode = overlay.get("mode", "native")
        is_cutaway = overlay.get("role") == "cutaway"
        needs_fade = mode == "native"
        if mode == "native" and (overlay.get("lut") or overlay.get("dehaze")):
            path, source_in = bake_lut(path, source_in, overlay["duration"], overlay.get("lut"), cache, dehaze=bool(overlay.get("dehaze", False)))
            applied["lut_clips"] += 1
        elif mode == "native" and overlay.get("frame"):
            path = frame_image(path, cache, overlay["frame"])
        elif mode in ("remotion", "hyperframes"):
            try:
                from scripts.motion_overlay import render_overlay
                path = str(render_overlay(Path(path), cache, overlay["duration"], mode))
                applied["motion_overlays"] += 1
            except (ImportError, RuntimeError, subprocess.SubprocessError, OSError) as exc:
                if plan.get("strict_overlays", False):
                    raise
                needs_fade = True
                if Path(path).suffix.lower() in IMAGE_EXTS:
                    path = frame_image(path, cache, overlay.get("frame") or "cert")
                    warn(f"{mode}: {exc}. Dùng fallback khung Pillow + fade native CapCut.")
                else:
                    warn(f"{mode}: {exc}. Giữ ảnh gốc, thêm fade native CapCut.")
        elif mode != "native":
            raise ValueError(f"Overlay mode không hợp lệ: {mode}")
        ov_info = media_info(path)
        if is_cutaway:
            track = "B-roll cutaways"
            base_fit = min(width / ov_info["width"], height / ov_info["height"])
            cover = max(width / ov_info["width"], height / ov_info["height"]) / base_fit
            ov_scale = cover if overlay.get("fit", "cover") == "cover" else overlay.get("scale", 1.0)
            ov_x, ov_y = overlay.get("x", 0.0), overlay.get("y", 0.0)
            ov_vol = overlay.get("volume", 0.0)
        else:
            regular_ov_idx += 1
            track = f"Overlay {regular_ov_idx}"
            script.add_track(cc.TrackType.video, track, relative_index=(3 if has_cutaways else 2) + regular_ov_idx - 1)
            ov_scale = overlay.get("scale", 0.5)
            ov_x, ov_y = overlay.get("x", 0), overlay.get("y", 0.25)
            ov_vol = overlay.get("volume", 1.0)
        segment = cc.VideoSegment(path, cc.Timerange(us(overlay["start"]), us(overlay["duration"])),
                                  source_timerange=None if ov_info["image"] else cc.Timerange(us(source_in), us(overlay["duration"])),
                                  volume=ov_vol,
                                  clip_settings=cc.ClipSettings(transform_x=ov_x, transform_y=ov_y,
                                                               scale_x=ov_scale, scale_y=ov_scale))
        if needs_fade:
            fade_len = min(0.3 if is_cutaway else 0.4, overlay["duration"] / 4)
            for group, entry in (("IntroType", "渐显"), ("OutroType", "渐隐")):
                effect = choose_enum(group, entry)
                if effect:
                    segment.add_animation(effect, duration=f"{fade_len}s")
        script.add_segment(segment, track)
    cues = list(plan.get("subtitles", []))
    speech = []
    voice_offset = plan.get("voice_start", 0.0)
    if plan.get("voice"):
        material = cc.AudioMaterial(plan["voice"])
        duration = material.duration / 1e6
        script.add_segment(cc.AudioSegment(material, cc.Timerange(us(voice_offset), material.duration),
                                            volume=plan.get("voice_volume", 1.0)), "Voice")
        if transcript:
            cues = [dict(c, start=c["start"] + voice_offset) for c in transcribe(plan["voice"], cache, plan.get("whisper_model", "small"))]
        speech = ([(c["start"], c["start"] + c["duration"]) for c in cues] if transcript else []) or [(voice_offset, voice_offset + duration)]
    if plan.get("speech_blocks"):
        speech = [tuple(block) for block in plan["speech_blocks"]]
    elif clip_speech:
        speech.extend(clip_speech)
    previous_end = 0.0
    for cue in cues:
        start = max(previous_end, cue["start"])
        end = min(total, cue["start"] + cue["duration"])
        if end - start < 1/30:
            continue
        add_text(script, cue["text"], start, end - start, "Captions", -0.76 if vertical else -0.8,
                 3.5 if vertical else 4.0, "#FFFFFF", "渐显", False, 26 if vertical else 44,
                 line_spacing=cue.get("line_spacing", plan.get("line_spacing", 8)),
                 letter_spacing=cue.get("letter_spacing", plan.get("letter_spacing", 0)))
        previous_end = end
    if plan.get("music"):
        material = cc.AudioMaterial(plan["music"])
        points = duck_envelope(total, speech, finite(plan.get("music_volume", 0.35), "music_volume"),
                               finite(plan.get("music_duck_volume", 0.12), "music_duck_volume"))
        cursor = 0
        while cursor < us(total):
            length = min(material.duration, us(total) - cursor)
            music = cc.AudioSegment(material, cc.Timerange(cursor, length), source_timerange=cc.Timerange(0, length), volume=1.0)
            a, b = cursor / 1e6, (cursor + length) / 1e6
            section = [(a, volume_at(points, a))] + [(t, v) for t, v in points if a < t < b] + [(b, volume_at(points, b))]
            for t, volume in section:
                music.add_keyframe(us(t-a), volume)
            fade_in = min(0.5, length/4e6) if cursor == 0 else 0
            fade_out = min(1.0, length/4e6) if cursor + length == us(total) else 0
            music.add_fade(f"{fade_in}s", f"{fade_out}s")
            script.add_segment(music, "Music")
            cursor += length
    # Never allow path traversal or overwrite an existing CapCut project.
    if not name or re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or name in (".", "..") or name.endswith((".", " ")):
        raise ValueError("Tên draft không hợp lệ.")
    destination = Path(drafts) / name
    if destination.exists():
        raise FileExistsError(f"Draft đã tồn tại; đổi --name. Không ghi đè: {destination}")
    draft = cc.DraftFolder(str(drafts)).create_draft(name, width, height, fps=30, allow_replace=False, maintrack_adsorb=False)
    try:
        script.save_path = draft.save_path
        script.save()
        if cues:
            (destination / "captions.srt").write_text(srt_text(cues), encoding="utf-8-sig")
        write_json(destination / "edit_plan.json", plan)
        write_json(destination / "build_report.json", dict(version=VERSION, applied=applied, warnings=WARNINGS,
                   note="Native effect metadata written; availability/rendering must be checked in your CapCut version."))
    except Exception:
        # Only remove the brand-new folder created by this invocation, never an existing draft.
        shutil.rmtree(destination)
        raise
    return destination, applied


def default_drafts():
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "CapCut/User Data/Projects/com.lveditor.draft"
    if sys.platform == "darwin":
        return Path.home() / "Movies/CapCut/User Data/Projects/com.lveditor.draft"
    return None


def capcut_running():
    if os.name != "nt":
        return False
    result = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", timeout=15)
    if result.returncode:
        raise RuntimeError("Không kiểm tra được CapCut đang chạy. Đóng CapCut rồi kiểm tra quyền tasklist.")
    return '"capcut.exe"' in result.stdout.casefold()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Footage -> editable CapCut timeline. Close CapCut before running.")
    parser.add_argument("--plan", type=Path, help="EDL JSON; relative paths resolve against this file")
    parser.add_argument("--footage", type=Path, help="Source folder; default: footage/ beside the script")
    parser.add_argument("--genre", choices=list(PRESETS), default=None)
    parser.add_argument("--ratio", choices=["16:9", "9:16", "1:1"], default=None)
    parser.add_argument("--duration", type=float, default=60)
    parser.add_argument("--title", default=None)
    parser.add_argument("--name", help="New draft name; existing projects are never overwritten")
    parser.add_argument("--drafts-dir", type=Path)
    parser.add_argument("--auto", action="store_true", help="Ignore embedded plan and assemble a mechanical rough cut")
    parser.add_argument("--detect-scenes", action="store_true")
    parser.add_argument("--transcribe", action="store_true", help="Caption an explicit voice file via faster-whisper")
    parser.add_argument("--lut", type=Path, help=".cube LUT; rendered to cached media before importing")
    parser.add_argument("--dry-run", action="store_true", help="Validate and write plan only; never write a CapCut draft")
    parser.add_argument("--no-install", action="store_true")
    parser.add_argument("--list-presets", action="store_true")
    args = parser.parse_args(argv)
    if args.list_presets:
        print(json.dumps(PRESETS, ensure_ascii=False, indent=2))
        return 0
    bootstrap(args.no_install)
    base = ROOT
    if args.plan:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        base = args.plan.resolve().parent
    elif EDIT_PLAN is not None and not args.auto:
        plan = json.loads(json.dumps(EDIT_PLAN))
    else:
        finite(args.duration, "duration", 1/30)
        folder = args.footage or ROOT / "footage"
        plan = auto_plan(folder, args.genre or "corporate", args.duration, args.ratio or "16:9",
                         args.title or folder.resolve().name, args.detect_scenes)
    if args.footage:
        plan["media_dir"] = str(args.footage.resolve())
    for key in ("genre", "ratio", "title"):
        if getattr(args, key) is not None:
            plan[key] = getattr(args, key)
    if args.lut:
        plan["lut"] = str(args.lut.resolve())
    plan, _ = validate_plan(plan, base)
    cache = ROOT / "editor_assets"
    cache.mkdir(exist_ok=True)
    plan_path = cache / "last_edit_plan.json"
    write_json(plan_path, plan)
    if args.dry_run:
        print(f"[OK] Plan: {len(plan['clips'])} clips, {plan['duration']:.3f}s. {plan_path}")
        return 0
    drafts = args.drafts_dir or default_drafts()
    if drafts is None or not drafts.is_dir():
        raise FileNotFoundError("Không tìm thấy CapCut Drafts. Mở CapCut tạo 1 draft rồi thoát, hoặc truyền --drafts-dir.")
    if capcut_running():
        raise RuntimeError("Hãy thoát hoàn toàn CapCut, kể cả khay hệ thống, rồi chạy lại.")
    if args.transcribe and not plan.get("voice"):
        raise ValueError("--transcribe cần voice trong plan hoặc file voice.* trong thư mục footage.")
    name = args.name or "CFT_" + plan.get("genre", "corporate") + "_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    destination, applied = create_draft(plan, drafts, name, cache, args.transcribe)
    print(f"[OK] {destination}\n{len(plan['clips'])} clips / {plan['duration']:.2f}s / {plan.get('ratio', '16:9')} / 30fps")
    print(json.dumps(applied, ensure_ascii=False))
    print("Mở CapCut > draft mới > kiểm tra footage/effect/font > Export 1080p, 30fps.")
    print("Giữ nguyên footage và editor_assets; draft tham chiếu tới các file này.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        raise SystemExit(1)
