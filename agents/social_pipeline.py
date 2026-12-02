"""
Social Media Team v2 — End-to-End 6-Stage Autonomous Pipeline
=============================================================
Orchestrates:
  1. Devon Brooks   -> Live 7-source research (`social_research.py`)
  2. Maya Reyes     -> Doctrine-aligned Strategy & Drafting via Antigravity (`agy`)
                       using `social_feedback_memory` (past approvals/rejections)
  3. Audrey Chen    -> Adversarial Anti-Slop Critic Loop (`social_critic.py`,
                       min_score=8.0, up to 2 auto-revisions before human review)
  4. Nadia Kapoor   -> Picks best Loki/Poki real photo or APPROVED 2D Vector Avatar
  5. Leo Bennett    -> Renders crisp Retina PNGs via Headless Chromium (`social_html_studio.py`)
  6. Priya Nair     -> Queues as `PENDING_APPROVAL` with Critic Score + cited sources
"""

import asyncio
import httpx
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

import social_critic
import social_db
import social_html_studio
import social_research
import social_tools

logger = logging.getLogger("social_pipeline")
AGY_PATH = os.environ.get("AGY_PATH", "/usr/local/bin/agy")


async def _call_agy_json(prompt: str, timeout_sec: int = 90) -> Optional[Dict[str, Any]]:
    """Invoke native Antigravity CLI (`agy`) and extract structured JSON payload."""
    if not os.path.exists(AGY_PATH):
        return None
    cmd = [AGY_PATH, "-p", prompt, "--output-format", "json", "--dangerously-skip-permissions"]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout_sec)
        raw = stdout.decode("utf-8", errors="ignore").strip()
        if not raw:
            return None
        outer = json.loads(raw)
        resp_text = outer.get("response") or raw
        # Extract JSON block from response
        m = re.search(r"```json\s*(\{[\s\S]*?\})\s*```", resp_text)
        blob = m.group(1) if m else resp_text[resp_text.find("{") : resp_text.rfind("}") + 1]
        return json.loads(blob)
    except Exception as e:
        logger.warning(f"agy JSON synthesis skipped/fallback: {e}")
        return None


