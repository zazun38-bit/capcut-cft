#!/usr/bin/env python3
"""Build Shot List V4 (editor_assets/cft_v4_shotlist.json & .md) — 0% B-roll, missing voices + expanded Ketoan + complete BGĐ."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import capcut_editor as editor  # noqa: E402

RE_MEAN = re.compile(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")
RE_MAX = re.compile(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")


def rf(v: float) -> float:
    return round(round(v * 30) / 30, 2)


SHOTS_V4 = [
    {
        "stt": 1,
        "part": 1,
        "part_label": "Phần 1 — Intro",
        "role": "brand_card",
        "department": "Intro (Thương hiệu CFT)",
        "file": "cft_intro_clean.png",
        "source_file": "editor_assets/cft_intro_clean.png",
        "in": 0.0,
        "out": 5.0,
        "orig_ref": "Pillow 1920x1080",
        "volume": 0.0,
        "note": "Ảnh nền gradient thương hiệu CFT + LOGO FULL COLOR.png sạch sẽ, không che nhân vật.",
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
        "orig_ref": "SKXS6853.MP4 [62.70s->71.70s]",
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
        "orig_ref": "UPEQ0313.MP4 [83.00s->96.70s]",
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
        "orig_ref": "CSNR9059.MP4 [37.27s->46.37s]",
        "volume": 1.0,
        "note": "Nhưng hiện nay, tôi thấy mọi người thay đổi tích cực hơn, quan tâm nhiều hơn đến tinh thần phối hợp, trách nhiệm và chất lượng trong công việc được giao.",
    },
    {
        "stt": 5,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "is_new_v4": True,
        "department": "Sản xuất — Xưởng đúc/cán (Bổ sung KUTH9719)",
        "file": "KUTH9719.MP4",
        "source_file": "editor_assets/voice_cleaned/KUTH9719_v4.mp4",
        "in": 0.0,
        "out": 9.95,
        "orig_ref": "KUTH9719.MP4 [5.05s->15.00s]",
        "volume": 1.0,
        "note": "Những thay đổi tích cực đó giúp tôi thấy thêm động lực, tinh thần trách nhiệm và sự gắn kết làm việc tại CFT.",
    },
    {
        "stt": 6,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "is_new_v4": True,
        "department": "Sản xuất — Phòng Điều khiển (Bổ sung NDFI4765)",
        "file": "NDFI4765.MP4",
        "source_file": "editor_assets/voice_cleaned/NDFI4765_v4.mp4",
        "in": 0.0,
        "out": 15.60,
        "orig_ref": "NDFI4765.MP4 [2.80s->18.40s]",
        "volume": 1.0,
        "note": "Là sếp chỉ cặn kẽ và chia sẻ rõ ràng hơn và cùng nhau tìm ra những mối rủi ro và chỉ cho anh em.",
    },
    {
        "stt": 7,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Kỹ thuật",
        "file": "JWRK0543.MP4",
        "source_file": "editor_assets/voice_cleaned/JWRK0543.mp4",
        "in": 112.53,
        "out": 127.63,
        "orig_ref": "JWRK0543.MP4 [112.53s->127.63s]",
        "volume": 1.0,
        "note": "Mình có sự cố bề mặt dây đồng không được đẹp. Lúc đó, tất cả phòng Kỹ thuật, Sản xuất, QC tập trung vào giải quyết.",
    },
    {
        "stt": 8,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "QC (Phòng Lab)",
        "file": "VBHK4793.MP4",
        "source_file": "editor_assets/voice_cleaned/VBHK4793.mp4",
        "in": 13.07,
        "out": 28.60,
        "orig_ref": "VBHK4793.MP4 [13.07s->28.60s]",
        "volume": 1.0,
        "note": "Sau thời gian công ty triển khai văn hóa doanh nghiệp thì tôi nhận thấy là anh em đã chú trọng hơn trong việc giao tiếp cũng như là phối hợp với nhau trong công việc để thực hiện tốt mục tiêu chung của công ty.",
    },
    {
        "stt": 9,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Kho vận",
        "file": "DJI_20261216_120415_503_video.mp4",
        "source_file": "editor_assets/voice_cleaned/DJI_20261216_120415_503_video.mp4",
        "in": 34.00,
        "out": 48.20,
        "orig_ref": "DJI_20261216_120415_503_video.mp4 [34.00s->48.20s]",
        "volume": 1.0,
        "note": "Ngày xưa cũng một công việc đó nhưng mà một mình anh làm thì có thể lúng túng chưa được nhanh, chưa được thuận lợi; thì bây giờ mọi người chủ động và chia sẻ với anh trong công việc từ việc nhỏ đến việc to.",
    },
    {
        "stt": 10,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Phòng Kinh doanh",
        "file": "JWMA7502[1].MP4",
        "source_file": "editor_assets/voice_cleaned/JWMA7502[1].mp4",
        "in": 730.80,
        "out": 745.43,
        "orig_ref": "JWMA7502[1].MP4 [730.80s->745.43s]",
        "volume": 1.0,
        "note": "Em mong muốn sự tốt đẹp này sẽ tiếp tục, tiếp diễn trong năm 2027 và nhiều năm về sau nữa để cho CFT càng lúc trở nên thành công và uy tín hơn trong mắt khách hàng.",
    },
    {
        "stt": 11,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "is_new_v4": True,
        "department": "Văn phòng — Kế toán Nữ (Bổ sung WDIT4469)",
        "file": "WDIT4469.MP4",
        "source_file": "editor_assets/voice_cleaned/WDIT4469_v4.mp4",
        "in": 0.0,
        "out": 15.65,
        "orig_ref": "WDIT4469.MP4 [43.00s->58.65s]",
        "volume": 1.0,
        "note": "Các phòng đã chủ động ngồi lại với nhau để tìm ra cái cách mà mình xử lý cái lô hàng khách hàng trả lại; khi cùng nhau ngồi lại đưa ra cách xử lý như vậy thì công việc giải quyết nhanh.",
    },
    {
        "stt": 12,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "is_ketoan_expanded": True,
        "department": "Văn phòng — Kế toán (Mở rộng Đoạn 1)",
        "file": "TPVQ2738.MP4",
        "source_file": "editor_assets/voice_cleaned/ketoan_tpvq_v4.mp4",
        "in": 0.0,
        "out": 11.00,
        "orig_ref": "TPVQ2738.MP4 [75.55s->86.55s]",
        "volume": 1.0,
        "note": "Qua đấy em cũng rút được bài học để là mình sẽ luôn luôn lắng nghe và cùng tìm ra những giải pháp phù hợp để giải quyết công việc nó tốt hơn.",
    },
    {
        "stt": 13,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "is_ketoan_expanded": True,
        "department": "Văn phòng — Kế toán & Ban Triển khai VH (Mở rộng Đoạn 2)",
        "file": "TUUE2808.MP4",
        "source_file": "editor_assets/voice_cleaned/ketoan_tuue_v4.mp4",
        "in": 0.0,
        "out": 11.35,
        "orig_ref": "TUUE2808.MP4 [59.60s->70.95s]",
        "volume": 1.0,
        "note": "Tất cả những cái rào cản, những cái lợi ích cá nhân sẽ được bỏ qua một bên, và tất cả cùng đồng lòng vì một mục tiêu chung của CFT.",
    },
    {
        "stt": 14,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Văn phòng (HCNS)",
        "file": "DHXL0069.MP4",
        "source_file": "editor_assets/voice_cleaned/DHXL0069.mp4",
        "in": 123.80,
        "out": 134.20,
        "orig_ref": "DHXL0069.MP4 [123.80s->134.20s]",
        "volume": 1.0,
        "note": "Nếu được chọn một từ hay nhất ở công ty thì tôi sẽ chọn từ đoàn kết.",
    },
    {
        "stt": 15,
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Văn phòng & Vận hành CFT",
        "file": "DJI_20261216_110804_062_video.mp4",
        "source_file": "editor_assets/voice_cleaned/DJI_20261216_110804_062_video.mp4",
        "in": 35.93,
        "out": 42.13,
        "orig_ref": "DJI_20261216_110804_062_video.mp4 [35.93s->42.13s]",
        "volume": 1.0,
        "note": "Em sẽ chọn Đồng Tiến vì bây giờ chúng ta là đồng hành cùng phát triển và đồng lòng vì mục tiêu chung.",
    },
    {
        "stt": 16,
        "part": 3,
        "part_label": "Phần 3 — Outro 1 (BGĐ hoàn chỉnh)",
        "role": "leadership",
        "department": "Ban Giám đốc CFT",
        "file": "DJI_20261216_115117_593_video.mp4",
        "source_file": "editor_assets/ban_giam_doc_hoan_chinh.mp4",
        "in": 0.0,
        "out": 30.07,
        "orig_ref": "DJI_20261216_115117_593 [0.66->6.56 + 25.85->35.80 + 64.45->79.55]",
        "volume": 1.0,
        "note": "3 đoạn ghép xfade=0.45 + acrossfade=0.35: (1) Hành trình 6 tháng xây dựng văn hóa CFT -> (2) Thay đổi nhận thức, đồng hành đồng lòng -> (3) Cảm ơn CBCNV & phát triển bền vững.",
    },
    {
        "stt": 17,
        "part": 4,
        "part_label": "Phần 4 — Outro 2 (End Card)",
        "role": "brand_card",
        "department": "Outro 2 (End Card CFT VINA COPPER)",
        "file": "cft_outro_cinematic.png",
        "source_file": "editor_assets/cft_outro_cinematic.png",
        "in": 0.0,
        "out": 7.0,
        "orig_ref": "Pillow 1920x1080",
        "volume": 0.0,
        "note": "End Card navy điện ảnh + CFT VINA COPPER — CHUẨN MỰC CHẤT LƯỢNG — VỮNG BƯỚC TƯƠNG LAI.",
    },
]


def measure_db(ff: str, path: Path) -> tuple[float, float]:
    res = subprocess.run(
        [ff, "-hide_banner", "-nostdin", "-vn", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace", check=True, timeout=60,
    )
    return float(RE_MEAN.search(res.stderr).group(1)), float(RE_MAX.search(res.stderr).group(1))


def main() -> int:
    editor.bootstrap(no_install=True)
    ff = editor.ffmpeg_executable()
    rows = []
    total = 0.0
    for s in SHOTS_V4:
        p = ROOT / s["source_file"]
        assert p.is_file(), f"Missing asset: {p}"
        info = editor.media_info(p)
        t_in = rf(s["in"])
        if s["stt"] == 16:
            dur = round(info["duration"], 2)
        else:
            dur = rf(s["out"] - s["in"])
        t_out = round(t_in + dur, 2)
        if not info["image"]:
            assert t_out <= info["duration"] + 0.01, f"Out > dur for {p}: {t_out} > {info['duration']}"
        row = {**s, "in": t_in, "out": t_out, "duration_sec": dur}
        if s.get("is_new_v4") or s.get("is_ketoan_expanded") or s["stt"] == 16:
            m_db, mx_db = measure_db(ff, p)
            row["mean_db"] = m_db
            row["max_db"] = mx_db
            if s.get("is_ketoan_expanded") or s["stt"] == 11:
                assert -20.0 <= m_db <= -14.0, f"Ketoan clip {p.name} mean_db={m_db} outside [-20, -14]"
        rows.append(row)
        total = round(total + dur, 2)

    part_totals = {f"part_{p}": round(sum(r["duration_sec"] for r in rows if r["part"] == p), 2) for p in (1, 2, 3, 4)}
    payload = {
        "project": "CFT_VanHoa_TVC_V4",
        "ratio": "16:9",
        "fps": 30,
        "broll_count": 0,
        "total_duration_sec": total,
        "part_durations_sec": part_totals,
        "shots": rows,
    }
    json_out = ROOT / "editor_assets" / "cft_v4_shotlist.json"
    json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Shot List V4 (Đủ nhân vật + Mở rộng Kế toán + BGĐ Hoàn Chỉnh) — CFT",
        "",
        f"- **Tổng thời lượng**: **{total:.2f}s** (`Phần 1`: `{part_totals['part_1']:.2f}s` | `Phần 2`: `{part_totals['part_2']:.2f}s` | `Phần 3 BGĐ`: `{part_totals['part_3']:.2f}s` | `Phần 4 End Card`: `{part_totals['part_4']:.2f}s`).",
        "- **B-roll**: `0` clip.",
        "",
        "| STT | Phần (1-4) | Bộ phận / Vai trò | Tệp nguồn sử dụng | Mốc cắt (Gốc / V4) | Volume | Mean dB (V4 mới/Kế toán/BGĐ) | Lời thoại / Ghi chú |",
        "|---:|:---|:---|:---|:---|---:|---:|:---|",
    ]
    for r in rows:
        db_str = f"`{r['mean_db']:.1f} dB`" if "mean_db" in r else "—"
        md_lines.append(
            f"| {r['stt']} | {r['part_label']} | {r['department']} | `{r['source_file']}` | `{r['orig_ref']}` ({r['duration_sec']:.2f}s) | `{r['volume']}` | {db_str} | {r['note']} |"
        )
    md_out = ROOT / "editor_assets" / "cft_v4_shotlist.md"
    md_out.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[OK] V4 Shotlist Total: {total:.2f}s | Parts: {part_totals} | Saved: {json_out} & {md_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
