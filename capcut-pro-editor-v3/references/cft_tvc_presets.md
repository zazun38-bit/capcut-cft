# CFT Brand Reference — v3

Chỉ áp dụng cho dự án CFT. Các yêu cầu thương hiệu từ bản nguồn được giữ làm tài liệu tham khảo; xác minh nội dung thật của footage/chứng nhận trước khi viết caption.

## Nhận diện

- Danh xưng: “Công ty Dây đồng Việt Nam CFT” hoặc “CFT VINA COPPER”.
- Sản phẩm: “Dây đồng Rod”, “Dây đồng Wire” nếu đúng hình và brief.
- Giữ quy ước nội dung từ bản nguồn: tránh “mét”/“từng mét”, hạn chế thông số kỹ thuật vụn vặt.
- Đồng: `#F5AB4D`; viền `#D99B52`; navy `#0B192C`; trắng `#F7FAFF`; xanh `#25408F`.
- Logo/chứng nhận dùng `frame: "logo"` hoặc `frame: "cert"` để tạo PNG viền đồng và shadow bằng Pillow ngay trong Python core. Remotion/HyperFrames dùng khung động riêng.
- Không dùng tên file như bằng chứng chứng nhận: các tên `RoHS...png` trong bản v2 có thể chứa chứng nhận khác. Kiểm tra ảnh.

## Chuyển preset v2 sang v3

| Style cũ | Cấu hình gợi ý v3 |
|---|---|
| corporate_trust | `genre: corporate`, `filter: 暖阳`, `filter_strength: 25` |
| industrial_cinematic | `genre: cinematic`, `filter: 橙蓝`, `filter_strength: 25` |
| clean_tech | `genre: corporate`, `filter: 清晰`, `filter_strength: 25` |
| modern_dynamic | `genre: social`, `filter: 质感`, `filter_strength: 20` |
| green_esg | `genre: corporate`, `filter: 自然`, `filter_strength: 20` |

Một số tên ở bản cũ như `胶片` không có trong pycapcut 0.0.4. Dùng enum được kiểm chứng. `config/cft_60s_legacy.json` giữ timecode/text/asset của bản nguồn để chuyển đổi; chưa xác minh vì ZIP không chứa footage. Cần thêm voice/BGM và rà nội dung chứng nhận trước khi dùng.

## Tinh chỉnh thủ công nếu cần

Bản v2 gợi ý Contrast +12, Highlights −18, Shadows −8, Temp +7, Tint +4, Vibrance +10, Saturation +5, Vignette +14. Đây là **tham khảo thủ công trong CapCut**, không được script tự áp cả tám thông số và không phải công thức chuẩn cho mọi shot. Với nguồn cần grade cố định có thể thử LUT `luts/copper_warm_rec709.cube` trên SDR đã cân bằng.

## Lời bình

Vbee “Minh Quân Pro” 1x, khoảng 16.5–16.7 ký tự/giây là ước lượng từ workflow gốc. Luôn đo audio thực tế trước khi chốt timeline. Nếu dán Vbee, viết thành đoạn liền mạch có dấu cách đúng; không suy ra thời lượng chính xác chỉ từ số ký tự.

## Hashtag tham khảo

`#CFT #CFTVinaCopper #DayDongVietNam #HanhTrinhXanh #ChungNhanQuocTe #PhatTrienBenVung #TuHaoThuongHieuViet`

Chỉ dùng hashtag chứng nhận/quốc tế khi nội dung đã được xác minh.