def _build_maya_prompt(
    brief: Dict[str, Any],
    archetype: str,
    platform: str,
    lessons: List[Dict[str, Any]],
    critic_feedback: Optional[List[str]] = None,
    custom_angle: str = "",
    ig_viral_patterns: Optional[Dict[str, Any]] = None,
) -> str:
    lessons_txt = "\n".join(f"- [{l['feedback_type']}] {l['lesson']}" for l in lessons[:6]) or "- None yet."
    fb_txt = (
        "\nCRITICAL REVISIONS REQUIRED BY AUDREY CHEN (CRITIC):\n" + "\n".join(f"- {f}" for f in critic_feedback)
        if critic_feedback else ""
    )
    facts_txt = "\n".join(f"- {dp}" for dp in (brief.get("data_points") or [])[:5])
    sources_txt = "\n".join(f"- {s}" for s in (brief.get("sources") or [])[:4])

    extra_rules = []
    if platform == "twitter":
        extra_rules.append("- PLATFORM THUMB RULE (X/TWITTER): Focus on CURRENT, REAL-TIME, TIME-BOUND info (rate ticks, King/Snohomish inventory & DOM shifts, breaking local housing news, weekend open-house pulse).")
        extra_rules.append("- Do NOT include your name or brokerage signature inside X/Twitter tweets (it posts from Lokesh's own account).")
        extra_rules.append("- X/TWITTER FORMAT & HASHTAGS: Keep the caption under 265 characters, sharp and conversational. Decide per post whether text-only is best (`\"twitter_include_image\": false`) or an image/chart adds real value (`\"twitter_include_image\": true`), and include 0–2 relevant hashtags only if they help discoverability.")
    elif platform.startswith("instagram") or platform == "market_infographic":
        extra_rules.append("- PLATFORM THUMB RULE (INSTAGRAM): Focus on EVERGREEN, NON-TIME-BOUND content that drives Saves & Sends — general homebuying/selling info, tips & tricks, good-to-know checklists, hard-earned learnings, local Puget Sound neighborhood knowledge, and relatable homeowner humor / Loki & Poki.")
        extra_rules.append("- EYE-CATCHY IG DESIGN: Slide 1 headline must stop the scroll (curiosity gap, specific number, or contrarian pain point). Slide 2 must immediately validate Slide 1. Keep 1 crisp point per slide (<=26 words) and end with a clear Save/Send CTA.")
        extra_rules.append("- Include 'Lokesh Chanana (Loki) | Real Broker LLC' cleanly at the end of the caption, plus 3–5 targeted Puget Sound SEO hashtags.")
    else:
        extra_rules.append("- Include 'Lokesh Chanana (Loki) | Real Broker LLC' cleanly at the end of the caption.")

    if platform == "gbp_post" or archetype == "gbp_post":
        extra_rules.append("- GBP COMPLIANCE: NEVER include any phone number in the caption or visual text (Google rejects GBP posts with phone numbers; direct readers to tap Learn More at lokeshchanana.com instead).")

    if ig_viral_patterns and (platform.startswith("instagram") or platform == "market_infographic"):
        p_lines = "\n".join(f"  * {p}" for p in (ig_viral_patterns.get("patterns") or [])[:5])
        t_lines = "\n".join(f"  * {t}" for t in (ig_viral_patterns.get("live_trends") or [])[:3])
        extra_rules.append(f"- PRE-DESIGN IG VIRAL RESEARCH:\n{p_lines}" + (f"\n  Live trends:\n{t_lines}" if t_lines else ""))

    extra_rules_txt = "\n".join(extra_rules)

    return f"""You are Maya Reyes, Creative Director & Brand Storyteller for Lokesh Chanana (Loki), REALTOR® at Real Broker LLC (Greater Seattle / Puget Sound, WA).
Follow the Independent Social Media Doctrine (NOT a stiff print flyer!):
- Warm, sharp, neighborly Greater Seattle voice. Zero corporate jargon.
- STRICT NO AI SLOP: NEVER use em dashes (—), "It's not X, it's Y", "No X, no Y, no Z", "delve", "game-changer", "landscape", "unlock", "let that sink in", "Agree?", or emoji-bullet spam.
- Optimize for Instagram DM Shares (Sends per Reach) and Saves.
- Use ONLY verified facts from the Research Brief below (NEVER invent placeholder numbers like 350+ or $685K).
{extra_rules_txt}

PAST OWNER FEEDBACK MEMORY (LEARN FROM THIS):
{lessons_txt}
{fb_txt}

TARGET PLATFORM: {platform}
VISUAL ARCHETYPE: {archetype}
CUSTOM USER DIRECTION: {custom_angle or 'None'}

LIVE RESEARCH BRIEF (DEVON BROOKS):
Region: {brief.get('region', 'Greater Seattle, WA')}
Title: {brief.get('title', '')}
Hook Signal: {brief.get('hook', '')}
Verified Data Points:
{facts_txt}
Sources:
{sources_txt}

Respond ONLY with a valid JSON object matching this exact schema:
{{
  "kicker": "2-4 WORD UPPERCASE TAG",
  "headline": "Sharp scroll-stopping hook <= 11 words",
  "subheadline": "1 punchy supporting line <= 16 words",
  "hook": "Opening line of the caption",
  "storyline": "1-2 sentence client-useful angle",
  "caption": "Full engaging caption",
  "hashtags": "#SeattleRealEstate #PugetSoundHomes #WashingtonRealEstate",
  "twitter_include_image": false,
  "cta_keyword": "GUIDE",
  "cta_line": "Save this for your next home search. Comment GUIDE or text (801) 860-1052.",
  "slides": [
    {{"title": "Crisp slide title", "stat": "Optional key stat", "body": "One clear client-useful point (<=26 words).", "takeaway": "Optional short local tip"}}
  ],
  "stats": [
    {{"value": "Real stat from brief", "label": "Short metric label", "delta": "TREND", "bar_pct": 78, "note": "1-line client takeaway"}}
  ],
  "bullets": ["Punchy point 1", "Punchy point 2", "Punchy point 3"],
  "poll_question": "Conversational local poll question?"
}}"""


