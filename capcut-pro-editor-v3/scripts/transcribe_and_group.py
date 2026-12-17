#!/usr/bin/env python3
"""Transcribe cleaned speech clips with faster-whisper (small, vi), reclassify
machine-noise clips to KHONG_THOAI_BROLL, group interviews by department, and
select a 125s–150s storyboard highlighting CFT cultural behaviors & positive
improvements.

Outputs:
  - editor_assets/transcripts_cache/<stem>.json (per-clip cached Whisper output)
  - editor_assets/department_storyboard.json    (grouped transcripts + 125–150s storyboard)
  - Updates editor_assets/voice_audit_report.json for noise-only clips -> KHONG_THOAI_BROLL
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import numpy as np

# Use standard HTTPS download instead of hf_xet CAS Rust client (avoids xethub proxy/network errors).
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v", ".avi", ".webm"}
CACHE_SCHEMA_VERSION = "v1_small_vi"

# Common Whisper hallucinations on Vietnamese / YouTube / silent-hum audio.
HALLUCINATION_SUBSTRINGS = (
    "hãy subscribe",
    "đăng ký kênh",
    "nhấn chuông",
    "ghiền mì gõ",
    "la la school",
    "cảm ơn các bạn đã theo dõi",
    "cảm ơn các bạn đã xem",
    "cảm ơn quý vị đã theo dõi",
    "cảm ơn quý vị và các bạn",
    "hẹn gặp lại các bạn trong những video",
    "phụ đề bởi",
    "subtitles by",
    "amara.org",
    "like và share",
)

# Off-camera director / interviewer questions & crew cues that must NOT appear inside chosen quotes.
DIRECTOR_CUE_PATTERNS = (
    r"\b(quay lại|làm lại|bắt đầu nhé|1\s*2\s*3|một hai ba|cắt nhé|ok cắt|cắt đúng đó|action|đôi nháp|nói lại câu)\b",
    r"\b(chạm cái mít|nhìn xuống đây|nhìn vô đây|mặt bớt căng|mặt bất căng|tạm biệt|xin hết|em xin hết|cảm ơn anh|cảm ơn em)\b",
    r"\b(em muốn hỏi|thôi em hỏi|em hỏi nha|cho em hỏi|chị hỏi lại|nói tươi gì cho nó hay|đừng có over)\b",
    r"\b(khi bạn gặp lại thì thế nào|khi nói về điều đó thì em cảm thấy|có nhận thấy những giá trị|chị có thấy là|anh có thấy là|giá trị cốt đổi nào|giá trị cốt lõi nào)\b",
    r"\b(không ạ\?|như thế nào\?|cái gì\?|từ gì\?|ví dụ cụ thể\?|được hệ một ví dụ|trước đây thì sao\?|khác gì với trước đây\?)\b",
    r"^(alo|a lô|ờm|ừm|à ờ|test mic|hello|dạ\.$|ok\.?$)\b",
)

# Clips where every surviving utterance is only mic-check / crew coaching / gibberish (no real answer).
CREW_ONLY_CLIP_PATTERNS = (
    r"chạm cái mít cao lên",
    r"chín con mùi mùi",
    r"em đặt mình đây chung chung luôn đi",
    r"^là nói gì vậy hả",
)

VIETNAMESE_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]",
    re.IGNORECASE,
)
COMMON_VI_WORDS = {
    "tôi", "em", "anh", "chị", "mình", "chúng", "công", "ty", "bộ", "phận",
    "phòng", "xưởng", "sản", "xuất", "chất", "lượng", "kỹ", "thuật", "văn",
    "hóa", "làm", "việc", "cải", "thiện", "thay", "đổi", "tích", "cực",
    "an", "toàn", "đồng", "nghiệp", "hỗ", "trợ", "cft", "nhà", "máy",
}

# Normalize frequent Whisper phonetic spellings of CFT terms for readable display & accurate matching.
PHONETIC_FIXES: list[tuple[str, str]] = [
    (r"\b(siếp tí|siệp tí|siếc ti|xịt ti|xếp ti|xíu ti|tài chiếc-t|sip\s*ti|sipt|sipp|chipt|nmct|chị ti)\b", "CFT"),
    (r"\b(anh em|tại|lãnh đạo|của)\s+city\b", r"\1 CFT"),
    (r"\b(văn hóa dân nghiệp|văn hóa dính nghiệp|văn hóa danh nghiệp|văn hóa dịch nghiệp|văn hoái hình nghiệp|băng hoái hình nghiệp|văn hỏi do nghiệp|phan hóa doanh nghiệp|phan hóa dân nghiệp|phân hóa dân hiệp|dân quá dịch nghiệp|dân quái dân nghiệp|bên hóa đức nhịp|quanh hoại trách nhiệm)\b", "văn hóa doanh nghiệp"),
    (r"\b(phong tây trình kỳ toán|tây chuyện kỳ tỏa anh)\b", "Phòng Tài chính Kế toán"),
    (r"\b(kỳ toàn trưởng|kỳ toán trưởng|kế toàn trưởng)\b", "Kế toán trưởng"),
    (r"\b(kỳ toán|kỳ toàn|kể tỏ án|các tòán)\b", "kế toán"),
    (r"\b(hạp tỏán)\b", "hạch toán"),
    (r"\b(sẵn sứ|sẵn sức|thẳng sức|thẳng xuất)\b", "sản xuất"),
    (r"\b(kỳ thuật|thị thuật)\b", "kỹ thuật"),
    (r"\b(quý sĩ)\b", "QC"),
    (r"\b(đông tiên|đông tiền|đồng tín|đồng tiếng|đồng tiếc)\b", "Đồng Tiến"),
    (r"\b(giá trì cốt lỗi|giả trì cốt loại|giả trị cốt lỏi|giả trị cốt lòi|giá trị cốt đổi)\b", "giá trị cốt lõi"),
    (r"\b(ban lạnh đào|ban lèn đào|bán lành đảo|bán lệnh đạo|ban lệnh đào|bát lạnh đào|ban lai dao)\b", "Ban Lãnh đạo"),
    (r"\b(đông long)\b", "đồng lòng"),
    (r"\b(đông nghiệp|độc nghiệp)\b", "đồng nghiệp"),
    (r"\b(chất nhiệm|chắc nhiệm)\b", "trách nhiệm"),
]

# Department taxonomy & weighted keyword patterns (applied on phonetically normalized text).
DEPARTMENT_RULES: list[tuple[str, list[tuple[str, float]]]] = [
    (
        "Ban Lãnh đạo CFT",
        [
            (r"\b(thay mặt cho lãnh đạo|thay mặt cho ban lãnh đạo|đại diện cho lãnh đạo|đã diện cho lãnh đạo)\b", 8.0),
            (r"\b(đội dẫn đường|đội xung kích|đòi xung kích)\b", 5.0),
        ],
    ),
    (
        "Kỹ thuật",
        [
            (r"\b(phòng kỹ thuật|bộ phận kỹ thuật|về mặt kỹ thuật|đóng góp của kỹ thuật|dự án của kỹ thuật)\b", 6.0),
            (r"\b(bảo trì|bảo dưỡng|cơ điện|máy cán|sự cố bề mặt dây)\b", 4.5),
            (r"\bkỹ thuật\b", 2.5),
        ],
    ),
    (
        "Kho vận",
        [
            (r"\b(quy trình xuất hàng|giao nhận hàng|kiểm hàng|bên giao hàng|kho vận|xuất nhập kho|thủ kho)\b", 5.5),
            (r"\b(xuất hàng|giao hàng|đếm hàng|xe nâng|đóng gói)\b", 3.5),
        ],
    ),
    (
        "QC",
        [
            (r"\b(bộ phận qc|phòng qc|quản lý chất lượng|kiểm tra chất lượng|kcs|qa)\b", 6.0),
            (r"\b(sự cố về chất lượng|sự cố và chất lượng|vấn đề bởi chất lượng|chất lượng trong công việc được giao)\b", 4.5),
            (r"\b(tiêu chuẩn chất lượng|sự hài lòng cho khách hàng)\b", 3.0),
        ],
    ),
    (
        "Văn phòng (Kế toán)",
        [
            (r"\b(phòng tài chính kế toán|bộ phận kế toán|phòng kế toán|kế toán trưởng|công việc kế toán)\b", 6.5),
            (r"\b(hạch toán|tỷ giá|tị giá|báo cáo.*lệch số|bị lật số|tính tiền)\b", 5.0),
            (r"\bkế toán\b", 3.5),
        ],
    ),
    (
        "Văn phòng (HCNS)",
        [
            (r"\b(phòng ad|nhân sự|hành chính|hcns|trình văn bản|xem văn bản|chương trình đào tạo)\b", 5.5),
            (r"\b(ban triển khai dự án|bán truyền khai dự án|ban văn hóa|ban ban hóa|thẻ ghi nhận|thể ghi nhận)\b", 4.0),
        ],
    ),
    (
        "Sản xuất",
        [
            (r"\b(khu vực sản xuất|dưới sản xuất|anh em sản xuất|phòng sản xuất|xưởng sản xuất|bộ phận sản xuất)\b", 6.0),
            (r"\b(quản lý dưới nhà máy|làm thêm giờ.*lô hàng|sản xuất cái lô hàng|anh em công nhân|nhà xưởng|lò đúc|kéo dây)\b", 4.5),
            (r"\b(sản xuất|xưởng)\b", 2.2),
        ],
    ),
]

INTRO_MARKERS_RE = re.compile(
    r"\b(tên là|xin chào|hiện đang|đang công tác|làm việc tại|bộ phận|phòng|khu vực|xưởng|thay mặt cho|thành viên trong ban)\b",
    re.IGNORECASE,
)

CULTURE_KEYWORDS: list[tuple[str, float]] = [
    (r"\b(văn hóa doanh nghiệp|văn hóa|hành vi|giá trị cốt lõi|cft|đồng tiến)\b", 3.4),
    (r"\b(cải thiện|cải tiến|thay đổi|tích cực|rõ nét|tốt hơn|hiệu quả|nhanh hơn|rõ ràng hơn)\b", 3.0),
    (r"\b(phối hợp|hỗ trợ|đoàn kết|chia sẻ|lắng nghe|thấu hiểu|đồng hành|đồng lòng|gắn kết)\b", 2.8),
    (r"\b(chủ động|trách nhiệm|làm gương|ghi nhận|tận tâm|chuyên nghiệp|an toàn)\b", 2.5),
    (r"\b(trước đây|bây giờ|hiện nay|mục tiêu chung|khách hàng)\b", 2.0),
]

DEPARTMENT_ORDER = [
    "Sản xuất",
    "Kỹ thuật",
    "QC",
    "Kho vận",
    "Văn phòng (Kế toán)",
    "Văn phòng (HCNS)",
    "Văn phòng & Vận hành CFT",
    "Ban Lãnh đạo CFT",
]


def configure_console_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def load_whisper_model(model_name: str, download_root: Path):
    import ctranslate2
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model

    download_root.mkdir(parents=True, exist_ok=True)
    model_dir = download_model(model_name, cache_dir=str(download_root))
    if ctranslate2.get_cuda_device_count() > 0:
        try:
            model = WhisperModel(
                model_dir,
                device="cuda",
                compute_type="float16",
            )
            # Smoke-test CUDA cublas/cudnn DLL availability on 0.5s silence.
            segs, _ = model.transcribe(np.zeros(8000, dtype=np.float32), language="vi")
            list(segs)
            print(f"[MODEL] faster-whisper '{model_name}' chạy trên CUDA (float16).", file=sys.stderr)
            return model, "cuda"
        except Exception as exc:
            print(f"[MODEL] CUDA không khả dụng ({exc}); chuyển sang CPU int8.", file=sys.stderr)

    threads = max(4, (os.cpu_count() or 8) - 2)
    model = WhisperModel(
        model_dir,
        device="cpu",
        compute_type="int8",
        cpu_threads=threads,
    )
    print(f"[MODEL] faster-whisper '{model_name}' chạy trên CPU int8 (threads={threads}).", file=sys.stderr)
    return model, "cpu"


def is_hallucination_or_noise_segment(seg: dict) -> bool:
    text = (seg.get("text") or "").strip()
    if not text:
        return True
    lower = text.casefold()
    if any(bad in lower for bad in HALLUCINATION_SUBSTRINGS):
        return True
    if seg.get("avg_logprob", 0.0) < -1.25:
        return True
    if seg.get("no_speech_prob", 0.0) > 0.72 and seg.get("avg_logprob", 0.0) < -0.85:
        return True
    if seg.get("compression_ratio", 1.0) > 2.45:
        return True
    words = re.findall(r"\w+", lower)
    if not words:
        return True
    # Repeated single/dual token loop (e.g. "ờ ờ ờ ờ ờ").
    if len(words) >= 5 and len(set(words)) <= 2:
        return True
    return False


def normalize_phonetics(text: str) -> str:
    cleaned = text
    for pat, repl in PHONETIC_FIXES:
        cleaned = re.sub(pat, repl, cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def is_interviewer_or_cue_segment(text: str) -> bool:
    raw = text.strip()
    lower = raw.casefold()
    if raw.endswith("?"):
        return True
    for pat in DIRECTOR_CUE_PATTERNS:
        if re.search(pat, lower):
            return True
    return False


def has_meaningful_vietnamese(segments: list[dict]) -> bool:
    if not segments:
        return False
    full_text = " ".join(s["text"].strip() for s in segments).strip()
    lower_full = full_text.casefold()
    if any(re.search(pat, lower_full) for pat in CREW_ONLY_CLIP_PATTERNS):
        return False
    answer_segs = [s for s in segments if not is_interviewer_or_cue_segment(s["text"])]
    if not answer_segs:
        return False
    answer_text = " ".join(s["text"].strip() for s in answer_segs).strip()
    words = re.findall(r"[\wÀ-ỹ]+", answer_text.casefold())
    if len(words) < 10:
        return False
    speech_dur = sum(max(0.0, s["end"] - s["start"]) for s in answer_segs)
    if speech_dur < 2.5:
        return False
    has_diacritics = bool(VIETNAMESE_DIACRITIC_RE.search(answer_text))
    common_hits = sum(1 for w in words if w in COMMON_VI_WORDS)
    if not has_diacritics and common_hits < 2:
        return False
    return True


def resolve_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decode_audio_16k_f32(media_path: Path, ffmpeg_exe: str) -> np.ndarray:
    """Decode audio stream directly to 16 kHz mono float32 via FFmpeg (bypasses PyAV 19 API break)."""
    cmd = [
        ffmpeg_exe, "-hide_banner", "-loglevel", "error", "-nostdin",
        "-vn", "-i", str(media_path),
        "-ac", "1", "-ar", "16000", "-f", "f32le", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True, timeout=300)
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def transcribe_clip(model_loader, media_path: Path, cache_dir: Path, ffmpeg_exe: str) -> list[dict]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    stat = media_path.stat()
    sig = hashlib.sha256(
        f"{media_path.name}|{stat.st_size}|{stat.st_mtime_ns}|{CACHE_SCHEMA_VERSION}".encode("utf-8")
    ).hexdigest()[:16]
    cache_file = cache_dir / f"{media_path.stem}_{sig}.json"
    if cache_file.is_file():
        return json.loads(cache_file.read_text(encoding="utf-8"))["segments"]

    model = model_loader()
    audio_arr = decode_audio_16k_f32(media_path, ffmpeg_exe)
    raw_segments, _ = model.transcribe(
        audio_arr,
        language="vi",
        beam_size=3,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=450, speech_pad_ms=220),
        condition_on_previous_text=False,
        word_timestamps=True,
    )
    serialized = []
    for seg in raw_segments:
        words = [
            {
                "word": w.word,
                "start": round(float(w.start), 2),
                "end": round(float(w.end), 2),
                "prob": round(float(getattr(w, "probability", 1.0)), 3),
            }
            for w in (seg.words or [])
        ]
        serialized.append(
            {
                "start": round(float(seg.start), 2),
                "end": round(float(seg.end), 2),
                "text": seg.text.strip(),
                "avg_logprob": round(float(seg.avg_logprob), 3),
                "no_speech_prob": round(float(seg.no_speech_prob), 3),
                "compression_ratio": round(float(seg.compression_ratio), 3),
                "words": words,
            }
        )

    cache_file.write_text(
        json.dumps({"file": media_path.name, "segments": serialized}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return serialized


def classify_department(segments: list[dict]) -> tuple[str, str]:
    """Detect speaker department and extract self-introduction snippet if present."""
    scores: dict[str, float] = defaultdict(float)
    intro_snippet = ""

    for idx, seg in enumerate(segments):
        if is_interviewer_or_cue_segment(seg["text"]):
            continue
        norm_text = normalize_phonetics(seg["text"])
        lower = norm_text.casefold()
        is_early = idx < 5 or seg["start"] <= 35.0
        has_intro = bool(INTRO_MARKERS_RE.search(lower))
        if has_intro and not intro_snippet and len(norm_text) >= 10:
            intro_snippet = norm_text

        weight_mult = 2.6 if (is_early and has_intro) else (1.5 if is_early else 1.0)
        for dept, patterns in DEPARTMENT_RULES:
            for pat, base_w in patterns:
                hits = len(re.findall(pat, lower))
                if hits:
                    scores[dept] += base_w * weight_mult * min(hits, 2)

    if not scores:
        return "Văn phòng & Vận hành CFT", intro_snippet
    best_dept = max(scores.items(), key=lambda kv: kv[1])[0]
    return best_dept, intro_snippet


def score_candidate_window(window_segs: list[dict], total_duration: float) -> float:
    if any(is_interviewer_or_cue_segment(s["text"]) for s in window_segs):
        return -1e9
    raw_text = " ".join(s["text"].strip() for s in window_segs).strip()
    norm_text = normalize_phonetics(raw_text)
    lower = norm_text.casefold()
    dur = window_segs[-1]["end"] - window_segs[0]["start"]
    if dur < 9.5 or dur > 24.2:
        return -1e9

    for pat in DIRECTOR_CUE_PATTERNS:
        if re.search(pat, lower):
            return -1e9

    words = re.findall(r"[\wÀ-ỹ]+", lower)
    if len(words) < 20:
        return -1e9
    wps = len(words) / max(dur, 0.1)
    if wps < 1.5 or wps > 5.0:
        return -1e9

    # Internal dead air check: avoid windows with huge silent gaps (> 2.8s) inside a soundbite.
    max_gap = 0.0
    for a, b in zip(window_segs, window_segs[1:]):
        max_gap = max(max_gap, b["start"] - a["end"])
    if max_gap > 2.8:
        return -1e9

    score = 0.0
    matched_groups = 0
    for pat, weight in CULTURE_KEYWORDS:
        matches = len(re.findall(pat, lower))
        if matches:
            matched_groups += 1
            score += weight * min(matches, 3)

    score += matched_groups * 2.2

    # Reward sweet-spot soundbite length (13s - 20s) & confident Whisper logprob.
    if 12.5 <= dur <= 20.5:
        score += 5.0
    elif 10.0 <= dur <= 22.5:
        score += 2.5

    avg_lp = sum(s.get("avg_logprob", -0.5) for s in window_segs) / len(window_segs)
    score += max(-3.0, min(4.0, (avg_lp + 0.50) * 6.0))

    # Slight penalty for heavy internal pauses, ellipsis hesitations, or incomplete clause boundaries.
    score -= max(0.0, max_gap - 1.0) * 1.6
    if raw_text.endswith("..."):
        return -1e9
    if "..." in raw_text:
        score -= 3.5
    if re.match(r"^(và|thì để|còn thay vì|mà chỉ|nhưng mà thay vì|ở các)\b", lower):
        score -= 2.5
    if re.search(r"\b(thì|mà|là|nhưng|vì|để|của|với)\s*[,.]?\s*$", lower) or raw_text.endswith(","):
        score -= 7.5
    if raw_text.endswith((".", "!")):
        score += 2.5

    return round(score, 3)


def extract_best_windows(
    clip_info: dict, segments: list[dict], max_windows: int = 2
) -> list[dict]:
    """Find top non-overlapping 7s–23s speech windows per interview clip."""
    duration = clip_info["duration_sec"]
    candidates: list[dict] = []
    n = len(segments)

    for i in range(n):
        for j in range(i, n):
            win = segments[i : j + 1]
            span = win[-1]["end"] - win[0]["start"]
            if span > 24.0:
                break
            sc = score_candidate_window(win, duration)
            if sc <= -1e8:
                continue
            # Snap to 1/30s frame grid with gentle speech breathing room.
            src_in = max(0.0, round((win[0]["start"] - 0.15) * 30) / 30)
            src_out = min(duration, round((win[-1]["end"] + 0.25) * 30) / 30)
            sel_dur = round(src_out - src_in, 2)
            if sel_dur < 6.5 or sel_dur > 24.5:
                continue
            raw_quote = re.sub(r"\s+", " ", " ".join(s["text"].strip() for s in win).strip())
            quote = normalize_phonetics(raw_quote)
            candidates.append(
                {
                    "file": clip_info["file"],
                    "cleaned_file": clip_info["cleaned_file"],
                    "department": clip_info["department"],
                    "speaker_intro": clip_info["speaker_intro"],
                    "source_in": round(src_in, 2),
                    "source_out": round(src_out, 2),
                    "selected_duration_sec": sel_dur,
                    "main_quote": quote,
                    "raw_whisper_quote": raw_quote,
                    "score": sc,
                }
            )

    # Fallback if a short valid speech clip had no 6.5s+ window meeting strict rules.
    if not candidates and segments:
        usable = [
            s for s in segments
            if not any(re.search(p, s["text"].casefold()) for p in DIRECTOR_CUE_PATTERNS)
        ] or segments
        win = []
        for s in usable:
            if win and (s["end"] - win[0]["start"] > 20.0 or s["start"] - win[-1]["end"] > 3.5):
                break
            win.append(s)
        if win:
            src_in = max(0.0, round((win[0]["start"] - 0.15) * 30) / 30)
            src_out = min(duration, round((win[-1]["end"] + 0.25) * 30) / 30)
            sel_dur = round(src_out - src_in, 2)
            if sel_dur >= 3.5:
                quote = re.sub(r"\s+", " ", " ".join(s["text"].strip() for s in win).strip())
                candidates.append(
                    {
                        "file": clip_info["file"],
                        "cleaned_file": clip_info["cleaned_file"],
                        "department": clip_info["department"],
                        "speaker_intro": clip_info["speaker_intro"],
                        "source_in": round(src_in, 2),
                        "source_out": round(src_out, 2),
                        "selected_duration_sec": sel_dur,
                        "main_quote": quote,
                        "score": 0.1,
                    }
                )

    candidates.sort(key=lambda c: c["score"], reverse=True)
    chosen: list[dict] = []
    for cand in candidates:
        if any(
            not (cand["source_out"] <= prev["source_in"] - 1.0 or cand["source_in"] >= prev["source_out"] + 1.0)
            for prev in chosen
        ):
            continue
        chosen.append(cand)
        if len(chosen) >= max_windows:
            break
    return chosen


def quote_too_similar(candidate: dict, chosen_list: list[dict], threshold: float = 0.42) -> bool:
    """Prevent selecting multiple takes of the exact same speech."""
    w_a = set(re.findall(r"[\wÀ-ỹ]+", candidate["main_quote"].casefold()))
    if not w_a:
        return True
    for prev in chosen_list:
        w_b = set(re.findall(r"[\wÀ-ỹ]+", prev["main_quote"].casefold()))
        if not w_b:
            continue
        jaccard = len(w_a & w_b) / len(w_a | w_b)
        if jaccard >= threshold:
            return True
    return False


def assemble_storyboard(
    interview_clips: list[dict], min_total: float = 125.0, max_total: float = 150.0, target: float = 138.0
) -> list[dict]:
    """Select diverse high-scoring interview bites across departments totaling 125s–150s."""
    by_dept_primary: dict[str, list[dict]] = defaultdict(list)
    secondary_pool: list[dict] = []

    for clip in interview_clips:
        wins = clip["candidate_windows"]
        if not wins:
            continue
        by_dept_primary[clip["department"]].append(wins[0])
        for extra in wins[1:]:
            secondary_pool.append(extra)

    for dept in by_dept_primary:
        by_dept_primary[dept].sort(key=lambda w: w["score"], reverse=True)

    selection_priority = [
        "Sản xuất",
        "Kỹ thuật",
        "QC",
        "Kho vận",
        "Văn phòng (Kế toán)",
        "Văn phòng (HCNS)",
        "Ban Lãnh đạo CFT",
        "Văn phòng & Vận hành CFT",
    ]
    ordered_depts = [d for d in selection_priority if d in by_dept_primary] + [
        d for d in sorted(by_dept_primary) if d not in selection_priority
    ]

    selected: list[dict] = []
    total = 0.0

    # Pass 1: Round-robin top primary clip from each department (max 1 take for Ban Lãnh đạo closing).
    cursors = {d: 0 for d in ordered_depts}
    made_progress = True
    while made_progress and total < target:
        made_progress = False
        for dept in ordered_depts:
            if dept == "Ban Lãnh đạo CFT" and any(s["department"] == "Ban Lãnh đạo CFT" for s in selected):
                continue
            idx = cursors[dept]
            pool = by_dept_primary[dept]
            while idx < len(pool):
                cand = pool[idx]
                idx += 1
                if quote_too_similar(cand, selected):
                    continue
                if total + cand["selected_duration_sec"] <= max_total:
                    selected.append(cand)
                    total = round(total + cand["selected_duration_sec"], 2)
                    made_progress = True
                    break
            cursors[dept] = idx
            if total >= target and total >= min_total:
                break

    # Pass 2: If still under min_total (125s), pull remaining primary clips or secondary bites by score.
    if total < min_total:
        leftovers = []
        for dept in ordered_depts:
            if dept == "Ban Lãnh đạo CFT" and any(s["department"] == "Ban Lãnh đạo CFT" for s in selected):
                continue
            leftovers.extend(by_dept_primary[dept][cursors[dept] :])
        leftovers.extend(secondary_pool)
        leftovers.sort(key=lambda w: w["score"], reverse=True)
        for cand in leftovers:
            if total >= min_total and total >= target:
                break
            if quote_too_similar(cand, selected):
                continue
            if total + cand["selected_duration_sec"] <= max_total:
                selected.append(cand)
                total = round(total + cand["selected_duration_sec"], 2)

    # Sort final storyboard by logical department arc (Sản xuất -> Kỹ thuật -> QC -> Kho vận -> Văn phòng -> Ban Lãnh đạo).
    dept_rank = {d: i for i, d in enumerate(DEPARTMENT_ORDER)}
    selected.sort(key=lambda c: (dept_rank.get(c["department"], 99), -c["score"], c["file"], c["source_in"]))
    for idx, item in enumerate(selected, 1):
        item["stt"] = idx
    return selected


def build_summary_table(selected: list[dict]) -> str:
    lines = [
        "| STT | Tên file | Bộ phận | Thời lượng chọn | Nội dung phát biểu chính |",
        "|---:|:---|:---|---:|:---|",
    ]
    for item in selected:
        tc = f"{item['selected_duration_sec']:.2f}s (`{item['source_in']:.1f}s–{item['source_out']:.1f}s`)"
        quote = item["main_quote"].replace("|", "/")
        lines.append(
            f"| {item['stt']} | `{item['file']}` | {item['department']} | {tc} | {quote} |"
        )
    return "\n".join(lines)


def main(argv=None) -> int:
    configure_console_utf8()
    parser = argparse.ArgumentParser(description="Transcribe cleaned voices and group by CFT department.")
    parser.add_argument("--audit", type=Path, default=ROOT / "editor_assets/voice_audit_report.json")
    parser.add_argument("--footage", type=Path, default=ROOT / "footage")
    parser.add_argument("--assets", type=Path, default=ROOT / "editor_assets")
    parser.add_argument("--min-duration", type=float, default=125.0)
    parser.add_argument("--max-duration", type=float, default=150.0)
    args = parser.parse_args(argv)

    audit_path = args.audit.resolve()
    footage_dir = args.footage.resolve()
    assets_dir = args.assets.resolve()
    cache_dir = assets_dir / "transcripts_cache"

    if not audit_path.is_file():
        raise FileNotFoundError(f"Chưa có báo cáo kiểm toán âm thanh: {audit_path}")

    audit_data = json.loads(audit_path.read_text(encoding="utf-8"))
    broll_dir = footage_dir / "00_Broll_Chung"
    broll_stems: set[str] = set()
    if broll_dir.is_dir():
        for p in broll_dir.rglob("*"):
            if p.is_file() and p.suffix.lower() in VIDEO_EXTS:
                broll_stems.add(p.stem.casefold())
    for rec in audit_data.get("records", []):
        rel_parts = Path(rec["file"]).parts
        if len(rel_parts) > 1 and any(part.casefold() == "00_broll_chung" for part in rel_parts[:-1]):
            broll_stems.add(Path(rec["file"]).stem.casefold())

    candidates = []
    skipped_broll_dups = []
    for rec in audit_data.get("records", []):
        orig_status = rec.get("previous_status") or rec.get("status")
        if orig_status not in ("THOAI_OK", "THOAI_NHO_DA_KICH"):
            continue
        stem = Path(rec["file"]).stem.casefold()
        if stem in broll_stems:
            skipped_broll_dups.append(rec["file"])
            continue
        cleaned_rel = rec.get("cleaned_file") or f"editor_assets/voice_cleaned/{Path(rec['file']).stem}.mp4"
        cleaned_path = (ROOT / cleaned_rel).resolve()
        if not cleaned_path.is_file():
            raise FileNotFoundError(f"Thiếu file voice_cleaned: {cleaned_path}")
        candidates.append((rec, cleaned_path))

    print(
        f"[1/3] Bỏ qua file trùng 00_Broll_Chung: {skipped_broll_dups}. "
        f"Bắt đầu bóc băng {len(candidates)} clip bằng faster-whisper (small, vi) ...",
        file=sys.stderr,
    )
    ffmpeg_exe = resolve_ffmpeg()
    model_holder = {"model": None, "device": "cpu (cached)"}

    def get_model():
        if model_holder["model"] is None:
            model_holder["model"], model_holder["device"] = load_whisper_model("small", assets_dir / "models")
        return model_holder["model"]

    interview_clips: list[dict] = []
    reclassified_broll: list[dict] = []
    reclassified_files: set[str] = set()

    for idx, (rec, cleaned_path) in enumerate(candidates, 1):
        orig_status = rec.get("previous_status") or rec["status"]
        raw_segs = transcribe_clip(get_model, cleaned_path, cache_dir, ffmpeg_exe)
        valid_segs = [s for s in raw_segs if not is_hallucination_or_noise_segment(s)]
        if not has_meaningful_vietnamese(valid_segs):
            reclassified_files.add(rec["file"])
            raw_preview = " ".join(s["text"] for s in raw_segs).strip()
            reclassified_broll.append(
                {
                    "file": rec["file"],
                    "cleaned_file": rec.get("cleaned_file"),
                    "duration_sec": rec["duration_sec"],
                    "previous_status": orig_status,
                    "new_status": "KHONG_THOAI_BROLL",
                    "raw_whisper_preview": raw_preview[:160],
                    "reason": "Chỉ có tiếng ồn máy móc / nhắc máy hậu trường, không có câu phát biểu tiếng Việt có nghĩa",
                }
            )
            print(
                f"  [{idx:02d}/{len(candidates)}] {rec['file']} -> KHONG_THOAI_BROLL (ồn máy/không rõ thoại)",
                file=sys.stderr,
            )
            continue

        dept, intro = classify_department(valid_segs)
        full_text = re.sub(r"\s+", " ", " ".join(s["text"] for s in valid_segs).strip())
        clip_entry = {
            "file": rec["file"],
            "cleaned_file": rec.get("cleaned_file"),
            "duration_sec": rec["duration_sec"],
            "mean_volume_db": rec.get("mean_volume_db"),
            "status": orig_status,
            "department": dept,
            "speaker_intro": intro,
            "speech_segment_count": len(valid_segs),
            "full_transcript": full_text,
            "segments": [
                {"start": s["start"], "end": s["end"], "text": s["text"], "avg_logprob": s["avg_logprob"]}
                for s in valid_segs
            ],
        }
        clip_entry["candidate_windows"] = extract_best_windows(clip_entry, valid_segs, max_windows=2)
        interview_clips.append(clip_entry)
        print(
            f"  [{idx:02d}/{len(candidates)}] {rec['file']} -> {dept} ({len(valid_segs)} câu)",
            file=sys.stderr,
        )

    # Update voice_audit_report.json statuses for noise-only clips -> KHONG_THOAI_BROLL.
    for rec in audit_data.get("records", []):
        orig_status = rec.get("previous_status") or rec["status"]
        if rec["file"] in reclassified_files:
            rec["previous_status"] = orig_status
            rec["status"] = "KHONG_THOAI_BROLL"
            rec["note"] = "Tự động chuyển sang KHONG_THOAI_BROLL sau faster-whisper (ồn máy móc / không có thoại tiếng Việt có nghĩa)"
        elif "previous_status" in rec:
            rec["status"] = rec.pop("previous_status")
            rec["note"] = ""
    audit_data["counts"] = {
        "THOAI_OK": sum(1 for r in audit_data["records"] if r["status"] == "THOAI_OK"),
        "THOAI_NHO_DA_KICH": sum(1 for r in audit_data["records"] if r["status"] == "THOAI_NHO_DA_KICH"),
        "KHONG_THOAI_BROLL": sum(1 for r in audit_data["records"] if r["status"] == "KHONG_THOAI_BROLL"),
    }
    audit_data["whisper_reclassified_broll_count"] = len(reclassified_files)
    audit_path.write_text(json.dumps(audit_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("[2/3] Đang phân nhóm bộ phận & chọn các đoạn phát biểu văn hóa CFT (125s–150s) ...", file=sys.stderr)
    selected = assemble_storyboard(
        interview_clips,
        min_total=args.min_duration,
        max_total=args.max_duration,
        target=(args.min_duration + args.max_duration) / 2.0,
    )
    total_selected = round(sum(c["selected_duration_sec"] for c in selected), 2)

    dept_summary: dict[str, dict] = {}
    for clip in interview_clips:
        d = clip["department"]
        info = dept_summary.setdefault(d, {"interview_files": [], "selected_count": 0, "selected_duration_sec": 0.0})
        info["interview_files"].append(clip["file"])
    for sel in selected:
        d = sel["department"]
        info = dept_summary.setdefault(d, {"interview_files": [], "selected_count": 0, "selected_duration_sec": 0.0})
        info["selected_count"] += 1
        info["selected_duration_sec"] = round(info["selected_duration_sec"] + sel["selected_duration_sec"], 2)

    storyboard = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "whisper_model": "small",
        "whisper_device": model_holder["device"],
        "language": "vi",
        "excluded_broll_duplicates": skipped_broll_dups,
        "scanned_cleaned_count": len(candidates),
        "valid_interview_clip_count": len(interview_clips),
        "reclassified_broll_count": len(reclassified_broll),
        "target_duration_range_sec": [args.min_duration, args.max_duration],
        "total_selected_duration_sec": total_selected,
        "selected_clip_count": len(selected),
        "departments_summary": dept_summary,
        "selected_clips": selected,
        "reclassified_broll": reclassified_broll,
        "all_interview_clips": [
            {k: v for k, v in c.items() if k != "candidate_windows"}
            for c in interview_clips
        ],
    }

    out_json = assets_dir / "department_storyboard.json"
    out_json.write_text(json.dumps(storyboard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[3/3] Đã lưu {out_json} | Đã chọn {len(selected)} đoạn = {total_selected:.2f}s "
        f"(mục tiêu {args.min_duration:.0f}–{args.max_duration:.0f}s)\n",
        file=sys.stderr,
    )
    print(build_summary_table(selected))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
