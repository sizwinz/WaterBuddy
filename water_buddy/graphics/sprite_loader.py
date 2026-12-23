"""Custom sprite / GIF loader with graceful fallback to procedural Dripsy 2.0.

Provides:
  - Per-state folder inspection & validation reports for the Control Center
  - Preservation of GIF per-frame durations
  - Smooth RGBA output for Qt overlays (and optional binary alpha for Tkinter)
  - Background threaded loading helper so large GIF packs never freeze the UI
"""
from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageSequence

from water_buddy.graphics import character

logger = logging.getLogger("water_buddy")

try:
    RESAMPLE_METHOD = Image.Resampling.LANCZOS
except AttributeError:  # pragma: no cover - Pillow < 9.1
    RESAMPLE_METHOD = Image.LANCZOS

CORE_STATES: tuple[str, ...] = ("in", "out", "idle", "happy", "sleepy", "reminder")
ALL_STATES: tuple[str, ...] = character.ANIMATION_STATES
VALID_EXTENSIONS: tuple[str, ...] = (".png", ".gif", ".jpg", ".jpeg", ".webp", ".bmp")


@dataclass(frozen=True)
class StateReport:
    state: str
    found: bool
    frame_count: int
    valid_files: tuple[str, ...] = ()
    invalid_files: tuple[str, ...] = ()
    fallback_used: bool = False
    warning: str | None = None


@dataclass(frozen=True)
class SpritePackReport:
    directory: str
    exists: bool
    states: dict[str, StateReport] = field(default_factory=dict)

    @property
    def warnings(self) -> list[str]:
        return [rep.warning for rep in self.states.values() if rep.warning]

    @property
    def fallback_states(self) -> list[str]:
        return [st for st, rep in self.states.items() if rep.fallback_used]


@dataclass
class AnimationBank:
    frames: dict[str, list[Image.Image]]
    durations_ms: dict[str, list[int]]
    source: str
    report: SpritePackReport | None = None


def resolve_custom_sprites_path(custom_path: str | None) -> Path:
    raw = str(custom_path or "assets/custom").strip()
    path = Path(raw)
    if path.is_absolute():
        return path
    project_root = Path(__file__).resolve().parents[2]
    return project_root / path


