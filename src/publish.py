from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import requests

import config
from src.storage import update_publish_result


def send_telegram_message(text: str) -> None:
    """Optional notification helper (silent no-op if Telegram secrets aren't set)."""
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": config.TELEGRAM_CHAT_ID,
                "text": text,
                "disable_web_page_preview": True,
            },
            timeout=15,
        )
    except Exception as exc:
        print(f"[notify] Telegram alert failed: {exc}")


def _format_caption(story: dict[str, Any]) -> str:
    """Build final caption with the brand-deal DM CTA and hashtags."""
    base = (story.get("caption") or "").strip()
    cta = config.CAPTION_CTA
    hashtags = " ".join(story.get("hashtags", [])).strip()
    parts = [p for p in (base, cta, hashtags) if p]
    return "\n\n".join(parts)


def publish_youtube_shorts(video_path: Path, story: dict[str, Any]) -> str:
    """Upload MP4 to YouTube Shorts via YouTube Data API v3 using OAuth2 refresh token."""
    if not all([config.YOUTUBE_CLIENT_ID, config.YOUTUBE_CLIENT_SECRET, config.YOUTUBE_REFRESH_TOKEN]):
        raise RuntimeError("Missing YouTube OAuth secrets (YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN).")

    # 1) Exchange refresh token for short-lived access token
    token_resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": config.YOUTUBE_CLIENT_ID,
            "client_secret": config.YOUTUBE_CLIENT_SECRET,
            "refresh_token": config.YOUTUBE_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    _check_resp(token_resp, "YouTube token")
    access_token = token_resp.json()["access_token"]

    title = f"{story['title']} #Shorts"[:100]
    description = _format_caption(story)

    # 2) Initiate resumable upload
    init_resp = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(video_path.stat().st_size),
        },
        json={
            "snippet": {
                "title": title,
                "description": description,
                "categoryId": "25",  # News & Politics / Business documentary
                "tags": [h.lstrip("#") for h in story.get("hashtags", [])][:15],
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
        },
        timeout=30,
    )
    init_resp.raise_for_status()
    upload_url = init_resp.headers["Location"]

    # 3) Upload video bytes
    with video_path.open("rb") as f:
        up_resp = requests.put(
            upload_url,
            headers={"Content-Type": "video/mp4"},
            data=f,
            timeout=300,
        )
    up_resp.raise_for_status()
    video_id = up_resp.json()["id"]
    return f"https://youtube.com/shorts/{video_id}"


def publish_instagram_reels(public_video_url: str, story: dict[str, Any]) -> str:
    """Publish a Reel via Meta Graph API (requires a publicly accessible HTTPS MP4 URL)."""
    if not all([config.META_ACCESS_TOKEN, config.INSTAGRAM_ACCOUNT_ID, public_video_url]):
        raise RuntimeError(
            "Missing Instagram secrets (META_ACCESS_TOKEN, INSTAGRAM_ACCOUNT_ID, PUBLIC_VIDEO_URL)."
        )

    caption = _format_caption(story)
    base = f"https://graph.facebook.com/v27.0/{config.INSTAGRAM_ACCOUNT_ID}"

    # 1) Create REELS media container
    c_resp = requests.post(
        f"{base}/media",
        data={
            "media_type": "REELS",
            "video_url": public_video_url,
            "caption": caption,
            "share_to_feed": "true",
            "access_token": config.META_ACCESS_TOKEN,
        },
        timeout=60,
    )
    c_resp.raise_for_status()
    creation_id = c_resp.json()["id"]

    # 2) Poll container status until FINISHED
    for _ in range(24):
        st_resp = requests.get(
            f"https://graph.facebook.com/v27.0/{creation_id}",
            params={"fields": "status_code", "access_token": config.META_ACCESS_TOKEN},
            timeout=30,
        )
        st_resp.raise_for_status()
        status = st_resp.json().get("status_code")
        if status == "FINISHED":
            break
        if status == "ERROR":
            raise RuntimeError(f"Instagram container processing failed: {st_resp.text}")
        time.sleep(5)

    # 3) Publish container
    p_resp = requests.post(
        f"{base}/media_publish",
        data={"creation_id": creation_id, "access_token": config.META_ACCESS_TOKEN},
        timeout=60,
    )
    p_resp.raise_for_status()
    return p_resp.json()["id"]


def _check_resp(resp: requests.Response, label: str) -> None:
    if not resp.ok:
        raise RuntimeError(f"{label} HTTP {resp.status_code}: {resp.text[:400]}")


def _resolve_page_access_token(token: str, page_id: str) -> str:
    """If token is a User token, exchange it via /me/accounts for the matching Page token."""
    try:
        r = requests.get(
            "https://graph.facebook.com/v27.0/me/accounts",
            params={"fields": "id,access_token", "access_token": token},
            timeout=20,
        )
        if r.ok:
            for page in r.json().get("data", []):
                if str(page.get("id")) == str(page_id) and page.get("access_token"):
                    return page["access_token"]
    except Exception:
        pass
    return token


