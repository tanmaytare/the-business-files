from __future__ import annotations

import asyncio
import base64
from pathlib import Path
from typing import Any

import edge_tts
import requests

import config


def _alignment_to_words(alignment: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert ElevenLabs character-level alignment arrays into word-level timestamps."""
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []
    n = min(len(chars), len(starts), len(ends))
    if n == 0:
        return []

    words: list[dict[str, Any]] = []
    cur_chars: list[str] = []
    w_start: float | None = None
    w_end: float = 0.0

    for i in range(n):
        ch = chars[i]
        if ch.isspace():
            if cur_chars and w_start is not None:
                token = "".join(cur_chars).strip()
                if token:
                    words.append({"text": token, "start": w_start, "end": w_end})
                cur_chars = []
                w_start = None
        else:
            if w_start is None:
                w_start = float(starts[i])
            w_end = float(ends[i])
            cur_chars.append(ch)

    if cur_chars and w_start is not None:
        token = "".join(cur_chars).strip()
        if token:
            words.append({"text": token, "start": w_start, "end": w_end})

    return words


def _synthesize_elevenlabs(
    text: str,
    audio_path: Path,
    voice_id: str,
    model_id: str,
) -> list[dict[str, Any]]:
    """Generate Hinglish narration via ElevenLabs with exact character->word timestamps."""
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"
    resp = requests.post(
        url,
        headers={
            "xi-api-key": config.ELEVENLABS_API_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        params={"output_format": "mp3_44100_128"},
        json={
            "text": text,
            "model_id": model_id,
            "voice_settings": {
                "stability": 0.45,
                "similarity_boost": 0.78,
                "style": 0.25,
                "use_speaker_boost": True,
            },
        },
        timeout=90,
    )
    if not resp.ok:
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
    payload = resp.json()

    audio_b64 = payload.get("audio_base64")
    if not audio_b64:
        raise RuntimeError("ElevenLabs response missing audio_base64.")
    audio_path.write_bytes(base64.b64decode(audio_b64))

    alignment = payload.get("alignment") or payload.get("normalized_alignment") or {}
    return _alignment_to_words(alignment)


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
    words: list[dict[str, Any]] = []
    used_provider = "edge-tts"

    # Use ElevenLabs only when explicitly enabled via USE_ELEVENLABS=true
    if config.USE_ELEVENLABS and config.ELEVENLABS_API_KEY:
        try:
            print(f"      Using ElevenLabs voice {config.ELEVENLABS_VOICE_ID} ({config.ELEVENLABS_MODEL_ID})")
            words = _synthesize_elevenlabs(
                text=full_text,
                audio_path=audio_path,
                voice_id=config.ELEVENLABS_VOICE_ID,
                model_id=config.ELEVENLABS_MODEL_ID,
            )
            used_provider = f"elevenlabs:{config.ELEVENLABS_VOICE_ID}"
        except Exception as exc:
            print(f"[voice] ElevenLabs failed ({exc}); falling back to edge-tts ({config.TTS_VOICE}).")

    if used_provider == "edge-tts":
        last_err: Exception | None = None
        for attempt in range(1, 4):
            try:
                words = asyncio.run(
                    _synthesize_edge_tts(
                        text=full_text,
                        audio_path=audio_path,
                        voice=config.TTS_VOICE,
                        rate=config.TTS_RATE,
                        volume=config.TTS_VOLUME,
                    )
                )
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                print(f"[voice] edge-tts attempt {attempt}/3 failed: {exc}")
                if attempt < 3:
                    import time

                    time.sleep(3 * attempt)
        if last_err is not None:
            raise last_err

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
        "provider": used_provider,
    }
