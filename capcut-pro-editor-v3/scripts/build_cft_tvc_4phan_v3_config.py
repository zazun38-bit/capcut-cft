#!/usr/bin/env python3
"""Build config/cft_van_hoa_tvc_4phan_v3.json (0% B-roll, cinema_bars=false, clean Lower-thirds)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def rf(val: float) -> float:
    return round(round(val * 30) / 30, 4)


def main() -> int:
    shotlist = json.loads((ROOT / "editor_assets" / "cft_v3_no_broll_shotlist.json").read_text(encoding="utf-8"))
    by_stt = {s["stt"]: s for s in shotlist["shots"]}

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

    # === PHẦN 1 — INTRO ĐỘC LẬP (5.00s) ===
    p1_start, _ = add_clip({
        "file": "../editor_assets/cft_intro_clean.png",
        "role": "brand_card",
        "source_in": 0.0,
        "duration": 5.00,
        "volume": 0.0,
        "fit": "cover",
        "transition": "叠化",
        "transition_duration": 0.50,
    })
    texts.append({
        "start": rf(p1_start + 0.30),
        "duration": 4.40,
        "title": "VĂN HÓA DOANH NGHIỆP CFT",
        "subtitle": "UY TÍN — CHẤT LƯỢNG — ĐỒNG TIẾN",
        "position": "center",
        "title_y": -0.25,
        "subtitle_y": -0.45,
        "title_size": 6.2,
        "subtitle_size": 4.2,
        "color": "#25408F",
        "subtitle_color": "#0B192C",
        "line_spacing": 8,
        "animation": "向上滑动",
    })

    # === PHẦN 2 — THÂN BÀI: CÁC BỘ PHẬN PHÁT BIỂU NỐI TIẾP (0% B-ROLL) ===
    # STT 2..11 from shotlist V3.
    p2_specs = [
        # Cụm Sản xuất (clean cut bên trong, 叠化 0.4s sang bộ phận kế tiếp)
        (2, None, None, "SẢN XUẤT — VĂN PHÒNG XƯỞNG", "CHỦ ĐỘNG XỬ LÝ SỰ CỐ KỊP THỜI"),
        (3, None, None, "SẢN XUẤT — NHÀ XƯỞNG", "TRÁCH NHIỆM VÌ TIẾN ĐỘ KHÁCH HÀNG"),
        (4, "叠化", 0.40, "SẢN XUẤT — VẬN HÀNH DÂY CHUYỀN", "PHỐI HỢP CHẤT LƯỢNG TRONG TỪNG CA"),
        # Kỹ thuật -> QC -> Kho vận -> Kinh doanh -> Văn phòng
        (5, "叠化", 0.40, "PHÒNG KỸ THUẬT", "PHỐI HỢP XỬ LÝ BỀ MẶT DÂY ĐỒNG"),
        (6, "叠化", 0.40, "PHÒNG QC (PHÒNG LAB)", "GIAO TIẾP HÒA NHÃ — VÌ MỤC TIÊU CHUNG"),
        (7, "叠化", 0.40, "BỘ PHẬN KHO VẬN", "CHIA SẺ TỪ VIỆC NHỎ ĐẾN VIỆC LỚN"),
        (8, "叠化", 0.40, "PHÒNG KINH DOANH", "XÂY DỰNG UY TÍN BỀN VỮNG VỚI KHÁCH HÀNG"),
        # Cụm Văn phòng (clean cut bên trong, 叠化 0.5s vào Ban Giám đốc CFT)
        (9, None, None, "VĂN PHÒNG — KẾ TOÁN", "UY TÍN — CHẤT LƯỢNG — ĐỒNG TIẾN"),
        (10, None, None, "VĂN PHÒNG — HCNS", "ĐOÀN KẾT KIẾN TẠO GIÁ TRỊ BỀN VỮNG"),
        (11, "叠化", 0.50, "VĂN PHÒNG & VẬN HÀNH CFT", "ĐỒNG HÀNH PHÁT TRIỂN — VÌ MỤC TIÊU CHUNG"),
    ]
    for stt, tr, tr_dur, lt_title, lt_sub in p2_specs:
        shot = by_stt[stt]
        clip_spec = {
            "file": f"../{shot['source_file']}",
            "role": "interview",
            "speaker_label": shot["department"],
            "source_in": rf(shot["in"]),
            "duration": rf(shot["duration_sec"]),
            "volume": 1.0,
            "lut": "luts/clean_contrast_rec709.cube",
            "dehaze": False,
            "audio_fade": True,
            "voice_enhance": stt in (9, 11),
            "fit": "cover",
            "transition": tr,
        }
        if tr is not None and tr_dur is not None:
            clip_spec["transition_duration"] = tr_dur
        st, _ = add_clip(clip_spec)
        add_lower_third(st, shot["duration_sec"], lt_title, lt_sub, lt_dur=3.50)

    # === PHẦN 3 — OUTRO 1: BAN GIÁM ĐỐC CFT (leadership_smooth.mp4) ===
    lead_shot = by_stt[12]
    o1_start, _ = add_clip({
        "file": "../editor_assets/leadership_smooth.mp4",
        "role": "leadership",
        "speaker_label": "Ban Giám đốc CFT",
        "source_in": 0.0,
        "duration": rf(lead_shot["duration_sec"]),
        "volume": 1.0,
        "fit": "cover",
        "x": 0.0,
        "y": 0.0,
        "transition": "叠化",
        "transition_duration": 0.50,
    })
    add_lower_third(
        o1_start,
        lead_shot["duration_sec"],
        "BAN LÃNH ĐẠO CFT",
        "ĐỒNG HÀNH — ĐỒNG LÒNG VÌ MỤC TIÊU CHUNG",
        lt_dur=4.00,
    )

    # === PHẦN 4 — OUTRO 2: END CARD ĐIỆN ẢNH (7.00s) ===
    o2_start, _ = add_clip({
        "file": "../editor_assets/cft_outro_cinematic.png",
        "role": "brand_card",
        "source_in": 0.0,
        "duration": 7.00,
        "volume": 0.0,
        "fit": "cover",
        "transition": None,
    })
    texts.append({
        "start": rf(o2_start + 0.30),
        "duration": 6.40,
        "title": "CFT VINA COPPER",
        "subtitle": "CHUẨN MỰC CHẤT LƯỢNG — VỮNG BƯỚC TƯƠNG LAI",
        "position": "center",
        "title_y": -0.22,
        "subtitle_y": -0.40,
        "title_size": 6.2,
        "subtitle_size": 4.2,
        "color": "#F5AB4D",
        "subtitle_color": "#F7FAFF",
        "line_spacing": 8,
        "animation": "向上滑动",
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
        "music_volume": 0.36,
        "music_duck_volume": 0.10,
        "auto_duck_clips": True,
        "line_spacing": 6,
        "letter_spacing": 0,
        "clips": clips,
        "texts": texts,
    }
    out = ROOT / "config" / "cft_van_hoa_tvc_4phan_v3.json"
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Config V3: {out} | clips={len(clips)} | texts={len(texts)} | total={cursor:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