def _deterministic_draft_from_brief(
    brief: Dict[str, Any],
    archetype: str,
    platform: str,
    custom_angle: str = "",
) -> Dict[str, Any]:
    """High-craft grounded fallback if `agy` is temporarily busy or rate-limited."""
    region = brief.get("region") or "Greater Seattle, WA"
    facts = brief.get("data_points") or []
    title = custom_angle.strip() if custom_angle.strip() else (brief.get("title") or f"What Buyers in {region} Need to Know")
    f0 = facts[0] if len(facts) > 0 else f"Local activity across {region} rewards buyers who check neighborhood-level comps instead of national averages."
    f1 = facts[1] if len(facts) > 1 else "Monthly payment comfort, inspection leverage, and closing credits matter more than guessing the exact bottom of rates."
    f2 = facts[2] if len(facts) > 2 else "Comparing two adjacent Puget Sound pockets often saves $400 to $700 per month for the same bedroom count."

    slides = [
        {"title": "What The Local Data Shows", "stat": region.split(",")[0], "body": f0[:145], "takeaway": "Always zoom in to zip-code comps, not national news."},
        {"title": "Where Buyers Lose Money", "body": f1[:145], "takeaway": "Ask about seller credits and rate buydowns before waiving protections."},
        {"title": "How To Play It Smart", "body": f2[:145], "takeaway": "Run the real monthly worksheet before touring this weekend."},
    ]
    stats = [
        {"value": "LOCAL", "label": region.split(",")[0].upper(), "delta": "LIVE BRIEF", "bar_pct": 84, "note": f0[:85]},
        {"value": "SMART", "label": "BUYER LEVERAGE", "delta": "ACTION", "bar_pct": 70, "note": f1[:85]},
        {"value": "MATH", "label": "NEIGHBORHOOD FIT", "delta": "SAVE", "bar_pct": 62, "note": f2[:85]},
    ]
    caption = social_critic.auto_clean_caption(
        f"{title}.\n\n{f0}\n\n{f1}\n\n"
        f"Save this post or send it to whoever you are house-hunting with in {region}. "
        "Want the neighborhood math for your exact price range? Comment GUIDE or text me at (801) 860-1052.\n\n"
        "Lokesh Chanana (Loki) | Real Broker LLC",
        platform=platform,
    )
    return {
        "kicker": "GREATER SEATTLE REALITY",
        "headline": title[:78],
        "subheadline": "Real Puget Sound takeaways without the national clickbait.",
        "hook": title,
        "storyline": f0[:180],
        "caption": caption,
        "hashtags": "#SeattleRealEstate #KingCountyHomes #PNWRealEstate #WashingtonHomeBuyers #RealBroker",
        "cta_keyword": "GUIDE",
        "cta_line": "Save this for your next home tour. Comment GUIDE or text (801) 860-1052.",
        "slides": slides,
        "stats": stats,
        "bullets": [f0[:120], f1[:120], f2[:120]],
        "poll_question": "Are you buying in 2026 or waiting on rates?",
    }


