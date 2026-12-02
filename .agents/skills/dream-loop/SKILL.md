---
name: dream-loop
description: Nightly memory consolidation, daily agent performance audit, vector DB compaction (agent_memory.db), and preventative per-agent training loop assigned to Audrey Chen (Auditor). Runs every night to keep future request context windows small without losing any learning.
---

# Dream Loop — Nightly Auditor Memory Consolidation & Training Skill

**Quality Team Owners:**
- **Audrey Chen (`auditor` — Quality Assurance & Compliance Auditor):** Runs the Dream Loop audit & lossless `agent_memory.db` compaction every night at **02:30 AM America/Los_Angeles**.
- **Elena Vance (`trainer` — Agent Learning & Skill Trainer):** Receives Audrey's Dream Loop outcome, updates each agent's learnings (`agent_memory.db`, `agent_lessons`) and skill guidelines, and continuously self-improves her own training rules based on whether agents stop repeating mistakes.

## Purpose
During the day, specialists accumulate `request_flows`, `ha_health_logs`, `tax_audit_reports`, `social_feedback_memory`, `audit_logs`, and `past_resolution` vector entries. Left unchecked, these bloat `agent_memory.db` with stale snapshots and duplicates while leaving critical owner feedback un-synced. The **Dream Loop** consolidates the day's learnings every night so future requests stay fast, lean, and accurate with **zero learning lost**.

## 5-Step Nightly Protocol

### 1. Audit Last 24 Hours of Agent Activity
Inspect `agent_system.db` across:
- `request_flows`: Check success/failure counts, latency, `0 contacts` CRM drops, and repeated noisy loops.
- `ha_health_logs`: Flag persistent `DEGRADED` loops on expected-off devices (TVs, Xbox, idle cameras).
- `tax_audit_reports` & `processed_email_bills`: Check audit pass rate, duplicate/unsettled flags, and redundant runs.
- `social_posts` & `social_feedback_memory`: Flag stalled `REVISION_REQUESTED` posts, new owner revision notes, and winning post archetypes.
- `audit_logs`: Flag any quality score drops, missing capabilities, or rule violations.

### 2. Deduplicate & Sync Feedback Memory
- Deduplicate repeated rows in `social_feedback_memory` (keeping the earliest canonical record per `(post_id, feedback_type, reason_tag, lesson)`).
- Ensure every unique `social_feedback_memory` lesson (both `revision` rules and `approval_win` patterns) is distilled and stored in `agent_memory.db` (`operational_rule`).

### 3. Compact Vector DB (`agent_memory.db`) Without Losing Learning
- Rotate a nightly backup (`agent_memory.db.bak_nightly`) before mutating.
- Remove:
  - Empty or unanswered `past_resolution` entries.
  - Stale point-in-time `past_resolution` snapshots older than 7 days or longer than 350 chars.
  - Exact or near-duplicate memories.
- **Never delete** `operational_rule`, `policy`, or `domain_knowledge` entries unless merging two overlapping rules into one lossless, more concise rule.

### 4. Generate Per-Agent Trainings
For any agent that showed a recurring issue or received owner feedback in the last 24h:
- Distill a concise (`<= 280` chars), actionable rule.
- Store it in `agent_memory.db` (`category="operational_rule"`, `metadata={"source": "dream_loop"}`) for semantic recall.
- Insert it into `agent_lessons` in `agent_system.db` (deduplicated) so `subagent_runtime.py` injects it into the specialist's system prompt.

### 5. Log Dream Loop Telemetry
- Record the completed run in `request_flows` (`source="dream_loop"`, `agents_involved=["Audrey Chen"]`) with counts of flows audited, memories pruned, trainings added, and current `agent_memory.db` size.
