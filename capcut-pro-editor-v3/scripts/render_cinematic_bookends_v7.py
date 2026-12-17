#!/usr/bin/env python3
"""Render ultra-smooth sub-pixel Intro & Extended 6-scene Outro V7 MP4s (NO zoompan!).

V7 Upgrades:
- Anamorphic Horizontal Light Flare strictly BELOW Logo CFT (flare_y = logo_bottom_y + 28), zero overlap on Logo pixels.
- Soft diffuse radial mist behind Logo + gentle diagonal Light Sweep clipped strictly to Logo alpha.
- Sub-pixel float-box BICUBIC camera moves alternating per montage scene (push-in, pan-right, pull-out, pan-left).
- Screen-blended Cinematic Optical Glow & Golden Light Leak (#F5AB4D / #FFE6B3) on every montage cross-dissolve.
- Drifting warm bokeh/dust motes + soft warm edge glow + sleek 68px cinema frame bars ONLY inside montage sequences.
- Strict CFR 30fps H.264 (-g 15 -keyint_min 15 -sc_threshold 0 -bf 0 -pix_fmt yuv420p -movflags +faststart).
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
CANVAS_W, CANVAS_H = 2304, 1296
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
    """Deep cinematic navy #07111F -> #112645 with radial warm center glow & vignette."""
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


def generate_bokeh_particles(count: int = 26, seed: int = 2026, w: int = CANVAS_W, h: int = CANVAS_H) -> list[dict]:
    rng = np.random.default_rng(seed)
    particles = []
    for _ in range(count):
        particles.append({
            "x": float(rng.uniform(0.06, 0.94) * w),
            "y": float(rng.uniform(0.08, 0.92) * h),
            "vx": float(rng.uniform(-18.0, 22.0)),
            "vy": float(rng.uniform(-24.0, -8.0)),
            "r": float(rng.uniform(7.0, 24.0)),
            "alpha": float(rng.uniform(0.10, 0.30)),
            "warm": bool(rng.random() > 0.30),
        })
    return particles


def render_bokeh_layer(particles: list[dict], t: float, w: int = CANVAS_W, h: int = CANVAS_H, blur_r: float = 10.0) -> Image.Image:
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for p in particles:
        px = (p["x"] + p["vx"] * t) % w
        py = (p["y"] + p["vy"] * t) % h
        r = p["r"]
        a = round(255 * p["alpha"] * (0.75 + 0.25 * math.sin(t * 1.6 + p["x"] * 0.01)))
        col = (245, 171, 77, a) if p["warm"] else (120, 195, 255, a)
        draw.ellipse((px - r, py - r, px + r, py + r), fill=col)
    return layer.filter(ImageFilter.GaussianBlur(blur_r))


