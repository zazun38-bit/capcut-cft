#!/usr/bin/env python3
"""Generate config/cft_van_hoa_tvc_4phan.json from approved editor_assets/cft_4part_shotlist.json."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def round_frame(val: float) -> float:
    return round(round(val * 30) / 30, 4)


def main() -> int:
    shotlist = json.loads((ROOT / "editor_assets" / "cft_4part_shotlist.json").read_text(encoding="utf-8"))
    by_file = {s["file"]: s for s in shotlist["shots"] if s["role"] == "interview"}

    clips: list[dict] = []
    texts: list[dict] = []
    overlays: list[dict] = []
    cursor = 0.0

    def add_clip(spec: dict) -> tuple[float, float]:
        nonlocal cursor
        dur = round_frame(spec["duration"])
        start = round_frame(cursor)
        end = round_frame(start + dur)
        spec["duration"] = dur
        clips.append(spec)
        cursor = end
        return start, end

    def add_title_card(start: float, dur: float, title: str, subtitle: str) -> None:
        texts.append({
            "start": round_frame(start + 0.20),
            "duration": round_frame(dur - 0.40),
            "title": title,
            "subtitle": subtitle,
            "position": "center",
            "color": "#F5AB4D",
            "subtitle_color": "#F7FAFF",
            "line_spacing": 10,
            "animation": "向上滑动",
        })

    def add_lower_third(start: float, dur: float, title: str, subtitle: str) -> None:
        lt_dur = round_frame(min(5.2, max(3.6, dur - 0.80)))
        texts.append({
            "start": round_frame(start + 0.35),
            "duration": lt_dur,
            "title": title,
            "subtitle": subtitle,
            "position": "lower",
            "title_y": -0.54,
            "subtitle_y": -0.70,
            "color": "#F5AB4D",
            "subtitle_color": "#F7FAFF",
            "line_spacing": 8,
            "animation": "向上滑动",
        })

    # === PHẦN 1 — INTRO (9.00s) ===
    # Text displays 0.30s -> 4.30s; Logo displays 4.50s -> 8.70s (never overlapping).
    intro_specs = [
        ("00_Broll_Chung/AHAO2662.MP4", 99.00, 3.00, "叠化", 0.50),
        ("NDFI4765.MP4", 1.00, 3.00, "叠化", 0.50),
        ("KUTH9719.MP4", 46.80, 3.00, "闪黑", 0.65),
    ]
    for fn, src_in, dur, tr, tr_dur in intro_specs:
        add_clip({
            "file": fn,
            "role": "broll",
            "source_in": round_frame(src_in),
            "duration": dur,
            "volume": 0.0,
            "lut": "luts/clean_contrast_rec709.cube",
            "dehaze": False,
            "transition": tr,
            "transition_duration": tr_dur,
        })
    texts.append({
        "start": 0.30,
        "duration": 4.00,
        "title": "VĂN HÓA DOANH NGHIỆP CFT",
        "subtitle": "ĐỒNG LÒNG KIẾN TẠO GIÁ TRỊ BỀN VỮNG",
        "position": "center",
        "color": "#F5AB4D",
        "subtitle_color": "#F7FAFF",
        "line_spacing": 10,
        "animation": "向上滑动",
    })
    overlays.append({
        "file": "LOGO FULL COLOR.png",
        "start": 4.50,
        "duration": 4.20,
        "mode": "native",
        "frame": "logo",
        "x": 0.0,
        "y": 0.18,
        "scale": 0.36,
        "volume": 0.0,
    })

    # === PHẦN 2 — THÂN BÀI (6 CỤM BỘ PHẬN) ===
    chapters = [
        {
            "broll": ("00_Broll_Chung/AHAO2662.MP4", 5.00, 2.50),
            "title": "KHỐI SẢN XUẤT",
            "subtitle": "TRÁCH NHIỆM & CHẤT LƯỢNG TỪNG CÔNG ĐOẠN",
            "interviews": [
                ("SKXS6853.MP4", None, None, "SẢN XUẤT — VĂN PHÒNG XƯỞNG", "CHỦ ĐỘNG XỬ LÝ SỰ CỐ KỊP THỜI"),
                ("UPEQ0313.MP4", None, None, "SẢN XUẤT — NHÀ XƯỞNG", "TRÁCH NHIỆM VÌ TIẾN ĐỘ KHÁCH HÀNG"),
                ("CSNR9059.MP4", "叠化", 0.50, "SẢN XUẤT — VẬN HÀNH DÂY CHUYỀN", "PHỐI HỢP CHẤT LƯỢNG TRONG TỪNG CA"),
            ],
        },
        {
            "broll": ("NDFI4765.MP4", 10.00, 2.50),
            "title": "PHÒNG KỸ THUẬT",
            "subtitle": "CHỦ ĐỘNG CẢI TIẾN & ĐỒNG TIẾN",
            "interviews": [
                ("JWRK0543.MP4", "叠化", 0.50, "PHÒNG KỸ THUẬT", "PHỐI HỢP XỬ LÝ BỀ MẶT DÂY ĐỒNG"),
            ],
        },
        {
            "broll": ("00_Broll_Chung/AHAO2662.MP4", 18.00, 2.50),
            "title": "PHÒNG QC — QUẢN LÝ CHẤT LƯỢNG",
            "subtitle": "CHUẨN MỰC DÂY ĐỒNG ROD & WIRE",
            "interviews": [
                ("VBHK4793.MP4", "叠化", 0.50, "PHÒNG QC (PHÒNG LAB)", "GIAO TIẾP HÒA NHÃ — VÌ MỤC TIÊU CHUNG"),
            ],
        },
        {
            "broll": ("NBHW8659.MP4", 1.00, 2.50),
            "title": "BỘ PHẬN KHO VẬN",
            "subtitle": "CHỦ ĐỘNG CHIA SẺ — GIAO NHẬN CHÍNH XÁC",
            "interviews": [
                ("DJI_20261216_120415_503_video.mp4", "叠化", 0.50, "BỘ PHẬN KHO VẬN", "CHIA SẺ TỪ VIỆC NHỎ ĐẾN VIỆC LỚN"),
            ],
        },
        {
            "broll": ("00_Broll_Chung/AHAO2662.MP4", 48.00, 2.50),
            "title": "PHÒNG KINH DOANH",
            "subtitle": "TẬN TÂM PHỤC VỤ — ĐỒNG HÀNH CÙNG KHÁCH HÀNG",
            "interviews": [
                ("DJI_20261216_092048_824_video.mp4", "叠化", 0.50, "PHÒNG KINH DOANH", "ĐỒNG LÒNG ĐÁP ỨNG ĐƠN HÀNG GẤP"),
            ],
        },
        {
            "broll": ("BBDO3302.MP4", 3.00, 2.50),
            "title": "KHỐI VĂN PHÒNG CFT",
            "subtitle": "KẾ TOÁN — HCNS — VẬN HÀNH ĐỒNG TIẾN",
            "interviews": [
                ("TPVQ2738.MP4", None, None, "VĂN PHÒNG — KẾ TOÁN", "UY TÍN — CHẤT LƯỢNG — ĐỒNG TIẾN"),
                ("DHXL0069.MP4", None, None, "VĂN PHÒNG — HCNS", "ĐOÀN KẾT KIẾN TẠO GIÁ TRỊ BỀN VỮNG"),
                ("DJI_20261216_110804_062_video.mp4", "闪黑", 0.65, "VĂN PHÒNG & VẬN HÀNH CFT", "ĐỒNG HÀNH PHÁT TRIỂN — VÌ MỤC TIÊU CHUNG"),
            ],
        },
    ]

    for ch in chapters:
        b_file, b_in, b_dur = ch["broll"]
        b_start, _ = add_clip({
            "file": b_file,
            "role": "broll",
            "source_in": round_frame(b_in),
            "duration": b_dur,
            "volume": 0.0,
            "lut": "luts/copper_warm_rec709.cube",
            "dehaze": True,
            "transition": "叠化",
            "transition_duration": 0.50,
        })
        add_title_card(b_start, b_dur, ch["title"], ch["subtitle"])

        for fn, tr, tr_dur, lt_title, lt_sub in ch["interviews"]:
            shot = by_file[fn]
            iv_spec = {
                "file": shot["source_file"],
                "role": "interview",
                "source_in": round_frame(shot["answer_in"]),
                "duration": round_frame(shot["duration_sec"]),
                "volume": 1.0,
                "lut": "luts/clean_contrast_rec709.cube",
                "dehaze": False,
                "transition": tr,
            }
            if tr is not None and tr_dur is not None:
                iv_spec["transition_duration"] = tr_dur
            iv_start, _ = add_clip(iv_spec)
            add_lower_third(iv_start, shot["duration_sec"], lt_title, lt_sub)

    # === PHẦN 3 — OUTRO 1: BAN LÃNH ĐẠO CFT (14.00s) ===
    lead_shot = by_file["DJI_20261216_104018_300_video.mp4"]
    o1_start, _ = add_clip({
        "file": lead_shot["source_file"],
        "role": "interview",
        "source_in": round_frame(lead_shot["answer_in"]),
        "duration": round_frame(lead_shot["duration_sec"]),
        "volume": 1.0,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "transition": "闪黑",
        "transition_duration": 0.65,
    })
    add_lower_third(o1_start, lead_shot["duration_sec"], "BAN LÃNH ĐẠO CFT", "TRI ÂN TẬP THỂ — VỮNG BƯỚC VĂN HÓA CFT")

    # === PHẦN 4 — OUTRO 2: END CARD ĐIỆN ẢNH (8.00s) ===
    o2_shot = next(s for s in shotlist["shots"] if s["part"] == 4)
    o2_start, _ = add_clip({
        "file": o2_shot["file"],
        "role": "broll",
        "source_in": round_frame(o2_shot["answer_in"]),
        "duration": round_frame(o2_shot["duration_sec"]),
        "volume": 0.0,
        "lut": "luts/copper_warm_rec709.cube",
        "dehaze": True,
        "transition": None,
    })
    overlays.append({
        "file": "LOGO FULL COLOR.png",
        "start": round_frame(o2_start + 0.30),
        "duration": round_frame(o2_shot["duration_sec"] - 0.60),
        "mode": "native",
        "frame": "logo",
        "x": 0.0,
        "y": 0.24,
        "scale": 0.36,
        "volume": 0.0,
    })
    texts.append({
        "start": round_frame(o2_start + 0.30),
        "duration": round_frame(o2_shot["duration_sec"] - 0.60),
        "title": "CFT VINA COPPER",
        "subtitle": "CHUẨN MỰC CHẤT LƯỢNG — VỮNG BƯỚC TƯƠNG LAI",
        "position": "center",
        "title_y": -0.22,
        "subtitle_y": -0.40,
        "color": "#F5AB4D",
        "subtitle_color": "#F7FAFF",
        "line_spacing": 10,
        "animation": "向上滑动",
    })

    plan = {
        "version": 3,
        "media_dir": "../footage",
        "genre": "cinematic",
        "ratio": "16:9",
        "fps": 30,
        "cinema_bars": True,
        "filter_enabled": False,
        "source_volume": 0.0,
        "music": "the_mountain-trailer-cinematic-593077.mp3",
        "music_volume": 0.38,
        "music_duck_volume": 0.11,
        "auto_duck_clips": True,
        "line_spacing": 8,
        "letter_spacing": 0,
        "clips": clips,
        "texts": texts,
        "overlays": overlays,
    }
    out = ROOT / "config" / "cft_van_hoa_tvc_4phan.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Config: {out} | clips={len(clips)} | texts={len(texts)} | overlays={len(overlays)} | total={cursor:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
