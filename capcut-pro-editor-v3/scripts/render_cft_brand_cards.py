#!/usr/bin/env python3
"""Render clean 1920x1080 Pillow brand cards for Intro and Outro 2 (0% face overlap)."""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 1920, 1080


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def vertical_gradient(top_hex: str, bot_hex: str) -> Image.Image:
    c0 = np.array(hex_rgb(top_hex), dtype=np.float32)
    c1 = np.array(hex_rgb(bot_hex), dtype=np.float32)
    t = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None, None]
    arr = (c0 * (1.0 - t) + c1 * t).clip(0, 255).astype(np.uint8)
    arr = np.broadcast_to(arr, (HEIGHT, WIDTH, 3)).copy()
    return Image.fromarray(arr, mode="RGB")


def paste_logo(canvas: Image.Image, target_h: int, center_y: int) -> None:
    logo = Image.open(ROOT / "footage" / "LOGO FULL COLOR.png").convert("RGBA")
    bbox = logo.getbbox()
    if bbox:
        logo = logo.crop(bbox)
    ratio = target_h / logo.height
    target_w = round(logo.width * ratio)
    logo = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)
    x0 = (WIDTH - target_w) // 2
    y0 = center_y - target_h // 2
    canvas.paste(logo, (x0, y0), logo)


def build_intro_clean() -> Path:
    bg = vertical_gradient("#F7FAFF", "#DCE6F5").convert("RGBA")
    # Clean radial ivory-white mist seamlessly integrated into background (zero gray halo edge).
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    cx, cy = WIDTH / 2.0, 320.0
    dist = np.sqrt(((xx - cx) / 720.0) ** 2 + ((yy - cy) / 420.0) ** 2)
    mist_alpha = np.clip(1.0 - dist, 0.0, 1.0) ** 2.0 * 145.0
    mist_arr = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    mist_arr[..., 0] = 255
    mist_arr[..., 1] = 255
    mist_arr[..., 2] = 255
    mist_arr[..., 3] = mist_alpha.astype(np.uint8)
    bg = Image.alpha_composite(bg, Image.fromarray(mist_arr))

    draw = ImageDraw.Draw(bg)
    copper = (*hex_rgb("#D99B52"), 225)
    navy_faint = (*hex_rgb("#25408F"), 50)
    # Outer subtle navy rule + crisp thin copper-gold border frame.
    draw.rectangle((30, 30, WIDTH - 31, HEIGHT - 31), outline=navy_faint, width=2)
    draw.rectangle((42, 42, WIDTH - 43, HEIGHT - 43), outline=copper, width=3)
    # Clean horizontal copper divider between upper logo & lower CapCut text area.
    draw.line((WIDTH // 2 - 220, 540, WIDTH // 2 + 220, 540), fill=(*hex_rgb("#D99B52"), 215), width=3)

    paste_logo(bg, target_h=330, center_y=305)
    out = ROOT / "editor_assets" / "cft_intro_clean.png"
    bg.convert("RGB").save(out, quality=95)
    return out


def build_outro_cinematic() -> Path:
    bg = vertical_gradient("#0B192C", "#132B4C").convert("RGBA")
    # Subtle warm copper glow (#F5AB4D) near center + smooth light radial mist behind logo.
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    cx, cy = WIDTH / 2.0, HEIGHT / 2.0
    dist_center = np.sqrt(((xx - cx) / 780.0) ** 2 + ((yy - cy) / 480.0) ** 2)
    copper_alpha = np.clip(1.0 - dist_center, 0.0, 1.0) ** 2.2 * 64.0
    dist_logo = np.sqrt(((xx - cx) / 430.0) ** 2 + ((yy - 320.0) / 270.0) ** 2)
    logo_halo = np.clip(1.0 - dist_logo, 0.0, 1.0) ** 2.0 * 175.0

    overlay_arr = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    overlay_arr[..., 0] = 245
    overlay_arr[..., 1] = 171
    overlay_arr[..., 2] = 77
    overlay_arr[..., 3] = copper_alpha.astype(np.uint8)
    bg = Image.alpha_composite(bg, Image.fromarray(overlay_arr))

    halo_arr = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    halo_arr[..., 0] = 236
    halo_arr[..., 1] = 243
    halo_arr[..., 2] = 252
    halo_arr[..., 3] = logo_halo.astype(np.uint8)
    bg = Image.alpha_composite(bg, Image.fromarray(halo_arr))

    draw = ImageDraw.Draw(bg)
    band_h = 74
    band_col = (*hex_rgb("#060E1A"), 255)
    hairline = (*hex_rgb("#D99B52"), 195)
    draw.rectangle((0, 0, WIDTH, band_h), fill=band_col)
    draw.rectangle((0, HEIGHT - band_h, WIDTH, HEIGHT), fill=band_col)
    draw.line((0, band_h, WIDTH, band_h), fill=hairline, width=2)
    draw.line((0, HEIGHT - band_h - 1, WIDTH, HEIGHT - band_h - 1), fill=hairline, width=2)
    draw.line((WIDTH // 2 - 220, 535, WIDTH // 2 + 220, 535), fill=(*hex_rgb("#F5AB4D"), 215), width=3)

    paste_logo(bg, target_h=305, center_y=320)
    out = ROOT / "editor_assets" / "cft_outro_cinematic.png"
    bg.convert("RGB").save(out, quality=95)
    return out


def main() -> int:
    p1 = build_intro_clean()
    p2 = build_outro_cinematic()
    print("CREATED:", p1, p2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
