"""Studio-quality procedural character renderer for 'Dripsy 2.0'.

A single pure-math animation rig drives BOTH:
  - Supersampled RGBA Pillow rendering (Tkinter fallback, tray icon, GIF export, tests)
  - Native QPainter rendering in PySide6 (60 FPS crisp vector desktop overlay & Control Center)

Every pose is computed continuously from (state, phase, hydration_ratio), providing
smooth squash-and-stretch, secondary tip sway, sloshing internal water fill,
natural blinking, articulated stubby limbs, props, swappable accessories, and particles.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter

try:
    _RESAMPLE = Image.Resampling.LANCZOS
    _ROTATE_RESAMPLE = Image.Resampling.BICUBIC
except AttributeError:  # pragma: no cover - Pillow < 9.1
    _RESAMPLE = Image.LANCZOS
    _ROTATE_RESAMPLE = Image.BICUBIC


# ---------------------------------------------------------------------------
# Curated Palettes & Accessories
# ---------------------------------------------------------------------------

PALETTES: dict[str, dict[str, str]] = {
    "Sky Ocean": {"hex": "#4CC3F7", "desc": "Classic bright fresh water"},
    "Matcha Mint": {"hex": "#4AD6B8", "desc": "Cool spa mint droplet"},
    "Berry Pop": {"hex": "#F472B6", "desc": "Playful strawberry soda"},
    "Sunset Coral": {"hex": "#FB7185", "desc": "Warm energetic coral"},
    "Lavender Mist": {"hex": "#A78BFA", "desc": "Calm dreamy lilac"},
    "Golden Honey": {"hex": "#FBBF24", "desc": "Sunny citrus sparkle"},
    "Deep Lagoon": {"hex": "#38BDF8", "desc": "Rich luminous cyan"},
}

ACCESSORIES: tuple[tuple[str, str], ...] = (
    ("leaf", "Sprout Leaf"),
    ("glasses", "Round Glasses"),
    ("crown", "Star Crown"),
    ("beanie", "Cozy Beanie"),
    ("headphones", "Headphones"),
    ("none", "Classic Clean"),
)

ACCESSORY_IDS = frozenset(aid for aid, _ in ACCESSORIES)

ANIMATION_STATES: tuple[str, ...] = (
    "idle",
    "happy",
    "drink",
    "reminder",
    "sleepy",
    "in",
    "out",
    "goal_reached",
)

STATE_FRAME_COUNTS: dict[str, int] = {
    "idle": 24,
    "happy": 20,
    "drink": 24,
    "reminder": 20,
    "sleepy": 24,
    "in": 16,
    "out": 14,
    "goal_reached": 24,
}

STATE_FPS: dict[str, int] = {
    "idle": 14,
    "happy": 18,
    "drink": 16,
    "reminder": 16,
    "sleepy": 10,
    "in": 20,
    "out": 20,
    "goal_reached": 18,
}


# ---------------------------------------------------------------------------
# Color Math Helpers
# ---------------------------------------------------------------------------

def normalize_hex_color(value: Any, default: str = "#4CC3F7") -> str:
    """Return a normalized '#RRGGBB' string, falling back cleanly on invalid input."""
    if not isinstance(value, str):
        return default
    raw = value.strip().lstrip("#")
    if len(raw) == 3 and all(ch in "0123456789abcdefABCDEF" for ch in raw):
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6 or not all(ch in "0123456789abcdefABCDEF" for ch in raw):
        return default
    return f"#{raw.upper()}"


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    clean = normalize_hex_color(hex_color).lstrip("#")
    return (int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _mix_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = _clamp(t)
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
    )


def derive_palette(base_hex: str) -> dict[str, tuple[int, int, int]]:
    """Derive a harmonious cel+volumetric palette from a single base hex color."""
    base = hex_to_rgb(base_hex)
    white = (255, 255, 255)
    deep_navy = (18, 34, 62)
    cool_tint = (205, 245, 255)

    return {
        "base": base,
        "top": _mix_rgb(base, _mix_rgb(white, cool_tint, 0.35), 0.42),
        "bottom": _mix_rgb(base, deep_navy, 0.28),
        "outline": _mix_rgb(base, deep_navy, 0.72),
        "water_top": _mix_rgb(base, white, 0.50),
        "water_deep": _mix_rgb(base, deep_navy, 0.16),
        "rim": _mix_rgb(base, white, 0.62),
        "eye_dark": _mix_rgb(deep_navy, (14, 18, 34), 0.55),
        "eye_glow": _mix_rgb(base, white, 0.58),
        "blush": (255, 130, 155),
        "mouth": (108, 42, 62),
        "tongue": (255, 146, 166),
    }


# ---------------------------------------------------------------------------
# Animation Rig & Pose Math
# ---------------------------------------------------------------------------

@dataclass
class Particle:
    kind: str  # sparkle, heart, droplet, zzz, confetti, exclaim, ring
    x: float   # normalized around center (-1..1 relative to canvas half-size)
    y: float
    size: float
    alpha: float = 1.0
    angle: float = 0.0
    color: tuple[int, int, int] = (255, 255, 255)
    scale: float = 1.0


@dataclass
class CharacterPose:
    bob_y: float = 0.0          # vertical offset (-1..1 relative to canvas)
    offset_x: float = 0.0       # horizontal offset
    scale_x: float = 1.0        # squash/stretch X
    scale_y: float = 1.0        # squash/stretch Y
    tilt_deg: float = 0.0       # body rotation in degrees
    tip_sway: float = 0.0       # secondary tip bend (-1..1)
    eye_state: str = "open"     # open, half, closed, happy, wink, sparkle, sleepy, wide
    look_x: float = 0.0
    look_y: float = 0.0
    brow_lift: float = 0.0      # -1..1
    brow_tilt: float = 0.0      # -1 (worried) .. 1 (excited)
    mouth_state: str = "smile"  # smile, grin, open, sip, cat, pout, flat, yawn, ooh
    blush: float = 0.45         # 0..1
    left_arm_angle: float = -0.35
    right_arm_angle: float = 0.35
    left_arm_lift: float = 0.0
    right_arm_lift: float = 0.0
    left_foot_y: float = 0.0
    right_foot_y: float = 0.0
    water_level: float = 0.55   # 0..1 internal liquid height
    wave_phase: float = 0.0
    prop: str = "none"          # none, glass, glass_sipping, bell
    prop_fill: float = 0.85
    prop_tilt: float = 0.0
    aura_alpha: float = 0.0
    aura_color: tuple[int, int, int] = (255, 230, 120)
    shadow_scale: float = 1.0
    particles: list[Particle] = field(default_factory=list)
    show_crown_override: bool = False


def _ease_out_back(t: float) -> float:
    t = _clamp(t)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * pow(t - 1, 3) + c1 * pow(t - 1, 2)


def _ease_in_out(t: float) -> float:
    t = _clamp(t)
    return t * t * (3 - 2 * t)


def compute_pose(state: str, phase: float, hydration_ratio: float = 0.55) -> CharacterPose:
    """Compute the full continuous animation pose for a given state and phase in [0, 1)."""
    p = phase % 1.0
    tau = math.pi * 2.0
    angle = p * tau
    fill = _clamp(hydration_ratio, 0.12, 0.96)
    pose = CharacterPose(water_level=fill, wave_phase=angle)

    if state == "idle":
        breath = math.sin(angle)
        pose.bob_y = -0.028 * breath
        pose.scale_x = 1.0 + 0.024 * math.sin(angle - 0.5)
        pose.scale_y = 1.0 - 0.024 * math.sin(angle - 0.5)
        pose.tilt_deg = 2.0 * math.sin(angle * 0.5 if p < 0.5 else (p - 0.5) * tau)
        pose.tip_sway = 0.08 * math.sin(angle - 0.8)
        pose.left_arm_angle = -0.35 + 0.10 * breath
        pose.right_arm_angle = 0.35 - 0.10 * breath
        pose.look_x = 0.08 * math.sin(angle)
        pose.blush = 0.42 + 0.08 * breath
        pose.shadow_scale = 1.0 - 0.06 * breath

        # Natural blink near end of loop
        if 0.84 <= p < 0.88 or 0.92 <= p < 0.96:
            pose.eye_state = "half"
        elif 0.88 <= p < 0.92:
            pose.eye_state = "closed"

        # Subtle floating ambient sparkle
        sp_alpha = max(0.0, math.sin(angle)) ** 2 * 0.85
        if sp_alpha > 0.08:
            pose.particles.append(
                Particle("sparkle", 0.52, -0.36 - 0.06 * math.sin(angle), 0.085, sp_alpha, angle * 0.3, (255, 255, 255))
            )
        pose.particles.append(
            Particle("droplet", -0.56, -0.10 + 0.05 * math.cos(angle), 0.055, 0.55, 0.0, (190, 240, 255))
        )

    elif state == "happy":
        hop = math.sin(p * math.pi * 2)
        jump = abs(math.sin(p * math.pi))
        pose.bob_y = -0.135 * jump + 0.025 * (1 - jump)
        pose.scale_x = 1.0 + 0.09 * (1.0 - jump * 1.65)
        pose.scale_y = 1.0 - 0.08 * (1.0 - jump * 1.65)
        pose.tilt_deg = 7.5 * hop
        pose.tip_sway = -0.18 * hop
        pose.eye_state = "happy"
        pose.mouth_state = "grin"
        pose.brow_lift = 0.45
        pose.blush = 0.92
        pose.left_arm_angle = -1.15 - 0.25 * jump
        pose.right_arm_angle = 1.15 + 0.25 * jump
        pose.left_arm_lift = -0.10 * jump
        pose.right_arm_lift = -0.10 * jump
        pose.left_foot_y = -0.03 * max(0.0, hop)
        pose.right_foot_y = -0.03 * max(0.0, -hop)
        pose.shadow_scale = 1.0 - 0.26 * jump
        pose.aura_alpha = 0.22 + 0.16 * jump
        pose.aura_color = (255, 242, 165)

        # Rising hearts & twinkling stars
        for idx, (bx, phase_off, kind, col) in enumerate([
            (-0.58, 0.0, "heart", (255, 118, 152)),
            (0.56, 0.35, "sparkle", (255, 232, 105)),
            (-0.38, 0.62, "sparkle", (160, 238, 255)),
            (0.46, 0.18, "heart", (255, 148, 178)),
            (0.04, 0.50, "sparkle", (255, 250, 200)),
        ]):
            t_loc = (p + phase_off) % 1.0
            a_loc = math.sin(t_loc * math.pi)
            pose.particles.append(
                Particle(kind, bx + 0.04 * math.sin(t_loc * tau), -0.15 - t_loc * 0.52,
                         0.095 if kind == "heart" else 0.085, a_loc, t_loc * 0.5, col)
            )

    elif state == "drink":
        # 0.0-0.25 lift glass, 0.25-0.70 sip, 0.70-1.0 refreshed smile!
        if p < 0.25:
            t = _ease_in_out(p / 0.25)
            pose.tilt_deg = -4.0 * t
            pose.right_arm_angle = 0.35 - 0.95 * t
            pose.right_arm_lift = -0.12 * t
            pose.left_arm_angle = -0.45 - 0.15 * t
            pose.eye_state = "open"
            pose.look_x = 0.18 * t
            pose.mouth_state = "ooh" if t > 0.5 else "smile"
            pose.prop = "glass"
            pose.prop_fill = 0.92
            pose.prop_tilt = -0.18 * t
            pose.blush = 0.5
        elif p < 0.70:
            t = (p - 0.25) / 0.45
            gulp = math.sin(t * math.pi * 4)
            pose.bob_y = -0.02 + 0.018 * gulp
            pose.scale_x = 1.0 + 0.03 * gulp
            pose.scale_y = 1.0 - 0.03 * gulp
            pose.tilt_deg = -9.0 + 2.0 * gulp
            pose.tip_sway = 0.12
            pose.eye_state = "happy"
            pose.mouth_state = "sip"
            pose.brow_lift = 0.18
            pose.blush = 0.75
            pose.right_arm_angle = -0.82
            pose.right_arm_lift = -0.16
            pose.left_arm_angle = -0.62
            pose.prop = "glass_sipping"
            pose.prop_fill = max(0.18, 0.92 - 0.72 * t)
            pose.prop_tilt = -0.85
            pose.water_level = _clamp(fill + 0.14 * t, 0.15, 0.98)
            if gulp > 0.3:
                pose.particles.append(
                    Particle("droplet", 0.18, 0.02 - 0.12 * t, 0.055, 0.85, 0.0, (140, 228, 255))
                )
        else:
            t = (p - 0.70) / 0.30
            bounce = math.sin(t * math.pi)
            pose.bob_y = -0.065 * bounce
            pose.scale_x = 1.0 + 0.05 * (1 - bounce)
            pose.scale_y = 1.0 - 0.04 * (1 - bounce)
            pose.tilt_deg = 4.0 * bounce
            pose.eye_state = "sparkle"
            pose.mouth_state = "grin"
            pose.brow_lift = 0.35
            pose.blush = 0.88
            pose.right_arm_angle = 0.95 * bounce + 0.35 * (1 - bounce)
            pose.left_arm_angle = -0.95 * bounce - 0.35 * (1 - bounce)
            pose.prop = "none"
            pose.water_level = _clamp(fill + 0.14, 0.15, 0.98)
            pose.aura_alpha = 0.25 * bounce
            pose.aura_color = (145, 240, 255)
            pose.particles.append(
                Particle("sparkle", -0.48, -0.35 - 0.16 * t, 0.095, bounce, t, (255, 255, 255))
            )
            pose.particles.append(
                Particle("sparkle", 0.50, -0.42 - 0.12 * t, 0.085, bounce, -t, (180, 245, 255))
            )
            pose.particles.append(
                Particle("heart", 0.0, -0.58 - 0.18 * t, 0.09, bounce, 0.0, (255, 130, 165))
            )

    elif state == "reminder":
        wiggle = math.sin(angle * 2)
        bob = abs(math.sin(angle))
        pose.bob_y = -0.065 * bob
        pose.scale_x = 1.0 - 0.04 * bob + 0.03 * (1 - bob)
        pose.scale_y = 1.0 + 0.05 * bob - 0.03 * (1 - bob)
        pose.tilt_deg = 5.5 * math.sin(angle)
        pose.tip_sway = -0.14 * math.sin(angle)
        pose.eye_state = "sparkle" if p < 0.72 else "wink"
        pose.mouth_state = "open" if bob > 0.45 else "smile"
        pose.brow_lift = 0.38
        pose.brow_tilt = 0.15
        pose.blush = 0.58
        pose.left_arm_angle = -0.95 - 0.35 * wiggle
        pose.left_arm_lift = -0.08
        pose.right_arm_angle = 0.70 + 0.22 * math.sin(angle)
        pose.right_arm_lift = -0.05
        pose.prop = "bell"
        pose.prop_tilt = 0.28 * wiggle
        pose.shadow_scale = 1.0 - 0.14 * bob

        # Friendly attention ping rings & exclamation
        ring_t = p % 0.5 / 0.5
        pose.particles.append(
            Particle("ring", 0.0, 0.04, 0.48 + 0.28 * ring_t, 0.32 * (1.0 - ring_t), 0.0, (110, 215, 255))
        )
        ex_a = 0.65 + 0.35 * abs(wiggle)
        pose.particles.append(
            Particle("exclaim", -0.52, -0.44 - 0.05 * bob, 0.12, ex_a, -0.15, (255, 198, 72))
        )
        pose.particles.append(
            Particle("droplet", 0.54, -0.26 - 0.08 * bob, 0.07, 0.85, 0.0, (125, 224, 255))
        )

    elif state == "sleepy":
        breath = math.sin(angle)
        pose.bob_y = 0.075 - 0.012 * breath
        pose.scale_x = 1.07 + 0.025 * breath
        pose.scale_y = 0.90 - 0.032 * breath
        pose.tilt_deg = 3.5 * math.sin(angle * 0.5 if p < 0.5 else (p - 0.5) * tau) + 4.5
        pose.tip_sway = 0.16 + 0.05 * breath
        pose.eye_state = "sleepy"
        pose.brow_lift = -0.18
        pose.brow_tilt = -0.22
        pose.mouth_state = "yawn" if 0.45 <= p < 0.66 else "flat"
        pose.blush = 0.32
        pose.left_arm_angle = -0.18
        pose.right_arm_angle = 0.18
        pose.left_arm_lift = 0.04
        pose.right_arm_lift = 0.04
        pose.shadow_scale = 1.08

        # Cozy floating Z z z
        for idx in range(3):
            zt = (p + idx * 0.33) % 1.0
            za = math.sin(zt * math.pi)
            pose.particles.append(
                Particle(
                    "zzz",
                    0.34 + zt * 0.32 + 0.05 * math.sin(zt * tau),
                    -0.16 - zt * 0.56,
                    0.075 + 0.05 * zt,
                    za * 0.92,
                    -0.12 + 0.10 * math.sin(zt * tau),
                    (195, 225, 255),
                )
            )

    elif state == "in":
        # Bouncy squash-and-stretch entrance landing
        if p < 0.55:
            t = p / 0.55
            pose.bob_y = -0.26 * (1.0 - t * t)
            pose.offset_x = 0.22 * (1.0 - _ease_out_back(t))
            pose.scale_x = 0.86
            pose.scale_y = 1.18
            pose.tilt_deg = -8.0 * (1.0 - t)
            pose.tip_sway = -0.20 * (1.0 - t)
            pose.eye_state = "wide"
            pose.mouth_state = "ooh"
            pose.left_arm_angle = -0.95
            pose.right_arm_angle = 0.95
            pose.shadow_scale = 0.45 + 0.55 * t
        else:
            t = (p - 0.55) / 0.45
            wobble = math.sin(t * math.pi * 2.5) * (1.0 - t)
            pose.bob_y = 0.05 * wobble
            pose.scale_x = 1.0 + 0.20 * wobble
            pose.scale_y = 1.0 - 0.18 * wobble
            pose.tilt_deg = 5.0 * wobble
            pose.tip_sway = 0.22 * wobble
            pose.eye_state = "happy" if t < 0.4 else "open"
            pose.mouth_state = "grin" if t < 0.5 else "smile"
            pose.blush = 0.72
            pose.left_arm_angle = -0.75 + 0.35 * t
            pose.right_arm_angle = 0.75 - 0.35 * t
            pose.shadow_scale = 1.0 + 0.18 * wobble
            pose.particles.append(
                Particle("droplet", -0.45 - 0.20 * t, 0.32 - 0.14 * math.sin(t * math.pi),
                         0.065 * (1.0 - t * 0.5), 1.0 - t, 0.0, (170, 235, 255))
            )
            pose.particles.append(
                Particle("droplet", 0.45 + 0.20 * t, 0.32 - 0.14 * math.sin(t * math.pi),
                         0.065 * (1.0 - t * 0.5), 1.0 - t, 0.0, (170, 235, 255))
            )

    elif state == "out":
        # Cute wave goodbye, then hop away
        if p < 0.50:
            t = p / 0.50
            wave = math.sin(t * math.pi * 4)
            pose.tilt_deg = 4.0 * math.sin(t * math.pi)
            pose.eye_state = "happy"
            pose.mouth_state = "smile"
            pose.blush = 0.65
            pose.right_arm_angle = 1.25 + 0.32 * wave
            pose.right_arm_lift = -0.10
            pose.left_arm_angle = -0.35
            pose.particles.append(
                Particle("sparkle", 0.56, -0.25, 0.075, math.sin(t * math.pi), t, (255, 255, 255))
            )
        else:
            t = (p - 0.50) / 0.50
            pose.offset_x = 0.35 * t * t
            pose.bob_y = -0.16 * math.sin(t * math.pi)
            pose.scale_x = 1.0 - 0.18 * t
            pose.scale_y = 1.0 + 0.10 * math.sin(t * math.pi) - 0.12 * t
            pose.tilt_deg = 12.0 * t
            pose.eye_state = "wink"
            pose.mouth_state = "cat"
            pose.shadow_scale = 1.0 - 0.45 * t
            pose.particles.append(
                Particle("droplet", 0.15 - 0.28 * t, 0.22 - 0.12 * math.sin(t * math.pi),
                         0.06, 1.0 - t, 0.0, (170, 235, 255))
            )

    elif state == "goal_reached":
        hop = abs(math.sin(angle))
        sway = math.sin(angle)
        pose.bob_y = -0.12 * hop + 0.02
        pose.scale_x = 1.0 + 0.08 * (1.0 - hop * 1.5)
        pose.scale_y = 1.0 - 0.07 * (1.0 - hop * 1.5)
        pose.tilt_deg = 9.0 * sway
        pose.tip_sway = -0.22 * sway
        pose.eye_state = "happy" if p < 0.75 else "sparkle"
        pose.mouth_state = "grin"
        pose.brow_lift = 0.55
        pose.blush = 0.96
        pose.left_arm_angle = -1.30 - 0.25 * math.sin(angle * 2)
        pose.right_arm_angle = 1.30 + 0.25 * math.sin(angle * 2)
        pose.left_arm_lift = -0.12 * hop
        pose.right_arm_lift = -0.12 * hop
        pose.water_level = 0.94
        pose.aura_alpha = 0.30 + 0.16 * hop
        pose.aura_color = (255, 224, 102)
        pose.shadow_scale = 1.0 - 0.25 * hop
        pose.show_crown_override = True

        confetti_colors = [
            (255, 118, 152),
            (255, 214, 92),
            (110, 231, 183),
            (125, 211, 252),
            (196, 181, 253),
        ]
        for idx in range(7):
            ct = (p + idx * 0.14) % 1.0
            cx = -0.68 + (idx * 0.23) + 0.08 * math.sin(ct * tau + idx)
            cy = -0.78 + ct * 1.32
            ca = math.sin(ct * math.pi)
            pose.particles.append(
                Particle("confetti", cx, cy, 0.068, ca, ct * 4.5 + idx, confetti_colors[idx % len(confetti_colors)])
            )
        pose.particles.append(
            Particle("sparkle", -0.58, -0.45, 0.11, 0.55 + 0.45 * hop, angle, (255, 240, 130))
        )
        pose.particles.append(
            Particle("sparkle", 0.58, -0.35, 0.10, 0.55 + 0.45 * (1 - hop), -angle, (255, 240, 130))
        )

    return pose


# ---------------------------------------------------------------------------
# Smooth Cubic Bezier Body Geometry (shared by Pillow & QPainter)
# ---------------------------------------------------------------------------

def sample_cubic_bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    steps: int = 18,
) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(steps):
        t = i / steps
        u = 1.0 - t
        x = (u ** 3) * p0[0] + 3 * (u ** 2) * t * p1[0] + 3 * u * (t ** 2) * p2[0] + (t ** 3) * p3[0]
        y = (u ** 3) * p0[1] + 3 * (u ** 2) * t * p1[1] + 3 * u * (t ** 2) * p2[1] + (t ** 3) * p3[1]
        pts.append((x, y))
    return pts


def build_body_polygon(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    tip_sway: float = 0.0,
) -> list[tuple[float, float]]:
    """Build a plump, kawaii mochi-teardrop silhouette with a smooth rounded tip."""
    sway = tip_sway * rx * 0.35
    tip = (cx + sway, cy - ry * 1.46)
    right_cheek = (cx + rx * 1.08, cy + ry * 0.18)
    bottom = (cx, cy + ry * 0.96)
    left_cheek = (cx - rx * 1.08, cy + ry * 0.18)

    pts: list[tuple[float, float]] = []
    # Top tip -> right cheek
    pts.extend(sample_cubic_bezier(
        tip,
        (cx + rx * 0.24 + sway * 0.6, cy - ry * 1.44),
        (cx + rx * 1.04, cy - ry * 0.56),
        right_cheek,
        20,
    ))
    # Right cheek -> bottom
    pts.extend(sample_cubic_bezier(
        right_cheek,
        (cx + rx * 1.12, cy + ry * 0.72),
        (cx + rx * 0.62, cy + ry * 0.97),
        bottom,
        16,
    ))
    # Bottom -> left cheek
    pts.extend(sample_cubic_bezier(
        bottom,
        (cx - rx * 0.62, cy + ry * 0.97),
        (cx - rx * 1.12, cy + ry * 0.72),
        left_cheek,
        16,
    ))
    # Left cheek -> top tip
    pts.extend(sample_cubic_bezier(
        left_cheek,
        (cx - rx * 1.04, cy - ry * 0.56),
        (cx - rx * 0.24 + sway * 0.6, cy - ry * 1.44),
        tip,
        20,
    ))
    return pts


def _rotate_point(px: float, py: float, ox: float, oy: float, rad: float) -> tuple[float, float]:
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = px - ox, py - oy
    return (ox + dx * c - dy * s, oy + dx * s + dy * c)


# ---------------------------------------------------------------------------
# Pillow Supersampled Renderer
# ---------------------------------------------------------------------------

def _draw_sparkle(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color: tuple[int, int, int, int], angle: float = 0.0) -> None:
    pts: list[tuple[float, float]] = []
    for i in range(8):
        a = angle + i * math.pi / 4.0
        rad = r if i % 2 == 0 else r * 0.30
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    draw.polygon(pts, fill=color)


def _draw_heart(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color: tuple[int, int, int, int], angle: float = 0.0) -> None:
    pts: list[tuple[float, float]] = []
    for i in range(28):
        t = (i / 28.0) * math.pi * 2.0
        hx = 16 * (math.sin(t) ** 3) / 16.0
        hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16.0
        rx, ry = _rotate_point(cx + hx * r, cy + hy * r, cx, cy, angle)
        pts.append((rx, ry))
    draw.polygon(pts, fill=color)


def _draw_mini_droplet(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color: tuple[int, int, int, int], outline: tuple[int, int, int, int]) -> None:
    pts = build_body_polygon(cx, cy + r * 0.12, r * 0.72, r * 0.72)
    draw.polygon(pts, fill=color, outline=outline)


def _composite_clipped(target: Image.Image, overlay: Image.Image, mask: Image.Image) -> None:
    """Alpha-composite `overlay` onto `target`, clipped cleanly to `mask`."""
    clipped = overlay.copy()
    a = ImageChops.multiply(clipped.getchannel("A"), mask)
    clipped.putalpha(a)
    target.alpha_composite(clipped)


def _draw_vertical_gradient_mask(size: int, top_rgb: tuple[int, int, int], bottom_rgb: tuple[int, int, int], y0: float, y1: float) -> Image.Image:
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = ImageDraw.Draw(grad)
    span = max(1.0, y1 - y0)
    top_i = max(0, int(y0))
    bot_i = min(size, int(math.ceil(y1)))
    for y in range(top_i, bot_i):
        t = _clamp((y - y0) / span)
        # Slightly curved easing for rounder jelly feel
        t = t ** 1.15
        rgb = _mix_rgb(top_rgb, bottom_rgb, t)
        px.line([(0, y), (size, y)], fill=rgb + (255,))
    return grad


def _draw_arm(
    draw: ImageDraw.ImageDraw,
    sx: float,
    sy: float,
    length: float,
    thickness: float,
    angle: float,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int],
    outline_w: int,
) -> tuple[float, float]:
    ex = sx + math.sin(angle) * length
    ey = sy + math.cos(angle) * length
    # Outline capsule
    w_out = int(thickness + outline_w * 2)
    draw.line([(sx, sy), (ex, ey)], fill=outline, width=w_out)
    hr = w_out / 2.0
    draw.ellipse([sx - hr, sy - hr, sx + hr, sy + hr], fill=outline)
    draw.ellipse([ex - hr, ey - hr, ex + hr, ey + hr], fill=outline)
    # Fill capsule
    w_in = max(2, int(thickness))
    draw.line([(sx, sy), (ex, ey)], fill=fill, width=w_in)
    ir = w_in / 2.0
    draw.ellipse([sx - ir, sy - ir, sx + ir, sy + ir], fill=fill)
    draw.ellipse([ex - ir, ey - ir, ex + ir, ey + ir], fill=fill)
    return (ex, ey)


def _draw_glass_prop(
    canvas: Image.Image,
    hx: float,
    hy: float,
    unit: float,
    fill_ratio: float,
    tilt_rad: float,
    outline: tuple[int, int, int, int],
    outline_w: int,
) -> None:
    gw = unit * 0.34
    gh = unit * 0.42
    pad = int(unit * 0.65)
    local = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(local)
    cx, cy = pad, pad

    # Glass trapezoid polygon
    top_hw = gw * 0.52
    bot_hw = gw * 0.40
    top_y = cy - gh * 0.5
    bot_y = cy + gh * 0.5
    glass_poly = [
        (cx - top_hw, top_y),
        (cx + top_hw, top_y),
        (cx + bot_hw, bot_y),
        (cx - bot_hw, bot_y),
    ]
    d.polygon(glass_poly, fill=(235, 250, 255, 200))

    # Water inside glass
    fh = _clamp(fill_ratio, 0.08, 0.92)
    wy = bot_y - gh * fh
    w_top_hw = bot_hw + (top_hw - bot_hw) * fh
    water_poly = [
        (cx - w_top_hw * 0.93, wy),
        (cx + w_top_hw * 0.93, wy),
        (cx + bot_hw * 0.90, bot_y - outline_w * 0.5),
        (cx - bot_hw * 0.90, bot_y - outline_w * 0.5),
    ]
    d.polygon(water_poly, fill=(76, 205, 252, 235))
    # Water meniscus highlight
    d.ellipse([cx - w_top_hw * 0.88, wy - gh * 0.06, cx + w_top_hw * 0.88, wy + gh * 0.06],
              fill=(170, 238, 255, 235))
    # Glass reflection stripe
    d.polygon([
        (cx - top_hw * 0.62, top_y + gh * 0.12),
        (cx - top_hw * 0.34, top_y + gh * 0.12),
        (cx - bot_hw * 0.30, bot_y - gh * 0.14),
        (cx - bot_hw * 0.58, bot_y - gh * 0.14),
    ], fill=(255, 255, 255, 165))
    # Glass outline
    d.polygon(glass_poly, outline=outline, width=max(2, int(outline_w * 0.72)))
    # Top rim oval
    d.ellipse([cx - top_hw, top_y - gh * 0.06, cx + top_hw, top_y + gh * 0.06],
              fill=(255, 255, 255, 130), outline=outline, width=max(2, int(outline_w * 0.65)))

    rotated = local.rotate(math.degrees(-tilt_rad), resample=_ROTATE_RESAMPLE)
    canvas.alpha_composite(rotated, (int(hx - pad), int(hy - pad)))


def _draw_bell_prop(
    canvas: Image.Image,
    hx: float,
    hy: float,
    unit: float,
    tilt_rad: float,
    outline: tuple[int, int, int, int],
    outline_w: int,
) -> None:
    pad = int(unit * 0.55)
    local = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(local)
    cx, cy = pad, pad
    r = unit * 0.17
    ow = max(2, int(outline_w * 0.72))
    # Handle knob
    d.ellipse([cx - r * 0.28, cy - r * 1.25, cx + r * 0.28, cy - r * 0.68],
              fill=(255, 210, 82, 255), outline=outline, width=ow)
    # Dome
    bell_pts = [
        (cx - r * 0.68, cy - r * 0.35),
        (cx - r * 0.42, cy - r * 0.85),
        (cx + r * 0.42, cy - r * 0.85),
        (cx + r * 0.68, cy - r * 0.35),
        (cx + r * 1.02, cy + r * 0.52),
        (cx - r * 1.02, cy + r * 0.52),
    ]
    d.polygon(bell_pts, fill=(255, 214, 78, 255), outline=outline, width=ow)
    # Shine
    d.ellipse([cx - r * 0.48, cy - r * 0.58, cx - r * 0.16, cy - r * 0.08], fill=(255, 250, 210, 220))
    # Clapper
    d.ellipse([cx - r * 0.28, cy + r * 0.36, cx + r * 0.28, cy + r * 0.88],
              fill=(245, 165, 36, 255), outline=outline, width=ow)
    # Sound wave lines
    for side in (-1, 1):
        d.arc([cx + side * r * 1.15 - r * 0.45, cy - r * 0.65,
               cx + side * r * 1.15 + r * 0.45, cy + r * 0.25],
              -55 if side == 1 else 125, 55 if side == 1 else 235,
              fill=(255, 200, 75, 220), width=max(2, ow - 1))

    rotated = local.rotate(math.degrees(-tilt_rad), resample=_ROTATE_RESAMPLE)
    canvas.alpha_composite(rotated, (int(hx - pad), int(hy - pad)))


def _draw_accessory(
    draw: ImageDraw.ImageDraw,
    layer: Image.Image,
    accessory: str,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    tip_sway: float,
    outline: tuple[int, int, int, int],
    outline_w: int,
) -> None:
    ow = max(2, int(outline_w * 0.8))
    sway = tip_sway * rx * 0.35
    tip_x = cx + sway
    tip_y = cy - ry * 1.44

    if accessory == "leaf":
        # Cute stem + plump tilted emerald sprout leaf
        stem_pts = [
            (tip_x, tip_y + ry * 0.06),
            (tip_x + rx * 0.05, tip_y - ry * 0.14),
            (tip_x + rx * 0.18, tip_y - ry * 0.28),
        ]
        draw.line(stem_pts, fill=(44, 128, 68, 255), width=max(3, int(ow * 1.6)))

        # Main big leaf tilting right
        lx, ly = stem_pts[-1]
        leaf_pts = []
        leaf_pts.extend(sample_cubic_bezier(
            (lx, ly),
            (lx + rx * 0.22, ly - ry * 0.42),
            (lx + rx * 0.62, ly - ry * 0.30),
            (lx + rx * 0.64, ly + ry * 0.02),
            12,
        ))
        leaf_pts.extend(sample_cubic_bezier(
            (lx + rx * 0.64, ly + ry * 0.02),
            (lx + rx * 0.48, ly + ry * 0.22),
            (lx + rx * 0.16, ly + ry * 0.16),
            (lx, ly),
            12,
        ))
        draw.polygon(leaf_pts, fill=(84, 214, 118, 255), outline=(32, 108, 56, 255), width=ow)
        # Leaf bright highlight + vein
        draw.line([(lx + rx * 0.08, ly - ry * 0.02), (lx + rx * 0.46, ly - ry * 0.08)],
                  fill=(178, 252, 184, 230), width=max(2, int(ow * 0.9)))

        # Small companion sprout leaf tilting left
        sleaf = []
        sleaf.extend(sample_cubic_bezier(
            (lx - rx * 0.02, ly + ry * 0.02),
            (lx - rx * 0.24, ly - ry * 0.24),
            (lx - rx * 0.44, ly - ry * 0.14),
            (lx - rx * 0.42, ly + ry * 0.06),
            10,
        ))
        sleaf.extend(sample_cubic_bezier(
            (lx - rx * 0.42, ly + ry * 0.06),
            (lx - rx * 0.28, ly + ry * 0.16),
            (lx - rx * 0.10, ly + ry * 0.12),
            (lx - rx * 0.02, ly + ry * 0.02),
            10,
        ))
        draw.polygon(sleaf, fill=(104, 228, 128, 255), outline=(32, 108, 56, 255), width=max(2, int(ow * 0.9)))

    elif accessory == "glasses":
        eye_y = cy + ry * 0.08
        eye_dx = rx * 0.37
        gr = rx * 0.30
        frame_col = (40, 46, 68, 255)
        lens_col = (230, 250, 255, 42)
        fw = max(3, int(outline_w * 0.90))
        lens_layer = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lens_layer)
        for side in (-1, 1):
            gx = cx + side * eye_dx
            ld.ellipse([gx - gr, eye_y - gr, gx + gr, eye_y + gr],
                       fill=lens_col, outline=frame_col, width=fw)
            # Subtle diagonal lens glint
            ld.line([(gx - gr * 0.56, eye_y - gr * 0.14), (gx - gr * 0.14, eye_y - gr * 0.58)],
                    fill=(255, 255, 255, 195), width=max(2, int(fw * 0.52)))
        # Bridge
        ld.arc([cx - rx * 0.09, eye_y - gr * 0.30, cx + rx * 0.09, eye_y + gr * 0.12],
               200, 340, fill=frame_col, width=fw)
        layer.alpha_composite(lens_layer)

    elif accessory == "crown":
        cw = rx * 0.78
        ch = ry * 0.44
        by = tip_y + ry * 0.36
        crown_pts = [
            (tip_x - cw * 0.52, by),
            (tip_x - cw * 0.62, by - ch * 0.85),
            (tip_x - cw * 0.24, by - ch * 0.36),
            (tip_x, by - ch * 1.18),
            (tip_x + cw * 0.24, by - ch * 0.36),
            (tip_x + cw * 0.62, by - ch * 0.85),
            (tip_x + cw * 0.52, by),
        ]
        gold_outline = (146, 92, 16, 255)
        draw.polygon(crown_pts, fill=(255, 214, 72, 255), outline=gold_outline, width=ow)
        # Crown tips pearls + center gem
        for px, py in [
            (tip_x - cw * 0.62, by - ch * 0.85),
            (tip_x, by - ch * 1.18),
            (tip_x + cw * 0.62, by - ch * 0.85),
        ]:
            pr = rx * 0.08
            draw.ellipse([px - pr, py - pr, px + pr, py + pr],
                         fill=(255, 248, 198, 255), outline=gold_outline, width=max(1, ow - 1))
        jr = rx * 0.09
        draw.ellipse([tip_x - jr, by - ch * 0.34 - jr, tip_x + jr, by - ch * 0.34 + jr],
                     fill=(255, 96, 138, 255), outline=gold_outline, width=max(1, ow - 1))

    elif accessory == "beanie":
        bw = rx * 0.84
        by = cy - ry * 0.70
        knit_col = (244, 114, 148, 255)
        cuff_col = (255, 226, 232, 255)
        b_out = (118, 42, 68, 255)
        # Dome
        draw.pieslice([cx - bw + sway * 0.5, by - ry * 0.88, cx + bw + sway * 0.5, by + ry * 0.52],
                      180, 360, fill=knit_col, outline=b_out, width=ow)
        # Pom-pom
        pr = rx * 0.22
        px, py = cx + sway * 0.6, by - ry * 0.88
        draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=cuff_col, outline=b_out, width=ow)
        # Folded cuff
        draw.rounded_rectangle(
            [cx - bw * 1.02 + sway * 0.4, by - ry * 0.16, cx + bw * 1.02 + sway * 0.4, by + ry * 0.14],
            radius=ry * 0.12, fill=cuff_col, outline=b_out, width=ow,
        )
        # Subtle ribbed ticks on cuff
        for k in range(-3, 4):
            kx = cx + sway * 0.4 + k * bw * 0.24
            draw.line([(kx, by - ry * 0.10), (kx, by + ry * 0.08)], fill=(230, 178, 192, 200), width=max(2, ow - 1))

    elif accessory == "headphones":
        hp_out = (38, 46, 72, 255)
        band_col = (94, 114, 170, 255)
        cup_col = (248, 128, 162, 255)
        # Top headband arc
        draw.arc([cx - rx * 1.06, cy - ry * 1.18, cx + rx * 1.06, cy + ry * 0.72],
                 190, 350, fill=hp_out, width=max(6, int(rx * 0.22)))
        draw.arc([cx - rx * 1.06, cy - ry * 1.18, cx + rx * 1.06, cy + ry * 0.72],
                 190, 350, fill=band_col, width=max(4, int(rx * 0.13)))
        # Ear cups
        for side in (-1, 1):
            ex = cx + side * rx * 1.02
            ey = cy + ry * 0.05
            ew, eh = rx * 0.24, ry * 0.34
            draw.rounded_rectangle([ex - ew, ey - eh, ex + ew, ey + eh],
                                   radius=ew * 0.8, fill=cup_col, outline=hp_out, width=ow)
            draw.ellipse([ex - ew * 0.45, ey - eh * 0.45, ex + ew * 0.45, ey + eh * 0.45],
                         fill=(255, 224, 236, 220))


def _draw_eyes_and_brows(
    draw: ImageDraw.ImageDraw,
    pose: CharacterPose,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    pal: dict[str, tuple[int, int, int]],
    outline_w: int,
) -> None:
    eye_y = cy + ry * 0.06
    eye_dx = rx * 0.36
    eye_rx = rx * 0.175
    eye_ry = ry * 0.215
    look_ox = pose.look_x * rx * 0.12
    look_oy = pose.look_y * ry * 0.10
    ink = pal["eye_dark"] + (255,)
    lw = max(3, int(outline_w * 1.05))

    def draw_open_eye(ex: float, ey: float, scale_h: float = 1.0, sparkle_star: bool = False) -> None:
        erx = eye_rx * (1.06 if pose.eye_state == "wide" else 1.0)
        ery = eye_ry * scale_h * (1.12 if pose.eye_state == "wide" else 1.0)
        # Main glossy iris
        draw.ellipse([ex - erx, ey - ery, ex + erx, ey + ery], fill=ink)
        # Lower luminous crescent glow
        draw.ellipse([ex - erx * 0.68, ey + ery * 0.05, ex + erx * 0.68, ey + ery * 0.86],
                     fill=pal["eye_glow"] + (215,))
        # Deep pupil center top
        draw.ellipse([ex - erx * 0.56 + look_ox * 0.3, ey - ery * 0.56 + look_oy * 0.3,
                      ex + erx * 0.56 + look_ox * 0.3, ey + ery * 0.38 + look_oy * 0.3], fill=ink)
        # Primary bright white catchlight
        cr = erx * 0.40
        ccx = ex - erx * 0.28 + look_ox * 0.35
        ccy = ey - ery * 0.32 + look_oy * 0.35
        if sparkle_star:
            _draw_sparkle(draw, ccx, ccy, cr * 1.65, (255, 255, 255, 255), 0.15)
        else:
            draw.ellipse([ccx - cr, ccy - cr, ccx + cr, ccy + cr], fill=(255, 255, 255, 255))
        # Tiny secondary catchlight dot
        sr = erx * 0.20
        draw.ellipse([ex + erx * 0.34 - sr, ey + ery * 0.32 - sr,
                      ex + erx * 0.34 + sr, ey + ery * 0.32 + sr], fill=(255, 255, 255, 235))

    def draw_happy_eye(ex: float, ey: float) -> None:
        w = eye_rx * 1.15
        h = eye_ry * 0.85
        draw.arc([ex - w, ey - h * 0.55, ex + w, ey + h * 1.25], 190, 350, fill=ink, width=lw + 1)

    def draw_closed_eye(ex: float, ey: float, sleepy: bool = False) -> None:
        w = eye_rx * 1.10
        h = eye_ry * 0.65
        if sleepy:
            draw.arc([ex - w, ey - h * 0.7, ex + w, ey + h * 0.85], 15, 165, fill=ink, width=lw)
        else:
            draw.arc([ex - w, ey - h * 0.4, ex + w, ey + h * 1.05], 200, 340, fill=ink, width=lw)

    for side in (-1, 1):
        ex = cx + side * eye_dx + look_ox * 0.25
        ey = eye_y + look_oy * 0.25
        st = pose.eye_state
        if st == "open":
            draw_open_eye(ex, ey)
        elif st == "wide":
            draw_open_eye(ex, ey)
        elif st == "sparkle":
            draw_open_eye(ex, ey, sparkle_star=True)
        elif st == "half":
            draw_open_eye(ex, ey, scale_h=0.52)
        elif st == "happy":
            draw_happy_eye(ex, ey)
        elif st == "closed":
            draw_closed_eye(ex, ey, sleepy=False)
        elif st == "sleepy":
            draw_closed_eye(ex, ey, sleepy=True)
        elif st == "wink":
            if side == 1:
                draw_happy_eye(ex, ey)
            else:
                draw_open_eye(ex, ey, sparkle_star=True)
        else:
            draw_open_eye(ex, ey)

        # Tiny expressive eyebrows (sits cleanly above open eyes)
        by = eye_y - eye_ry * 1.52 - pose.brow_lift * ry * 0.16
        bw = rx * 0.12
        bt = pose.brow_tilt * ry * 0.07 * side
        draw.line([(ex - bw, by + bt), (ex + bw, by - bt)],
                  fill=pal["outline"] + (195,), width=max(2, int(outline_w * 0.72)))


def _draw_mouth(
    draw: ImageDraw.ImageDraw,
    pose: CharacterPose,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    pal: dict[str, tuple[int, int, int]],
    outline_w: int,
) -> None:
    my = cy + ry * 0.36
    ink = pal["outline"] + (255,)
    lw = max(2, int(outline_w * 0.90))
    st = pose.mouth_state

    if st == "smile":
        mw = rx * 0.22
        mh = ry * 0.16
        draw.arc([cx - mw, my - mh * 0.75, cx + mw, my + mh * 0.95], 12, 168, fill=ink, width=lw)
    elif st == "cat":
        mw = rx * 0.14
        mh = ry * 0.12
        draw.arc([cx - mw * 2, my - mh * 0.4, cx, my + mh], 0, 180, fill=ink, width=lw)
        draw.arc([cx, my - mh * 0.4, cx + mw * 2, my + mh], 0, 180, fill=ink, width=lw)
    elif st == "grin":
        mw = rx * 0.28
        mh = ry * 0.26
        draw.pieslice([cx - mw, my - mh * 0.65, cx + mw, my + mh * 1.15], 0, 180,
                      fill=pal["mouth"] + (255,), outline=ink, width=lw)
        # Cute little tongue
        draw.ellipse([cx - mw * 0.52, my + mh * 0.40, cx + mw * 0.52, my + mh * 1.02],
                     fill=pal["tongue"] + (255,))
        # Crisp smile rim redraw
        draw.arc([cx - mw, my - mh * 0.65, cx + mw, my + mh * 1.15], 0, 180, fill=ink, width=lw)
    elif st == "open":
        mw = rx * 0.16
        mh = ry * 0.20
        draw.ellipse([cx - mw, my - mh * 0.45, cx + mw, my + mh * 0.85],
                     fill=pal["mouth"] + (255,), outline=ink, width=lw)
        draw.ellipse([cx - mw * 0.55, my + mh * 0.28, cx + mw * 0.55, my + mh * 0.76],
                     fill=pal["tongue"] + (255,))
    elif st in ("sip", "ooh"):
        r = rx * (0.095 if st == "sip" else 0.12)
        draw.ellipse([cx - r, my - r * 0.6, cx + r, my + r * 1.2],
                     fill=pal["mouth"] + (255,), outline=ink, width=max(2, lw - 1))
    elif st == "yawn":
        mw = rx * 0.15
        mh = ry * 0.22
        draw.ellipse([cx - mw, my - mh * 0.35, cx + mw, my + mh * 0.95],
                     fill=pal["mouth"] + (255,), outline=ink, width=lw)
        draw.ellipse([cx - mw * 0.5, my + mh * 0.35, cx + mw * 0.5, my + mh * 0.82],
                     fill=pal["tongue"] + (255,))
    elif st == "pout":
        mw = rx * 0.18
        mh = ry * 0.12
        draw.arc([cx - mw, my, cx + mw, my + mh * 1.4], 195, 345, fill=ink, width=lw)
    else:  # flat / sleepy tiny smile
        mw = rx * 0.14
        draw.arc([cx - mw, my - ry * 0.04, cx + mw, my + ry * 0.12], 15, 165, fill=ink, width=max(2, lw - 1))


def _draw_particles(canvas: Image.Image, pose: CharacterPose, half: float) -> None:
    pt_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(pt_layer)
    for pt in pose.particles:
        if pt.alpha <= 0.03:
            continue
        px = half + pt.x * half * 0.86
        py = half + pt.y * half * 0.86
        sz = pt.size * half * 0.86
        a = int(_clamp(pt.alpha) * 255)
        col = pt.color + (a,)
        if pt.kind == "sparkle":
            _draw_sparkle(d, px, py, sz, col, pt.angle)
        elif pt.kind == "heart":
            _draw_heart(d, px, py, sz, col, pt.angle)
        elif pt.kind == "droplet":
            _draw_mini_droplet(d, px, py, sz, col, (36, 98, 138, int(a * 0.8)))
        elif pt.kind == "ring":
            d.ellipse([px - sz, py - sz, px + sz, py + sz], outline=col, width=max(2, int(half * 0.03)))
        elif pt.kind == "confetti":
            w, h = sz * 0.9, sz * 0.45
            corners = [(-w, -h), (w, -h), (w, h), (-w, h)]
            rot = [_rotate_point(px + cx, py + cy, px, py, pt.angle) for cx, cy in corners]
            d.polygon(rot, fill=col)
        elif pt.kind == "zzz":
            sw = max(2, int(sz * 0.28))
            d.line([(px - sz * 0.65, py - sz * 0.65), (px + sz * 0.65, py - sz * 0.65)], fill=col, width=sw)
            d.line([(px + sz * 0.65, py - sz * 0.65), (px - sz * 0.65, py + sz * 0.65)], fill=col, width=sw)
            d.line([(px - sz * 0.65, py + sz * 0.65), (px + sz * 0.65, py + sz * 0.65)], fill=col, width=sw)
        elif pt.kind == "exclaim":
            r_bg = sz * 0.95
            d.ellipse([px - r_bg, py - r_bg, px + r_bg, py + r_bg],
                      fill=col, outline=(156, 98, 18, a), width=max(2, int(half * 0.02)))
            ink_a = (84, 48, 8, a)
            d.line([(px, py - r_bg * 0.52), (px, py + r_bg * 0.14)], fill=ink_a, width=max(3, int(r_bg * 0.34)))
            dr = r_bg * 0.18
            d.ellipse([px - dr, py + r_bg * 0.38 - dr, px + dr, py + r_bg * 0.38 + dr], fill=ink_a)
    canvas.alpha_composite(pt_layer)


def render_character(
    size: int = 140,
    color: str = "#4CC3F7",
    pose: CharacterPose | None = None,
    accessory: str = "leaf",
    show_shadow: bool = True,
    show_water_fill: bool = True,
    supersample: int = 3,
) -> Image.Image:
    """Render Dripsy 2.0 at high quality with supersampled RGBA anti-aliasing."""
    size = max(16, int(size))
    ss = max(1, min(4, int(supersample)))
    S = size * ss
    half = S / 2.0
    unit = S * 0.37  # generous breathing room for bounce, sprout leaf, beanie, and crown
    pose = pose or compute_pose("idle", 0.0)
    pal = derive_palette(color)
    acc = accessory if accessory in ACCESSORY_IDS else "leaf"
    if pose.show_crown_override and acc in ("none", "leaf"):
        acc = "crown"

    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # Ground shadow (stays grounded while character hops!)
    if show_shadow:
        sh_w = unit * 0.72 * _clamp(pose.shadow_scale, 0.35, 1.25)
        sh_h = unit * 0.13 * _clamp(pose.shadow_scale, 0.35, 1.25)
        sh_y = half + unit * 0.88
        sh_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh_layer)
        sh_alpha = int(84 * _clamp(pose.shadow_scale, 0.25, 1.1))
        sd.ellipse([half + pose.offset_x * S * 0.40 - sh_w, sh_y - sh_h,
                    half + pose.offset_x * S * 0.40 + sh_w, sh_y + sh_h],
                   fill=(14, 28, 52, sh_alpha))
        sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=max(1, ss * 2.5)))
        canvas.alpha_composite(sh_layer)

    # Soft wide luminous celebration/goal aura behind character
    if pose.aura_alpha > 0.02:
        aura = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ad = ImageDraw.Draw(aura)
        ar = unit * 0.88
        ax = half + pose.offset_x * S * 0.40
        ay = half + unit * 0.12 + pose.bob_y * S * 0.36
        ad.ellipse([ax - ar, ay - ar, ax + ar, ay + ar],
                   fill=pose.aura_color + (int(_clamp(pose.aura_alpha * 0.58) * 255),))
        aura = aura.filter(ImageFilter.GaussianBlur(radius=max(3, ss * 11)))
        canvas.alpha_composite(aura)

    # Build character body on its own layer so tilt rotation stays silky clean
    char_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rx = unit * 0.66 * pose.scale_x
    ry = unit * 0.58 * pose.scale_y
    cx = half
    cy = half + unit * 0.22
    outline_w = max(2, int(S * 0.019))
    outline_rgba = pal["outline"] + (255,)

    # Feet (behind bottom rim of body)
    d_char = ImageDraw.Draw(char_layer)
    foot_rx = rx * 0.22
    foot_ry = ry * 0.15
    foot_fill = _mix_rgb(pal["bottom"], pal["outline"], 0.10) + (255,)
    for side, fy_off in ((-1, pose.left_foot_y), (1, pose.right_foot_y)):
        fx = cx + side * rx * 0.34
        fy = cy + ry * 0.94 + fy_off * S * 0.32
        d_char.ellipse([fx - foot_rx, fy - foot_ry, fx + foot_rx, fy + foot_ry],
                       fill=foot_fill, outline=outline_rgba, width=outline_w)

    # Back arms (short adorable stubby flippers tucked cleanly behind body curve!)
    left_shoulder = (cx - rx * 0.80, cy + ry * 0.16 + pose.left_arm_lift * S * 0.20)
    right_shoulder = (cx + rx * 0.80, cy + ry * 0.16 + pose.right_arm_lift * S * 0.20)
    arm_len = rx * 0.36
    arm_thick = rx * 0.22
    arm_fill = _mix_rgb(pal["base"], pal["bottom"], 0.18) + (255,)

    if pose.prop == "none":
        _draw_arm(d_char, left_shoulder[0], left_shoulder[1], arm_len, arm_thick,
                  pose.left_arm_angle, arm_fill, outline_rgba, outline_w)
        _draw_arm(d_char, right_shoulder[0], right_shoulder[1], arm_len, arm_thick,
                  pose.right_arm_angle, arm_fill, outline_rgba, outline_w)

    # Body polygon + mask
    body_poly = build_body_polygon(cx, cy, rx, ry, tip_sway=pose.tip_sway)
    body_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(body_mask).polygon(body_poly, fill=255)

    # Rich vertical gradient body fill clipped cleanly to silhouette
    body_top_y = cy - ry * 1.48
    body_bot_y = cy + ry * 0.98
    grad_img = _draw_vertical_gradient_mask(S, pal["top"], pal["bottom"], body_top_y, body_bot_y)
    body_img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    _composite_clipped(body_img, grad_img, body_mask)

    # Subtle internal translucent core glow for plump 3D jelly depth
    core_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core_layer)
    cd.ellipse([cx - rx * 0.72, cy - ry * 0.56, cx + rx * 0.72, cy + ry * 0.74],
               fill=(255, 255, 255, 58))
    core_layer = core_layer.filter(ImageFilter.GaussianBlur(radius=max(2, ss * 4.5)))
    _composite_clipped(body_img, core_layer, body_mask)

    # Internal sloshing hydration wave fill! (softly behind face so eyes stay crisp)
    if show_water_fill:
        wave_img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        wd = ImageDraw.Draw(wave_img)
        level_y = body_bot_y - (body_bot_y - (body_top_y + ry * 0.85)) * _clamp(pose.water_level, 0.08, 0.95)
        wave_pts: list[tuple[float, float]] = []
        amp = ry * 0.075
        for i in range(28):
            t = i / 27.0
            wx = (cx - rx * 1.35) + t * (rx * 2.70)
            wy = level_y + math.sin(t * math.pi * 2.2 + pose.wave_phase) * amp
            wave_pts.append((wx, wy))
        wave_pts.append((cx + rx * 1.35, body_bot_y + 10))
        wave_pts.append((cx - rx * 1.35, body_bot_y + 10))
        wd.polygon(wave_pts, fill=pal["water_deep"] + (68,))
        # Delicate subtle crest ribbon
        crest_pts = wave_pts[:28]
        wd.line(crest_pts, fill=(255, 255, 255, 58), width=max(2, int(ss * 1.6)))
        # Tiny internal rising bubbles
        for b_idx, (bx_off, by_base, br_rel) in enumerate([
            (-0.46, 0.72, 0.068),
            (0.48, 0.56, 0.052),
            (-0.22, 0.85, 0.042),
        ]):
            bt = (pose.wave_phase / (math.pi * 2.0) + b_idx * 0.33) % 1.0
            by_cur = body_bot_y - (body_bot_y - level_y) * (0.14 + 0.76 * bt)
            if by_cur > level_y + ry * 0.08:
                bx_cur = cx + bx_off * rx + math.sin(bt * math.pi * 2) * rx * 0.04
                br = rx * br_rel
                wd.ellipse([bx_cur - br, by_cur - br, bx_cur + br, by_cur + br],
                           fill=(255, 255, 255, 135))
        _composite_clipped(body_img, wave_img, body_mask)

    # Bottom luminous bounce rim-light crescent inside silhouette
    rim_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim_layer)
    rd.arc([cx - rx * 0.90, cy - ry * 0.42, cx + rx * 0.90, cy + ry * 0.88],
           22, 158, fill=pal["rim"] + (155,), width=max(3, int(S * 0.026)))
    rim_layer = rim_layer.filter(ImageFilter.GaussianBlur(radius=max(1, ss * 1.2)))
    _composite_clipped(body_img, rim_layer, body_mask)

    # Glossy jelly highlight (sleek curved upper-left sheen, clear of face!)
    gl_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl_layer)
    gd.ellipse([cx - rx * 0.64, cy - ry * 0.78, cx - rx * 0.34, cy - ry * 0.28],
               fill=(255, 255, 255, 170))
    gd.ellipse([cx - rx * 0.50, cy - ry * 0.22, cx - rx * 0.37, cy - ry * 0.09],
               fill=(255, 255, 255, 145))
    # Tiny tip gleam
    gd.ellipse([cx - rx * 0.09 + pose.tip_sway * rx * 0.22, cy - ry * 1.20,
                cx + rx * 0.05 + pose.tip_sway * rx * 0.22, cy - ry * 0.94],
               fill=(255, 255, 255, 135))
    gl_layer = gl_layer.filter(ImageFilter.GaussianBlur(radius=max(0.5, ss * 0.7)))
    _composite_clipped(body_img, gl_layer, body_mask)

    char_layer.alpha_composite(body_img)

    # Crisp colored outline around body
    d_char = ImageDraw.Draw(char_layer)
    d_char.polygon(body_poly, outline=outline_rgba, width=outline_w)

    # Airbrushed rosy cheek blushes
    if pose.blush > 0.05:
        bl_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bl_layer)
        bl_a = int(_clamp(pose.blush) * 185)
        for side in (-1, 1):
            bx = cx + side * rx * 0.58
            by = cy + ry * 0.30
            brx = rx * 0.175
            bry = ry * 0.105
            bd.ellipse([bx - brx, by - bry, bx + brx, by + bry], fill=pal["blush"] + (bl_a,))
        bl_layer = bl_layer.filter(ImageFilter.GaussianBlur(radius=max(1, ss * 2.0)))
        char_layer.alpha_composite(bl_layer)

    # Eyes, brows, mouth
    d_face = ImageDraw.Draw(char_layer)
    _draw_eyes_and_brows(d_face, pose, cx, cy, rx, ry, pal, outline_w)
    _draw_mouth(d_face, pose, cx, cy, rx, ry, pal, outline_w)

    # Accessory (glasses, leaf, crown, beanie, headphones)
    if acc != "none":
        _draw_accessory(d_face, char_layer, acc, cx, cy, rx, ry, pose.tip_sway, outline_rgba, outline_w)

    # If user wears glasses/headphones and hits daily goal, perch crown on top!
    if pose.show_crown_override and acc not in ("crown", "beanie", "none", "leaf"):
        _draw_accessory(d_face, char_layer, "crown", cx, cy, rx, ry, pose.tip_sway, outline_rgba, outline_w)

    # Arms + held props drawn in front when holding glass or bell
    if pose.prop != "none":
        _draw_arm(d_face, left_shoulder[0], left_shoulder[1], arm_len, arm_thick,
                  pose.left_arm_angle, pal["base"] + (255,), outline_rgba, outline_w)
        hx, hy = _draw_arm(d_face, right_shoulder[0], right_shoulder[1], arm_len, arm_thick,
                           pose.right_arm_angle, pal["base"] + (255,), outline_rgba, outline_w)
        if pose.prop == "glass":
            _draw_glass_prop(char_layer, hx + rx * 0.08, hy - ry * 0.08, unit,
                             pose.prop_fill, pose.prop_tilt, outline_rgba, outline_w)
        elif pose.prop == "glass_sipping":
            _draw_glass_prop(char_layer, cx + rx * 0.28, cy + ry * 0.26, unit,
                             pose.prop_fill, pose.prop_tilt, outline_rgba, outline_w)
        elif pose.prop == "bell":
            _draw_bell_prop(char_layer, hx + rx * 0.14, hy - ry * 0.10, unit,
                            pose.prop_tilt, outline_rgba, outline_w)

    # Rotate & translate full character layer
    rotated = char_layer.rotate(-pose.tilt_deg, resample=_ROTATE_RESAMPLE, center=(cx, cy + ry * 0.35))
    tx = int(pose.offset_x * S * 0.40)
    ty = int(pose.bob_y * S * 0.36)
    canvas.alpha_composite(rotated, (tx, ty))

    # Crisp foreground particles (sparkles, hearts, zzz, confetti, rings)
    _draw_particles(canvas, pose, half)

    if ss > 1:
        return canvas.resize((size, size), _RESAMPLE)
    return canvas


def draw_droplet(
    size: int = 140,
    color: str = "#4CC3F7",
    eye_state: str = "open",
    mouth_state: str = "smile",
    blush: bool = False,
    bob_offset: float = 0.0,
    accessory: str = "leaf",
    water_level: float = 0.55,
) -> Image.Image:
    """Backwards-compatible single-frame renderer using the upgraded Dripsy 2.0 rig."""
    pose = CharacterPose(
        bob_y=bob_offset / max(1.0, float(size)),
        eye_state=eye_state,
        mouth_state=mouth_state,
        blush=0.88 if blush else 0.45,
        water_level=water_level,
    )
    return render_character(
        size=size,
        color=color,
        pose=pose,
        accessory=accessory,
        show_shadow=True,
        show_water_fill=True,
        supersample=3,
    )


def generate_animation_frames(
    color: str = "#4CC3F7",
    size: int = 140,
    accessory: str = "leaf",
    hydration_ratio: float = 0.55,
    states: tuple[str, ...] | None = None,
    supersample: int = 2,
) -> dict[str, list[Image.Image]]:
    """Return a dict mapping each animation state name to its RGBA PIL Image frame list."""
    target_states = states or ANIMATION_STATES
    frames: dict[str, list[Image.Image]] = {}
    for st in target_states:
        count = STATE_FRAME_COUNTS.get(st, 16)
        seq: list[Image.Image] = []
        for idx in range(count):
            phase = idx / float(max(1, count))
            pose = compute_pose(st, phase, hydration_ratio=hydration_ratio)
            seq.append(
                render_character(
                    size=size,
                    color=color,
                    pose=pose,
                    accessory=accessory,
                    show_shadow=True,
                    show_water_fill=True,
                    supersample=supersample,
                )
            )
        frames[st] = seq
    return frames


def render_tray_icon(
    color: str = "#4CC3F7",
    size: int = 64,
    progress: float = 0.0,
    paused: bool = False,
    quiet: bool = False,
    accessory: str = "leaf",
) -> Image.Image:
    """Render a crisp, instantly recognizable Dripsy system tray icon with a hydration ring."""
    ss = 3
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Dark translucent ring track
    pad = S * 0.05
    ring_w = max(3, int(S * 0.09))
    d.ellipse([pad, pad, S - pad, S - pad], fill=(16, 22, 36, 235),
              outline=(54, 68, 92, 230), width=ring_w)

    # Progress arc
    pct = _clamp(progress)
    if pct > 0.01:
        ring_col = (245, 158, 11, 255) if paused else hex_to_rgb(color) + (255,)
        d.arc([pad, pad, S - pad, S - pad], -90, -90 + 360 * pct, fill=ring_col, width=ring_w)

    # Mini Dripsy inside
    pose = compute_pose("sleepy" if quiet else ("idle" if not paused else "sleepy"), 0.0, hydration_ratio=max(0.25, pct))
    pose.particles.clear()
    mascot_size = int(S * 0.80)
    mascot = render_character(
        size=mascot_size,
        color=color,
        pose=pose,
        accessory=accessory,
        show_shadow=False,
        show_water_fill=False,
        supersample=1,
    )
    offset = (S - mascot_size) // 2
    img.alpha_composite(mascot, (offset, offset + int(S * 0.02)))

    # Corner status dot when paused or in quiet hours
    if paused or quiet:
        dot_r = S * 0.16
        dx, dy = S - dot_r * 1.15, S - dot_r * 1.15
        dot_col = (245, 158, 11, 255) if paused else (129, 140, 248, 255)
        d.ellipse([dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r],
                  fill=dot_col, outline=(16, 22, 36, 255), width=max(2, int(S * 0.03)))

    return img.resize((size, size), _RESAMPLE)


def export_state_gif(
    state: str,
    output_path: str | Path,
    color: str = "#4CC3F7",
    accessory: str = "leaf",
    size: int = 200,
    hydration_ratio: float = 0.62,
) -> Path:
    """Export one animation state as a smooth looping transparent GIF."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    frames = generate_animation_frames(
        color=color, size=size, accessory=accessory,
        hydration_ratio=hydration_ratio, states=(state,), supersample=2,
    )[state]
    fps = STATE_FPS.get(state, 15)
    duration_ms = max(20, int(round(1000.0 / fps)))

    # Quantize with transparency cleanly
    pal_frames: list[Image.Image] = []
    for frm in frames:
        alpha = frm.getchannel("A")
        rgb = frm.convert("RGB").quantize(colors=254, method=Image.Quantize.MEDIANCUT)
        # Shift transparent pixels to index 255
        mask = alpha.point(lambda x: 255 if x < 96 else 0)
        pal = rgb.convert("P")
        pal.paste(255, mask)
        pal.info["transparency"] = 255
        pal_frames.append(pal)

    pal_frames[0].save(
        out,
        save_all=True,
        append_images=pal_frames[1:],
        duration=duration_ms,
        loop=0,
        disposal=2,
        transparency=255,
    )
    return out


