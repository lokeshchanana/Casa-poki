"""
Leo Bennett v3 — Non-Monotonous Bespoke Visual Studio & Headless Chromium Renderer
==================================================================================
Eliminates repetitive fixed templates & boxy "flashcard/PPT" designs via three engines:
  1. Dynamic Per-Post Art Direction (`render_bespoke_creative_html`):
     Leo Bennett crafts bespoke, one-of-a-kind HTML5/CSS3/inline-SVG visual layouts per
     post across 8+ distinct editorial visual moods (never repeating the last 4 styles).
  2. Runtime AI Image Generation (`generate_bespoke_social_image`):
     Generates original PNW editorial illustrations / humor artwork via `agy` saved to
     `/tank/social/generated/` and composites crisp magazine typography over them.
  3. Multi-Theme Editorial Renderers (with Loki & Poki real photos + 12 expressive
     transparent 2D Loki vector avatars) — ZERO fake UI buttons, ZERO PPT bloat.
"""

import asyncio
import base64
import html
import json
import logging
import os
import random
import re
import shutil
import uuid
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("social_html_studio")

SOCIAL_DIR = os.environ.get("SOCIAL_STORAGE_DIR", "/tank/social")
RENDERS_DIR = os.path.join(SOCIAL_DIR, "renders")
GENERATED_DIR = os.path.join(SOCIAL_DIR, "generated")
FONTS_DIR = os.path.join(SOCIAL_DIR, "fonts")
CHROMIUM_PATH = os.environ.get("CHROMIUM_PATH", "/usr/bin/chromium")
AGY_PATH = os.environ.get("AGY_PATH", "/usr/local/bin/agy")
AGY_SANDBOX_CWD = "/tmp/agy_agent_empty"
os.makedirs(AGY_SANDBOX_CWD, exist_ok=True)

PUBLIC_DIR = (
    "/workspace/real-estate-public"
    if os.path.isdir("/workspace/real-estate-public")
    else "/home/lokesh/Casa-poki/real-estate/public"
)

# Diverse PNW Editorial Palettes & Style Moods (rotates cleanly to avoid monotony)
VISUAL_STYLES: List[Dict[str, Any]] = [
    {
        "id": "pnw_magazine_editorial",
        "label": "PNW Magazine Cover",
        "bg": "#111D25",
        "surface": "#182934",
        "ink": "#F7F4EE",
        "muted": "#B5C4CE",
        "accent": "#E8B95B",
        "accent2": "#59B88F",
        "vibe": "Warm Architectural Digest / Seattle magazine cover with bold editorial serif contrast",
    },
    {
        "id": "warm_newsprint_pullquote",
        "label": "Newsprint Pull-Quote",
        "bg": "#F4EFE6",
        "surface": "#FFFFFF",
        "ink": "#16202A",
        "muted": "#5A6772",
        "accent": "#B85C38",
        "accent2": "#2A6B57",
        "vibe": "Tactile Sunday newspaper / Kinfolk editorial pull-quote with hairline dividers and crisp masthead stamp",
    },
    {
        "id": "emerald_swiss_data",
        "label": "Emerald Swiss Data Poster",
        "bg": "#0F2922",
        "surface": "#16382F",
        "ink": "#F6F7F4",
        "muted": "#A9C4BA",
        "accent": "#7EE0B5",
        "accent2": "#F4C95D",
        "vibe": "Clean Swiss typographic data poster with oversized numbers, custom SVG bar/trend sparklines, and generous whitespace",
    },
    {
        "id": "puget_fog_minimalist",
        "label": "Puget Fog Minimalist",
        "bg": "#E9EFF2",
        "surface": "#FFFFFF",
        "ink": "#13222E",
        "muted": "#516473",
        "accent": "#22668D",
        "accent2": "#D97742",
        "vibe": "Airy Pacific Northwest coastal mist minimalism with calm slate typography and clean asymmetric geometry",
    },
    {
        "id": "terracotta_warm_story",
        "label": "Warm Cedar & Sand",
        "bg": "#FAF3E8",
        "surface": "#FFFDF9",
        "ink": "#231F1E",
        "muted": "#6B6059",
        "accent": "#C85A32",
        "accent2": "#2E6F5E",
        "vibe": "Sunlit cedar-and-cream West Coast lifestyle editorial with warm human feel",
    },
    {
        "id": "comic_humor_panel",
        "label": "Illustrated Humor Panel",
        "bg": "#FFF8E7",
        "surface": "#FFFFFF",
        "ink": "#18222F",
        "muted": "#52606D",
        "accent": "#E85D4A",
        "accent2": "#2D8A68",
        "vibe": "Playful editorial New Yorker / comic-panel humor layout with expressive speech bubble, crisp dark ink border, and punchy comedic beat",
    },
    {
        "id": "midnight_gold_brief",
        "label": "Puget Dusk Spotlight",
        "bg": "#151A26",
        "surface": "#1F2636",
        "ink": "#F8F6F0",
        "muted": "#A3AEBF",
        "accent": "#F3B65B",
        "accent2": "#6AC4A6",
        "vibe": "Sleek evening Puget Sound dusk aesthetic with crisp golden accents and high-contrast pull stats",
    },
    {
        "id": "polaroid_pnw_scrapbook",
        "label": "Polaroid PNW Scrapbook",
        "bg": "#202A2E",
        "surface": "#FAF8F4",
        "ink": "#172026",
        "muted": "#606E78",
        "accent": "#3C9975",
        "accent2": "#E09F3E",
        "vibe": "Tactile film-photo Polaroid scrapbook layout ideal for authentic Loki & Poki moments and Western WA local gems",
    },
]

STYLE_BY_ID = {s["id"]: s for s in VISUAL_STYLES}


def pick_fresh_visual_style(
    recent_styles: Optional[List[str]] = None,
    preferred_style: str = "",
    post_category: str = "market_update",
    visual_mode: str = "bespoke_html",
) -> Dict[str, Any]:
    """Selects a visual mood that NEVER repeats the last 4 posts' visual styles."""
    recent = set((recent_styles or [])[:4])
    if preferred_style and preferred_style in STYLE_BY_ID and preferred_style not in recent:
        return STYLE_BY_ID[preferred_style]

    # Bias natural matches while strictly avoiding recent styles
    if post_category == "ig_reminder_humor":
        priority_ids = ["comic_humor_panel", "terracotta_warm_story", "polaroid_pnw_scrapbook", "warm_newsprint_pullquote"]
    elif post_category == "ig_reminder_local":
        priority_ids = ["polaroid_pnw_scrapbook", "pnw_magazine_editorial", "terracotta_warm_story", "puget_fog_minimalist"]
    elif visual_mode == "real_photo":
        priority_ids = ["pnw_magazine_editorial", "polaroid_pnw_scrapbook", "terracotta_warm_story", "warm_newsprint_pullquote"]
    else:
        priority_ids = ["emerald_swiss_data", "warm_newsprint_pullquote", "puget_fog_minimalist", "midnight_gold_brief", "pnw_magazine_editorial", "terracotta_warm_story"]

    for sid in priority_ids:
        if sid not in recent and sid in STYLE_BY_ID:
            return STYLE_BY_ID[sid]

    unused = [s for s in VISUAL_STYLES if s["id"] not in recent]
    return random.choice(unused) if unused else VISUAL_STYLES[0]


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


