# Kết quả xác minh — 14/12/2026

Môi trường: Linux, Python 3.12, pycapcut 0.0.4, Pillow 11.3.0, FFmpeg, Chromium. Không có CapCut Windows GUI trong môi trường kiểm thử.

## Đã chạy thành công

- `python -m unittest discover -s tests -v`: **16 test methods PASS**, gồm matrix **8 preset × 3 tỷ lệ = 24 draft**.
- Tạo `draft_content.json` và `draft_meta_info.json` thật bằng pycapcut, không mock builder. Kiểm tra duration, canvas, source/target timerange, 1.0x speed, các track và material references.
- Xác nhận metadata chữ động, transition, filter và video scene effect hiện diện trong draft. Đã sửa lỗi thiếu filter track của bản nguồn.
- Voice/BGM, lặp BGM nhiều đoạn, keyframe gain liên tục ở ranh giới loop, subtitle và chữ tiếng Việt trong JSON.
- Chặn thiếu file, source quá thời lượng, timing âm/NaN, chữ quá dài/chồng nhau, voice dài hơn hình và tên draft trùng. Draft cũ không đổi; file nguồn không bị sửa.
- Đường dẫn có dấu tiếng Việt, khác hoa thường và Unicode NFC/NFD.
- Export một Python đã nhúng EDL rồi chạy chính file đó ở chế độ dry-run.
- FFmpeg áp LUT `.cube` thật: identity test + cả ba LUT đi kèm, tạo media tham chiếu vào CapCut, tắt native filter khi LUT được bake.
- Khung PNG logo/certificate bằng Pillow có alpha, được thêm vào draft.
- PySceneDetect 0.6.7.1 tìm đúng ranh giới black/white ở 1 giây trên video synthetic.
- Remotion 4.0.549: TypeScript `tsc --noEmit` PASS; render overlay 1 giây/30 frame thật bằng Chromium.
- HyperFrames 0.10.43: render overlay 1 giây/30 frame thật bằng Chromium; root composition và timeline GSAP được renderer seek.
- FFprobe cho cả hai overlay: **ProRes / profile 4444 / 30fps / 30 frames / 1.000s**. Decoder báo `yuva444p12le`; `alphaextract` ở frame giữa có giá trị **0–255**, xác nhận nền trong suốt và nội dung hiện hữu.
- MoneyPrinterTurbo: HTTP server mô phỏng kiểm tra route, request body, `x-api-key`, task status thành công/thất bại/timeout, tải file và chặn redirect/khác origin. Source API chính thức đã được đối chiếu.

## Chưa được xác nhận

- Hiển thị/font/effect, download asset/Pro, phát lại và export trong **phiên bản CapCut Windows của người dùng**. Không khẳng định JSON hợp lệ đồng nghĩa mọi build CapCut sẽ render giống nhau.
- Chất lượng một TVC thực tế: ZIP đầu vào chỉ có script/skill, chưa có source footage, voice và logo thực.
- Nhận dạng lời thoại bằng faster-whisper/model thật: code có tích hợp, chưa tải model/đánh giá giọng đọc trong lượt này.
- Backend MoneyPrinterTurbo, LLM/TTS, tài khoản hoặc provider thật: chỉ client/contract đã test; không tạo job trả phí.
- Windows PATH/antivirus/PowerShell/Chrome local và macOS: được thiết kế hỗ trợ, chưa chạy trên các máy đó.

## Thay đổi quan trọng từ v2

- Skill chuyển thành workflow editor đa thể loại, kết thúc ở **một Python có EDL nhúng** và draft CapCut.
- Bỏ username Windows gõ cứng; tự tìm Drafts, cho phép cấu hình rõ khi cần.
- Tạo draft mới, không `allow_replace=True` mặc định; validate trước khi ghi draft.
- Thay Remotion engine chưa tồn tại và HyperFrames CLI mẫu bằng renderer thật có khóa phiên bản.
- Tách MoneyPrinterTurbo API client khỏi faster-whisper; không gọi hai phần này là cùng một module.
- Phân biệt native filter với LUT bake; thêm 3 creative LUT và khung PNG native.
- Giữ preset/brand CFT và chuyển timeline CFT 60s cũ sang EDL tham khảo.
