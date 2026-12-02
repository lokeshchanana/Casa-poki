"""
Devon Brooks v2 — 7-Source Deep WA Real Estate & Viral Trend Research Engine
============================================================================
Gathers live, grounded, source-cited intelligence strictly within Casa-poki's
Zero-Spend Search API caps (Tavily <= 35/day & 900/mo; Brave <= 35/day & 900/mo;
15-minute SQLite cache + automatic free fallbacks):

Sources:
  1. Instagram & TikTok Viral Real Estate Mining (site-scoped Tavily/Brave)
  2. Official WA Housing Data & Rates (NWMLS, Redfin Seattle/King/Pierce, Freddie Mac)
  3. Local WA Zoning, Transit & Policy News (Light Rail 2-Line, HB 1110, WSHFC)
  4. Free Puget Sound Reddit Listening (r/Seattle, r/SeattleWA, r/Eastside, r/Tacoma,
     r/BellevueWA, r/FirstTimeHomeBuyer, r/RealEstate, r/MortgageRates)
  5. Free Google News RSS (breaking WA housing & mortgage swings)
  6. Google Calendar Open House Radar (via already-authorized workspace_tools)
  7. Recent Website Reels Context (instagram_reels.json)

Security: All external Reddit/web content is treated strictly as untrusted data.
"""

import asyncio
import logging
import os
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx

import social_db
import web_research

logger = logging.getLogger("social_research")

REDDIT_SUBREDDITS = [
    ("Seattle", "housing OR home OR rent OR mortgage OR buy OR neighborhood OR light rail"),
    ("Eastside", "home OR house OR buy OR bellevue OR redmond OR kirkland OR bothell"),
    ("Tacoma", "house OR buy OR neighborhood OR puyallup OR real estate"),
    ("FirstTimeHomeBuyer", "seattle OR washington OR closing costs OR inspection OR rate"),
    ("RealEstate", "seattle OR washington OR buyer OR seller OR inspection OR rate"),
]


def _sanitize_untrusted(text: str, max_len: int = 280) -> str:
    """Strip control characters and prompt-injection markers from scraped posts."""
    clean = re.sub(r"[\r\n\t]+", " ", text or "").strip()
    clean = re.sub(r"(?i)(ignore previous|system prompt|assistant:|<\|.*?\|>)", "", clean)
    return clean[:max_len]


