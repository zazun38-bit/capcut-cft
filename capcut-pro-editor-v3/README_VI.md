# CapCut Pro Editor 3.0

**Footage → editor chọn cảnh → một file Python → timeline CapCut → bạn export.**

Bản này nâng cấp bộ CFT v2 thành skill biên tập nhiều thể loại. File dùng chính: `capcut_editor.py`; skill cho agent: `SKILL.md`.

## Cách dùng đúng nhu cầu của bạn

Gửi footage cho agent dùng skill này, kèm yêu cầu nếu có (ví dụ “cinematic 45s” hoặc “TVC CFT 60s”). Agent xem footage, chọn timecode, viết text, đặt effect/màu/âm thanh và gửi lại **`dung_video.py` đã nhúng bản dựng**. Đặt Python cạnh `footage/` chứa file nguồn có đúng tên, thoát CapCut hoàn toàn, rồi chạy:

```powershell
python dung_video.py
```

Mở CapCut → draft mới → kiểm tra hiệu ứng và font → export 1080p/30fps. Bạn vẫn chỉnh được cut, chữ, chuyển cảnh, native filter và âm thanh trên timeline.

Lần đầu cần Python 3.10–3.12 và Internet để tự cài `pycapcut==0.0.4` / `Pillow==11.3.0` vào `.cft-editor-venv`. Nếu đã có venv, chạy trực tiếp `.\venv\Scripts\python.exe dung_video.py`. Không cần activate PowerShell.

**Gói hiện tại chưa có footage thực tế của bạn**, nên chưa có bản dựng riêng cho một video cụ thể. Python đi kèm có chế độ ráp thô tự quét nguồn để thử ngay; khả năng hiểu cảnh và quyết định biên tập nằm trong workflow của skill.

## Thử dựng tự động từ thư mục

```text
capcut_editor.py
footage/
  clip01.mp4
  clip02.mp4
  voice.wav     (không bắt buộc)
  bgm.mp3       (không bắt buộc)
```

```powershell
python capcut_editor.py
python capcut_editor.py --genre cinematic --duration 45 --title "Câu chuyện của chúng ta"
python capcut_editor.py --genre social --ratio 9:16 --duration 30 --title "Một góc nhìn mới"
```

Đây là **bản ráp thô**: bỏ một ít đầu/cuối clip, lấy shot theo nhịp preset, trải các source theo thứ tự tự nhiên, không tự nhận diện chủ thể hoặc chấm độ rung. Không lặp cảnh để lấp đầy video nếu thiếu nguồn. Chỉ lấy một file voice và BGM được nhận diện rõ từ tên; không đoán giữa nhiều file. Khi không có nhạc/voice, giữ audio gốc. Khi có BGM/voice, bản ráp mặc định mute audio gốc; dùng plan riêng để giữ phỏng vấn/âm trường.

## 8 thể loại

| `--genre` | Nhịp tham khảo | Hình/chữ/màu |
|---|---:|---|
| corporate | ~5s/shot | slide, dissolve, tông ấm vừa, nhận diện đồng |
| cinematic | ~5.5s/shot | fade, dissolve/black, orange–blue nhẹ, bars ngang 2.39:1 |
| product | ~3s/shot | pop, push, màu rõ chi tiết |
| event | ~3.5s/shot | slide, dissolve/flash điểm nhấn |
| social | ~2.2s/shot | hook ngắn, pop, push/slide |
| travel | ~4.5s/shot | slide nhẹ, màu ấm, không gian/chi tiết |
| education | ~7s/shot | typewriter, chuyển nhẹ, hình sạch |
| real_estate | ~6s/shot | fade, dissolve, màu tự nhiên |

Preset là điểm xuất phát. Bản dựng chuyên nghiệp cần chọn cảnh, nhịp và chữ theo tư liệu thật.

## Edit plan có chủ đích

`config/edit_plan.example.json` là ví dụ schema, không chạy được nếu chưa thay tên `scene_*.mp4`. Các đường dẫn tương đối tính từ file JSON khi dùng `--plan`, hoặc từ file Python khi nhúng.

```json
{
  "version": 3,
  "title": "Câu chuyện thương hiệu",
  "genre": "cinematic",
  "ratio": "16:9",
  "fps": 30,
  "media_dir": "footage",
  "clips": [
    {"file": "clip01.mp4", "source_in": 2.0, "duration": 4.0, "transition": "叠化"},
    {"file": "clip02.mp4", "source_in": 1.0, "duration": 5.0,
     "effects": [{"name": "噪点", "params": [6]}]}
  ],
  "texts": [
    {"start": 0.4, "duration": 3.2, "title": "TỪ NHỮNG ĐIỀU NHỎ",
     "subtitle": "Một câu chuyện được tạo nên mỗi ngày", "position": "center"}
  ],
  "source_volume": 0.2,
  "voice": null,
  "music": "bgm.mp3",
  "music_volume": 0.35,
  "music_duck_volume": 0.12,
  "overlays": []
}
```

Chạy `python capcut_editor.py --plan edit_plan.json --dry-run` để kiểm tra nguồn/timing. Sau đó chạy bỏ `--dry-run`, hoặc nhúng thành file riêng:

```powershell
python scripts/export_python.py edit_plan.json dung_video.py
python dung_video.py
```

Khi nhúng, đặt `media_dir` theo vị trí Python cuối cùng, thường `footage`. Không nhúng các đường dẫn tuyệt đối từ máy kiểm thử. Không có runtime JSON cần sửa khi người dùng nhận file Python này.

Các tùy chọn EDL:

