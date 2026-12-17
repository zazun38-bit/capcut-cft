#!/usr/bin/env python3
"""Build RMS-verified 4-part TVC Shot List ('Best Answer' cuts) for CFT."""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import transcribe_and_group as tg  # noqa: E402

INTERVIEWER_RE = re.compile(
    r"(em hỏi nha|mặt bớt căng|anh nhìn vô đây|em muốn hỏi|anh có thấy|nếu như mà dùng một từ|"
    r"nói lại|1,\s*2,\s*3|hello|ok nha|chị em mình nói chuyện|đừng có over|nhìn xuống đây|nhìn lên trời|"
    r"nói thử trước|nói nạ hay nổ|dùng một tựa|\?$)",
    re.IGNORECASE,
)

# Clean curated candidate specs anchored to confirmed department map + visual audit.
CURATED_SHOTS = [
    # Part 1: Intro (9.0s)
    {
        "part": 1,
        "part_label": "Phần 1 — Intro",
        "role": "broll",
        "department": "Intro (Kho Dây đồng Rod & Logo CFT)",
        "file": "00_Broll_Chung/AHAO2662.MP4",
        "in": 99.0,
        "out": 102.0,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "[B-roll] Toàn cảnh kho cuộn Dây đồng Rod sáng rõ + Logo CFT trên cao & tiêu đề VĂN HÓA DOANH NGHIỆP CFT bên dưới.",
    },
    {
        "part": 1,
        "part_label": "Phần 1 — Intro",
        "role": "broll",
        "department": "Intro (Điều hành sản xuất CFT)",
        "file": "NDFI4765.MP4",
        "in": 1.0,
        "out": 4.0,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "[B-roll] Hệ thống màn hình điều khiển quy trình sản xuất CFT.",
    },
    {
        "part": 1,
        "part_label": "Phần 1 — Intro",
        "role": "broll",
        "department": "Intro (Dây chuyền đúc/cán CFT)",
        "file": "KUTH9719.MP4",
        "in": 46.8,
        "out": 49.8,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "[B-roll] Toàn cảnh khu vực dây chuyền đúc và cán Dây đồng Rod/Wire qua vách kính vận hành.",
    },
    # Part 2: Body — Department Best Answers (~117.4s)
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Sản xuất (Văn phòng xưởng)",
        "file": "SKXS6853.MP4",
        "in": 62.7,
        "out": 71.7,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Ví dụ một tình huống gì xảy ra trong đêm khuya, mọi người vẫn có trách nhiệm là sẽ tự chạy vào để giải quyết sự cố đó nhanh nhất có thể.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Sản xuất (Nhà xưởng)",
        "file": "UPEQ0313.MP4",
        "in": 83.0,
        "out": 96.7,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Vì phòng sản xuất, các anh em ở lại làm thêm giờ thì anh em cũng nhận thấy trách nhiệm và cũng ở lại làm sản xuất ra để hàng đi kịp giao cho khách hàng cho đúng tiến độ.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Sản xuất (Vận hành dây chuyền)",
        "file": "CSNR9059.MP4",
        "in": 37.25,
        "out": 46.35,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Nhưng hiện nay, tôi thấy mọi người thay đổi tích cực hơn, quan tâm nhiều hơn đến tinh thần phối hợp, trách nhiệm và chất lượng trong công việc được giao.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Kỹ thuật",
        "file": "JWRK0543.MP4",
        "in": 112.55,
        "out": 127.65,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Mình có sự cố bề mặt dây đồng không được đẹp. Lúc đó, tất cả phòng Kỹ thuật, Sản xuất, QC tập trung vào giải quyết.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "QC (Phòng Lab)",
        "file": "VBHK4793.MP4",
        "in": 13.05,
        "out": 28.60,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Sau thời gian công ty triển khai văn hóa doanh nghiệp thì tôi nhận thấy là anh em đã chú trọng hơn trong việc giao tiếp cũng như là phối hợp với nhau trong công việc để thực hiện tốt mục tiêu chung của công ty.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Kho vận",
        "file": "DJI_20261216_120415_503_video.mp4",
        "in": 34.0,
        "out": 48.2,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Ngày xưa cũng một công việc đó nhưng mà một mình anh làm thì có thể lúng túng chưa được nhanh, chưa được thuận lợi; thì bây giờ mọi người chủ động và chia sẻ với anh trong công việc từ việc nhỏ đến việc to.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Phòng Kinh doanh",
        "file": "DJI_20261216_092048_824_video.mp4",
        "in": 53.4,
        "out": 65.25,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Dù là kế hoạch sản xuất đang đầy, đang kín, nhưng vẫn cố gắng sắp xếp hết sức có thể để hỗ trợ giao cho khách hàng một cách thành công tốt đẹp. Thì khách hàng này vô cùng hài lòng với chúng ta.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Văn phòng (Kế toán)",
        "file": "TPVQ2738.MP4",
        "in": 16.45,
        "out": 28.85,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Em xin phép được chia sẻ câu chuyện trong bộ phận kế toán với chủ đề 3 giá trị cốt lõi Uy tín, Chất lượng và Đồng Tiến.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Văn phòng (HCNS)",
        "file": "DHXL0069.MP4",
        "in": 123.8,
        "out": 134.2,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Nếu được chọn một từ hay nhất ở công ty thì tôi sẽ chọn từ đoàn kết.",
    },
    {
        "part": 2,
        "part_label": "Phần 2 — Thân bài",
        "role": "interview",
        "department": "Văn phòng & Vận hành CFT",
        "file": "DJI_20261216_110804_062_video.mp4",
        "in": 35.95,
        "out": 42.15,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Em sẽ chọn Đồng Tiến vì bây giờ chúng ta là đồng hành cùng phát triển và đồng lòng vì mục tiêu chung.",
    },
    # Part 3: Outro 1 — Ban Lãnh đạo CFT (14.0s)
    {
        "part": 3,
        "part_label": "Phần 3 — Outro 1",
        "role": "interview",
        "department": "Ban Lãnh đạo CFT",
        "file": "DJI_20261216_104018_300_video.mp4",
        "in": 76.1,
        "out": 90.1,
        "lut": "luts/clean_contrast_rec709.cube",
        "dehaze": False,
        "quote": "Xin gửi lời cảm ơn đến toàn thể cán bộ công nhân viên đã luôn đồng hành, đồng lòng để xây dựng văn hóa doanh nghiệp tại CFT ngày càng phát triển và bền vững. Xin cảm ơn.",
    },
    # Part 4: Outro 2 — End Card Điện ảnh (8.0s)
    {
        "part": 4,
        "part_label": "Phần 4 — Outro 2",
        "role": "broll",
        "department": "Outro 2 (End Card CFT VINA COPPER)",
        "file": "00_Broll_Chung/AHAO2662.MP4",
        "in": 30.0,
        "out": 38.0,
        "lut": "luts/copper_warm_rec709.cube",
        "dehaze": True,
        "quote": "[End Card] Kho Dây đồng Rod điện ảnh + Cinema bars + Logo & thông điệp CFT VINA COPPER — CHUẨN MỰC CHẤT LƯỢNG — VỮNG BƯỚC TƯƠNG LAI.",
    },
]


