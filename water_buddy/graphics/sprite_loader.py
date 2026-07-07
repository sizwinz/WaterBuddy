"""
Service to load custom AI-generated character animation sequences or sprite sheets.
Falls back seamlessly to procedural vector animations from character.py if custom sprites are not present.
"""

import os
import glob
from PIL import Image, ImageSequence
from water_buddy.graphics import character

try:
    RESAMPLE_METHOD = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE_METHOD = Image.LANCZOS


def resize_to_square(img, target_size):
    """Resizes an image to target_size x target_size while preserving aspect ratio by padding with transparency."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    if w == h:
        canvas = rgba.resize((target_size, target_size), RESAMPLE_METHOD)
    else:
        # Fit into target_size x target_size preserving aspect ratio
        scale = min(target_size / w, target_size / h)
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))
        resized = rgba.resize((new_w, new_h), RESAMPLE_METHOD)
        
        # Create square transparent canvas and paste centered
        canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
        paste_x = (target_size - new_w) // 2
        paste_y = (target_size - new_h) // 2
        canvas.paste(resized, (paste_x, paste_y), resized)
    
    # Force binary alpha thresholding: eliminate semi-transparent edge pixels.
    # Why? In Tkinter with '-transparentcolor #ff00ff', semi-transparent pixels (0 < alpha < 255)
    # get blended against the magenta #ff00ff canvas background, producing pink fringe artifacts!
    # By setting alpha to either 0 or 255, we ensure crisp edges with 0% magenta blending.
    r, g, b, a = canvas.split()
    a = a.point(lambda x: 255 if x > 128 else 0)
    return Image.merge("RGBA", (r, g, b, a))



def load_animation_frames(cfg, size=140):
    """
    Returns a dict of named frame lists: in, out, idle, happy, sleepy, reminder.
    Each list contains PIL RGBA Image objects sized (size, size).
    """
    color = cfg.get("character_color", "#5DC2E8")
    default_frames = character.generate_animation_frames(color=color, size=size)
    
    # Initialize dictionary with default procedural frames
    frames = {
        "idle": default_frames.get("idle", []),
        "happy": default_frames.get("happy", []),
        "sleepy": default_frames.get("sleepy", []),
        "reminder": default_frames.get("reminder", []),
        # For 'in' and 'out', fallback to reminder or idle if procedural
        "in": default_frames.get("reminder", []),
        "out": default_frames.get("idle", [])
    }

    if cfg.get("character_source") != "custom":
        return frames

    custom_path = cfg.get("custom_sprites_path", "assets/custom")
    if not os.path.isabs(custom_path):
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        custom_path = os.path.join(project_root, custom_path)

    if not os.path.exists(custom_path):
        return frames

    valid_extensions = (".png", ".gif", ".jpg", ".jpeg", ".webp", ".bmp")
    states = ["in", "out", "idle", "happy", "sleepy", "reminder"]

    for state in states:
        state_dir = os.path.join(custom_path, state)
        if not os.path.isdir(state_dir):
            continue

        state_frames = []
        files = sorted(os.listdir(state_dir))
        for filename in files:
            ext = os.path.splitext(filename)[1].lower()
            if ext not in valid_extensions:
                continue
            filepath = os.path.join(state_dir, filename)
            try:
                with Image.open(filepath) as img:
                    if ext == ".gif" and getattr(img, "is_animated", False):
                        for frame in ImageSequence.Iterator(img):
                            rgba_frame = resize_to_square(frame, size)
                            state_frames.append(rgba_frame)
                    else:
                        rgba_frame = resize_to_square(img, size)
                        state_frames.append(rgba_frame)
            except Exception as e:
                print(f"Warning: Failed to load custom sprite {filepath}: {e}")

        if state_frames:
            frames[state] = state_frames

    # If user provided 'in' but not 'out', reverse 'in' for 'out' as fallback
    if frames["in"] and not os.path.isdir(os.path.join(custom_path, "out")):
        frames["out"] = list(reversed(frames["in"]))

    return frames