- `clips`: nối liên tiếp, mỗi clip có `file`, `source_in`, `duration`; tùy chọn `volume`, `transition`, `effects`, `fit: "cover"|"contain"`, `x`, `y`. `transition: null` để clean cut. Giữ nguyên tốc độ 1.0x.
- `texts`: `start`, `duration`, `title`, `subtitle`, `position: "center"|"lower"`, tùy chọn `animation`, `color`. Hai track chữ riêng, tối đa 2 dòng/lớp. Chuỗi dài sẽ báo lỗi trước khi ghi draft.
- `subtitles`: `{start, duration, text}`; các thời điểm là giây tuyệt đối trên timeline.
- `overlays`: `{file, start, duration, x, y, scale, mode}`; thêm `frame: "cert"|"logo"` nếu cần khung PNG viền đồng; `mode: "native"` mặc định, hoặc Remotion/HyperFrames khi cài engine. Mỗi overlay một track, có thể chồng nhau. Native nhận PNG/MOV; engine chỉ nhận ảnh.
- `voice`, `voice_start`, `voice_volume`, `music`, `music_volume`, `music_duck_volume`. Voice dài hơn hình sẽ báo lỗi; hãy thêm cảnh, không tự cắt lời.
- `speech_blocks: [[1.0, 3.4], [4.0, 5.0]]` để duck BGM theo thoại trên nguồn gốc hoặc lịch thoại đã duyệt.
- `filter`, `filter_strength` (0–100), `filter_enabled`, `cinema_bars`. Tên filter/effect là enum nội bộ CapCut; tra `pycapcut` thay vì tự đoán. Preset đã chọn các enum có trong 0.0.4.
- `lut: "look.cube"`: FFmpeg tạo bản sao đã áp LUT của đoạn được chọn, native filter tắt để không áp màu hai lần. LUT bake không sửa slider trực tiếp trong CapCut. Muốn đổi LUT thì đổi plan/chạy lại.

`cover` crop giữa hình để phủ kín canvas. Người dựng phải xem chủ thể và chỉnh `x/y` hoặc `contain` khi chuyển ngang sang dọc; code không tự tracking chủ thể. Native filter là track màu chung và có thể tác động graphic phía dưới; tắt/chỉnh trong CapCut nếu cần giữ màu logo tuyệt đối.

Gói kèm 3 LUT sáng tạo SDR: copper warm, cinema cool và clean contrast trong `luts/`. Đây không phải LUT chuyển đổi LOG/HDR. Bản dựng CFT 60s cũ đã chuyển sang `config/cft_60s_legacy.json` để tham khảo timing; cần footage gốc và xác minh lại chứng nhận.

## Công cụ tùy chọn

Core **không cần Node, FFmpeg, AI API hay GPU**. Chỉ cài công cụ tương ứng khi cần:

```powershell
.\.cft-editor-venv\Scripts\python.exe -m pip install -r requirements-scenes.txt
.\.cft-editor-venv\Scripts\python.exe capcut_editor.py --detect-scenes

.\.cft-editor-venv\Scripts\python.exe -m pip install -r requirements-whisper.txt
.\.cft-editor-venv\Scripts\python.exe capcut_editor.py --plan edit_plan.json --transcribe

.\.cft-editor-venv\Scripts\python.exe -m pip install -r requirements-lut.txt
.\.cft-editor-venv\Scripts\python.exe capcut_editor.py --plan edit_plan.json --lut .\look.cube
```

Whisper dùng CPU int8, lần đầu tải model; cần voice riêng để `--transcribe`. Nếu không dùng nhận dạng, phụ đề đã được biên tập có thể nhúng trực tiếp trong `subtitles`. LUT cũng dùng được với FFmpeg đã có trên PATH.

Remotion/HyperFrames và MoneyPrinterTurbo: xem `references/INTEGRATIONS.md`. Chúng là phần mở rộng, không làm thay đổi luồng xuất CapCut. Để giữ đúng “một Python”, editor có thể render sẵn overlay MOV rồi bàn giao asset cùng file Python.

## Đường dẫn và khả năng tương thích

- Windows: tự dò từ `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft`. Nếu bạn đổi nơi lưu, dùng `--drafts-dir "D:\CapCutDrafts"`.
- macOS: thử `~/Movies/CapCut/User Data/Projects/com.lveditor.draft`; đường dẫn/hiệu ứng tùy phiên bản, chưa kiểm thử CapCut macOS.
- Linux: chỉ tạo/kiểm tra cấu trúc draft với `--drafts-dir`, không phải môi trường chạy CapCut PC.
- Tạo một draft bất kỳ trong CapCut trước để có thư mục, rồi thoát app và icon khay hệ thống. Python chặn chạy khi phát hiện `CapCut.exe` trên Windows.
- Draft mới có timestamp; không ghi đè. `--name` nếu trùng sẽ báo lỗi. Giữ nguyên `footage/`, `editor_assets/` và các audio/ảnh được tham chiếu để tránh offline media.
- Các hiệu ứng có thể cần CapCut tải asset, đăng nhập hoặc Pro; hỗ trợ draft của pycapcut không phải API chính thức ổn định cho mọi bản CapCut. Kiểm tra vài giây đầu, chữ Việt, transition và audio trước khi export.

## Xác minh

Xem `VALIDATION.md` để biết phần đã chạy thật và phần chưa kiểm thử trong CapCut Windows. Chạy bộ kiểm thử:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Kiểm thử synthetic video cần FFmpeg; test scene detection bỏ qua nếu chưa cài dependency tùy chọn. Không có source footage riêng tư hoặc API key trong gói.
