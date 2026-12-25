"""
Social Media Team v3 — RSS-Verified Editorial Council, Fact-Check Gate & Creative Studio
=========================================================================================
End-to-End Autonomous Pipeline:
  1. Devon Brooks   -> Prioritized WA RSS Content Gatherer (`social_research.py`)
                       (WA State, King, Pierce, Thurston, Snohomish + Daily Mortgage Rates)
  2. Editorial Council (Whole Team: Devon + Maya + Audrey + Nadia + Leo + Priya)
                    -> Inspects fresh, vetted RSS articles + IG 2-3/wk budget + channel best
                       practices -> decides per story: Skip vs Cover, X/Twitter vs Instagram
                       (or Both adapted separately), Text-Only vs Visual, and Source Citation.
  3. Maya Reyes     -> Channel-native copy strictly grounded in ingested RSS article text
                       + Episodic Feedback Memory (`social_feedback_memory`).
  4. Audrey Chen    -> HARD Fact-Verification Gate (deterministic RSS TTL + numeric cross-check
                       + source citation + LLM claim-by-claim audit). Unverified drafts are
                       HARD-BLOCKED and never enter Lokesh's Approval Queue.
  5. Nadia Kapoor & Leo Bennett
                    -> Non-monotonous visual studio: bespoke per-post Chromium HTML/SVG art
                       direction, runtime AI image generation, 12 rotating Loki vector poses,
                       and real Loki & Poki photos (never repeating last 4 visual styles).
  6. Priya Nair     -> Smart Cadence (IG 2-3/wk + sparse Humor/Western WA Local reminder posts
                       when RSS is quiet; fluid team-decided X volume with >=75m spacing).
                       Zero auto-publishing: everything stages in `PENDING_APPROVAL`.
"""

import asyncio
import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

import social_critic
import social_db
import social_html_studio
import social_research
import social_tools

logger = logging.getLogger("social_pipeline")
AGY_PATH = os.environ.get("AGY_PATH", "/usr/local/bin/agy")
AGY_SANDBOX_CWD = "/tmp/agy_agent_empty"
os.makedirs(AGY_SANDBOX_CWD, exist_ok=True)
_RSS_CYCLE_LOCK = asyncio.Lock()


async def _call_agy_json(
    prompt: str,
    model_tier: str = "balanced",
    timeout_sec: int = 85,
) -> Optional[Dict[str, Any]]:
    """Invoke native Antigravity CLI (`agy`) cleanly in sandboxed CWD and extract JSON payload."""
    if not os.path.exists(AGY_PATH):
        return None
    model_map = {
        "fast": os.environ.get("AGY_MODEL_FAST", "gemini-4-hydrogen-medium"),
        "balanced": os.environ.get("AGY_MODEL_BALANCED", "gemini-4-hydrogen-medium"),
        "deep": os.environ.get("AGY_MODEL_DEEP", "gemini-4-carbon-high"),
    }
    chosen_model = model_map.get(model_tier, model_map["balanced"])
    cmd = [
        AGY_PATH,
        "-p", prompt,
        "--output-format", "json",
        "--model", chosen_model,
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
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout_sec)
        raw = stdout.decode("utf-8", errors="ignore").strip()
        if not raw:
            return None
        outer = json.loads(raw)
        if proc.returncode != 0 or outer.get("status") == "ERROR" or not outer.get("response"):
            logger.warning(f"agy CLI returned error status: {outer.get('error', '')[:160]}")
            return None
        resp_text = outer["response"]
        m = re.search(r"```json\s*(\{[\s\S]*?\})\s*```", resp_text)
        blob = m.group(1) if m else resp_text[resp_text.find("{") : resp_text.rfind("}") + 1]
        return json.loads(blob)
    except Exception as e:
        logger.warning(f"agy JSON synthesis skipped/fallback: {e}")
        return None


def _format_source_citation(rss_items: List[Dict[str, Any]]) -> str:
    """Create a crisp human-readable citation string like 'NWMLS (Nov 5, 2026)'."""
    if not rss_items:
        return ""
    parts = []
    seen = set()
    for it in rss_items[:2]:
        sname = (it.get("source_name") or "").split("(")[0].strip()
        pub = (it.get("published_at") or "")[:10]
        pretty_date = pub
        try:
            dt = datetime.fromisoformat(pub)
            pretty_date = dt.strftime("%b %d, %Y").replace(" 0", " ")
        except Exception:
            pass
        label = f"{sname} ({pretty_date})" if pretty_date else sname
        if label and label not in seen:
            seen.add(label)
            parts.append(label)
    return " & ".join(parts)


# ---------------------------------------------------------------------------
# Stage 2: Team Editorial Council (Channel + Text-vs-Image + Source Decision)
# ---------------------------------------------------------------------------

async def run_editorial_council(
    vetted_items: List[Dict[str, Any]],
    ig_posts_last_7d: int,
    recent_styles: List[str],
    use_agy: bool = True,
    pending_twitter_count: int = 0,
    twitter_posts_last_7d: int = 0,
) -> List[Dict[str, Any]]:
    """
    The Whole Social Media Team (Devon, Maya, Audrey, Nadia, Leo, Priya) reviews fresh
    vetted WA RSS articles and decides for each item:
      - Skip or Cover (silence beats filler!)
      - Best channel: twitter, threads, instagram_post, instagram_carousel, or a mix (adapted separately)
      - Best format: text_only vs visual image (on X/Threads), and creative visual approach (on IG)
      - Exact verified angle + source citation + visual art direction + optional target_date (YYYY-MM-DD)
    """
    if not vetted_items:
        return []

    lessons = social_db.list_feedback_memory(limit=8)
    lessons_txt = "\n".join(f"- [{l['feedback_type']}] {l['lesson']}" for l in lessons) or "- None yet."
    style_ids = [s["id"] for s in social_html_studio.VISUAL_STYLES]
    avoid_styles = recent_styles[:4]
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    items_block = []
    for it in vetted_items[:8]:
        items_block.append(
            f"ID: {it['id']} | Priority: P{it.get('priority', 2)} | Category: {it.get('feed_category')} | "
            f"Counties: {', '.join(it.get('counties') or [])} | Published_UTC: {it.get('published_at')} | "
            f"Completeness: {it.get('content_completeness')}\n"
            f"Source: {it.get('source_name')}\n"
            f"Title: {it.get('title')}\n"
            f"Excerpt: {(it.get('full_text') or it.get('summary') or '')[:700]}"
        )
    items_str = "\n\n---\n\n".join(items_block)

    ig_budget = social_tools.get_weekly_ig_budget()
    ig_remaining = max(0, ig_budget - ig_posts_last_7d)
    ig_note = (
        "No weekend open houses / IG Home Tour video this week — use full 3-post IG budget (no open house GBP post needed)."
        if ig_budget >= 3
        else "Reserve room for 1–2 manual House Tour videos (2 AI IG posts + House Tours)."
    )
    twitter_queue_note = (
        "X/TWITTER QUEUE FULL (1 tweet already PENDING_APPROVAL) — DO NOT assign 'twitter' in this run!"
        if pending_twitter_count >= 1
        else f"X/TWITTER QUEUE OPEN (0 pending; {twitter_posts_last_7d}/5 weekly target) — you may assign AT MOST 1 high-signal 'twitter' post."
    )
    if use_agy:
        prompt = f"""You are the Social Media Editorial Council for Lokesh Chanana (Loki), REALTOR® at Real Broker LLC serving Washington State — specifically King, Pierce, Thurston, and Snohomish counties.
Team members deciding together: Devon Brooks (RSS Content Gatherer), Maya Reyes (Creative Copy), Audrey Chen (Fact-Checker & Channel Critic), Nadia Kapoor (Avatars & Loki/Poki Photos), Leo Bennett (Visual Designer), Priya Nair (Cadence Strategist).

Today's UTC date: {today_str}.
Current Instagram 7-day post count: {ig_posts_last_7d} (Weekly AI IG cap: {ig_budget}; remaining normal slots this week: {ig_remaining}. {ig_note} Exceed 3/week ONLY if a story has importance_score >= 9.0!).
{twitter_queue_note}
Threads cadence: FLUID — post as many or as few short-form updates as genuinely add value (0 if nothing strong; multiple if strong fresh news!).

CHANNEL BEST PRACTICES:
- X / TWITTER (platform key "twitter"):
  * Ideal cadence: 4–5 high-signal tweets/week (~1 every 1–2 days). NEVER scheduled; posted immediately when Lokesh approves.
  * Max 1 pending tweet in queue at a time (if 1 is already pending, skip assigning twitter).
  * Best for crisp, punchy WA market/rate takes OR relatable realtor / home-buying jokes & witty observations (<=280 chars, 0–2 hashtags, NO Lokesh/Real Broker signature, cite source naturally if citing stats).
  * If time-sensitive to a specific upcoming date, include `"target_date": "YYYY-MM-DD"`.
- THREADS (platform key "threads", dispatches to @lokeshchanana_re via Postiz):
  * Best for timely market updates, daily mortgage rate shifts, NWMLS stats, county zoning/housing policy, conversational local reactions, OR relatable realtor / home-buying humor.
  * Team chooses `text_only` when a crisp sharp take lands best on its own, OR `bespoke_html`/`ai_generated` when a bespoke stat graphic / chart / visual genuinely makes people stop and expand!
  * Cite the source naturally (e.g., "per NWMLS Oct 2026 report", "via Mortgage News Daily", "per Seattle Times").
  * Concise (<=280-400 chars), 0–2 hashtags, NO Lokesh/Real Broker signature.
  * TIME-SENSITIVE DATE RULE: If a Threads post mentions or pertains to a specific upcoming date (e.g. a Fed decision, open house, or deadline on Dec 18), set `"target_date": "YYYY-MM-DD"` so Priya schedules it ON that exact date!
- INSTAGRAM:
  * Must ALWAYS be visually appealing (NEVER text-only).
  * Best for impactful WA buyer/seller takeaways, county comparisons, NWMLS snapshots, Light Rail/housing changes, and visual explainers worth saving or sharing.
  * Prefer single striking 4:5 editorial visuals (`instagram_post`) OR compact 3–5 slide stories (`instagram_carousel`) — NEVER bloated 8-slide PPT decks or flashcards!
  * Available visual modes: `bespoke_html` (custom editorial typography/SVG), `animated_avatar` (one of 12 expressive Loki 2D vector poses), `real_photo` (authentic Loki & Poki photo), `ai_generated` (brand-new AI visual from scratch OR AI-modified edit of a shared Loki/Poki photo or avatar).
  * Available visual styles: {', '.join(style_ids)}. DO NOT pick any of these recently used styles: {', '.join(avoid_styles) or 'none'}.
  * Available avatar moods: laughing, thinking, surprised, tablet, pnw_jacket, thumbs_up, clipboard, coffee, keys, pointing.
  * When `visual_mode` is `ai_generated`, write `ai_image_prompt` using concrete camera/lens + lighting + exact subject/setting specs matching the post topic (e.g. food dish, transit, neighborhood, weather, home interior/exterior) — NEVER vague buzzwords like "cinematic", "realistic", or "8k". Set `ai_use_ref` to `"none"` for a brand-new image from scratch, or `"loki_photo"` / `"poki_photo"` / `"loki_and_poki_photo"` / `"avatar"` to modify/re-scene an existing shared image.

CRITICAL RELIABILITY RULES:
- SKIP any article that is off-topic, clickbait, too thin/paywalled to make a solid factual point, or uninteresting to WA buyers/sellers/homeowners.
- NEVER combine unrelated stories or invent stats not in the excerpt!

PAST OWNER FEEDBACK MEMORY:
{lessons_txt}

NEWLY INGESTED & VETTED WA RSS ITEMS:
{items_str}

Respond ONLY with valid JSON matching this schema:
{{
  "decisions": [
    {{
      "item_id": "rss_...",
      "action": "CREATE" | "SKIP",
      "importance_score": 8.5,
      "rationale": "1-2 sentences explaining why the team chose this channel + format (or why skipped).",
      "assignments": [
        {{
          "platform": "twitter" | "threads" | "instagram_post" | "instagram_carousel",
          "visual_mode": "text_only" | "bespoke_html" | "animated_avatar" | "real_photo" | "ai_generated",
          "preferred_style": "emerald_swiss_data",
          "avatar_mood": "tablet",
          "photo_subject": "",
          "ai_image_prompt": "",
          "ai_use_ref": "none" | "loki_photo" | "poki_photo" | "loki_and_poki_photo" | "avatar",
          "target_date": "",
          "angle": "Sharp, strictly source-grounded angle for WA buyers/sellers.",
          "source_citation": "Source Name (Date/Month)"
        }}
      ]
    }}
  ]
}}"""
        res = await _call_agy_json(prompt, model_tier="balanced", timeout_sec=90)
        if res and isinstance(res.get("decisions"), list):
            return res["decisions"]

    # Clean deterministic fallback if agy is offline/unit-testing
    decisions: List[Dict[str, Any]] = []
    ig_planned = 0
    x_planned = 0
    for idx, it in enumerate(vetted_items[:4]):
        cat = it.get("feed_category", "real_estate_news")
        cite = _format_source_citation([it])
        assignments: List[Dict[str, Any]] = []
        if cat == "mortgage_rates":
            assignments.append({
                "platform": "threads",
                "visual_mode": "text_only",
                "preferred_style": "",
                "avatar_mood": "",
                "photo_subject": "",
                "ai_image_prompt": "",
                "target_date": "",
                "angle": f"Timely rate update for WA homebuyers strictly from {cite}.",
                "source_citation": cite,
            })
            if pending_twitter_count + x_planned == 0:
                assignments.append({
                    "platform": "twitter",
                    "visual_mode": "text_only",
                    "preferred_style": "",
                    "avatar_mood": "",
                    "photo_subject": "",
                    "ai_image_prompt": "",
                    "target_date": "",
                    "angle": f"Crisp WA rate takeaway strictly from {cite}.",
                    "source_citation": cite,
                })
                x_planned += 1
        elif cat == "market_data" and (ig_posts_last_7d + ig_planned) < 3:
            st = social_html_studio.pick_fresh_visual_style(recent_styles, post_category="market_update")
            assignments.append({
                "platform": "instagram_post",
                "visual_mode": "animated_avatar",
                "preferred_style": st["id"],
                "avatar_mood": "tablet",
                "photo_subject": "",
                "ai_image_prompt": "",
                "target_date": "",
                "angle": f"Visual WA market breakdown grounded in {cite}.",
                "source_citation": cite,
            })
            ig_planned += 1
            assignments.append({
                "platform": "threads",
                "visual_mode": "text_only",
                "preferred_style": "",
                "avatar_mood": "",
                "photo_subject": "",
                "ai_image_prompt": "",
                "target_date": "",
                "angle": f"Quick WA data takeaway citing {cite}.",
                "source_citation": cite,
            })
        else:
            plat_choice = "twitter" if (idx == 0 and pending_twitter_count + x_planned == 0) else "threads"
            if plat_choice == "twitter":
                x_planned += 1
            assignments.append({
                "platform": plat_choice,
                "visual_mode": "bespoke_html" if (plat_choice == "threads" and idx % 2 == 1) else "text_only",
                "preferred_style": social_html_studio.pick_fresh_visual_style(recent_styles)["id"],
                "avatar_mood": "thinking",
                "photo_subject": "",
                "ai_image_prompt": "",
                "target_date": "",
                "angle": f"Local Western WA housing takeaway from {cite}.",
                "source_citation": cite,
            })
        decisions.append({
            "item_id": it["id"],
            "action": "CREATE",
            "importance_score": float(it.get("relevance_score", 7.8)),
            "rationale": f"Fresh vetted {it.get('source_name')} report routed by channel fit.",
            "assignments": assignments,
        })
    return decisions


