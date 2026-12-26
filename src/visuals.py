from __future__ import annotations

import io
import math
import textwrap
from pathlib import Path
from typing import Any

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import config

USER_AGENT = "TheBusinessFilesBot/1.0 (https://github.com/the-business-files)"


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = config.find_font(bold=bold)
    if path:
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            pass
    return ImageFont.load_default()


def _fetch_unsplash_photo(query: str) -> Image.Image | None:
    if not config.UNSPLASH_ACCESS_KEY:
        return None
    try:
        resp = requests.get(
            "https://api.unsplash.com/search/photos",
            headers={
                "Authorization": f"Client-ID {config.UNSPLASH_ACCESS_KEY}",
                "User-Agent": USER_AGENT,
            },
            params={"query": query, "orientation": "portrait", "per_page": 3},
            timeout=15,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if not results:
            return None
        img_url = results[0]["urls"].get("regular") or results[0]["urls"].get("full")
        if not img_url:
            return None
        img_resp = requests.get(img_url, headers={"User-Agent": USER_AGENT}, timeout=20)
        img_resp.raise_for_status()
        return Image.open(io.BytesIO(img_resp.content)).convert("RGB")
    except Exception as exc:
        print(f"[visuals] Unsplash skipped for '{query}': {exc}")
        return None


def _fetch_pixabay_photo(query: str) -> Image.Image | None:
    if not config.PIXABAY_API_KEY:
        return None
    try:
        resp = requests.get(
            "https://pixabay.com/api/",
            headers={"User-Agent": USER_AGENT},
            params={
                "key": config.PIXABAY_API_KEY,
                "q": query,
                "image_type": "photo",
                "orientation": "vertical",
                "safesearch": "true",
                "per_page": 5,
            },
            timeout=15,
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        if not hits:
            return None
        img_url = hits[0].get("largeImageURL") or hits[0].get("webformatURL")
        if not img_url:
            return None
        img_resp = requests.get(img_url, headers={"User-Agent": USER_AGENT}, timeout=20)
        img_resp.raise_for_status()
        return Image.open(io.BytesIO(img_resp.content)).convert("RGB")
    except Exception as exc:
        print(f"[visuals] Pixabay skipped for '{query}': {exc}")
        return None


def _fetch_openverse_photo(query: str) -> Image.Image | None:
    """Completely free, keyless open-licensed photo fallback (Openverse API)."""
    try:
        resp = requests.get(
            "https://api.openverse.org/v1/images/",
            headers={"User-Agent": USER_AGENT},
            params={"q": query, "page_size": 5, "mature": "false"},
            timeout=12,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        for item in results:
            w = item.get("width") or 0
            h = item.get("height") or 0
            img_url = item.get("url")
            if not img_url or (w and w < 600) or (h and h < 450):
                continue
            try:
                img_resp = requests.get(img_url, headers={"User-Agent": USER_AGENT}, timeout=12)
                img_resp.raise_for_status()
                img = Image.open(io.BytesIO(img_resp.content)).convert("RGB")
                if img.width >= 500 and img.height >= 400:
                    return img
            except Exception:
                continue
    except Exception as exc:
        print(f"[visuals] Openverse skipped for '{query}': {exc}")
    return None


def _fetch_pexels_photo(query: str) -> Image.Image | None:
    if not config.PEXELS_API_KEY:
        return None
    try:
        resp = requests.get(
            "https://api.pexels.com/v1/search",
            headers={"Authorization": config.PEXELS_API_KEY, "User-Agent": USER_AGENT},
            params={"query": query, "orientation": "portrait", "per_page": 3, "size": "large"},
            timeout=15,
        )
        resp.raise_for_status()
        photos = resp.json().get("photos", [])
        if not photos:
            return None
        img_url = photos[0]["src"].get("large2x") or photos[0]["src"].get("large")
        img_resp = requests.get(img_url, headers={"User-Agent": USER_AGENT}, timeout=20)
        img_resp.raise_for_status()
        return Image.open(io.BytesIO(img_resp.content)).convert("RGB")
    except Exception as exc:
        print(f"[visuals] Pexels lookup skipped for '{query}': {exc}")
        return None


def _fetch_wikimedia_photo(query: str) -> Image.Image | None:
    """Free fallback using Wikimedia Commons search (no API key required)."""
    # Use concise 2-3 keyword searches for better Wikimedia hit rate
    words = [w for w in query.split() if len(w) > 2][:3]
    short_queries = [query, " ".join(words)] if words else [query]
    for q in short_queries:
        try:
            resp = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                headers={"User-Agent": USER_AGENT},
                params={
                    "action": "query",
                    "format": "json",
                    "generator": "search",
                    "gsrsearch": q,
                    "gsrnamespace": 6,
                    "gsrlimit": 6,
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime",
                    "iiurlwidth": 1200,
                },
                timeout=12,
            )
            resp.raise_for_status()
            pages = resp.json().get("query", {}).get("pages", {})
            candidates = []
            for p in pages.values():
                infos = p.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                mime = info.get("mime", "")
                if mime not in ("image/jpeg", "image/png"):
                    continue
                w = info.get("width", 0)
                h = info.get("height", 0)
                if w < 500 or h < 400:
                    continue
                ratio = w / max(h, 1)
                if ratio > 2.4 or ratio < 0.35:
                    continue
                thumb_url = info.get("thumburl") or info.get("url")
                if thumb_url:
                    candidates.append((abs(ratio - 0.8), thumb_url))
            if not candidates:
                continue
            candidates.sort(key=lambda x: x[0])
            img_url = candidates[0][1]
            img_resp = requests.get(img_url, headers={"User-Agent": USER_AGENT}, timeout=15)
            img_resp.raise_for_status()
            return Image.open(io.BytesIO(img_resp.content)).convert("RGB")
        except Exception as exc:
            print(f"[visuals] Wikimedia skipped for '{q}': {exc}")
    return None


def _cover_crop(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    src_w, src_h = img.size
    scale = max(target_w / src_w, target_h / src_h)
    new_w, new_h = int(src_w * scale) + 1, int(src_h * scale) + 1
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def _make_cinematic_backdrop(scene_idx: int, total_scenes: int, photo: Image.Image | None) -> Image.Image:
    w, h = config.VIDEO_WIDTH, config.VIDEO_HEIGHT

    if photo is not None:
        base = _cover_crop(photo, w, h)
        # Moody documentary grade: slightly desaturated, deeper contrast, darker exposure
        base = ImageEnhance.Color(base).enhance(0.45)
        base = ImageEnhance.Contrast(base).enhance(1.18)
        base = ImageEnhance.Brightness(base).enhance(0.48)
        base = base.filter(ImageFilter.GaussianBlur(radius=1.2))
        arr = np.array(base, dtype=np.float32)
        # Subtle navy/obsidian tint
        arr[:, :, 0] *= 0.88
        arr[:, :, 1] *= 0.94
        arr[:, :, 2] = np.clip(arr[:, :, 2] * 1.12 + 8, 0, 255)
    else:
        # Bespoke editorial dark canvas with warm atmospheric glow & subtle architectural grid
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx = xx / w
        ny = yy / h

        # Shifting radial amber glow per scene for visual variety
        cx = 0.25 + 0.50 * ((scene_idx % 3) / 2.0)
        cy = 0.30 + 0.14 * ((scene_idx % 2))
        dist = np.sqrt(((nx - cx) * 1.1) ** 2 + ((ny - cy) * 1.7) ** 2)
        glow = np.exp(-(dist ** 2) * 4.5)

        r = config.BG_DARK[0] + glow * 58.0 + (1.0 - ny) * 10.0
        g = config.BG_DARK[1] + glow * 42.0 + (1.0 - ny) * 14.0
        b = config.BG_DARK[2] + glow * 16.0 + (1.0 - ny) * 26.0
        arr = np.stack([r, g, b], axis=2)

    # Vertical cinematic gradient (strong dark bottom for crisp subtitles + dark top header)
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    top_fade = np.clip(yy / 0.22, 0.32, 1.0)
    bottom_fade = np.clip((1.0 - yy) / 0.45, 0.16, 1.0)
    vig_y = top_fade * bottom_fade
    arr *= vig_y

    # Subtle radial edge vignette
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    rdist = ((xs - w / 2) / (w * 0.62)) ** 2 + ((ys - h / 2) / (h * 0.60)) ** 2
    vignette = np.clip(1.0 - 0.36 * rdist, 0.48, 1.0)[:, :, None]
    arr *= vignette

    # Fine editorial film grain (kept subtle for crisp compression & clean look)
    rng = np.random.default_rng(100 + scene_idx)
    grain = rng.normal(0.0, 1.8, size=(h, w, 1)).astype(np.float32)
    arr = np.clip(arr + grain, 0, 255).astype(np.uint8)

    canvas = Image.fromarray(arr, mode="RGB").convert("RGBA")

    # Add subtle architectural blueprint grid lines when no photo is used
    if photo is None:
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        step = 90
        for x in range(0, w, step):
            d.line([(x, 0), (x, h)], fill=(255, 255, 255, 11), width=1)
        for y in range(0, h, step):
            d.line([(0, y), (w, y)], fill=(255, 255, 255, 11), width=1)

        # Decorative upward editorial chart curve neatly below the headline block
        pts = []
        for i in range(18):
            px = int(80 + i * ((w - 160) / 17))
            trend = -i * 11
            wave = math.sin(i * 0.75 + scene_idx * 1.1) * 32
            py = int(1240 + trend + wave)
            pts.append((px, py))
        d.line(pts, fill=(245, 185, 66, 44), width=3)
        for px, py in pts[::3]:
            d.ellipse((px - 6, py - 6, px + 6, py + 6), fill=(245, 185, 66, 78))

        # Large translucent scene watermark number (skip on outro frame)
        if scene_idx >= 0:
            wm_font = _load_font(260, bold=True)
            d.text((w - 310, 190), f"{scene_idx + 1:02d}", font=wm_font, fill=(255, 255, 255, 13))
        canvas = Image.alpha_composite(canvas, overlay)

    return canvas


def _draw_rounded_rect(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    radius: int,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    width: int = 2,
) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _render_scene_frame(
    scene: dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    episode_label: str,
    category: str,
    story_title: str,
    photo: Image.Image | None,
    out_path: Path,
) -> Path:
    w, h = config.VIDEO_WIDTH, config.VIDEO_HEIGHT
    base = _make_cinematic_backdrop(scene_idx, total_scenes, photo)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Fonts
    f_brand = _load_font(30, bold=True)
    f_badge = _load_font(24, bold=True)
    f_sub = _load_font(28, bold=True)
    f_stat = _load_font(124, bold=True)
    f_head = _load_font(74, bold=True)
    f_foot = _load_font(24, bold=False)

    # --- Top editorial bar ---
    top_y = 92
    # Live gold indicator dot
    d.ellipse((78, top_y + 7, 98, top_y + 27), fill=(*config.ACCENT_GOLD, 255))
    d.text((114, top_y), config.BRAND_NAME, font=f_brand, fill=(*config.TEXT_WHITE, 238))

    # Episode pill on right
    badge_text = episode_label.upper()
    bbox = d.textbbox((0, 0), badge_text, font=f_badge)
    bw = bbox[2] - bbox[0]
    _draw_rounded_rect(
        d,
        (w - 78 - bw - 34, top_y - 4, w - 78, top_y + 38),
        radius=10,
        fill=(245, 185, 66, 36),
        outline=(245, 185, 66, 175),
        width=2,
    )
    d.text((w - 78 - bw - 17, top_y + 3), badge_text, font=f_badge, fill=(*config.ACCENT_GOLD, 255))

    # Hairline divider
    d.line([(78, top_y + 62), (w - 78, top_y + 62)], fill=(255, 255, 255, 42), width=2)

    # --- Center editorial dossier block ---
    center_top = 420 if scene_idx == 0 else 440

    # Gold accent bar + sublabel
    sublabel = (scene.get("sublabel") or category).upper()
    d.rectangle((78, center_top, 146, center_top + 7), fill=(*config.ACCENT_GOLD, 255))
    d.text((164, center_top - 12), sublabel, font=f_sub, fill=(*config.ACCENT_GOLD, 240))

    cur_y = center_top + 52

    # Optional hero stat card
    stat_text = (scene.get("stat") or "").strip()
    if stat_text:
        # Auto-shrink font for longer stat strings
        stat_size = 124 if len(stat_text) <= 8 else (98 if len(stat_text) <= 12 else 78)
        f_stat_dyn = _load_font(stat_size, bold=True)
        sb = d.textbbox((0, 0), stat_text, font=f_stat_dyn)
        sw = sb[2] - sb[0]
        sh = sb[3] - sb[1]
        pad_x, pad_y = 40, 28
        card_right = min(78 + sw + pad_x * 2, w - 78)
        card_bottom = cur_y + sh + pad_y * 2 + 12
        _draw_rounded_rect(
            d,
            (78, cur_y, card_right, card_bottom),
            radius=22,
            fill=(14, 19, 30, 195),
            outline=(245, 185, 66, 150),
            width=3,
        )
        d.text(
            (78 + pad_x, cur_y + pad_y - sb[1]),
            stat_text,
            font=f_stat_dyn,
            fill=(*config.ACCENT_GOLD, 255),
        )
        cur_y = card_bottom + 42

    # Headline (bold wrapped uppercase documentary title)
    headline = (scene.get("headline") or story_title).upper()
    wrapped = textwrap.wrap(headline, width=18)
    for line in wrapped[:3]:
        # Soft drop shadow for legibility
        d.text((82, cur_y + 4), line, font=f_head, fill=(0, 0, 0, 175))
        d.text((78, cur_y), line, font=f_head, fill=(*config.TEXT_WHITE, 255))
        cur_y += 90

    # Hook story title tag at scene 0
    if scene_idx == 0:
        cur_y += 22
        title_lines = textwrap.wrap(story_title, width=32)
        f_title = _load_font(34, bold=False)
        for tline in title_lines[:2]:
            d.text((78, cur_y), tline, font=f_title, fill=(210, 218, 232, 228))
            cur_y += 46

    # Subtle bottom-left chapter indicator above safe zone
    seg_w = 56
    gap = 12
    ind_y = 1710
    for i in range(total_scenes):
        x0 = 78 + i * (seg_w + gap)
        col = (*config.ACCENT_GOLD, 245) if i <= scene_idx else (255, 255, 255, 58)
        d.rounded_rectangle((x0, ind_y, x0 + seg_w, ind_y + 8), radius=4, fill=col)

    d.text(
        (78, 1736),
        f"{category.upper()}  •  SCENE {scene_idx + 1}/{total_scenes}",
        font=f_foot,
        fill=(185, 195, 212, 185),
    )

    final = Image.alpha_composite(base, layer).convert("RGB")
    final.save(out_path, format="PNG", optimize=True)
    return out_path


def generate_scene_visuals(
    story: dict[str, Any],
    episode_label: str,
    out_dir: Path,
) -> tuple[list[Path], Path, dict[str, int]]:
    """Collect photos (Unsplash -> Pixabay -> Pexels -> Openverse -> Wikimedia -> bespoke cards) and render 1080x1920 frames."""
    scenes_dir = out_dir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    paths: list[Path] = []
    stats = {"unsplash": 0, "pixabay": 0, "pexels": 0, "openverse": 0, "wikimedia": 0, "graphic": 0}
    total = len(story["scenes"])

    providers = [
        ("unsplash", _fetch_unsplash_photo),
        ("pixabay", _fetch_pixabay_photo),
        ("pexels", _fetch_pexels_photo),
        ("openverse", _fetch_openverse_photo),
        ("wikimedia", _fetch_wikimedia_photo),
    ]

    for idx, scene in enumerate(story["scenes"]):
        query = scene.get("visual_query", story["title"])
        photo: Image.Image | None = None
        for name, fetcher in providers:
            photo = fetcher(query)
            if photo is not None:
                stats[name] += 1
                break
        if photo is None:
            stats["graphic"] += 1

        frame_path = scenes_dir / f"scene_{idx + 1:02d}.png"
        _render_scene_frame(
            scene=scene,
            scene_idx=idx,
            total_scenes=total,
            episode_label=episode_label,
            category=story["category"],
            story_title=story["title"],
            photo=photo,
            out_path=frame_path,
        )
        paths.append(frame_path)

    # Save JPEG thumbnail from the hook frame
    thumb_path = out_dir / "thumbnail.jpg"
    Image.open(paths[0]).convert("RGB").save(thumb_path, format="JPEG", quality=92)
    return paths, thumb_path, stats


def generate_outro_frame(out_dir: Path, episode_label: str) -> Path:
    """Render a sleek 1080x1920 branded outro frame featuring the BF profile icon logo."""
    w, h = config.VIDEO_WIDTH, config.VIDEO_HEIGHT
    base = _make_cinematic_backdrop(scene_idx=-1, total_scenes=1, photo=None)

    # Extra clean dark center focus so the gold logo pops cleanly
    dim = Image.new("RGBA", (w, h), (8, 12, 20, 125))
    base = Image.alpha_composite(base, dim)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Center circular logo emblem
    logo_size = 460
    lx = (w - logo_size) // 2
    ly = 560

    # Soft outer gold glow ring
    for pad, alpha in ((28, 22), (16, 48), (6, 110)):
        d.ellipse(
            (lx - pad, ly - pad, lx + logo_size + pad, ly + logo_size + pad),
            outline=(*config.ACCENT_GOLD, alpha),
            width=4,
        )

    if config.OUTRO_LOGO_PATH.exists():
        logo_img = Image.open(config.OUTRO_LOGO_PATH).convert("RGBA")
        # Slight center zoom to crop outer margin evenly inside circle
        crop_margin = int(min(logo_img.size) * 0.06)
        side = min(logo_img.size) - crop_margin * 2
        cx0 = (logo_img.width - side) // 2
        cy0 = (logo_img.height - side) // 2
        logo_img = logo_img.crop((cx0, cy0, cx0 + side, cy0 + side)).resize(
            (logo_size, logo_size), Image.Resampling.LANCZOS
        )
        mask = Image.new("L", (logo_size, logo_size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, logo_size, logo_size), fill=255)
        layer.paste(logo_img, (lx, ly), mask)
        d = ImageDraw.Draw(layer)
    else:
        # Fallback monogram circle if logo file is missing
        d.ellipse((lx, ly, lx + logo_size, ly + logo_size), fill=(18, 24, 36, 255))
        f_mono = _load_font(150, bold=True)
        mb = d.textbbox((0, 0), "BF", font=f_mono)
        d.text(
            ((w - (mb[2] - mb[0])) // 2, ly + (logo_size - (mb[3] - mb[1])) // 2 - mb[1]),
            "BF",
            font=f_mono,
            fill=(*config.ACCENT_GOLD, 255),
        )

    # Crisp gold rim around the logo circle
    d.ellipse((lx, ly, lx + logo_size, ly + logo_size), outline=(*config.ACCENT_GOLD, 235), width=5)

    # Brand wordmark
    f_title = _load_font(62, bold=True)
    brand = config.BRAND_NAME.upper()
    tb = d.textbbox((0, 0), brand, font=f_title)
    tx = (w - (tb[2] - tb[0])) // 2
    ty = ly + logo_size + 78
    d.text((tx + 2, ty + 3), brand, font=f_title, fill=(0, 0, 0, 180))
    d.text((tx, ty), brand, font=f_title, fill=(*config.TEXT_WHITE, 255))

    # Thin editorial gold divider (generous breathing room below text)
    line_y = ty + tb[3] + 24
    d.line([(w // 2 - 220, line_y), (w // 2 + 220, line_y)], fill=(*config.ACCENT_GOLD, 220), width=4)

    # Tagline
    f_tag = _load_font(30, bold=False)
    tag = "NEW BUSINESS STORY EVERY DAY"
    gb = d.textbbox((0, 0), tag, font=f_tag)
    d.text(((w - (gb[2] - gb[0])) // 2, line_y + 34), tag, font=f_tag, fill=(210, 218, 232, 235))

    # CTA Pill
    f_cta = _load_font(32, bold=True)
    cta = "FOLLOW  •  SAVE  •  SHARE"
    cb = d.textbbox((0, 0), cta, font=f_cta)
    cw, ch = cb[2] - cb[0], cb[3] - cb[1]
    pill_y = line_y + 124
    pad_x, pad_y = 48, 22
    _draw_rounded_rect(
        d,
        ((w - cw) // 2 - pad_x, pill_y, (w + cw) // 2 + pad_x, pill_y + ch + pad_y * 2),
        radius=44,
        fill=(245, 185, 66, 255),
    )
    d.text(((w - cw) // 2, pill_y + pad_y - cb[1]), cta, font=f_cta, fill=(10, 14, 22, 255))

    # Subtle archive stamp near bottom safe zone
    f_foot = _load_font(24, bold=True)
    stamp = f"{episode_label.upper()}  •  CASE CLOSED"
    sb = d.textbbox((0, 0), stamp, font=f_foot)
    d.text(((w - (sb[2] - sb[0])) // 2, 1690), stamp, font=f_foot, fill=(165, 175, 192, 190))

    outro_path = out_dir / "scenes" / "outro.png"
    outro_path.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(base, layer).convert("RGB").save(outro_path, format="PNG", optimize=True)
    return outro_path
