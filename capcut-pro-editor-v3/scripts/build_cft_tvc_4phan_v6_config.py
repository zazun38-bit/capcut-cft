#!/usr/bin/env python3
"""Generate config/cft_van_hoa_tvc_4phan_v6.json with anti-stutter CFR V6 assets and WDIT4469 positive quote."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import capcut_editor as editor  # noqa: E402


def rf(v: float) -> float:
    return round(round(v * 30) / 30, 4)


def main() -> int:
    editor.bootstrap(no_install=True)
    shotlist = json.loads((ROOT / "editor_assets" / "cft_v4_shotlist.json").read_text(encoding="utf-8"))
    by_stt = {s["stt"]: s for s in shotlist["shots"]}

    # Replace STT 11 ("khách hàng trả hàng") with positive quote WDIT4469_v6.mp4 (248.00 -> 263.40 = 15.40s).
    by_stt[11] = {
        **by_stt[11],
        "source_file": "editor_assets/voice_cleaned/WDIT4469_v6.mp4",
        "in": 0.0,
        "out": 15.40,
        "duration_sec": 15.40,
        "orig_ref": "WDIT4469.MP4 [248.00s->263.40s]",
        "note": "Thì chị thấy nếu như mà lãnh đạo mà tạo điều kiện cởi mở với mình thì mình thấy đi làm nó happy, nó thoải mái, hoặc khi mình gặp vấn đề gì thì mình cũng dễ dàng trao đổi với lại cấp trên mình.",
    }

    intro_dur = rf(editor.media_info(ROOT / "editor_assets" / "cft_intro_cinematic_v6.mp4")["duration"])
    bgd_dur = rf(editor.media_info(ROOT / "editor_assets" / "ban_giam_doc_single_take_v6.mp4")["duration"])
    outro_dur = rf(editor.media_info(ROOT / "editor_assets" / "cft_outro_cinematic_v6.mp4")["duration"])

    clips: list[dict] = []
    texts: list[dict] = []
    cursor = 0.0

    def add_clip(spec: dict) -> tuple[float, float]:
        nonlocal cursor
        dur = rf(spec["duration"])
        start = rf(cursor)
        end = rf(start + dur)
        spec["duration"] = dur
        clips.append(spec)
        cursor = end
        return start, end

    def add_lower_third(start: float, dur: float, title: str, subtitle: str, lt_dur: float = 3.50) -> None:
        show_dur = rf(min(lt_dur, max(2.8, dur - 0.50)))
        texts.append({
            "start": rf(start + 0.25),
            "duration": show_dur,
            "title": title,
            "subtitle": subtitle,
            "position": "lower",
            "title_y": -0.62,
            "subtitle_y": -0.76,
            "title_size": 4.8,
            "subtitle_size": 3.4,
            "color": "#F5AB4D",
            "subtitle_color": "#F7FAFF",
            "line_spacing": 6,
            "animation": "向上滑动",
        })

    # === PHẦN 1 — INTRO CINEMATIC V6 (~13.0s) ===
    add_clip({
        "file": "../editor_assets/cft_intro_cinematic_v6.mp4",
        "role": "brand_card",
        "source_in": 0.0,
        "duration": intro_dur,
        "volume": 0.0,
        "fit": "cover",
        "transition": "叠化",
        "transition_duration": 0.40,
    })

    # === PHẦN 2 — THÂN BÀI (13 INTERVIEW CLIPS, NO BAN TRIEN KHAI VH, POSITIVE WDIT4469) ===
    # Enable voice_enhance on clips whose raw/prev mean_db was < -21.0 dB so 100% pass [-21.0, -14.0] dB.
    p2_specs = [
        (2, None, None, "SẢN XUẤT — VĂN PHÒNG XƯỞNG", "CHỦ ĐỘNG XỬ LÝ SỰ CỐ KỊP THỜI", True),
        (3, None, None, "SẢN XUẤT — NHÀ XƯỞNG", "TRÁCH NHIỆM VÌ TIẾN ĐỘ KHÁCH HÀNG", True),
        (4, None, None, "SẢN XUẤT — VẬN HÀNH DÂY CHUYỀN", "PHỐI HỢP CHẤT LƯỢNG TRONG TỪNG CA", False),
        (5, None, None, "SẢN XUẤT — XƯỞNG ĐÚC / CÁN", "ĐỘNG LỰC & GẮN KẾT TẬP THỂ CFT", False),
        (6, "叠化", 0.40, "SẢN XUẤT — PHÒNG ĐIỀU KHIỂN", "CHIA SẺ RÕ RÀNG — CÙNG TÌM RỦI RO", True),
        (7, "叠化", 0.40, "PHÒNG KỸ THUẬT", "PHỐI HỢP XỬ LÝ BỀ MẶT DÂY ĐỒNG", True),
        (8, "叠化", 0.40, "PHÒNG QC (PHÒNG LAB)", "GIAO TIẾP HÒA NHÃ — VÌ MỤC TIÊU CHUNG", False),
        (9, "叠化", 0.40, "BỘ PHẬN KHO VẬN", "CHIA SẺ TỪ VIỆC NHỎ ĐẾN VIỆC LỚN", False),
        (10, "叠化", 0.40, "PHÒNG KINH DOANH", "XÂY DỰNG UY TÍN BỀN VỮNG VỚI KHÁCH HÀNG", True),
        (11, None, None, "PHÒNG KẾ TOÁN", "MÔI TRƯỜNG CỞI MỞ — GẮN KẾT ĐỒNG HÀNH", False),
        (12, None, None, "PHÒNG KẾ TOÁN", "LẮNG NGHE & TÌM GIẢI PHÁP PHÙ HỢP", False),
        (14, None, None, "VĂN PHÒNG — HCNS", "ĐOÀN KẾT KIẾN TẠO GIÁ TRỊ BỀN VỮNG", False),
        (15, "闪黑", 0.50, "VĂN PHÒNG & VẬN HÀNH CFT", "ĐỒNG HÀNH PHÁT TRIỂN — ĐỒNG TIẾN", True),
    ]
    for stt, tr, tr_dur, lt_title, lt_sub, need_ve in p2_specs:
        shot = by_stt[stt]
        clip_spec = {
            "file": f"../{shot['source_file']}",
            "role": "interview",
            "speaker_label": f"{lt_title} ({Path(shot['source_file']).name})",
            "source_in": rf(shot["in"]),
            "duration": rf(shot["duration_sec"]),
            "volume": 1.0,
            "lut": "luts/clean_contrast_rec709.cube",
            "dehaze": False,
            "audio_fade": True,
            "voice_enhance": need_ve,
            "fit": "cover",
            "transition": tr,
        }
        if tr is not None and tr_dur is not None:
            clip_spec["transition_duration"] = tr_dur
        st, _ = add_clip(clip_spec)
        add_lower_third(st, shot["duration_sec"], lt_title, lt_sub, lt_dur=3.50)

    # === PHẦN 3 — OUTRO 1: BAN GIÁM ĐỐC SINGLE TAKE V6 ===
    o1_start, _ = add_clip({
        "file": "../editor_assets/ban_giam_doc_single_take_v6.mp4",
        "role": "leadership",
        "speaker_label": "BAN LÃNH ĐẠO CFT (ban_giam_doc_single_take_v6.mp4)",
        "source_in": 0.0,
        "duration": bgd_dur,
        "volume": 1.0,
        "fit": "contain",
        "x": 0.0,
        "y": 0.0,
        "transition": "叠化",
        "transition_duration": 0.50,
    })
    add_lower_third(
        o1_start,
        bgd_dur,
        "BAN LÃNH ĐẠO CFT",
        "ĐỒNG HÀNH — ĐỒNG LÒNG VÌ MỤC TIÊU CHUNG",
        lt_dur=4.50,
    )

    # === PHẦN 4 — OUTRO 2: END CARD CINEMATIC V6 (~16.5s) ===
    add_clip({
        "file": "../editor_assets/cft_outro_cinematic_v6.mp4",
        "role": "brand_card",
        "source_in": 0.0,
        "duration": outro_dur,
        "volume": 0.0,
        "fit": "cover",
        "transition": None,
    })

    plan = {
        "version": 3,
        "media_dir": "../footage",
        "genre": "cinematic",
        "ratio": "16:9",
        "fps": 30,
        "cinema_bars": False,
        "filter_enabled": False,
        "source_volume": 0.0,
        "music": "the_mountain-trailer-cinematic-593077.mp3",
        "music_volume": 0.44,
        "music_duck_volume": 0.09,
        "auto_duck_clips": True,
        "line_spacing": 6,
        "letter_spacing": 0,
        "clips": clips,
        "texts": texts,
    }
    out = ROOT / "config" / "cft_van_hoa_tvc_4phan_v6.json"
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Config V6: {out} | clips={len(clips)} | texts={len(texts)} | total={cursor:.2f}s (intro={intro_dur}s, bgd={bgd_dur}s, outro={outro_dur}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
