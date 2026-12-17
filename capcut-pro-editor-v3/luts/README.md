# Ba creative LUT đi kèm

Các LUT tự tạo cho bản nâng cấp, 17×17×17 điểm, RGB [0,1]. Không sao chép LUT thương mại hoặc LUT của camera.

- `copper_warm_rec709.cube`: ấm nhẹ, giữ sắc đồng và tương phản vừa.
- `cinema_cool_rec709.cube`: bóng mát nhẹ, giảm saturation ít, tương phản sâu hơn.
- `clean_contrast_rec709.cube`: tăng tương phản và độ tươi nhẹ, phù hợp nguồn sạch.

Chỉ là creative look cho nguồn SDR hiển thị thông thường đã cân bằng, **không phải chuyển đổi LOG/HDR sang Rec.709**. Thử trên frame/shot đại diện trước khi áp cả video.

```powershell
python capcut_editor.py --plan edit_plan.json --lut luts/copper_warm_rec709.cube
```

Cần FFmpeg hoặc `requirements-lut.txt`. Script chỉ bake các đoạn được chọn thành file trong `editor_assets`, giữ source gốc, đặt chúng vào draft và tắt native filter để tránh áp màu hai lần. Muốn đổi LUT thì chạy lại với LUT khác; đây không phải một LUT native điều chỉnh được trong CapCut.