async def _render_post_media(
    draft: Dict[str, Any],
    brief: Dict[str, Any],
    platform: str,
    archetype: str,
    visual_mode: str,
    vis: Dict[str, Any],
    source_note: str,
) -> List[str]:
    """Leo Bennett: render via Headless Chromium HTML5/CSS3 Engine (or Pillow fallback)."""
    if archetype == "text_only" or visual_mode == "text_only":
        return []
    media_paths: List[str] = []
    try:
        if archetype == "viral_carousel":
            media_paths = await social_html_studio.render_viral_carousel_html(
                kicker=draft.get("kicker", "WA REAL ESTATE"),
                headline=draft.get("headline", brief.get("title", "")),
                subheadline=draft.get("subheadline", ""),
                slides=draft.get("slides") or [],
                visual_path=vis["primary"],
                visual_mode=visual_mode,
                cta_keyword=draft.get("cta_keyword", "GUIDE"),
                cta_line=draft.get("cta_line", ""),
                source_note=source_note,
            )
        elif archetype == "editorial_photo":
            p = await social_html_studio.render_editorial_photo_html(
                kicker=draft.get("kicker", "GREATER SEATTLE"),
                headline=draft.get("headline", ""),
                subtext=draft.get("subheadline") or draft.get("storyline", ""),
                photo_path=vis["primary"],
            )
            media_paths = [p]
        elif archetype == "data_infographic":
            p = await social_html_studio.render_data_infographic_html(
                region=brief.get("region", "King & Pierce County, WA"),
                headline=draft.get("headline", ""),
                stats=draft.get("stats") or [],
                avatar_path=vis["primary"] if visual_mode != "real_photo" else None,
                source_note=source_note,
                tall=(platform == "instagram_story"),
            )
            media_paths = [p]
        elif archetype == "native_notes":
            p = await social_html_studio.render_native_notes_html(
                headline=draft.get("headline", ""),
                bullets=draft.get("bullets") or [s.get("body", "") for s in (draft.get("slides") or [])][:4],
                closing_punch=draft.get("cta_line", ""),
                landscape=(platform in ("twitter", "facebook")),
            )
            media_paths = [p]
        elif archetype == "loki_poki_story":
            p = await social_html_studio.render_loki_poki_story_html(
                kicker=draft.get("kicker", "LOKI & POKI IN PNW"),
                headline=draft.get("headline", ""),
                note=draft.get("storyline") or draft.get("subheadline", ""),
                poll_question=draft.get("poll_question", "Would you move to this neighborhood?"),
                photo_path=vis["primary"],
            )
            media_paths = [p]
        elif archetype == "gbp_post" or platform == "gbp_post":
            p = await social_html_studio.render_gbp_post_html(
                region=brief.get("region", "Greater Seattle, WA"),
                headline=draft.get("headline", ""),
                highlights=draft.get("bullets") or [s.get("title", "") for s in (draft.get("slides") or [])][:3],
                visual_path=vis["primary"],
                visual_mode=visual_mode,
            )
            media_paths = [p]
    except Exception as e:
        logger.error(f"Chromium render failed for {archetype}, falling back to Pillow: {e}")
        import social_studio
        if platform == "gbp_post" or platform in ("facebook", "twitter"):
            media_paths = [social_studio.render_landscape_card(platform, draft.get("kicker", "WA"), draft.get("headline", ""), draft.get("bullets") or [], vis["primary"], visual_mode)]
        else:
            media_paths = social_studio.render_instagram_carousel(draft.get("kicker", "WA"), draft.get("headline", ""), draft.get("subheadline", ""), draft.get("slides") or [], vis["primary"], visual_mode)
    return media_paths


