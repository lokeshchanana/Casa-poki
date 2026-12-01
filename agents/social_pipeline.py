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
        extra_rules.append("- Do NOT include your name or brokerage signature inside X/Twitter tweets (it posts from Lokesh's own account).")
        extra_rules.append("- X/TWITTER TEXT-ONLY RULE: Keep the ENTIRE caption under 265 characters total, sharp and conversational, with NO hashtags (or at most 1) and zero fluff.")
    else:
        extra_rules.append("- Include 'Lokesh Chanana (Loki) | Real Broker LLC' cleanly at the end of the caption.")
    if platform == "gbp_post" or archetype == "gbp_post":
        extra_rules.append("- GBP COMPLIANCE: NEVER include any phone number in the caption or visual text (Google rejects GBP posts with phone numbers; direct readers to tap Learn More at lokeshchanana.com instead).")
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
  "caption": "Full engaging caption (2-4 short paragraphs, real WA context, zero AI tells, ends with Lokesh Chanana (Loki) | Real Broker LLC)",
  "hashtags": "#SeattleRealEstate #PugetSoundHomes #WashingtonRealEstate",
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
    draft: Optional[Dict[str, Any]] = None
    critic_report: Dict[str, Any] = {}
    feedback_for_retry: Optional[List[str]] = None

    for attempt in range(2):
        if use_agy:
            prompt = _build_maya_prompt(brief, archetype, platform, lessons, feedback_for_retry, custom_angle)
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

    # Nadia Kapoor: pick visual asset matching visual_mode & subject_preference (skip if text_only)
    text_only = (archetype == "text_only" or visual_mode == "text_only")
    vis = {"primary": None, "asset_ids": []} if text_only else social_tools.pick_visual_asset_v2(
        visual_mode=visual_mode, subject_preference=subject_preference
    )
    source_note = (sources[0].split("/")[2] if sources and "://" in sources[0] else "Live WA Research")

    # Leo Bennett: render via Headless Chromium HTML5/CSS3 Engine (skip if text_only)
    media_paths: List[str] = []
    if not text_only:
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

    final_hashtags = "" if (platform == "twitter" and text_only) else draft.get("hashtags", "")
    post = social_db.create_social_post(
        platform=platform,
        archetype=archetype,
        title=draft.get("headline", brief.get("title", "WA Update")),
        caption=draft.get("caption", ""),
        pillar=brief.get("brief_type", "market_update"),
        visual_mode=visual_mode,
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
                platform="instagram_post",
                archetype="native_notes",
                visual_mode="real_photo",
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