def load_logo_hi(target_h: int = 345) -> tuple[np.ndarray, np.ndarray]:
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
) -> tuple[np.ndarray, tuple[int, int, int]]:
    """Composite Logo with soft diffuse radial glow, alpha-clipped sweep, and flare strictly BELOW logo_bottom_y."""
    lh, lw = logo_rgb.shape[:2]
    x0, y0 = (CANVAS_W - lw) // 2, center_y - lh // 2
    x1, y1 = x0 + lw, y0 + lh
    logo_top_y = y0
    logo_bottom_y = y1
    flare_y = logo_bottom_y + 28

    vis = ease_out_cubic(t / appear_dur)
    out = frame_rgb.astype(np.float32)

    yy_l, xx_l = np.mgrid[0:CANVAS_H, 0:CANVAS_W].astype(np.float32)
    # 1. Soft radial mist behind logo so deep-blue C reads cleanly against dark navy without hard boxes.
    mist_d = np.sqrt(((xx_l - CANVAS_W / 2.0) / 430.0) ** 2 + ((yy_l - center_y) / 260.0) ** 2)
    mist_a = (np.clip(1.0 - mist_d, 0.0, 1.0) ** 2.2) * (0.52 * vis)
    mist_col = np.array([224.0, 236.0, 252.0], dtype=np.float32)
    out = out * (1.0 - mist_a[..., None]) + mist_col * mist_a[..., None]

    # 2. Anamorphic Horizontal Light Flare strictly BELOW logo_bottom_y (+4px guard band).
    below_mask = (yy_l > float(logo_bottom_y + 4)).astype(np.float32)
    flare_cx = CANVAS_W / 2.0 + 160.0 * math.sin(t * 0.65)
    flare_rx = 720.0 + 120.0 * math.sin(t * 0.9)
    flare_x = np.exp(-((xx_l - flare_cx) / flare_rx) ** 2)
    flare_y_env = np.exp(-((yy_l - float(flare_y)) / 10.0) ** 2) * below_mask
    flare_core_env = np.exp(-((yy_l - float(flare_y)) / 2.8) ** 2) * below_mask
    flare_intensity = (flare_x * flare_y_env) * (0.58 * vis)
    flare_core = (flare_x * flare_core_env) * (0.52 * vis)
    out += flare_intensity[..., None] * np.array([245.0, 171.0, 77.0], dtype=np.float32)
    out += flare_core[..., None] * np.array([255.0, 245.0, 224.0], dtype=np.float32)

    # 3. Gentle diagonal copper Light Sweep clipped STRICTLY to Logo alpha pixels.
    if vis > 0.01:
        yy_p, xx_p = np.mgrid[0:lh, 0:lw].astype(np.float32)
        nx_p = xx_p / max(1, lw - 1)
        ny_p = yy_p / max(1, lh - 1)
        sweep_pos = ((t - 0.35) * 0.85) % 2.4 - 0.3
        band = np.exp(-(((nx_p + 0.55 * ny_p) - sweep_pos) ** 2) / 0.025)
        sweep_rgb = np.clip(
            logo_rgb + band[..., None] * np.array([255.0, 240.0, 195.0], dtype=np.float32) * 0.55,
            0,
            255,
        )
        a_patch = logo_alpha * vis
        out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1.0 - a_patch) + sweep_rgb * a_patch

    return np.clip(out, 0, 255).astype(np.uint8), (logo_top_y, logo_bottom_y, flare_y)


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


def decode_graded_hi_frames(ff: str, src_rel: str, t_in: float, n_frames: int, td: Path) -> list[Image.Image]:
    """Decode exact n_frames of warm-LUT-graded 2304x1296 RGB frames for sub-pixel float BICUBIC moves."""
    shutil.copyfile(ROOT / "luts" / "copper_warm_rec709.cube", td / "warm.cube")
    vf = (
        "lut3d=file=warm.cube:interp=tetrahedral,"
        f"scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=increase,crop={CANVAS_W}:{CANVAS_H},"
        "setsar=1,fps=30,setpts=PTS-STARTPTS"
    )
    cmd = [
        ff, "-hide_banner", "-loglevel", "error", "-nostdin",
        "-ss", f"{t_in:.3f}", "-i", str((ROOT / src_rel).resolve()),
        "-an", "-vf", vf, "-frames:v", str(n_frames),
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    proc = subprocess.Popen(cmd, cwd=td, stdout=subprocess.PIPE)
    assert proc.stdout is not None
    frame_bytes = CANVAS_W * CANVAS_H * 3
    frames: list[Image.Image] = []
    for _ in range(n_frames):
        raw = proc.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        frames.append(Image.frombytes("RGB", (CANVAS_W, CANVAS_H), raw))
    proc.stdout.close()
    if proc.wait(timeout=300) != 0 or not frames:
        raise RuntimeError(f"Decode failed for {src_rel} @ {t_in}")
    while len(frames) < n_frames:
        frames.append(frames[-1])
    return frames


def subpixel_move_montage(im: Image.Image, p: float, move_idx: int) -> np.ndarray:
    """Alternating smooth sub-pixel float-box BICUBIC camera motion (NO zoompan)."""
    mode = move_idx % 4
    if mode == 0:  # push-in
        z = 1.00 + 0.06 * p
        bw, bh = CANVAS_W / z, CANVAS_H / z
        x0, y0 = (CANVAS_W - bw) / 2.0, (CANVAS_H - bh) / 2.0
    elif mode == 1:  # pan-right
        z = 1.06
        bw, bh = CANVAS_W / z, CANVAS_H / z
        x0, y0 = (CANVAS_W - bw) * p, (CANVAS_H - bh) / 2.0
    elif mode == 2:  # pull-out
        z = 1.06 - 0.06 * p
        bw, bh = CANVAS_W / z, CANVAS_H / z
        x0, y0 = (CANVAS_W - bw) / 2.0, (CANVAS_H - bh) / 2.0
    else:  # pan-left
        z = 1.06
        bw, bh = CANVAS_W / z, CANVAS_H / z
        x0, y0 = (CANVAS_W - bw) * (1.0 - p), (CANVAS_H - bh) / 2.0
    cropped = im.resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC, box=(x0, y0, x0 + bw, y0 + bh))
    return np.asarray(cropped, dtype=np.float32) / 255.0


