"""
Builds a self-contained portable Windows application (`PocketMasterToneStudio.exe`)
with custom studio icon, zero console window, bundled React UI, Pocket Master tables,
ffmpeg audio decoder, and pre-copied presets/NAM/IR library.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
ICON_PATH = ASSETS / "app_icon.ico"
DIST_ROOT = ROOT / "dist"
DIST_APP = DIST_ROOT / "PocketMasterToneStudio_v3"


def generate_icon() -> Path:
    ASSETS.mkdir(parents=True, exist_ok=True)
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Dark graphite rounded body
    draw.rounded_rectangle([12, 12, size - 12, size - 12], radius=54, fill=(17, 20, 27, 255), outline=(46, 55, 74, 255), width=6)
    # SteelSeries orange top accent bar
    draw.rounded_rectangle([42, 38, size - 42, 58], radius=10, fill=(255, 85, 0, 255))
    # Stylized stompbox footswitch & glow ring
    draw.ellipse([76, 86, 180, 190], fill=(28, 34, 46, 255), outline=(255, 85, 0, 255), width=10)
    draw.ellipse([104, 114, 152, 162], fill=(226, 232, 240, 255), outline=(100, 116, 139, 255), width=5)
    # Indicator LED dot
    draw.ellipse([118, 204, 138, 224], fill=(34, 197, 94, 255))

    img.save(str(ICON_PATH), format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print(f"Generated icon: {ICON_PATH}")
    return ICON_PATH


def build() -> None:
    icon = generate_icon()

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onedir",
        "--noconsole",
        "--name",
        "PocketMasterToneStudio",
        "--distpath",
        str(DIST_ROOT / "v3_stage"),
        "--icon",
        str(icon),
        "--add-data",
        f"{ROOT / 'data'};data",
        "--add-data",
        f"{ROOT / 'frontend' / 'dist'};frontend/dist",
        "--collect-all",
        "imageio_ffmpeg",
        "--collect-all",
        "soundfile",
        "--collect-all",
        "webview",
        "--hidden-import",
        "uvicorn.logging",
        "--hidden-import",
        "uvicorn.loops.auto",
        "--hidden-import",
        "uvicorn.protocols.http.auto",
        "--hidden-import",
        "uvicorn.protocols.websockets.auto",
        "--hidden-import",
        "uvicorn.lifespan.on",
        str(ROOT / "desktop.py"),
    ]
    print("Running PyInstaller...")
    subprocess.run(cmd, cwd=str(ROOT), check=True)

    staged = DIST_ROOT / "v3_stage" / "PocketMasterToneStudio"
    target_app = DIST_APP
    if target_app.exists():
        try:
            shutil.rmtree(target_app)
        except PermissionError:
            target_app = DIST_ROOT / "PocketMasterToneStudio_v3_1"
            if target_app.exists():
                shutil.rmtree(target_app)
    shutil.move(str(staged), str(target_app))
    shutil.rmtree(DIST_ROOT / "v3_stage", ignore_errors=True)

    # Copy starter presets (never copy personal settings.json or copyrighted audio!)
    presets_src = ROOT / "presets"
    presets_dst = target_app / "presets"
    if presets_src.exists():
        if presets_dst.exists():
            shutil.rmtree(presets_dst)
        shutil.copytree(presets_src, presets_dst)
        print(f"Copied presets -> {presets_dst}")

    ir_src = ROOT / "downloads" / "ir"
    ir_dst = target_app / "downloads" / "ir"
    if ir_src.exists():
        if ir_dst.exists():
            shutil.rmtree(ir_dst)
        shutil.copytree(ir_src, ir_dst)
        print(f"Copied synthetic IRs -> {ir_dst}")

    exe = target_app / "PocketMasterToneStudio.exe"
    print(f"\nBUILD COMPLETE: {exe} ({exe.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    build()