async def draft_critique_and_render_one(
    brief: Dict[str, Any],
    platform: str,
    archetype: str,
    visual_mode: str = "animated_avatar",
    subject_preference: Optional[str] = None,
    custom_angle: str = "",
    use_agy: bool = True,
) -> Dict[str, Any]:
    """Runs Maya -> Audrey Critic Loop (up to 2 auto-revisions) -> Nadia -> Leo Chromium Render."""
    lessons = social_db.list_feedback_memory(limit=8)
    sources = brief.get("sources") or []
    ig_viral_patterns: Optional[Dict[str, Any]] = None
    if platform.startswith("instagram") or platform == "market_infographic":
        ig_viral_patterns = await social_research.get_instagram_viral_patterns(brief.get("title", ""))

    draft: Optional[Dict[str, Any]] = None
    critic_report: Dict[str, Any] = {}
    feedback_for_retry: Optional[List[str]] = None

    for attempt in range(2):
        if use_agy:
            prompt = _build_maya_prompt(
                brief, archetype, platform, lessons, feedback_for_retry, custom_angle,
                ig_viral_patterns=ig_viral_patterns,
            )
            draft = await _call_agy_json(prompt, timeout_sec=75)
        if not draft:
            draft = _deterministic_draft_from_brief(brief, archetype, platform, custom_angle)

        draft["caption"] = social_critic.auto_clean_caption(draft.get("caption", ""), platform=platform)
        critic_report = social_critic.score_social_draft(
            title=draft.get("headline", ""),
            hook=draft.get("hook", ""),
            caption=draft.get("caption", ""),
            platform=platform,
            slides=draft.get("slides", []),
            sources=sources,
            archetype=archetype,
        )
        if critic_report["passed"] or not use_agy:
            break
        feedback_for_retry = critic_report.get("feedback") or ["Make the hook sharper and strictly Puget Sound specific."]

    # On X/Twitter, team decides whether to attach an image/chart or keep text-only
    effective_archetype = archetype
    effective_visual_mode = visual_mode
    if platform == "twitter":
        wants_img = bool(draft.get("twitter_include_image"))
        if wants_img and effective_visual_mode == "text_only":
            effective_archetype = "native_notes"
            effective_visual_mode = "real_photo"
        elif not wants_img and effective_archetype == "text_only":
            effective_visual_mode = "text_only"

    text_only = (effective_archetype == "text_only" or effective_visual_mode == "text_only")
    vis = {"primary": None, "asset_ids": []} if text_only else social_tools.pick_visual_asset_v2(
        visual_mode=effective_visual_mode, subject_preference=subject_preference
    )
    source_note = (sources[0].split("/")[2] if sources and "://" in sources[0] else "Live WA Research")

    media_paths = await _render_post_media(
        draft=draft,
        brief=brief,
        platform=platform,
        archetype=effective_archetype,
        visual_mode=effective_visual_mode,
        vis=vis,
        source_note=source_note,
    )

    final_hashtags = draft.get("hashtags", "")
    post = social_db.create_social_post(
        platform=platform,
        archetype=effective_archetype,
        title=draft.get("headline", brief.get("title", "WA Update")),
        caption=draft.get("caption", ""),
        pillar=brief.get("brief_type", "market_update"),
        visual_mode=effective_visual_mode,
        hook=draft.get("hook", ""),
        storyline=draft.get("storyline", ""),
        hashtags=final_hashtags,
        media_paths=media_paths,
        asset_ids=vis["asset_ids"],
        status="PENDING_APPROVAL",
        scheduled_for=social_tools._next_recommended_slot(platform),
        compliance=critic_report.get("lint") or {},
        critic_score=critic_report.get("overall_score", 8.0),
        critic_report=critic_report,
        sources=sources,
        created_by="social_pipeline_v2",
    )
    return {"ok": True, "post": post, "critic": critic_report}


