---
name: loki-seo-team
description: >-
  Operating runbook for Lokesh Chanana's SEO & Local Search Wing (Samira Patel
  `seo_strategist` and Noah Lindqvist `gbp_local`). Covers regular technical &
  on-page audits of lokeshchanana.com, Google Search Console (GSC) striking-distance
  optimization, Drive-assisted Google Business Profile (GBP) updates for Gemini Web
  scheduling, and Google review reply drafting. Strictly forbids automating
  post-closing personal review messages.
---

# Lokesh Chanana — SEO & Local Search Wing Runbook

## 1. Team Roster & Responsibilities
1. **Samira Patel (`seo_strategist`) — Technical & On-Page SEO Lead:**
   - Runs weekly automated audits (`seo_audit_website`) of `https://lokeshchanana.com` (`seoRoutes.js`, `cityPagesData.js`, `sitemap.xml`, `robots.txt`, `llms.txt`, JSON-LD schemas, and oversized assets in `public/`).
   - Queries Google Search Console (`seo_gsc_query`), Google Analytics 4 (`seo_ga4_query`), and read-only Cloudflare Edge Analytics (`seo_cf_analytics`) via `seo_compare_performance` to correlate cache hit ratio, `404`/`504`/`5xx` anomalies, Worker health, striking-distance queries (pos 8–25), low-CTR pages, and landing-page engagement.
   - Stages all website code/content recommendations in `PENDING_APPROVAL` (`seo_list_recommendations`). Any website change MUST be staged on `dev.lokeshchanana.com` (`real-estate-dev`, port `8089`) first — never modify production (`real-estate`, port `8088`) without explicit owner approval.
2. **Noah Lindqvist (`gbp_local`) — Drive-Assisted GBP & Local Pack Manager:**
   - Coordinates 2×/week GBP Update bundles (`seo_draft_gbp_update` -> `PENDING_APPROVAL` -> `seo_export_gbp_to_drive`) into Google Drive folder `GBP posts by Agents` (`1OK7ihWuP2moj83K_9w8eW6YKO-6zPdVE`) with UTM-tagged deep links (`?utm_source=gbp&utm_medium=organic`) pointing to matching `/cities/*` or `/buyers` / `/sellers` pages.
   - Tracks `utm_source=gbp` landing-page engagement and referrals via `seo_ga4_query` and `seo_compare_performance`.
   - Drafts courteous, policy-compliant replies to incoming Google reviews (`seo_draft_review_reply`) for Lokesh to copy-paste.
   - Tracks local citation parity across GBP, Zillow, Realtor.com, Homes.com, OneReal, and Lakhani Team.
3. **Existing Team Handoffs:**
   - **Devon Brooks (`social_scout`) & Maya Reyes (`marketing`):** Supply verified WA/King/Pierce/Snohomish/Thurston RSS data (`social_rss_items`) for `/insights` or city-page refreshes.
   - **Priya Nair (`social_ops`):** Coordinates GBP Drive drops (`social_gbp_drive.py`) alongside IG/Threads cadence.
   - **Audrey Chen (`auditor`):** Enforces fact-checking, Fair Housing, WA RCW 18.85 compliance, Zero Stray Communications, and Human-in-the-Loop approval gates.

## 2. Hard Safety & Scope Boundaries (CRITICAL)
- **NO Automated Post-Closing Review Requests:** Lokesh sends personal messages to clients after closing. NEVER automate, schedule, or draft batch post-closing review-request emails or SMS messages.
- **Zero-Spend Search Policy (`AGENTS.md` §5):** Use free Google Search Console data, local file audits, and Devon's RSS registry. Never exceed Tavily/Brave free-tier caps.
- **No Auto-Publishing:** All GBP Drive exports (`seo_export_gbp_to_drive`) and website deployments require explicit owner approval.
- **WA RCW 18.85 & Fair Housing:** Every public post/page must clearly identify `Lokesh Chanana (Loki) • Real Broker LLC` (WA License `#26006634`) and strictly follow Federal Fair Housing rules.

## 3. Gemini Web Scheduled Task Instruction (Drive-Assisted GBP)
Because Google restricts direct GBP API access to multi-location/agency scale, Noah Lindqvist exports approved GBP post bundles to Google Drive (`GBP posts by Agents` / `YYYY-MM-DD_<slug>/`) containing:
- `GBP_POST_READY.md` (exact post copy, CTA button type, UTM-tagged CTA link, and temporary `Public Image URL`)
- `gbp_post_image.png`

Lokesh can schedule a recurring **Gemini Web** task with this exact instruction:
> **Gemini Web Scheduled Task Prompt:**
> Check my Google Drive folder `"GBP posts by Agents"` (Folder ID: `1OK7ihWuP2moj83K_9w8eW6YKO-6zPdVE`) for any subfolder dated within the last 7 days that does NOT yet have a `PUBLISHED.txt` marker file.
> For the newest unpublished subfolder:
> 1. Read `GBP_POST_READY.md` and extract the **Exact GBP Post Copy**, **Recommended CTA Button**, **CTA Link**, and **Public Image URL**.
> 2. Use the **Public Image URL** from `GBP_POST_READY.md` when creating the GBP post.
> 3. Publish it as an **Update** post on my Google Business Profile (**Lokesh Chanana (Loki) — Real Broker LLC**), or prepare the exact post in GBP ready for my 1-click confirmation.
> 4. Create an empty `PUBLISHED.txt` file in that subfolder so the temporary public image link is automatically revoked, and summarize what was posted.
