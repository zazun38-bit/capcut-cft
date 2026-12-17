# AGENTS.md — CapCut Pro Editor Workspace (Windows / Antigravity IDE)

Tệp này quy định luật vận hành bắt buộc cho mọi AI Agent làm việc trong workspace `capcut-pro-editor-v3`. Mục tiêu duy nhất: biến tư liệu trong `footage/` thành dự án CapCut PC chỉnh sửa được (`draft_content.json`) hoặc một tệp Python bàn giao độc lập, **không bao giờ tự export MP4 cuối cùng** và **không bao giờ bịa đặt API/thời lượng/nội dung**.

---

## 1. Bản đồ Workspace & Môi trường thực thi

- **Hệ điều hành**: Windows (PowerShell). Hạn chế quyền cài phần mềm hệ thống ngoài; tuyệt đối không tự ý chạy lệnh cài Node.js, Docker, hay tải model AI lớn nếu người dùng không yêu cầu rõ.
- **Python Runtime**:
  - **BẮT BUỘC luôn dùng trực tiếp `.\.cft-editor-venv\Scripts\python.exe`** cho mọi lệnh chạy script, kiểm tra media, và `unittest` (đã khóa sẵn `pycapcut==0.0.4`, `Pillow==11.3.0`, `imageio-ffmpeg==0.6.0`).
  - **Tuyệt đối không dùng `python` hệ thống** (tránh lệch phiên bản thư viện như `Pillow`, thiếu `imageio-ffmpeg`, hoặc xung đột môi trường). Không yêu cầu chạy `Activate.ps1`.
- **Cấu trúc tệp cốt lõi**:
  - `capcut_editor.py` — Lõi tạo draft CapCut 30fps (`pycapcut==0.0.4`, `Pillow==11.3.0`). Hỗ trợ LUT `.cube`, `dehaze`, `line_spacing`/`letter_spacing`, fallback khung Pillow `#25408F`, auto-ducking theo voice hoặc clip tiếng gốc (`volume > 0`).
  - `SKILL.md` — Quy trình biên tập video đa thể loại v3.1.
  - `editor_assets/pycapcut_summary.md` & `editor_assets/pycapcut_catalog.json` — Kho hiệu ứng thật đã quét từ máy cục bộ (23 nhóm Enum, 17 public classes, có phân biệt cờ `is_vip` Free/Pro).
  - `scripts/scan_pycapcut_catalog.py` — Script quét lại catalog khi cập nhật thư viện.
  - `scripts/export_python.py` — Đóng gói `edit_plan.json` vào `capcut_editor.py` thành 1 tệp Python chạy độc lập.
  - `scripts/motion_overlay.py` — Cầu nối tùy chọn Remotion / HyperFrames (chỉ dùng khi máy có Node.js và `node_modules`).
  - `luts/` — 3 bộ LUT Rec.709 thật: `copper_warm_rec709.cube`, `cinema_cool_rec709.cube`, `clean_contrast_rec709.cube`.
  - `references/` — `EDITING_PLAYBOOK.md`, `INTEGRATIONS.md`, `cft_tvc_presets.md`.
  - `config/` — Các mẫu EDL JSON (`edit_plan.example.json`, `cft_60s_legacy.json`, `cft_interview_template.json`).
  - `tests/test_editor.py` & `tests/test_moneyprinter.py` — Bộ kiểm thử `unittest`.

---

## 2. Quy tắc Cấm Ảo Giác & An Toàn (Hard Guardrails)

1. **Cấm đoán thời lượng media**: Trước khi viết `edit_plan.json`, BẮT BUỘC chạy một lệnh Python ngắn đọc trực tiếp `media_info()` / `pycapcut.VideoMaterial` / `pycapcut.AudioMaterial` của toàn bộ tệp trong `footage/` để lấy chính xác `width`, `height`, `duration` (đến 2 chữ số thập phân).
2. **Cấm đoán tên hiệu ứng & tránh Asset Pro**: Mọi tên `TransitionType`, `FilterType`, `VideoSceneEffectType`, `IntroType`, `OutroType`, `TextIntro`, `TextOutro` đưa vào plan PHẢI tra cứu trong `editor_assets/pycapcut_catalog.json` (hoặc `pycapcut_summary.md`) và **ưu tiên tuyệt đối các mục có `"is_vip": false` (Free)**. Không tự sáng tác tên enum.
3. **Cấm suy diễn nội dung hình ảnh/chứng nhận từ tên file**: Phải xem khung hình/ảnh thật (đặc biệt ảnh chứng nhận, ví dụ tên file `RoHS...png` có thể chứa chứng nhận EPD hoặc nội dung khác). Nếu không mở xem được hình, báo rõ giới hạn và yêu cầu người dùng xác nhận.
4. **Cấm sửa file nguồn & Cấm ghi đè draft cũ**:
   - Tuyệt đối không chỉnh sửa/đổi tên tệp gốc trong `footage/`. Mọi file xử lý trung gian (LUT, dehaze, khung Pillow) phải ghi vào `editor_assets/`.
   - Không bao giờ bật `allow_replace=True`. Luôn đặt tên draft mới (`--name` hoặc để mặc định kèm timestamp).
   - Trước khi ghi draft vào thư mục CapCut, kiểm tra tiến trình `CapCut.exe` đã thoát hoàn toàn (nếu đang mở, dừng lại nhắc người dùng đóng CapCut).
