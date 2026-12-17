#!/usr/bin/env python3
"""Render ultra-smooth sub-pixel Intro (~13.0s) and Extended 6-scene Outro (~16.5s) V6 MP4s (NO zoompan!).

Features:
- True sub-pixel bicubic crop-resize camera zoom via Pillow float `box=(x0, y0, x1, y1)` -> 30fps rawvideo pipe.
- Cinematic Light Sweep clipped strictly to LOGO FULL COLOR.png alpha mask.
- Anamorphic Horizontal Lens Flare + slow-drifting bokeh particles.
- Clean 16:9 1920x1080 CFR 30fps H.264 (-g 15 -keyint_min 15 -sc_threshold 0 -bf 0 -pix_fmt yuv420p).
"""
from __future__ import annotations

import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import capcut_editor as editor  # noqa: E402

WIDTH, HEIGHT, FPS = 1920, 1080, 30
CANVAS_W, CANVAS_H = 2304, 1296  # 1.2x hi-res master for silky float bicubic zoom without quality loss
FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"


def hex_rgb(value: str) -> tuple[int, int, int]:
    v = value.lstrip("#")
    return (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16))


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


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


def make_dark_navy_backdrop() -> np.ndarray:
    """Deep cinematic navy #07111F -> #102442 with radial warm center glow & vignette."""
    yy, xx = np.mgrid[0:CANVAS_H, 0:CANVAS_W].astype(np.float32)
    ny, nx = yy / (CANVAS_H - 1), xx / (CANVAS_W - 1)
    c0 = np.array(hex_rgb("#07111F"), dtype=np.float32)
    c1 = np.array(hex_rgb("#112645"), dtype=np.float32)
    grad = c0 * (1.0 - ny[..., None]) + c1 * ny[..., None]
    glow_dist = np.sqrt(((nx - 0.50) / 0.45) ** 2 + ((ny - 0.44) / 0.38) ** 2)
    copper_a = (np.clip(1.0 - glow_dist, 0.0, 1.0) ** 2.1) * 0.22
    copper = np.array(hex_rgb("#F5AB4D"), dtype=np.float32)
    grad = grad * (1.0 - copper_a[..., None]) + copper * copper_a[..., None]
    vig = 1.0 - 0.38 * np.clip(((nx - 0.5) / 0.62) ** 2 + ((ny - 0.5) / 0.62) ** 2, 0.0, 1.0)
    return (grad * vig[..., None]).clip(0, 255).astype(np.uint8)


def generate_bokeh_particles(count: int = 28, seed: int = 42) -> list[dict]:
    rng = np.random.default_rng(seed)
    particles = []
    for _ in range(count):
        particles.append({
            "x": float(rng.uniform(0.08, 0.92) * CANVAS_W),
            "y": float(rng.uniform(0.10, 0.90) * CANVAS_H),
            "vx": float(rng.uniform(-18.0, 22.0)),
            "vy": float(rng.uniform(-24.0, -8.0)),
            "r": float(rng.uniform(8.0, 28.0)),
            "alpha": float(rng.uniform(0.12, 0.34)),
            "warm": bool(rng.random() > 0.30),
        })
    return particles


def render_bokeh_layer(particles: list[dict], t: float) -> Image.Image:
    layer = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for p in particles:
        px = (p["x"] + p["vx"] * t) % CANVAS_W
        py = (p["y"] + p["vy"] * t) % CANVAS_H
        r = p["r"]
        a = round(255 * p["alpha"] * (0.75 + 0.25 * math.sin(t * 1.6 + p["x"] * 0.01)))
        col = (245, 171, 77, a) if p["warm"] else (120, 195, 255, a)
        draw.ellipse((px - r, py - r, px + r, py + r), fill=col)
    return layer.filter(ImageFilter.GaussianBlur(10))


