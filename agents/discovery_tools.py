"""
Zero-Spend Discovery & Multimodal Visual Inspection Tools for Mateo Cruz (`innovation_scout`).

Provides:
  1. `discover_web_ideas` — Free web/trend scouting via DuckDuckGo (`ddgs`), Hacker News Algolia,
     GitHub topic/repo search, Reddit public JSON, and curated design/SEO/social RSS feeds
     (never uses Tavily or Brave).
  2. `inspect_website_visuals` — SSRF-safe Playwright + Chromium desktop/mobile screenshots +
     DOM design-token extraction + `agy` multimodal vision teardown.
  3. `inspect_reel_visuals` — `yt-dlp` (public URLs only; never bypasses anti-bot walls) + `ffmpeg`
     6-frame storyboard contact sheet + `agy` multimodal vision breakdown of hook, pacing, and
     visual overlays (also accepts a local MP4/image path).
  4. `submit_discovery_for_quorum` — Persists a discovery brief in `discovery_ideas` and runs the
     16-agent quorum voting on: Implement in full / Implement partially / Do not implement.
"""

import asyncio
import hashlib
import json
import logging
import os
import re
import subprocess
import tempfile
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus, urlparse

import httpx
from PIL import Image, ImageDraw

from web_research import _is_private_or_local_host

logger = logging.getLogger("discovery_tools")

DATA_DIR = os.environ.get("AGENT_DATA_DIR", "/app/data")
DISCOVERY_DIR = os.path.join(DATA_DIR, "discovery")
os.makedirs(DISCOVERY_DIR, exist_ok=True)

CHROMIUM_PATH = os.environ.get("CHROMIUM_PATH", "/usr/bin/chromium")
AGY_PATH = os.environ.get("AGY_PATH", "/usr/local/bin/agy")

CURATED_DISCOVERY_FEEDS: Dict[str, List[Dict[str, str]]] = {
    "design": [
        {"name": "Smashing Magazine", "url": "https://www.smashingmagazine.com/feed/"},
        {"name": "Codrops", "url": "https://tympanus.net/codrops/feed/"},
        {"name": "CSS-Tricks", "url": "https://css-tricks.com/feed/"},
    ],
    "seo": [
        {"name": "Search Engine Journal", "url": "https://www.searchenginejournal.com/feed/"},
        {"name": "Search Engine Land", "url": "https://searchengineland.com/feed"},
    ],
    "social": [
        {"name": "Social Media Today", "url": "https://www.socialmediatoday.com/feeds/news/"},
        {"name": "Buffer Resources", "url": "https://buffer.com/resources/rss/"},
    ],
}

DEFAULT_SUBREDDITS: Dict[str, List[str]] = {
    "seo": ["SEO", "TechSEO", "webdev"],
    "social": ["SocialMediaMarketing", "RealEstateMarketing", "InstagramMarketing"],
    "design": ["web_design", "UI_Design", "InternetIsBeautiful"],
    "tools": ["selfhosted", "SideProject", "webdev"],
}

QUORUM_IDEA_OPTIONS = [
    "Implement in full",
    "Implement partially",
    "Do not implement",
]


def _validate_public_url(url: str) -> Optional[str]:
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https"):
        return "Only http/https URLs are allowed"
    if _is_private_or_local_host(parsed.hostname or ""):
        return f"Blocked private/internal host: {parsed.hostname}"
    return None


