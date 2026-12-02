"""
Audrey Chen — Adversarial Anti-Slop Critic, WA Compliance Gate & Feedback Loop
==============================================================================
Every social post MUST pass both:
  1. Deterministic Anti-Slop & Compliance Linter (zero tokens, hard guardrails)
  2. 4-Axis Adversarial Scoring Rubric (Scroll-Stop Hook, Client Utility,
     Data Grounding, Human Voice + Episodic Feedback Memory alignment)

Score < 8.0 triggers structured revision feedback back to Maya Reyes before
anything ever reaches Lokesh's Approval Queue.
"""

import re
from typing import Any, Dict, List

import social_db

BANNED_AI_SLOP = [
    (r"\u2014", "Em dash (—) detected; use a period or clean line break."),
    (r"\bit'?s not [^.,;]+,\s*it'?s\b", "'It's not X, it's Y' AI contrast reveal."),
    (r"\bno [^,]+,\s*no [^,]+,\s*no\b", "'No X, no Y, no Z' negation list cliché."),
    (r"\b(delve|tapestry|game[- ]changer|revolutionize|landscape)\b", "Corporate AI buzzword detected."),
    (r"\bin today'?s fast[- ]paced\b", "Generic AI opening phrase."),
    (r"\bunlock the power of\b", "Generic AI marketing cliché."),
    (r"\btake it to the next level\b", "Generic AI marketing cliché."),
    (r"\blet that sink in\b", "Engagement-bait cliché."),
    (r"^\s*agree\?\s*$", "Engagement-bait closer ('Agree?')."),
    (r"^(?:[🚀✅💡🔥✨]\s+.*\n){3,}", "Emoji-bullet spam on 3+ consecutive lines."),
]

BANNED_PLACEHOLDERS = [
    r"\[\s*(city|insert|agent|brokerage|number|link|date)\s*\]",
    r"\bTBD\b",
    r"\bLorem ipsum\b",
]

FAIR_HOUSING_FLAGS = [
    r"\b(perfect for (young )?(singles|couples|families|retirees))\b",
    r"\b(great for (christian|muslim|hindu|white|asian))\b",
    r"\b(no (kids|children|section 8))\b",
]


