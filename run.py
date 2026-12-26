from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import config
from src.music import get_background_music
from src.publish import publish_all, send_telegram_message
from src.storage import load_history, record_generation, save_run_bundle
from src.topics import select_next_story
from src.video import assemble_reel
from src.visuals import generate_outro_frame, generate_scene_visuals
from src.voice import generate_voiceover


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate (and optionally publish) a daily Reel for The Business Files.")
    parser.add_argument("--slug", default=None, help="Optional curated story slug to generate for testing.")
    parser.add_argument("--no-publish", action="store_true", help="Force skip publishing even if PUBLISH_ENABLED=true.")
    parser.add_argument("--publish-latest", action="store_true", help="Publish the most recently generated video in output/latest.json.")
    parser.add_argument("--platforms", default="", help="Optional comma-separated subset: youtube_shorts,instagram_reels,facebook_reels")
    args = parser.parse_args()

    only_platforms = {p.strip() for p in args.platforms.split(",") if p.strip()} or None

    config.ensure_dirs()

    if args.publish_latest:
        latest_file = config.OUTPUT_DIR / "latest.json"
        if not latest_file.exists():
            raise RuntimeError("No output/latest.json found. Run generation first.")
        meta = json.loads(latest_file.read_text(encoding="utf-8"))
        if not config.PUBLIC_VIDEO_URL and meta.get("public_video_url"):
            config.PUBLIC_VIDEO_URL = meta["public_video_url"]
        reel_path = config.ROOT_DIR / meta["video_path"]
        story_stub = {
            "slug": meta["slug"],
            "title": meta["title"],
            "caption": meta.get("caption", ""),
            "hashtags": meta.get("hashtags", []),
        }
        pub_results = publish_all(reel_path, story_stub, only_platforms=only_platforms)
        failed = [k for k, v in pub_results.items() if v.startswith("failed")]
        if failed:
            send_telegram_message(
                f"⚠️ The Business Files ({meta.get('episode_label', '')}) publish failed on: {', '.join(failed)}\nTitle: {meta['title']}"
            )
            return 1
        if config.PUBLISH_ENABLED:
            send_telegram_message(
                f"✅ The Business Files ({meta.get('episode_label', '')}) published!\n{meta['title']}\nDuration: {meta.get('duration_seconds', 0):.1f}s"
            )
        return 0

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    history = load_history()
    matched = next((r for r in history if args.slug and r.get("slug") == args.slug), None)
    if matched and matched.get("episode_label"):
        episode_label = matched["episode_label"]
    else:
        episode_num = len(history) + 1
        episode_label = f"FILE {episode_num:03d}"

    print(f"=== {config.BRAND_NAME} | {episode_label} | {today_str} ===")

    # 1 & 2. Select unique topic & script
    story, script_source = select_next_story(force_slug=args.slug)
    slug = story["slug"]
    print(f"[1/6] Topic selected ({script_source}): {story['title']} [{story['category']}]")

    out_dir = config.OUTPUT_DIR / f"{today_str}_{slug}"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 3. Generate Hinglish voiceover + word timings
    print(f"[2/6] Generating voiceover ({config.TTS_VOICE})...")
    vo = generate_voiceover(story, out_dir)
    duration = vo["duration"]
    print(f"      Voiceover ready: {duration:.1f}s ({len(vo['words'])} timed words)")

    # 4. Collect visuals & generate documentary scene frames
    print(f"[3/6] Preparing visuals for {len(story['scenes'])} scenes...")
    scene_images, thumb_path, visual_stats = generate_scene_visuals(story, episode_label, out_dir)
    outro_image = generate_outro_frame(out_dir, episode_label)
    print(f"      Visual sources: {visual_stats} (+ branded outro)")

    # 5. Prepare background music
    print("[4/6] Preparing background music...")
    music_path = get_background_music(duration, out_dir)
    print(f"      Music track: {music_path.name}")

    # 6. Assemble finished Reel (Ken Burns + crossfades + progress bar + animated subtitles + mix)
    print("[5/6] Rendering final 1080x1920 Reel via FFmpeg...")
    reel_path, ass_path = assemble_reel(
        scene_images=scene_images,
        scene_timings=vo["scene_timings"],
        voiceover_path=vo["audio_path"],
        music_path=music_path,
        words=vo["words"],
        total_duration=duration,
        out_dir=out_dir,
        outro_image=outro_image,
    )
    size_mb = reel_path.stat().st_size / (1024 * 1024)
    print(f"      Video created: {reel_path} ({size_mb:.2f} MB)")

    # 7 & 9. Save script, caption, metadata & history entry
    metadata = {
        "episode_label": episode_label,
        "date": today_str,
        "slug": slug,
        "title": story["title"],
        "category": story["category"],
        "caption": story.get("caption", ""),
        "hashtags": story.get("hashtags", []),
        "script_source": script_source,
        "visual_sources": visual_stats,
        "voice": vo.get("provider", config.TTS_VOICE),
        "duration_seconds": round(duration, 2),
        "video_path": str(reel_path.relative_to(config.ROOT_DIR)),
        "thumbnail_path": str(thumb_path.relative_to(config.ROOT_DIR)),
        "script_path": str((out_dir / "script.md").relative_to(config.ROOT_DIR)),
        "caption_path": str((out_dir / "caption.txt").relative_to(config.ROOT_DIR)),
        "subtitles_path": str(ass_path.relative_to(config.ROOT_DIR)),
        "file_size_mb": round(size_mb, 2),
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    save_run_bundle(out_dir, story, metadata)

    # Save latest path pointer for GitHub Actions release/artifact steps
    (config.OUTPUT_DIR / "latest.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    if not args.slug:
        record_generation(
            {
                **metadata,
                "publishing": {},
            }
        )
    else:
        # Still record forced run only if slug isn't already recorded
        existing = {r.get("slug") for r in load_history()}
        if slug not in existing:
            record_generation({**metadata, "publishing": {}})

    # 8 & 10. Optional publishing & logging
    if args.no_publish:
        print("[6/6] Skipping publishing (--no-publish flag set).")
    else:
        print("[6/6] Running publishing step...")
        pub_results = publish_all(reel_path, story)
        failed = [k for k, v in pub_results.items() if v.startswith("failed")]
        if failed:
            send_telegram_message(
                f"⚠️ The Business Files ({episode_label}) publish failed on: {', '.join(failed)}\nTitle: {story['title']}"
            )
        elif config.PUBLISH_ENABLED:
            send_telegram_message(
                f"✅ The Business Files ({episode_label}) published!\n{story['title']}\nDuration: {duration:.1f}s"
            )

    print("=== DONE ===")
    print(f"Reel:      {reel_path}")
    print(f"Script:    {out_dir / 'script.md'}")
    print(f"Caption:   {out_dir / 'caption.txt'}")
    print(f"Thumbnail: {thumb_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
