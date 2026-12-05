---
name: loki-social-media-team
description: >-
  Master operating runbook for Lokesh Chanana's Social Media Team v3 across
  X/Twitter, Instagram, Facebook, and Google Business Profile. Enforces vetted
  WA State (King, Pierce, Thurston, Snohomish) + Daily Mortgage Rate RSS feeds
  as the sole source of market updates, Team Editorial Council routing (channel
  + text vs visual), Audrey's Hard Fact-Verification Gate, non-monotonous visual
  design, smart IG 2-3/wk cadence with sparse humor/local reminders, and strict
  human-in-the-loop approval.
---

# Lokesh Chanana — Social Media Team v3 Runbook

Read [loki-social-doctrine](../loki-social-doctrine/SKILL.md), [wa-real-estate-market-intel](../wa-real-estate-market-intel/SKILL.md), [social-critic-antislop](../social-critic-antislop/SKILL.md), [social-analytics-cadence](../social-analytics-cadence/SKILL.md), and [loki-avatar-studio](../loki-avatar-studio/SKILL.md).

## 1. The 6-Stage RSS-Verified Editorial Pipeline
1. **Devon Brooks (`social_scout`) — WA Real Estate RSS Content Gatherer:** Polls prioritized vetted RSS feeds (`social_rss_feeds` — Priority 1 core official NWMLS/Seattle Times RE/SKCR/TPCAR/Mortgage News Daily/WCRER/Urbanist, Priority 2 county papers & WA policy, Priority 3 overflow only when needed). Enforces strict RFC-2822/ISO-8601 `published_at` freshness TTLs (≤48h rates, ≤7d news, ≤35d official monthly reports), deduplicates, tags counties (`King`, `Pierce`, `Thurston`, `Snohomish`, `WA State`), and ingests article text into `social_rss_items`.
2. **Team Editorial Council (All 6 Agents Together):** Reviews newly vetted RSS items against channel best practices and rolling 7-day IG count -> decides per story: `SKIP` vs `CREATE`, channel (`twitter` [routed to **Threads** while X is paused], `instagram_post`, `instagram_carousel`, or `both` adapted separately), format (`text_only` vs `visual_image` on Threads; bespoke visual approach on IG), and exact source citation.
3. **Maya Reyes (`marketing`):** Drafts channel-native copy grounded strictly in the ingested RSS article text + `social_feedback_memory` (zero invented stats, mandatory source attribution, zero AI slop, zero unbacked download offers).
4. **Audrey Chen (`auditor`):** Runs the **Hard Fact-Verification Gate** (deterministic RSS provenance + TTL check + numeric cross-check + source-citation check + anti-slop/channel linter + LLM claim-by-claim audit). Unverified or stale drafts are **HARD-BLOCKED** and never enter `PENDING_APPROVAL`.
5. **Nadia Kapoor (`avatar_artist`) & Leo Bennett (`content_producer`):** Non-monotonous visual studio — bespoke per-post Chromium HTML/CSS/SVG art direction across 8 rotating editorial styles (never repeating the last 4), runtime AI image generation (`/tank/social/generated/`), 12 fairly-rotated 2D Loki vector poses, and real Loki & Poki photos (`/tank/social/photos/`).
6. **Priya Nair (`social_ops`):** Manages Instagram 2–3 posts/week cadence (plus sparse Realtor/Buyer/Seller Humor or Western WA Local Update reminder posts ONLY when RSS is quiet, ≥5-day cooldown), fluid **Threads** volume (≥75m spacing between posts; X/Twitter paused), Postiz scheduling (baseline PNGs for IG), and GBP Google Drive drops.

## 2. Hard Safety & Scope Boundaries
- **Sole Market-Update Source:** Market updates MUST bind ≥1 vetted fresh `social_rss_items` row — zero free-form web scraping or random SEO blogs.
- **Static Images Only (Zero AI Sound/Voice)** until Lokesh's personal voice model is provided.
- **Human-in-the-Loop Gate:** Zero auto-publishing. Everything stages in `PENDING_APPROVAL`.