5. **Bảo toàn điểm neo đóng gói**: Khi sửa `capcut_editor.py`, giữ nguyên dòng `EDIT_PLAN = None` và giữ tương thích chữ ký hàm với `tests/test_editor.py`.

---

## 3. Quy trình Thực thi Chuẩn (6 Bước Bắt Buộc)

Khi người dùng yêu cầu dựng một video mới từ `footage/`, thực hiện tuần tự đúng 6 bước:

1. **Bước 1 — Kiểm kê & Đo thông số thật**:
   - Liệt kê các tệp trong `footage/` (giữ nguyên tên tiếng Việt Unicode).
   - Chạy lệnh Python đo độ phân giải và thời lượng thật của từng video, ảnh, voice và nhạc nền.
2. **Bước 2 — Đọc đúng ngữ cảnh thể loại**:
   - Đọc `SKILL.md` và `references/EDITING_PLAYBOOK.md`.
   - Tra cứu `editor_assets/pycapcut_summary.md` (hoặc lọc `is_vip == false` trong `pycapcut_catalog.json`) để chọn Transition/Filter/Effect hợp thể loại (`corporate`, `cinematic`, `product`, `event`, `social`, `travel`, `education`, `real_estate`).
   - **Chỉ đọc và áp dụng `references/cft_tvc_presets.md` khi brief là dự án CFT.**
3. **Bước 3 — Lập `config/<ten_du_an>.json`**:
   - Khóa `fps: 30`, tốc độ nguồn `1.0x`.
   - Kiểm soát chữ: tối đa **2 dòng** mỗi lớp (`25/28` ký tự ở `9:16`; `38/44` ký tự ở `16:9`), không chồng thời gian trên cùng track, cấu hình `line_spacing` (`8`–`10`) cho thoáng dòng.
   - Kiểm soát âm thanh: nếu có `voice` riêng, đảm bảo `voice_start + duration_voice <= total_timeline`; nếu giữ tiếng phỏng vấn/vlog gốc (`"voice": null`), đặt `"source_volume": 0.0` và bật `"volume": 1.0` ở clip nói chuyện để kích hoạt auto-ducking nhạc nền.
   - Kiểm soát màu: không bật cả native filter lẫn LUT `.cube` cùng lúc; bật `"dehaze": true` cho cảnh xưởng/kính mờ sương và `"dehaze": false` cho cận mặt phỏng vấn nếu da đã sáng chuẩn.
4. **Bước 4 — Chạy kiểm tra khô (`--dry-run`)**:
   ```powershell
   .\.cft-editor-venv\Scripts\python.exe capcut_editor.py --plan config/<ten_du_an>.json --dry-run
   ```
5. **Bước 5 — Tạo draft hoặc xuất một tệp Python bàn giao**:
   - Tạo draft mới trong CapCut PC (đảm bảo `CapCut.exe` đã thoát):
     ```powershell
     .\.cft-editor-venv\Scripts\python.exe capcut_editor.py --plan config/<ten_du_an>.json
     ```
   - Hoặc đóng gói thành một tệp Python độc lập:
     ```powershell
     .\.cft-editor-venv\Scripts\python.exe scripts/export_python.py config/<ten_du_an>.json dung_<ten_du_an>.py
     ```
6. **Bước 6 — Kiểm tra & Bàn giao**:
   - Xác nhận đường dẫn đầu ra, `build_report.json` và nhắc người dùng mở CapCut kiểm tra dấu tiếng Việt, hiệu ứng, âm thanh trước khi tự export 1080p/30fps.

---

## 4. Quy tắc Dynamic Multi-Genre (Đa thể loại & Cô lập dự án)

1. **Cô lập thư mục footage & tệp cấu hình theo từng dự án**:
   - Mỗi dự án bắt buộc dùng **1 thư mục con riêng trong `footage/`** (ví dụ `footage/<ten_du_an>/`) và **1 tệp `config/<ten_du_an>.json` riêng** với `"media_dir"` trỏ đúng vào thư mục con của dự án đó.
   - Không đặt lẫn tư liệu nhiều dự án trực tiếp ở gốc `footage/` và không dùng chung hoặc ghi đè file `config/*.json` của dự án khác.
2. **Đọc đúng thể loại & tự chọn tổ hợp hiệu ứng Free khác nhau**:
   - Mỗi lần dựng phải đọc đúng thể loại người dùng yêu cầu (`corporate`, `cinematic`, `product`, `event`, `social`, `travel`, `education`, `real_estate`, hoặc brief tương ứng).
   - Tra cứu trực tiếp `editor_assets/pycapcut_catalog.json` để **tự chọn tổ hợp `TransitionType`, `FilterType`, `TextIntro`, `VideoSceneEffectType` có `"is_vip": false` khác nhau** theo đúng nhịp điệu và sắc thái của từng thể loại/dự án; không rập khuôn một tổ hợp cố định cho mọi video.
3. **Tuyệt đối không áp màu hay phong cách CFT sang thể loại khác**:
   - Các dự án không phải CFT **tuyệt đối không** dùng bảng màu đồng/navy CFT (`#F5AB4D`, `#D99B52`, `#0B192C`, `#25408F`), khung `cert`/`logo` CFT, LUT `copper_warm_rec709.cube`, danh xưng hay khẩu hiệu CFT. Chỉ dự án CFT mới đọc và áp dụng `references/cft_tvc_presets.md`.