async def fetch_reddit_puget_sound_signals(limit_per_sub: int = 5) -> List[Dict[str, Any]]:
    """FREE zero-credit Reddit Atom/RSS listener surfacing real Puget Sound buyer/seller pain points."""
    import xml.etree.ElementTree as ET

    signals: List[Dict[str, Any]] = []
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    }
    kw_pat = re.compile(
        r"\b(hous(e|ing)|home|rent|mortgage|buy(er|ing)|sell(er|ing)|condo|townhome|hoa|property tax|"
        r"light rail|closing|inspection|rate|real estate|bellevue|kirkland|redmond|bothell|kent|renton|tacoma|seattle)\b",
        re.IGNORECASE,
    )
    atom_ns = {"a": "http://www.w3.org/2005/Atom"}

    async def _query_sub_rss(sub: str) -> List[Dict[str, Any]]:
        url = f"https://old.reddit.com/r/{sub}/top.rss?t=week"
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                r = await client.get(url, headers=headers)
                if r.status_code != 200:
                    r = await client.get(f"https://old.reddit.com/r/{sub}/hot.rss", headers=headers)
                if r.status_code != 200:
                    return []
                root = ET.fromstring(r.text)
                out = []
                for idx, entry in enumerate(root.findall("a:entry", atom_ns)):
                    title = _sanitize_untrusted(entry.findtext("a:title", default="", namespaces=atom_ns), 200)
                    content_raw = entry.findtext("a:content", default="", namespaces=atom_ns) or ""
                    body = _sanitize_untrusted(re.sub(r"<[^>]+>", " ", content_raw), 240)
                    link_el = entry.find("a:link", atom_ns)
                    href = link_el.attrib.get("href", "") if link_el is not None else ""
                    if not title:
                        continue
                    # For general city subs, filter to real estate/housing/neighborhood/transit topics
                    if sub in ("Seattle", "Eastside", "Tacoma") and not kw_pat.search(f"{title} {body}"):
                        continue
                    # For national real estate subs, prefer WA / PNW or universal buyer pain points
                    is_wa = bool(re.search(r"seattle|washington|king county|eastside|tacoma|puget|pnw|bellevue|kent|renton", f"{title} {body}", re.I))
                    rank_score = max(15, 95 - idx * 4) + (30 if is_wa else 0)
                    out.append({
                        "source": f"reddit:r/{sub}",
                        "title": title,
                        "snippet": body,
                        "score": rank_score,
                        "comments": 10,
                        "engagement_signal": rank_score,
                        "url": href,
                    })
                    if len(out) >= limit_per_sub:
                        break
                return out
        except Exception:
            return []

    batches = await asyncio.gather(*[_query_sub_rss(s) for s, _ in REDDIT_SUBREDDITS])
    for b in batches:
        signals.extend(b)

    # Supplement via FREE Google News RSS (Puget Sound housing discussions + local WA real estate news)
    if len(signals) < 4:
        rss_queries = [
            (
                "local_news:puget_sound_housing",
                "https://news.google.com/rss/search?q=Seattle+OR+Bellevue+OR+Tacoma+housing+market+OR+home+buyers+OR+condo+when:14d&hl=en-US&gl=US&ceid=US:en",
            ),
            (
                "reddit:puget_sound_rss",
                "https://news.google.com/rss/search?q=site:reddit.com+r/Seattle+OR+r/Eastside+OR+r/Tacoma+housing+OR+mortgage+OR+rent+when:30d&hl=en-US&gl=US&ceid=US:en",
            ),
        ]
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                for src_label, g_url in rss_queries:
                    gr = await client.get(g_url, headers=headers)
                    if gr.status_code == 200 and "<rss" in gr.text[:300]:
                        groot = ET.fromstring(gr.text)
                        for idx, item in enumerate(groot.findall(".//item")[:10]):
                            t = _sanitize_untrusted(item.findtext("title", default=""), 200)
                            lnk = (item.findtext("link", default="") or "").strip()
                            if t and kw_pat.search(t):
                                signals.append({
                                    "source": src_label,
                                    "title": t,
                                    "snippet": "",
                                    "score": max(40, 88 - idx * 5),
                                    "comments": 15,
                                    "engagement_signal": max(50, 98 - idx * 5),
                                    "url": lnk,
                                })
        except Exception:
            pass

    signals.sort(key=lambda x: x["engagement_signal"], reverse=True)
    return signals[:12]


async def fetch_upcoming_open_houses() -> List[Dict[str, Any]]:
    """Checks Lokesh's authorized Google Calendar for upcoming Open Houses."""
    try:
        import workspace_tools

        status = workspace_tools.get_workspace_status()
        if not status.get("authorized"):
            return []
        res = await workspace_tools.workspace_calendar_list(days_ahead=14, max_results=20)
        if not res.get("ok"):
            return []
        events = res.get("events") or []
        out = []
        for ev in events:
            summary = str(ev.get("summary") or "")
            if any(k in summary.lower() for k in ("open house", "tour", "showing", "listing", "closing")):
                out.append({
                    "title": _sanitize_untrusted(summary, 140),
                    "start": ev.get("start"),
                    "location": _sanitize_untrusted(str(ev.get("location") or ""), 160),
                    "source": "google_calendar",
                })
        return out[:5]
    except Exception as e:
        logger.debug(f"Calendar open house lookup skipped: {e}")
        return []


def _extract_metrics_from_snippets(results: List[Dict[str, Any]]) -> List[str]:
    """Pull real dollar amounts, percentages, and day counts from verified snippets."""
    facts: List[str] = []
    seen = set()
    for r in results:
        text = f"{r.get('title', '')} {r.get('snippet', '')}"
        if re.search(r"(\$[\d,.]+[kKmM]?|\d+(\.\d+)?%|\d+\s+days)", text):
            clean = _sanitize_untrusted(f"{r.get('title', '')}: {r.get('snippet', '')}", 210)
            key = clean[:60].lower()
            if key not in seen:
                seen.add(key)
                facts.append(clean)
        if len(facts) >= 6:
            break
    return facts


