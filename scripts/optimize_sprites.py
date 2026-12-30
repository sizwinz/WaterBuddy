"""Optimize custom AI-generated GIF sprites using FFmpeg.

Removes a solid background color (chroma keying), scales height to 400px,
and replaces each GIF safely with an optional .bak backup.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from pathlib import Path


DEFAULT_SPRITES_DIR = Path(__file__).resolve().parents[1] / "assets" / "custom"

COLOR_ALIASES = {
    "white": "0xFFFFFF",
    "black": "0x000000",
    "magenta": "0xFF00FF",
}


def resolve_key_color(key_color: str) -> str:
    normalized = key_color.strip().lower()
    if normalized in COLOR_ALIASES:
        return COLOR_ALIASES[normalized]
    if normalized.startswith("#") and len(normalized) == 7:
        return f"0x{normalized[1:].upper()}"
    return key_color.strip()


def optimize_gifs(
    sprites_dir: Path = DEFAULT_SPRITES_DIR,
    key_color: str = "white",
    similarity: float = 0.06,
    backup: bool = True,
) -> None:
    if not sprites_dir.exists():
        print(f"Sprites directory not found: {sprites_dir}")
        return

    gif_files = sorted(
        path for path in sprites_dir.glob("*/*.gif")
        if path.is_file() and not path.name.endswith(".bak")
    )
    if not gif_files:
        print(f"No GIF files found in {sprites_dir} subdirectories.")
        return

    ffmpeg_color = resolve_key_color(key_color)
    print(f"Found {len(gif_files)} GIF(s) in {sprites_dir} (key={ffmpeg_color}, similarity={similarity})...\n")

    for filepath in gif_files:
        state_name = filepath.parent.name
        temp_out = filepath.parent / f"temp_{filepath.name}"
        backup_path = filepath.with_suffix(filepath.suffix + ".bak")
        orig_mb = filepath.stat().st_size / (1024 * 1024)
        print(f"Processing [{state_name}] {filepath.name} ({orig_mb:.2f} MB)...")

        vf_filter = (
            f"colorkey={ffmpeg_color}:{similarity:.2f}:0.00,"
            "scale=-1:400:flags=lanczos,"
            "split[s0][s1];[s0]palettegen=reserve_transparent=1[p];[s1][p]paletteuse=alpha_threshold=128"
        )
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(filepath), "-vf", vf_filter, str(temp_out)]

        try:
            subprocess.run(cmd, check=True)
            if temp_out.exists() and temp_out.stat().st_size > 0:
                if backup and not backup_path.exists():
                    shutil.copy2(filepath, backup_path)
                os.replace(temp_out, filepath)
                new_mb = filepath.stat().st_size / (1024 * 1024)
                print(f"  -> Optimized: {new_mb:.2f} MB (saved {orig_mb - new_mb:.2f} MB)\n")
            else:
                print(f"  -> Error: optimization failed for {filepath.name}, keeping original.\n")
                if temp_out.exists():
                    temp_out.unlink()
        except Exception as exc:
            print(f"  -> FFmpeg error on {filepath.name}: {exc}\n")
            if temp_out.exists():
                temp_out.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description="Optimize custom GIF sprites using FFmpeg.")
    parser.add_argument(
        "--dir",
        type=Path,
        default=DEFAULT_SPRITES_DIR,
        help="Path to custom sprites root (default: assets/custom).",
    )
    parser.add_argument(
        "--key-color",
        default="white",
        help="Background color to remove (default: white; supports white, black, magenta, or #RRGGBB).",
    )
    parser.add_argument(
        "--similarity",
        type=float,
        default=0.06,
        help="FFmpeg colorkey similarity threshold (default: 0.06).",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Do not create a .bak copy before replacing each GIF.",
    )
    args = parser.parse_args()
    optimize_gifs(
        sprites_dir=args.dir,
        key_color=args.key_color,
        similarity=args.similarity,
        backup=not args.no_backup,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