def _sync_ddg_search(query: str, max_results: int = 6) -> List[Dict[str, str]]:
    """Zero-cost DuckDuckGo text search via `ddgs`."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS  # type: ignore
        except ImportError:
            return []

    results: List[Dict[str, str]] = []
    try:
        with DDGS() as ddgs:
            for item in ddgs.text(query, max_results=max(1, min(int(max_results), 12))):
                if not isinstance(item, dict):
                    continue
                results.append(
                    {
                        "source": "duckduckgo",
                        "title": str(item.get("title") or "").strip(),
                        "url": str(item.get("href") or item.get("link") or "").strip(),
                        "snippet": str(item.get("body") or item.get("snippet") or "").strip()[:280],
                    }
                )
    except Exception as exc:
        logger.warning("DuckDuckGo search error: %s", exc)
    return results


async def _fetch_hn_algolia(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    url = f"https://hn.algolia.com/api/v1/search_by_date?query={quote_plus(query)}&tags=story&hitsPerPage={min(max_results, 10)}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            hits = resp.json().get("hits") or []
        return [
            {
                "source": "hacker_news",
                "title": str(h.get("title") or "").strip(),
                "url": str(h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}").strip(),
                "snippet": f"HN points={h.get('points', 0)}, comments={h.get('num_comments', 0)}, date={str(h.get('created_at') or '')[:10]}",
            }
            for h in hits
            if h.get("title")
        ]
    except Exception as exc:
        logger.warning("HN Algolia fetch error: %s", exc)
        return []


async def _fetch_reddit_public(subreddits: List[str], query: str = "", limit: int = 4) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    headers = {"User-Agent": "CasaPokiInnovationScout/1.0 (read-only research)"}
    async with httpx.AsyncClient(timeout=10.0, headers=headers, follow_redirects=True) as client:
        for sub in subreddits[:3]:
            try:
                if query:
                    url = f"https://www.reddit.com/r/{sub}/search.json?q={quote_plus(query)}&restrict_sr=1&sort=top&t=month&limit={limit}"
                else:
                    url = f"https://www.reddit.com/r/{sub}/hot.json?limit={limit}"
                resp = await client.get(url)
                if resp.status_code != 200:
                    continue
                children = (resp.json().get("data") or {}).get("children") or []
                for ch in children:
                    d = ch.get("data") or {}
                    if d.get("stickied"):
                        continue
                    permalink = d.get("permalink") or ""
                    items.append(
                        {
                            "source": f"reddit:r/{sub}",
                            "title": str(d.get("title") or "").strip(),
                            "url": f"https://www.reddit.com{permalink}" if permalink else str(d.get("url") or ""),
                            "snippet": f"upvotes={d.get('ups', 0)}, comments={d.get('num_comments', 0)} | {str(d.get('selftext') or '')[:180].strip()}",
                        }
                    )
            except Exception as exc:
                logger.warning("Reddit fetch skipped for r/%s: %s", sub, exc)
    return items


async def _fetch_curated_rss(category: str, limit_per_feed: int = 3) -> List[Dict[str, str]]:
    feeds = CURATED_DISCOVERY_FEEDS.get(category) or (
        CURATED_DISCOVERY_FEEDS["design"] + CURATED_DISCOVERY_FEEDS["seo"] + CURATED_DISCOVERY_FEEDS["social"]
    )
    items: List[Dict[str, str]] = []
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        for feed in feeds[:4]:
            try:
                resp = await client.get(feed["url"], headers={"User-Agent": "CasaPokiInnovationScout/1.0"})
                if resp.status_code != 200:
                    continue
                root = ET.fromstring(resp.text)
                entries = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
                for entry in entries[:limit_per_feed]:
                    title = (entry.findtext("title") or entry.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
                    link = (entry.findtext("link") or "").strip()
                    if not link:
                        link_el = entry.find("{http://www.w3.org/2005/Atom}link")
                        if link_el is not None:
                            link = str(link_el.attrib.get("href") or "").strip()
                    desc = (
                        entry.findtext("description")
                        or entry.findtext("{http://www.w3.org/2005/Atom}summary")
                        or ""
                    )
                    clean_desc = re.sub(r"<[^>]+>", " ", desc)
                    clean_desc = re.sub(r"\s+", " ", clean_desc).strip()[:220]
                    if title:
                        items.append(
                            {
                                "source": f"rss:{feed['name']}",
                                "title": title,
                                "url": link,
                                "snippet": clean_desc,
                            }
                        )
            except Exception as exc:
                logger.warning("RSS feed skipped (%s): %s", feed["name"], exc)
    return items


async def discover_web_ideas(
    query: str,
    category: str = "all",
    sources: Optional[List[str]] = None,
    max_results: int = 8,
) -> Dict[str, Any]:
    """
    Zero-spend multi-source discovery search across DuckDuckGo, Hacker News,
    Reddit public JSON, and curated design/SEO/social RSS feeds.
    """
    clean_q = (query or "").strip()
    cat = (category or "all").strip().lower()
    active_sources = {s.strip().lower() for s in (sources or ["ddg", "hn", "reddit", "rss"])}
    tasks = []

    if "ddg" in active_sources and clean_q:
        tasks.append(asyncio.to_thread(_sync_ddg_search, clean_q, max_results))
    if "hn" in active_sources and clean_q:
        tasks.append(_fetch_hn_algolia(clean_q, min(max_results, 6)))
    if "reddit" in active_sources:
        subs = DEFAULT_SUBREDDITS.get(cat, ["webdev", "SEO", "SocialMediaMarketing"])
        tasks.append(_fetch_reddit_public(subs, query=clean_q, limit=4))
    if "rss" in active_sources:
        tasks.append(_fetch_curated_rss(cat if cat in CURATED_DISCOVERY_FEEDS else "all", limit_per_feed=3))

    batches = await asyncio.gather(*tasks, return_exceptions=True) if tasks else []
    seen_urls = set()
    merged: List[Dict[str, str]] = []
    for batch in batches:
        if isinstance(batch, Exception) or not isinstance(batch, list):
            continue
        for item in batch:
            u = (item.get("url") or "").strip()
            key = u or item.get("title", "")
            if not key or key in seen_urls:
                continue
            seen_urls.add(key)
            merged.append(item)

    return {
        "ok": True,
        "query": clean_q,
        "category": cat,
        "zero_spend_verified": True,
        "count": len(merged),
        "results": merged[: max(1, min(int(max_results) * 3, 30))],
    }


async def _analyze_images_with_agy_vision(image_paths: List[str], prompt: str) -> Dict[str, Any]:
    """Uses local `agy` CLI (`read_file` multimodal vision) to visually critique screenshots/storyboards."""
    existing = [p for p in image_paths if p and os.path.exists(p)]
    if not existing:
        return {"ok": False, "analysis": "", "checked_by": "no_images"}
    if not os.path.exists(AGY_PATH):
        return {"ok": False, "analysis": "agy binary not found; screenshots saved for manual review.", "checked_by": "agy_missing"}

    files_list = "\n".join(f"- {p}" for p in existing)
    full_prompt = (
        f"Inspect the following visual image file(s) using read_file:\n{files_list}\n\n"
        f"{prompt}\n"
        "Be concrete, visual, and concise. Avoid generic praise; highlight exact UI/visual mechanics, "
        "weaknesses, and what is genuinely worth adapting for lokeshchanana.com or Loki's WA Real Estate social channels."
    )
    model = os.environ.get("AGY_MODEL_FAST", "gemini-4-hydrogen-medium")
    try:
        proc = await asyncio.create_subprocess_exec(
            AGY_PATH,
            "-p",
            full_prompt,
            "--model",
            model,
            "--sandbox",
            "read-only",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=90)
        text = stdout.decode("utf-8", errors="replace").strip()
        if proc.returncode == 0 and text:
            return {"ok": True, "analysis": text[:6000], "checked_by": "agy_multimodal_vision"}
        err = stderr.decode("utf-8", errors="replace").strip()
        return {"ok": False, "analysis": err[:400] or text[:400], "checked_by": "agy_vision_error"}
    except Exception as exc:
        logger.warning("agy vision analysis failed: %s", exc)
        return {"ok": False, "analysis": f"Vision call error: {exc}", "checked_by": "agy_vision_exception"}


async def inspect_website_visuals(
    url: str,
    focus: str = "design elements, interactive features, conversion UX, and visual hierarchy",
    run_vision: bool = True,
) -> Dict[str, Any]:
    """
    Captures desktop (1280x800) and mobile (390x844) screenshots of a public URL via
    Playwright + Chromium, extracts DOM typography/colors/CTAs, and runs multimodal vision critique.
    """
    err = _validate_public_url(url)
    if err:
        return {"ok": False, "error": err}

    slug = hashlib.sha256(url.encode("utf-8")).hexdigest()[:10]
    ts = int(datetime.utcnow().timestamp())
    desktop_path = os.path.join(DISCOVERY_DIR, f"web_{slug}_{ts}_desktop.png")
    mobile_path = os.path.join(DISCOVERY_DIR, f"web_{slug}_{ts}_mobile.png")

    from playwright.async_api import async_playwright

    launch_kwargs: Dict[str, Any] = {
        "headless": True,
        "args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    }
    if os.path.exists(CHROMIUM_PATH):
        launch_kwargs["executable_path"] = CHROMIUM_PATH

    design_tokens: Dict[str, Any] = {}
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(**launch_kwargs)
            try:
                # Desktop capture
                d_ctx = await browser.new_context(viewport={"width": 1280, "height": 800})
                d_page = await d_ctx.new_page()
                resp = await d_page.goto(url, wait_until="domcontentloaded", timeout=25000)
                await d_page.wait_for_timeout(1500)
                await d_page.screenshot(path=desktop_path, full_page=False)
                design_tokens = await d_page.evaluate(
                    """() => {
                        const bodyStyle = window.getComputedStyle(document.body);
                        const h1 = document.querySelector('h1');
                        const h1Style = h1 ? window.getComputedStyle(h1) : null;
                        const ctas = Array.from(document.querySelectorAll('a, button'))
                          .map(el => (el.innerText || '').trim())
                          .filter(t => t.length >= 3 && t.length <= 40)
                          .slice(0, 12);
                        const sections = document.querySelectorAll('section, article').length;
                        const imgs = document.querySelectorAll('img').length;
                        const videos = document.querySelectorAll('video, iframe').length;
                        return {
                            title: document.title || '',
                            h1: h1 ? (h1.innerText || '').trim().slice(0, 160) : '',
                            body_font: bodyStyle.fontFamily,
                            body_bg: bodyStyle.backgroundColor,
                            body_color: bodyStyle.color,
                            h1_font: h1Style ? h1Style.fontFamily : '',
                            h1_size: h1Style ? h1Style.fontSize : '',
                            sample_ctas: ctas,
                            sections_count: sections,
                            images_count: imgs,
                            media_embeds_count: videos,
                        };
                    }"""
                )
                http_status = resp.status if resp else 0
                await d_ctx.close()

                # Mobile capture
                m_ctx = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
                m_page = await m_ctx.new_page()
                await m_page.goto(url, wait_until="domcontentloaded", timeout=25000)
                await m_page.wait_for_timeout(1200)
                await m_page.screenshot(path=mobile_path, full_page=False)
                await m_ctx.close()
            finally:
                await browser.close()
    except Exception as exc:
        return {"ok": False, "url": url, "error": f"Playwright capture failed: {exc}"}

    vision_res: Dict[str, Any] = {"ok": False, "analysis": "", "checked_by": "skipped"}
    if run_vision:
        vision_res = await _analyze_images_with_agy_vision(
            [desktop_path, mobile_path],
            prompt=(
                f"You are Mateo Cruz (Innovation Scout & Visual Trends Analyst). "
                f"Evaluate the desktop and mobile screenshots of {url}. Focus on: {focus}.\n"
                f"DOM tokens observed: {json.dumps(design_tokens)}\n"
                "Return structured bullet points covering:\n"
                "1) Above-the-fold visual hook & layout mechanics\n"
                "2) Typography, color contrast & polish\n"
                "3) Standout interactive/conversion element\n"
                "4) What (if anything) is genuinely worth adapting for lokeshchanana.com (Ivory/Charcoal/Silver brand) vs. what is bloat."
            ),
        )

    return {
        "ok": True,
        "url": url,
        "http_status": http_status,
        "desktop_screenshot": desktop_path,
        "mobile_screenshot": mobile_path,
        "design_tokens": design_tokens,
        "visual_analysis": vision_res.get("analysis", ""),
        "vision_checked_by": vision_res.get("checked_by", ""),
    }


def _build_contact_sheet(frame_paths: List[str], timestamps: List[str], out_path: str) -> str:
    """Stitches up to 6 extracted reel frames into a labeled 3x2 storyboard PNG."""
    cols, rows = 3, 2
    tile_w, tile_h = 360, 640
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (18, 22, 28))
    draw = ImageDraw.Draw(sheet)

    for idx, fpath in enumerate(frame_paths[:6]):
        if not os.path.exists(fpath):
            continue
        im = Image.open(fpath).convert("RGB")
        im.thumbnail((tile_w, tile_h), Image.Resampling.LANCZOS)
        x = (idx % cols) * tile_w + (tile_w - im.width) // 2
        y = (idx // cols) * tile_h + (tile_h - im.height) // 2
        sheet.paste(im, (x, y))
        label = timestamps[idx] if idx < len(timestamps) else f"#{idx + 1}"
        bx, by = (idx % cols) * tile_w + 10, (idx // cols) * tile_h + 10
        draw.rectangle([bx, by, bx + 95, by + 28], fill=(0, 0, 0))
        draw.text((bx + 8, by + 7), label, fill=(255, 255, 255))

    sheet.save(out_path, "PNG", optimize=True)
    return out_path


def _extract_storyboard_from_video(video_path: str, out_path: str) -> Dict[str, Any]:
    """Extracts 6 evenly spaced keyframes via ffmpeg and stitches them into a storyboard."""
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            video_path,
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    try:
        duration = max(1.0, float((probe.stdout or "6").strip()))
    except ValueError:
        duration = 6.0

    marks = [
        min(0.5, duration * 0.05),
        duration * 0.20,
        duration * 0.40,
        duration * 0.60,
        duration * 0.80,
        max(0.5, duration * 0.94),
    ]
    frame_paths: List[str] = []
    labels: List[str] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        for idx, sec in enumerate(marks):
            fpath = os.path.join(tmpdir, f"frame_{idx}.jpg")
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    f"{sec:.2f}",
                    "-i",
                    video_path,
                    "-vframes",
                    "1",
                    "-q:v",
                    "3",
                    fpath,
                ],
                capture_output=True,
                timeout=20,
            )
            if os.path.exists(fpath):
                frame_paths.append(fpath)
                labels.append(f"t={sec:.1f}s")
        if not frame_paths:
            return {"ok": False, "error": "ffmpeg extracted 0 frames"}
        _build_contact_sheet(frame_paths, labels, out_path)
    return {"ok": True, "duration_sec": round(duration, 1), "frames_extracted": len(frame_paths), "storyboard_path": out_path}


async def inspect_reel_visuals(
    url: str = "",
    local_media_path: str = "",
    run_vision: bool = True,
) -> Dict[str, Any]:
    """
    Visually analyzes a public Instagram Reel, TikTok, or YouTube Short (or local MP4/image):
      - Uses yt-dlp on public URLs only (never bypasses logins/CAPTCHAs).
      - Extracts a 6-frame storyboard via ffmpeg + Pillow.
      - Runs multimodal vision teardown via `agy`.
    """
    if not url and not local_media_path:
        return {"ok": False, "error": "Provide either url or local_media_path"}

    ts = int(datetime.utcnow().timestamp())
    meta: Dict[str, Any] = {}
    storyboard_path = os.path.join(DISCOVERY_DIR, f"reel_{ts}_storyboard.png")
    duration_sec = 0.0
    frames_extracted = 0

    if local_media_path:
        if not os.path.exists(local_media_path):
            return {"ok": False, "error": f"Local media not found: {local_media_path}"}
        ext = os.path.splitext(local_media_path)[1].lower()
        if ext in (".png", ".jpg", ".jpeg", ".webp"):
            storyboard_path = local_media_path
            frames_extracted = 1
        else:
            sb = await asyncio.to_thread(_extract_storyboard_from_video, local_media_path, storyboard_path)
            if not sb.get("ok"):
                return {"ok": False, "error": sb.get("error", "Storyboard extraction failed")}
            duration_sec = float(sb.get("duration_sec") or 0)
            frames_extracted = int(sb.get("frames_extracted") or 0)
    else:
        err = _validate_public_url(url)
        if err:
            return {"ok": False, "error": err}

        with tempfile.TemporaryDirectory() as tmpdir:
            out_tpl = os.path.join(tmpdir, "reel.%(ext)s")
            cmd = [
                "yt-dlp",
                "--no-playlist",
                "--max-filesize",
                "35M",
                "--write-info-json",
                "-f",
                "mp4/best[ext=mp4]/best",
                "-o",
                out_tpl,
                url,
            ]
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            except FileNotFoundError:
                return {"ok": False, "url": url, "error": "yt-dlp is not installed in container"}
            except asyncio.TimeoutError:
                return {"ok": False, "url": url, "error": "yt-dlp timed out after 60s"}

            err_txt = stderr.decode("utf-8", errors="replace").strip()
            if proc.returncode != 0:
                blocked = any(
                    k in err_txt.lower()
                    for k in ("login", "sign in", "captcha", "403", "rate-limit", "challenge", "cookies")
                )
                return {
                    "ok": False,
                    "url": url,
                    "blocked_by_platform": blocked,
                    "error": err_txt[:400] or "yt-dlp could not fetch public media",
                    "fallback": "Platform requires login or anti-bot verification. Download the Reel/TikTok locally and pass `local_media_path` for visual storyboard analysis.",
                }

            video_file = ""
            for fn in os.listdir(tmpdir):
                full = os.path.join(tmpdir, fn)
                if fn.endswith(".info.json"):
                    try:
                        raw_meta = json.load(open(full, encoding="utf-8"))
                        meta = {
                            "title": raw_meta.get("title") or "",
                            "uploader": raw_meta.get("uploader") or raw_meta.get("channel") or "",
                            "duration": raw_meta.get("duration") or 0,
                            "view_count": raw_meta.get("view_count") or 0,
                            "like_count": raw_meta.get("like_count") or 0,
                            "description": str(raw_meta.get("description") or "")[:500],
                            "extractor": raw_meta.get("extractor") or "",
                        }
                    except Exception:
                        pass
                elif fn.endswith((".mp4", ".webm", ".mov", ".mkv")):
                    video_file = full

            if not video_file:
                return {"ok": False, "url": url, "metadata": meta, "error": "No video stream downloaded"}

            sb = await asyncio.to_thread(_extract_storyboard_from_video, video_file, storyboard_path)
            if not sb.get("ok"):
                return {"ok": False, "url": url, "metadata": meta, "error": sb.get("error")}
            duration_sec = float(sb.get("duration_sec") or 0)
            frames_extracted = int(sb.get("frames_extracted") or 0)

    vision_res: Dict[str, Any] = {"ok": False, "analysis": "", "checked_by": "skipped"}
    if run_vision:
        vision_res = await _analyze_images_with_agy_vision(
            [storyboard_path],
            prompt=(
                "You are Mateo Cruz (Innovation Scout & Visual Trends Analyst). "
                f"Dissect this 6-frame Reel/Short storyboard (duration={duration_sec}s, metadata={json.dumps(meta)}).\n"
                "Return concise bullets covering:\n"
                "1) 0-2s Visual Hook (framing, motion, on-screen text placement)\n"
                "2) Pacing & Beat Structure across frames\n"
                "3) Why it retains attention (or why it's gimmicky)\n"
                "4) Concrete adaptation blueprint for Lokesh Chanana (Loki) WA Real Estate (or recommend SKIP if off-brand)."
            ),
        )

    return {
        "ok": True,
        "url": url,
        "local_media_path": local_media_path,
        "duration_sec": duration_sec,
        "frames_extracted": frames_extracted,
        "storyboard_path": storyboard_path,
        "metadata": meta,
        "visual_analysis": vision_res.get("analysis", ""),
        "vision_checked_by": vision_res.get("checked_by", ""),
    }


async def submit_discovery_for_quorum(
    title: str,
    target_team: str,
    category: str,
    proposal: str,
    source_url: str = "",
    visual_summary: str = "",
    visual_artifact_path: str = "",
    run_quorum_now: bool = True,
) -> Dict[str, Any]:
    """
    Saves a new idea discovered by Mateo Cruz (`innovation_scout`) into `discovery_ideas`
    and triggers the 16-agent quorum voting on:
      - Implement in full
      - Implement partially
      - Do not implement
    """
    from quorum import run_quorum
    from state_store import save_discovery_idea

    clean_title = (title or "").strip()
    clean_proposal = (proposal or "").strip()
    if not clean_title or not clean_proposal:
        raise ValueError("title and proposal are required")

    team = (target_team or "both").strip().lower()
    if team not in ("seo", "social", "both"):
        team = "both"

    idea_id = f"idea_{uuid.uuid4().hex[:10]}"
    quorum_result: Optional[Dict[str, Any]] = None
    quorum_id = ""
    decision_status = "pending"

    if run_quorum_now:
        context = (
            f"Discovery Idea ID: {idea_id}\n"
            f"Proposed by: Mateo Cruz (innovation_scout) for team={team}, category={category}\n"
            f"Source URL: {source_url or '(none)'}\n"
            f"Visual Teardown Summary: {visual_summary or '(none)'}\n"
            f"Visual Artifact: {visual_artifact_path or '(none)'}\n\n"
            f"Proposal:\n{clean_proposal}"
        )
        quorum_result = await run_quorum(
            decision=f"[{team.upper()} / {category}] Should we implement '{clean_title}'?",
            options=QUORUM_IDEA_OPTIONS,
            context_data=context,
            initiated_by="innovation_scout",
            task_id=idea_id,
        )
        quorum_id = str(quorum_result.get("quorum_id") or "")
        winner = str(quorum_result.get("winning_option") or "")
        if quorum_result.get("hard_blocked"):
            decision_status = "hard_blocked"
        elif "full" in winner.lower():
            decision_status = "implement_full"
        elif "partial" in winner.lower():
            decision_status = "implement_partial"
        elif "not" in winner.lower():
            decision_status = "do_not_implement"
        else:
            decision_status = "completed"

    record = save_discovery_idea(
        {
            "idea_id": idea_id,
            "discovered_by": "innovation_scout",
            "target_team": team,
            "category": (category or "website_feature").strip().lower(),
            "title": clean_title,
            "source_url": source_url,
            "visual_summary": visual_summary,
            "visual_artifact_path": visual_artifact_path,
            "proposal": clean_proposal,
            "quorum_id": quorum_id,
            "decision": decision_status,
        }
    )

    return {
        "ok": True,
        "idea": record,
        "quorum": quorum_result,
    }
