---
name: social-analytics-cadence
description: >-
  Smart v3 cadence automation for Priya Nair (social_ops): 2x-daily WA RSS
  Editorial Council runs (fluid X volume spaced >=75m apart), 2-3 Instagram
  posts/week with Tue/Fri sparse humor & Western WA local reminder guardrails,
  and GBP Google Drive drops.
---

# Social Analytics & Smart v3 Cadence (Priya Nair)

## 1. Automated Systemd Schedule (Pacific Time — Zero Auto-Publishing)
- **Prioritized WA RSS Gather & Editorial Council (`social-rss-gather.timer`, 2× Daily: 8:00 AM PT & 3:30 PM PT):**
  - Polls Priority 1 + Priority 2 WA Real Estate & Mortgage Rate RSS feeds (Priority 3 overflows only if < 5 fresh items).
  - Editorial Council decides which stories belong on X/Twitter (text vs visual) and/or Instagram (visual-first), respecting IG's 2–3/week budget (exceeded ONLY when `importance_score >= 9.0`).
  - Multiple X tweets drafted in the same cycle are automatically spaced **≥75 minutes apart** to prevent X's author-diversity reach decay.
- **Instagram Cadence & Sparse Reminder Guard (`social-ig-cadence-check.timer`, Tue & Fri 11:00 AM PT):**
  - Checks rolling 7-day Instagram count (`count_recent_instagram_posts(7)`).
  - If already at target (≥2 on Tue / ≥3 on Fri) -> stays completely quiet.
  - If below target -> first tries an unused vetted WA RSS story; if none remain and ≥5 days have passed since the last reminder post -> creates 1 sparse **Realtor/Buyer/Seller Humor** or **Western Washington Local Update** Instagram post.

## 2. Episodic Feedback Memory & Human Approval Gate
- Every draft enters `PENDING_APPROVAL` with Audrey's Fact-Check verdict and cited RSS URLs.
- Owner approvals, edits, and rejection reasons persist in `social_feedback_memory` and guide every future Editorial Council run.
