"""Draws 'Dripsy', the water-droplet mascot, entirely with Pillow shapes.
No external art assets needed -- everything is generated at runtime, so the
character color/size can be changed live from Settings.
"""
import math
from PIL import Image, ImageDraw


def _hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))


def draw_droplet(size=140, color="#5DC2E8", eye_state="open", mouth_state="smile",
                  blush=False, bob_offset=0):
    """Render a single frame of the character. Returns an RGBA PIL Image."""
    W = H = size
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    rgb = _hex_to_rgb(color)
    body_color = rgb + (255,)
    highlight_color = tuple(min(255, c + 60) for c in rgb) + (170,)
    ink = (40, 40, 55, 255)

    cx = W / 2
    cy = H * 0.58 + bob_offset
    r = W * 0.32

    # Body: a rounded blob (many-point polygon) plus a pointed top, giving
    # a teardrop silhouette without needing bezier curves.
    body_points = []
    for deg in range(0, 361, 6):
        rad = math.radians(deg)
        px = cx + r * math.sin(rad)
        py = cy + r * math.cos(rad) * 1.05
        body_points.append((px, py))
    draw.polygon(body_points, fill=body_color)

    top_y = cy - r * 2.05
    draw.polygon(
        [(cx - r * 0.55, cy - r * 0.55), (cx, top_y), (cx + r * 0.55, cy - r * 0.55)],
        fill=body_color,
    )

    # Glossy highlight
    draw.ellipse(
        [cx - r * 0.55, cy - r * 0.6, cx - r * 0.05, cy - r * 0.1],
        fill=highlight_color,
    )

    # Eyes
    eye_y = cy + r * 0.05
    eye_dx = r * 0.32
    eye_w = r * 0.18
    if eye_state == "open":
        draw.ellipse([cx - eye_dx - eye_w / 2, eye_y - eye_w / 2,
                      cx - eye_dx + eye_w / 2, eye_y + eye_w / 2], fill=ink)
        draw.ellipse([cx + eye_dx - eye_w / 2, eye_y - eye_w / 2,
                      cx + eye_dx + eye_w / 2, eye_y + eye_w / 2], fill=ink)
    elif eye_state == "closed":
        draw.line([cx - eye_dx - eye_w / 2, eye_y, cx - eye_dx + eye_w / 2, eye_y], fill=ink, width=3)
        draw.line([cx + eye_dx - eye_w / 2, eye_y, cx + eye_dx + eye_w / 2, eye_y], fill=ink, width=3)
    elif eye_state == "happy":
        draw.arc([cx - eye_dx - eye_w / 2, eye_y - eye_w / 2,
                  cx - eye_dx + eye_w / 2, eye_y + eye_w / 2], 180, 360, fill=ink, width=3)
        draw.arc([cx + eye_dx - eye_w / 2, eye_y - eye_w / 2,
                  cx + eye_dx + eye_w / 2, eye_y + eye_w / 2], 180, 360, fill=ink, width=3)

    # Blush
    if blush:
        blush_color = (255, 150, 160, 120)
        draw.ellipse([cx - eye_dx - eye_w, eye_y + eye_w * 0.6,
                      cx - eye_dx + eye_w * 0.2, eye_y + eye_w * 1.6], fill=blush_color)
        draw.ellipse([cx + eye_dx - eye_w * 0.2, eye_y + eye_w * 0.6,
                      cx + eye_dx + eye_w, eye_y + eye_w * 1.6], fill=blush_color)

    # Mouth
    mouth_y = cy + r * 0.38
    if mouth_state == "smile":
        draw.arc([cx - r * 0.25, mouth_y - r * 0.2, cx + r * 0.25, mouth_y + r * 0.25],
                  10, 170, fill=ink, width=3)
    elif mouth_state == "open":
        draw.ellipse([cx - r * 0.12, mouth_y - r * 0.05, cx + r * 0.12, mouth_y + r * 0.2],
                      fill=(90, 35, 45, 255))
    elif mouth_state == "flat":
        draw.line([cx - r * 0.18, mouth_y, cx + r * 0.18, mouth_y], fill=ink, width=3)

    return img


def generate_animation_frames(color="#5DC2E8", size=140):
    """Returns a dict of named frame lists: idle, happy, sleepy, reminder."""
    frames = {}

    idle = []
    for i in range(8):
        bob = 4 * (1 if i < 4 else -1) * (i % 4) / 3.0
        idle.append(draw_droplet(size, color, "open", "smile", bob_offset=bob))
    idle.append(draw_droplet(size, color, "closed", "smile", bob_offset=0))  # blink
    frames["idle"] = idle

    frames["happy"] = [
        draw_droplet(size, color, "happy", "open", blush=True, bob_offset=b)
        for b in (-6, 0, 6, 0)
    ]

    frames["sleepy"] = [draw_droplet(size, color, "closed", "flat", bob_offset=0)]

    frames["reminder"] = [
        draw_droplet(size, color, "open", "open", bob_offset=b) for b in (-3, 3)
    ]

    return frames