def build_montage_static_masks() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Precompute warm edge glow, vignette, and sweeping golden light-leak gradient on 1920x1080."""
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    nx = xx / (WIDTH - 1)
    ny = yy / (HEIGHT - 1)
    # Soft vignette
    vig = 1.0 - 0.24 * np.clip(((nx - 0.5) / 0.62) ** 2 + ((ny - 0.5) / 0.62) ** 2, 0.0, 1.0)
    # Warm cinematic edge glow (upper-left & lower-right copper aura)
    edge_d1 = np.exp(-(((nx - 0.08) / 0.36) ** 2 + ((ny - 0.14) / 0.42) ** 2))
    edge_d2 = np.exp(-(((nx - 0.92) / 0.34) ** 2 + ((ny - 0.86) / 0.40) ** 2))
    warm_edge = ((edge_d1 * 0.16 + edge_d2 * 0.12)[..., None]) * (np.array(hex_rgb("#F5AB4D"), dtype=np.float32) / 255.0)
    return vig[..., None], warm_edge, nx


def build_light_leak_frame(nx: np.ndarray, ny: np.ndarray, u: float, leak_idx: int) -> np.ndarray:
    """Golden Light Leak (#F5AB4D / #FFE6B3) sweeping cleanly across transition midpoint u in [0, 1]."""
    peak = math.sin(math.pi * max(0.0, min(1.0, u))) ** 1.25
    cx = (0.15 + 0.70 * u) if (leak_idx % 2 == 0) else (0.85 - 0.70 * u)
    cy = 0.28 + 0.44 * u
    diag = np.exp(-(((nx - cx) + 0.38 * (ny - cy)) ** 2) / 0.075)
    core = np.exp(-(((nx - cx) ** 2 + (ny - cy) ** 2) / 0.12))
    gold = np.array(hex_rgb("#F5AB4D"), dtype=np.float32) / 255.0
    cream = np.array(hex_rgb("#FFE6B3"), dtype=np.float32) / 255.0
    leak = (diag[..., None] * 0.52 * gold + core[..., None] * 0.48 * cream) * peak
    return np.clip(leak, 0.0, 0.85)


def render_cinematic_montage_sequence(
    ff: str,
    cuts: list[tuple[str, float, float]],
    out_mp4: Path,
    td: Path,
    overlap_s: float = 0.35,
    bar_px: int = 68,
    seed: int = 707,
) -> float:
    """Render seamless multi-cut montage with sub-pixel float moves, Screen golden light leaks, dust motes & cinema bars."""
    ov_frames = max(4, round(overlap_s * FPS))
    clip_n_frames = [max(ov_frames + 2, round(d * FPS)) for _, _, d in cuts]
    vig, warm_edge, nx = build_montage_static_masks()
    ny = (np.arange(HEIGHT, dtype=np.float32) / (HEIGHT - 1))[:, None]
    dust_particles = generate_bokeh_particles(count=22, seed=seed, w=WIDTH, h=HEIGHT)

    # Render each clip into moved float32 frames & stream directly via cross-dissolve + Screen Light Leak.
    moved_clips: list[list[np.ndarray]] = []
    for idx, ((rel, tin, _), nf) in enumerate(zip(cuts, clip_n_frames)):
        hi = decode_graded_hi_frames(ff, rel, tin, nf, td)
        moved = [subpixel_move_montage(im, f / max(1, nf - 1), idx) for f, im in enumerate(hi)]
        moved_clips.append(moved)

    total_frames = sum(clip_n_frames) - ov_frames * (len(cuts) - 1)
    timeline_frames: list[np.ndarray] = []

    for idx, frames in enumerate(moved_clips):
        is_last = (idx == len(moved_clips) - 1)
        start_f = ov_frames if idx > 0 else 0
        end_f = len(frames) if is_last else len(frames) - ov_frames
        for f in range(start_f, end_f):
            timeline_frames.append(frames[f])
        if not is_last:
            next_frames = moved_clips[idx + 1]
            for k in range(ov_frames):
                u = (k + 1) / (ov_frames + 1)
                a = frames[len(frames) - ov_frames + k]
                b = next_frames[k]
                blended = a * (1.0 - u) + b * u
                leak = build_light_leak_frame(nx, ny, u, idx)
                # Optical Screen blend: 1 - (1 - base) * (1 - leak)
                screened = 1.0 - (1.0 - blended) * (1.0 - leak)
                timeline_frames.append(screened)

    assert len(timeline_frames) == total_frames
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
    for fi, base in enumerate(timeline_frames):
        t = fi / FPS
        # Apply film vignette + warm edge optical glow
        comp = 1.0 - (1.0 - np.clip(base * vig, 0.0, 1.0)) * (1.0 - warm_edge)
        # Overlay subtle drifting dust/bokeh motes
        dust_rgba = render_bokeh_layer(dust_particles, t, w=WIDTH, h=HEIGHT, blur_r=8.0)
        dust_arr = np.asarray(dust_rgba, dtype=np.float32) / 255.0
        da = dust_arr[..., 3:4] * 0.55
        comp = comp * (1.0 - da) + dust_arr[..., :3] * da
        u8 = np.clip(comp * 255.0, 0, 255).astype(np.uint8)
        # Sleek cinema letterbox bars ONLY inside montage sequences
        if bar_px > 0:
            u8[:bar_px, :, :] = 0
            u8[-bar_px:, :, :] = 0
        proc.stdin.write(u8.tobytes())
    proc.stdin.close()
    if proc.wait(timeout=300) != 0:
        raise RuntimeError(f"Montage encode failed: {out_mp4}")
    return total_frames / FPS


def concat_xfade_cfr(ff: str, items: list[tuple[Path, float, str, float]], out_mp4: Path, fade_in: float = 0.35, fade_out: float = 0.0) -> float:
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
    for p, _, _, _ in items:
        cmd += ["-i", str(p)]
    parts = []
    cur_label = "0:v"
    cur_time = items[0][1]
    for idx in range(len(items) - 1):
        tr_name, tr_dur = items[idx][2], items[idx][3]
        offset = round(cur_time - tr_dur, 4)
        next_label = f"v{idx + 1}"
        parts.append(f"[{cur_label}][{idx + 1}:v]xfade=transition={tr_name}:duration={tr_dur:.4f}:offset={offset:.4f}[{next_label}]")
        cur_label = next_label
        cur_time = round(offset + items[idx + 1][1], 4)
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

    intro_out = ROOT / "editor_assets" / "cft_intro_cinematic_v7.mp4"
    outro_out = ROOT / "editor_assets" / "cft_outro_cinematic_v7.mp4"

    intro_coords_printed = False
    outro_coords_printed = False

    with tempfile.TemporaryDirectory(prefix="v7_book_") as td_str:
        td = Path(td_str)

        # === INTRO BEAT 1 (3.5s): Logo + soft radial glow + flare strictly BELOW logo_bottom_y ===
        i_b1 = td / "i_b1.mp4"

        def intro_b1_frame(t: float, p: float) -> bytes:
            nonlocal intro_coords_printed
            arr, (l_top, l_bot, f_y) = apply_logo_with_sweep_and_flare(base_navy, logo_rgb, logo_alpha, center_y=500, t=t)
            if not intro_coords_printed:
                print(f"INTRO_B1_COORDS: logo_top_y={l_top} logo_bottom_y={l_bot} flare_y={f_y}")
                intro_coords_printed = True
            canvas = Image.fromarray(arr).convert("RGBA")
            canvas = Image.alpha_composite(canvas, render_bokeh_layer(particles, t))
            draw = ImageDraw.Draw(canvas)
            vis_txt = ease_out_cubic((t - 0.35) / 0.85)
            a_t = round(255 * vis_txt)
            draw_tracked_centered(draw, "CFT VINA COPPER PRESENTS", CANVAS_W / 2.0, 825, f_kicker, (245, 171, 77, a_t), tracking=12)
            return subpixel_zoom_frame(canvas.convert("RGB"), p, 1.00, 1.06)

        pipe_frames_card(ff, i_b1, 3.50, intro_b1_frame)

        # === INTRO BEAT 2 (4 montage clips x 1.45s, 0.35s Golden Light Leak cross-dissolve) ===
        i_cuts = [
            ("footage/00_Broll_Chung/AHAO2662.MP4", 99.0, 1.45),
            ("footage/KUTH9719.MP4", 47.2, 1.45),
            ("footage/JWRK0543.MP4", 350.0, 1.45),
            ("footage/SKXS6853.MP4", 18.0, 1.45),
        ]
        i_m = td / "i_montage.mp4"
        i_m_dur = render_cinematic_montage_sequence(ff, i_cuts, i_m, td, overlap_s=0.35, bar_px=68, seed=701)

        # === INTRO BEAT 3 (5.4s): Poster Title Card + Bokeh + Flare ===
        i_b3 = td / "i_b3.mp4"

        def intro_b3_frame(t: float, p: float) -> bytes:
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

        pipe_frames_card(ff, i_b3, 5.40, intro_b3_frame)

        intro_dur = concat_xfade_cfr(
            ff,
            [
                (i_b1, 3.50, "fadeblack", 0.35),
                (i_m, i_m_dur, "fadeblack", 0.30),
                (i_b3, 5.40, "fade", 0.0),
            ],
            intro_out,
            fade_in=0.35,
            fade_out=0.45,
        )

        # === OUTRO BEAT 1 (6 diverse montage scenes x 1.80s, 0.35s Golden Light Leak cross-dissolve) ===
        o_cuts = [
            ("footage/NBHW8659.MP4", 4.0, 1.80),
            ("footage/DJI_20261216_120415_503_video.mp4", 50.0, 1.80),
            ("footage/VBHK4793.MP4", 20.0, 1.80),
            ("footage/CSNR9059.MP4", 20.0, 1.80),
            ("footage/DHXL0069.MP4", 102.0, 1.80),
            ("footage/JWMA7502[1].MP4", 735.0, 1.80),
        ]
        o_m = td / "o_montage.mp4"
        o_m_dur = render_cinematic_montage_sequence(ff, o_cuts, o_m, td, overlap_s=0.35, bar_px=68, seed=709)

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

        # === OUTRO BEAT 3 (4.3s): Logo + Flare strictly BELOW logo_bottom_y + Brand Signature ===
        o_b3 = td / "o_b3.mp4"

        def outro_b3_frame(t: float, p: float) -> bytes:
            nonlocal outro_coords_printed
            arr, (l_top, l_bot, f_y) = apply_logo_with_sweep_and_flare(base_navy, logo_rgb, logo_alpha, center_y=395, t=t)
            if not outro_coords_printed:
                print(f"OUTRO_B3_COORDS: logo_top_y={l_top} logo_bottom_y={l_bot} flare_y={f_y}")
                outro_coords_printed = True
            canvas = Image.fromarray(arr).convert("RGBA")
            canvas = Image.alpha_composite(canvas, render_bokeh_layer(particles, t + 14.0))
            draw = ImageDraw.Draw(canvas)
            draw_tracked_centered(draw, "CFT VINA COPPER", CANVAS_W / 2.0, 740, f_big, (245, 171, 77, 255), tracking=12)
            draw_tracked_centered(draw, "UY TÍN   •   CHẤT LƯỢNG   •   ĐỒNG TIẾN", CANVAS_W / 2.0, 865, f_tag, (247, 250, 255, 255), tracking=10)
            return subpixel_zoom_frame(canvas.convert("RGB"), p, 1.00, 1.04)

        pipe_frames_card(ff, o_b3, 4.30, outro_b3_frame)

        outro_dur = concat_xfade_cfr(
            ff,
            [
                (o_m, o_m_dur, "fadeblack", 0.30),
                (o_b2, 3.80, "fade", 0.30),
                (o_b3, 4.30, "fade", 0.0),
            ],
            outro_out,
            fade_in=0.30,
            fade_out=1.20,
        )

    print(f"INTRO_V7: {intro_out} ({intro_dur:.3f}s) | montage={i_m_dur:.3f}s")
    print(f"OUTRO_V7: {outro_out} ({outro_dur:.3f}s) | montage={o_m_dur:.3f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