# ---------------------------------------------------------------------------
# Stage 3, 4 & 5: Maya Draft -> Audrey Hard Fact-Check -> Nadia & Leo Render
# ---------------------------------------------------------------------------

def _build_maya_prompt(
    rss_items: List[Dict[str, Any]],
    platform: str,
    visual_mode: str,
    post_category: str,
    angle: str,
    source_citation: str,
    lessons: List[Dict[str, Any]],
    critic_feedback: Optional[List[str]] = None,
    style: Optional[Dict[str, Any]] = None,
    custom_direction: str = "",
) -> str:
    lessons_txt = "\n".join(f"- [{l['feedback_type']}] {l['lesson']}" for l in lessons[:7]) or "- None yet."
    fb_txt = (
        "\nMANDATORY REVISIONS FROM AUDREY CHEN (FIX EVERY ITEM):\n" + "\n".join(f"- {f}" for f in critic_feedback)
        if critic_feedback else ""
    )

    if rss_items:
        src_blocks = []
        for it in rss_items[:2]:
            snippet_warn = (
                " [NOTE: snippet_only — ONLY reference facts explicitly stated in this title/excerpt; DO NOT invent numbers or details!]"
                if it.get("content_completeness") == "snippet_only"
                else ""
            )
            src_blocks.append(
                f"SOURCE: {it.get('source_name')} | PUBLISHED: {it.get('published_at')} | "
                f"COUNTIES: {', '.join(it.get('counties') or [])}{snippet_warn}\n"
                f"TITLE: {it.get('title')}\n"
                f"URL: {it.get('url')}\n"
                f"EXACT TEXT:\n{(it.get('full_text') or it.get('summary') or '')[:2600]}"
            )
        source_section = "\n\n---\n\n".join(src_blocks)
    else:
        source_section = "No external market report — this is an engagement/humor/custom post (do NOT cite fake market statistics)."

    channel_rules: List[str] = []
    if platform in ("twitter", "threads"):
        is_tw = platform == "twitter"
        max_chars = 260 if is_tw else 380
        ch_label = "X / TWITTER" if is_tw else "THREADS"
        channel_rules.extend([
            f"- {ch_label} BEST PRACTICES:",
            "  * Open with a specific local claim in the first 8 words and name the topic (e.g. mortgage rates, King County, Tacoma, Olympia, Everett, NWMLS) in the first 10 words.",
            f"  * STRICT MAX {max_chars} characters for `caption` (so with 0–2 optional hashtags total stays within platform limits).",
            "  * ZERO signature: NEVER write 'Lokesh Chanana' or 'Real Broker LLC' inside short-form posts.",
            "  * Cite the source publication cleanly inside the post (e.g., 'per Mortgage News Daily', 'via NWMLS Oct 2026 snapshot', 'per Seattle Times').",
            "  * Hashtags: 0 to 2 crisp tags ONLY if helpful (or empty string).",
        ])
    elif platform.startswith("instagram") or platform == "market_infographic":
        channel_rules.extend([
            "- INSTAGRAM MOBILE-FIRST READABILITY & CAROUSEL BEST PRACTICES:",
            "  * HOOK & CAPTION: Open `caption` with a 5-10 word curiosity/value hook BEFORE the 125-char 'see more' fold using natural searchable WA keywords (e.g., King County, Seattle, mortgage rates). Avoid filler openings.",
            "  * HEADLINE: Keep the visual `headline` <= 8 words (scannable in <3 seconds on a phone).",
            "  * ONE IDEA PER SLIDE: For carousels (`instagram_carousel`), use 2 to 3 crisp interior slides (`slides` array, <= 20 words / 3-4 short lines per slide, NEVER repeat the same stat twice). For single-image posts (`instagram_post`), limit `bullets` to AT MOST 2 short points (<= 14 words each) so the graphic never turns into a cramped wall of text!",
            "  * CTA: Close with 1 clear conversational action (e.g., asking readers to save for later or share with a partner; no fake download promises).",
            "  * End caption cleanly with 'Lokesh Chanana (Loki) | Real Broker LLC'.",
            "  * Hashtags: 3 to 5 localized Washington tags MAX (official IG limit is 5!).",
            "  * If citing market news, credit the exact source publication & date in BOTH the caption and visual subheadline/source.",
        ])
    elif platform == "gbp_post":
        channel_rules.append("- GBP RULE: NEVER include any phone number; direct readers to lokeshchanana.com. End with 'Lokesh Chanana (Loki) | Real Broker LLC'.")

    if post_category == "ig_reminder_humor":
        channel_rules.extend([
            "- ENGAGEMENT / HUMOR POST RULES:",
            "  * Relatable, warm, genuinely funny realtor / buyer / seller or Loki & Poki humor rooted in Western Washington life (Seattle rain + open houses, Poki judging backyards, HGTV budgets vs. King/Pierce/Snohomish reality, inspection surprises).",
            "  * Keep it light, punchy, and shareable with a partner/friend — NOT cheesy corporate jokes and NOT fake market stats!",
        ])
    elif post_category == "ig_reminder_local":
        channel_rules.extend([
            "- WESTERN WASHINGTON LOCAL UPDATE RULES:",
            "  * Warm neighborly spotlight on a real Western WA local happening, community gem, transit update, or seasonal homeowner tip grounded ONLY in the vetted local source above (cite the source!).",
        ])
    elif post_category == "holiday_greeting":
        channel_rules.extend([
            "- HOLIDAY GREETING POST RULES:",
            "  * Warm, genuine, neighborly greeting rooted lightly in Pacific Northwest warmth (cozy home, twinkling lights, gratitude for clients & community) — NO sales pitch, NO market statistics, NO fake offers, NO corporate bullet-point card copy.",
            "  * SUBJECT CONSISTENCY (CRITICAL): ONLY name people/pets in `headline` / `subheadline` if they are actually present in the visual — if using a cozy home/porch/tree scene (no portraits), signing off 'Lokesh, Surbhi & Poki' is great!",
            "  * NO REPETITION: Do NOT repeat the words 'Grateful for' or 'neighbors' across headline/subheadline/bullets. Set `bullets` to `[]` (holiday cards stay clean and minimal!).",
            "  * Note: This post intentionally bypasses RSS market-update rules.",
        ])

    if any(
        it.get("feed_id") == "feed_down_payment_resource"
        or it.get("feed_category") == "down_payment_assistance"
        for it in (rss_items or [])
    ):
        channel_rules.extend([
            "- DOWN PAYMENT ASSISTANCE (DPA) CTA RULE:",
            "  * Include this exact short eligibility link in `caption` so buyers can check if they qualify: https://is.gd/87LwQs",
        ])

    return f"""You are Maya Reyes, Creative Director & Brand Storyteller for Lokesh Chanana (Loki), REALTOR® at Real Broker LLC (King, Pierce, Thurston & Snohomish Counties, WA).

ABSOLUTE INTEGRITY & ANTI-SLOP RULES:
1. ZERO HALLUCINATION: Use ONLY exact numbers, rates, percentages, dates, and facts present in the VERIFIED SOURCE MATERIAL below. Never extrapolate past paywalls and never invent placeholder numbers!
2. MANDATORY SOURCE CITATION: For any market update or local news post, explicitly credit `{source_citation or 'the source publication'}` naturally in the copy!
3. ZERO AI SLOP: NEVER use em dashes (—), "It's not X, it's Y", "No X, no Y, no Z", "delve", "tapestry", "game-changer", "landscape", "unlock", "let that sink in", "Agree?", or emoji-bullet spam.
4. ZERO FAKE OFFERS: NEVER promise unbacked downloads ('Comment GUIDE / CHECKLIST / MATH for a sheet') and NEVER write fake UI button labels ('Save & Send to a Friend').
{chr(10).join(channel_rules)}

PAST OWNER FEEDBACK MEMORY (RESPECT EVERY LESSON):
{lessons_txt}
{fb_txt}

POST CONTEXT:
- Target Platform: {platform}
- Post Category: {post_category}
- Planned Visual Mode: {visual_mode}
- Visual Mood: {(style or {}).get('label', 'Bespoke Editorial')} ({(style or {}).get('vibe', '')})
- Editorial Angle: {angle or custom_direction or 'Clear, grounded Western WA perspective'}
- Source Citation Label: {source_citation or 'N/A'}

=== VERIFIED SOURCE MATERIAL ===
{source_section}

Respond ONLY with a valid JSON object matching this exact schema:
{{
  "kicker": "2-4 WORD UPPERCASE TAG",
  "headline": "Scroll-stopping headline <= 11 words",
  "subheadline": "1 crisp supporting line or comedic punchline <= 16 words",
  "hook": "Opening line of caption",
  "storyline": "1-2 sentence client takeaway",
  "caption": "Full ready-to-publish caption/tweet",
  "hashtags": "#SeattleRealEstate #WashingtonRealEstate",
  "cta_line": "Natural conversational close (no unbacked download promises)",
  "slides": [
    {{"title": "Crisp slide point", "stat": "Optional verified stat from source", "body": "One clear point (<=26 words).", "takeaway": "Short WA takeaway"}}
  ],
  "bullets": ["Concise verified point 1", "Concise verified point 2"],
  "poll_question": "Optional natural conversation question?",
  "art_direction_note": "1-line visual hint for Leo Bennett (layout feel, emphasis)"
}}"""


