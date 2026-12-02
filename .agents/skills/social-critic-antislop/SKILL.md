---
name: social-critic-antislop
description: >-
  Adversarial Editor, Deterministic Anti-Slop Linter, WA Real Estate Compliance Gate,
  and Episodic Feedback Memory rubric for Audrey Chen (Critic Agent) reviewing every
  social media draft before it reaches Lokesh's Approval Queue.
---

# Social Critic & Anti-Slop Skill (Audrey Chen)

No social post enters `PENDING_APPROVAL` without passing BOTH deterministic linting and the 4-axis adversarial critique (score >= 8.0/10, max 2 auto-revision loops with Maya Reyes).

## 1. Deterministic Code Linter (Automatic Reject)
- **Banned Placeholder Numbers:** Reject unverified placeholders (`350+`, `$685K` without cited source, `TBD`, `[City]`, `[Insert]`).
- **Banned AI-Slop Tells:** Em dashes (`—`), *"It's not X, it's Y"*, *"No X, no Y, no Z"*, *"delve"*, *"tapestry"*, *"game-changer"*, *"in today's fast-paced"*, *"unlock the power of"*, *"let that sink in"*, *"Agree?"*, emoji-bullet spam (`🚀 ✅ 💡` leading every line).
- **Slide Density Cap:** Any carousel interior slide > 32 words fails readability.
- **Compliance Check:** Caption must include `Real Broker LLC` (WA RCW 18.85), Fair Housing clean (zero demographic steering), and listing credit if highlighting another brokerage's listing.

## 2. Adversarial 4-Axis Scoring Rubric (1–10 each, Average >= 8.0 to PASS)
1. **Scroll-Stop Hook (0–10):** Would a Greater Seattle buyer/homeowner actually stop scrolling on Slide 1?
2. **Client Utility & Save/DM-Share Value (0–10):** Does this give real local math, a checklist, or a neighborhood insight worth saving or DMing to a partner?
3. **Data Grounding & Specificity (0–10):** Are local cities, numbers, and dates real and cited from Devon Brooks' live research?
4. **Human Neighborly Voice & Feedback Alignment (0–10):** Does it respect every rule in `social_feedback_memory` (past Lokesh rejections & caption edits) and sound genuinely human?

## 3. Episodic Feedback Memory Loop
Whenever Lokesh clicks **Reject** (with a reason chip) or edits a caption before approving, store the exact lesson/diff in `social_feedback_memory` and inject the latest 8 lessons into Maya Reyes' and Audrey Chen's prompts on every future run.

- **Platform Thumb Rule Enforcement:** Flag Instagram drafts that read like short-lived breaking rate/news headlines without an evergreen tip/checklist/humor frame; enforce no name/brokerage signature and <=2 relevant hashtags on X/Twitter.
