# Repo đã khảo sát và cách tích hợp

Đối chiếu repository chính thức, source API và npm/PyPI ngày **14/12/2026**. Không dựa vào tên repo để giả định mọi tính năng đã hoạt động. “hey frame” được hiểu là **HyperFrames của HeyGen** vì mã nguồn v2 đã nhắc tới HyperFrames; nếu ý là HeyGem thì đó là nhánh avatar khác.

| Repo | Vai trò | Trạng thái trong gói |
|---|---|---|
| [GuanYixuan/pyCapCut](https://github.com/GuanYixuan/pyCapCut) | Sinh draft CapCut | Core 0.0.4; text, transition, scene effects, color track, audio keyframes |
| [remotion-dev/remotion](https://github.com/remotion-dev/remotion) | React → motion graphics | Engine 4.0.549 + lockfile, render MOV ProRes 4444/alpha thật |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | HTML/GSAP → motion graphics | Engine 0.10.43 + lockfile, timeline seekable, render MOV/alpha thật |
| [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | Script, voice/video qua service riêng | Client API có submit/status/fetch; chưa chạy backend/LLM/TTS thật trong môi trường này |
| [FFmpeg/FFmpeg](https://github.com/FFmpeg/FFmpeg) | Áp LUT trên footage được chọn | Có thực thi `lut3d` trên bản sao, giữ nguồn gốc |
| [Breakthrough/PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | Phát hiện ranh giới shot | Tích hợp tùy chọn 0.6.7.1, đã test cắt cảnh synthetic |
| [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Lời thoại → caption có timestamp | Tích hợp CPU int8, cache, SRT + text track; chưa đánh giá model bằng lời thoại thực |
| [mifi/lossless-cut](https://github.com/mifi/lossless-cut) | Cắt nguồn không encode | Đã khảo sát; không nhúng GUI vì đích đến là CapCut |
| [AcademySoftwareFoundation/OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) | Trao đổi timeline với NLE khác | Đã khảo sát; chưa dùng vì CapCut draft cần schema riêng |
| [duixcom/Duix-Avatar](https://github.com/duixcom/Duix-Avatar) (HeyGem trước đây) | Avatar/lip-sync | Đã khảo sát; chưa tích hợp. Cần dịch vụ/model và NVIDIA, không giúp trực tiếp dựng footage CapCut |

Không vendoring toàn repo hoặc binary vào ZIP. Gói chứa integration code và lockfile; dependency được cài theo nhu cầu.

## Remotion

Cài Node.js và engine một lần:

```powershell
cd engines/remotion
npm ci
cd ../..
python scripts/motion_overlay.py footage/logo.png --engine remotion --duration 4
```

Remotion dùng Chrome headless; nếu cần chỉ định Chrome có sẵn:

```powershell
$env:CFT_CHROME_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

Composition nhận ảnh bằng data URI cục bộ, có khung đồng/navy, fade + slide theo frame, `calculateMetadata` theo kích thước/thời lượng thực. Render `prores`, profile `4444`, PNG frame + `yuva444p10le`. FFprobe có thể báo format decoder `yuva444p12le`; alpha đã được kiểm tra riêng.

Đặt `mode: "remotion"` trong overlay nếu muốn script gọi engine, hoặc render trước rồi dùng `mode: "native"` với đường dẫn MOV. Cache theo nội dung ảnh, thời lượng, fps và mã renderer/lockfile.

**Giấy phép:** [Remotion License](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md) không phải MIT. Snapshot đã đọc cho phép cá nhân, nonprofit và công ty vì lợi nhuận tối đa 3 nhân viên dùng free; doanh nghiệp lớn hơn cần Company License, trừ trường hợp đánh giá phi thương mại. Kiểm tra điều khoản hiện hành khi dùng cho CFT/doanh nghiệp.

## HyperFrames của HeyGen

```powershell
cd engines/hyperframes
npm ci
cd ../..
python scripts/motion_overlay.py footage/certificate.png --engine hyperframes --duration 4
```

Cần Node.js >=22.19 và Chrome. Có thể dùng `$env:HYPERFRAMES_BROWSER_PATH` trỏ Chrome. Engine dùng GSAP cài cục bộ, root `data-composition-id`, `data-width`, `data-height`, `data-duration`; timeline paused đăng ký `window.__timelines`. Không dùng animation dựa vào thời gian thực hay CDN để render.

Lệnh đúng phiên bản hiện tại là `hyperframes render <project-dir> --format mov --output ... --fps 30`. Các cờ mẫu v2 `--transparent --codec prores_ks --duration` đã được thay bằng interface được đối chiếu. Cache/config nằm trong `editor_assets`, không cần tài khoản HeyGen cho render local này.

Giấy phép repo: Apache-2.0; dependency GSAP và các thành phần phụ có điều khoản riêng. Không nhầm CLI local với dịch vụ Studio/model có tính phí.

## MoneyPrinterTurbo — phụ trợ nội dung, không thay CapCut

Khởi động và cấu hình MoneyPrinterTurbo riêng theo [README](https://github.com/harry0703/MoneyPrinterTurbo). Chọn LLM/TTS, API key và provider ở service đó. Gói này không giả lập một backend đang chạy.

```powershell
$env:MPT_BASE_URL = "http://127.0.0.1:8080"
# Chỉ đặt nếu service đã bật API key:
$env:MPT_API_KEY = "YOUR_KEY"

python scripts/moneyprinter.py script config/mpt-script.example.json
python scripts/moneyprinter.py submit config/mpt-audio.example.json --kind audio
python scripts/moneyprinter.py status TASK_ID
python scripts/moneyprinter.py fetch TASK_ID --output footage/generated
```

Sửa lời bình trong request trước khi submit. `submit` gọi service và có thể phát sinh phí provider do bạn cấu hình; **không được core tự gọi**. Không đưa key vào EDL/file Python giao người dùng. Sau `fetch`, đặt `voice: "generated/voice.mp3"` trong plan; BGM/footage thực vẫn dựng bằng CapCut. Nếu yêu cầu tạo video, dùng `--kind videos` với JSON request tương thích service; import MP4 tải về như clip, `volume: 1.0` để giữ lời/nền đã có.

Client đối chiếu các source upstream:

- [API routes](https://github.com/harry0703/MoneyPrinterTurbo/blob/main/app/controllers/v1/video.py): POST `/api/v1/audio`, `/api/v1/videos`, GET `/api/v1/tasks/{id}`.
- [Script route](https://github.com/harry0703/MoneyPrinterTurbo/blob/main/app/controllers/v1/llm.py): POST `/api/v1/scripts`.
- [Schema](https://github.com/harry0703/MoneyPrinterTurbo/blob/main/app/models/schema.py), [auth](https://github.com/harry0703/MoneyPrinterTurbo/blob/main/app/controllers/base.py): `x-api-key`, response `{status:200,data:...}`, task complete `1`, failed `-1`.

Không retry POST tạo job, không tự submit lại khi timeout. Download chỉ chấp nhận URL cùng origin và không theo redirect để giữ key đúng nơi. Client đã test qua HTTP server mô phỏng schema; kết nối backend thật cần kiểm tra tại máy bạn. Repo MIT; model, media stock và API có điều khoản/chi phí riêng.

## LUT, scene detection, transcription

- FFmpeg: LGPL/GPL tùy cấu hình build và codec; gói không kèm binary. `imageio-ffmpeg` là cách lấy executable nếu chưa có FFmpeg trên PATH.
- PySceneDetect: BSD-3-Clause; chỉ hỗ trợ tìm biên scene, không hiểu nội dung.
- faster-whisper: MIT; model được tải lần đầu, xem điều khoản model nếu chọn model khác.
- pyCapCut: endpoint license metadata không công bố SPDX rõ ở lần kiểm tra. Gói không sao chép source thư viện; kiểm tra quyền và điều khoản upstream khi phân phối thương mại. API draft không chính thức, phụ thuộc CapCut.

## Những phần không tuyên bố hỗ trợ

Không auto lip-sync avatar, không motion tracking chủ thể, không nhận diện nội dung chỉ bằng tên file, không hỗ trợ mọi effect CapCut Pro trên mọi tài khoản, không export video cuối từ Python. LosslessCut/OTIO/HeyGem là lựa chọn khảo sát cho mở rộng sau, không được gắn nhãn “đã tích hợp”.
