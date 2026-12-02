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

### 1. Per-Agent Execution Review (Audrey Chen — `auditor`)
Inspect `agent_system.db` (`request_flows`, `ha_health_logs`, `tax_audit_reports`, `social_posts`, `social_feedback_memory`, `audit_logs`) for the last 24 hours and evaluate **every active agent's executions**:
- **What went well:** High-scoring outputs, clean tool usage, zero-error runs, and approved social angles.
- **What could be improved:** Noisy `DEGRADED` loops, redundant runs, `0 contacts` CRM drops, stalled `REVISION_REQUESTED` social posts, or rule violations.

### 2. Deduplicate & Compact Vector DB (`agent_memory.db` — Audrey Chen)
- Rotate a nightly backup (`agent_memory.db.bak_nightly`) before mutating.
- Deduplicate repeated rows in `social_feedback_memory`.
- Prune empty/stale `past_resolution` snapshots (`> 350` chars or older than 7 days) and duplicate vectors, while **never deleting** `operational_rule`, `policy`, or `domain_knowledge`.

### 3. Reinforce Wins & Create Improvement Plans (Elena Vance — `trainer`)
Elena receives Audrey's per-agent findings (`what_went_well` + `what_could_improve`) and:
- **Reinforces what went well:** Stores concise `REINFORCE:` rules in `agent_memory.db` (`domain_knowledge`) so winning behaviors persist.
- **Creates improvement plans:** Turns each gap into a concrete `IMPROVE:` rule (`<= 240` chars) in `agent_memory.db` (`operational_rule`) and `agent_lessons` in `agent_system.db`, updating skills when needed.
- **Self-improves over time:** Evaluates whether past trainings prevented repeat mistakes and refines `trainer` meta-learnings accordingly.

### 4. Log Quality Team Telemetry
- Record the completed run in `request_flows` (`source="dream_loop"`, `agents_involved=["Audrey Chen", "Elena Vance"]`) with counts of agents evaluated, vectors pruned, wins reinforced, and improvement plans created.
