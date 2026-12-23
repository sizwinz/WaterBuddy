"""Pure-Python gentle notification sound synthesizer and cross-platform playback.

Generates soft water-droplet, crystalline chime, or warm gentle bell WAV files
with zero external dependencies and caches them inside the local cache directory.
"""
from __future__ import annotations

import math
import struct
import sys
import wave
from pathlib import Path


SAMPLE_RATE = 22050


def _write_wav(path: Path, samples: list[float]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            val = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(val * 32767 * 0.42)))
        wf.writeframes(bytes(frames))
    return path


def _synth_droplet() -> list[float]:
    dur = 0.28
    n = int(SAMPLE_RATE * dur)
    out: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Rising water plink frequency sweep
        freq = 520.0 + 780.0 * (1.0 - math.exp(-t * 16.0))
        env = math.sin(min(1.0, t / 0.012) * math.pi * 0.5) * math.exp(-t * 14.0)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        out.append(math.sin(phase) * env)
    return out


def _synth_chime() -> list[float]:
    notes = [(0.00, 659.25, 0.35), (0.11, 880.00, 0.42), (0.22, 1318.51, 0.55)]
    dur = 0.80
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for start, freq, decay_dur in notes:
        si = int(start * SAMPLE_RATE)
        for i in range(si, n):
            t = (i - si) / SAMPLE_RATE
            env = math.sin(min(1.0, t / 0.01) * math.pi * 0.5) * math.exp(-t * (4.5 / decay_dur))
            val = 0.72 * math.sin(2 * math.pi * freq * t) + 0.28 * math.sin(2 * math.pi * freq * 2 * t)
            out[i] += val * env * 0.65
    return out


def _synth_gentle() -> list[float]:
    dur = 0.55
    n = int(SAMPLE_RATE * dur)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.04) * math.pi * 0.5) * math.exp(-t * 5.2)
        val = (
            0.55 * math.sin(2 * math.pi * 523.25 * t)
            + 0.35 * math.sin(2 * math.pi * 659.25 * t)
            + 0.15 * math.sin(2 * math.pi * 783.99 * t)
        )
        out.append(val * env * 0.70)
    return out


def ensure_sound_file(cache_dir: Path, style: str = "droplet") -> Path | None:
    if style == "system":
        return None
    filename = f"waterbuddy_{style}.wav"
    target = Path(cache_dir) / filename
    if target.exists() and target.stat().st_size > 100:
        return target
    if style == "chime":
        samples = _synth_chime()
    elif style == "gentle":
        samples = _synth_gentle()
    else:
        samples = _synth_droplet()
    return _write_wav(target, samples)


def play_reminder_sound(cache_dir: Path | None, style: str = "droplet") -> bool:
    """Play a soft reminder sound asynchronously without ever crashing."""
    if sys.platform != "win32":
        return False
    try:
        import winsound

        if style != "system" and cache_dir is not None:
            wav = ensure_sound_file(cache_dir, style)
            if wav is not None and wav.exists():
                winsound.PlaySound(str(wav), winsound.SND_FILENAME | winsound.SND_ASYNC)
                return True
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
        return True
    except Exception:
        return False
