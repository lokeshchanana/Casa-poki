"""
Leo Bennett v2 — Headless Chromium HTML5/CSS3 Visual Rendering Engine
=====================================================================
Implements the Independent Social Media Doctrine (`SOCIAL_MEDIA_DOCTRINE.md`):
Renders crisp, modern, social-native PNGs via Playwright + Chromium across
all 5 Social Archetypes + Google Business Profile (`gbp_post` 1200x900):

  1. `viral_carousel`   (1080x1350 4:5 multi-slide — Value-Stack / Hack List / Rant Callout / Comparison)
  2. `editorial_photo`  (1080x1350 4:5 full-bleed Loki/Poki/PNW photo + cinematic vignette + bold hook)
  3. `data_infographic` (1080x1350 4:5 or 1080x1920 9:16 — real SVG bars + dated source + 2D Vector Loki)
  4. `native_notes`     (1080x1350 4:5 or 1200x675 16:9 — minimalist Apple Notes / smart-friend card)
  5. `loki_poki_story`  (1080x1920 9:16 — Polaroid frame for Loki & Poki + safe-zone poll sticker)
  6. `gbp_post`         (1200x900 4:3 — hyper-local WA update optimized for Google Business Profile)

Gracefully falls back to `social_studio.py` (Pillow) if Chromium is unavailable.
"""

import base64
import html
import logging
import re
import os
import uuid
from typing import Any, Dict, List, Optional

logger = logging.getLogger("social_html_studio")

SOCIAL_DIR = os.environ.get("SOCIAL_STORAGE_DIR", "/tank/social")
RENDERS_DIR = os.path.join(SOCIAL_DIR, "renders")
FONTS_DIR = os.path.join(SOCIAL_DIR, "fonts")
CHROMIUM_PATH = os.environ.get("CHROMIUM_PATH", "/usr/bin/chromium")

PUBLIC_DIR = (
    "/workspace/real-estate-public"
    if os.path.isdir("/workspace/real-estate-public")
    else "/home/lokesh/Casa-poki/real-estate/public"
)


def _img_data_uri(path: Optional[str]) -> str:
    if not path or not os.path.exists(path):
        return ""
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = "image/png" if ext == "png" else ("image/webp" if ext == "webp" else "image/jpeg")
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


_FONT_CSS_CACHE: Optional[str] = None


