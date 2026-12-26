from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import config


def _run_ffmpeg(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    ffmpeg = config.get_ffmpeg_exe()
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", *args]
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({' '.join(cmd[:6])}...):\n{proc.stderr}")
    return proc


def probe_audio_duration(audio_path: Path) -> float:
    """Measure media duration using `ffmpeg -i` stderr (no ffprobe binary required)."""
    ffmpeg = config.get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(audio_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not match:
        raise RuntimeError(f"Could not determine audio duration for {audio_path}")
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _fmt_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        cs -= 100
        secs += 1
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


def _escape_ass(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def build_ass_subtitles(words: list[dict[str, Any]], ass_path: Path) -> Path:
    """Generate kinetic animated ASS subtitles with active-word gold highlighting."""
    font_name = config.get_ass_font_name()
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {config.VIDEO_WIDTH}
PlayResY: {config.VIDEO_HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},62,&H00FFFFFF,&H00{config.ACCENT_GOLD_HEX},&H00090D14,&HB8090D14,-1,0,0,0,100,100,1.2,0,1,5,2,2,88,88,360,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    # Group into punchy 3-4 word documentary caption beats with zero overlap between beats
    chunk_size = 4
    chunks = [words[i : i + chunk_size] for i in range(0, len(words), chunk_size) if words[i : i + chunk_size]]
    lines: list[str] = []
    for c_idx, chunk in enumerate(chunks):
        next_chunk_start = chunks[c_idx + 1][0]["start"] if c_idx + 1 < len(chunks) else None
        for active_idx, active_word in enumerate(chunk):
            start_t = active_word["start"]
            if active_idx < len(chunk) - 1:
                end_t = max(chunk[active_idx + 1]["start"], start_t + 0.04)
            else:
                raw_end = max(active_word["end"] + 0.04, start_t + 0.10)
                end_t = min(raw_end, next_chunk_start - 0.01) if next_chunk_start is not None else raw_end
            if end_t <= start_t:
                continue

            styled_parts: list[str] = []
            for j, wobj in enumerate(chunk):
                tok = _escape_ass(wobj["text"]).upper()
                if j == active_idx:
                    styled_parts.append(
                        f"{{\\c&H00{config.ACCENT_GOLD_HEX}&\\fscx108\\fscy108}}{tok}{{\\r}}"
                    )
                else:
                    styled_parts.append(tok)

            text_line = " ".join(styled_parts)
            lines.append(
                f"Dialogue: 0,{_fmt_ass_time(start_t)},{_fmt_ass_time(end_t)},Default,,0,0,0,,{text_line}"
            )

    ass_path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return ass_path


def _render_scene_clip(
    image_path: Path,
    duration: float,
    scene_idx: int,
    out_clip: Path,
) -> Path:
    """Create a smooth Ken Burns motion clip (30 fps, 1080x1920) from a scene frame."""
    fps = config.VIDEO_FPS
    frames = max(int(round(duration * fps)), fps)
    w, h = config.VIDEO_WIDTH, config.VIDEO_HEIGHT

    # Alternate zoom-in / zoom-out subtly so every cut feels alive
    if scene_idx % 2 == 0:
        z_expr = f"1.0+0.06*(on/{frames})"
    else:
        z_expr = f"1.06-0.06*(on/{frames})"

    vf = (
        f"scale={w * 2}:{h * 2}:flags=lanczos,"
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={w}x{h}:fps={fps},"
        f"format=yuv420p"
    )

    _run_ffmpeg(
        [
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-vf",
            vf,
            "-t",
            f"{duration:.3f}",
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(out_clip),
        ]
    )
    return out_clip


def assemble_reel(
    scene_images: list[Path],
    scene_timings: list[dict[str, float]],
    voiceover_path: Path,
    music_path: Path,
    words: list[dict[str, Any]],
    total_duration: float,
    out_dir: Path,
    outro_image: Path | None = None,
) -> tuple[Path, Path]:
    """Assemble full 9:16 documentary Reel with crossfades, branded outro, progress bar, animated subtitles, and mixed audio."""
    clips_dir = out_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    fade = config.CROSSFADE_SECONDS
    clip_paths: list[Path] = []
    clip_durations: list[float] = []

    for i, (img, timing) in enumerate(zip(scene_images, scene_timings)):
        # Extend each clip to overlap cleanly across crossfade into next scene/outro
        has_next = (i < len(scene_images) - 1) or (outro_image is not None)
        extra = fade if has_next else 0.35
        dur = max(timing["duration"] + extra, 1.8)
        clip_path = clips_dir / f"clip_{i + 1:02d}.mp4"
        _render_scene_clip(img, dur, i, clip_path)
        clip_paths.append(clip_path)
        clip_durations.append(dur)

    outro_extra = 0.0
    if outro_image is not None and outro_image.exists():
        outro_dur = config.OUTRO_SECONDS
        outro_clip = clips_dir / "clip_outro.mp4"
        _render_scene_clip(outro_image, outro_dur, len(clip_paths), outro_clip)
        clip_paths.append(outro_clip)
        clip_durations.append(outro_dur)
        outro_extra = outro_dur - 0.15

    # Concatenate clips with smooth fade transitions via xfade
    stitched_path = clips_dir / "stitched.mp4"
    inputs: list[str] = []
    for cp in clip_paths:
        inputs.extend(["-i", str(cp)])

    if len(clip_paths) == 1:
        stitched_path = clip_paths[0]
    else:
        filter_parts: list[str] = []
        running_len = clip_durations[0]
        last_label = "[0:v]"
        for i in range(1, len(clip_paths)):
            offset = max(0.1, running_len - fade)
            out_label = f"[v{i}]"
            filter_parts.append(
                f"{last_label}[{i}:v]xfade=transition=fade:duration={fade:.2f}:offset={offset:.3f}{out_label}"
            )
            running_len = offset + clip_durations[i]
            last_label = out_label

        _run_ffmpeg(
            [
                *inputs,
                "-filter_complex",
                ";".join(filter_parts),
                "-map",
                last_label,
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
                "-an",
                str(stitched_path),
            ]
        )

    # Build kinetic ASS subtitles inside out_dir (relative filename avoids Windows drive-letter escaping)
    ass_path = out_dir / "subtitles.ass"
    build_ass_subtitles(words, ass_path)

    final_duration = total_duration + (outro_extra if outro_extra > 0 else 0.35)
    reel_path = out_dir / "reel.mp4"

    # Combine:
    # 1) Animated top golden progress bar (slides left -> right smoothly across full duration)
    # 2) Burned-in animated kinetic ASS subtitles
    # 3) Voiceover (padded through outro silence) + background music (ducked to ~13%, stays through outro & fades out)
    fade_out_start = max(final_duration - 2.2, 0.5)
    filter_complex = (
        f"color=c=0xF5B942:s={config.VIDEO_WIDTH}x10:r={config.VIDEO_FPS}:d={final_duration:.2f}[bar];"
        f"[0:v][bar]overlay=x='-W+W*t/{final_duration:.2f}':y=0:shortest=1,"
        f"ass=subtitles.ass[vout];"
        f"[1:a]loudnorm=I=-15:TP=-1.5:LRA=9,apad=whole_dur={final_duration:.2f}[vo];"
        f"[2:a]volume=0.14,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_start:.2f}:d=2.2[bg];"
        f"[vo][bg]amix=inputs=2:duration=longest:dropout_transition=2:normalize=0[aout]"
    )

    _run_ffmpeg(
        [
            "-i",
            str(stitched_path),
            "-i",
            str(voiceover_path),
            "-stream_loop",
            "-1",
            "-i",
            str(music_path),
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-t",
            f"{final_duration:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            "reel.mp4",
        ],
        cwd=out_dir,
    )
    return reel_path, ass_path