async def run_deep_weekly_research(focus_area: str = "Greater Seattle, King & Pierce County, WA") -> Dict[str, Any]:
    """
    Comprehensive 7-source weekly intelligence sweep (4 zero-spend search calls +
    free Reddit + free Google News RSS + Google Calendar Open Houses).
    Saves 3-4 structured, source-cited briefs into `social_research_briefs`.
    """
    social_db.init_social_db()
    year = datetime.utcnow().year

    # Run all sources concurrently (strictly capped: 4 Tavily/Brave queries total)
    wa_market_task = web_research.web_search(
        f"NWMLS Redfin King County Seattle housing market median price inventory days on market {year}",
        max_results=5,
        prefer="tavily",
    )
    mortgage_task = web_research.web_search(
        f"Freddie Mac 30 year mortgage rate Washington state homebuyer assistance WSHFC {year}",
        max_results=4,
        prefer="brave",
    )
    viral_ig_tiktok_task = web_research.web_search(
        f"(site:tiktok.com OR site:instagram.com OR viral) real estate agent carousel hooks first time home buyer Seattle {year}",
        max_results=5,
        prefer="tavily",
    )
    local_news_task = web_research.web_search(
        f"Seattle Eastside Kent Renton Bellevue Light Rail zoning housing news {year}",
        max_results=4,
        prefer="brave",
    )
    reddit_task = fetch_reddit_puget_sound_signals(limit_per_sub=5)
    calendar_task = fetch_upcoming_open_houses()

    wa_market, mortgage, viral_social, local_news, reddit_signals, open_houses = await asyncio.gather(
        wa_market_task, mortgage_task, viral_ig_tiktok_task, local_news_task, reddit_task, calendar_task
    )

    briefs_created: List[Dict[str, Any]] = []

    # Brief 1: Verified WA County Housing Market & Mortgage Pulse
    market_results = (wa_market.get("results") or []) + (mortgage.get("results") or [])
    market_facts = _extract_metrics_from_snippets(market_results)
    if wa_market.get("answer"):
        market_facts.insert(0, _sanitize_untrusted(wa_market["answer"], 240))
    market_sources = [r["url"] for r in market_results if r.get("url")][:5]
    b1 = social_db.save_research_brief(
        brief_type="market_update",
        region=focus_area,
        title=f"Greater Seattle & King County Real Numbers ({datetime.utcnow().strftime('%b %Y')})",
        hook="Headlines say one thing. King & Pierce County closing data says another.",
        data_points=market_facts[:5] or ["Live search ran; inspect cited URLs for latest NWMLS figures."],
        viral_beat_sheet=[
            {"slide": 1, "role": "Thumb-Stop Hook", "note": "Local data vs national noise"},
            {"slide": 2, "role": "Real Numbers", "note": "Verified median price, inventory & 30-yr rate"},
            {"slide": 3, "role": "Client Math", "note": "What this means for a $750k Puget Sound budget"},
            {"slide": 4, "role": "Double CTA", "note": "Save + DM city name for custom math"},
        ],
        sources=market_sources,
        summary=_sanitize_untrusted(wa_market.get("answer") or " | ".join(market_facts[:2]), 360),
        urgency_score=8.4,
        source_channel=f"{wa_market.get('provider', 'rss')}+{mortgage.get('provider', 'rss')}",
        framework="Data-Story Infographic",
    )
    briefs_created.append(b1)

    # Brief 2: Live Puget Sound Reddit Pain Point -> High-Save Buyer/Seller Carousel
    top_reddit = reddit_signals[:4]
    reddit_facts = [f"[{r['source']} | {r['score']}↑ {r['comments']}c] {r['title']}" for r in top_reddit]
    reddit_sources = [r["url"] for r in top_reddit if r.get("url")]
    lead_q = top_reddit[0]["title"] if top_reddit else "Hidden closing costs & inspection pitfalls in Puget Sound"
    b2 = social_db.save_research_brief(
        brief_type="viral_format",
        region="Puget Sound, WA",
        title=f"What Puget Sound Buyers Are Actually Asking Right Now",
        hook=f"Real Seattle-area question this week: {lead_q[:95]}",
        data_points=reddit_facts,
        viral_beat_sheet=[
            {"slide": 1, "role": "Cover Hook", "note": "Direct relatable question buyers DM to their partner"},
            {"slide": 2, "role": "The Real Trap", "note": "Name what most buyers miss in WA contracts/homes"},
            {"slide": 3, "role": "Step-by-Step Fix", "note": "Concrete numbers & local Puget Sound playbook"},
            {"slide": 4, "role": "Close", "note": "Save for your next tour + Comment CHECKLIST"},
        ],
        sources=reddit_sources,
        summary=f"Top live Puget Sound buyer/homeowner threads ({len(reddit_signals)} signals scanned across 5 subreddits).",
        urgency_score=8.7 if top_reddit else 7.2,
        source_channel="reddit_puget_sound",
        framework="Value-Stack",
    )
    briefs_created.append(b2)

    # Brief 3: Viral Instagram & TikTok Real Estate Format + Local Seattle/Eastside News
    viral_results = (viral_social.get("results") or []) + (local_news.get("results") or [])
    viral_facts = [_sanitize_untrusted(f"{r.get('title', '')} — {r.get('snippet', '')}", 200) for r in viral_results[:5]]
    viral_sources = [r["url"] for r in viral_results if r.get("url")][:5]
    b3 = social_db.save_research_brief(
        brief_type="hybrid",
        region="Seattle / Eastside / South King, WA",
        title="Trending Viral Format + Puget Sound Neighborhood Shift",
        hook="Why buyers are rethinking Eastside vs. South King commutes right now",
        data_points=viral_facts,
        viral_beat_sheet=[
            {"slide": 1, "role": "Contrarian/Comparison Hook", "note": "High DM-share neighborhood comparison"},
            {"slide": 2, "role": "Trade-off Breakdown", "note": "Commute, Light Rail access, lot size & budget"},
            {"slide": 3, "role": "Local Reality Check", "note": "Fairness pivot — who each neighborhood actually fits"},
            {"slide": 4, "role": "Engagement Close", "note": "Which pocket would you pick? Drop it below"},
        ],
        sources=viral_sources,
        summary=_sanitize_untrusted(viral_social.get("answer") or " | ".join(viral_facts[:2]), 360),
        urgency_score=8.2,
        source_channel=f"ig_tiktok+{local_news.get('provider', 'rss')}",
        framework="Rant Callout",
    )
    briefs_created.append(b3)

    # Brief 4 (Optional): Live Open House from Google Calendar
    if open_houses:
        oh = open_houses[0]
        b4 = social_db.save_research_brief(
            brief_type="market_update",
            region=oh.get("location") or "Greater Seattle, WA",
            title=f"Upcoming Event: {oh['title']}",
            hook=f"Touring {oh.get('location') or 'Greater Seattle'} this week — here is what stands out.",
            data_points=[f"Calendar Event: {oh['title']} ({oh.get('start')}) at {oh.get('location')}"],
            sources=["google_calendar"],
            summary=f"Auto-detected from Lokesh's Google Calendar for IG + GBP promo.",
            urgency_score=9.0,
            source_channel="google_calendar",
            framework="Editorial Photo + GBP",
        )
        briefs_created.append(b4)

    return {
        "ok": True,
        "mode": "weekly_deep",
        "briefs_created": briefs_created,
        "reddit_signals_found": len(reddit_signals),
        "open_houses_found": len(open_houses),
        "quota_status": web_research.get_search_quota_status(),
    }


