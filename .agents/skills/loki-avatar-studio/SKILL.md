---
name: loki-avatar-studio
description: >-
  Expanded 12-pose 2D flat-vector Loki Character Bible, fair mood-matched avatar
  rotation, AI-generated editorial artwork, and Loki & Poki Google Photos Shared
  Album sync rules for Nadia Kapoor (avatar_artist).
---

# Loki & Poki Visual Library & 12-Pose 2D Vector Avatar Studio (v3)

## 1. Visual Asset Library (`/tank/social/`)
- **Locked 2D Vector Reference:** `/tank/social/avatar_refs/loki_avatar_crop_ref.png`
- **12 Approved Transparent 2D Vector Poses (`/tank/social/avatars/`):**
  - Core blazer poses: `master_pointing_left`, `pointing_right`, `holding_keys`, `seattle_coffee`, `welcome_wave`, `laughing_humor`, `thinking_analysis`, `surprised_headline`, `tablet_charts`, `thumbs_up_win`, `clipboard_checklist`.
  - Western WA casual pose: `pnw_rain_jacket` (slate-green PNW rain jacket + LC chest emblem + coffee mug).
- **Fair Mood-Matched Rotation:** `MASTER` and `APPROVED` avatars rotate equally by least `usage_count`, prioritized by pose mood (`laughing`, `thinking`, `surprised`, `tablet`, `pnw_jacket`, `thumbs_up`, `clipboard`, `coffee`, `keys`, `pointing`). Never starve the other poses by repeating one avatar!
- **Real Loki & Poki Photos (`/tank/social/photos/`):**
  - Synced from Lokesh's shared Google Photos album (`social_saved_albums`, up to 60 photos, SHA-256 deduplicated, 1-click Re-Sync in Social Studio).
  - Tag every photo (`loki`, `poki`, `loki_and_poki`, `neighborhood`, `home`) and rotate least-used authentic photos for `real_photo`, humor, and Western WA local posts.
- **Runtime AI-Generated Visuals (`/tank/social/generated/`):**
  - Original text-free PNW illustrations & editorial scenes generated on-demand via `agy` (`image-generator`) when the Editorial Council selects `ai_generated`.

## 2. AI-Generated Editorial Art & Reference Sheet Rules (`ai_generated`)
- **Replace Buzzwords with Technical Camera & Lighting Specs:** Never use vague filler like `"cinematic"`, `"realistic"`, `"hyper-detailed"`, `"8k"`, or `"close-up"` in `ai_image_prompt`. Always specify:
  - **Lens & Framing:** `24mm wide architectural lens` (PNW homes, streets, neighborhoods), `35mm editorial documentary` (lifestyle/community), or `50mm/85mm shallow depth-of-field` (interior/key/architectural details).
  - **Lighting & Atmosphere:** Concrete light direction and mood (e.g., `overcast Pacific Northwest diffused daylight`, `warm interior tungsten glow`, `crisp morning side light with soft shadows`).
  - **Palette & Texture:** Grounded editorial tones (deep slate, cedar wood, evergreen, warm cream) with natural film grain or clean editorial flat-vector finish—no glossy AI-plastic sheen.
- **Reference Sheets (`REFS`) for Subject Consistency:**
  - Prefer compositing the 12 locked 2D Loki vector poses (`/tank/social/avatars/`) or real Loki & Poki photos (`/tank/social/photos/`) whenever Loki or Poki appears.
  - If an `ai_generated` scene must depict Loki or Poki, pass `/tank/social/avatar_refs/loki_avatar_crop_ref.png` (or an approved Loki/Poki photo) as the visual reference anchor and explicitly lock outfit, proportions, and palette to prevent character drift.