def load_logo_hi(target_h: int = 360) -> tuple[np.ndarray, np.ndarray]:
    im = Image.open(ROOT / "footage" / "LOGO FULL COLOR.png").convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    tw = round(im.width * target_h / im.height)
    im = im.resize((tw, target_h), Image.Resampling.LANCZOS)
    arr = np.array(im, dtype=np.float32)
    return arr[..., :3], arr[..., 3:4] / 255.0


def apply_logo_with_sweep_and_flare(
    frame_rgb: np.ndarray,
    logo_rgb: np.ndarray,
    logo_alpha: np.ndarray,
    center_y: int,
    t: float,
    appear_dur: float = 0.85,
) -> np.ndarray:
    """Composite transparent Logo with diagonal Light Sweep (alpha-clipped) & Anamorphic Horizontal Flare."""
    lh, lw = logo_rgb.shape[:2]
    x0, y0 = (CANVAS_W - lw) // 2, center_y - lh // 2
    x1, y1 = x0 + lw, y0 + lh

    vis = ease_out_cubic(t / appear_dur)
    out = frame_rgb.astype(np.float32)

    # 1. Soft radial mist behind logo so deep-blue C stays sharp against #07111F navy.
    yy_l, xx_l = np.mgrid[0:CANVAS_H, 0:CANVAS_W].astype(np.float32)
    mist_d = np.sqrt(((xx_l - CANVAS_W / 2.0) / 420.0) ** 2 + ((yy_l - center_y) / 260.0) ** 2)
    mist_a = (np.clip(1.0 - mist_d, 0.0, 1.0) ** 2.0) * (0.64 * vis)
    mist_col = np.array([228.0, 238.0, 252.0], dtype=np.float32)
    out = out * (1.0 - mist_a[..., None]) + mist_col * mist_a[..., None]

    # 2. Anamorphic Horizontal Lens Flare streak behind logo (warm copper + faint cyan core).
    flare_cx = CANVAS_W / 2.0 + 180.0 * math.sin(t * 0.65)
    flare_rx = 760.0 + 140.0 * math.sin(t * 0.9)
    flare_ry = 16.0
    flare_x = np.exp(-((xx_l - flare_cx) / flare_rx) ** 2)
    flare_y = np.exp(-((yy_l - (center_y + 18.0)) / flare_ry) ** 2)
    flare_intensity = (flare_x * flare_y) * (0.52 * vis)
    flare_core = np.exp(-((yy_l - (center_y + 18.0)) / 4.5) ** 2) * flare_x * (0.38 * vis)
    out += flare_intensity[..., None] * np.array([245.0, 171.0, 77.0], dtype=np.float32)
    out += flare_core[..., None] * np.array([210.0, 240.0, 255.0], dtype=np.float32)

    # 3. Diagonal Cinematic Light Sweep clipped STRICTLY to Logo pixels (alpha channel).
    if vis > 0.01:
        yy_p, xx_p = np.mgrid[0:lh, 0:lw].astype(np.float32)
        nx_p = xx_p / max(1, lw - 1)
        ny_p = yy_p / max(1, lh - 1)
        # Sweep repeats smoothly around t=0.8..2.6s across diagonal u = nx + 0.55*ny.
        sweep_pos = ((t - 0.35) * 0.85) % 2.4 - 0.3
        band = np.exp(-(((nx_p + 0.55 * ny_p) - sweep_pos) ** 2) / 0.022)
        sweep_rgb = np.clip(logo_rgb + band[..., None] * np.array([255.0, 244.0, 205.0], dtype=np.float32) * 0.85, 0, 255)
        a_patch = logo_alpha * vis
        out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1.0 - a_patch) + sweep_rgb * a_patch

    return np.clip(out, 0, 255).astype(np.uint8)


def subpixel_zoom_frame(master: Image.Image, progress: float, z_start: float = 1.00, z_end: float = 1.055) -> bytes:
    z = z_start + (z_end - z_start) * progress
    bw = CANVAS_W / z
    bh = CANVAS_H / z
    x0 = (CANVAS_W - bw) / 2.0
    y0 = (CANVAS_H - bh) / 2.0
    cropped = master.resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC, box=(x0, y0, x0 + bw, y0 + bh))
    return cropped.tobytes()