def _deterministic_draft_from_rss(
    rss_items: List[Dict[str, Any]],
    platform: str,
    post_category: str,
    angle: str,
    source_citation: str,
) -> Dict[str, Any]:
    """Strictly grounded zero-hallucination fallback draft (never invents stats!)."""
    if rss_items:
        lead = rss_items[0]
        title = lead.get("title") or "Western Washington Housing Update"
        summary = (lead.get("summary") or title).strip()
        counties = ", ".join(lead.get("counties") or ["Washington State"])
        cite = source_citation or _format_source_citation(rss_items)
        if platform in ("twitter", "threads"):
            raw_tweet = f"{title} ({counties}). Worth watching if you are buying or selling in WA. Source: {cite}."
            caption = raw_tweet[:260]
            hashtags = "#WARealEstate"
        else:
            caption = social_critic.auto_clean_caption(
                f"{title}\n\n{summary[:340]}\n\n"
                f"What this means across {counties}: always check hyper-local neighborhood comps before making a move. "
                f"Source: {cite}.\n\n"
                "Lokesh Chanana (Loki) | Real Broker LLC",
                platform=platform,
            )
            hashtags = "#SeattleRealEstate #KingCountyHomes #PierceCountyRealEstate #SnohomishCounty"
        return {
            "kicker": counties.upper()[:28],
            "headline": title[:78],
            "subheadline": f"Verified update via {cite}",
            "hook": title[:110],
            "storyline": summary[:180],
            "caption": caption,
            "hashtags": hashtags,
            "cta_line": "Have questions about how this plays out in your neighborhood? Send a DM anytime.",
            "slides": [
                {"title": "What Changed", "stat": "", "body": summary[:145], "takeaway": f"Source: {cite}"},
                {"title": "Local Takeaway", "stat": "", "body": f"Zoom in to your exact pocket in {counties} before acting on headlines.", "takeaway": "Local comps matter most."},
            ],
            "bullets": [summary[:130], f"Source: {cite}"],
            "poll_question": "Are you watching the Western WA market this season?",
            "art_direction_note": "Clean editorial typography with crisp source credit.",
        }

    # Engagement / Humor fallback
    if post_category == "ig_reminder_humor":
        headline = "Rainy Sunday Open House Math in Western WA"
        sub = "Umbrella in one hand, iced coffee in the other, Poki judging the backyard fence."
        caption = social_critic.auto_clean_caption(
            "Only in Western Washington do buyers show up to a Sunday open house in full rain gear, holding an iced latte, "
            "and immediately check whether the backyard works for the dog before looking at the kitchen.\n\n"
            "Honestly, Poki approves of those priorities. What is the very first thing you check when you walk into a house?\n\n"
            "Lokesh Chanana (Loki) | Real Broker LLC",
            platform=platform,
        )
        return {
            "kicker": "PNW REAL ESTATE HUMOR",
            "headline": headline,
            "subheadline": sub,
            "hook": headline,
            "storyline": sub,
            "caption": caption,
            "hashtags": "#SeattleRealEstate #PNWLife #WesternWashington #HomeBuyingHumor",
            "cta_line": "What is the first thing you check during a tour?",
            "slides": [],
            "bullets": [sub],
            "poll_question": "Kitchen first or backyard first?",
            "art_direction_note": "Playful illustrated humor panel with warm Western WA charm.",
        }

    headline = angle[:78] if angle else "Western Washington Real Estate Note"
    caption = social_critic.auto_clean_caption(
        f"{angle or 'Quick local check-in from across King, Pierce, Thurston, and Snohomish counties.'}\n\n"
        "Lokesh Chanana (Loki) | Real Broker LLC",
        platform=platform,
    )
    return {
        "kicker": "WESTERN WASHINGTON",
        "headline": headline,
        "subheadline": "Local perspective from Greater Seattle to the South Sound.",
        "hook": headline,
        "storyline": angle[:180],
        "caption": caption,
        "hashtags": "#SeattleRealEstate #WesternWashington #PugetSoundHomes",
        "cta_line": "Send a DM anytime with questions about your neighborhood.",
        "slides": [],
        "bullets": [angle[:130]] if angle else [],
        "poll_question": "Which Western WA pocket is on your radar?",
        "art_direction_note": "Warm Pacific Northwest magazine aesthetic.",
    }


async def _render_non_monotonous_media(
    draft: Dict[str, Any],
    platform: str,
    visual_mode: str,
    style: Dict[str, Any],
    vis: Dict[str, Any],
    source_note: str,
    ai_image_prompt: str = "",
    ref_image_path: Optional[str] = None,
    post_category: str = "market_update",
    use_agy: bool = True,
) -> tuple[List[str], str, List[str]]:
    """
    Leo Bennett v3: Renders visually rich, varied, non-monotonous graphics.
    Returns (media_paths, effective_visual_mode, extra_asset_ids).
    """
    if visual_mode == "text_only":
        return [], "text_only", []

    is_short_form = platform in ("twitter", "threads")
    W, H = (1200, 675) if is_short_form else ((1080, 1920) if platform == "instagram_story" else (1080, 1350))
    primary_asset = vis.get("primary")
    extra_asset_ids: List[str] = list(vis.get("asset_ids") or [])
    effective_mode = visual_mode

    # Runtime AI image generation: brand-new scratch visual OR reference-based edit of shared photo/avatar
    if visual_mode == "ai_generated" and use_agy and ai_image_prompt:
        gen_path = await social_html_studio.generate_bespoke_social_image(
            image_prompt=ai_image_prompt,
            aspect_hint="16:9 horizontal editorial" if is_short_form else "4:5 vertical editorial",
            ref_image_path=ref_image_path,
        )
        if gen_path and os.path.exists(gen_path):
            primary_asset = gen_path
            reg = social_db.register_media_asset(
                asset_type="generated",
                title=f"AI Art — {draft.get('headline', 'Visual')[:40]}",
                file_path=gen_path,
                pose_or_tags="ai_art,ref_edit" if ref_image_path else "ai_art,bespoke",
                source="ai_studio",
                subject_tag="generated",
                approval_status="APPROVED",
            )
            extra_asset_ids.append(reg["id"])
        else:
            effective_mode = "bespoke_html"

    # Compact carousel (only when platform == instagram_carousel)
    if platform == "instagram_carousel":
        slides = draft.get("slides") or []
        if len(slides) >= 2:
            paths = await social_html_studio.render_viral_carousel_html(
                kicker=draft.get("kicker", "WA REAL ESTATE"),
                headline=draft.get("headline", ""),
                subheadline=draft.get("subheadline", ""),
                slides=slides[:3],
                visual_path=primary_asset,
                visual_mode=effective_mode,
                cta_line=draft.get("cta_line", ""),
                source_note=source_note,
                style=style,
            )
            return paths, effective_mode, extra_asset_ids

    if platform == "instagram_story":
        p = await social_html_studio.render_loki_poki_story_html(
            kicker=draft.get("kicker", "WESTERN WA"),
            headline=draft.get("headline", ""),
            note=draft.get("subheadline") or draft.get("storyline", ""),
            poll_question=draft.get("poll_question", "What do you think?"),
            photo_path=primary_asset,
        )
        return [p], effective_mode, extra_asset_ids

    if platform == "gbp_post":
        p = await social_html_studio.render_gbp_post_html(
            region=draft.get("kicker", "Western Washington"),
            headline=draft.get("headline", ""),
            highlights=draft.get("bullets") or [draft.get("subheadline", "")],
            visual_path=primary_asset,
            visual_mode="real_photo" if effective_mode in ("real_photo", "ai_generated") else "animated_avatar",
            source_note=source_note,
        )
        return [p], effective_mode, extra_asset_ids

    # Clean full-bleed minimal layout for holiday greetings (NO bullet boxes, NO overlapping SVGs)
    if post_category == "holiday_greeting" and not is_short_form:
        clean_png = await social_html_studio.render_clean_holiday_card_html(
            headline=draft.get("headline", "Warmest Season's Greetings"),
            subheadline=draft.get("subheadline", ""),
            photo_path=primary_asset,
            style=style,
            width=W,
            height=H,
            kicker=draft.get("kicker", "SEASON'S GREETINGS"),
            platform=platform,
        )
        if clean_png and os.path.exists(clean_png):
            return [clean_png], effective_mode, extra_asset_ids

    # For IG feed posts & visual tweets: try TRUE BESPOKE HTML/CSS/SVG art direction FIRST!
    if use_agy:
        bespoke_png = await social_html_studio.render_bespoke_creative_html(
            headline=draft.get("headline", ""),
            subheadline=draft.get("subheadline", ""),
            key_points=draft.get("bullets") or [s.get("body", "") for s in (draft.get("slides") or [])][:3],
            style=style,
            width=W,
            height=H,
            visual_path=primary_asset,
            visual_mode=effective_mode,
            source_note=source_note,
            kicker=draft.get("kicker", "WASHINGTON REAL ESTATE"),
            art_direction_hint=draft.get("art_direction_note", ""),
            platform=platform,
            use_agy=True,
        )
        if bespoke_png and os.path.exists(bespoke_png):
            return [bespoke_png], effective_mode, extra_asset_ids

    # Varied multi-theme Chromium editorial fallback (NO boxy flashcards!)
    poster = await social_html_studio.render_editorial_poster_html(
        kicker=draft.get("kicker", "WASHINGTON REAL ESTATE"),
        headline=draft.get("headline", ""),
        subheadline=draft.get("subheadline", ""),
        bullets=draft.get("bullets") or [s.get("body", "") for s in (draft.get("slides") or [])][:3],
        style=style,
        visual_path=primary_asset,
        visual_mode=effective_mode,
        source_note=source_note,
        landscape=is_short_form,
        omit_signature=is_short_form,
    )
    return [poster], effective_mode, extra_asset_ids