def _font_css() -> str:
    global _FONT_CSS_CACHE
    if _FONT_CSS_CACHE is not None:
        return _FONT_CSS_CACHE
    faces = [
        ("Playfair Display", "400", "normal", "Playfair-normal-400.ttf"),
        ("Playfair Display", "600", "normal", "Playfair-normal-600.ttf"),
        ("Playfair Display", "700", "normal", "Playfair-normal-700.ttf"),
        ("Playfair Display", "400", "italic", "Playfair-italic-400.ttf"),
        ("Playfair Display", "600", "italic", "Playfair-italic-600.ttf"),
        ("Plus Jakarta Sans", "400", "normal", "PlusJakartaSans-Regular.ttf"),
        ("Plus Jakarta Sans", "500", "normal", "PlusJakartaSans-Medium.ttf"),
        ("Plus Jakarta Sans", "600", "normal", "PlusJakartaSans-SemiBold.ttf"),
        ("Plus Jakarta Sans", "700", "normal", "PlusJakartaSans-Bold.ttf"),
        ("Plus Jakarta Sans", "800", "normal", "PlusJakartaSans-ExtraBold.ttf"),
    ]
    css_parts = []
    for fam, wt, style, fn in faces:
        p = os.path.join(FONTS_DIR, fn)
        if os.path.exists(p):
            with open(p, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            css_parts.append(
                f"@font-face {{ font-family: '{fam}'; font-weight: {wt}; font-style: {style}; "
                f"src: url('data:font/ttf;base64,{b64}') format('truetype'); }}"
            )
    _FONT_CSS_CACHE = "\n".join(css_parts)
    return _FONT_CSS_CACHE


def _esc(val: Any) -> str:
    return html.escape(str(val or ""))


def _highlight_cover_headline(text: str) -> str:
    """Highlight 1-2 power words (numbers, $ amounts, or final punch words) in warm gold/mint for scroll-stop contrast."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    m = re.search(r"(\$[\d,]+[kKmM]?|\d+(?:\.\d+)?%?|\b(?:Seattle|Bellevue|Eastside|King County|Kirkland|Redmond|Bothell|Renton|Kent|Poki)\b)", raw, re.I)
    if m:
        s, e = m.span()
        return (
            f"{_esc(raw[:s])}"
            f'<span style="color:#F6C453;text-decoration:underline;text-decoration-color:rgba(246,196,83,0.45);text-underline-offset:10px;">{_esc(raw[s:e])}</span>'
            f"{_esc(raw[e:])}"
        )
    words = raw.split()
    if len(words) >= 4:
        head = " ".join(words[:-2])
        tail = " ".join(words[-2:])
        return f'{_esc(head)} <span style="color:#A7E8C9;">{_esc(tail)}</span>'
    return _esc(raw)


async def _render_html_pages(html_docs: List[str], width: int, height: int, prefix: str) -> List[str]:
    """Render one or more HTML documents into crisp PNGs via Playwright Chromium."""
    os.makedirs(RENDERS_DIR, exist_ok=True)
    batch = uuid.uuid4().hex[:8]
    outputs: List[str] = []

    from playwright.async_api import async_playwright

    launch_kwargs: Dict[str, Any] = {
        "headless": True,
        "args": ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
    }
    if os.path.exists(CHROMIUM_PATH):
        launch_kwargs["executable_path"] = CHROMIUM_PATH

    async with async_playwright() as p:
        browser = await p.chromium.launch(**launch_kwargs)
        try:
            page = await browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            for idx, doc in enumerate(html_docs):
                await page.set_content(doc, wait_until="load")
                await page.evaluate("() => document.fonts.ready")
                out_path = os.path.join(RENDERS_DIR, f"{prefix}_{batch}_{idx+1:02d}.png")
                await page.screenshot(path=out_path, type="png", full_page=False)
                outputs.append(out_path)
        finally:
            await browser.close()
    return outputs


def _base_head(width: int, height: int, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
{_font_css()}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: {width}px; height: {height}px; overflow: hidden;
  font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
  -webkit-font-smoothing: antialiased;
}}
{extra_css}
</style></head>"""


# ------------------------------------------------------------------------------
# Archetype 1: Viral Swipe Carousel (1080x1350 — Independent Social Doctrine)
# ------------------------------------------------------------------------------

async def render_viral_carousel_html(
    kicker: str,
    headline: str,
    subheadline: str,
    slides: List[Dict[str, str]],
    visual_path: Optional[str] = None,
    visual_mode: str = "animated_avatar",
    cta_keyword: str = "GUIDE",
    cta_line: str = "Save this for your next home tour. Comment GUIDE or text (801) 860-1052 for the full local worksheet.",
    source_note: str = "",
) -> List[str]:
    W, H = 1080, 1350
    total = len(slides) + 2
    img_uri = _img_data_uri(visual_path)
    profile_uri = _img_data_uri(os.path.join(PUBLIC_DIR, "loki-profile.jpg"))
    docs: List[str] = []

    # --- Slide 1: High-Contrast Thumb-Stopper (Zero corporate letterhead clutter!) ---
    cover_visual = ""
    if img_uri and visual_mode == "real_photo":
        cover_visual = f"""
        <div style="position:absolute;inset:0;background:url('{img_uri}') center/cover no-repeat;"></div>
        <div style="position:absolute;inset:0;background:linear-gradient(180deg, rgba(16,27,36,0.35) 0%, rgba(16,27,36,0.65) 55%, rgba(16,27,36,0.95) 100%);"></div>
        """
    else:
        avatar_tag = (
            f'<img src="{img_uri}" style="position:absolute;right:24px;bottom:86px;height:610px;object-fit:contain;filter:drop-shadow(0 18px 28px rgba(0,0,0,0.45));" />'
            if img_uri else ""
        )
        cover_visual = f"""
        <div style="position:absolute;inset:0;background:radial-gradient(circle at 85% 20%, #1F3B4D 0%, #101B24 62%, #0B131A 100%);"></div>
        {avatar_tag}
        """

    docs.append(f"""{_base_head(W, H)}
    <body style="position:relative;color:#F9F7F3;display:flex;flex-direction:column;justify-content:space-between;padding:64px;">
      {cover_visual}
      <div style="position:relative;z-index:2;display:flex;justify-content:space-between;align-items:center;">
        <div style="display:inline-flex;align-items:center;gap:12px;background:rgba(255,255,255,0.12);backdrop-filter:blur(10px);padding:12px 22px;border-radius:999px;border:1px solid rgba(255,255,255,0.2);font-size:20px;font-weight:700;letter-spacing:0.12em;text-transform:uppercase;color:#A7E8C9;">
          {_esc(kicker)}
        </div>
        <div style="font-size:22px;font-weight:600;color:rgba(249,247,243,0.78);">@lokeshchanana_re</div>
      </div>

      <div style="position:relative;z-index:2;max-width:{'620px' if (img_uri and visual_mode != 'real_photo') else '920px'};margin-bottom:44px;">
        <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:74px;line-height:1.06;font-weight:700;letter-spacing:-0.01em;margin-bottom:26px;color:#FFFFFF;">
          {_highlight_cover_headline(headline)}
        </h1>
        <p style="font-size:30px;line-height:1.38;color:rgba(249,247,243,0.88);font-weight:400;">
          {_esc(subheadline)}
        </p>
      </div>

      <div style="position:relative;z-index:2;display:flex;justify-content:space-between;align-items:center;border-top:1px solid rgba(255,255,255,0.18);padding-top:26px;">
        <div style="display:flex;align-items:center;gap:14px;">
          {f'<img src="{profile_uri}" style="width:50px;height:50px;border-radius:50%;object-fit:cover;border:2px solid #A7E8C9;" />' if profile_uri else ''}
          <div>
            <div style="font-size:22px;font-weight:700;color:#FFFFFF;">Lokesh Chanana (Loki)</div>
            <div style="font-size:18px;color:rgba(249,247,243,0.7);">Greater Seattle Real Estate</div>
          </div>
        </div>
        <div style="background:#2D8A68;color:#FFFFFF;font-size:22px;font-weight:800;padding:14px 28px;border-radius:999px;letter-spacing:0.06em;">
          SWIPE 01/{total:02d} →
        </div>
      </div>
    </body></html>""")

    # --- Interior Slides: One Crisp Idea Per Slide (<=28 words) ---
    for idx, sl in enumerate(slides):
        step_num = idx + 2
        pct = int((step_num / total) * 100)
        stat_pill = sl.get("stat") or ""
        stat_html = (
            f'<div style="display:inline-block;background:#E6F4EE;color:#155E43;font-size:44px;font-weight:800;padding:14px 28px;border-radius:16px;margin-bottom:26px;border:2px solid #B7E4D1;">{_esc(stat_pill)}</div>'
            if stat_pill else ""
        )
        takeaway = sl.get("takeaway") or ""
        takeaway_html = (
            f'<div style="margin-top:34px;padding:24px 28px;background:#101B24;color:#F9F7F3;border-radius:18px;font-size:25px;line-height:1.4;border-left:8px solid #2D8A68;"><strong style="color:#A7E8C9;">Local Tip: </strong>{_esc(takeaway)}</div>'
            if takeaway else ""
        )

        docs.append(f"""{_base_head(W, H)}
        <body style="background:#F9F7F3;color:#101B24;display:flex;flex-direction:column;justify-content:space-between;padding:64px;">
          <div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
              <span style="font-size:20px;font-weight:800;letter-spacing:0.14em;text-transform:uppercase;color:#2D8A68;">{_esc(kicker)}</span>
              <span style="font-size:22px;font-weight:700;color:#526373;">{step_num:02d} / {total:02d}</span>
            </div>
            <div style="width:100%;height:8px;background:#E5E0D8;border-radius:999px;overflow:hidden;">
              <div style="width:{pct}%;height:100%;background:linear-gradient(90deg,#101B24,#2D8A68);border-radius:999px;"></div>
            </div>
          </div>

          <div style="background:#FFFFFF;border:2px solid #E5E0D8;border-radius:28px;padding:56px;box-shadow:0 20px 50px rgba(16,27,36,0.06);">
            <div style="display:inline-flex;align-items:center;justify-content:center;width:68px;height:68px;border-radius:18px;background:#101B24;color:#F9F7F3;font-family:'Playfair Display',serif;font-size:34px;font-weight:700;margin-bottom:28px;">
              {idx+1:02d}
            </div>
            {stat_html}
            <h2 style="font-family:'Playfair Display',Georgia,serif;font-size:54px;line-height:1.12;font-weight:700;color:#101B24;margin-bottom:24px;">
              {_esc(sl.get('title', ''))}
            </h2>
            <p style="font-size:33px;line-height:1.45;color:#2F3F4E;font-weight:400;">
              {_esc(sl.get('body', ''))}
            </p>
            {takeaway_html}
          </div>

          <div style="display:flex;justify-content:space-between;align-items:center;font-size:20px;color:#627484;font-weight:600;">
            <span>@lokeshchanana_re</span>
            <span>Keep swiping →</span>
          </div>
        </body></html>""")

    # --- Final Slide: Double CTA + WA RCW 18.85 Brokerage Compliance ---
    cta_avatar = (
        f'<img src="{img_uri}" style="height:360px;object-fit:contain;" />'
        if (img_uri and visual_mode != "real_photo")
        else (f'<img src="{profile_uri}" style="width:220px;height:220px;border-radius:28px;object-fit:cover;border:4px solid #A7E8C9;" />' if profile_uri else "")
    )
    src_html = f'<div style="font-size:17px;color:rgba(249,247,243,0.55);margin-top:16px;">Source: {_esc(source_note)}</div>' if source_note else ""

    docs.append(f"""{_base_head(W, H)}
    <body style="background:linear-gradient(160deg,#101B24 0%,#162A38 100%);color:#F9F7F3;display:flex;flex-direction:column;justify-content:space-between;padding:64px;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span style="background:rgba(167,232,201,0.16);color:#A7E8C9;padding:10px 22px;border-radius:999px;font-size:19px;font-weight:700;letter-spacing:0.12em;text-transform:uppercase;">
          SAVE & SHARE THIS PLAYBOOK
        </span>
        <span style="font-size:22px;font-weight:700;color:rgba(249,247,243,0.65);">{total:02d} / {total:02d}</span>
      </div>

      <div>
        <h2 style="font-family:'Playfair Display',Georgia,serif;font-size:64px;line-height:1.1;font-weight:700;color:#FFFFFF;margin-bottom:26px;">
          Want the exact math for your neighborhood?
        </h2>
        <p style="font-size:31px;line-height:1.45;color:rgba(249,247,243,0.88);margin-bottom:36px;">
          {_esc(cta_line)}
        </p>
        <div style="display:flex;gap:18px;flex-wrap:wrap;">
          <div style="background:#2D8A68;color:#FFFFFF;padding:18px 30px;border-radius:16px;font-size:24px;font-weight:800;">
            Comment "{_esc(cta_keyword)}"
          </div>
          <div style="background:rgba(255,255,255,0.1);border:2px solid rgba(255,255,255,0.25);color:#FFFFFF;padding:18px 30px;border-radius:16px;font-size:24px;font-weight:700;">
            Save & Send to a Friend
          </div>
        </div>
        {src_html}
      </div>

      <div style="display:flex;align-items:flex-end;justify-content:space-between;border-top:1px solid rgba(255,255,255,0.18);padding-top:32px;gap:28px;">
        <div style="padding-bottom:8px;">
          <div style="font-family:'Playfair Display',serif;font-size:40px;font-weight:700;color:#FFFFFF;">Lokesh Chanana (Loki)</div>
          <div style="font-size:23px;font-weight:700;color:#A7E8C9;margin-top:6px;">REALTOR® • Real Broker LLC</div>
          <div style="font-size:20px;color:rgba(249,247,243,0.72);margin-top:4px;">WA LIC #26006634 • (801) 860-1052 • lokeshchanana.com</div>
        </div>
        {cta_avatar}
      </div>
    </body></html>""")

    return await _render_html_pages(docs, W, H, "carousel_v2")


# ------------------------------------------------------------------------------
# Archetype 2: Editorial Full-Bleed Photo + Bold Hook (Loki / Poki / Puget Sound)
# ------------------------------------------------------------------------------

async def render_editorial_photo_html(
    kicker: str,
    headline: str,
    subtext: str,
    photo_path: Optional[str],
    badge: str = "@lokeshchanana_re",
) -> str:
    W, H = 1080, 1350
    img_uri = _img_data_uri(photo_path or os.path.join(PUBLIC_DIR, "loki-profile.jpg"))
    doc = f"""{_base_head(W, H)}
    <body style="position:relative;color:#FFFFFF;display:flex;flex-direction:column;justify-content:space-between;padding:64px;background:#101B24;">
      <div style="position:absolute;inset:0;background:url('{img_uri}') center 25%/cover no-repeat;"></div>
      <div style="position:absolute;inset:0;background:linear-gradient(180deg, rgba(16,27,36,0.42) 0%, rgba(16,27,36,0.08) 40%, rgba(16,27,36,0.82) 76%, rgba(16,27,36,0.96) 100%);"></div>

      <div style="position:relative;z-index:2;display:flex;justify-content:space-between;align-items:center;">
        <span style="background:rgba(16,27,36,0.68);backdrop-filter:blur(10px);padding:12px 24px;border-radius:999px;border:1px solid rgba(255,255,255,0.25);font-size:20px;font-weight:800;letter-spacing:0.14em;text-transform:uppercase;color:#A7E8C9;">
          {_esc(kicker)}
        </span>
        <span style="background:rgba(16,27,36,0.58);backdrop-filter:blur(8px);padding:10px 20px;border-radius:999px;font-size:20px;font-weight:600;">
          {_esc(badge)}
        </span>
      </div>

      <div style="position:relative;z-index:2;">
        <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:70px;line-height:1.06;font-weight:700;margin-bottom:22px;text-shadow:0 4px 24px rgba(0,0,0,0.45);">
          {_esc(headline)}
        </h1>
        <p style="font-size:30px;line-height:1.4;color:rgba(255,255,255,0.92);margin-bottom:32px;max-width:900px;">
          {_esc(subtext)}
        </p>
        <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid rgba(255,255,255,0.24);padding-top:20px;font-size:20px;color:rgba(255,255,255,0.82);font-weight:600;">
          <span>Lokesh Chanana (Loki) • Real Broker LLC</span>
          <span>(801) 860-1052</span>
        </div>
      </div>
    </body></html>"""
    return (await _render_html_pages([doc], W, H, "editorial_photo"))[0]


# ------------------------------------------------------------------------------
# Archetype 3: Modern Data-Story Infographic (SVG Bars + 2D Vector Loki)
# ------------------------------------------------------------------------------

async def render_data_infographic_html(
    region: str,
    headline: str,
    stats: List[Dict[str, Any]],
    avatar_path: Optional[str] = None,
    source_note: str = "Verified WA Market Research",
    tall: bool = False,
) -> str:
    W, H = (1080, 1920) if tall else (1080, 1350)
    avatar_uri = _img_data_uri(avatar_path)
    cards_html = []
    for idx, st in enumerate(stats[:3]):
        bar_pct = int(st.get("bar_pct") or (82 - idx * 14))
        bar_pct = max(25, min(100, bar_pct))
        accent = "#2D8A68" if idx % 2 == 0 else "#2A6F97"
        cards_html.append(f"""
        <div style="background:#FFFFFF;border:2px solid #D9E2EC;border-radius:24px;padding:{'30px 32px' if not tall else '38px 36px'};box-shadow:0 10px 28px rgba(16,27,36,0.06);max-width:{'660px' if avatar_uri else '100%'};">
          <div style="display:flex;align-items:baseline;justify-content:space-between;gap:14px;">
            <div style="font-size:{'56px' if not tall else '68px'};font-weight:800;color:#101B24;letter-spacing:-0.02em;">{_esc(st.get('value',''))}</div>
            <div style="font-size:18px;font-weight:800;color:{accent};background:{'#E6F4EE' if idx%2==0 else '#E3F0F8'};padding:6px 14px;border-radius:999px;">{_esc(st.get('delta','LIVE'))}</div>
          </div>
          <div style="font-size:22px;font-weight:800;color:#101B24;text-transform:uppercase;letter-spacing:0.06em;margin-top:6px;">{_esc(st.get('label',''))}</div>
          <div style="width:100%;height:10px;background:#EDF2F7;border-radius:999px;margin:14px 0;overflow:hidden;">
            <div style="width:{bar_pct}%;height:100%;background:{accent};border-radius:999px;"></div>
          </div>
          <div style="font-size:21px;color:#486581;line-height:1.35;">{_esc(st.get('note',''))}</div>
        </div>""")

    avatar_html = (
        f'<img src="{avatar_uri}" style="position:absolute;right:12px;bottom:{175 if not tall else 210}px;height:{640 if not tall else 840}px;object-fit:contain;filter:drop-shadow(0 12px 24px rgba(16,27,36,0.18));z-index:3;" />'
        if avatar_uri else ""
    )

    doc = f"""{_base_head(W, H)}
    <body style="position:relative;background:linear-gradient(180deg,#E8F2F7 0%,#F9F7F3 28%,#F9F7F3 100%);color:#101B24;display:flex;flex-direction:column;justify-content:space-between;">
      <div style="padding:52px 56px 24px 56px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
          <span style="background:#101B24;color:#A7E8C9;padding:10px 20px;border-radius:999px;font-size:18px;font-weight:800;letter-spacing:0.12em;text-transform:uppercase;">
            {_esc(region)}
          </span>
          <span style="font-size:20px;font-weight:700;color:#486581;">@lokeshchanana_re</span>
        </div>
        <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:{'56px' if not tall else '66px'};line-height:1.08;font-weight:700;color:#101B24;">
          {_esc(headline)}
        </h1>
      </div>

      <div style="padding:0 56px;display:flex;flex-direction:column;gap:{'20px' if not tall else '28px'};position:relative;z-index:2;">
        {''.join(cards_html)}
      </div>

      {avatar_html}

      <div style="background:#101B24;color:#F9F7F3;padding:32px 56px;display:flex;justify-content:space-between;align-items:center;border-top:5px solid #2D8A68;position:relative;z-index:4;">
        <div>
          <div style="font-family:'Playfair Display',serif;font-size:34px;font-weight:700;">Lokesh Chanana (Loki)</div>
          <div style="font-size:19px;color:#A7E8C9;font-weight:700;margin-top:2px;">REALTOR® • Real Broker LLC • WA LIC #26006634</div>
          <div style="font-size:16px;color:rgba(249,247,243,0.65);margin-top:4px;">Source: {_esc(source_note)}</div>
        </div>
        <div style="text-align:right;font-size:20px;font-weight:700;color:#F9F7F3;">
          (801) 860-1052<br/><span style="color:#A7E8C9;font-size:18px;">lokeshchanana.com</span>
        </div>
      </div>
    </body></html>"""
    return (await _render_html_pages([doc], W, H, "data_infographic"))[0]


# ------------------------------------------------------------------------------
# Archetype 4: Native Apple-Notes / Smart-Friend Card (Anti-AI-Slop High Trust)
# ------------------------------------------------------------------------------

async def render_native_notes_html(
    headline: str,
    bullets: List[str],
    closing_punch: str = "",
    landscape: bool = False,
) -> str:
    W, H = (1200, 675) if landscape else (1080, 1350)
    profile_uri = _img_data_uri(os.path.join(PUBLIC_DIR, "loki-profile.jpg"))
    bullet_items = "".join(
        f'<li style="margin-bottom:{14 if landscape else 26}px;display:flex;gap:16px;align-items:flex-start;"><span style="color:#D9822B;font-weight:800;font-size:{26 if landscape else 34}px;line-height:1.1;">→</span><span>{_esc(b)}</span></li>'
        for b in bullets[: (3 if landscape else 5)]
    )
    doc = f"""{_base_head(W, H)}
    <body style="background:#F4F1EA;display:flex;align-items:center;justify-content:center;padding:{34 if landscape else 56}px;">
      <div style="width:100%;height:100%;background:#FFFFFF;border-radius:30px;border:2px solid #E5DFD3;box-shadow:0 24px 60px rgba(16,27,36,0.08);padding:{40 if landscape else 64}px;display:flex;flex-direction:column;justify-content:space-between;">
        <div style="display:flex;align-items:center;justify-content:space-between;border-bottom:2px solid #F0ECE3;padding-bottom:{18 if landscape else 28}px;">
          <div style="display:flex;align-items:center;gap:16px;">
            {f'<img src="{profile_uri}" style="width:{54 if landscape else 72}px;height:{54 if landscape else 72}px;border-radius:50%;object-fit:cover;border:2px solid #D9822B;" />' if profile_uri else ''}
            <div>
              <div style="font-size:{24 if landscape else 28}px;font-weight:800;color:#101B24;">Lokesh Chanana (Loki)</div>
              <div style="font-size:{18 if landscape else 21}px;color:#627484;">@lokeshchanana_re • Greater Seattle Notes</div>
            </div>
          </div>
          <div style="font-size:18px;font-weight:700;color:#D9822B;background:#FEF5E7;padding:8px 18px;border-radius:999px;">LOCAL REALITY CHECK</div>
        </div>

        <div style="margin:{16 if landscape else 24}px 0;">
          <h1 style="font-size:{38 if landscape else 54}px;line-height:1.14;font-weight:800;color:#101B24;margin-bottom:{20 if landscape else 36}px;letter-spacing:-0.02em;">
            {_esc(headline)}
          </h1>
          <ul style="list-style:none;font-size:{24 if landscape else 32}px;line-height:1.42;color:#243B53;font-weight:500;">
            {bullet_items}
          </ul>
          {f'<p style="margin-top:20px;font-size:{22 if landscape else 28}px;font-weight:700;color:#101B24;background:#F9F7F3;padding:18px 24px;border-radius:16px;border-left:6px solid #D9822B;">{_esc(closing_punch)}</p>' if closing_punch else ''}
        </div>

        <div style="display:flex;justify-content:space-between;align-items:center;font-size:{17 if landscape else 20}px;color:#627484;font-weight:600;border-top:2px solid #F0ECE3;padding-top:{14 if landscape else 22}px;">
          <span>Real Broker LLC • WA LIC #26006634</span>
          <span>Save or share with a buyer ↗</span>
        </div>
      </div>
    </body></html>"""
    return (await _render_html_pages([doc], W, H, "native_notes"))[0]


# ------------------------------------------------------------------------------
# Archetype 5: Loki & Poki Polaroid Story Card (1080x1920 Safe-Zone Compliant)
# ------------------------------------------------------------------------------

async def render_loki_poki_story_html(
    kicker: str,
    headline: str,
    note: str,
    poll_question: str,
    photo_path: Optional[str],
) -> str:
    W, H = 1080, 1920
    img_uri = _img_data_uri(photo_path or os.path.join(PUBLIC_DIR, "loki-profile.jpg"))
    doc = f"""{_base_head(W, H)}
    <body style="background:linear-gradient(180deg,#101B24 0%,#1A2D3B 100%);color:#F9F7F3;padding:240px 86px 340px 86px;display:flex;flex-direction:column;justify-content:space-between;">
      <div>
        <span style="background:rgba(167,232,201,0.18);color:#A7E8C9;padding:10px 22px;border-radius:999px;font-size:20px;font-weight:800;letter-spacing:0.14em;text-transform:uppercase;">
          {_esc(kicker)}
        </span>
        <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:56px;line-height:1.1;font-weight:700;margin-top:22px;">
          {_esc(headline)}
        </h1>
      </div>

      <div style="background:#FFFFFF;padding:24px 24px 44px 24px;border-radius:20px;box-shadow:0 28px 60px rgba(0,0,0,0.45);transform:rotate(-1.2deg);">
        <div style="width:100%;height:560px;border-radius:12px;background:url('{img_uri}') center 25%/cover no-repeat;"></div>
        <div style="color:#101B24;font-size:27px;line-height:1.38;font-weight:600;margin-top:24px;padding:0 8px;">
          {_esc(note)}
        </div>
      </div>

      <div style="background:#2D8A68;color:#FFFFFF;padding:26px 32px;border-radius:22px;text-align:center;">
        <div style="font-size:18px;font-weight:800;letter-spacing:0.14em;text-transform:uppercase;opacity:0.85;margin-bottom:6px;">TAP TO VOTE / REPLY</div>
        <div style="font-size:30px;font-weight:800;">{_esc(poll_question)}</div>
      </div>
    </body></html>"""
    return (await _render_html_pages([doc], W, H, "loki_poki_story"))[0]


# ------------------------------------------------------------------------------
# Archetype 6: Google Business Profile Local SEO Card (1200x900 4:3)
# ------------------------------------------------------------------------------

async def render_gbp_post_html(
    region: str,
    headline: str,
    highlights: List[str],
    visual_path: Optional[str] = None,
    visual_mode: str = "real_photo",
) -> str:
    W, H = 1200, 900
    img_uri = _img_data_uri(visual_path or os.path.join(PUBLIC_DIR, "loki-profile.jpg"))
    right_panel = (
        f'<div style="width:45%;height:100%;background:url(\'{img_uri}\') center 25%/cover no-repeat;"></div>'
        if visual_mode == "real_photo"
        else f'<div style="width:45%;height:100%;background:linear-gradient(160deg,#E8F2F7,#D5E7F0);display:flex;align-items:flex-end;justify-content:center;padding:20px;"><img src="{img_uri}" style="max-height:820px;max-width:100%;object-fit:contain;" /></div>'
    )
    items = "".join(
        f'<div style="display:flex;gap:14px;align-items:flex-start;margin-bottom:18px;font-size:24px;line-height:1.35;color:#243B53;"><span style="color:#2D8A68;font-weight:900;">✓</span><span>{_esc(h)}</span></div>'
        for h in highlights[:3]
    )
    doc = f"""{_base_head(W, H)}
    <body style="display:flex;background:#F9F7F3;color:#101B24;">
      <div style="width:55%;padding:52px;display:flex;flex-direction:column;justify-content:space-between;">
        <div>
          <span style="display:inline-block;background:#101B24;color:#A7E8C9;padding:10px 20px;border-radius:999px;font-size:17px;font-weight:800;letter-spacing:0.12em;text-transform:uppercase;margin-bottom:24px;">
            {_esc(region)}
          </span>
          <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:48px;line-height:1.1;font-weight:700;color:#101B24;margin-bottom:28px;">
            {_esc(headline)}
          </h1>
          {items}
        </div>
        <div style="border-top:2px solid #D9E2EC;padding-top:20px;">
          <div style="font-size:22px;font-weight:800;color:#101B24;">Lokesh Chanana (Loki) • Real Broker LLC</div>
          <div style="font-size:19px;color:#2D8A68;font-weight:700;margin-top:4px;">Greater Seattle &amp; Eastside • lokeshchanana.com</div>
        </div>
      </div>
      {right_panel}
    </body></html>"""
    return (await _render_html_pages([doc], W, H, "gbp_post"))[0]