def pipe_frames_card(ff: str, out_mp4: Path, dur: float, frame_fn) -> None:
    n_frames = round(dur * FPS)
    cmd = [
        ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-",
        "-r", str(FPS), "-c:v", "libx264", "-crf", "17", "-preset", "fast",
        "-g", "15", "-keyint_min", "15", "-sc_threshold", "0", "-bf", "0",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for f in range(n_frames):
        t = f / FPS
        p = f / max(1, n_frames - 1)
        proc.stdin.write(frame_fn(t, p))
    proc.stdin.close()
    if proc.wait(timeout=300) != 0:
        raise RuntimeError(f"Encode failed: {out_mp4}")


def render_montage_segment(ff: str, src_rel: str, t_in: float, dur: float, out_mp4: Path, td: Path) -> None:
    """Real footage montage clip normalized CFR 30fps + warm copper LUT + smooth film vignette (NO zoompan!)."""
    shutil.copyfile(ROOT / "luts" / "copper_warm_rec709.cube", td / "warm.cube")
    vf = (
        "lut3d=file=warm.cube:interp=tetrahedral,"
        "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
        "vignette=PI/6,setsar=1,fps=30,setpts=PTS-STARTPTS,format=yuv420p"
    )
    subprocess.run([
        ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-ss", f"{t_in:.3f}", "-i", str((ROOT / src_rel).resolve()),
        "-an", "-vf", vf,
        "-r", str(FPS), "-c:v", "libx264", "-crf", "17", "-preset", "fast",
        "-g", "15", "-keyint_min", "15", "-sc_threshold", "0", "-bf", "0",
        "-pix_fmt", "yuv420p", "-t", f"{dur:.3f}",
        str(out_mp4),
    ], cwd=td, check=True, timeout=300)


def concat_xfade_cfr(ff: str, items: list[tuple[Path, float, str, float]], out_mp4: Path, fade_in: float = 0.35, fade_out: float = 0.0) -> float:
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
    for p, _, _, _ in items:
        cmd += ["-i", str(p)]
    parts = []
    cur_label = "0:v"
    cur_time = items[0][1]
    for idx in range(len(items) - 1):
        tr_name, tr_dur = items[idx][2], items[idx][3]
        offset = round(cur_time - tr_dur, 3)
        next_label = f"v{idx + 1}"
        parts.append(f"[{cur_label}][{idx + 1}:v]xfade=transition={tr_name}:duration={tr_dur:.3f}:offset={offset:.3f}[{next_label}]")
        cur_label = next_label
        cur_time = round(offset + items[idx + 1][1], 3)
    tail = []
    if fade_in > 0:
        tail.append(f"fade=t=in:st=0:d={fade_in:.3f}")
    if fade_out > 0:
        tail.append(f"fade=t=out:st={cur_time - fade_out:.3f}:d={fade_out:.3f}")
    tail.extend(["fps=30", "setpts=PTS-STARTPTS", "format=yuv420p"])
    fc = ";".join(parts) + f";[{cur_label}]" + ",".join(tail) + "[vout]"
    cmd += [
        "-filter_complex", fc, "-map", "[vout]",
        "-r", str(FPS), "-c:v", "libx264", "-crf", "17", "-preset", "fast",
        "-g", "15", "-keyint_min", "15", "-sc_threshold", "0", "-bf", "0",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, timeout=300)
    return cur_time


def main() -> int:
    editor.bootstrap(no_install=True)
    ff = editor.ffmpeg_executable()
    base_navy = make_dark_navy_backdrop()
    particles = generate_bokeh_particles(26, seed=2026)
    logo_rgb, logo_alpha = load_logo_hi(target_h=345)

    f_kicker = ImageFont.truetype(FONT_BOLD, 38)
    f_big = ImageFont.truetype(FONT_BOLD, 92)
    f_mid = ImageFont.truetype(FONT_BOLD, 82)
    f_tag = ImageFont.truetype(FONT_REG, 36)

    intro_out = ROOT / "editor_assets" / "cft_intro_cinematic_v6.mp4"
    outro_out = ROOT / "editor_assets" / "cft_outro_cinematic_v6.mp4"

    with tempfile.TemporaryDirectory(prefix="v6_book_") as td_str:
        td = Path(td_str)

        # === INTRO BEAT 1 (3.5s): Logo Sweep + Anamorphic Flare + 'CFT VINA COPPER PRESENTS' ===
        i_b1 = td / "i_b1.mp4"
        def intro_b1_frame(t: float, p: float) -> bytes:
            arr = apply_logo_with_sweep_and_flare(base_navy, logo_rgb, logo_alpha, center_y=520, t=t)
            canvas = Image.fromarray(arr).convert("RGBA")
            canvas = Image.alpha_composite(canvas, render_bokeh_layer(particles, t))
            draw = ImageDraw.Draw(canvas)
            vis_txt = ease_out_cubic((t - 0.35) / 0.85)
            hw = round(260 * vis_txt)
            if hw > 2:
                draw.line((CANVAS_W // 2 - hw, 770, CANVAS_W // 2 + hw, 770), fill=(245, 171, 77, 220), width=3)
            a_t = round(255 * vis_txt)
            draw_tracked_centered(draw, "CFT VINA COPPER PRESENTS", CANVAS_W / 2.0, 865, f_kicker, (245, 171, 77, a_t), tracking=12)
            return subpixel_zoom_frame(canvas.convert("RGB"), p, 1.00, 1.06)

        pipe_frames_card(ff, i_b1, 3.50, intro_b1_frame)

        # === INTRO BEAT 2 (4 montage clips x 1.35s with xfade=0.25 -> ~4.65s) ===
        i_cuts = [
            ("footage/00_Broll_Chung/AHAO2662.MP4", 99.0, 1.35),
            ("footage/KUTH9719.MP4", 47.2, 1.35),
            ("footage/JWRK0543.MP4", 350.0, 1.35),
            ("footage/SKXS6853.MP4", 18.0, 1.35),
        ]
        i_m_paths = []
        for idx, (rel, tin, dur) in enumerate(i_cuts):
            mp = td / f"im_{idx}.mp4"
            render_montage_segment(ff, rel, tin, dur, mp, td)
            i_m_paths.append((mp, dur, "fade", 0.25))

        # === INTRO BEAT 3 (5.2s): Poster Title Card + Bokeh + Flare ===
        i_b3 = td / "i_b3.mp4"
        def intro_b3_frame(t: float, p: float) -> bytes:
            # Horizontal sweeping flare across center behind headline.
            yy, xx = np.mgrid[0:CANVAS_H, 0:CANVAS_W].astype(np.float32)
            fcx = CANVAS_W * (0.35 + 0.30 * p)
            fl = np.exp(-((xx - fcx) / 680.0) ** 2) * np.exp(-((yy - 560.0) / 14.0) ** 2) * 0.45
            arr = np.clip(base_navy.astype(np.float32) + fl[..., None] * np.array([245.0, 171.0, 77.0]), 0, 255).astype(np.uint8)
            canvas = Image.fromarray(arr).convert("RGBA")
            canvas = Image.alpha_composite(canvas, render_bokeh_layer(particles, t + 4.0))
            draw = ImageDraw.Draw(canvas)
            draw_tracked_centered(draw, "HÀNH TRÌNH VĂN HÓA DOANH NGHIỆP", CANVAS_W / 2.0, 455, f_kicker, (245, 171, 77, 255), tracking=10)
            draw_tracked_centered(draw, "VĂN HÓA DOANH NGHIỆP CFT", CANVAS_W / 2.0, 610, f_big, (247, 250, 255, 255), tracking=11)
            hw = round(290 * ease_out_cubic(t / 1.1))
            if hw > 2:
                draw.line((CANVAS_W // 2 - hw, 730, CANVAS_W // 2 + hw, 730), fill=(217, 155, 82, 220), width=3)
            draw_tracked_centered(draw, "UY TÍN   •   CHẤT LƯỢNG   •   ĐỒNG TIẾN", CANVAS_W / 2.0, 820, f_tag, (226, 234, 245, 255), tracking=9)
            return subpixel_zoom_frame(canvas.convert("RGB"), p, 1.00, 1.05)

        pipe_frames_card(ff, i_b3, 5.45, intro_b3_frame)

        # Concat Intro beats: 3.50 + 4*1.35 + 5.45 - (0.35 + 0.25*3 + 0.30) = 12.95s (~13.0s).
        intro_dur = concat_xfade_cfr(
            ff,
            [
                (i_b1, 3.50, "fadeblack", 0.35),
                i_m_paths[0],
                i_m_paths[1],
                i_m_paths[2],
                (i_m_paths[3][0], 1.35, "fadeblack", 0.30),
                (i_b3, 5.45, "fade", 0.0),
            ],
            intro_out,
            fade_in=0.35,
            fade_out=0.45,
        )

        # === OUTRO BEAT 1 (6 DIVERSE NON-INTRO MONTAGE SCENES x 1.75s, xfade=0.30 -> 9.00s) ===
        o_cuts = [
            ("footage/NBHW8659.MP4", 4.0, 1.75),
            ("footage/DJI_20261216_120415_503_video.mp4", 50.0, 1.75),
            ("footage/VBHK4793.MP4", 20.0, 1.75),
            ("footage/CSNR9059.MP4", 20.0, 1.75),
            ("footage/DHXL0069.MP4", 102.0, 1.75),
            ("footage/JWMA7502[1].MP4", 735.0, 1.75),
        ]
        o_m_paths = []
        for idx, (rel, tin, dur) in enumerate(o_cuts):
            mp = td / f"om_{idx}.mp4"
            render_montage_segment(ff, rel, tin, dur, mp, td)
            o_m_paths.append((mp, dur, "fade", 0.30))

        # === OUTRO BEAT 2 (3.8s): Dark Bokeh + Copper Message ===
        o_b2 = td / "o_b2.mp4"
        def outro_b2_frame(t: float, p: float) -> bytes:
            yy, xx = np.mgrid[0:CANVAS_H, 0:CANVAS_W].astype(np.float32)
            fcx = CANVAS_W * (0.65 - 0.30 * p)
            fl = np.exp(-((xx - fcx) / 700.0) ** 2) * np.exp(-((yy - 630.0) / 14.0) ** 2) * 0.42
            arr = np.clip(base_navy.astype(np.float32) + fl[..., None] * np.array([245.0, 171.0, 77.0]), 0, 255).astype(np.uint8)
            canvas = Image.fromarray(arr).convert("RGBA")
            canvas = Image.alpha_composite(canvas, render_bokeh_layer(particles, t + 9.0))
            draw = ImageDraw.Draw(canvas)
            draw_tracked_centered(draw, "CHUẨN MỰC CHẤT LƯỢNG", CANVAS_W / 2.0, 520, f_kicker, (245, 171, 77, 255), tracking=12)
            draw_tracked_centered(draw, "ĐỒNG LÒNG KIẾN TẠO GIÁ TRỊ BỀN VỮNG", CANVAS_W / 2.0, 675, f_mid, (247, 250, 255, 255), tracking=8)
            return subpixel_zoom_frame(canvas.convert("RGB"), p, 1.00, 1.05)

        pipe_frames_card(ff, o_b2, 3.80, outro_b2_frame)

        # === OUTRO BEAT 3 (4.3s, fade-to-black last 1.2s): Logo Sweep + Flare + Brand Signature ===
        o_b3 = td / "o_b3.mp4"
        def outro_b3_frame(t: float, p: float) -> bytes:
            arr = apply_logo_with_sweep_and_flare(base_navy, logo_rgb, logo_alpha, center_y=405, t=t)
            canvas = Image.fromarray(arr).convert("RGBA")
            canvas = Image.alpha_composite(canvas, render_bokeh_layer(particles, t + 14.0))
            draw = ImageDraw.Draw(canvas)
            draw.line((CANVAS_W // 2 - 260, 645, CANVAS_W // 2 + 260, 645), fill=(245, 171, 77, 220), width=3)
            draw_tracked_centered(draw, "CFT VINA COPPER", CANVAS_W / 2.0, 770, f_big, (245, 171, 77, 255), tracking=12)
            draw_tracked_centered(draw, "UY TÍN   •   CHẤT LƯỢNG   •   ĐỒNG TIẾN", CANVAS_W / 2.0, 895, f_tag, (247, 250, 255, 255), tracking=10)
            return subpixel_zoom_frame(canvas.convert("RGB"), p, 1.00, 1.04)

        pipe_frames_card(ff, o_b3, 4.30, outro_b3_frame)

        # Concat Outro: 6*1.75 + 3.80 + 4.30 - (0.30*5 + 0.30 + 0.30) = 16.50s!
        outro_dur = concat_xfade_cfr(
            ff,
            o_m_paths[:5] + [(o_m_paths[5][0], 1.75, "fadeblack", 0.30), (o_b2, 3.80, "fade", 0.30), (o_b3, 4.30, "fade", 0.0)],
            outro_out,
            fade_in=0.30,
            fade_out=1.20,
        )

        # Extract verification preview grid (Intro 1.8s, 4.2s, 9.8s; BGĐ; Outro 0.8s, 7.8s, 10.5s, 14.0s).
        bgd_v6 = ROOT / "editor_assets" / "ban_giam_doc_single_take_v6.mp4"
        samples = [
            (intro_out, 1.8, "Intro B1 Logo Sweep @1.8s"),
            (intro_out, 4.2, "Intro B2 Montage @4.2s"),
            (intro_out, 9.8, "Intro B3 Title @9.8s"),
            (bgd_v6, 10.0, "BGĐ Single Take V6 @10s"),
            (outro_out, 1.0, "Outro B1 Sc1 Warehouse @1s"),
            (outro_out, 6.2, "Outro B1 Sc5 Office @6.2s"),
            (outro_out, 10.5, "Outro B2 Message @10.5s"),
            (outro_out, 13.8, "Outro B3 Brand Sweep @13.8s"),
        ]
        p_canvas = Image.new("RGB", (1920, 540), (15, 15, 15))
        dp = ImageDraw.Draw(p_canvas)
        for idx, (vp, ts, lbl) in enumerate(samples):
            fp = td / f"pv_{idx}.jpg"
            subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-ss", str(ts), "-i", str(vp), "-frames:v", "1", "-vf", "scale=480:-2", str(fp)], check=True)
            r, c = divmod(idx, 4)
            p_canvas.paste(Image.open(fp).convert("RGB").resize((480, 270)), (c * 480, r * 270))
            dp.rectangle([c * 480, r * 270, c * 480 + 310, r * 270 + 24], fill=(0, 0, 0))
            dp.text((c * 480 + 8, r * 270 + 5), lbl, fill=(255, 230, 120))
        prev_out = ROOT / "editor_assets" / "broll_previews" / "v6_bookends_and_bgd_preview.jpg"
        p_canvas.save(prev_out, quality=90)

    print(f"INTRO_V6: {intro_out} ({intro_dur:.2f}s)")
    print(f"OUTRO_V6: {outro_out} ({outro_dur:.2f}s)")
    print(f"PREVIEW: {prev_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
