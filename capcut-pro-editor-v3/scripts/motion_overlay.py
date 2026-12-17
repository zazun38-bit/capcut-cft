"""Real, optional Remotion / HyperFrames alpha overlay adapters.

No implicit npm install, no npx latest, no user images uploaded to a server.
The imported asset must be an image; native MOVs can be placed directly in EDL.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def render_overlay(source: Path, cache: Path, duration: float, engine: str, fps=30) -> Path:
    from PIL import Image, ImageDraw
    source, cache = source.resolve(), cache.resolve()
    if engine not in ("remotion", "hyperframes"):
        raise ValueError("Unknown renderer")
    if not math.isfinite(duration) or duration < 3/fps or fps != 30:
        raise ValueError("Overlay cần >= 3 frames, 30fps")
    directory = ROOT / "engines" / engine
    if not (directory / "node_modules").exists():
        raise RuntimeError(f"Chưa cài engine: chạy npm ci trong {directory}")
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Chưa cài Node.js (HyperFrames cần >=22.19).")
    dependencies = [Path(__file__), directory / "package-lock.json"]
    if engine == "remotion":
        dependencies += [directory / "render.mjs", directory / "src/index.tsx"]
    signature = hashlib.sha256(source.read_bytes() + f"{duration}|{fps}|{engine}".encode())
    for path in dependencies:
        signature.update(path.read_bytes())
    cache.mkdir(parents=True, exist_ok=True)
    output = cache / f"{engine}_{signature.hexdigest()[:20]}.mov"
    if output.is_file() and output.stat().st_size > 128:
        return output
    with tempfile.TemporaryDirectory(prefix="overlay_", dir=cache) as temp:
        temp = Path(temp)
        with Image.open(source) as opened:
            image = opened.convert("RGBA")
        image.thumbnail((1000, 1000))
        width, height = ((image.width + 80 + 1)//2*2, (image.height + 80 + 1)//2*2)
        framed = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(framed).rounded_rectangle((10, 10, width-10, height-10), radius=24,
                                                 fill=(37, 64, 143, 245), outline=(217, 155, 82, 255), width=5)
        framed.alpha_composite(image, (40, 40))
        framed.save(temp / "card.png")
        result = temp / "overlay.mov"
        if engine == "remotion":
            uri = "data:image/png;base64," + base64.b64encode((temp / "card.png").read_bytes()).decode("ascii")
            props = dict(image=uri, width=width, height=height, frames=round(duration*fps), fps=fps)
            (temp / "props.json").write_text(json.dumps(props), encoding="utf-8")
            command = [node, str(directory / "render.mjs"), str(temp / "props.json"), str(result)]
        else:
            shutil.copyfile(directory / "node_modules/gsap/dist/gsap.min.js", temp / "gsap.min.js")
            duration = round(duration * fps) / fps
            ramp = min(0.45, duration/3)
            html = f'''<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8">
<style>*{{box-sizing:border-box}}html,body{{margin:0;background:transparent;width:{width}px;height:{height}px;overflow:hidden}}
#main{{position:relative;width:{width}px;height:{height}px;background:transparent}}
#card{{position:absolute;left:5%;top:5%;width:90%;height:90%;object-fit:contain}}</style>
<script src="gsap.min.js"></script></head><body>
<div id="main" data-composition-id="main" data-width="{width}" data-height="{height}" data-duration="{duration}" data-fps="{fps}">
<img id="card" src="card.png" alt="CFT overlay"></div><script>
const tl=gsap.timeline({{paused:true}});
tl.fromTo('#card',{{opacity:0,y:24}},{{opacity:1,y:0,duration:{ramp},ease:'power3.out'}},0);
tl.to('#card',{{opacity:0,duration:{ramp},ease:'power2.in'}},{duration-ramp});
window.__timelines={{main:tl}};
</script></body></html>'''
            (temp / "index.html").write_text(html, encoding="utf-8")
            command = [node, str(directory / "node_modules/hyperframes/bin/hyperframes.mjs"), "render", str(temp),
                       "--format", "mov", "--output", str(result), "--fps", str(fps), "--workers", "1", "--no-best-effort"]
        environment = os.environ.copy()
        if engine == "hyperframes":
            environment.setdefault("HYPERFRAMES_CACHE_DIR", str(cache / "hyperframes-cache"))
            environment.setdefault("HYPERFRAMES_CONFIG_DIR", str(cache / "hyperframes-config"))
            environment.setdefault("DO_NOT_TRACK", "1")
        subprocess.run(command, cwd=directory, env=environment, check=True, timeout=900)
        if not result.is_file() or result.stat().st_size < 128:
            raise RuntimeError(f"{engine} không tạo được overlay")
        shutil.move(str(result), output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--engine", choices=["remotion", "hyperframes"], default="remotion")
    parser.add_argument("--duration", type=float, default=4)
    parser.add_argument("--cache", type=Path, default=ROOT / "editor_assets")
    args = parser.parse_args()
    print(render_overlay(args.image, args.cache, args.duration, args.engine))
