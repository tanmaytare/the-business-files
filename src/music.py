from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

import config

SUPPORTED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}


def get_background_music(duration_seconds: float, out_dir: Path) -> Path:
    """Use a user-provided royalty-free track from assets/music/, or synthesize a subtle documentary score."""
    config.ensure_dirs()
    custom_tracks = sorted(
        p for p in config.MUSIC_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_AUDIO_EXTS
    )
    if custom_tracks:
        return custom_tracks[0]

    # Synthesize a copyright-free cinematic documentary ambient bed (D minor drone + soft investigative pulse)
    sample_rate = 44100
    total_len = max(duration_seconds + 4.0, 12.0)
    n_samples = int(sample_rate * total_len)
    t = np.linspace(0.0, total_len, n_samples, endpoint=False, dtype=np.float32)

    # Deep warm D minor chord pad (D2, A2, F3, C4) with slow breathing LFO
    lfo1 = 0.55 + 0.45 * np.sin(2.0 * np.pi * 0.08 * t)
    lfo2 = 0.60 + 0.40 * np.sin(2.0 * np.pi * 0.13 * t + 1.4)

    drone = (
        0.34 * np.sin(2.0 * np.pi * 73.42 * t) * lfo1
        + 0.22 * np.sin(2.0 * np.pi * 110.00 * t) * lfo2
        + 0.14 * np.sin(2.0 * np.pi * 146.83 * t)
        + 0.09 * np.sin(2.0 * np.pi * 174.61 * t + 0.5) * lfo1
        + 0.05 * np.sin(2.0 * np.pi * 261.63 * t) * lfo2
    )

    # Subtle rhythmic low pulse (every 0.75s = ~80 BPM documentary tension)
    beat_period = 0.75
    beat_phase = np.mod(t, beat_period)
    pulse_env = np.exp(-beat_phase * 14.0)
    pulse = 0.16 * np.sin(2.0 * np.pi * 55.0 * beat_phase) * pulse_env

    # Soft filtered tick on every second beat for investigative momentum
    tick_phase = np.mod(t, beat_period * 2.0)
    tick_env = np.exp(-tick_phase * 65.0)
    rng = np.random.default_rng(42)
    noise = rng.standard_normal(n_samples).astype(np.float32)
    tick = 0.04 * noise * tick_env

    # Slight harmonic stereo width (L/R micro detune)
    left = drone + pulse + tick
    right = (
        drone * 0.96
        + 0.04 * np.sin(2.0 * np.pi * 110.35 * t) * lfo1
        + pulse
        + tick * 0.85
    )

    # Gentle fade-in (1.8s) and fade-out (2.5s)
    fade_in = np.clip(t / 1.8, 0.0, 1.0)
    fade_out = np.clip((total_len - t) / 2.5, 0.0, 1.0)
    env = fade_in * fade_out

    left = np.clip(left * env * 0.65, -0.95, 0.95)
    right = np.clip(right * env * 0.65, -0.95, 0.95)

    stereo = np.stack([left, right], axis=1)
    pcm = (stereo * 32767.0).astype(np.int16)

    wav_path = out_dir / "bg_music.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())

    return wav_path
