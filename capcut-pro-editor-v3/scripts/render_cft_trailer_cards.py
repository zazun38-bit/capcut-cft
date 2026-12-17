#!/usr/bin/env python3
"""Render Movie-Trailer Cinematic Intro (~12.5s) and Outro (~11.0s) using 4K Pillow art + FFmpeg supersampled zoompan & xfade."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import capcut_editor as editor  # noqa: E402

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
W4K, H4K = 3840, 2160
FPS = 30


def hex_rgb(value: str) -> tuple[int, int, int]:
    v = value.lstrip("#")
    return (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16))


def draw_tracked_centered(draw: ImageDraw.ImageDraw, text: str, cx: float, y: float, font: ImageFont.FreeTypeFont, fill, tracking: int = 0) -> None:
    if tracking <= 0:
        draw.text((cx, y), text, font=font, fill=fill, anchor="mm")
        return
    widths = [font.getlength(ch) for ch in text]
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    x = cx - total_w / 2.0
    for ch, cw in zip(text, widths):
        draw.text((x + cw / 2.0, y), ch, font=font, fill=fill, anchor="mm")
        x += cw + tracking


def paste_logo(canvas: Image.Image, target_h: int, center_x: int, center_y: int) -> None:
    logo = Image.open(ROOT / "footage" / "LOGO FULL COLOR.png").convert("RGBA")
    bbox = logo.getbbox()
    if bbox:
        logo = logo.crop(bbox)
    tw = round(logo.width * target_h / logo.height)
    logo = logo.resize((tw, target_h), Image.Resampling.LANCZOS)
    canvas.paste(logo, (center_x - tw // 2, center_y - target_h // 2), logo)


def make_light_arch_opener(out_png: Path) -> None:
    """Intro Beat 1 (4K): Clean architectural light gradient + navy grid + copper accents + logo + 'CFT VINA COPPER PRESENTS'."""
    yy = np.linspace(0.0, 1.0, H4K, dtype=np.float32)[:, None, None]
    c0 = np.array(hex_rgb("#F7FAFF"), dtype=np.float32)
    c1 = np.array(hex_rgb("#DCE6F5"), dtype=np.float32)
    arr = np.broadcast_to((c0 * (1.0 - yy) + c1 * yy).clip(0, 255).astype(np.uint8), (H4K, W4K, 3)).copy()
    bg = Image.fromarray(arr).convert("RGBA")
    draw = ImageDraw.Draw(bg)

    grid_col = (*hex_rgb("#25408F"), 24)
    for gx in range(0, W4K, 240):
        draw.line((gx, 0, gx, H4K), fill=grid_col, width=2)
    for gy in range(0, H4K, 240):
        draw.line((0, gy, W4K, gy), fill=grid_col, width=2)

    copper = (*hex_rgb("#D99B52"), 225)
    draw.rectangle((84, 84, W4K - 85, H4K - 85), outline=copper, width=5)
    draw.line((W4K // 2 - 420, 1280, W4K // 2 + 420, 1280), fill=copper, width=5)

    paste_logo(bg, target_h=620, center_x=W4K // 2, center_y=840)
    f_sub = ImageFont.truetype(FONT_BOLD, 64)
    draw_tracked_centered(draw, "CFT VINA COPPER PRESENTS", W4K / 2.0, 1440, f_sub, hex_rgb("#25408F"), tracking=18)
    bg.convert("RGB").save(out_png)


def make_dark_theme_card(
    out_png: Path,
    kicker: str,
    headline: str,
    tagline: str | None = None,
    with_logo_top: bool = False,
    with_footer_brand: bool = False,
) -> None:
    """Dark cinematic poster card (4K) with #081220 -> #142D52 glow + copper illumination + wide-tracked typography."""
    yy, xx = np.mgrid[0:H4K, 0:W4K].astype(np.float32)
    ny, nx = yy / (H4K - 1), xx / (W4K - 1)
    c0 = np.array(hex_rgb("#081220"), dtype=np.float32)
    c1 = np.array(hex_rgb("#142D52"), dtype=np.float32)
    grad = c0 * (1.0 - ny[..., None]) + c1 * ny[..., None]

    # Diagonal copper atmospheric glow & subtle smoky wave.
    glow_dist = np.sqrt(((nx - 0.50) / 0.42) ** 2 + ((ny - 0.46) / 0.36) ** 2)
    copper_a = (np.clip(1.0 - glow_dist, 0.0, 1.0) ** 2.1) * 0.24
    copper = np.array(hex_rgb("#F5AB4D"), dtype=np.float32)
    grad = grad * (1.0 - copper_a[..., None]) + copper * copper_a[..., None]

    vig = 1.0 - 0.35 * np.clip(((nx - 0.5) / 0.62) ** 2 + ((ny - 0.5) / 0.62) ** 2, 0.0, 1.0)
    grad *= vig[..., None]

    if with_logo_top:
        # Soft mist behind logo in upper half so dark blue emblem stays crisp without any white box.
        h_dist = np.sqrt(((nx - 0.5) / 0.24) ** 2 + ((ny - 0.31) / 0.22) ** 2)
        halo_a = (np.clip(1.0 - h_dist, 0.0, 1.0) ** 2.0) * 0.68
        halo_col = np.array([232.0, 240.0, 252.0], dtype=np.float32)
        grad = grad * (1.0 - halo_a[..., None]) + halo_col * halo_a[..., None]

    bg = Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8)).convert("RGBA")
    draw = ImageDraw.Draw(bg)

    if with_logo_top:
        paste_logo(bg, target_h=560, center_x=W4K // 2, center_y=670)
        draw.line((W4K // 2 - 440, 1100, W4K // 2 + 440, 1100), fill=(*hex_rgb("#F5AB4D"), 215), width=5)
        f_main = ImageFont.truetype(FONT_BOLD, 138)
        f_tag = ImageFont.truetype(FONT_REG, 62)
        draw_tracked_centered(draw, headline, W4K / 2.0, 1360, f_main, hex_rgb("#F5AB4D"), tracking=18)
        if tagline:
            draw_tracked_centered(draw, tagline, W4K / 2.0, 1550, f_tag, hex_rgb("#F7FAFF"), tracking=14)
    elif with_footer_brand:
        # Intro Beat 4: Main title centered + sleek bottom brand bar with small logo.
        draw.line((W4K // 2 - 460, 790, W4K // 2 + 460, 790), fill=(*hex_rgb("#F5AB4D"), 210), width=5)
        f_main = ImageFont.truetype(FONT_BOLD, 154)
        draw_tracked_centered(draw, headline, W4K / 2.0, 1020, f_main, hex_rgb("#F7FAFF"), tracking=14)
        draw.line((W4K // 2 - 460, 1240, W4K // 2 + 460, 1240), fill=(*hex_rgb("#F5AB4D"), 210), width=5)

        # Clean bottom footer bar (transparent dark navy strip + small halo + logo + Vietnamese company name).
        draw.rectangle((0, 1740, W4K, H4K), fill=(8, 18, 32, 220))
        draw.line((0, 1740, W4K, 1740), fill=(*hex_rgb("#D99B52"), 180), width=3)
        # Soft small circular ivory mist for footer mini-logo.
        draw.ellipse((1160, 1835, 1360, 2045), fill=(235, 242, 252, 220))
        paste_logo(bg, target_h=150, center_x=1260, center_y=1940)
        f_foot = ImageFont.truetype(FONT_BOLD, 58)
        draw_tracked_centered(draw, kicker, 2120, 1940, f_foot, hex_rgb("#F5AB4D"), tracking=8)
    else:
        # Poster theme card (Intro Beat 3 & Outro Beat 2).
        f_kicker = ImageFont.truetype(FONT_BOLD, 64)
        f_head = ImageFont.truetype(FONT_BOLD, 172)
        f_tag = ImageFont.truetype(FONT_REG, 62)
        if kicker:
            draw_tracked_centered(draw, kicker, W4K / 2.0, 770 if tagline else 840, f_kicker, hex_rgb("#F5AB4D"), tracking=14)
        draw_tracked_centered(draw, headline, W4K / 2.0, 1060 if tagline else 1120, f_head, hex_rgb("#F7FAFF"), tracking=20)
        if tagline:
            draw.line((W4K // 2 - 480, 1280, W4K // 2 + 480, 1280), fill=(*hex_rgb("#D99B52"), 200), width=4)
            draw_tracked_centered(draw, tagline, W4K / 2.0, 1440, f_tag, hex_rgb("#E2EAF5"), tracking=14)

    bg.convert("RGB").save(out_png)


def encode_zoom_card(ff: str, img_path: Path, out_mp4: Path, dur: float, z_end: float = 1.055, fade_out_tail: float = 0.0) -> None:
    frames = round(dur * FPS)
    z_step = (z_end - 1.0) / max(1, frames)
    vf = (
        f"zoompan=z='min(1+{z_step:.6f}*on,{z_end:.4f})':d={frames}:s=1920x1080:fps={FPS}"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',format=yuv420p"
    )
    if fade_out_tail > 0:
        vf += f",fade=t=out:st={dur - fade_out_tail:.3f}:d={fade_out_tail:.3f}"
    subprocess.run([
        ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-loop", "1", "-i", str(img_path), "-t", f"{dur:.3f}",
        "-vf", vf,
        "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p",
        str(out_mp4),
    ], check=True, timeout=300)


def encode_montage_clip(ff: str, src_rel: str, t_in: float, dur: float, out_mp4: Path, td: Path) -> None:
    shutil.copyfile(ROOT / "luts" / "copper_warm_rec709.cube", td / "warm.cube")
    frames = round(dur * FPS)
    z_step = 0.06 / max(1, frames)
    vf = (
        "lut3d=file=warm.cube:interp=tetrahedral,"
        "scale=2560:1440:force_original_aspect_ratio=increase,crop=2560:1440,"
        f"zoompan=z='min(1+{z_step:.6f}*on,1.06)':d={frames}:s=1920x1080:fps={FPS}"
        ":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',format=yuv420p"
    )
    subprocess.run([
        ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-ss", f"{t_in:.3f}", "-i", str((ROOT / src_rel).resolve()), "-t", f"{dur:.3f}",
        "-an", "-vf", vf,
        "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p",
        str(out_mp4),
    ], cwd=td, check=True, timeout=300)


def concat_xfades(ff: str, items: list[tuple[Path, float, str, float]], out_mp4: Path, fade_in_first: float = 0.35, fade_out_last: float = 0.0) -> float:
    """items: list of (mp4_path, duration, transition_to_next, xfade_dur_to_next)."""
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
    for p, _, _, _ in items:
        cmd += ["-i", str(p)]
    parts = []
    cur_label = "0:v"
    cur_time = items[0][1]
    for idx in range(len(items) - 1):
        tr_name = items[idx][2]
        tr_dur = items[idx][3]
        offset = round(cur_time - tr_dur, 3)
        next_label = f"v{idx+1}"
        parts.append(f"[{cur_label}][{idx+1}:v]xfade=transition={tr_name}:duration={tr_dur:.3f}:offset={offset:.3f}[{next_label}]")
        cur_label = next_label
        cur_time = round(offset + items[idx + 1][1], 3)

    tail_filters = []
    if fade_in_first > 0:
        tail_filters.append(f"fade=t=in:st=0:d={fade_in_first:.3f}")
    if fade_out_last > 0:
        tail_filters.append(f"fade=t=out:st={cur_time - fade_out_last:.3f}:d={fade_out_last:.3f}")
    tail_filters.append("format=yuv420p")
    fc = ";".join(parts) + f";[{cur_label}]" + ",".join(tail_filters) + "[vout]"
    cmd += [
        "-filter_complex", fc, "-map", "[vout]",
        "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, timeout=300)
    return cur_time


def main() -> int:
    editor.bootstrap(no_install=True)
    ff = editor.ffmpeg_executable()
    intro_out = ROOT / "editor_assets" / "cft_intro_trailer.mp4"
    outro_out = ROOT / "editor_assets" / "cft_outro_trailer.mp4"

    with tempfile.TemporaryDirectory(prefix="trailer_") as td_str:
        td = Path(td_str)

        # === INTRO TRAILER (~12.5s) ===
        p_b1 = td / "i_b1.png"
        p_b3 = td / "i_b3.png"
        p_b4 = td / "i_b4.png"
        make_light_arch_opener(p_b1)
        make_dark_theme_card(p_b3, "HÀNH TRÌNH VĂN HÓA DOANH NGHIỆP", "ĐỒNG LÒNG VƯƠN XA", "UY TÍN  •  CHẤT LƯỢNG  •  ĐỒNG TIẾN")
        make_dark_theme_card(p_b4, "CÔNG TY DÂY ĐỒNG VIỆT NAM CFT", "VĂN HÓA DOANH NGHIỆP CFT", with_footer_brand=True)

        i_b1, i_m1, i_m2, i_m3, i_b3, i_b4 = [td / f"iv_{k}.mp4" for k in range(6)]
        encode_zoom_card(ff, p_b1, i_b1, 3.20, z_end=1.06)
        encode_montage_clip(ff, "footage/00_Broll_Chung/AHAO2662.MP4", 99.0, 1.65, i_m1, td)
        encode_montage_clip(ff, "footage/JWRK0543.MP4", 350.0, 1.65, i_m2, td)
        encode_montage_clip(ff, "footage/SKXS6853.MP4", 18.0, 1.65, i_m3, td)
        encode_zoom_card(ff, p_b3, i_b3, 3.10, z_end=1.05)
        encode_zoom_card(ff, p_b4, i_b4, 2.90, z_end=1.04)

        # Durations: 3.20 + 1.65 + 1.65 + 1.65 + 3.10 + 2.90 - (0.35 + 0.25 + 0.25 + 0.30 + 0.30) = 12.70s (~12.5s)
        intro_dur = concat_xfades(
            ff,
            [
                (i_b1, 3.20, "fadeblack", 0.35),
                (i_m1, 1.65, "fade", 0.25),
                (i_m2, 1.65, "fade", 0.25),
                (i_m3, 1.65, "fadeblack", 0.30),
                (i_b3, 3.10, "fade", 0.30),
                (i_b4, 2.90, "fade", 0.0),
            ],
            intro_out,
            fade_in_first=0.35,
            fade_out_last=0.40,
        )

        # === OUTRO TRAILER (~11.0s) ===
        o_p2 = td / "o_b2.png"
        o_p3 = td / "o_b3.png"
        make_dark_theme_card(o_p2, "CHUẨN MỰC CHẤT LƯỢNG", "VỮNG BƯỚC TƯƠNG LAI", tagline=None)
        make_dark_theme_card(o_p3, "", "CFT VINA COPPER", "UY TÍN  •  CHẤT LƯỢNG  •  ĐỒNG TIẾN", with_logo_top=True)

        o_m1, o_m2, o_m3, o_b2, o_b3 = [td / f"ov_{k}.mp4" for k in range(5)]
        encode_montage_clip(ff, "footage/NBHW8659.MP4", 4.0, 1.60, o_m1, td)
        encode_montage_clip(ff, "footage/DHXL0069.MP4", 102.0, 1.60, o_m2, td)
        encode_montage_clip(ff, "footage/00_Broll_Chung/AHAO2662.MP4", 32.0, 1.60, o_m3, td)
        encode_zoom_card(ff, o_p2, o_b2, 3.40, z_end=1.05)
        encode_zoom_card(ff, o_p3, o_b3, 4.00, z_end=1.04)

        # Durations: 1.60 + 1.60 + 1.60 + 3.40 + 4.00 - (0.30 + 0.30 + 0.30 + 0.30) = 11.00s!
        outro_dur = concat_xfades(
            ff,
            [
                (o_m1, 1.60, "fade", 0.30),
                (o_m2, 1.60, "fade", 0.30),
                (o_m3, 1.60, "fadeblack", 0.30),
                (o_b2, 3.40, "fade", 0.30),
                (o_b3, 4.00, "fade", 0.0),
            ],
            outro_out,
            fade_in_first=0.30,
            fade_out_last=1.00,
        )

        # Preview grid across Intro (1.5s, 5.0s, 8.5s, 11.2s) and Outro (1.8s, 5.5s, 8.5s) + BGĐ (10s).
        bgd_path = ROOT / "editor_assets" / "ban_giam_doc_single_take.mp4"
        samples = [
            (intro_out, 1.5, "Intro B1 Opener @1.5s"),
            (intro_out, 4.8, "Intro B2 Montage @4.8s"),
            (intro_out, 8.5, "Intro B3 Theme @8.5s"),
            (intro_out, 11.2, "Intro B4 Title @11.2s"),
            (bgd_path, 10.0, "BGĐ Single Take @10s"),
            (outro_out, 2.0, "Outro B1 Montage @2.0s"),
            (outro_out, 5.8, "Outro B2 Message @5.8s"),
            (outro_out, 8.5, "Outro B3 Brand @8.5s"),
        ]
        canvas = Image.new("RGB", (1920, 540), (15, 15, 15))
        draw_p = ImageDraw.Draw(canvas)
        for idx, (vp, ts, lbl) in enumerate(samples):
            fp = td / f"prev_{idx}.jpg"
            subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-ss", str(ts), "-i", str(vp), "-frames:v", "1", "-vf", "scale=480:-2", str(fp)], check=True)
            r, c = divmod(idx, 4)
            canvas.paste(Image.open(fp).convert("RGB").resize((480, 270)), (c * 480, r * 270))
            draw_p.rectangle([c * 480, r * 270, c * 480 + 280, r * 270 + 24], fill=(0, 0, 0))
            draw_p.text((c * 480 + 8, r * 270 + 5), lbl, fill=(255, 230, 120))
        prev_file = ROOT / "editor_assets" / "broll_previews" / "v5_trailer_and_bgd_preview.jpg"
        canvas.save(prev_file, quality=90)

    print(f"INTRO_TRAILER: {intro_out} ({intro_dur:.2f}s)")
    print(f"OUTRO_TRAILER: {outro_out} ({outro_dur:.2f}s)")
    print(f"PREVIEW: {prev_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
