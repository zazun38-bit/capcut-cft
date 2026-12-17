#!/usr/bin/env python3
"""Render true 30fps 1920x1080 cinematic motion Intro (6.5s) and Outro (8.0s) MP4s via NumPy/Pillow -> FFmpeg."""
from __future__ import annotations

import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import capcut_editor as editor  # noqa: E402

WIDTH, HEIGHT, FPS = 1920, 1080, 30


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def load_logo(target_h: int = 295) -> np.ndarray:
    im = Image.open(ROOT / "footage" / "LOGO FULL COLOR.png").convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    tw = round(im.width * target_h / im.height)
    im = im.resize((tw, target_h), Image.Resampling.LANCZOS)
    return np.array(im, dtype=np.float32)


def make_base_backdrop() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Precompute deep navy gradient (#0B192C -> #142D52), soft logo halo, and sweeping light map."""
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    ny = yy / float(HEIGHT - 1)
    nx = xx / float(WIDTH - 1)

    c0 = np.array([11.0, 25.0, 44.0], dtype=np.float32)   # #0B192C
    c1 = np.array([20.0, 45.0, 82.0], dtype=np.float32)   # #142D52
    grad = c0 * (1.0 - ny[..., None]) + c1 * ny[..., None]

    # Subtle radial vignette darkening corners for TVC depth.
    dist_corner = np.sqrt(((nx - 0.5) / 0.62) ** 2 + ((ny - 0.45) / 0.62) ** 2)
    vig = 1.0 - 0.28 * np.clip(dist_corner ** 2, 0.0, 1.0)
    grad *= vig[..., None]

    # Soft light mist behind upper logo (centered at x=0.5, y=0.31) so dark navy C pops cleanly without white box.
    dist_halo = np.sqrt(((nx - 0.5) / 0.26) ** 2 + ((ny - 0.305) / 0.24) ** 2)
    halo = (np.clip(1.0 - dist_halo, 0.0, 1.0) ** 2.0) * 0.68
    return grad, nx, ny, halo


def render_video(ff: str, out_path: Path, dur_sec: float, is_outro: bool) -> None:
    n_frames = round(dur_sec * FPS)
    grad, nx, ny, halo = make_base_backdrop()
    logo_rgba = load_logo(target_h=290)
    lh, lw = logo_rgba.shape[:2]
    logo_rgb = logo_rgba[..., :3]
    logo_alpha = logo_rgba[..., 3:4] / 255.0

    # Place logo at y=18% from top edge (center_y ~ 194 + lh/2 ~ 339px, cleanly above y=545px divider).
    y0 = round(HEIGHT * 0.175)
    x0 = (WIDTH - lw) // 2
    y1, x1 = y0 + lh, x0 + lw

    cmd = [
        ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    copper = np.array([245.0, 171.0, 77.0], dtype=np.float32)  # #F5AB4D
    halo_col = np.array([232.0, 240.0, 252.0], dtype=np.float32)
    band_col = np.array([6.0, 14.0, 26.0], dtype=np.float32)    # #060E1A
    hair_col = np.array([217.0, 155.0, 82.0], dtype=np.float32) # #D99B52

    div_y = 540
    div_half_max = 240

    for f_idx in range(n_frames):
        t = f_idx / FPS
        p = f_idx / max(1, n_frames - 1)

        # Gentle camera push-in scale simulation (1.00 -> 1.07 via subtle ray sweep + radial expansion).
        sweep_x = 0.25 + 0.50 * p if not is_outro else 0.72 - 0.44 * p
        sweep_y = 0.36 + 0.12 * math.sin(p * math.pi)
        ray_dist = np.sqrt(((nx - sweep_x) / (0.38 - 0.04 * p)) ** 2 + ((ny - sweep_y) / (0.34 - 0.03 * p)) ** 2)
        ray_alpha = (np.clip(1.0 - ray_dist, 0.0, 1.0) ** 2.2) * (0.28 + 0.06 * math.sin(p * math.pi))

        # Diagonal soft copper shimmer beam.
        beam = np.exp(-(((nx - (0.15 + 0.70 * p)) + 0.45 * (ny - 0.5)) ** 2) / 0.035) * 0.14

        frame = grad * (1.0 - ray_alpha[..., None]) + copper * ray_alpha[..., None]
        frame = frame * (1.0 - beam[..., None]) + copper * beam[..., None]

        # Blend upper logo soft halo & logo itself with smooth fade-in over first 0.9s.
        logo_vis = ease_out_cubic(t / 0.90)
        h_a = (halo * (0.65 + 0.35 * logo_vis))[..., None]
        frame = frame * (1.0 - h_a) + halo_col * h_a

        if logo_vis > 0.01:
            a_patch = logo_alpha * logo_vis
            frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1.0 - a_patch) + logo_rgb * a_patch

        # Expanding horizontal copper divider line (#F5AB4D) from center during 0.5s -> 1.7s.
        line_prog = ease_out_cubic((t - 0.45) / 1.25)
        hw = round(div_half_max * line_prog)
        if hw > 2:
            cx = WIDTH // 2
            frame[div_y - 1:div_y + 2, cx - hw:cx + hw] = copper

        # Subtle top/bottom cinema framing strips on Outro (and hairline on Intro).
        if is_outro:
            frame[0:68, :] = band_col
            frame[HEIGHT - 68:HEIGHT, :] = band_col
            frame[68:70, :] = hair_col
            frame[HEIGHT - 70:HEIGHT - 68, :] = hair_col
            # Fade-to-black smoothly during the final 1.0s (dur - 1.0 -> dur).
            if t > dur_sec - 1.0:
                fade_mul = max(0.0, (dur_sec - t) / 1.0)
                frame *= fade_mul
        else:
            # Fine copper border rule around Intro card.
            frame[36:39, 36:WIDTH - 36] = hair_col
            frame[HEIGHT - 39:HEIGHT - 36, 36:WIDTH - 36] = hair_col
            frame[36:HEIGHT - 36, 36:39] = hair_col
            frame[36:HEIGHT - 36, WIDTH - 39:WIDTH - 36] = hair_col

        proc.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())

    proc.stdin.close()
    rc = proc.wait(timeout=300)
    if rc != 0:
        raise RuntimeError(f"FFmpeg encode failed with code {rc} for {out_path}")