def _highlight_cover_headline(text: str, accent: str = "#F6C453") -> str:
    raw = str(text or "").strip()
    if not raw:
        return ""
    m = re.search(
        r"(\$[\d,]+(?:\.\d+)?[kKmM]?|\d+(?:\.\d+)?%?|\b(?:Seattle|Bellevue|Eastside|King County|Pierce County|Thurston County|Snohomish County|Tacoma|Olympia|Everett|Kirkland|Redmond|Bothell|Renton|Kent|Poki)\b)",
        raw,
        re.I,
    )
    if m:
        s, e = m.span()
        return f'{_esc(raw[:s])}<span style="color:{accent};">{_esc(raw[s:e])}</span>{_esc(raw[e:])}'
    words = raw.split()
    if len(words) >= 4:
        return f'{_esc(" ".join(words[:-2]))} <span style="color:{accent};">{_esc(" ".join(words[-2:]))}</span>'
    return _esc(raw)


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


def _sanitize_bespoke_fragment(fragment: str) -> str:
    """Strip unsafe scripts or external network calls from LLM-authored HTML fragments."""
    cleaned = re.sub(r"<script[\s\S]*?</script>", "", fragment or "", flags=re.I)
    cleaned = re.sub(r"on[a-z]+\s*=\s*(['\"]).*?\1", "", cleaned, flags=re.I)
    cleaned = re.sub(r"url\(['\"]?https?://[^)'\"]+['\"]?\)", "none", cleaned, flags=re.I)
    cleaned = re.sub(r"<img[^>]+src=['\"]https?://[^'\"]+['\"][^>]*>", "", cleaned, flags=re.I)
    return cleaned.strip()


# ------------------------------------------------------------------------------
# Engine 1: Bespoke Dynamic Per-Post Art Direction via agy -> Chromium Retina PNG
# ------------------------------------------------------------------------------

