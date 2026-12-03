---
name: wa-real-estate-market-intel
description: >-
  Prioritized Washington State, King, Pierce, Thurston, Snohomish & Daily Mortgage
  Rate RSS Content Gatherer playbook for Devon Brooks (social_scout). Enforces
  strict publication-date parsing, hard freshness TTLs, county tagging, full-text
  ingestion, and URL/title deduplication as the sole source of market updates.
---

# Devon Brooks v3 — Prioritized WA Real Estate RSS Content Gatherer

## 1. Prioritized Vetted WA RSS Registry (`social_rss_feeds`)
Market updates come **EXCLUSIVELY** from verified RSS feeds covering Washington State, King, Pierce, Thurston, Snohomish counties, and daily mortgage rates (no unvetted web scraping or random SEO blogs):
- **Priority 1 (Core Official WA RE & Daily Rates — Polled Every Cycle):**
  - NWMLS (`nwmls.com/feed/`, 35d TTL for monthly snapshots)
  - The Seattle Times Real Estate (`seattletimes.com/business/real-estate/feed/`, 7d TTL)
  - Seattle King County REALTORS® (`nwrealtor.com/feed/`, 7d TTL)
  - Tacoma-Pierce County REALTORS® (`tpcar.org/feed/`, 14d TTL)
  - Mortgage News Daily Rates & News (`mortgagenewsdaily.com/rss/rates`, `/rss/news`, **48h TTL**)
  - UW Runstad WA Center for Real Estate Research (`wcrer.be.uw.edu/feed/`, 35d TTL)
  - The Urbanist (`theurbanist.org/feed/`, 7d TTL, housing/transit filter)
- **Priority 2 (County Real Estate & WA Policy — Polled Every Cycle, Capped 2–3/Feed):**
  - Washington State Standard, The Everett Herald (Snohomish), Tacoma News Tribune RE (Pierce), The JOLT News (Thurston), The Olympian RE (Thurston), Puget Sound Business Journal RE, South Sound Business (Pierce & Thurston), Sound Transit Blog, Zillow Research, Calculated Risk.
- **Priority 3 (Overflow Market Feeds — Polled ONLY if P1+P2 yield < 5 fresh items):**
  - HousingWire, Cascade PBS, Sightline Institute, Gig Harbor Now, Bellevue Reporter, Kent Reporter, My Edmonds News.
- **Western WA Lifestyle Pool (`western_wa_lifestyle` — NEVER mixed into market updates):**
  - KING 5 Local, Seattle Met, South Sound Magazine, FOX 13 Seattle — polled ONLY when drafting a sparse Western WA Local Update Instagram reminder post.

## 2. Hard Freshness & Vetting Rules
1. Parse exact RFC-2822 / ISO-8601 `published_at`. Reject any undated or future-broken item immediately.
2. Enforce hard TTL: **≤48 hours** for mortgage rates, **≤7 days** for WA/county news, **≤35 days** ONLY for official monthly/quarterly reports (must cite exact report month).
3. Enrich full readable text for at most 12 highest-priority new items/run; mark `content_completeness` (`full`, `rss_body`, or `snippet_only`) so Maya never extrapolates past paywalls.
4. Deduplicate via canonical URL + normalized title hash in `social_rss_items`.