def main() -> int:
    editor.bootstrap(no_install=True)
    ff = editor.ffmpeg_executable()
    intro_out = ROOT / "editor_assets" / "cft_intro_cinematic.mp4"
    outro_out = ROOT / "editor_assets" / "cft_outro_cinematic.mp4"
    render_video(ff, intro_out, 6.5, is_outro=False)
    render_video(ff, outro_out, 8.0, is_outro=True)

    # Extract 4 preview frames into v4_motion_cards_preview.jpg.
    canvas = Image.new("RGB", (1280, 720), (15, 15, 15))
    with tempfile.TemporaryDirectory() as td:
        for i, (src, ts) in enumerate([(intro_out, 1.5), (intro_out, 4.5), (outro_out, 2.5), (outro_out, 6.0)]):
            fp = Path(td) / f"f_{i}.jpg"
            subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-ss", str(ts), "-i", str(src), "-frames:v", "1", "-vf", "scale=640:-2", str(fp)], check=True)
            r, c = divmod(i, 2)
            canvas.paste(Image.open(fp).convert("RGB").resize((640, 360)), (c * 640, r * 360))
    prev = ROOT / "editor_assets" / "broll_previews" / "v4_motion_cards_preview.jpg"
    canvas.save(prev, quality=90)

    print("CREATED:", intro_out, round(editor.media_info(intro_out)["duration"], 2))
    print("CREATED:", outro_out, round(editor.media_info(outro_out)["duration"], 2))
    print("PREVIEW:", prev)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
