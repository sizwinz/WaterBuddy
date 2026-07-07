"""
Utility script to optimize AI-generated GIF sprites using FFmpeg.
Removes solid black backgrounds (chroma keying) and scales down high-res frames to optimize RAM and loading speed.
Usage: python optimize_sprites.py
"""

import os
import glob
import subprocess
import shutil

def optimize_gifs():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    gif_files = sorted(glob.glob(os.path.join(base_dir, "*", "*.gif")))
    
    if not gif_files:
        print("No GIF files found in assets/custom/ subdirectories.")
        return

    print(f"Found {len(gif_files)} GIF(s) to optimize...\n")
    
    for filepath in gif_files:
        filename = os.path.basename(filepath)
        state_dir = os.path.dirname(filepath)
        state_name = os.path.basename(state_dir)
        temp_out = os.path.join(state_dir, f"temp_{filename}")
        
        orig_size = os.path.getsize(filepath) / (1024 * 1024)
        print(f"Processing [{state_name}] {filename} (Original size: {orig_size:.2f} MB)...")
        
        # FFmpeg filter: remove black background, scale height to 400px preserving aspect ratio, generate transparent palette
        vf_filter = (
            "colorkey=black:0.06:0.00,"
            "scale=-1:400:flags=lanczos,"
            "split[s0][s1];[s0]palettegen=reserve_transparent=1[p];[s1][p]paletteuse=alpha_threshold=128"
        )
        
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-i", filepath,
            "-vf", vf_filter,
            temp_out
        ]
        
        try:
            res = subprocess.run(cmd, check=True)
            if os.path.exists(temp_out) and os.path.getsize(temp_out) > 0:
                shutil.move(temp_out, filepath)
                new_size = os.path.getsize(filepath) / (1024 * 1024)
                print(f"  -> Optimized: {new_size:.2f} MB (Saved {(orig_size - new_size):.2f} MB)\n")
            else:
                print(f"  -> Error: Optimization failed for {filename}, keeping original.\n")
                if os.path.exists(temp_out):
                    os.remove(temp_out)
        except Exception as e:
            print(f"  -> FFmpeg execution error on {filename}: {e}\n")
            if os.path.exists(temp_out):
                os.remove(temp_out)

if __name__ == "__main__":
    optimize_gifs()
