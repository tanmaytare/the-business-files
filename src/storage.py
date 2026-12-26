from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import config

CSV_FIELDS = [
    "timestamp_utc",
    "slug",
    "title",
    "platform",
    "status",
    "post_id_or_url",
    "error",
]


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")[:60] or "story"


def load_history() -> list[dict[str, Any]]:
    config.ensure_dirs()
    if not config.HISTORY_FILE.exists():
        return []
    try:
        data = json.loads(config.HISTORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_history(records: list[dict[str, Any]]) -> None:
    config.ensure_dirs()
    config.HISTORY_FILE.write_text(
        json.dumps(records, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def used_slugs(records: list[dict[str, Any]] | None = None) -> set[str]:
    records = load_history() if records is None else records
    return {r.get("slug", "") for r in records if r.get("slug")}


def used_titles(records: list[dict[str, Any]] | None = None) -> list[str]:
    records = load_history() if records is None else records
    return [r.get("title", "") for r in records if r.get("title")]


def next_niche_category(records: list[dict[str, Any]] | None = None) -> str:
    records = load_history() if records is None else records
    idx = len(records) % len(config.NICHE_CATEGORIES)
    return config.NICHE_CATEGORIES[idx]


def record_generation(entry: dict[str, Any]) -> None:
    records = load_history()
    records.append(entry)
    save_history(records)


def update_publish_result(
    slug: str,
    title: str,
    platform: str,
    status: str,
    post_id_or_url: str = "",
    error: str = "",
) -> None:
    """Update both history.json and flat publish_log.csv for easy tracking."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # 1) Update history.json
    records = load_history()
    for rec in reversed(records):
        if rec.get("slug") == slug:
            pub = rec.setdefault("publishing", {})
            pub[platform] = {
                "status": status,
                "post_id_or_url": post_id_or_url,
                "error": error,
                "updated_at": now,
            }
            break
    save_history(records)

    # 2) Append to CSV ledger
    config.ensure_dirs()
    exists = config.PUBLISH_LOG_CSV.exists() and config.PUBLISH_LOG_CSV.stat().st_size > 0
    with config.PUBLISH_LOG_CSV.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow(
            {
                "timestamp_utc": now,
                "slug": slug,
                "title": title,
                "platform": platform,
                "status": status,
                "post_id_or_url": post_id_or_url,
                "error": error,
            }
        )


def save_run_bundle(out_dir: Path, story: dict[str, Any], metadata: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # Script in readable Markdown
    lines = [
        f"# {story['title']}",
        "",
        f"**Category:** {story['category']}",
        f"**Episode ID:** {metadata.get('episode_label', 'FILE 001')}",
        f"**Date:** {metadata.get('date', '')}",
        f"**Estimated Duration:** {metadata.get('duration_seconds', 0):.1f}s",
        "",
        "## Hook",
        story["hook"],
        "",
        "## Scene-by-Scene Script",
    ]
    for i, sc in enumerate(story["scenes"], start=1):
        lines.append(f"### Scene {i}: {sc['headline']}")
        if sc.get("stat"):
            lines.append(f"- **Stat Callout:** `{sc['stat']}`")
        lines.append(f"- **Visual Query:** {sc.get('visual_query', '')}")
        lines.append(f"- **Narration:** {sc['narration']}")
        lines.append("")

    if story.get("sources"):
        lines.append("## Sources / Fact Notes")
        for s in story["sources"]:
            lines.append(f"- {s}")
        lines.append("")

    (out_dir / "script.md").write_text("\n".join(lines), encoding="utf-8")

    # Caption & Hashtags (includes brand-deal DM CTA)
    hashtags = " ".join(story.get("hashtags", []))
    parts = [p for p in (story["caption"].strip(), config.CAPTION_CTA, hashtags) if p]
    caption_text = "\n\n".join(parts) + "\n"
    (out_dir / "caption.txt").write_text(caption_text, encoding="utf-8")

    # Metadata JSON
    (out_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
