from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import edge_tts

import config


async def _synthesize_edge_tts(
    text: str,
    audio_path: Path,
    voice: str,
    rate: str,
    volume: str,
) -> list[dict[str, Any]]:
    """Generate neural speech MP3 and capture word-level timing boundaries."""
    # edge-tts >= 7 uses boundary="WordBoundary"; handle older versions cleanly.
    try:
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            volume=volume,
            boundary="WordBoundary",
        )
    except TypeError:
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            volume=volume,
        )

    words: list[dict[str, Any]] = []
    audio_chunks = bytearray()

    async for chunk in communicate.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_chunks.extend(chunk["data"])
        elif ctype in ("WordBoundary", "SentenceBoundary"):
            start_s = chunk["offset"] / 10_000_000.0
            dur_s = chunk["duration"] / 10_000_000.0
            token = chunk.get("text", "").strip()
            if token:
                if ctype == "WordBoundary":
                    words.append({"text": token, "start": start_s, "end": start_s + dur_s})
                else:
                    # Distribute sentence duration across its words proportionally
                    parts = token.split()
                    if parts:
                        total_chars = sum(len(p) for p in parts) or 1
                        cur = start_s
                        for p in parts:
                            pdur = dur_s * (len(p) / total_chars)
                            words.append({"text": p, "start": cur, "end": cur + pdur})
                            cur += pdur

    if not audio_chunks:
        raise RuntimeError("TTS produced empty audio output.")

    audio_path.write_bytes(bytes(audio_chunks))
    return words


def _proportional_scene_timings(
    scenes: list[dict[str, Any]],
    total_duration: float,
) -> list[dict[str, float]]:
    weights = [max(len(s["narration"].split()), 1) for s in scenes]
    total_w = sum(weights)
    timings: list[dict[str, float]] = []
    cursor = 0.0
    for i, w in enumerate(weights):
        dur = total_duration * (w / total_w)
        end = total_duration if i == len(weights) - 1 else cursor + dur
        timings.append({"start": cursor, "end": end, "duration": max(end - cursor, 1.5)})
        cursor = end
    return timings


def map_words_to_scenes(
    scenes: list[dict[str, Any]],
    words: list[dict[str, Any]],
    total_duration: float,
) -> list[dict[str, float]]:
    """Map word timestamps back onto each scene for frame-accurate visual cuts."""
    if not words:
        return _proportional_scene_timings(scenes, total_duration)

    scene_word_counts = [len(s["narration"].split()) for s in scenes]
    total_expected = sum(scene_word_counts)
    if total_expected <= 0:
        return _proportional_scene_timings(scenes, total_duration)

    timings: list[dict[str, float]] = []
    idx = 0
    for s_i, count in enumerate(scene_word_counts):
        start_idx = min(idx, len(words) - 1)
        if s_i == len(scene_word_counts) - 1:
            end_s = total_duration
            start_s = 0.0 if s_i == 0 else timings[-1]["end"]
        else:
            # Estimate proportional word index to stay resilient to hyphen/number splits
            approx_end_idx = round((idx + count) * (len(words) / total_expected)) - 1
            end_idx = max(start_idx, min(approx_end_idx, len(words) - 1))
            start_s = 0.0 if s_i == 0 else timings[-1]["end"]
            end_s = words[end_idx]["end"] + 0.12
            end_s = min(max(end_s, start_s + 2.0), total_duration - 1.5)
        timings.append({"start": start_s, "end": end_s, "duration": max(end_s - start_s, 1.5)})
        idx += count

    return timings


def generate_voiceover(
    story: dict[str, Any],
    out_dir: Path,
) -> dict[str, Any]:
    """Generate full Hinglish narration MP3 and return word + scene timings."""
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_path = out_dir / "voiceover.mp3"

    full_text = "  ".join(s["narration"].strip() for s in story["scenes"])

    words = asyncio.run(
        _synthesize_edge_tts(
            text=full_text,
            audio_path=audio_path,
            voice=config.TTS_VOICE,
            rate=config.TTS_RATE,
            volume=config.TTS_VOLUME,
        )
    )

    # Probe exact duration via ffmpeg stderr (no ffprobe dependency needed)
    from src.video import probe_audio_duration

    duration = probe_audio_duration(audio_path)

    # If word boundaries were empty, build smooth estimated word timings for subtitles
    if not words:
        tokens = full_text.split()
        total_chars = sum(len(t) for t in tokens) or 1
        cur = 0.15
        usable = max(duration - 0.3, 1.0)
        for tok in tokens:
            tdur = usable * (len(tok) / total_chars)
            words.append({"text": tok, "start": cur, "end": cur + tdur})
            cur += tdur

    scene_timings = map_words_to_scenes(story["scenes"], words, duration)
    return {
        "audio_path": audio_path,
        "duration": duration,
        "words": words,
        "scene_timings": scene_timings,
        "full_text": full_text,
    }