def publish_facebook_reels(video_path: Path, story: dict[str, Any]) -> str:
    """Publish a Reel to a Facebook Page via Meta Graph API using direct binary upload + status check."""
    if not all([config.META_ACCESS_TOKEN, config.FACEBOOK_PAGE_ID]):
        raise RuntimeError(
            "Missing Facebook secrets (META_ACCESS_TOKEN, FACEBOOK_PAGE_ID)."
        )
    if not video_path.exists():
        raise RuntimeError(f"Video file not found for Facebook upload: {video_path}")

    page_token = _resolve_page_access_token(config.META_ACCESS_TOKEN, config.FACEBOOK_PAGE_ID)
    description = _format_caption(story)
    base = f"https://graph.facebook.com/v27.0/{config.FACEBOOK_PAGE_ID}/video_reels"

    # 1) Start upload session
    start_resp = requests.post(
        base,
        data={"upload_phase": "start", "access_token": page_token},
        timeout=30,
    )
    _check_resp(start_resp, "FB start")
    start_data = start_resp.json()
    video_id = start_data["video_id"]
    upload_url = start_data.get("upload_url") or f"https://rupload.facebook.com/video-upload/v27.0/{video_id}"

    # 2) Direct binary upload (avoids Meta failing on external 302 redirect URLs like GitHub Releases)
    video_bytes = video_path.read_bytes()
    file_size = len(video_bytes)
    up_resp = requests.post(
        upload_url,
        headers={
            "Authorization": f"OAuth {page_token}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        },
        data=video_bytes,
        timeout=180,
    )
    _check_resp(up_resp, "FB binary upload")
    print(f"[publish] facebook_reels upload response: {up_resp.text[:250]}")

    # 3) Finish & publish
    fin_resp = requests.post(
        base,
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "title": story["title"][:100],
            "description": description,
            "access_token": page_token,
        },
        timeout=60,
    )
    _check_resp(fin_resp, "FB finish")
    print(f"[publish] facebook_reels finish response: {fin_resp.text[:250]}")

    # 4) Verify processing/publishing status (best-effort poll up to ~90s)
    last_status = {}
    for _ in range(18):
        time.sleep(5)
        st_resp = requests.get(
            f"https://graph.facebook.com/v27.0/{video_id}",
            params={"fields": "status", "access_token": page_token},
            timeout=30,
        )
        if not st_resp.ok:
            continue
        last_status = st_resp.json().get("status", {})
        pub_phase = (last_status.get("publishing_phase") or {}).get("status", "")
        proc_phase = (last_status.get("processing_phase") or {}).get("status", "")
        vid_status = last_status.get("video_status", "")
        if "error" in (pub_phase, proc_phase, vid_status):
            raise RuntimeError(f"FB processing failed for {video_id}: {last_status}")
        if pub_phase == "complete" or vid_status == "ready":
            print(f"[publish] facebook_reels status verified: {last_status}")
            break
    else:
        print(f"[publish] facebook_reels latest status (still processing): {last_status}")

    return f"https://www.facebook.com/reel/{video_id}"


def publish_all(
    video_path: Path,
    story: dict[str, Any],
    only_platforms: set[str] | None = None,
) -> dict[str, str]:
    """Publish finished Reel across enabled platforms and log every success/failure."""
    slug = story["slug"]
    title = story["title"]
    results: dict[str, str] = {}

    if not config.PUBLISH_ENABLED:
        print("[publish] PUBLISH_ENABLED=false — skipping auto-publish (test/review mode).")
        for plat in ("youtube_shorts", "instagram_reels", "facebook_reels"):
            update_publish_result(slug, title, plat, "skipped", "", "PUBLISH_ENABLED=false")
            results[plat] = "skipped"
        return results

    targets = [
        ("youtube_shorts", lambda: publish_youtube_shorts(video_path, story)),
        ("instagram_reels", lambda: publish_instagram_reels(config.PUBLIC_VIDEO_URL, story)),
        ("facebook_reels", lambda: publish_facebook_reels(video_path, story)),
    ]

    for platform, fn in targets:
        if only_platforms and platform not in only_platforms:
            print(f"[publish] {platform}: skipped (not in selected platforms).")
            continue
        try:
            post_ref = fn()
            print(f"[publish] {platform}: SUCCESS -> {post_ref}")
            update_publish_result(slug, title, platform, "success", str(post_ref))
            results[platform] = f"success:{post_ref}"
        except Exception as exc:
            print(f"[publish] {platform}: FAILED -> {exc}")
            update_publish_result(slug, title, platform, "failed", "", str(exc))
            results[platform] = f"failed:{exc}"

    return results