def resize_to_square(img: Image.Image, target_size: int, binary_alpha: bool = True) -> Image.Image:
    """Resize `img` to target_size x target_size preserving aspect ratio with transparency padding.

    When `binary_alpha=True` (default, kept for Tkinter `-transparentcolor` keying), semi-transparent
    pixels are thresholded to prevent magenta fringe artifacts. Set `binary_alpha=False` for Qt's
    true 32-bit RGBA translucent overlay to preserve silky anti-aliased edges.
    """
    target_size = max(16, int(target_size))
    rgba = img.convert("RGBA")
    w, h = rgba.size
    if w == 0 or h == 0:
        return Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))

    if w == h:
        canvas = rgba.resize((target_size, target_size), RESAMPLE_METHOD)
    else:
        scale = min(target_size / w, target_size / h)
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))
        resized = rgba.resize((new_w, new_h), RESAMPLE_METHOD)
        canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
        canvas.alpha_composite(resized, ((target_size - new_w) // 2, (target_size - new_h) // 2))

    if binary_alpha:
        r, g, b, a = canvas.split()
        a = a.point(lambda x: 255 if x > 128 else 0)
        return Image.merge("RGBA", (r, g, b, a))
    return canvas


def inspect_custom_sprites(custom_path: str | Path | None) -> SpritePackReport:
    """Inspect a custom sprites directory without decoding full pixel buffers."""
    resolved = resolve_custom_sprites_path(str(custom_path) if custom_path is not None else None)
    if not resolved.exists() or not resolved.is_dir():
        states = {
            st: StateReport(
                state=st,
                found=False,
                frame_count=0,
                fallback_used=True,
                warning=f"Directory not found; '{st}' will use Dripsy 2.0 fallback.",
            )
            for st in CORE_STATES
        }
        return SpritePackReport(directory=str(resolved), exists=False, states=states)

    reports: dict[str, StateReport] = {}
    for st in CORE_STATES:
        state_dir = resolved / st
        if not state_dir.is_dir():
            reports[st] = StateReport(
                state=st,
                found=False,
                frame_count=0,
                fallback_used=True,
                warning=f"Missing '{st}/' folder; using fallback.",
            )
            continue

        valid: list[str] = []
        invalid: list[str] = []
        total_frames = 0
        for filename in sorted(os.listdir(state_dir)):
            ext = os.path.splitext(filename)[1].lower()
            if ext not in VALID_EXTENSIONS:
                continue
            filepath = state_dir / filename
            try:
                with Image.open(filepath) as img:
                    n = getattr(img, "n_frames", 1) if ext == ".gif" else 1
                    total_frames += max(1, int(n))
                    valid.append(filename)
            except Exception:
                invalid.append(filename)

        warning = None
        fallback = total_frames == 0
        if invalid:
            warning = f"Skipped {len(invalid)} unreadable file(s) in '{st}/': {', '.join(invalid[:3])}"
        elif fallback:
            warning = f"No valid sprites in '{st}/'; using fallback."

        reports[st] = StateReport(
            state=st,
            found=True,
            frame_count=total_frames,
            valid_files=tuple(valid),
            invalid_files=tuple(invalid),
            fallback_used=fallback,
            warning=warning,
        )

    return SpritePackReport(directory=str(resolved), exists=True, states=reports)


def _default_duration_ms(state: str) -> int:
    fps = character.STATE_FPS.get(state, 15)
    return max(25, int(round(1000.0 / max(1, fps))))


def _clamp_gif_duration(raw: Any, fallback_ms: int) -> int:
    try:
        ms = int(raw)
    except (TypeError, ValueError):
        return fallback_ms
    if ms <= 0:
        return fallback_ms
    return max(25, min(250, ms))


def load_animation_bank(
    cfg: dict[str, Any],
    size: int = 140,
    binary_alpha: bool = False,
    hydration_ratio: float = 0.55,
) -> AnimationBank:
    """Load full animation frames, per-frame durations, and diagnostics report."""
    color = cfg.get("character_color", "#4CC3F7")
    accessory = cfg.get("character_accessory", "leaf")
    default_frames = character.generate_animation_frames(
        color=color,
        size=size,
        accessory=accessory,
        hydration_ratio=hydration_ratio,
        supersample=2,
    )
    frames: dict[str, list[Image.Image]] = {
        st: list(default_frames.get(st, [])) for st in ALL_STATES
    }
    durations: dict[str, list[int]] = {
        st: [_default_duration_ms(st)] * len(frames[st]) for st in ALL_STATES
    }

    if cfg.get("character_source") != "custom":
        return AnimationBank(frames=frames, durations_ms=durations, source="default", report=None)

    resolved = resolve_custom_sprites_path(cfg.get("custom_sprites_path", "assets/custom"))
    if not resolved.exists() or not resolved.is_dir():
        report = inspect_custom_sprites(resolved)
        logger.warning("Custom sprites directory does not exist: %s. Falling back to Dripsy 2.0.", resolved)
        return AnimationBank(frames=frames, durations_ms=durations, source="default_fallback", report=report)

    state_reports: dict[str, StateReport] = {}
    loaded_in = False
    loaded_out = False

    for state in CORE_STATES:
        state_dir = resolved / state
        if not state_dir.is_dir():
            state_reports[state] = StateReport(
                state=state, found=False, frame_count=0, fallback_used=True,
                warning=f"Missing '{state}/' folder; using Dripsy 2.0 fallback.",
            )
            continue

        state_frames: list[Image.Image] = []
        state_durations: list[int] = []
        valid_files: list[str] = []
        invalid_files: list[str] = []
        default_ms = _default_duration_ms(state)

        for filename in sorted(os.listdir(state_dir)):
            ext = os.path.splitext(filename)[1].lower()
            if ext not in VALID_EXTENSIONS:
                continue
            filepath = state_dir / filename
            try:
                with Image.open(filepath) as img:
                    if ext == ".gif" and getattr(img, "is_animated", False):
                        for frame in ImageSequence.Iterator(img):
                            state_frames.append(resize_to_square(frame, size, binary_alpha=binary_alpha))
                            state_durations.append(_clamp_gif_duration(frame.info.get("duration"), default_ms))
                    else:
                        state_frames.append(resize_to_square(img, size, binary_alpha=binary_alpha))
                        state_durations.append(default_ms)
                    valid_files.append(filename)
            except Exception as exc:
                invalid_files.append(filename)
                logger.warning("Failed to load custom sprite %s: %s", filepath, exc)

        warning = None
        fallback = not state_frames
        if invalid_files:
            warning = f"Skipped {len(invalid_files)} unreadable file(s) in '{state}/'."
        elif fallback:
            warning = f"No valid sprites in '{state}/'; using Dripsy 2.0 fallback."

        if state_frames:
            frames[state] = state_frames
            durations[state] = state_durations
            if state == "in":
                loaded_in = True
            elif state == "out":
                loaded_out = True

        state_reports[state] = StateReport(
            state=state,
            found=True,
            frame_count=len(state_frames),
            valid_files=tuple(valid_files),
            invalid_files=tuple(invalid_files),
            fallback_used=fallback,
            warning=warning,
        )

    # Reverse 'in' for 'out' if user provided 'in' without 'out'
    if loaded_in and not loaded_out:
        frames["out"] = list(reversed(frames["in"]))
        durations["out"] = list(reversed(durations["in"]))

    # Map extra Dripsy 2.0 states smoothly to custom happy/reminder sprites when custom pack is active
    if "happy" in frames and state_reports.get("happy") and not state_reports["happy"].fallback_used:
        frames["drink"] = frames["happy"]
        durations["drink"] = durations["happy"]
        frames["goal_reached"] = frames["happy"]
        durations["goal_reached"] = durations["happy"]

    report = SpritePackReport(directory=str(resolved), exists=True, states=state_reports)
    return AnimationBank(frames=frames, durations_ms=durations, source="custom", report=report)


def load_animation_frames(cfg: dict[str, Any], size: int = 140) -> dict[str, list[Image.Image]]:
    """Backwards-compatible loader returning dict[state, list[PIL.Image.Image]]."""
    bank = load_animation_bank(cfg, size=size, binary_alpha=True)
    return bank.frames


def load_animation_bank_async(
    cfg: dict[str, Any],
    size: int,
    on_done: Callable[[AnimationBank], None],
    binary_alpha: bool = False,
    hydration_ratio: float = 0.55,
) -> threading.Thread:
    """Load animations on a daemon thread and invoke `on_done(bank)` when finished."""
    def _worker() -> None:
        bank = load_animation_bank(cfg, size=size, binary_alpha=binary_alpha, hydration_ratio=hydration_ratio)
        on_done(bank)

    thread = threading.Thread(target=_worker, name="WaterBuddySpriteLoader", daemon=True)
    thread.start()
    return thread