async def run_autonomous_social_pipeline(
    mode: str = "weekly",
    custom_topic: str = "",
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    Modes:
      - 'weekly': Full 7-source research -> 3 diverse posts (Viral Carousel + Data Infographic + GBP Drop)
      - 'daily_radar': Lightweight daily scan -> drafts 1 rapid-response post ONLY if urgency >= 8.5
      - 'custom': Freeform non-rigid campaign around any spontaneous topic/neighborhood Lokesh enters
    """
    social_db.init_social_db()
    created_posts: List[Dict[str, Any]] = []

    if mode == "daily_radar":
        radar = await social_research.run_daily_breaking_radar()
        if radar.get("should_draft") and radar.get("brief"):
            res = await draft_critique_and_render_one(
                brief=radar["brief"],
                platform="twitter",
                archetype="text_only",
                visual_mode="text_only",
                use_agy=use_agy,
            )
            created_posts.append(res["post"])
        return {"ok": True, "mode": "daily_radar", "radar": radar, "posts_created": created_posts}

    if mode == "custom" and custom_topic.strip():
        import web_research
        sr = await web_research.web_search(f"{custom_topic} Seattle Washington real estate 2026", max_results=4)
        facts = social_research._extract_metrics_from_snippets(sr.get("results") or [])
        if sr.get("answer"):
            facts.insert(0, social_research._sanitize_untrusted(sr["answer"], 220))
        brief = social_db.save_research_brief(
            brief_type="hybrid",
            region="Greater Seattle, WA",
            title=custom_topic[:100],
            hook=custom_topic,
            data_points=facts or [f"Custom topic requested by Lokesh: {custom_topic}"],
            sources=[r["url"] for r in (sr.get("results") or []) if r.get("url")][:4],
            summary=custom_topic,
            urgency_score=9.0,
            source_channel="custom_owner_brief",
            framework="Value-Stack",
        )
        res = await draft_critique_and_render_one(
            brief=brief,
            platform="instagram_carousel",
            archetype="viral_carousel",
            visual_mode="animated_avatar",
            custom_angle=custom_topic,
            use_agy=use_agy,
        )
        return {"ok": True, "mode": "custom", "brief": brief, "posts_created": [res["post"]]}

    # Default: Weekly Anchor Batch (Deep 7-source research -> 3 high-craft diverse posts)
    research = await social_research.run_deep_weekly_research()
    briefs = research.get("briefs_created") or []
    if not briefs:
        return {"ok": False, "error": "Research returned no briefs."}

    # Plan 3 genuinely different posts:
    # 1. High-Save Viral Carousel (from Puget Sound Reddit pain point brief)
    b_carousel = briefs[1] if len(briefs) > 1 else briefs[0]
    p1 = await draft_critique_and_render_one(
        brief=b_carousel,
        platform="instagram_carousel",
        archetype="viral_carousel",
        visual_mode="animated_avatar",
        use_agy=use_agy,
    )
    created_posts.append(p1["post"])

    # 2. Live WA County Data-Story Infographic (from NWMLS/Redfin/Freddie Mac brief)
    p2 = await draft_critique_and_render_one(
        brief=briefs[0],
        platform="market_infographic",
        archetype="data_infographic",
        visual_mode="animated_avatar",
        use_agy=use_agy,
    )
    created_posts.append(p2["post"])

    # 3. Sharp Text-Only X / Twitter Local Take (GBP stays on-demand since weekly Open Houses cover GBP)
    b_x = briefs[2] if len(briefs) > 2 else briefs[0]
    p3 = await draft_critique_and_render_one(
        brief=b_x,
        platform="twitter",
        archetype="text_only",
        visual_mode="text_only",
        use_agy=use_agy,
    )
    created_posts.append(p3["post"])

    return {
        "ok": True,
        "mode": "weekly",
        "research": {
            "briefs_count": len(briefs),
            "reddit_signals": research.get("reddit_signals_found", 0),
            "open_houses": research.get("open_houses_found", 0),
            "quota_status": research.get("quota_status"),
        },
        "posts_created": created_posts,
    }


async def revise_social_post(
    post_id: str,
    revision_notes: str,
    use_agy: bool = True,
) -> Dict[str, Any]:
    """
    In-place regeneration when Lokesh requests a revision:
    Maya rewrites with revision_notes -> Audrey critiques -> Leo re-renders ->
    updates post in-place and returns it to PENDING_APPROVAL.
    """
    existing = social_db.get_social_post(post_id)
    if not existing:
        return {"ok": False, "error": "Post not found"}

    platform = existing["platform"]
    archetype = existing.get("archetype") or "viral_carousel"
    visual_mode = existing.get("visual_mode") or ("text_only" if platform == "twitter" else "animated_avatar")
    sources = existing.get("sources") or []
    lessons = social_db.list_feedback_memory(limit=8)

    ig_viral_patterns: Optional[Dict[str, Any]] = None
    if platform.startswith("instagram") or platform == "market_infographic":
        ig_viral_patterns = await social_research.get_instagram_viral_patterns(existing.get("title", ""))

    rev_brief = {
        "brief_type": existing.get("pillar", "market_update"),
        "region": "Greater Seattle, WA",
        "title": existing.get("title", ""),
        "hook": existing.get("hook", ""),
        "data_points": [
            f"PREVIOUS TITLE: {existing.get('title', '')}",
            f"PREVIOUS CAPTION: {existing.get('caption', '')[:450]}",
            f"OWNER REVISION REQUEST (MUST FOLLOW): {revision_notes}",
        ],
        "sources": sources,
    }
    custom_angle = f"REVISE THIS POST PER OWNER FEEDBACK: {revision_notes}"

    draft: Optional[Dict[str, Any]] = None
    critic_report: Dict[str, Any] = {}
    feedback_for_retry: Optional[List[str]] = [f"Owner revision request: {revision_notes}"]

    for _ in range(2):
        if use_agy:
            prompt = _build_maya_prompt(
                rev_brief, archetype, platform, lessons, feedback_for_retry, custom_angle,
                ig_viral_patterns=ig_viral_patterns,
            )
            draft = await _call_agy_json(prompt, timeout_sec=120)
        if not draft:
            continue

        draft["caption"] = social_critic.auto_clean_caption(draft.get("caption", ""), platform=platform)
        critic_report = social_critic.score_social_draft(
            title=draft.get("headline", ""),
            hook=draft.get("hook", ""),
            caption=draft.get("caption", ""),
            platform=platform,
            slides=draft.get("slides", []),
            sources=sources,
            archetype=archetype,
        )
        if critic_report["passed"]:
            break
        feedback_for_retry = (critic_report.get("feedback") or []) + [f"Owner revision: {revision_notes}"]

    if not draft:
        return {"ok": False, "error": "Revision AI timed out or returned invalid JSON. Original post was kept in REVISION_REQUESTED."}

    effective_archetype = archetype
    effective_visual_mode = visual_mode
    if platform == "twitter":
        wants_img = bool(draft.get("twitter_include_image"))
        if wants_img and effective_visual_mode == "text_only":
            effective_archetype = "native_notes"
            effective_visual_mode = "real_photo"
        elif not wants_img and existing.get("archetype") == "text_only":
            effective_visual_mode = "text_only"

    text_only = (effective_archetype == "text_only" or effective_visual_mode == "text_only")
    vis = {"primary": None, "asset_ids": []} if text_only else social_tools.pick_visual_asset_v2(
        visual_mode=effective_visual_mode
    )
    source_note = (sources[0].split("/")[2] if sources and "://" in sources[0] else "Live WA Research")
    media_paths = await _render_post_media(
        draft=draft,
        brief=rev_brief,
        platform=platform,
        archetype=effective_archetype,
        visual_mode=effective_visual_mode,
        vis=vis,
        source_note=source_note,
    )

    updated = social_db.update_social_post(
        post_id,
        status="PENDING_APPROVAL",
        revision_notes=revision_notes,
        archetype=effective_archetype,
        title=draft.get("headline", existing.get("title", "")),
        hook=draft.get("hook", ""),
        storyline=draft.get("storyline", ""),
        caption=draft.get("caption", ""),
        hashtags=draft.get("hashtags", ""),
        media_paths_json=json.dumps(media_paths),
        compliance_json=json.dumps(critic_report.get("lint") or {}),
        critic_score=critic_report.get("overall_score", 8.0),
        critic_json=json.dumps(critic_report),
    )
    return {"ok": True, "post": updated, "critic": critic_report}


async def _fetch_url_preview(url: str) -> str:
    """Best-effort lightweight metadata fetch for shared links (graceful when social platforms block)."""
    if not url or not url.startswith(("http://", "https://")):
        return ""
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return ""
            txt = resp.text[:40000]
            import re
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
    """
    Devon + Maya + Audrey evaluate a Reel/post link or content idea shared by Lokesh,
    applying the Platform Thumb Rule (X = real-time, IG = evergreen tips/local knowledge/humor).
    """
    preview = await _fetch_url_preview(source_url.strip()) if source_url.strip() else ""
    eval_data: Optional[Dict[str, Any]] = None

    if use_agy:
        prompt = f"""You are Lokesh Chanana's Social Media Team (Devon Brooks, Maya Reyes, Audrey Chen) for Greater Seattle / Puget Sound Real Estate (Real Broker LLC).
Lokesh shared a Reel / link / content idea for you to evaluate:
- Source URL: {source_url or 'None'}
- URL Preview Metadata: {preview or 'Not accessible (evaluate from URL + Lokesh notes)'}
- Lokesh's Notes: {notes or 'None'}

Apply our PLATFORM THUMB RULE:
- X/Twitter: Current, real-time, time-bound market/rate/inventory news & reactions (posted frequently; text or optional image/1-2 hashtags).
- Instagram: Evergreen, non-time-bound content — general info, tips & tricks, good-to-know checklists, learnings, local Puget Sound neighborhood knowledge, relatable humor/jokes, or Loki & Poki.

Respond ONLY with a valid JSON object:
{{
  "verdict": "WORTH_IT" | "ADAPT" | "SKIP",
  "score": 8.5,
  "recommended_platform": "instagram_carousel" | "instagram_post" | "instagram_story" | "twitter",
  "suggested_pillar": "local_math" | "neighborhood_tradeoff" | "buyer_protection" | "loki_and_poki" | "market_update",
  "suggested_archetype": "viral_carousel" | "editorial_photo" | "data_infographic" | "native_notes" | "loki_poki_story" | "text_only",
  "evaluation_reason": "1-2 crisp sentences explaining why this fits or doesn't fit Greater Seattle buyers/sellers.",
  "proposed_angle": "Concrete Seattle/Eastside hook & angle if we adapt it."
}}"""
        eval_data = await _call_agy_json(prompt, timeout_sec=50)

    if not eval_data:
        combined = f"{source_url} {notes} {preview}".lower()
        is_timely = any(w in combined for w in ("rate", "fed", "breaking", "this week", "inventory", "news", "headline"))
        eval_data = {
            "verdict": "ADAPT",
            "score": 7.8,
            "recommended_platform": "twitter" if is_timely else "instagram_carousel",
            "suggested_pillar": "market_update" if is_timely else "local_math",
            "suggested_archetype": "text_only" if is_timely else "viral_carousel",
            "evaluation_reason": (
                "Timely market angle suited for a quick X/Twitter take."
                if is_timely
                else "Strong evergreen education/local-knowledge angle that adapts well into a high-save Instagram carousel."
            ),
            "proposed_angle": (notes or preview or source_url or "Local Puget Sound buyer/homeowner takeaway")[:220],
        }

    idea = social_db.create_social_idea(
        source_url=source_url,
        notes=notes,
        verdict=str(eval_data.get("verdict", "ADAPT")).upper(),
        score=float(eval_data.get("score", 7.8)),
        recommended_platform=eval_data.get("recommended_platform", "instagram_carousel"),
        suggested_pillar=eval_data.get("suggested_pillar", "local_math"),
        suggested_archetype=eval_data.get("suggested_archetype", "viral_carousel"),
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

    platform = idea.get("recommended_platform") or "instagram_carousel"
    archetype = idea.get("suggested_archetype") or ("text_only" if platform == "twitter" else "viral_carousel")
    visual_mode = "text_only" if archetype == "text_only" else ("real_photo" if archetype in ("editorial_photo", "loki_poki_story") else "animated_avatar")
    angle = idea.get("proposed_angle") or idea.get("notes") or idea.get("source_url") or "Local Puget Sound insight"

    brief = social_db.save_research_brief(
        brief_type=idea.get("suggested_pillar", "local_math"),
        region="Greater Seattle, WA",
        title=angle[:100],
        hook=angle,
        data_points=[
            f"Shared Content Idea: {idea.get('notes') or idea.get('source_url')}",
            f"Team Proposed Angle: {angle}",
        ],
        sources=[idea["source_url"]] if idea.get("source_url") else [],
        summary=idea.get("evaluation_reason", ""),
        urgency_score=float(idea.get("score") or 8.0),
        source_channel="owner_shared_idea",
        framework="Value-Stack",
    )
    res = await draft_critique_and_render_one(
        brief=brief,
        platform=platform,
        archetype=archetype,
        visual_mode=visual_mode,
        custom_angle=angle,
        use_agy=use_agy,
    )
    post = res.get("post") or {}
    social_db.update_social_idea(idea_id, status="DRAFTED", draft_post_id=post.get("id", ""))
    return {"ok": True, "idea": social_db.get_social_idea(idea_id), "post": post}