def export_character_sheet(
    output_path: str | Path,
    color: str = "#4CC3F7",
    accessory: str = "leaf",
    cell_size: int = 180,
) -> Path:
    """Render a showcase sheet of all 8 states & accessories for preview or docs."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    cols = 4
    rows = 3  # 2 rows of states + 1 row of accessories/palettes
    pad = 22
    header_h = 54
    label_h = 26
    W = pad + cols * (cell_size + pad)
    H = header_h + pad + rows * (cell_size + label_h + pad)

    sheet = Image.new("RGBA", (W, H), (14, 18, 28, 255))
    d = ImageDraw.Draw(sheet)

    state_samples = [
        ("idle", 0.25, "Idle"),
        ("happy", 0.25, "Happy"),
        ("drink", 0.45, "Drinking"),
        ("reminder", 0.22, "Reminder"),
        ("sleepy", 0.30, "Sleepy"),
        ("in", 0.35, "Enter"),
        ("out", 0.25, "Goodbye"),
        ("goal_reached", 0.22, "Goal Reached"),
    ]

    acc_samples = [
        ("leaf", "#4CC3F7", "Sprout + Sky"),
        ("glasses", "#4AD6B8", "Glasses + Mint"),
        ("beanie", "#F472B6", "Beanie + Berry"),
        ("headphones", "#A78BFA", "Lo-Fi + Lavender"),
    ]

    for idx, (st, ph, label) in enumerate(state_samples):
        r, c = divmod(idx, cols)
        x = pad + c * (cell_size + pad)
        y = header_h + pad + r * (cell_size + label_h + pad)
        d.rounded_rectangle([x, y, x + cell_size, y + cell_size + label_h],
                            radius=16, fill=(24, 31, 48, 255), outline=(48, 62, 92, 255), width=2)
        pose = compute_pose(st, ph, hydration_ratio=0.62)
        frm = render_character(size=cell_size - 16, color=color, pose=pose, accessory=accessory, supersample=3)
        sheet.alpha_composite(frm, (x + 8, y + 4))
        tw = d.textlength(label)
        d.text((x + (cell_size - tw) / 2, y + cell_size + 2), label, fill=(210, 224, 245, 255))

    for idx, (acc_id, pal_hex, label) in enumerate(acc_samples):
        x = pad + idx * (cell_size + pad)
        y = header_h + pad + 2 * (cell_size + label_h + pad)
        d.rounded_rectangle([x, y, x + cell_size, y + cell_size + label_h],
                            radius=16, fill=(24, 31, 48, 255), outline=(48, 62, 92, 255), width=2)
        pose = compute_pose("idle", 0.25, hydration_ratio=0.72)
        frm = render_character(size=cell_size - 16, color=pal_hex, pose=pose, accessory=acc_id, supersample=3)
        sheet.alpha_composite(frm, (x + 8, y + 4))
        tw = d.textlength(label)
        d.text((x + (cell_size - tw) / 2, y + cell_size + 2), label, fill=(210, 224, 245, 255))

    title = "DRIPSY 2.0  -  Procedural Animated Character Rig"
    tw = d.textlength(title)
    d.text(((W - tw) / 2, 22), title, fill=(115, 214, 255, 255))

    sheet.save(out)
    return out