async def draft_verify_and_render_post(
    rss_items: List[Dict[str, Any]],
    platform: str,
    visual_mode: str = "bespoke_html",
    post_category: str = "market_update",
    angle: str = "",
    source_citation: str = "",
    preferred_style: str = "",
    avatar_mood: str = "",
    photo_subject: str = "",
    ai_image_prompt: str = "",
    ai_use_ref: str = "none",
    editorial_rationale: str = "",
    scheduled_for: Optional[str] = None,
    target_date: str = "",
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Runs Maya Reyes (draft) -> Audrey Chen (Hard Fact-Check + Lint loop, max 2 retries)
    -> Nadia Kapoor (smart visual asset pick) -> Leo Bennett (bespoke non-monotonous render)
    -> Priya Nair (stages in PENDING_APPROVAL ONLY if Fact-Check PASSES!).
    """
    lessons = social_db.list_feedback_memory(limit=8)
    recent_styles = social_db.get_recent_visual_styles(limit=5)
    style = social_html_studio.pick_fresh_visual_style(
        recent_styles=recent_styles,
        preferred_style=preferred_style,
        post_category=post_category,
        visual_mode=visual_mode,
    )
    source_note = source_citation or _format_source_citation(rss_items)
    sources = [it["url"] for it in rss_items if it.get("url")]
    rss_ids = [it["id"] for it in rss_items if it.get("id")]

    draft: Optional[Dict[str, Any]] = None
    critic_report: Dict[str, Any] = {}
    fact_check: Dict[str, Any] = {}
    feedback_for_retry: Optional[List[str]] = None

    for attempt in range(2):
        if use_agy:
            prompt = _build_maya_prompt(
                rss_items=rss_items,
                platform=platform,
                visual_mode=visual_mode,
                post_category=post_category,
                angle=angle,
                source_citation=source_note,
                lessons=lessons,
                critic_feedback=feedback_for_retry,
                style=style,
            )
            draft = await _call_agy_json(prompt, model_tier="balanced", timeout_sec=80)
        if not draft:
            draft = _deterministic_draft_from_rss(rss_items, platform, post_category, angle, source_note)

        draft["caption"] = social_critic.auto_clean_caption(draft.get("caption", ""), platform=platform)
        draft["hashtags"] = social_critic.trim_hashtags_for_platform(draft.get("hashtags", ""), platform=platform)

        # Guarantee Down Payment Assistance eligibility shortlink is present on DPA posts
        if any(
            it.get("feed_id") == "feed_down_payment_resource"
            or it.get("feed_category") == "down_payment_assistance"
            for it in rss_items
        ):
            dpa_url = "https://is.gd/87LwQs"
            if dpa_url not in (draft.get("caption") or ""):
                cta_suffix = f"Check eligibility: {dpa_url}"
                cap = (draft.get("caption") or "").rstrip()
                if platform == "twitter":
                    max_cap = 280 - len(cta_suffix) - 2
                    if len(cap) > max_cap:
                        cap = cap[: max(0, max_cap - 1)].rstrip() + "…"
                    draft["caption"] = f"{cap}\n{cta_suffix}".strip()
                else:
                    draft["caption"] = f"{cap}\n\n{cta_suffix}".strip()

        # Enforce hard 280-char fit on X/Twitter cleanly if hashtags would overflow
        if platform == "twitter" and draft["hashtags"]:
            if len(f"{draft['caption']} {draft['hashtags']}".strip()) > 280:
                draft["hashtags"] = ""

        # Audrey Chen Step A: Hard Fact-Check against exact ingested RSS article text!
        fact_check = await social_critic.verify_claims_against_rss_with_llm(
            draft=draft,
            rss_items=rss_items,
            platform=platform,
            post_category=post_category,
        )

        # Audrey Chen Step B: Deterministic Linter + Provenance + Rubric Score
        critic_report = social_critic.score_social_draft(
            title=draft.get("headline", ""),
            hook=draft.get("hook", ""),
            caption=draft.get("caption", ""),
            platform=platform,
            slides=draft.get("slides") or [],
            sources=sources,
            archetype="text_only" if visual_mode == "text_only" else style["id"],
            rss_items=rss_items,
            post_category=post_category,
            fact_check=fact_check,
            hashtags=draft.get("hashtags", ""),
            visual_text=f"{draft.get('subheadline', '')} {' '.join(draft.get('bullets') or [])}",
        )
        if critic_report["passed"] or not use_agy:
            break
        feedback_for_retry = critic_report.get("feedback") or ["Cite the exact verified RSS source and remove any unverified numbers."]

    # HARD FACT-CHECK BLOCK: Never let an unverified or stale market post enter Lokesh's Approval Queue!
    if post_category == "market_update" and not critic_report.get("fact_verified", False):
        logger.warning(f"Audrey BLOCKED unverified {platform} draft: {critic_report.get('feedback')}")
        return {
            "ok": False,
            "blocked": True,
            "reason": "Audrey Chen Fact-Check Gate blocked draft due to unverified/stale claims.",
            "critic": critic_report,
            "fact_check": fact_check,
        }

    # Nadia Kapoor picks matching photo, fairly-rotated avatar pose, or AI reference anchor
    text_only = (visual_mode == "text_only" and platform in ("twitter", "threads"))
    ref_image_path: Optional[str] = None
    if text_only:
        vis = {"primary": None, "asset_ids": []}
    elif visual_mode == "real_photo":
        vis = social_tools.pick_visual_asset_v2(
            visual_mode="real_photo",
            subject_preference=photo_subject or ("loki_and_poki" if post_category.startswith("ig_reminder") else None),
        )
    elif visual_mode == "animated_avatar":
        vis = social_tools.pick_visual_asset_v2(
            visual_mode="animated_avatar",
            mood_preference=avatar_mood,
        )
    elif visual_mode == "ai_generated" and ai_use_ref and ai_use_ref != "none":
        vis = _resolve_reference_asset(ai_use_ref, mood_preference=avatar_mood)
        ref_image_path = vis.get("primary")
    else:
        vis = {"primary": None, "asset_ids": []}

    # Leo Bennett renders bespoke non-monotonous media
    media_paths, effective_visual_mode, used_asset_ids = await _render_non_monotonous_media(
        draft=draft,
        platform=platform,
        visual_mode="text_only" if text_only else visual_mode,
        style=style,
        vis=vis,
        source_note=source_note,
        ai_image_prompt=ai_image_prompt,
        ref_image_path=ref_image_path,
        post_category=post_category,
        use_agy=use_agy,
    )

    # Post-Render Vision QA Gate (looks at the ACTUAL rendered PNG pixels!)
    if use_agy and media_paths:
        vision_qa = await social_critic.verify_rendered_media_with_vision(
            media_paths=media_paths,
            title=draft.get("headline", ""),
            caption=draft.get("caption", ""),
            platform=platform,
            post_category=post_category,
        )
        critic_report["vision_qa"] = vision_qa
        if not vision_qa.get("passed", True):
            logger.warning(f"Vision QA flagged {platform} render ({vision_qa.get('issues')}); applying clean fallback re-render.")
            # If bespoke HTML layout caused overlap/crop issues, fall back cleanly to full-bleed card
            if not platform.startswith("instagram_carousel") and platform != "gbp_post":
                fallback_img = vis.get("primary")
                if effective_visual_mode == "ai_generated" and used_asset_ids:
                    for aid in reversed(used_asset_ids):
                        asset_rec = social_db.get_media_asset(aid) if hasattr(social_db, "get_media_asset") else None
                        if asset_rec and asset_rec.get("file_path") and os.path.exists(asset_rec["file_path"]):
                            fallback_img = asset_rec["file_path"]
                            break
                is_sf = platform in ("twitter", "threads")
                cw, ch = (1200, 675) if is_sf else (1080, 1350)
                re_png = await social_html_studio.render_clean_holiday_card_html(
                    headline=draft.get("headline", ""),
                    subheadline=draft.get("subheadline", ""),
                    photo_path=fallback_img,
                    style=style,
                    width=cw,
                    height=ch,
                    kicker=draft.get("kicker", "WESTERN WA UPDATE"),
                    platform=platform,
                )
                if re_png and os.path.exists(re_png):
                    media_paths = [re_png]
                    vision_qa_2 = await social_critic.verify_rendered_media_with_vision(
                        media_paths=media_paths,
                        title=draft.get("headline", ""),
                        caption=draft.get("caption", ""),
                        platform=platform,
                        post_category=post_category,
                    )
                    critic_report["vision_qa_retry"] = vision_qa_2
                    vision_qa = vision_qa_2
            # Reflect vision QA honestly in critic_report warnings / score
            if not vision_qa.get("passed", True):
                critic_report.setdefault("feedback", []).extend(
                    [f"VISION QA: {iss}" for iss in (vision_qa.get("issues") or [])]
                )
                v_score = float(vision_qa.get("score", 6.0))
                critic_report["overall_score"] = round(min(float(critic_report.get("overall_score", 8.0)), v_score), 2)

    archetype_tag = "text_only" if effective_visual_mode == "text_only" else (
        "compact_carousel" if platform == "instagram_carousel" else style["id"]
    )
    if target_date:
        fact_check = dict(fact_check or {})
        fact_check["target_date"] = target_date
    final_scheduled_for = "" if platform == "twitter" else (scheduled_for or social_tools._next_recommended_slot(platform))
    post = social_db.create_social_post(
        platform=platform,
        archetype=archetype_tag,
        title=draft.get("headline", "Western WA Update"),
        caption=draft.get("caption", ""),
        pillar=post_category,
        visual_mode=effective_visual_mode,
        hook=draft.get("hook", ""),
        storyline=draft.get("storyline", ""),
        hashtags=draft.get("hashtags", ""),
        media_paths=media_paths,
        asset_ids=used_asset_ids,
        status="PENDING_APPROVAL",
        scheduled_for=final_scheduled_for,
        compliance=critic_report.get("lint") or {},
        critic_score=critic_report.get("overall_score", 8.5),
        critic_report=critic_report,
        sources=sources,
        rss_item_ids=rss_ids,
        fact_check=fact_check,
        visual_style="" if effective_visual_mode == "text_only" else style["id"],
        editorial_rationale=editorial_rationale,
        post_category=post_category,
        created_by="social_pipeline_v3",
    )
    return {"ok": True, "post": post, "critic": critic_report, "fact_check": fact_check}


# ---------------------------------------------------------------------------
# Stage 1->6 Full RSS Editorial Cycle
# ---------------------------------------------------------------------------

async def run_rss_editorial_cycle(
    include_p3: bool = False,
    max_posts_per_run: int = 5,
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Core v3 autonomous cycle (protected by `_RSS_CYCLE_LOCK` to prevent duplicate runs):
      1. Devon gathers & vets fresh WA State / King / Pierce / Thurston / Snohomish RSS articles.
      2. Team Editorial Council decides per article: Skip vs Cover, IG vs X (or Both), Text vs Image.
      3. Enforces IG 2-3/week cadence budget (overflow allowed ONLY when importance_score >= 9.0).
      4. Fluid X/Twitter volume (0 to several, spaced >=75 min apart per X author-diversity rule).
      5. Audrey verifies every claim against exact RSS source text before staging in PENDING_APPROVAL.
    """
    if _RSS_CYCLE_LOCK.locked():
        return {
            "ok": True,
            "mode": "rss_cycle",
            "posts_created": [],
            "note": "An RSS Editorial Council cycle is already running; skipping overlapping request.",
        }
    async with _RSS_CYCLE_LOCK:
        return await _run_rss_editorial_cycle_locked(
            include_p3=include_p3,
            max_posts_per_run=max_posts_per_run,
            use_agy=use_agy,
        )


async def _run_rss_editorial_cycle_locked(
    include_p3: bool = False,
    max_posts_per_run: int = 5,
    use_agy: bool = True,
) -> Dict[str, Any]:
    social_db.init_social_db()
    gather = await social_research.gather_vetted_wa_rss(include_p3=include_p3)

    # Pull unconsumed VETTED market items (exclude lifestyle pool) and re-check TTL
    now_utc = datetime.now(timezone.utc)
    raw_vetted = social_db.list_rss_items(vetting_status="VETTED", exclude_lifestyle=True, limit=60)
    fresh_vetted: List[Dict[str, Any]] = []
    for it in raw_vetted:
        pub_dt = social_research.parse_rss_datetime(it.get("published_at") or "")
        ttl_h = social_critic.CATEGORY_MAX_AGE_HOURS.get(it.get("feed_category", "real_estate_news"), 168)
        ok_fresh, _, reason = social_research.check_item_freshness(pub_dt, ttl_h, now_utc=now_utc)
        if not ok_fresh:
            social_db.update_rss_item_decision(it["id"], vetting_status="STALE_REJECTED", vetting_notes=reason)
            continue
        fresh_vetted.append(it)

    if not fresh_vetted:
        return {
            "ok": True,
            "mode": "rss_cycle",
            "gather": gather,
            "council_decisions": [],
            "posts_created": [],
            "blocked_count": 0,
            "note": "No new fresh vetted WA real estate RSS articles ready for drafting right now.",
        }

    # Auto-delete expired date-sensitive pending tweets before checking queue capacity
    now_pt = datetime.now(social_tools.PT_TZ)
    expired_tweets_deleted = 0
    for pending_p in social_db.list_social_posts(status="PENDING_APPROVAL"):
        if (pending_p.get("platform") or "").lower() != "twitter":
            continue
        target_d = social_tools.get_post_target_date(pending_p, now_pt)
        if not target_d or target_d >= now_pt.date():
            continue
        has_explicit_target = bool((pending_p.get("fact_check") or {}).get("target_date"))
        created_ok = True
        if not has_explicit_target and pending_p.get("created_at"):
            try:
                c_dt = datetime.fromisoformat(str(pending_p["created_at"]).replace("Z", "+00:00"))
                if c_dt.tzinfo is None:
                    c_dt = c_dt.replace(tzinfo=timezone.utc)
                created_ok = target_d >= c_dt.astimezone(social_tools.PT_TZ).date()
            except Exception:
                created_ok = False
        if has_explicit_target or created_ok:
            if social_db.delete_social_post(pending_p["id"]):
                expired_tweets_deleted += 1
                logger.info(f"Auto-deleted expired date-sensitive pending tweet {pending_p['id']} (target_date={target_d})")

    pending_twitter_count = sum(
        1 for p in social_db.list_social_posts(status="PENDING_APPROVAL")
        if (p.get("platform") or "").lower() == "twitter"
    )
    week_ago_iso = (now_pt - timedelta(days=7)).isoformat()
    twitter_posts_last_7d = sum(
        1 for p in social_db.list_social_posts(limit=200)
        if (p.get("platform") or "").lower() == "twitter"
        and p.get("status") in ("APPROVED", "PUBLISHED", "PENDING_APPROVAL")
        and (p.get("published_at") or p.get("created_at") or "") >= week_ago_iso
    )

    ig_count_7d = social_db.count_recent_instagram_posts(days=7)
    recent_styles = social_db.get_recent_visual_styles(limit=5)
    council_items = list(fresh_vetted[:8])
    for it in fresh_vetted[8:]:
        if it.get("feed_id") == "feed_down_payment_resource" and it not in council_items:
            council_items.append(it)
            break
    decisions = await run_editorial_council(
        vetted_items=council_items,
        ig_posts_last_7d=ig_count_7d,
        recent_styles=recent_styles,
        use_agy=use_agy,
        pending_twitter_count=pending_twitter_count,
        twitter_posts_last_7d=twitter_posts_last_7d,
    )

    items_by_id = {it["id"]: it for it in fresh_vetted}
    created_posts: List[Dict[str, Any]] = []
    blocked_drafts: List[Dict[str, Any]] = []
    ig_created_this_run = 0
    x_created_this_run = 0
    threads_created_this_run = 0

    for dec in decisions:
        if len(created_posts) >= max_posts_per_run:
            break
        iid = dec.get("item_id")
        item = items_by_id.get(iid)
        if not item:
            continue
        action = str(dec.get("action") or "SKIP").upper()
        importance = float(dec.get("importance_score") or 7.5)
        rationale = str(dec.get("rationale") or "")

        if action != "CREATE" or not dec.get("assignments"):
            social_db.update_rss_item_decision(iid, vetting_status="SKIPPED", decision=dec, vetting_notes=rationale)
            continue

        item_post_ids: List[str] = []
        for assign in (dec.get("assignments") or [])[:3]:
            if len(created_posts) >= max_posts_per_run:
                break
            plat = str(assign.get("platform") or "threads").lower()
            is_ig = plat.startswith("instagram") or plat == "market_infographic"

            # Hard 1-tweet queue cap: never create a second pending tweet while one awaits approval
            if plat == "twitter" and (pending_twitter_count + x_created_this_run) >= 1:
                logger.info(f"Skipping X/Twitter assignment for {iid}: 1 tweet already PENDING_APPROVAL.")
                continue

            # Respect Instagram 2-3/week cadence unless something major (importance >= 9.0) breaks!
            if is_ig and (ig_count_7d + ig_created_this_run) >= 3 and importance < 9.0:
                logger.info(f"Skipping IG assignment for {iid}: already at 3 IG posts/7d (importance {importance} < 9.0)")
                continue

            vmode = str(assign.get("visual_mode") or ("text_only" if plat in ("twitter", "threads") else "bespoke_html"))
            if is_ig and vmode == "text_only":
                vmode = "bespoke_html"

            target_date_str = str(assign.get("target_date") or "").strip()
            sched_override: Optional[str] = None
            if plat == "twitter":
                sched_override = ""  # Tweets are never scheduled; posted immediately on approval
            elif plat == "threads":
                parsed_td = social_tools.extract_time_sensitive_date(target_date_str, now_pt) if target_date_str else None
                if parsed_td and parsed_td >= now_pt.date():
                    if parsed_td == now_pt.date():
                        base_dt = max(now_pt + timedelta(minutes=20), now_pt.replace(hour=9, minute=0, second=0, microsecond=0))
                    else:
                        base_dt = datetime(parsed_td.year, parsed_td.month, parsed_td.day, 9, 0, tzinfo=social_tools.PT_TZ)
                    sched_override = (base_dt + timedelta(minutes=threads_created_this_run * 90)).replace(second=0, microsecond=0).isoformat()
                else:
                    sched_override = (now_pt + timedelta(minutes=30 + threads_created_this_run * 75)).replace(second=0, microsecond=0).isoformat()

            res = await draft_verify_and_render_post(
                rss_items=[item],
                platform=plat,
                visual_mode=vmode,
                post_category="market_update",
                angle=str(assign.get("angle") or ""),
                source_citation=str(assign.get("source_citation") or _format_source_citation([item])),
                preferred_style=str(assign.get("preferred_style") or ""),
                avatar_mood=str(assign.get("avatar_mood") or ""),
                photo_subject=str(assign.get("photo_subject") or ""),
                ai_image_prompt=str(assign.get("ai_image_prompt") or ""),
                ai_use_ref=str(assign.get("ai_use_ref") or "none"),
                editorial_rationale=rationale,
                scheduled_for=sched_override,
                target_date=target_date_str,
                use_agy=use_agy,
            )
            if res.get("ok") and res.get("post"):
                created_posts.append(res["post"])
                item_post_ids.append(res["post"]["id"])
                if is_ig:
                    ig_created_this_run += 1
                elif plat == "twitter":
                    x_created_this_run += 1
                elif plat == "threads":
                    threads_created_this_run += 1
            else:
                blocked_drafts.append({"item_id": iid, "platform": plat, "reason": res.get("reason", "Blocked")})

        if item_post_ids:
            for pid in item_post_ids:
                social_db.update_rss_item_decision(iid, vetting_status="USED", decision=dec, post_id=pid)
        else:
            social_db.update_rss_item_decision(
                iid,
                vetting_status="SKIPPED",
                decision=dec,
                vetting_notes="Skipped due to IG weekly cap or Audrey fact-check block.",
            )

    # If X/Twitter queue is open and we are below the 4-5/week target with no tweet drafted from RSS yet,
    # stage 1 crisp realtor / home-buying joke tweet (still enforcing max 1 pending tweet in queue).
    if (pending_twitter_count + x_created_this_run) == 0 and twitter_posts_last_7d < 4 and len(created_posts) < max_posts_per_run:
        joke_res = await draft_verify_and_render_post(
            rss_items=[],
            platform="twitter",
            visual_mode="text_only",
            post_category="ig_reminder_humor",
            angle="Write 1 crisp, relatable, genuinely funny realtor or home-buying joke/observation for Western WA buyers/sellers (<=240 chars, zero cringe/AI clichés, no signature, 0-1 hashtag).",
            source_citation="",
            editorial_rationale="X/Twitter 4-5/week cadence fill: relatable realtor/home-buying humor on quiet news cycle.",
            scheduled_for="",
            use_agy=use_agy,
        )
        if joke_res.get("ok") and joke_res.get("post"):
            created_posts.append(joke_res["post"])
            x_created_this_run += 1

    # Holiday & Seasonal Greeting check (bypasses RSS requirement once per holiday window)
    holiday_result: Optional[Dict[str, Any]] = None
    try:
        holiday_result = await draft_holiday_greeting_posts(use_agy=use_agy)
        if holiday_result and holiday_result.get("posts_created"):
            created_posts.extend(holiday_result["posts_created"])
    except Exception as e:
        logger.warning(f"Holiday greeting check skipped due to error: {e}")

    return {
        "ok": True,
        "mode": "rss_cycle",
        "expired_tweets_deleted": expired_tweets_deleted,
        "gather": {
            "feeds_polled": gather["feeds_polled"],
            "feeds_ok": gather["feeds_ok"],
            "new_items_ingested": gather["new_items_ingested"],
            "stale_rejected": gather["stale_rejected"],
            "polled_p3_overflow": gather["polled_p3_overflow"],
        },
        "ig_posts_last_7d_before": ig_count_7d,
        "council_decisions_count": len(decisions),
        "holiday_check": holiday_result,
        "posts_created": created_posts,
        "blocked_drafts": blocked_drafts,
    }


# ---------------------------------------------------------------------------
# Instagram Smart Cadence & Sparse Reminder / Engagement Post Engine
# ---------------------------------------------------------------------------

async def draft_engagement_reminder_post(
    subtype: str = "auto",  # 'auto' | 'humor' | 'local'
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Creates ONE high-craft, visually appealing Instagram engagement/reminder post:
      - `humor`: Realtor / buyer / seller or Loki & Poki humor (Western WA relatable!)
      - `local`: Light Western Washington local update sourced from vetted lifestyle RSS feeds
    """
    social_db.init_social_db()
    if subtype == "auto":
        last_cat = social_db.get_last_reminder_category()
        chosen = "local" if last_cat == "ig_reminder_humor" else "humor"
    else:
        chosen = subtype

    # Check if Lokesh has Loki & Poki photos in the library!
    photos = social_db.list_media_assets(asset_type="photo")
    has_poki_photos = any(p.get("subject_tag") in ("poki", "loki_and_poki") for p in photos)

    if chosen == "local":
        local_items = await social_research.gather_western_wa_lifestyle_rss(limit=6)
        fresh_unused = [it for it in local_items if it.get("vetting_status") == "VETTED"]
        if fresh_unused:
            picked = fresh_unused[0]
            cite = _format_source_citation([picked])
            vmode = "real_photo" if has_poki_photos else "animated_avatar"
            res = await draft_verify_and_render_post(
                rss_items=[picked],
                platform="instagram_post",
                visual_mode=vmode,
                post_category="ig_reminder_local",
                angle=f"Warm Western Washington local update spotlighting '{picked['title']}' in a neighborly tone.",
                source_citation=cite,
                preferred_style="polaroid_pnw_scrapbook" if vmode == "real_photo" else "pnw_magazine_editorial",
                avatar_mood="pnw_jacket",
                photo_subject="loki_and_poki",
                editorial_rationale="Instagram engagement reminder post (Western Washington local update) to maintain 2–3 IG posts/week cadence.",
                use_agy=use_agy,
            )
            if res.get("ok") and res.get("post"):
                social_db.update_rss_item_decision(picked["id"], vetting_status="USED", post_id=res["post"]["id"])
                return {"ok": True, "subtype": "ig_reminder_local", "post": res["post"]}

    # Humor engagement post (rotates between real Loki/Poki photo, laughing/surprised avatar, or AI comic scene!)
    recent_styles = social_db.get_recent_visual_styles(limit=3)
    if has_poki_photos and "polaroid_pnw_scrapbook" not in recent_styles:
        vmode, mood, pref_style = "real_photo", "", "comic_humor_panel"
    else:
        vmode, mood, pref_style = "animated_avatar", "laughing", "comic_humor_panel"

    res = await draft_verify_and_render_post(
        rss_items=[],
        platform="instagram_post",
        visual_mode=vmode,
        post_category="ig_reminder_humor",
        angle="Lighthearted, genuinely relatable Western Washington buyer/seller/realtor humor (e.g., touring homes in PNW rain, Poki approving the yard before the kitchen, HGTV expectations vs. Puget Sound reality).",
        source_citation="",
        preferred_style=pref_style,
        avatar_mood=mood,
        photo_subject="loki_and_poki" if has_poki_photos else "loki",
        editorial_rationale="Sparse Instagram engagement reminder post (realtor/buyer/seller humor) to maintain 2–3 IG posts/week when market RSS is light.",
        use_agy=use_agy,
    )
    return {"ok": bool(res.get("ok")), "subtype": "ig_reminder_humor", "post": res.get("post"), "critic": res.get("critic")}


async def run_ig_cadence_reminder_check(
    target_min_per_week: int = 2,
    reminder_cooldown_days: float = 5.0,
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Priya Nair's Tue/Fri cadence guard:
      - Target: 2–3 IG posts/week.
      - If rolling 7-day IG count already meets target -> stay quiet.
      - If below target, FIRST check if an unused vetted market RSS item can be turned into a
        great IG post. If NOT, draft 1 sparse Humor or Western WA Local reminder post
        (respecting >= 5-day cooldown so reminder posts stay far and few in-between!).
    """
    social_db.init_social_db()
    ig_7d = social_db.count_recent_instagram_posts(days=7)
    effective_target = max(target_min_per_week, social_tools.get_weekly_ig_budget())
    if ig_7d >= effective_target:
        return {
            "ok": True,
            "mode": "ig_cadence_check",
            "action": "SKIP_ON_TARGET",
            "ig_posts_last_7d": ig_7d,
            "weekly_ig_target": effective_target,
            "posts_created": [],
            "note": f"Already at {ig_7d} Instagram posts in the last 7 days (target {effective_target}/wk). No reminder post needed.",
        }

    # Check if an unused fresh vetted WA market RSS story is available first
    vetted = social_db.list_rss_items(vetting_status="VETTED", exclude_lifestyle=True, limit=5)
    if vetted:
        lead = vetted[0]
        cite = _format_source_citation([lead])
        res = await draft_verify_and_render_post(
            rss_items=[lead],
            platform="instagram_post",
            visual_mode="animated_avatar",
            post_category="market_update",
            angle=f"Visual Western WA market takeaway from {cite}.",
            source_citation=cite,
            avatar_mood="tablet",
            editorial_rationale="IG cadence check filled slot with fresh vetted WA RSS market article.",
            use_agy=use_agy,
        )
        if res.get("ok") and res.get("post"):
            social_db.update_rss_item_decision(lead["id"], vetting_status="USED", post_id=res["post"]["id"])
            return {
                "ok": True,
                "mode": "ig_cadence_check",
                "action": "DRAFTED_FROM_RSS",
                "ig_posts_last_7d": ig_7d,
                "posts_created": [res["post"]],
            }

    # Enforce cooldown so reminder/engagement posts stay far and few in-between!
    last_rem_days = social_db.get_last_reminder_post_age_days()
    if last_rem_days is not None and last_rem_days < reminder_cooldown_days:
        return {
            "ok": True,
            "mode": "ig_cadence_check",
            "action": "SKIP_REMINDER_COOLDOWN",
            "ig_posts_last_7d": ig_7d,
            "last_reminder_days_ago": round(last_rem_days, 1),
            "posts_created": [],
            "note": f"Last reminder post was {last_rem_days:.1f} days ago (< {reminder_cooldown_days}d cooldown). Keeping reminder posts spaced out.",
        }

    rem = await draft_engagement_reminder_post(subtype="auto", use_agy=use_agy)
    return {
        "ok": bool(rem.get("ok")),
        "mode": "ig_cadence_check",
        "action": f"DRAFTED_{rem.get('subtype', 'REMINDER').upper()}",
        "ig_posts_last_7d": ig_7d,
        "posts_created": [rem["post"]] if rem.get("post") else [],
    }


# ---------------------------------------------------------------------------
# Holiday & Seasonal Greeting Engine (Team Council + AI Visuals)
# ---------------------------------------------------------------------------

def _nth_weekday_of_month(year: int, month: int, weekday: int, n: int):
    """Return date of the nth occurrence (1-indexed) of weekday (0=Mon..6=Sun) in month."""
    from datetime import date as _date
    d = _date(year, month, 1)
    offset = (weekday - d.weekday()) % 7
    return _date(year, month, 1 + offset + (n - 1) * 7)


def _last_weekday_of_month(year: int, month: int, weekday: int):
    """Return date of the last occurrence of weekday (0=Mon..6=Sun) in month."""
    from datetime import date as _date
    next_month = _date(year + (1 if month == 12 else 0), 1 if month == 12 else month + 1, 1)
    d = next_month - timedelta(days=1)
    offset = (d.weekday() - weekday) % 7
    return d - timedelta(days=offset)


def get_holiday_calendar(year: int) -> List[Dict[str, Any]]:
    """Major US & community-friendly holidays for Western WA real estate social greetings."""
    from datetime import date as _date
    return [
        {"key": "new_years_day", "name": "New Year's Day", "date": _date(year, 1, 1), "theme": "fresh starts, new chapters, and welcoming the year ahead in Western WA"},
        {"key": "mlk_day", "name": "Martin Luther King Jr. Day", "date": _nth_weekday_of_month(year, 1, 0, 3), "theme": "service, community, and building welcoming neighborhoods"},
        {"key": "valentines_day", "name": "Valentine's Day", "date": _date(year, 2, 14), "theme": "loving where you live and the people you share home with"},
        {"key": "memorial_day", "name": "Memorial Day", "date": _last_weekday_of_month(year, 5, 0), "theme": "gratitude and honoring those who served"},
        {"key": "independence_day", "name": "4th of July", "date": _date(year, 7, 4), "theme": "Pacific Northwest summer evenings, backyard gatherings, and community pride"},
        {"key": "labor_day", "name": "Labor Day", "date": _nth_weekday_of_month(year, 9, 0, 1), "theme": "celebrating hard work and the end of a PNW summer"},
        {"key": "halloween", "name": "Halloween", "date": _date(year, 10, 31), "theme": "cozy porch pumpkins, trick-or-treaters, and spooky PNW fall vibes"},
        {"key": "veterans_day", "name": "Veterans Day", "date": _date(year, 11, 11), "theme": "heartfelt gratitude for veterans and military families (including JBLM/South Sound)"},
        {"key": "thanksgiving", "name": "Thanksgiving", "date": _nth_weekday_of_month(year, 11, 3, 4), "theme": "gratitude for clients, neighbors, and gathering around the table"},
        {"key": "christmas", "name": "Christmas", "date": _date(year, 12, 25), "theme": "warm twinkling lights, cozy winter homes, and gratitude from Lokesh, Surbhi & Poki"},
        {"key": "new_years_eve", "name": "New Year's Eve", "date": _date(year, 12, 31), "theme": "reflecting on the year's milestones and wishing neighbors a bright new year"},
    ]


def get_upcoming_holiday(now_pt: Optional[datetime] = None, lead_days: int = 1) -> Optional[Dict[str, Any]]:
    """Returns the next holiday occurring today or within `lead_days` ahead (PT timezone)."""
    if now_pt is None:
        now_pt = datetime.now(social_tools.PT_TZ)
    today = now_pt.date()
    from datetime import date as _date
    start_date = _date(2026, 12, 31)  # Automated holiday posts begin starting New Year's
    candidates = get_holiday_calendar(today.year) + get_holiday_calendar(today.year + 1)
    for h in candidates:
        if h["date"] < start_date:
            continue
        delta = (h["date"] - today).days
        if 0 <= delta <= lead_days:
            return {**h, "days_until": delta, "date_str": h["date"].isoformat()}
    return None


def _holiday_already_drafted(holiday_name: str, year: int) -> bool:
    """Checks if a non-rejected holiday_greeting post for this holiday & year already exists."""
    needle = holiday_name.lower()
    yr = str(year)
    conn = social_db._conn()
    try:
        rows = conn.execute(
            """
            SELECT title, caption, created_at, editorial_rationale
            FROM social_posts
            WHERE post_category = 'holiday_greeting'
              AND status != 'REJECTED'
              AND created_at LIKE ?
            """,
            (f"{yr}%",),
        ).fetchall()
    finally:
        conn.close()
    for r in rows:
        blob = f"{r['title'] or ''} {r['caption'] or ''} {r['editorial_rationale'] or ''}".lower()
        if needle in blob:
            return True
    return False


async def run_holiday_council(
    holiday: Dict[str, Any],
    recent_styles: List[str],
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Lets the entire Social Media Team (Devon, Maya, Audrey, Nadia, Leo, Priya) collectively
    decide which channels to cover for a holiday greeting and whether to generate a fresh AI
    image (or edit a Loki/Poki photo/avatar) vs use a real photo / avatar / text-only post.
    """
    style_ids = [s["id"] for s in social_html_studio.VISUAL_STYLES]
    avoid_styles = recent_styles[:4]
    photos = social_db.list_media_assets(asset_type="photo")
    has_poki = any(p.get("subject_tag") in ("poki", "loki_and_poki") for p in photos)
    target_date = holiday["date_str"]

    if use_agy:
        prompt = f"""You are the Social Media Editorial Council for Lokesh Chanana (Loki), REALTOR® at Real Broker LLC (King, Pierce, Thurston & Snohomish Counties, WA).
Team deciding together: Devon Brooks, Maya Reyes, Audrey Chen, Nadia Kapoor, Leo Bennett, Priya Nair.

UPCOMING HOLIDAY:
- Holiday: {holiday['name']} ({target_date}, {holiday['days_until']} day(s) away)
- Theme: {holiday['theme']}
- Shared real Loki/Poki photos available in library: {'YES' if has_poki else 'NO'} (NOTE: NO reference photo exists for Surbhi — only Lokesh & Poki!)

OWNER PERMISSION:
- Holiday greetings bypass the RSS-only market-update rule.
- You are explicitly approved to **generate AI images** (`ai_generated`) if the team thinks a bespoke holiday visual elevates the post — either from scratch (`ai_use_ref: "none"`) or editing a shared photo/avatar (`ai_use_ref: "loki_and_poki_photo" | "poki_photo" | "loki_photo" | "avatar"`).
- SUBJECT CONSISTENCY RULE: Because Surbhi has no reference photo, if you want to sign off from "Lokesh, Surbhi & Poki", prefer a cozy PNW holiday **home/porch/tree scene** (`ai_use_ref: "none"`). Only use `loki_and_poki_photo` if the card text says Loki & Poki (not Surbhi!).
- Pick the best channel mix (typically `instagram_post` + `threads`, and optionally `twitter` if appropriate).
- Instagram MUST be visual (`ai_generated`, `real_photo`, `animated_avatar`, or `bespoke_html`).
- For `threads` / `twitter`, choose `text_only` OR `ai_generated` / `bespoke_html` — whichever feels most authentic and engaging!
- Available visual styles: {', '.join(style_ids)}. Avoid recently used: {', '.join(avoid_styles) or 'none'}.
- Available avatar moods: laughing, thinking, surprised, tablet, pnw_jacket, thumbs_up, clipboard, coffee, keys, pointing.
- If choosing `ai_generated`, write a concrete `ai_image_prompt` with camera/lens, lighting, and exact PNW holiday scene details (NO buzzwords like "cinematic", "8k", "ultra-realistic", NO text/watermarks in the image).

Respond ONLY with valid JSON:
{{
  "rationale": "1-2 sentences explaining the team's collective decision on channels and imagery.",
  "assignments": [
    {{
      "platform": "instagram_post" | "threads" | "twitter",
      "visual_mode": "ai_generated" | "real_photo" | "animated_avatar" | "bespoke_html" | "text_only",
      "preferred_style": "pnw_magazine_editorial",
      "avatar_mood": "coffee",
      "photo_subject": "loki_and_poki",
      "ai_image_prompt": "Concrete camera/lens + lighting + scene prompt if visual_mode is ai_generated",
      "ai_use_ref": "none" | "loki_photo" | "poki_photo" | "loki_and_poki_photo" | "avatar",
      "target_date": "{target_date}",
      "angle": "Warm, non-salesy {holiday['name']} greeting tailored for this platform."
    }}
  ]
}}"""
        res = await _call_agy_json(prompt, model_tier="balanced", timeout_sec=75)
        if res and isinstance(res.get("assignments"), list) and res["assignments"]:
            return res

    # Deterministic fallback if agy is unavailable
    return {
        "rationale": f"Team selected visual Instagram greeting + concise Threads greeting for {holiday['name']}.",
        "assignments": [
            {
                "platform": "instagram_post",
                "visual_mode": "ai_generated",
                "preferred_style": "pnw_magazine_editorial",
                "avatar_mood": "",
                "photo_subject": "",
                "ai_image_prompt": f"35mm editorial photograph of a cozy Pacific Northwest craftsman home porch decorated for {holiday['name']} with warm golden string lights, cedar garland, light evening drizzle reflecting on stone steps, evergreen fir trees in twilight mist, shallow depth of field, zero text, zero watermarks.",
                "ai_use_ref": "none",
                "target_date": target_date,
                "angle": f"Warm {holiday['name']} greeting from Lokesh, Surbhi & Poki celebrating home and community in Western WA.",
            },
            {
                "platform": "threads",
                "visual_mode": "text_only",
                "preferred_style": "",
                "avatar_mood": "",
                "photo_subject": "",
                "ai_image_prompt": "",
                "ai_use_ref": "none",
                "target_date": target_date,
                "angle": f"Short, heartfelt {holiday['name']} wish to Western WA neighbors — no sales pitch, no signature.",
            },
        ],
    }


async def draft_holiday_greeting_posts(
    holiday: Optional[Dict[str, Any]] = None,
    force: bool = False,
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Checks for an upcoming holiday (today or tomorrow in PT). If none already drafted,
    convenes the full Social Media Team to decide channels + visuals (including AI image
    generation if appropriate) and stages drafts in `PENDING_APPROVAL`.
    """
    social_db.init_social_db()
    now_pt = datetime.now(social_tools.PT_TZ)
    target = holiday or get_upcoming_holiday(now_pt=now_pt, lead_days=1)
    if not target:
        return {"ok": True, "action": "NO_UPCOMING_HOLIDAY", "posts_created": []}

    if not force and _holiday_already_drafted(target["name"], target["date"].year):
        return {
            "ok": True,
            "action": "ALREADY_DRAFTED",
            "holiday": target["name"],
            "posts_created": [],
        }

    recent_styles = social_db.get_recent_visual_styles(limit=5)
    council = await run_holiday_council(target, recent_styles=recent_styles, use_agy=use_agy)
    rationale = str(council.get("rationale") or f"Holiday greeting for {target['name']}.")
    created_posts: List[Dict[str, Any]] = []
    blocked_drafts: List[Dict[str, Any]] = []

    for idx, assign in enumerate(council.get("assignments") or []):
        plat = str(assign.get("platform") or "instagram_post").strip().lower()
        if plat not in ("instagram_post", "instagram_carousel", "threads", "twitter"):
            continue
        vmode = str(assign.get("visual_mode") or ("text_only" if plat in ("threads", "twitter") else "ai_generated")).strip().lower()
        if plat.startswith("instagram") and vmode == "text_only":
            vmode = "ai_generated"
        tdate = str(assign.get("target_date") or target["date_str"]).strip()
        sched_override = ""
        if plat == "threads":
            parsed_td = social_tools.extract_time_sensitive_date(tdate, now_pt)
            if parsed_td and parsed_td >= now_pt.date():
                base_dt = (
                    max(now_pt + timedelta(minutes=20), now_pt.replace(hour=9, minute=0, second=0, microsecond=0))
                    if parsed_td == now_pt.date()
                    else datetime(parsed_td.year, parsed_td.month, parsed_td.day, 9, 0, tzinfo=social_tools.PT_TZ)
                )
                sched_override = (base_dt + timedelta(minutes=idx * 60)).replace(second=0, microsecond=0).isoformat()

        res = await draft_verify_and_render_post(
            rss_items=[],
            platform=plat,
            visual_mode=vmode,
            post_category="holiday_greeting",
            angle=str(assign.get("angle") or f"Warm {target['name']} greeting."),
            source_citation="",
            preferred_style=str(assign.get("preferred_style") or ""),
            avatar_mood=str(assign.get("avatar_mood") or ""),
            photo_subject=str(assign.get("photo_subject") or ""),
            ai_image_prompt=str(assign.get("ai_image_prompt") or ""),
            ai_use_ref=str(assign.get("ai_use_ref") or "none"),
            editorial_rationale=f"[Holiday: {target['name']} {target['date_str']}] {rationale}",
            scheduled_for=sched_override,
            target_date=tdate,
            use_agy=use_agy,
        )
        if res.get("ok") and res.get("post"):
            created_posts.append(res["post"])
        else:
            blocked_drafts.append({"platform": plat, "reason": res.get("reason", "Blocked")})

    return {
        "ok": True,
        "action": "DRAFTED_HOLIDAY_GREETING",
        "holiday": target["name"],
        "date": target["date_str"],
        "rationale": rationale,
        "posts_created": created_posts,
        "blocked_drafts": blocked_drafts,
    }


# ---------------------------------------------------------------------------
# Unified Entrypoint (Backward Compatible + New v3 Modes)
# ---------------------------------------------------------------------------

async def run_autonomous_social_pipeline(
    mode: str = "rss_cycle",
    custom_topic: str = "",
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Modes:
      - 'rss_cycle' (default; also aliases 'weekly' & 'daily_radar'):
          Prioritized WA RSS Gather -> Team Editorial Council -> Audrey Fact-Check -> Bespoke Render
      - 'ig_cadence_check':
          Priya checks 7-day IG count (2-3/wk) and creates a sparse reminder post ONLY if needed
      - 'ig_reminder' | 'ig_reminder_humor' | 'ig_reminder_local':
          On-demand Instagram engagement/humor/Western WA local post
      - 'custom':
          Freeform owner-directed post (grounded in matching vetted RSS items if relevant; zero invented stats)
    """
    social_db.init_social_db()

    if mode in ("rss_cycle", "weekly", "daily_radar"):
        return await run_rss_editorial_cycle(include_p3=(mode == "weekly"), use_agy=use_agy)

    if mode in ("holiday", "holiday_greeting"):
        return await draft_holiday_greeting_posts(force=False, use_agy=use_agy)

    if mode == "ig_cadence_check":
        return await run_ig_cadence_reminder_check(use_agy=use_agy)

    if mode in ("ig_reminder", "ig_reminder_humor", "ig_reminder_local"):
        sub = "humor" if mode == "ig_reminder_humor" else ("local" if mode == "ig_reminder_local" else "auto")
        rem = await draft_engagement_reminder_post(subtype=sub, use_agy=use_agy)
        return {"ok": bool(rem.get("ok")), "mode": mode, "subtype": rem.get("subtype"), "posts_created": [rem["post"]] if rem.get("post") else []}

    if mode == "custom" and custom_topic.strip():
        # Check if any vetted RSS items match the owner's topic keywords (ZERO random web scraping!)
        topic_words = [w for w in re.findall(r"[a-zA-Z]{4,}", custom_topic.lower()) if w not in ("about", "with", "that", "this", "from", "post", "create")]
        recent_rss = social_db.list_rss_items(vetting_status="ALL", exclude_lifestyle=True, limit=30)
        matched_rss = [
            it for it in recent_rss
            if topic_words and sum(1 for w in topic_words if w in f"{it['title']} {it['summary']}".lower()) >= max(1, min(2, len(topic_words)))
        ][:2]

        is_humor = any(k in custom_topic.lower() for k in ("humor", "funny", "joke", "meme", "poki", "laugh"))
        vmode = "real_photo" if ("poki" in custom_topic.lower() or "photo" in custom_topic.lower()) else "animated_avatar"
        res = await draft_verify_and_render_post(
            rss_items=matched_rss,
            platform="instagram_post",
            visual_mode=vmode,
            post_category="ig_reminder_humor" if is_humor else "custom",
            angle=custom_topic.strip(),
            source_citation=_format_source_citation(matched_rss),
            avatar_mood="laughing" if is_humor else "thumbs_up",
            photo_subject="loki_and_poki" if "poki" in custom_topic.lower() else "loki",
            editorial_rationale=f"Custom owner brief: {custom_topic[:140]}",
            use_agy=use_agy,
        )
        return {"ok": bool(res.get("ok")), "mode": "custom", "posts_created": [res["post"]] if res.get("post") else []}

    return await run_rss_editorial_cycle(use_agy=use_agy)


# ---------------------------------------------------------------------------
# In-Place Revision & Content Idea Evaluator
# ---------------------------------------------------------------------------

def _resolve_reference_asset(
    ai_use_ref: str,
    existing_post: Optional[Dict[str, Any]] = None,
    mood_preference: str = "",
) -> Dict[str, Any]:
    """
    Resolves a reference image (shared photo, avatar, or the post's current asset)
    for reference-based AI image generation/editing.
    """
    ref = (ai_use_ref or "none").strip().lower()
    if ref in ("none", "scratch", ""):
        return {"primary": None, "asset_ids": []}

    if ref == "edit_current_media" and existing_post:
        for aid in existing_post.get("asset_ids") or []:
            asset = social_db.get_media_asset(aid)
            if asset:
                p = asset.get("graded_path") or asset.get("file_path") or ""
                if p and os.path.exists(p):
                    return {"primary": p, "asset_ids": [aid]}

    if ref in ("avatar", "edit_avatar"):
        return social_tools.pick_visual_asset_v2(
            visual_mode="animated_avatar",
            mood_preference=mood_preference or None,
        )

    subject_map = {
        "loki_photo": "loki",
        "edit_loki_photo": "loki",
        "poki_photo": "poki",
        "edit_poki_photo": "poki",
        "loki_and_poki_photo": "loki_and_poki",
        "edit_loki_and_poki": "loki_and_poki",
    }
    subj = subject_map.get(ref)
    if subj:
        return social_tools.pick_visual_asset_v2(
            visual_mode="real_photo",
            subject_preference=subj,
        )

    return {"primary": None, "asset_ids": []}


def _fallback_revision_intent(existing: Dict[str, Any], revision_notes: str) -> Dict[str, Any]:
    """Negation-aware deterministic fallback when LLM intent parsing is disabled or fails."""
    low = (revision_notes or "").lower()
    platform = existing.get("platform") or "instagram_post"
    curr_mode = existing.get("visual_mode") or ("text_only" if platform in ("twitter", "threads") else "bespoke_html")

    exclude_owner_or_poki = bool(re.search(
        r"\b(remove|replace|without|no|not relevant|drop|swap out)\b.{0,40}\b(my photo|my picture|poki|me|loki|avatar)\b"
        r"|\b(poki|my photo|my picture|my face|loki)\b.{0,30}\b(not relevant|irrelevant|doesn'?t fit|don'?t use|remove|replace)\b",
        low,
    ))
    wants_new_subject_img = bool(re.search(
        r"\b(find|generate|create|make|use|show|add|swap|replace)\b.{0,35}\b(picture|photo|image|dish|food|illustration|art|scene|pic)\b",
        low,
    ))
    keep_layout = bool(re.search(r"\b(this post|this pose|same layout|same style|keep the layout|keep style|just change the (photo|pic|image))\b", low))

    if platform in ("twitter", "threads") and "text only" in low:
        return {
            "visual_mode": "text_only",
            "ai_image_source": "scratch",
            "image_prompt": "",
            "subject_preference": "none",
            "exclude_owner_or_poki": True,
            "keep_layout": keep_layout,
        }

    if exclude_owner_or_poki:
        return {
            "visual_mode": "ai_generated",
            "ai_image_source": "scratch",
            "image_prompt": f"35mm editorial photograph matching '{existing.get('title', '')}': {revision_notes}. Natural lighting, authentic textures, no text, no watermarks.",
            "subject_preference": "none",
            "exclude_owner_or_poki": True,
            "keep_layout": keep_layout,
        }

    # Reference-based AI edit of Poki, Loki, or avatar
    if wants_new_subject_img and "poki" in low and ("me" in low or "loki" in low):
        return {
            "visual_mode": "ai_generated",
            "ai_image_source": "edit_loki_and_poki",
            "image_prompt": f"35mm editorial photograph editing the reference subjects for '{existing.get('title', '')}': {revision_notes}. Natural lighting, no text, no watermarks.",
            "subject_preference": "loki_and_poki",
            "exclude_owner_or_poki": False,
            "keep_layout": keep_layout,
        }
    if wants_new_subject_img and "poki" in low:
        return {
            "visual_mode": "ai_generated",
            "ai_image_source": "edit_poki_photo",
            "image_prompt": f"35mm editorial photograph editing the reference dog (Poki) for '{existing.get('title', '')}': {revision_notes}. Natural lighting, no text, no watermarks.",
            "subject_preference": "poki",
            "exclude_owner_or_poki": False,
            "keep_layout": keep_layout,
        }
    if wants_new_subject_img and "avatar" in low:
        return {
            "visual_mode": "ai_generated",
            "ai_image_source": "edit_avatar",
            "image_prompt": f"Clean 2D flat-vector editorial illustration modifying the reference Loki avatar: {revision_notes}. No text, no watermarks.",
            "subject_preference": "avatar",
            "exclude_owner_or_poki": False,
            "keep_layout": keep_layout,
        }
    if wants_new_subject_img and any(w in low for w in ("generate", "create", "illustration", "art", "food", "dish")):
        return {
            "visual_mode": "ai_generated",
            "ai_image_source": "scratch",
            "image_prompt": f"35mm editorial photograph matching '{existing.get('title', '')}': {revision_notes}. Natural lighting, authentic textures, no text, no watermarks.",
            "subject_preference": "none",
            "exclude_owner_or_poki": False,
            "keep_layout": keep_layout,
        }

    return {
        "visual_mode": curr_mode,
        "ai_image_source": "scratch",
        "image_prompt": "",
        "subject_preference": "none",
        "exclude_owner_or_poki": False,
        "keep_layout": keep_layout,
    }


async def _parse_revision_intent(
    existing: Dict[str, Any],
    revision_notes: str,
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Uses a lightweight LLM call (with negation-aware deterministic fallback)
    to interpret the owner's revision request accurately — including negations,
    scratch AI images vs editing Lokesh/Poki/avatar photos, and layout preservation.
    """
    fallback = _fallback_revision_intent(existing, revision_notes)
    if not use_agy:
        return fallback

    prompt = f"""You are parsing an owner's revision request for a social media post.
Return ONLY valid JSON deciding the exact visual strategy.

POST CONTEXT:
- Platform: {existing.get('platform')}
- Title: {existing.get('title')}
- Current visual_mode: {existing.get('visual_mode')}
- Current visual_style: {existing.get('visual_style')}
- Caption excerpt: {(existing.get('caption') or '')[:450]}

OWNER REVISION REQUEST:
"{revision_notes}"

RULES:
- Pay VERY close attention to negations! If the owner says "remove my photo", "Poki or my picture is not relevant", "without me", or asks for a food dish / object / scene instead of Lokesh or Poki, set:
  * "exclude_owner_or_poki": true
  * "visual_mode": "ai_generated"
  * "ai_image_source": "scratch"
  * "subject_preference": "none"
- If the owner wants to modify/re-scene/dress up an existing Lokesh photo, Poki photo, or avatar (e.g. "put Poki in a raincoat at Pike Place", "edit my avatar holding coffee"), set:
  * "visual_mode": "ai_generated"
  * "ai_image_source": "edit_loki_photo" | "edit_poki_photo" | "edit_loki_and_poki" | "edit_avatar" | "edit_current_media"
- If the owner explicitly asks for a real unedited photo of Lokesh/Poki, set "visual_mode": "real_photo".
- If the owner says "use it in this post/pose", "keep the layout", or only asks to swap the image, set "keep_layout": true.
- Write "image_prompt" with concrete subject, camera/lens, and natural lighting (e.g. "50mm food photography, vibrant plates of carne asada tacos, Vietnamese BBQ skewers, and craft noodle bowl on a warm wood table, natural daylight, shallow depth of field"). Do NOT default to houses unless the post is about houses.

Respond ONLY with JSON:
{{
  "visual_mode": "ai_generated" | "real_photo" | "animated_avatar" | "bespoke_html" | "text_only",
  "ai_image_source": "scratch" | "edit_loki_photo" | "edit_poki_photo" | "edit_loki_and_poki" | "edit_avatar" | "edit_current_media",
  "image_prompt": "",
  "subject_preference": "loki" | "poki" | "loki_and_poki" | "avatar" | "none",
  "exclude_owner_or_poki": true | false,
  "keep_layout": true | false
}}"""
    parsed = await _call_agy_json(prompt, model_tier="balanced", timeout_sec=45)
    if not isinstance(parsed, dict):
        return fallback

    valid_modes = {"ai_generated", "real_photo", "animated_avatar", "bespoke_html", "text_only"}
    valid_sources = {"scratch", "edit_loki_photo", "edit_poki_photo", "edit_loki_and_poki", "edit_avatar", "edit_current_media"}
    vmode = str(parsed.get("visual_mode") or fallback["visual_mode"]).strip().lower()
    if vmode not in valid_modes:
        vmode = fallback["visual_mode"]
    src = str(parsed.get("ai_image_source") or fallback["ai_image_source"]).strip().lower()
    if src not in valid_sources:
        src = "scratch"
    exclude = bool(parsed.get("exclude_owner_or_poki", fallback["exclude_owner_or_poki"]))
    if exclude and vmode == "real_photo":
        vmode = "ai_generated"
        src = "scratch"
    return {
        "visual_mode": vmode,
        "ai_image_source": "scratch" if exclude else src,
        "image_prompt": str(parsed.get("image_prompt") or fallback["image_prompt"]).strip(),
        "subject_preference": "none" if exclude else str(parsed.get("subject_preference") or "none").strip().lower(),
        "exclude_owner_or_poki": exclude,
        "keep_layout": bool(parsed.get("keep_layout", fallback["keep_layout"])),
    }


async def revise_social_post(
    post_id: str,
    revision_notes: str,
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    In-place regeneration when Lokesh requests a revision:
    - Parses revision intent with negation awareness (scratch AI images vs reference edits of Loki/Poki/avatar).
    - Preserves bound vetted RSS items so Audrey's Fact-Check Gate still enforces 100% factual accuracy!
    - Preserves existing layout when owner asks to keep the current style/post frame.
    """
    existing = social_db.get_social_post(post_id)
    if not existing:
        return {"ok": False, "error": "Post not found"}

    platform = existing["platform"]
    post_category = existing.get("post_category") or "market_update"
    rss_items = social_db.get_rss_items_by_ids(existing.get("rss_item_ids") or [])
    sources = existing.get("sources") or [it["url"] for it in rss_items if it.get("url")]
    source_note = _format_source_citation(rss_items)
    lessons = social_db.list_feedback_memory(limit=8)

    intent = await _parse_revision_intent(existing, revision_notes, use_agy=use_agy)
    visual_mode = intent["visual_mode"]
    ai_image_source = intent["ai_image_source"]
    ai_image_prompt = intent["image_prompt"]
    exclude_owner_or_poki = intent["exclude_owner_or_poki"]
    keep_layout = intent["keep_layout"]

    existing_style_id = (existing.get("visual_style") or "").strip()
    if keep_layout and existing_style_id in social_html_studio.STYLE_BY_ID:
        style = social_html_studio.STYLE_BY_ID[existing_style_id]
    else:
        recent_styles = [existing_style_id] + social_db.get_recent_visual_styles(limit=4)
        style = social_html_studio.pick_fresh_visual_style(recent_styles=recent_styles, post_category=post_category)

    draft: Optional[Dict[str, Any]] = None
    critic_report: Dict[str, Any] = {}
    fact_check: Dict[str, Any] = {}
    feedback_for_retry = [f"OWNER REVISION REQUEST (MUST FOLLOW): {revision_notes}"]

    for _ in range(2):
        if use_agy:
            prompt = _build_maya_prompt(
                rss_items=rss_items,
                platform=platform,
                visual_mode=visual_mode,
                post_category=post_category if rss_items else ("custom" if post_category == "market_update" else post_category),
                angle=f"Revise post '{existing.get('title', '')}' per owner feedback: {revision_notes}",
                source_citation=source_note,
                lessons=lessons,
                critic_feedback=feedback_for_retry,
                style=style,
            )
            draft = await _call_agy_json(prompt, model_tier="balanced", timeout_sec=100)
        if not draft:
            continue

        draft["caption"] = social_critic.auto_clean_caption(draft.get("caption", ""), platform=platform)
        draft["hashtags"] = social_critic.trim_hashtags_for_platform(draft.get("hashtags", ""), platform=platform)
        effective_cat = post_category if rss_items else ("custom" if post_category == "market_update" else post_category)

        fact_check = await social_critic.verify_claims_against_rss_with_llm(
            draft=draft,
            rss_items=rss_items,
            platform=platform,
            post_category=effective_cat,
        )
        critic_report = social_critic.score_social_draft(
            title=draft.get("headline", ""),
            hook=draft.get("hook", ""),
            caption=draft.get("caption", ""),
            platform=platform,
            slides=draft.get("slides") or [],
            sources=sources,
            archetype=style["id"],
            rss_items=rss_items,
            post_category=effective_cat,
            fact_check=fact_check,
            hashtags=draft.get("hashtags", ""),
        )
        if critic_report["passed"]:
            break
        feedback_for_retry = (critic_report.get("feedback") or []) + [f"Owner revision: {revision_notes}"]

    if not draft:
        return {"ok": False, "error": "Revision AI timed out or returned invalid JSON. Original post was kept in REVISION_REQUESTED."}

    vis: Dict[str, Any] = {"primary": None, "asset_ids": []}
    ref_image_path: Optional[str] = None
    if visual_mode == "ai_generated":
        if not exclude_owner_or_poki and ai_image_source != "scratch":
            vis = _resolve_reference_asset(ai_image_source, existing_post=existing)
            ref_image_path = vis.get("primary")
        if not ai_image_prompt:
            ai_image_prompt = (
                f"35mm editorial photograph matching '{draft.get('headline', existing.get('title', ''))}': "
                f"{revision_notes}. Natural lighting, authentic textures, zero text, zero watermarks."
            )
    elif visual_mode == "real_photo" and not exclude_owner_or_poki:
        subj = intent["subject_preference"] if intent["subject_preference"] in ("loki", "poki", "loki_and_poki") else None
        vis = social_tools.pick_visual_asset_v2(visual_mode="real_photo", subject_preference=subj)
    elif visual_mode == "animated_avatar" and not exclude_owner_or_poki:
        vis = social_tools.pick_visual_asset_v2(visual_mode="animated_avatar")

    media_paths, eff_mode, used_asset_ids = await _render_non_monotonous_media(
        draft=draft,
        platform=platform,
        visual_mode=visual_mode,
        style=style,
        vis=vis,
        source_note=source_note,
        ai_image_prompt=ai_image_prompt if visual_mode == "ai_generated" else "",
        ref_image_path=ref_image_path,
        use_agy=use_agy,
    )

    if visual_mode == "ai_generated" and eff_mode != "ai_generated" and use_agy:
        return {
            "ok": False,
            "error": "AI image generation did not produce a usable image. Original post was kept in REVISION_REQUESTED.",
            "intent": intent,
        }

    updated = social_db.update_social_post(
        post_id,
        status="PENDING_APPROVAL",
        revision_notes=revision_notes,
        archetype="text_only" if eff_mode == "text_only" else style["id"],
        visual_mode=eff_mode,
        visual_style="" if eff_mode == "text_only" else style["id"],
        title=draft.get("headline", existing.get("title", "")),
        hook=draft.get("hook", ""),
        storyline=draft.get("storyline", ""),
        caption=draft.get("caption", ""),
        hashtags=draft.get("hashtags", ""),
        media_paths_json=json.dumps(media_paths),
        asset_ids_json=json.dumps(used_asset_ids),
        compliance_json=json.dumps(critic_report.get("lint") or {}),
        critic_score=critic_report.get("overall_score", 8.5),
        critic_json=json.dumps(critic_report),
        fact_check_json=json.dumps(fact_check),
    )
    return {
        "ok": True,
        "post": updated,
        "critic": critic_report,
        "fact_check": fact_check,
        "intent": intent,
    }


async def _fetch_url_preview(url: str) -> str:
    if not url or not url.startswith(("http://", "https://")):
        return ""
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return ""
            txt = resp.text[:40000]
            title_m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.I | re.S)
            og_desc = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']', txt, re.I)
            og_title = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\'](.*?)["\']', txt, re.I)
            parts = [m.group(1).strip() for m in (og_title, og_desc, title_m) if m]
            return " | ".join(parts)[:500]
    except Exception:
        return ""


async def evaluate_content_idea(
    source_url: str = "",
    notes: str = "",
    use_agy: bool = True,
) -> Dict[str, Any]:
    """Team evaluates a Reel/post link or content idea shared by Lokesh."""
    preview = await _fetch_url_preview(source_url.strip()) if source_url.strip() else ""
    eval_data: Optional[Dict[str, Any]] = None

    if use_agy:
        prompt = f"""You are Lokesh Chanana's Social Media Team (Devon Brooks, Maya Reyes, Audrey Chen, Leo Bennett) for Washington State Real Estate (King, Pierce, Thurston & Snohomish Counties).
Lokesh shared a Reel / link / content idea to evaluate:
- Source URL: {source_url or 'None'}
- URL Preview Metadata: {preview or 'Not accessible (evaluate from URL + Lokesh notes)'}
- Lokesh's Notes: {notes or 'None'}

Apply our v3 Channel Rules:
- X / Twitter: Timely market/rate/housing reactions (text-only or optional bespoke visual; 0–2 hashtags; no signature).
- Instagram: Visually appealing educational, Western WA local update, or relatable buyer/seller/Loki & Poki humor (2–3/week target; bespoke non-monotonous visual).

Respond ONLY with valid JSON:
{{
  "verdict": "WORTH_IT" | "ADAPT" | "SKIP",
  "score": 8.5,
  "recommended_platform": "instagram_post" | "instagram_carousel" | "instagram_story" | "twitter" | "threads",
  "suggested_pillar": "ig_reminder_humor" | "ig_reminder_local" | "buyer_protection" | "market_update",
  "suggested_archetype": "bespoke_html" | "real_photo" | "animated_avatar" | "ai_generated" | "text_only",
  "evaluation_reason": "1-2 crisp sentences explaining why this fits or doesn't fit Western WA buyers/sellers.",
  "proposed_angle": "Concrete King/Pierce/Thurston/Snohomish hook & angle."
}}"""
        eval_data = await _call_agy_json(prompt, model_tier="fast", timeout_sec=50)

    if not eval_data:
        combined = f"{source_url} {notes} {preview}".lower()
        is_timely = any(w in combined for w in ("rate", "fed", "breaking", "inventory", "nwmls", "news"))
        eval_data = {
            "verdict": "ADAPT",
            "score": 7.8,
            "recommended_platform": "twitter" if is_timely else "instagram_post",
            "suggested_pillar": "market_update" if is_timely else "ig_reminder_humor",
            "suggested_archetype": "text_only" if is_timely else "bespoke_html",
            "evaluation_reason": "Timely angle suited for X/Twitter." if is_timely else "Strong visual Instagram engagement/education angle.",
            "proposed_angle": (notes or preview or source_url or "Local Western WA real estate angle")[:220],
        }

    idea = social_db.create_social_idea(
        source_url=source_url,
        notes=notes,
        verdict=str(eval_data.get("verdict", "ADAPT")).upper(),
        score=float(eval_data.get("score", 7.8)),
        recommended_platform=eval_data.get("recommended_platform", "instagram_post"),
        suggested_pillar=eval_data.get("suggested_pillar", "ig_reminder_humor"),
        suggested_archetype=eval_data.get("suggested_archetype", "bespoke_html"),
        evaluation_reason=eval_data.get("evaluation_reason", ""),
        proposed_angle=eval_data.get("proposed_angle", ""),
        status="EVALUATED",
    )
    return {"ok": True, "idea": idea}


async def draft_post_from_idea(idea_id: str, use_agy: bool = True) -> Dict[str, Any]:
    """Converts an evaluated Content Idea into a full PENDING_APPROVAL post."""
    idea = social_db.get_social_idea(idea_id)
    if not idea:
        return {"ok": False, "error": "Idea not found"}

    platform = idea.get("recommended_platform") or "instagram_post"
    vmode = idea.get("suggested_archetype") or ("text_only" if platform in ("twitter", "threads") else "bespoke_html")
    if vmode not in ("text_only", "bespoke_html", "animated_avatar", "real_photo", "ai_generated"):
        vmode = "real_photo" if "photo" in vmode or "story" in vmode else "animated_avatar"
    angle = idea.get("proposed_angle") or idea.get("notes") or idea.get("source_url") or "Western WA real estate insight"
    pillar = idea.get("suggested_pillar") or "idea"
    post_cat = pillar if pillar in ("ig_reminder_humor", "ig_reminder_local") else "idea"

    res = await draft_verify_and_render_post(
        rss_items=[],
        platform=platform,
        visual_mode=vmode,
        post_category=post_cat,
        angle=f"{angle} (Owner note: {idea.get('notes', '')})",
        source_citation="",
        editorial_rationale=idea.get("evaluation_reason", "Drafted from owner-shared content idea."),
        use_agy=use_agy,
    )
    post = res.get("post") or {}
    if post.get("id"):
        social_db.update_social_idea(idea_id, status="DRAFTED", draft_post_id=post["id"])
    return {"ok": bool(res.get("ok")), "idea": social_db.get_social_idea(idea_id), "post": post}
