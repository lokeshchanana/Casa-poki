---
name: loki-social-media-team
description: >-
  Master operating runbook for Lokesh Chanana's revamped Social Media Team v2 across
  Instagram (Carousels, Feed, Stories), Facebook, X/Twitter, and Google Business Profile
  (Google Drive Drop for Gemini Web). Enforces the Independent Social Doctrine, 7-source
  deep viral research, Adversarial Critic Loop, Episodic Feedback Memory, zero AI sound,
  and strict human-in-the-loop approval.
---

# Lokesh Chanana — Social Media Team v2 Runbook

Read [loki-social-doctrine](../loki-social-doctrine/SKILL.md), [social-critic-antislop](../social-critic-antislop/SKILL.md), [wa-real-estate-market-intel](../wa-real-estate-market-intel/SKILL.md), and [loki-avatar-studio](../loki-avatar-studio/SKILL.md).

## 1. The 6-Stage Cyclical Agentic Pipeline
1. **Devon Brooks (`social_scout`)** — 7-source live intelligence (IG/TikTok viral mining, Tavily/Brave WA housing data, free Puget Sound Reddit listening, Google News RSS, Google Calendar Open Houses).
2. **Maya Reyes (`marketing`)** — Reads `social_feedback_memory`, picks sharp PoV + Carousel Framework + Visual Archetype + Loki/Poki Photo vs. 2D Vector Avatar, drafts client-useful copy.
3. **Audrey Chen (`auditor`)** — Runs deterministic Anti-Slop linter + 4-axis adversarial critique (score >= 8.0/10, max 2 auto-revisions back to Maya before human review).
4. **Nadia Kapoor (`avatar_artist`)** — Curates Loki & Poki photos from Google Photos Shared Albums / Picker + approved 2D flat-vector avatars.
5. **Leo Bennett (`content_producer`)** — Renders crisp Retina PNGs via Headless Chromium HTML/CSS (`agents/social_html_studio.py`) across 5 social archetypes + `gbp_post` (`1200×900`).
6. **Priya Nair (`social_ops`)** — Captures owner rejection reasons & edit diffs into Episodic Feedback Memory, runs Sunday Weekly Anchor + Daily Breaking Radar, schedules approved IG/FB/X posts to Postiz, and exports approved GBP posts to Google Drive (`Casa-Poki GBP Ready To Post`) for Gemini Web.

## 2. Hard Safety & Scope Boundaries
- **Static Images Only (Zero AI Sound/Voice)** until Lokesh's personal voice model is provided.
- **Human-in-the-Loop Gate:** Zero auto-publishing. Everything stages in `PENDING_APPROVAL`.
- **SEO Separation:** This team owns Social + GBP Local Drops; Technical Website SEO (`lokeshchanana.com` pages, schema, Search Console) belongs to a dedicated future SEO Team sharing Devon's research feed.

- **Auto-Revision Loop:** Submitting revision notes via `POST /api/manager/social/posts/{id}/revise` immediately regenerates the post in-place (Maya → Audrey → Leo) and returns it to `PENDING_APPROVAL`.
- **Content Idea / Reel Inbox:** Lokesh can drop any Reel/link/idea note in Social Studio (`POST /api/manager/social/ideas`) for Devon, Maya & Audrey to evaluate (`WORTH_IT`, `ADAPT`, `SKIP`) against the Platform Thumb Rule and convert to a draft in 1 click.