async def render_clean_holiday_card_html(
    headline: str,
    subheadline: str,
    photo_path: Optional[str],
    style: Dict[str, Any],
    width: int = 1080,
    height: int = 1350,
    kicker: str = "SEASON'S GREETINGS",
    platform: str = "instagram_post",
) -> str:
    """
    Renders a clean, full-bleed minimal editorial holiday/greeting card.
    ZERO bullet boxes, ZERO overlapping decorative SVGs, balanced full-bleed framing.
    """
    img_uri = _img_data_uri(photo_path)
    is_twitter = platform == "twitter"
    bg = style.get("bg", "#1B2A28")
    accent = style.get("accent", "#F4C95D")
    sig_html = (
        '<div style="font-size:20px;letter-spacing:0.06em;color:rgba(255,255,255,0.82);font-weight:500;">@lokeshchanana_re</div>'
        if is_twitter
        else '<div style="font-size:21px;letter-spacing:0.04em;color:rgba(255,255,255,0.88);font-weight:500;">Lokesh Chanana (Loki) &bull; Real Broker LLC</div>'
    )
    img_block = (
        f'<img src="{img_uri}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center center;" />'
        if img_uri
        else f'<div style="position:absolute;inset:0;background:radial-gradient(circle at 30% 25%, {accent}33, {bg} 70%);"></div>'
    )
    pad = "56px 64px" if is_twitter else "68px 72px"
    h_size = "54px" if is_twitter else "68px"
    sub_size = "26px" if is_twitter else "31px"

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {width}px; height: {height}px; overflow: hidden; background: {bg}; font-family: 'Plus Jakarta Sans', sans-serif; }}
  .canvas {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; }}
  .scrim {{ position: absolute; inset: 0; background: linear-gradient(180deg, rgba(12,18,18,0.28) 0%, rgba(12,18,18,0.0) 32%, rgba(12,18,18,0.22) 55%, rgba(12,18,18,0.86) 100%); }}
  .top {{ position: absolute; top: 0; left: 0; right: 0; padding: {pad}; display: flex; justify-content: space-between; align-items: center; z-index: 2; }}
  .kicker {{ font-size: 18px; letter-spacing: 0.22em; text-transform: uppercase; color: {accent}; font-weight: 600; text-shadow: 0 2px 10px rgba(0,0,0,0.45); }}
  .handle {{ font-size: 19px; color: rgba(255,255,255,0.9); font-weight: 500; text-shadow: 0 2px 10px rgba(0,0,0,0.45); }}
  .bottom {{ position: absolute; bottom: 0; left: 0; right: 0; padding: {pad}; z-index: 2; display: flex; flex-direction: column; gap: 18px; }}
  h1 {{ font-family: 'Playfair Display', Georgia, serif; font-size: {h_size}; line-height: 1.08; color: #FFFFFF; font-weight: 600; max-width: 920px; text-shadow: 0 4px 20px rgba(0,0,0,0.35); }}
  .sub {{ font-size: {sub_size}; line-height: 1.38; color: rgba(255,255,255,0.92); font-weight: 400; max-width: 860px; }}
  .rule {{ width: 64px; height: 2px; background: {accent}; margin: 4px 0; }}
  .foot {{ display: flex; justify-content: space-between; align-items: center; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.22); }}
  .loc {{ font-size: 19px; color: rgba(255,255,255,0.78); font-style: italic; font-family: 'Playfair Display', Georgia, serif; }}
</style>
</head>
<body>
  <div class="canvas">
    {img_block}
    <div class="scrim"></div>
    <div class="top">
      <div class="handle">@lokeshchanana_re</div>
      <div class="kicker">{kicker}</div>
    </div>
    <div class="bottom">
      <div class="rule"></div>
      <h1>{headline}</h1>
      <div class="sub">{subheadline}</div>
      <div class="foot">
        {sig_html}
        <div class="loc">Western Washington</div>
      </div>
    </div>
  </div>
</body>
</html>"""
    out_path = os.path.join(RENDERS_DIR, f"holiday_clean_{uuid.uuid4().hex[:8]}.png")
    await _render_html_to_png(html, out_path, width=width, height=height)
    return out_path


async def render_bespoke_creative_html(
    headline: str,
    subheadline: str,
    key_points: List[str],
    style: Dict[str, Any],
    width: int = 1080,
    height: int = 1350,
    visual_path: Optional[str] = None,
    visual_mode: str = "animated_avatar",
    source_note: str = "",
    kicker: str = "WASHINGTON REAL ESTATE",
    art_direction_hint: str = "",
    platform: str = "instagram_post",
    use_agy: bool = True,
) -> Optional[str]:
    """
    Generates a genuinely unique, one-of-a-kind HTML5/CSS3/inline-SVG composition for THIS post
    using Leo Bennett (`agy`), avoiding repetitive templates. Returns path to rendered PNG or None.
    """
    if not use_agy or not os.path.exists(AGY_PATH):
        return None

    img_uri = _img_data_uri(visual_path)
    profile_uri = _img_data_uri(os.path.join(PUBLIC_DIR, "loki-profile.jpg"))
    is_twitter = platform == "twitter"

    visual_instructions = ""
    if img_uri:
        if visual_mode == "real_photo" or visual_mode == "ai_generated":
            visual_instructions = (
                "An authentic photo/artwork is available via placeholder `{{VISUAL_URI}}`. "
                "Feature it prominently (full-bleed with tasteful scrim, clean magazine frame, or balanced split — vary the composition!). "
                "NEVER squash or distort aspect ratio (always use object-fit:cover). Choose `object-position` to match the frame: use `center center` for horizontal/wide crops (so lower subjects like dogs/Poki aren't cut off!) and `center 30%` for vertical portraits — NEVER shove subjects to the bottom edge with huge dead headroom! "
                "CRITICAL: NEVER place `position: absolute` decorative SVGs, stars, dots, rays, or arcs near text, handles, or photo borders where they can overlap!"
            )
        else:
            visual_instructions = (
                "A crisp transparent-background 2D vector illustration of Lokesh (Loki) is available via `{{VISUAL_URI}}`. "
                "Integrate `<img src=\"{{VISUAL_URI}}\" style=\"object-fit:contain;...\" />` cleanly so it complements typography without overlapping or hiding any text!"
            )
    else:
        visual_instructions = (
            "No photo/avatar is attached — design a museum-grade typographic + custom inline `<svg>` editorial composition "
            "(subtle geometric shapes, minimal PNW mountain/skyline accent, crisp custom SVG chart or callout graphic)."
        )

    footer_rule = (
        "X/TWITTER RULE: Do NOT put Lokesh Chanana or Real Broker LLC signature on the graphic. Keep only a subtle `@lokeshchanana_re` and the verified source credit."
        if is_twitter
        else "Keep top clean with `@lokeshchanana_re` (no heavy letterhead logo box). Place a subtle, refined footer line with source credit (if provided) and `Lokesh Chanana (Loki) • Real Broker LLC`."
    )

    points_txt = "\n".join(f"- {p}" for p in key_points[: (1 if is_twitter else 2)]) if key_points else "- Keep layout airy with generous breathing room."
    source_rule = f"Verified Source Credit to display subtly: `Source: {source_note}`" if source_note else "No external source needed (engagement/humor post)."

    readability_rules = (
        f"""MOBILE-FIRST X/TWITTER READABILITY RULES ({width}x{height} 16:9 — CRITICAL):
- 16:9 LANDSCAPE DENSITY CAP: A 1200x675 card shrinks to ~360px wide on phones. Show ONE clear focal point: either (A) 1 bold headline + 1 clean hero stat/chart, OR (B) 1 bold headline + 1 short punchline (<=15 words). NEVER cram multiple bullet lists, 3 stat pills, AND a chart onto one 16:9 card, and NEVER repeat the same stat twice!
- SAFE ZONES: Keep at least `64px` outer padding on ALL 4 sides.
- MINIMUM FONT SIZES: Main Headline MUST be `>=52px` (54-64px ideal). Any supporting text or chart labels MUST be `>=28px` (28-34px ideal). Use Bold/SemiBold weights so text stays crisp under X's image compression (no thin/light fonts).
- HIGH CONTRAST & 2 FONTS MAX: Use ONLY `'Playfair Display'` (headlines) + `'Plus Jakarta Sans'` (body) with stark contrast suitable for both X Dark Mode and Light Mode."""
        if is_twitter
        else f"""MOBILE-FIRST INSTAGRAM READABILITY RULES ({width}x{height} 4:5 — CRITICAL):
- 3-SECOND RULE: People scan on phones in <3 seconds. NEVER build a cramped desktop broadsheet or multi-column wall of text!
- SAFE ZONES: Keep at least `80px` outer padding on ALL 4 sides so Instagram UI overlays never clip text.
- MINIMUM FONT SIZES: Main Headline MUST be `>=60px` (64-78px ideal). Supporting/body text MUST be `>=34px` (36-42px ideal). Never use tiny `14px-22px` paragraphs!
- DENSITY CAP: Show AT MOST 1-2 short, scannable beats (10-18 words each) OR 1 hero stat/callout. NEVER repeat the same stat multiple times on the same image.
- HIGH CONTRAST & 2 FONTS MAX: Use ONLY `'Playfair Display'` (headlines) + `'Plus Jakarta Sans'` (body). Text over photos MUST sit on a dark scrim (`rgba(16,27,36,0.75)`) or solid high-contrast block."""
    )

    prompt = f"""You are Leo Bennett, award-winning Editorial Visual Designer for Lokesh Chanana Real Estate (Greater Seattle / Puget Sound, WA).
Create a ONE-OF-A-KIND, visually striking HTML+CSS+inline-SVG social media artwork rendered at EXACTLY {width}x{height}px.

{readability_rules}

ANTI-MONOTONY & QUALITY RULES:
- DO NOT make it look like a boring flashcard, generic Canva box, or PowerPoint slide!
- NO fake UI buttons (NEVER draw fake "Save & Send" or "Comment GUIDE" buttons!).
- ZERO clipped text, ZERO overlapping text, and generous whitespace.
- Use ONLY inline CSS & inline `<svg>` (NO external URLs, NO `<script>`, NO Google Fonts `<link>`).
- Use `{{VISUAL_URI}}` for the main visual (if instructed) and `{{PROFILE_URI}}` optionally for a tiny circular avatar badge.

VISUAL MOOD FOR THIS POST:
- Style ID: {style['id']} ({style['label']})
- Aesthetic direction: {style['vibe']}
- Palette: bg={style['bg']}, surface={style['surface']}, ink={style['ink']}, muted={style['muted']}, accent={style['accent']}, accent2={style['accent2']}
- Extra art direction from team: {art_direction_hint or 'Surprise us with crisp modern editorial balance.'}

{visual_instructions}
{footer_rule}
{source_rule}

CONTENT TO VISUALIZE:
- Kicker tag: {kicker}
- Main Headline: {headline}
- Subheadline / Punchline: {subheadline}
- Key points / data beats:
{points_txt}

Return ONLY a JSON object with a single key `body_html` containing the inner HTML of `<body style="...">...</body>` (must be a complete `<body ...>...</body>` element sized {width}x{height}px):
```json
{{"body_html": "<body style=\\"...\\">...</body>"}}
```"""

    cmd = [
        AGY_PATH,
        "-p", prompt,
        "--output-format", "json",
        "--model", os.environ.get("AGY_MODEL_BALANCED", "gemini-4-hydrogen-medium"),
        "--disable-slash-commands",
        "--dangerously-skip-permissions",
    ]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=AGY_SANDBOX_CWD,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=75)
        raw = stdout.decode("utf-8", errors="ignore").strip()
        if not raw:
            return None
        outer = json.loads(raw)
        resp_text = outer.get("response") or raw
        m = re.search(r"```json\s*(\{[\s\S]*?\})\s*```", resp_text)
        blob = m.group(1) if m else resp_text[resp_text.find("{") : resp_text.rfind("}") + 1]
        data = json.loads(blob)
        body_html = _sanitize_bespoke_fragment(data.get("body_html") or "")
        if not body_html or "<body" not in body_html.lower():
            return None

        # Inject local data URIs safely
        body_html = body_html.replace("{{VISUAL_URI}}", img_uri).replace("{{PROFILE_URI}}", profile_uri)
        # Ensure we didn't leave empty src="" broken img icons if no visual was provided
        if not img_uri:
            body_html = re.sub(r'<img[^>]*src=["\']\s*["\'][^>]*>', "", body_html, flags=re.I)

        full_doc = f"{_base_head(width, height)}\n{body_html}\n</html>"
        paths = await _render_html_pages([full_doc], width, height, f"bespoke_{style['id'][:12]}")
        return paths[0] if paths else None
    except Exception as e:
        logger.warning(f"Bespoke creative HTML render skipped, using multi-theme fallback: {e}")
        return None


# ------------------------------------------------------------------------------
# Engine 2: Runtime AI Image Generation via agy (`image-generator` subagent)
# ------------------------------------------------------------------------------

async def generate_bespoke_social_image(
    image_prompt: str,
    aspect_hint: str = "4:5 vertical editorial",
    ref_image_path: Optional[str] = None,
    timeout_sec: int = 120,
) -> Optional[str]:
    """
    Asks `agy` to generate a bespoke, text-free original image via its built-in
    `image-generator` subagent and copies it into `/tank/social/generated/`.

    Supports both:
      - Brand-new images from scratch (`ref_image_path=None`)
      - Reference-based edits/modifications of an existing photo or avatar (`ref_image_path` set)
    """
    if not image_prompt or not os.path.exists(AGY_PATH):
        return None
    os.makedirs(GENERATED_DIR, exist_ok=True)
    slug = f"ai_art_{uuid.uuid4().hex[:10]}"

    has_ref = bool(ref_image_path and os.path.exists(ref_image_path))
    if has_ref:
        task_line = (
            f"Use your `image-generator` subagent to edit/re-imagine the provided reference image into a single crisp, tasteful "
            f"{aspect_hint} editorial visual with ZERO embedded text, ZERO watermarks, and ZERO distorted faces.\n"
            f"Reference Image (preserve subject likeness, identity, proportions, and natural details closely; modify setting/outfit/pose/mood as requested in the Visual Brief): {ref_image_path}"
        )
    else:
        task_line = (
            f"Use your `image-generator` subagent to generate a brand-new, crisp, tasteful {aspect_hint} editorial visual "
            f"from scratch with ZERO embedded text, ZERO watermarks, and ZERO distorted faces."
        )

    prompt = (
        f"{task_line}\n"
        f"Prompting Rules: Match the exact subject requested in the Visual Brief (do NOT default to houses or real estate unless requested). "
        f"Avoid vague buzzwords ('cinematic', 'realistic', '8k'); use explicit lens/framing "
        f"(e.g. 35mm editorial or 50mm food photography), natural lighting, and grounded color grading.\n"
        f"Visual Brief: {image_prompt}\n"
        f"Reply ONLY with a JSON object containing the exact absolute file path returned by image-generator: "
        f'{{"image_path": "/absolute/path/to/generated.png"}}'
    )
    cmd = [
        AGY_PATH,
        "-p", prompt,
        "--output-format", "json",
        "--model", os.environ.get("AGY_MODEL_FAST", "gemini-4-hydrogen-medium"),
        "--disable-slash-commands",
        "--dangerously-skip-permissions",
    ]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=AGY_SANDBOX_CWD,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_sec)
        raw = stdout.decode("utf-8", errors="ignore").strip()
        err = stderr.decode("utf-8", errors="ignore").strip()
        if proc.returncode != 0:
            logger.warning(f"AI image generation failed (rc={proc.returncode}): {err[:400] or raw[:400]}")
        if not raw:
            return None
        try:
            outer = json.loads(raw)
            resp_text = outer.get("response") or raw
        except Exception:
            resp_text = raw

        src_path = ""
        m = re.search(r"```json\s*(\{[\s\S]*?\})\s*```", resp_text)
        blob = m.group(1) if m else (
            resp_text[resp_text.find("{") : resp_text.rfind("}") + 1]
            if "{" in resp_text and "}" in resp_text
            else ""
        )
        if blob:
            try:
                data = json.loads(blob)
                src_path = (data.get("image_path") or "").strip()
            except Exception:
                pass
        if not src_path:
            path_m = re.search(r"(/[^\s\"'`<>]+\.(?:png|jpe?g|webp))", resp_text, re.I)
            if path_m:
                src_path = path_m.group(1).strip()

        if src_path and os.path.exists(src_path):
            ext = os.path.splitext(src_path)[1].lower() or ".png"
            dest = os.path.join(GENERATED_DIR, f"{slug}{ext}")
            shutil.copy2(src_path, dest)
            logger.info(f"AI image generated ({'ref-edit' if has_ref else 'scratch'}): {dest}")
            return dest
        logger.warning(f"AI image generation returned no readable file path: {resp_text[:300]}")
    except Exception as e:
        logger.warning(f"Runtime AI image generation skipped: {e}")
    return None


# ------------------------------------------------------------------------------
# Engine 3: Multi-Theme High-Craft Editorial Fallbacks (No Monotonous Boxy Cards)
# ------------------------------------------------------------------------------

async def render_editorial_poster_html(
    kicker: str,
    headline: str,
    subheadline: str,
    bullets: List[str],
    style: Optional[Dict[str, Any]] = None,
    visual_path: Optional[str] = None,
    visual_mode: str = "animated_avatar",
    source_note: str = "",
    landscape: bool = False,
    omit_signature: bool = False,
) -> str:
    """
    Flexible multi-theme single-frame editorial visual (4:5 IG or 16:9 X).
    Adapts layout dynamically based on style (`comic_humor_panel`, `warm_newsprint_pullquote`,
    `pnw_magazine_editorial`, `emerald_swiss_data`, `polaroid_pnw_scrapbook`, etc.).
    """
    st = style or VISUAL_STYLES[0]
    W, H = (1200, 675) if landscape else (1080, 1350)
    img_uri = _img_data_uri(visual_path)
    profile_uri = _img_data_uri(os.path.join(PUBLIC_DIR, "loki-profile.jpg"))
    sid = st["id"]

    # Comic / Humor Panel Layout
    if sid == "comic_humor_panel" and not landscape:
        char_html = ""
        if img_uri and visual_mode in ("real_photo", "ai_generated"):
            char_html = f'<div style="width:100%;height:560px;border-radius:20px;border:4px solid #18222F;background:url(\'{img_uri}\') center 25%/cover no-repeat;box-shadow:10px 10px 0 #18222F;"></div>'
        elif img_uri:
            char_html = f'<div style="display:flex;justify-content:center;align-items:flex-end;height:520px;background:#FFFDF7;border:4px solid #18222F;border-radius:20px;box-shadow:10px 10px 0 #18222F;overflow:hidden;"><img src="{img_uri}" style="height:490px;object-fit:contain;" /></div>'

        punch = subheadline or (bullets[0] if bullets else "")
        doc = f"""{_base_head(W, H)}
        <body style="background:{st['bg']};color:{st['ink']};padding:56px;display:flex;flex-direction:column;justify-content:space-between;">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span style="background:{st['accent']};color:#FFFFFF;padding:10px 22px;border-radius:999px;font-size:19px;font-weight:800;letter-spacing:0.12em;text-transform:uppercase;border:3px solid #18222F;">{_esc(kicker)}</span>
            <span style="font-size:21px;font-weight:700;color:{st['muted']};">@lokeshchanana_re</span>
          </div>

          <div style="background:#FFFFFF;border:4px solid #18222F;border-radius:26px;padding:38px 42px;box-shadow:10px 10px 0 #18222F;position:relative;">
            <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:56px;line-height:1.08;font-weight:700;color:{st['ink']};">
              {_esc(headline)}
            </h1>
            {f'<p style="margin-top:18px;font-size:28px;line-height:1.38;color:{st["muted"]};font-weight:500;">{_esc(punch)}</p>' if punch else ''}
          </div>

          {char_html}

          <div style="display:flex;justify-content:space-between;align-items:center;font-size:19px;font-weight:700;color:{st['muted']};border-top:2px solid rgba(24,34,47,0.16);padding-top:18px;">
            <span>{'' if omit_signature else 'Lokesh Chanana (Loki) • Real Broker LLC'}</span>
            <span>{_esc(source_note) if source_note else 'Western Washington Real Estate'}</span>
          </div>
        </body></html>"""
        return (await _render_html_pages([doc], W, H, "editorial_comic"))[0]

    # Newsprint Pull-Quote Layout
    if sid == "warm_newsprint_pullquote":
        pts_html = "".join(
            f'<div style="display:flex;gap:16px;align-items:flex-start;margin-bottom:{14 if landscape else 22}px;font-size:{22 if landscape else 28}px;line-height:1.38;color:{st["ink"]};">'
            f'<span style="color:{st["accent"]};font-weight:800;">●</span><span>{_esc(b)}</span></div>'
            for b in bullets[: (2 if landscape else 3)]
        )
        side_img = ""
        if img_uri:
            if visual_mode in ("real_photo", "ai_generated"):
                side_img = f'<div style="width:{"340px" if landscape else "100%"};height:{"100%" if landscape else "320px"};border-radius:14px;background:url(\'{img_uri}\') center 25%/cover no-repeat;flex-shrink:0;"></div>'
            else:
                side_img = f'<img src="{img_uri}" style="position:absolute;right:24px;bottom:{"56px" if landscape else "90px"};height:{"430px" if landscape else "490px"};object-fit:contain;pointer-events:none;" />'

        doc = f"""{_base_head(W, H)}
        <body style="position:relative;background:{st['bg']};color:{st['ink']};padding:{42 if landscape else 64}px;display:flex;flex-direction:column;justify-content:space-between;">
          <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid {st['ink']};padding-bottom:16px;">
            <span style="font-size:19px;font-weight:800;letter-spacing:0.16em;text-transform:uppercase;color:{st['accent']};">{_esc(kicker)}</span>
            <span style="font-size:19px;font-weight:600;color:{st['muted']};">@lokeshchanana_re</span>
          </div>

          <div style="display:flex;flex-direction:{"row" if (landscape and visual_mode in ("real_photo","ai_generated") and img_uri) else "column"};gap:32px;flex:1;justify-content:center;padding:24px 0;max-width:{"680px" if (img_uri and visual_mode == "animated_avatar") else "100%"};">
            <div style="flex:1;display:flex;flex-direction:column;justify-content:center;">
              <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:{44 if landscape else 66}px;line-height:1.06;font-weight:700;margin-bottom:20px;">
                {_highlight_cover_headline(headline, st['accent'])}
              </h1>
              {f'<p style="font-size:{22 if landscape else 29}px;line-height:1.4;color:{st["muted"]};margin-bottom:22px;">{_esc(subheadline)}</p>' if subheadline else ''}
              {pts_html}
            </div>
            {side_img if visual_mode in ("real_photo", "ai_generated") else ''}
          </div>
          {side_img if visual_mode not in ("real_photo", "ai_generated") else ''}

          <div style="display:flex;justify-content:space-between;align-items:center;border-top:2px solid rgba(22,32,42,0.2);padding-top:16px;font-size:18px;color:{st['muted']};font-weight:600;position:relative;z-index:2;">
            <span>{'' if omit_signature else 'Lokesh Chanana (Loki) • Real Broker LLC'}</span>
            <span>{f'Source: {_esc(source_note)}' if source_note else ''}</span>
          </div>
        </body></html>"""
        return (await _render_html_pages([doc], W, H, "editorial_newsprint"))[0]

    # Full-Bleed Magazine Cover / General Multi-Theme Editorial
    if img_uri and visual_mode in ("real_photo", "ai_generated"):
        bg_layer = f"""
        <div style="position:absolute;inset:0;background:url('{img_uri}') center 25%/cover no-repeat;"></div>
        <div style="position:absolute;inset:0;background:linear-gradient(180deg, rgba(14,22,30,0.48) 0%, rgba(14,22,30,0.12) 38%, rgba(14,22,30,0.84) 74%, rgba(14,22,30,0.96) 100%);"></div>
        """
        ink_c = "#FFFFFF"
        muted_c = "rgba(255,255,255,0.85)"
    else:
        avatar_tag = (
            f'<img src="{img_uri}" style="position:absolute;right:18px;bottom:{"56px" if landscape else "96px"};height:{"480px" if landscape else "560px"};object-fit:contain;filter:drop-shadow(0 18px 28px rgba(0,0,0,0.32));z-index:2;" />'
            if img_uri else ""
        )
        bg_layer = f"""
        <div style="position:absolute;inset:0;background:{st['bg']};"></div>
        <div style="position:absolute;right:-120px;top:-120px;width:540px;height:540px;border-radius:50%;background:{st['accent']};opacity:0.12;"></div>
        <div style="position:absolute;left:-140px;bottom:-140px;width:460px;height:460px;border-radius:50%;background:{st['accent2']};opacity:0.10;"></div>
        {avatar_tag}
        """
        ink_c = st["ink"]
        muted_c = st["muted"]

    bullet_blocks = "".join(
        f'<div style="background:{st["surface"]};border-left:5px solid {st["accent"]};padding:{14 if landscape else 20}px 22px;border-radius:12px;margin-bottom:14px;font-size:{20 if landscape else 25}px;line-height:1.38;color:{st["ink"]};">{_esc(b)}</div>'
        for b in bullets[: (2 if landscape else 3)]
    ) if (bullets and visual_mode not in ("real_photo", "ai_generated")) else ""

    doc = f"""{_base_head(W, H)}
    <body style="position:relative;color:{ink_c};padding:{42 if landscape else 64}px;display:flex;flex-direction:column;justify-content:space-between;">
      {bg_layer}
      <div style="position:relative;z-index:3;display:flex;justify-content:space-between;align-items:center;">
        <span style="background:rgba(16,27,36,0.65);backdrop-filter:blur(8px);border:1px solid rgba(255,255,255,0.22);color:{st['accent']};padding:10px 22px;border-radius:999px;font-size:18px;font-weight:800;letter-spacing:0.13em;text-transform:uppercase;">
          {_esc(kicker)}
        </span>
        <span style="font-size:19px;font-weight:600;color:{muted_c};">@lokeshchanana_re</span>
      </div>

      <div style="position:relative;z-index:3;max-width:{"620px" if (img_uri and visual_mode == "animated_avatar") else "940px"};margin:auto 0;">
        <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:{46 if landscape else 68}px;line-height:1.06;font-weight:700;margin-bottom:20px;color:{ink_c};">
          {_highlight_cover_headline(headline, st['accent'])}
        </h1>
        {f'<p style="font-size:{22 if landscape else 29}px;line-height:1.4;color:{muted_c};margin-bottom:24px;">{_esc(subheadline)}</p>' if subheadline else ''}
        {bullet_blocks}
      </div>

      <div style="position:relative;z-index:3;display:flex;justify-content:space-between;align-items:center;border-top:1px solid rgba(255,255,255,0.2);padding-top:18px;font-size:18px;color:{muted_c};font-weight:600;">
        <div style="display:flex;align-items:center;gap:12px;">
          {f'<img src="{profile_uri}" style="width:40px;height:40px;border-radius:50%;object-fit:cover;border:2px solid {st["accent"]};" />' if (profile_uri and not omit_signature) else ''}
          <span>{'' if omit_signature else 'Lokesh Chanana (Loki) • Real Broker LLC'}</span>
        </div>
        <span>{f'Source: {_esc(source_note)}' if source_note else ''}</span>
      </div>
    </body></html>"""
    return (await _render_html_pages([doc], W, H, f"editorial_{sid[:10]}"))[0]


# ------------------------------------------------------------------------------
# Compact Non-Monotonous Carousel (3-5 Slides Max, Dynamic Theme, ZERO Fake Buttons)
# ------------------------------------------------------------------------------

async def render_viral_carousel_html(
    kicker: str,
    headline: str,
    subheadline: str,
    slides: List[Dict[str, str]],
    visual_path: Optional[str] = None,
    visual_mode: str = "animated_avatar",
    cta_keyword: str = "",
    cta_line: str = "Questions about King, Pierce, Thurston, or Snohomish County? Send me a DM anytime.",
    source_note: str = "",
    style: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Compact 3-5 slide editorial carousel with rotating visual themes and ZERO fake UI buttons."""
    st = style or VISUAL_STYLES[0]
    W, H = 1080, 1350
    trimmed_slides = (slides or [])[:3]  # Keep total carousel crisp (Cover + 2-3 points + Close = 4-5 slides max!)
    total = len(trimmed_slides) + 2
    img_uri = _img_data_uri(visual_path)
    profile_uri = _img_data_uri(os.path.join(PUBLIC_DIR, "loki-profile.jpg"))
    docs: List[str] = []

    # Slide 1: Editorial Cover
    if img_uri and visual_mode in ("real_photo", "ai_generated"):
        cover_visual = f"""
        <div style="position:absolute;inset:0;background:url('{img_uri}') center 25%/cover no-repeat;"></div>
        <div style="position:absolute;inset:0;background:linear-gradient(180deg, rgba(16,27,36,0.38) 0%, rgba(16,27,36,0.62) 55%, rgba(16,27,36,0.95) 100%);"></div>
        """
        cover_ink, cover_muted = "#FFFFFF", "rgba(255,255,255,0.86)"
    else:
        avatar_tag = (
            f'<img src="{img_uri}" style="position:absolute;right:20px;bottom:86px;height:590px;object-fit:contain;filter:drop-shadow(0 18px 28px rgba(0,0,0,0.35));" />'
            if img_uri else ""
        )
        cover_visual = f"""
        <div style="position:absolute;inset:0;background:{st['bg']};"></div>
        <div style="position:absolute;right:-100px;top:-100px;width:520px;height:520px;border-radius:50%;background:{st['accent']};opacity:0.12;"></div>
        {avatar_tag}
        """
        cover_ink, cover_muted = st["ink"], st["muted"]

    docs.append(f"""{_base_head(W, H)}
    <body style="position:relative;color:{cover_ink};display:flex;flex-direction:column;justify-content:space-between;padding:84px;">
      {cover_visual}
      <div style="position:relative;z-index:2;display:flex;justify-content:space-between;align-items:center;">
        <div style="background:rgba(16,27,36,0.58);backdrop-filter:blur(8px);padding:11px 22px;border-radius:999px;border:1px solid rgba(255,255,255,0.2);font-size:19px;font-weight:800;letter-spacing:0.12em;text-transform:uppercase;color:{st['accent']};">
          {_esc(kicker)}
        </div>
        <div style="font-size:21px;font-weight:600;color:{cover_muted};">@lokeshchanana_re</div>
      </div>

      <div style="position:relative;z-index:2;max-width:{'620px' if (img_uri and visual_mode == 'animated_avatar') else '920px'};margin-bottom:36px;">
        <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:72px;line-height:1.06;font-weight:700;margin-bottom:24px;color:{cover_ink};">
          {_highlight_cover_headline(headline, st['accent'])}
        </h1>
        <p style="font-size:29px;line-height:1.4;color:{cover_muted};">
          {_esc(subheadline)}
        </p>
      </div>

      <div style="position:relative;z-index:2;display:flex;justify-content:space-between;align-items:center;border-top:1px solid rgba(255,255,255,0.18);padding-top:24px;">
        <div style="font-size:19px;font-weight:600;color:{cover_muted};">{f'Source: {_esc(source_note)}' if source_note else 'Western Washington Real Estate'}</div>
        <div style="font-size:21px;font-weight:800;color:{st['accent']};letter-spacing:0.08em;">SWIPE 01/{total:02d} →</div>
      </div>
    </body></html>""")

    # Interior Slides (2-3 crisp editorial points, clean airy layout, NOT PPT boxes!)
    light_bg = "#FAF7F2" if st["bg"].startswith(("#0", "#1", "#2")) else st["bg"]
    for idx, sl in enumerate(trimmed_slides):
        step_num = idx + 2
        pct = int((step_num / total) * 100)
        stat_pill = sl.get("stat") or ""
        stat_html = (
            f'<div style="font-family:\'Playfair Display\',serif;font-size:78px;font-weight:700;color:{st["accent"] if light_bg != "#FAF7F2" else "#16202A"};line-height:1;margin-bottom:24px;">{_esc(stat_pill)}</div>'
            if stat_pill else ""
        )
        takeaway = sl.get("takeaway") or ""
        takeaway_html = (
            f'<div style="margin-top:36px;padding-left:24px;border-left:5px solid {st["accent2"]};font-size:26px;line-height:1.42;color:#334E68;font-weight:600;">{_esc(takeaway)}</div>'
            if takeaway else ""
        )
        docs.append(f"""{_base_head(W, H)}
        <body style="background:{light_bg};color:#16202A;display:flex;flex-direction:column;justify-content:space-between;padding:84px;">
          <div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">
              <span style="font-size:18px;font-weight:800;letter-spacing:0.14em;text-transform:uppercase;color:{st['accent2']};">{_esc(kicker)}</span>
              <span style="font-size:20px;font-weight:700;color:#627D98;">{step_num:02d} / {total:02d}</span>
            </div>
            <div style="width:100%;height:5px;background:#E2DDD4;border-radius:999px;overflow:hidden;">
              <div style="width:{pct}%;height:100%;background:{st['accent2']};"></div>
            </div>
          </div>

          <div style="padding:18px 0;">
            <div style="font-size:20px;font-weight:800;letter-spacing:0.14em;color:{st['accent']};margin-bottom:18px;">POINT {idx+1:02d}</div>
            {stat_html}
            <h2 style="font-family:'Playfair Display',Georgia,serif;font-size:58px;line-height:1.1;font-weight:700;color:#102A43;margin-bottom:28px;">
              {_esc(sl.get('title', ''))}
            </h2>
            <p style="font-size:38px;line-height:1.42;color:#334E68;font-weight:400;">
              {_esc(sl.get('body', ''))}
            </p>
            {takeaway_html}
          </div>

          <div style="display:flex;justify-content:space-between;align-items:center;font-size:19px;color:#627D98;font-weight:600;border-top:1px solid #E2DDD4;padding-top:20px;">
            <span>@lokeshchanana_re</span>
            <span>{f'Source: {_esc(source_note)}' if source_note else f'{step_num:02d} / {total:02d}'}</span>
          </div>
        </body></html>""")

    # Final Slide: Clean Conversational Close + WA RCW 18.85 Brokerage Credit (NO fake UI buttons!)
    cta_avatar = (
        f'<img src="{img_uri}" style="height:360px;object-fit:contain;" />'
        if (img_uri and visual_mode == "animated_avatar")
        else (f'<img src="{profile_uri}" style="width:200px;height:200px;border-radius:24px;object-fit:cover;border:3px solid {st["accent"]};" />' if profile_uri else "")
    )
    src_html = f'<div style="font-size:18px;color:{cover_muted};margin-top:22px;">Source: {_esc(source_note)}</div>' if source_note else ""

    docs.append(f"""{_base_head(W, H)}
    <body style="background:{st['bg']};color:{st['ink']};display:flex;flex-direction:column;justify-content:space-between;padding:84px;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span style="font-size:18px;font-weight:800;letter-spacing:0.14em;text-transform:uppercase;color:{st['accent']};">{_esc(kicker)}</span>
        <span style="font-size:20px;font-weight:700;color:{st['muted']};">{total:02d} / {total:02d}</span>
      </div>

      <div>
        <h2 style="font-family:'Playfair Display',Georgia,serif;font-size:62px;line-height:1.1;font-weight:700;color:{st['ink']};margin-bottom:26px;">
          Thinking about buying or selling in Western WA?
        </h2>
        <p style="font-size:31px;line-height:1.48;color:{st['muted']};max-width:860px;">
          {_esc(cta_line)}
        </p>
        {src_html}
      </div>

      <div style="display:flex;align-items:flex-end;justify-content:space-between;border-top:1px solid rgba(255,255,255,0.18);padding-top:30px;gap:28px;">
        <div style="padding-bottom:8px;">
          <div style="font-family:'Playfair Display',serif;font-size:40px;font-weight:700;color:{st['ink']};">Lokesh Chanana (Loki)</div>
          <div style="font-size:23px;font-weight:700;color:{st['accent']};margin-top:6px;">REALTOR® • Real Broker LLC</div>
          <div style="font-size:20px;color:{st['muted']};margin-top:4px;">WA LIC #26006634 • (801) 860-1052 • lokeshchanana.com</div>
        </div>
        {cta_avatar}
      </div>
    </body></html>""")

    return await _render_html_pages(docs, W, H, "carousel_v3")


# ------------------------------------------------------------------------------
# Backwards-Compatible Archetype Helpers (Upgraded with Source Citation & Style)
# ------------------------------------------------------------------------------

async def render_editorial_photo_html(
    kicker: str,
    headline: str,
    subtext: str,
    photo_path: Optional[str],
    badge: str = "@lokeshchanana_re",
    source_note: str = "",
    style: Optional[Dict[str, Any]] = None,
) -> str:
    return await render_editorial_poster_html(
        kicker=kicker,
        headline=headline,
        subheadline=subtext,
        bullets=[],
        style=style or STYLE_BY_ID["pnw_magazine_editorial"],
        visual_path=photo_path or os.path.join(PUBLIC_DIR, "loki-profile.jpg"),
        visual_mode="real_photo",
        source_note=source_note,
        landscape=False,
    )


async def render_data_infographic_html(
    region: str,
    headline: str,
    stats: List[Dict[str, Any]],
    avatar_path: Optional[str] = None,
    source_note: str = "Verified WA Market Research",
    tall: bool = False,
    style: Optional[Dict[str, Any]] = None,
) -> str:
    st = style or STYLE_BY_ID["emerald_swiss_data"]
    W, H = (1080, 1920) if tall else (1080, 1350)
    avatar_uri = _img_data_uri(avatar_path)
    cards_html = []
    for idx, row in enumerate(stats[:3]):
        bar_pct = max(25, min(100, int(row.get("bar_pct") or (82 - idx * 14))))
        accent = st["accent"] if idx % 2 == 0 else st["accent2"]
        cards_html.append(f"""
        <div style="background:{st['surface']};border:1px solid rgba(255,255,255,0.12);border-left:6px solid {accent};border-radius:18px;padding:{'28px 32px' if not tall else '36px 36px'};max-width:{'650px' if avatar_uri else '100%'};">
          <div style="display:flex;align-items:baseline;justify-content:space-between;gap:14px;">
            <div style="font-family:'Playfair Display',serif;font-size:{'56px' if not tall else '68px'};font-weight:700;color:{st['ink']};">{_esc(row.get('value',''))}</div>
            <div style="font-size:16px;font-weight:800;color:{accent};letter-spacing:0.1em;text-transform:uppercase;">{_esc(row.get('delta','VERIFIED'))}</div>
          </div>
          <div style="font-size:20px;font-weight:800;color:{st['muted']};text-transform:uppercase;letter-spacing:0.08em;margin-top:6px;">{_esc(row.get('label',''))}</div>
          <div style="width:100%;height:7px;background:rgba(255,255,255,0.12);border-radius:999px;margin:14px 0;overflow:hidden;">
            <div style="width:{bar_pct}%;height:100%;background:{accent};border-radius:999px;"></div>
          </div>
          <div style="font-size:21px;color:{st['muted']};line-height:1.38;">{_esc(row.get('note',''))}</div>
        </div>""")

    avatar_html = (
        f'<img src="{avatar_uri}" style="position:absolute;right:12px;bottom:{165 if not tall else 210}px;height:{600 if not tall else 800}px;object-fit:contain;filter:drop-shadow(0 12px 24px rgba(0,0,0,0.28));z-index:3;" />'
        if avatar_uri else ""
    )

    doc = f"""{_base_head(W, H)}
    <body style="position:relative;background:{st['bg']};color:{st['ink']};display:flex;flex-direction:column;justify-content:space-between;">
      <div style="padding:56px 56px 24px 56px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
          <span style="color:{st['accent']};font-size:18px;font-weight:800;letter-spacing:0.14em;text-transform:uppercase;">{_esc(region)}</span>
          <span style="font-size:19px;font-weight:600;color:{st['muted']};">@lokeshchanana_re</span>
        </div>
        <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:{'56px' if not tall else '66px'};line-height:1.08;font-weight:700;color:{st['ink']};">
          {_highlight_cover_headline(headline, st['accent'])}
        </h1>
      </div>

      <div style="padding:0 56px;display:flex;flex-direction:column;gap:{'20px' if not tall else '26px'};position:relative;z-index:2;">
        {''.join(cards_html)}
      </div>

      {avatar_html}

      <div style="border-top:1px solid rgba(255,255,255,0.16);padding:28px 56px;display:flex;justify-content:space-between;align-items:center;position:relative;z-index:4;">
        <div>
          <div style="font-family:'Playfair Display',serif;font-size:32px;font-weight:700;color:{st['ink']};">Lokesh Chanana (Loki)</div>
          <div style="font-size:18px;color:{st['accent']};font-weight:700;margin-top:2px;">REALTOR® • Real Broker LLC • WA LIC #26006634</div>
          <div style="font-size:16px;color:{st['muted']};margin-top:4px;">Source: {_esc(source_note)}</div>
        </div>
        <div style="text-align:right;font-size:19px;font-weight:700;color:{st['ink']};">
          (801) 860-1052<br/><span style="color:{st['accent']};font-size:17px;">lokeshchanana.com</span>
        </div>
      </div>
    </body></html>"""
    return (await _render_html_pages([doc], W, H, "data_infographic_v3"))[0]


async def render_native_notes_html(
    headline: str,
    bullets: List[str],
    closing_punch: str = "",
    landscape: bool = False,
    source_note: str = "",
    omit_signature: bool = False,
) -> str:
    """Replaces the old boxy flashcard with crisp newsprint editorial typography."""
    return await render_editorial_poster_html(
        kicker="WASHINGTON REAL ESTATE BRIEF",
        headline=headline,
        subheadline=closing_punch,
        bullets=bullets,
        style=STYLE_BY_ID["warm_newsprint_pullquote"],
        visual_path=None,
        visual_mode="bespoke_html",
        source_note=source_note,
        landscape=landscape,
        omit_signature=omit_signature,
    )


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
    <body style="background:linear-gradient(180deg,#1A2429 0%,#24343B 100%);color:#FAF7F2;padding:240px 84px 320px 84px;display:flex;flex-direction:column;justify-content:space-between;">
      <div>
        <span style="color:#E8B95B;font-size:20px;font-weight:800;letter-spacing:0.15em;text-transform:uppercase;">{_esc(kicker)}</span>
        <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:58px;line-height:1.1;font-weight:700;margin-top:18px;">
          {_esc(headline)}
        </h1>
      </div>

      <div style="background:#FAF8F4;padding:24px 24px 44px 24px;border-radius:16px;box-shadow:0 28px 60px rgba(0,0,0,0.42);transform:rotate(-1.2deg);">
        <div style="width:100%;height:580px;border-radius:10px;background:url('{img_uri}') center 25%/cover no-repeat;"></div>
        <div style="color:#16202A;font-size:27px;line-height:1.38;font-weight:600;margin-top:24px;padding:0 8px;">
          {_esc(note)}
        </div>
      </div>

      <div style="border:2px solid rgba(232,185,91,0.55);background:rgba(232,185,91,0.12);color:#FAF7F2;padding:24px 30px;border-radius:20px;text-align:center;">
        <div style="font-size:28px;font-weight:700;">{_esc(poll_question)}</div>
      </div>
    </body></html>"""
    return (await _render_html_pages([doc], W, H, "loki_poki_story"))[0]


async def render_gbp_post_html(
    region: str,
    headline: str,
    highlights: List[str],
    visual_path: Optional[str] = None,
    visual_mode: str = "real_photo",
    source_note: str = "",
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
          <h1 style="font-family:'Playfair Display',Georgia,serif;font-size:46px;line-height:1.1;font-weight:700;color:#101B24;margin-bottom:26px;">
            {_esc(headline)}
          </h1>
          {items}
        </div>
        <div style="border-top:2px solid #D9E2EC;padding-top:18px;">
          <div style="font-size:22px;font-weight:800;color:#101B24;">Lokesh Chanana (Loki) • Real Broker LLC</div>
          <div style="font-size:18px;color:#2D8A68;font-weight:700;margin-top:4px;">Greater Seattle &amp; Western WA • lokeshchanana.com{f' • Source: {_esc(source_note)}' if source_note else ''}</div>
        </div>
      </div>
      {right_panel}
    </body></html>"""
    return (await _render_html_pages([doc], W, H, "gbp_post"))[0]
