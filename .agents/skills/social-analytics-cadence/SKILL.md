---
name: social-analytics-cadence
description: >-
  Analytics, dual-cadence automation (Weekly Anchor + Daily Breaking Radar),
  Google Business Profile Drive drops, and static-first posting cadence optimization
  skill for Priya Nair (Social Ops Strategist) across Instagram, Facebook, X, and GBP.
---

# Social Analytics & Dual-Cadence Optimization Skill (v2)

## 1. Dual-Cadence Autonomous Schedule (Pacific Time)
To combine disciplined weekly planning with rapid response to sudden WA housing news, Priya Nair coordinates two systemd-triggered runs (both strictly stage drafts as `PENDING_APPROVAL` — zero auto-publishing):
- **Weekly Anchor Batch (`social-weekly-autopilot.timer`, Sunday 5:00 PM PT):**
  - Triggers Devon's full 7-source weekly sweep (IG/TikTok viral mining, NWMLS/Redfin/Freddie Mac/WSHFC news, 5 Puget Sound subreddits, Google Calendar Open House radar).
  - Produces 3 diverse, Audrey-approved (`>= 8.0/10`) static assets: a high-save `viral_carousel`, a live `data_infographic` (or `loki_poki_story`), and a hyper-local `gbp_post`.
- **Daily Breaking & Viral Radar (`social-daily-radar.timer`, Daily 7:30 AM PT):**
  - Runs a lightweight zero-spend breaking-news scan (<= 2 search credits max) checking mortgage rate drops, major WA/Puget Sound housing policy shifts, Light Rail openings, or breaking viral spikes.
  - Drafts **1 rapid-response post ONLY if `urgency_score >= 8.5/10`**; otherwise stays completely quiet to avoid inbox spam.
- **On-Demand Freeform Mode (Non-Rigid):**
  - Lokesh can trigger a custom brief anytime from Social Studio ("Custom Topic Brief") or chat with Marcus Vance / Maya Reyes to override the schedule for spontaneous client questions, open houses, or Poki adventures.

## 2. Weekly Static Posting Slots (`America/Los_Angeles`, Zero AI Audio)
Until Lokesh's personal voice model is ready, schedule **static visual formats only**:
- **Mon 08:30 AM PT:** Instagram Carousel (`4:5` `viral_carousel`) — Local Puget Sound Math / Buyer-Seller Playbook (Vector Avatar or Editorial)
- **Tue 12:00 PM PT:** WA Data-Story Infographic (`4:5` / `9:16` `data_infographic`) — Dated King/Pierce/Snohomish Metrics + Transparent 2D Vector Loki
- **Wed 09:00 AM PT:** Google Business Profile Drop (`4:3` `gbp_post`) — Auto-exported on approval to Google Drive (`Casa-Poki GBP Ready To Post`) so Gemini Web can pick it up & publish to GBP
- **Wed 04:30 PM PT:** Instagram Static Story (`9:16` `loki_poki_story`) — Authentic Loki & Poki Real Photo Polaroid + Interactive Poll Prompt
- **Thu 05:30 PM PT:** Instagram Feed Post (`4:5` `editorial_photo`) — Neighborhood Trade-off / Property Spotlight (Real Photo)
- **Fri 08:30 AM PT:** X / Twitter (`16:9` `native_notes`) — Sourced Local Data Debunking National Clickbait
- **Sat 10:30 AM PT:** Facebook Community Card (`1.91:1` `editorial_photo`) — Weekend Open House / Buyer Protection Guide

## 3. Instagram 2025/2026 Weighted Scoring & Feedback Memory
`Score = (Likes * 1.0) + (Comments * 3.0) + (Shares/DM Sends * 5.0) + (Saves * 5.0)`
- Prioritize **DM Shares (Sends per Reach)** and **Saves** over passive likes.
- Track win-rate across archetypes (`viral_carousel`, `data_infographic`, `editorial_photo`, `native_notes`, `loki_poki_story`, `gbp_post`) and visual modes (`2D Vector Avatar` vs. `Loki/Poki Real Photo`).
- Record every owner approval, caption edit diff, and rejection reason into `social_feedback_memory` so Maya & Audrey automatically calibrate future drafts.

- **Platform Cadence Thumb Rule:** Route real-time, time-bound breaking alerts (`daily_radar`) and frequent market pulse updates to **X/Twitter** (team chooses text-only vs. image/chart & 0–2 hashtags); keep **Instagram** focused on evergreen tips, local knowledge, checklists, and humor.
