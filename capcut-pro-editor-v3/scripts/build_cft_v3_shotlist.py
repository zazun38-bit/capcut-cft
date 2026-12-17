#!/usr/bin/env python3
"""Build V3 no-B-roll 4-part Shot List (editor_assets/cft_v3_no_broll_shotlist.json & .md)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import capcut_editor as editor  # noqa: E402


def rf(v: float) -> float:
    return round(round(v * 30) / 30, 2)


SHOTS_V3 = [
    {
        "stt": 1,
        "part": 1,
        "part_label": "Phần 1 — Intro Logo độc lập",
        "role": "brand_card",
        "asset_type": "pillow_image_step2",
        "department": "Intro (Thương hiệu CFT)",
        "file": "cft_intro_brand_bg.png",
        "source_file": "editor_assets/cft_intro_brand_bg.png",
        "in": 0.0,
        "out": 4.8,
        "volume": 0.0,
        "note": "Chỉ dùng ảnh nền thương hiệu CFT sạch (tạo bằng Pillow ở Bước 2) + LOGO FULL COLOR.png độc lập, không có video nhân vật phía sau.",
    },
    {
        "stt": 2,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Sản xuất (Văn phòng xưởng)",
        "file": "SKXS6853.MP4",
        "source_file": "editor_assets/voice_cleaned/SKXS6853.mp4",
        "in": 62.70,
        "out": 71.70,
        "volume": 1.0,
        "note": "Ví dụ một tình huống gì xảy ra trong đêm khuya, mọi người vẫn có trách nhiệm là sẽ tự chạy vào để giải quyết sự cố đó nhanh nhất có thể.",
    },
    {
        "stt": 3,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Sản xuất (Nhà xưởng)",
        "file": "UPEQ0313.MP4",
        "source_file": "editor_assets/voice_cleaned/UPEQ0313.mp4",
        "in": 83.00,
        "out": 96.70,
        "volume": 1.0,
        "note": "Vì phòng sản xuất, các anh em ở lại làm thêm giờ thì anh em cũng nhận thấy trách nhiệm và cũng ở lại làm sản xuất ra để hàng đi kịp giao cho khách hàng cho đúng tiến độ.",
    },
    {
        "stt": 4,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Sản xuất (Vận hành dây chuyền)",
        "file": "CSNR9059.MP4",
        "source_file": "editor_assets/voice_cleaned/CSNR9059.mp4",
        "in": 37.27,
        "out": 46.37,
        "volume": 1.0,
        "note": "Nhưng hiện nay, tôi thấy mọi người thay đổi tích cực hơn, quan tâm nhiều hơn đến tinh thần phối hợp, trách nhiệm và chất lượng trong công việc được giao.",
    },
    {
        "stt": 5,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Kỹ thuật",
        "file": "JWRK0543.MP4",
        "source_file": "editor_assets/voice_cleaned/JWRK0543.mp4",
        "in": 112.53,
        "out": 127.63,
        "volume": 1.0,
        "note": "Mình có sự cố bề mặt dây đồng không được đẹp. Lúc đó, tất cả phòng Kỹ thuật, Sản xuất, QC tập trung vào giải quyết.",
    },
    {
        "stt": 6,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "QC (Phòng Lab)",
        "file": "VBHK4793.MP4",
        "source_file": "editor_assets/voice_cleaned/VBHK4793.mp4",
        "in": 13.07,
        "out": 28.60,
        "volume": 1.0,
        "note": "Sau thời gian công ty triển khai văn hóa doanh nghiệp thì tôi nhận thấy là anh em đã chú trọng hơn trong việc giao tiếp cũng như là phối hợp với nhau trong công việc để thực hiện tốt mục tiêu chung của công ty.",
    },
    {
        "stt": 7,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Kho vận",
        "file": "DJI_20261216_120415_503_video.mp4",
        "source_file": "editor_assets/voice_cleaned/DJI_20261216_120415_503_video.mp4",
        "in": 34.00,
        "out": 48.20,
        "volume": 1.0,
        "note": "Ngày xưa cũng một công việc đó nhưng mà một mình anh làm thì có thể lúng túng chưa được nhanh, chưa được thuận lợi; thì bây giờ mọi người chủ động và chia sẻ với anh trong công việc từ việc nhỏ đến việc to.",
    },
    {
        "stt": 8,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Phòng Kinh doanh (Clip mới JWMA7502[1])",
        "file": "JWMA7502[1].MP4",
        "source_file": "editor_assets/voice_cleaned/JWMA7502[1].mp4",
        "in": 730.80,
        "out": 745.43,
        "volume": 1.0,
        "note": "Em mong muốn sự tốt đẹp này sẽ tiếp tục, tiếp diễn trong năm 2027 và nhiều năm về sau nữa để cho CFT càng lúc trở nên thành công và uy tín hơn trong mắt khách hàng. (Đã chừa 0.3s trước & 0.4s sau).",
    },
    {
        "stt": 9,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Văn phòng (Kế toán)",
        "file": "TPVQ2738.MP4",
        "source_file": "editor_assets/voice_cleaned/TPVQ2738.mp4",
        "in": 16.47,
        "out": 28.87,
        "volume": 1.0,
        "note": "Em xin phép được chia sẻ câu chuyện trong bộ phận kế toán với chủ đề 3 giá trị cốt lõi Uy tín, Chất lượng và Đồng Tiến.",
    },
    {
        "stt": 10,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Văn phòng (HCNS)",
        "file": "DHXL0069.MP4",
        "source_file": "editor_assets/voice_cleaned/DHXL0069.mp4",
        "in": 123.80,
        "out": 134.20,
        "volume": 1.0,
        "note": "Nếu được chọn một từ hay nhất ở công ty thì tôi sẽ chọn từ đoàn kết.",
    },
    {
        "stt": 11,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Văn phòng & Vận hành CFT",
        "file": "DJI_20261216_110804_062_video.mp4",
        "source_file": "editor_assets/voice_cleaned/DJI_20261216_110804_062_video.mp4",
        "in": 35.93,
        "out": 42.13,
        "volume": 1.0,
        "note": "Em sẽ chọn Đồng Tiến vì bây giờ chúng ta là đồng hành cùng phát triển và đồng lòng vì mục tiêu chung.",
    },
    {
        "stt": 12,
        "part": 3,
        "part_label": "Phần 3 — Outro 1 (Ban Giám đốc CFT)",
        "role": "interview",
        "department": "Ban Giám đốc CFT",
        "file": "DJI_20261216_115545_824_video.mp4",
        "source_file": "editor_assets/voice_cleaned/DJI_20261216_115545_824_video.mp4",
        "in": 60.60,
        "out": 83.53,
        "volume": 1.0,
        "note": "Xin gửi lời cảm ơn đến toàn thể anh em cán bộ công nhân viên luôn đồng lòng, đồng hành với lãnh đạo của công ty trong việc xây dựng văn hóa doanh nghiệp, giúp cho văn hóa doanh nghiệp của CFT ngày càng phát triển và bền vững. Xin cảm ơn. (Đã chừa 0.3s trước & 0.4s sau; YAVG=161.6, góc chính diện cân logo CFT).",
    },
    {
        "stt": 13,
        "part": 4,
        "part_label": "Phần 4 — Outro 2 (End Card điện ảnh)",
        "role": "brand_card",
        "asset_type": "pillow_image_step2",
        "department": "Outro 2 (End Card CFT VINA COPPER)",
        "file": "cft_outro_endcard_bg.png",
        "source_file": "editor_assets/cft_outro_endcard_bg.png",
        "in": 0.0,
        "out": 7.0,
        "volume": 0.0,
        "note": "Ảnh nền End Card điện ảnh CFT sạch (tạo bằng Pillow ở Bước 2) + Cinema bars + Logo & thông điệp CFT VINA COPPER — CHUẨN MỰC CHẤT LƯỢNG — VỮNG BƯỚC TƯƠNG LAI.",
    },
]


def main() -> int:
    editor.bootstrap(no_install=True)
    rows = []
    total = 0.0
    for s in SHOTS_V3:
        t_in = rf(s["in"])
        dur = rf(s["out"] - s["in"])
        t_out = round(t_in + dur, 2)
        if s["role"] == "interview":
            p = ROOT / s["source_file"]
            assert p.is_file(), f"Missing cleaned audio video: {p}"
            info = editor.media_info(p)
            assert t_out <= info["duration"] + 0.001, f"Out > duration for {p}: {t_out} > {info['duration']}"
            assert s["volume"] == 1.0
        rows.append({
            **s,
            "in": t_in,
            "out": t_out,
            "duration_sec": dur,
        })
        total = round(total + dur, 2)

    part_totals = {f"part_{p}": round(sum(r["duration_sec"] for r in rows if r["part"] == p), 2) for p in (1, 2, 3, 4)}
    payload = {
        "project": "CFT_VanHoa_TVC_V3_NoBroll",
        "ratio": "16:9",
        "fps": 30,
        "broll_count": 0,
        "total_duration_sec": total,
        "part_durations_sec": part_totals,
        "shots": rows,
    }
    json_out = ROOT / "editor_assets" / "cft_v3_no_broll_shotlist.json"
    json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Shot List V3 (0% B-Roll, Tinh Gọn 4 Phần) — CFT Văn Hóa Doanh Nghiệp",
        "",
        f"- **Tổng thời lượng**: **{total:.2f}s** (`Phần 1 Intro`: `{part_totals['part_1']:.2f}s` | `Phần 2 Thân bài`: `{part_totals['part_2']:.2f}s` | `Phần 3 BGĐ`: `{part_totals['part_3']:.2f}s` | `Phần 4 End Card`: `{part_totals['part_4']:.2f}s`).",
        "- **B-roll**: `0` clip (đã loại bỏ 100% B-roll mở chương và B-roll xen giữa).",
        "",
        "| STT | Phần (1-4) | Bộ phận / Vai trò | Tên file nguồn | Mốc cắt (In -> Out / s) | Volume | Nội dung nguyên văn / Ghi chú |",
        "|---:|:---|:---|:---|:---|---:|:---|",
    ]
    for r in rows:
        md_lines.append(
            f"| {r['stt']} | {r['part_label']} | {r['department']} | `{r['source_file']}` | `{r['in']:.2f}s -> {r['out']:.2f}s` ({r['duration_sec']:.2f}s) | `{r['volume']}` | {r['note']} |"
        )
    md_out = ROOT / "editor_assets" / "cft_v3_no_broll_shotlist.md"
    md_out.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[OK] V3 Total: {total:.2f}s | Parts: {part_totals} | B-roll: 0 | Saved: {json_out} & {md_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