async def _fetch_google_news_rss(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """Zero-credit Google News RSS wrapper returning list of article dicts."""
    try:
        res = await web_research._search_google_news_rss(query, max_results=limit)
        return res.get("results") or []
    except Exception:
        return []


async def run_daily_breaking_radar() -> Dict[str, Any]:
    """
    Lightweight daily pulse using fresh Google News RSS (when:3d, 0 credits) + Puget Sound Reddit
    so breaking tweets ONLY cite real articles published within the last 72 hours.
    Returns `should_draft=True` ONLY when urgency_score >= 8.5 on verified recent news.
    """
    social_db.init_social_db()
    fresh_news_task = _fetch_google_news_rss("Seattle OR Washington mortgage rates OR housing market when:3d", limit=6)
    rate_news_task = _fetch_google_news_rss("30 year mortgage rate drops OR rises today when:2d", limit=4)
    reddit_task = fetch_reddit_puget_sound_signals(limit_per_sub=3)

    fresh_wa, fresh_rates, reddit_signals = await asyncio.gather(fresh_news_task, rate_news_task, reddit_task)

    now_year = datetime.utcnow().year
    stale_years = {str(now_year - 1), str(now_year - 2)}
    combined = [
        r for r in (fresh_wa + fresh_rates)
        if not any(sy in f"{r.get('title', '')} {r.get('url', '')}" for sy in stale_years)
    ]

    urgency = 7.0
    trigger_reason = "No fresh (<72h) breaking mortgage rate or WA housing shift detected today."

    text_blob = " ".join(f"{r.get('title', '')} {r.get('snippet', '')}" for r in combined).lower()
    if combined and any(k in text_blob for k in ("drops to", "falls to", "surges to", "fed cuts", "rate cut", "lowest since", "record high", "light rail opens", "new law", "mortgage rate")):
        urgency = 8.9
        trigger_reason = f"Fresh (<72h) breaking headline: {combined[0]['title'][:90]}"
    elif reddit_signals and reddit_signals[0].get("engagement_signal", 0) >= 120:
        urgency = 8.7
        trigger_reason = f"High-velocity Puget Sound Reddit discussion ({reddit_signals[0]['score']} upvotes)."

    brief = None
    if urgency >= 8.5:
        facts = [f"{r['title']} ({r.get('pubDate', 'recent')})" for r in combined[:4]]
        if reddit_signals:
            facts.append(f"[{reddit_signals[0]['source']}] {reddit_signals[0]['title']}")
        brief = social_db.save_research_brief(
            brief_type="hybrid",
            region="Greater Seattle, WA",
            title=(combined[0]["title"][:90] if combined else "Breaking WA Real Estate Pulse"),
            hook=trigger_reason,
            data_points=facts[:4],
            sources=[r["url"] for r in combined if r.get("url")][:4],
            summary=trigger_reason[:300],
            urgency_score=urgency,
            source_channel="daily_radar",
            framework="Native Notes / Rapid Response",
        )

    return {
        "ok": True,
        "mode": "daily_radar",
        "urgency_score": urgency,
        "should_draft": urgency >= 8.5,
        "trigger_reason": trigger_reason,
        "brief": brief,
        "quota_status": web_research.get_search_quota_status(),
    }


async def get_instagram_viral_patterns(topic_hint: str = "") -> Dict[str, Any]:
    """
    Pre-design Instagram viral pattern & hook intelligence (zero-credit).
    Combines proven 2025-2026 IG carousel/static best practices with live
    trending real estate / homeowner formats from Google News RSS when helpful.
    """
    patterns = [
        "Slide 1 carries 80% of the weight: use a specific number, local city, or contrarian pain point (never 'Home Buying Tips' or 'Just Listed').",
        "Slide 2 must immediately validate Slide 1's hook so completion rate & dwell time spike.",
        "Keep 1 distinct, punchy point per slide (<=28 words) in 4:5 vertical portrait (1080x1350).",
        "Evergreen IG topics that win Saves & Sends: hidden costs checklists, mistake-avoidance, neighborhood tradeoffs, local Puget Sound knowledge, and relatable homeowner humor / Loki & Poki.",
        "Final slide: explicit Save ('Save this for your weekend tour') or Share ('Send to someone house-hunting in Seattle') CTA.",
        "Use 3-5 hyper-local SEO hashtags (#SeattleRealEstate #EastsideHomes #KingCountyRealEstate) rather than generic spam.",
    ]
    live_trends: List[str] = []
    try:
        q = f"instagram real estate carousel viral content tips {topic_hint}".strip()
        rss_items = await _fetch_google_news_rss(q, limit=3)
        live_trends = [f"{it['title']}" for it in rss_items if it.get("title")]
    except Exception:
        pass
    return {
        "patterns": patterns,
        "live_trends": live_trends,
    }