def load_all_segments():
    d = json.loads((ROOT / "editor_assets" / "department_storyboard.json").read_text(encoding="utf-8"))
    by_f = {c["file"]: c["segments"] for c in d["all_interview_clips"]}
    kd = json.loads((ROOT / "editor_assets" / "kd_092048_transcript.json").read_text(encoding="utf-8"))
    by_f[kd["file"]] = kd["segments"]
    return by_f


def main() -> int:
    ff = tg.resolve_ffmpeg()
    segs_map = load_all_segments()
    raw_cache = {}
    verified_rows = []
    total_dur = 0.0

    for idx, spec in enumerate(CURATED_SHOTS, 1):
        dur = round(round((spec["out"] - spec["in"]) * 30) / 30, 2)
        t_in = round(round(spec["in"] * 30) / 30, 2)
        t_out = round(t_in + dur, 2)
        row = {
            "stt": idx,
            "part": spec["part"],
            "part_label": spec["part_label"],
            "role": spec["role"],
            "department": spec["department"],
            "file": spec["file"],
            "source_file": (
                f"editor_assets/voice_cleaned/{Path(spec['file']).stem}.mp4"
                if spec["role"] == "interview"
                else f"footage/{spec['file']}"
            ),
            "answer_in": t_in,
            "answer_out": t_out,
            "duration_sec": dur,
            "volume": 1.0 if spec["role"] == "interview" else 0.0,
            "lut": spec["lut"],
            "dehaze": spec["dehaze"],
            "quote": spec["quote"],
        }
        if spec["role"] == "interview":
            assert 6.0 <= dur <= 16.0, f"Duration out of 6..16s range for {spec['file']}: {dur}s"
            fname = spec["file"]
            if fname not in raw_cache:
                arr = tg.decode_audio_16k_f32(ROOT / "footage" / fname, ff)
                clip_segs = segs_map[fname]
                seg_rms = []
                for s in clip_segs:
                    i0, i1 = max(0, int(s["start"] * 16000)), min(len(arr), int(s["end"] * 16000))
                    rms = float(np.sqrt(np.mean(arr[i0:i1] ** 2))) if i1 > i0 else 1e-6
                    seg_rms.append(20.0 * math.log10(max(rms, 1e-6)))
                raw_cache[fname] = (arr, float(np.percentile(seg_rms, 85)), clip_segs, seg_rms)
            arr, p85, clip_segs, seg_rms = raw_cache[fname]
            w0, w1 = int(t_in * 16000), int(t_out * 16000)
            win_rms = 20.0 * math.log10(max(float(np.sqrt(np.mean(arr[w0:w1] ** 2))), 1e-6))
            overlapping = [
                (s, r) for s, r in zip(clip_segs, seg_rms)
                if s["end"] > t_in + 0.15 and s["start"] < t_out - 0.15
            ]
            assert overlapping, f"No overlapping speech segments for {fname}"
            for s, r in overlapping:
                t_norm = tg.normalize_phonetics(s["text"])
                assert r > p85 - 7.5, f"Low-RMS cameraman segment leaked into {fname}: {r:.1f} <= {p85-7.5:.1f} ({t_norm})"
                assert not INTERVIEWER_RE.search(t_norm), f"Interviewer cue matched in {fname}: {t_norm}"
            row["raw_rms_db"] = round(win_rms, 1)
            row["p85_rms_db"] = round(p85, 1)
        total_dur = round(total_dur + dur, 2)
        verified_rows.append(row)

    part_totals = {
        f"part_{p}": round(sum(r["duration_sec"] for r in verified_rows if r["part"] == p), 2)
        for p in (1, 2, 3, 4)
    }
    payload = {
        "project": "CFT_VanHoa_TVC_Cinematic",
        "ratio": "16:9",
        "fps": 30,
        "total_duration_sec": total_dur,
        "part_durations_sec": part_totals,
        "shots": verified_rows,
    }
    json_out = ROOT / "editor_assets" / "cft_4part_shotlist.json"
    json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Shot List 4 Phần (Best Answer) — CFT Văn Hóa Doanh Nghiệp",
        "",
        f"- **Tổng thời lượng dự kiến**: **{total_dur:.2f}s** (Phần 1 Intro: `{part_totals['part_1']:.2f}s` | Phần 2 Thân bài: `{part_totals['part_2']:.2f}s` | Phần 3 Outro 1 Lãnh đạo: `{part_totals['part_3']:.2f}s` | Phần 4 Outro 2 End Card: `{part_totals['part_4']:.2f}s`).",
        "- **Kiểm chứng RMS trên âm thanh gốc chưa nén (`footage/`)**: 100% đoạn phỏng vấn đều vượt ngưỡng `p85_rms_db - 7.5 dB` và đã loại sạch câu hỏi/nhắc thoại của người quay phim.",
        "",
        "| STT | Phần (1-4) | Bộ phận hiển thị | Tên file | Mốc trả lời sạch (In -> Out / s) | Nguyên văn câu trả lời được chọn |",
        "|---:|:---|:---|:---|:---|:---|",
    ]
    for r in verified_rows:
        mark = f"`{r['answer_in']:.2f}s -> {r['answer_out']:.2f}s` ({r['duration_sec']:.2f}s)"
        md_lines.append(
            f"| {r['stt']} | {r['part_label']} | {r['department']} | `{r['file']}` | {mark} | {r['quote']} |"
        )
    md_out = ROOT / "editor_assets" / "cft_4part_shotlist.md"
    md_out.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[OK] Total: {total_dur:.2f}s | Parts: {part_totals} | Saved: {json_out} & {md_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