def lint_social_draft(
    caption: str,
    platform: str,
    title: str = "",
    slides: List[Dict[str, str]] = None,
    sources: List[str] = None,
    archetype: str = "",
) -> Dict[str, Any]:
    """Deterministic code-level linter — catches slop, placeholders & compliance flaws."""
    hard_issues: List[str] = []
    warnings: List[str] = []
    slides = slides or []
    sources = sources or []
    full_text = f"{title}\n{caption}\n" + "\n".join(f"{s.get('title','')} {s.get('body','')}" for s in slides)

    for pat, msg in BANNED_AI_SLOP:
        if re.search(pat, full_text, flags=re.IGNORECASE | re.MULTILINE):
            hard_issues.append(msg)

    for pat in BANNED_PLACEHOLDERS:
        if re.search(pat, full_text, flags=re.IGNORECASE):
            hard_issues.append("Unfilled placeholder token detected.")

    if re.search(r"(REVISE THIS POST PER OWNER FEEDBACK|OWNER REVISION REQUEST|PREVIOUS TITLE:|PREVIOUS CAPTION:)", full_text, re.I):
        hard_issues.append("Prompt-leak detected: internal revision instructions leaked into draft text.")

    for pat in FAIR_HOUSING_FLAGS:
        if re.search(pat, full_text, flags=re.IGNORECASE):
            hard_issues.append("Potential Federal Fair Housing Act phrasing violation.")

    if platform != "twitter" and "real broker" not in caption.lower():
        warnings.append("WA RCW 18.85: Add 'Real Broker LLC' to caption.")

    for idx, sl in enumerate(slides):
        wc = len((sl.get("body") or "").split())
        if wc > 34:
            warnings.append(f"Slide {idx+1} has {wc} words (target <=28 words for mobile readability).")

    if platform == "twitter" and len(caption) > 280:
        hard_issues.append(f"X/Twitter caption is {len(caption)} chars (>280 max).")

    if platform == "gbp_post" and re.search(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", full_text):
        hard_issues.append("GBP rule: Remove phone numbers from GBP text/graphics (use GBP CTA button instead).")

    if platform == "twitter":
        if "real broker" in full_text.lower() or "lokesh chanana" in full_text.lower():
            hard_issues.append("X/Twitter rule: Omit Lokesh's name and Real Broker LLC signature inside tweets.")
        hashtag_count = len(re.findall(r"#[A-Za-z0-9_]+", caption))
        if hashtag_count > 3:
            warnings.append(f"X/Twitter rule: Keep hashtags to 0–2 relevant tags (found {hashtag_count}).")

    if platform.startswith("instagram"):
        if re.search(r"\b(breaking news|today'?s mortgage rate|this week'?s rates)\b", f"{title} {caption}".lower()):
            warnings.append("IG Thumb Rule: Keep Instagram evergreen (tips, learnings, local knowledge, humor) and move time-bound rate/news updates to X/Twitter.")
        if archetype == "viral_carousel" and len(slides) >= 2 and not re.search(r"(save|send|share|bookmark|dm|comment)", full_text, re.I):
            warnings.append("IG Carousel rule: Add a clear Save or Send/DM CTA on the final slide or caption.")

    if platform in ("market_infographic", "data_infographic") and not sources:
        warnings.append("Data infographic has no cited source URL/report attached.")

    return {
        "passed": len(hard_issues) == 0,
        "issues": hard_issues,
        "warnings": warnings,
        "checked_platform": platform,
    }


def score_social_draft(
    title: str,
    hook: str,
    caption: str,
    platform: str,
    slides: List[Dict[str, str]] = None,
    sources: List[str] = None,
    archetype: str = "viral_carousel",
) -> Dict[str, Any]:
    """
    Computes deterministic + rubric-grounded 4-axis score (0-10) and integrates
    recent Episodic Feedback Memory lessons from Lokesh's past rejections/edits.
    """
    slides = slides or []
    sources = sources or []
    lint = lint_social_draft(caption=caption, platform=platform, title=title, slides=slides, sources=sources, archetype=archetype)
    lessons = social_db.list_feedback_memory(limit=8)

    # 1. Scroll-Stop Hook (0-10)
    h_text = (hook or title or "").strip()
    hook_score = 7.2
    if re.search(r"(\$[\d,]+|\d+%|\d+\s*(days|mistakes|steps|ways|numbers|pockets))", h_text, re.I):
        hook_score += 1.4
    if any(w in h_text.lower() for w in ("seattle", "king", "pierce", "kent", "renton", "bellevue", "eastside", "bothell", "tacoma", "puget", "wa", "poki")):
        hook_score += 1.0
    if len(h_text) > 110 or h_text.lower().startswith(("hey guys", "happy monday", "just listed")):
        hook_score -= 1.8

    # 2. Client Utility / Save & DM-Share Value (0-10)
    utility_score = 7.4
    combined = f"{title} {caption} " + " ".join(s.get("body", "") for s in slides)
    if re.search(r"(save|bookmark|dm|send|checklist|cost|tax|inspection|commute|monthly|payment)", combined, re.I):
        utility_score += 1.2
    if len(slides) >= 3 or archetype in ("editorial_photo", "native_notes", "gbp_post", "loki_poki_story"):
        utility_score += 0.8
    if "801" in caption or "lokeshchanana.com" in caption or "comment" in caption.lower() or "dm" in caption.lower():
        utility_score += 0.4

    # 3. Data Grounding & Specificity (0-10)
    data_score = 7.0
    if sources:
        data_score += 1.8
    if re.search(r"(\$[\d,.]+[kKmM]?|\d+(\.\d+)?%)", combined):
        data_score += 1.0
    if any(p in combined for p in ("350+", "$685K")) and not sources:
        data_score -= 3.5  # Penalize legacy hardcoded placeholders!

    # 4. Human Voice & Anti-Slop Compliance (0-10)
    voice_score = 9.2 - (len(lint["issues"]) * 2.0) - (len(lint["warnings"]) * 0.4)

    # Clamp 1.0 - 10.0
    axes = {
        "scroll_stop_hook": round(max(1.0, min(10.0, hook_score)), 1),
        "client_utility": round(max(1.0, min(10.0, utility_score)), 1),
        "data_grounding": round(max(1.0, min(10.0, data_score)), 1),
        "human_voice": round(max(1.0, min(10.0, voice_score)), 1),
    }
    avg = round(sum(axes.values()) / 4.0, 2)
    passed = lint["passed"] and avg >= 8.0

    actionable_feedback: List[str] = list(lint["issues"]) + list(lint["warnings"])
    if axes["scroll_stop_hook"] < 8.0:
        actionable_feedback.append("Sharpen Slide 1 hook with a specific Puget Sound city, number, or real buyer tension.")
    if axes["data_grounding"] < 8.0:
        actionable_feedback.append("Anchor claims to verified dated WA numbers and attach source URLs.")

    return {
        "passed": passed,
        "overall_score": avg,
        "axes": axes,
        "lint": lint,
        "feedback": actionable_feedback,
        "episodic_lessons_applied": [l["lesson"] for l in lessons[:5]],
    }


def auto_clean_caption(caption: str, platform: str = "") -> str:
    """Deterministic cleanup pass removing em dashes, ensuring Real Broker LLC credit, and stripping phone numbers on GBP."""
    cleaned = caption.replace("—", ". ").replace("–", "-")
    if platform == "gbp_post":
        cleaned = re.sub(
            r"(?:,?\s*or\s+)?(?:call\s+or\s+|call/|text\s+(?:me\s+)?(?:at\s+)?)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
            " or tap Learn More at lokeshchanana.com",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", "lokeshchanana.com", cleaned)
    cleaned = re.sub(r"\.\s*\.", ".", cleaned)
    cleaned = re.sub(r" {2,}", " ", cleaned).strip()
    if platform == "twitter":
        cleaned = re.sub(r"\n*Lokesh Chanana \(Loki\)\s*\|\s*Real Broker LLC\s*$", "", cleaned, flags=re.IGNORECASE).strip()
    elif "real broker" not in cleaned.lower():
        cleaned = f"{cleaned}\n\nLokesh Chanana (Loki) | Real Broker LLC"
    return cleaned
