# Playbook biên tập

## Cấu trúc thay đổi theo video

| Thể loại | Cấu trúc gợi ý | Nhịp/hiệu ứng | Tránh |
|---|---|---|---|
| TVC doanh nghiệp | hook → năng lực → quy trình/con người → chứng cứ → CTA | 3–6s/shot, dissolve nhẹ, lower third rõ | Bịa chứng nhận, thông số không đọc được |
| Cinematic | establishing → detail → build-up → peak → resolve | 3–8s, giữ chuyển động có chủ đích, fade, grade nhẹ | Gắn black bars lên mọi video dọc, màu quá tay |
| Product | hero/hook → chi tiết → use case → hero/CTA | 1.5–4s, pop ngắn, push ở điểm nhấn | Chữ che sản phẩm, suy diễn lợi ích chưa chứng minh |
| Event | không gian → người → hoạt động → highlight → kết | 2–5s, mix wide/medium/close, flash có tiết chế | Lặp crowd shot, nhạc lấn phát biểu |
| Social/Reels | hook 0–2s → value → payoff → CTA | 1–3s, caption ngắn, safe area dọc | Crop mất mặt/tay, caption dưới UI app |
| Travel | không gian → trải nghiệm → chi tiết → cảm xúc | 3–6s, chuyển động liên tục, màu tự nhiên | Đổi nhiệt màu qua mỗi cảnh, quá nhiều transition |
| Education | vấn đề → từng bước → ví dụ → recap | 4–10s, chữ theo ý, hình đủ lâu đọc | Typewriter quá chậm, nhạc át lời |
| Real estate | ngoại cảnh → lối vào → phòng chính → điểm nổi bật → kết | 4–8s, dissolve, đường thẳng và ánh sáng sạch | Khẳng định diện tích/pháp lý không có chứng cứ |

Thời lượng là tham khảo. Cắt theo hành động, câu thoại và nội dung thật, không chia cứng mọi clip bằng nhau.

## Shot log tối thiểu

`file | source in | source out | nội dung nhìn thấy | chất lượng | vai trò | quyết định`

Dùng timecode có đủ độ chính xác; map về 30fps khi lập EDL. Xem cả đầu/cuối đoạn chọn để tránh hụt hành động. Không sử dụng AI stock thay tư liệu thật nếu người dùng đang cần video về nhà máy/sản phẩm/sự kiện của họ.

## Chữ

Hook/tiêu đề chỉ nói một ý. Caption có thể tách cụm 3–8 từ nhưng không bẻ sai nghĩa. Tên riêng, website, đơn vị, số liệu cần kiểm tra. Chữ nội dung nên là native CapCut; chỉ dùng MOV overlay khi chuyển động/đồ họa thực sự cần renderer ngoài.

Bộ dựng có giới hạn hai dòng để hạn chế layout hỏng. Khi có cả lower third và caption, cân nhắc bỏ phụ đề mô tả trong đoạn đang có lời thoại để giữ khoảng trống. Không hứa chống tràn chữ trên mọi font trước khi xem CapCut thực tế.

## Màu và effects

Chỉnh cân bằng giữa các shot trước khi chọn “look”. Chỉ dùng một look chính. Không áp LUT dành cho camera/profile khác vào nguồn không xác định. Grain, glow, blur, flare không sửa được footage out-focus hoặc cháy sáng. Hiệu ứng native có thể phụ thuộc Pro/download; dùng fallback rõ ràng khi máy đích không có.

Một số enum đã đối chiếu pycapcut 0.0.4:

| Mục đích | Enum |
|---|---|
| Chữ fade/slide/pop/typewriter | `TextIntro.渐显`, `.向上滑动`, `.弹出`, `.打字机` |
| Chữ out | `TextOutro.渐隐` |
| Chuyển cảnh | `TransitionType.叠化`, `.闪黑`, `.White_Flash`, `.推近`, `.右移` |
| Màu | `FilterType.暖阳`, `.橙蓝`, `.清晰`, `.自然`, `.质感`, `.暖黄`, `.净透` |
| Grain nhẹ | `VideoSceneEffectType.噪点`, `params=[6]` |
| Fade footage/overlay | `IntroType.渐显`, `OutroType.渐隐` |

`getattr` kiểm tra tồn tại là cần thiết nhưng không chứng minh asset đã tải ở CapCut của người dùng.

## Âm thanh

Audio cần có vai trò: lời nói, âm trường, nhạc. Với phỏng vấn, giữ `volume` source và xác định `speech_blocks` để duck. Với TVC nhạc + voice riêng, thường mute source nhưng có thể giữ chi tiết âm máy/hoạt động có chủ đích. Cân gain theo nghe thực tế; các mức 0.35/0.12 chỉ là mặc định, không phải chuẩn loudness đo LUFS. Không tuyên bố beat sync nếu chưa phân tích beat và đặt điểm cắt thật.

## Handoff

Một `dung_video.py` đã nhúng plan; asset render thêm nếu có; lệnh chạy duy nhất và tên draft. Không đưa nhật ký kỹ thuật dài vào giao diện người dùng. Nếu phụ thuộc CapCut build/Pro chưa xác minh, nói ngắn gọn. Không tự export video cuối thay người dùng.
