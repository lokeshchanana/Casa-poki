"""
Dream Loop — Nightly Quality Team Consolidation:
1. Audrey Chen (auditor): audits every agent's executions (what went well vs. what
   could be improved) and compacts agent_memory.db without losing learning.
2. Elena Vance (trainer): reinforces what went well, creates improvement plans for
   what needs fixing, and self-improves her own training effectiveness over time.

Skill: `.agents/skills/dream-loop/SKILL.md`
"""

import json
import logging
import os
import re
import shutil
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from llm_gateway import call_llm_chat
from state_store import DB_PATH, OFFICE_PERSONAS, log_request_flow, upsert_action_task
import vector_memory

logger = logging.getLogger("dream_loop")

LOCAL_TZ = ZoneInfo("America/Los_Angeles")
MAX_DREAM_LESSONS_PER_AGENT = 6
MAX_DREAM_MEMORIES_PER_AGENT = 8
NEAR_DUP_THRESHOLD = 0.68

_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "over",
    "when", "while", "your", "their", "have", "been", "were", "will",
    "improve", "reinforce", "continue", "ensure", "always", "across",
})


def _normalize_tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 2 and w not in _STOPWORDS}


def _is_near_duplicate(a: str, b: str, threshold: float = NEAR_DUP_THRESHOLD) -> bool:
    """Deterministic near-duplicate check combining token Jaccard and SequenceMatcher."""
    na = (a or "").strip().lower()
    nb = (b or "").strip().lower()
    if not na or not nb:
        return False
    if na == nb:
        return True
    ta = _normalize_tokens(na)
    tb = _normalize_tokens(nb)
    if ta and tb:
        jaccard = len(ta & tb) / len(ta | tb)
        if jaccard >= threshold:
            return True
    return SequenceMatcher(None, na, nb).ratio() >= max(threshold, 0.78)


def _is_dream_memory_content(content: str) -> bool:
    stripped = (content or "").strip().upper()
    return stripped.startswith("IMPROVE:") or stripped.startswith("REINFORCE:")

_AGENT_ID_ALIASES: Dict[str, str] = {
    "hannah reed": "homeassistant",
    "audrey chen": "auditor",
    "elena vance": "trainer",
    "miles miller": "intake",
    "silas drake": "mailman",
    "fiona banks": "finance",
    "victor sterling": "tax_auditor",
    "ian torres": "it",
    "maya lin": "marketing",
    "chloe park": "content_producer",
    "priya nair": "social_ops",
    "devon brooks": "social_scout",
    "carter reed": "cma",
    "nadia kapoor": "avatar_artist",
    "samira patel": "seo_strategist",
    "noah lindqvist": "gbp_local",
    "mateo cruz": "innovation_scout",
    "marcus vance": "manager",
}


def _normalize_agent_id(raw_id: str) -> str:
    cleaned = (raw_id or "").strip()
    return _AGENT_ID_ALIASES.get(cleaned.lower(), cleaned)


def seconds_until_next_run(target_hour: int = 2, target_minute: int = 30) -> float:
    """Returns seconds until the next 02:30 AM America/Los_Angeles occurrence."""
    now_local = datetime.now(LOCAL_TZ)
    next_run = now_local.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0)
    if next_run <= now_local:
        next_run += timedelta(days=1)
    return max(60.0, (next_run - now_local).total_seconds())


def _backup_databases() -> None:
    """Rotates a nightly backup of agent_memory.db before compaction."""
    vec_path = vector_memory.VECTOR_DB_PATH
    if os.path.exists(vec_path):
        shutil.copy2(vec_path, vec_path + ".bak_nightly")


def _parse_json_array(raw: str) -> List[Dict[str, Any]]:
    text = (raw or "").strip()
    if "```" in text:
        parts = text.split("```")
        text = parts[1].lstrip("json").strip() if len(parts) > 1 else text
    parsed = json.loads(text)
    return [x for x in parsed if isinstance(x, dict)] if isinstance(parsed, list) else []


def _collect_daily_audit(hours_back: int = 24) -> Dict[str, Any]:
    """Collects per-agent execution summaries and anomalies over the last N hours."""
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours_back)).strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        flow_rows = conn.execute(
            """
            SELECT source, status, agents_involved, result_summary, duration_ms
            FROM request_flows
            WHERE created_at >= ? AND source != 'dream_loop'
            ORDER BY created_at DESC
            LIMIT 250
            """,
            (cutoff,),
        ).fetchall()

        per_agent: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"runs": 0, "statuses": defaultdict(int), "sample_outcomes": []}
        )
        for r in flow_rows:
            try:
                agents = json.loads(r["agents_involved"] or "[]")
            except Exception:
                agents = []
            for ag in agents or [r["source"]]:
                entry = per_agent[ag]
                entry["runs"] += 1
                entry["statuses"][r["status"] or "unknown"] += 1
                summary = (r["result_summary"] or "").strip()
                if summary and len(entry["sample_outcomes"]) < 3 and summary not in entry["sample_outcomes"]:
                    entry["sample_outcomes"].append(summary[:180])

        per_agent_clean = {
            ag: {
                "runs": data["runs"],
                "statuses": dict(data["statuses"]),
                "sample_outcomes": data["sample_outcomes"],
            }
            for ag, data in per_agent.items()
        }

        ha_degraded = conn.execute(
            "SELECT COUNT(*) FROM ha_health_logs WHERE created_at >= ? AND status='DEGRADED'",
            (cutoff,),
        ).fetchone()[0]
        stalled_revisions = [
            dict(r)
            for r in conn.execute(
                "SELECT id, platform, title, substr(revision_notes, 1, 180) as notes FROM social_posts WHERE status='REVISION_REQUESTED'"
            ).fetchall()
        ]
        audit_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT routed_agent, audit_status, quality_score, substr(findings, 1, 180) as findings FROM audit_logs WHERE created_at >= ? ORDER BY created_at DESC LIMIT 20",
                (cutoff,),
            ).fetchall()
        ]
        new_feedback = [
            dict(r)
            for r in conn.execute(
                "SELECT post_id, feedback_type, reason_tag, substr(lesson, 1, 180) as lesson, platform FROM social_feedback_memory WHERE created_at >= ?",
                (cutoff,),
            ).fetchall()
        ]

        audit_latest_at = conn.execute("SELECT MAX(created_at) FROM audit_logs").fetchone()[0]
        audit_logs_stale = len(audit_rows) == 0

        return {
            "cutoff_utc": cutoff,
            "per_agent_executions": per_agent_clean,
            "ha_degraded_count": ha_degraded,
            "stalled_revisions": stalled_revisions,
            "audit_logs": audit_rows,
            "audit_logs_latest_at": audit_latest_at,
            "audit_logs_stale": audit_logs_stale,
            "social_feedback": new_feedback,
        }
    finally:
        conn.close()


def _deduplicate_feedback_and_compact_vectors() -> Dict[str, int]:
    """
    Deduplicates social_feedback_memory, prunes stale/exact-dup and near-dup
    dream_loop memories (capped at MAX_DREAM_MEMORIES_PER_AGENT per agent),
    and prunes near-dup/excess dream_loop lessons (capped at
    MAX_DREAM_LESSONS_PER_AGENT per agent). Never deletes non-dream_loop
    lessons or permanent memories.
    """
    sconn = sqlite3.connect(DB_PATH, timeout=30.0)
    sconn.row_factory = sqlite3.Row
    deduped_fb = 0
    pruned_lessons = 0
    try:
        with sconn:
            cur = sconn.execute(
                """
                DELETE FROM social_feedback_memory
                WHERE id NOT IN (
                    SELECT MIN(id) FROM social_feedback_memory
                    GROUP BY post_id, feedback_type, reason_tag, lesson
                )
                """
            )
            deduped_fb = cur.rowcount or 0

            # Deduplicate and cap ONLY source='dream_loop' lessons per agent (newest kept)
            lesson_rows = sconn.execute(
                """
                SELECT id, agent_name, rule FROM agent_lessons
                WHERE source = 'dream_loop'
                ORDER BY id DESC
                """
            ).fetchall()
            kept_lessons_by_agent: Dict[str, List[str]] = defaultdict(list)
            drop_lesson_ids: List[int] = []
            for r in lesson_rows:
                ag = _normalize_agent_id(r["agent_name"])
                rule = r["rule"] or ""
                kept = kept_lessons_by_agent[ag]
                if len(kept) >= MAX_DREAM_LESSONS_PER_AGENT or any(
                    _is_near_duplicate(rule, prev) for prev in kept
                ):
                    drop_lesson_ids.append(r["id"])
                else:
                    kept.append(rule)
            if drop_lesson_ids:
                ph = ",".join("?" for _ in drop_lesson_ids)
                sconn.execute(f"DELETE FROM agent_lessons WHERE id IN ({ph})", drop_lesson_ids)
                pruned_lessons = len(drop_lesson_ids)
    finally:
        sconn.close()

    vconn = vector_memory.get_db_connection()
    pruned = 0
    try:
        stale_rows = vconn.execute(
            """
            SELECT id FROM agent_memories
            WHERE (
                category = 'past_resolution'
                AND (
                    length(content) > 350
                    OR content LIKE '%Resolution for '''':%'
                    OR created_at < datetime('now', '-7 days')
                )
            )
            OR id NOT IN (
                SELECT MIN(id) FROM agent_memories GROUP BY agent_id, category, content
            )
            """
        ).fetchall()
        stale_ids = {r[0] for r in stale_rows}

        # Deduplicate and cap ONLY IMPROVE:/REINFORCE: dream_loop memories per agent (newest kept)
        dream_mem_rows = vconn.execute(
            """
            SELECT id, agent_id, content FROM agent_memories
            WHERE category IN ('operational_rule', 'domain_knowledge')
            ORDER BY id DESC
            """
        ).fetchall()
        kept_mems_by_agent: Dict[str, List[str]] = defaultdict(list)
        for mid, agent_id, content in dream_mem_rows:
            if mid in stale_ids or not _is_dream_memory_content(content):
                continue
            ag = _normalize_agent_id(agent_id)
            kept = kept_mems_by_agent[ag]
            if len(kept) >= MAX_DREAM_MEMORIES_PER_AGENT or any(
                _is_near_duplicate(content, prev) for prev in kept
            ):
                stale_ids.add(mid)
            else:
                kept.append(content)

        if stale_ids:
            drop_ids = list(stale_ids)
            with vconn:
                ph = ",".join("?" for _ in drop_ids)
                vconn.execute(f"DELETE FROM agent_vectors WHERE memory_id IN ({ph})", drop_ids)
                vconn.execute(f"DELETE FROM agent_memories WHERE id IN ({ph})", drop_ids)
            pruned = len(drop_ids)
    finally:
        vconn.close()

    return {
        "deduped_feedback": deduped_fb,
        "pruned_vectors": pruned,
        "pruned_lessons": pruned_lessons,
    }


async def _auditor_evaluate_executions(audit: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    Step 1 (Audrey Chen — auditor): Reviews each active agent's executions
    and identifies what went well and what could be improved.
    """
    if not audit["per_agent_executions"] and not audit["social_feedback"] and not audit["stalled_revisions"]:
        return []

    prompt = (
        "You are Audrey Chen, Quality Assurance & Compliance Auditor running the nightly Dream Loop.\n"
        "Review each active agent's executions from the last 24h and determine:\n"
        "1) what_went_well (strengths/wins to reinforce)\n"
        "2) what_could_improve (mistakes, noisy loops, missed links, or stalled work; empty string if none).\n"
        "Valid agent_id values: homeassistant, tax_auditor, mailman, intake, marketing, "
        "content_producer, social_ops, social_scout, cma, avatar_artist, finance, it, "
        "seo_strategist, gbp_local.\n"
        'Output ONLY a JSON array: [{"agent_id":"...","what_went_well":"...","what_could_improve":"..."}]\n\n'
        f"24h Telemetry:\n{json.dumps(audit, default=str)[:3500]}"
    )
    try:
        res = await call_llm_chat(
            messages=[{"role": "user", "content": prompt}],
            model_tier="fast",
            task_id=f"dream_audit_{int(time.time())}",
            agent_name="auditor",
        )
        return [
            {
                "agent_id": _normalize_agent_id(str(item["agent_id"])),
                "what_went_well": str(item.get("what_went_well") or "").strip(),
                "what_could_improve": str(item.get("what_could_improve") or "").strip(),
            }
            for item in _parse_json_array(res.get("content") or "")
            if item.get("agent_id")
        ]
    except Exception as exc:
        logger.warning(f"Dream Loop Auditor evaluation skipped: {exc}")
        return []


async def _trainer_reinforce_and_plan(evaluations: List[Dict[str, str]]) -> Dict[str, List[Dict[str, str]]]:
    """
    Step 2 (Elena Vance — trainer): Receives Audrey's per-agent findings,
    reinforces good behaviors, creates concrete improvement plans for gaps,
    and updates her own trainer meta-learnings when needed.
    """
    if not evaluations:
        return {"reinforcements": [], "improvement_plans": []}

    trainer_meta = vector_memory.query_memories(
        query="how to reinforce good agent behavior and write effective improvement plans",
        agent_id="trainer",
        top_k=3,
    )
    meta_str = "\n".join(f"- {m['content']}" for m in trainer_meta) if trainer_meta else "None yet."

    prompt = (
        "You are Elena Vance, Agent Learning & Skill Trainer (Quality Team with Audrey Chen).\n"
        "Using your past meta-learnings:\n"
        f"{meta_str}\n\n"
        "Review Audrey's per-agent execution findings below and output ONLY a JSON object with:\n"
        '1) "reinforcements": up to 3 concise rules (<=220 chars) reinforcing what went well '
        '[{"agent_id":"...","rule":"REINFORCE: ..."}]\n'
        '2) "improvement_plans": up to 4 concise action plans (<=240 chars) fixing what could improve '
        '(may include agent_id="trainer" to improve your own training craft if a lesson was ignored) '
        '[{"agent_id":"...","plan":"IMPROVE: ..."}]\n\n'
        f"Audrey's Findings:\n{json.dumps(evaluations, default=str)[:3200]}"
    )
    try:
        res = await call_llm_chat(
            messages=[{"role": "user", "content": prompt}],
            model_tier="fast",
            task_id=f"dream_train_{int(time.time())}",
            agent_name="trainer",
        )
        text = (res.get("content") or "").strip()
        if "```" in text:
            parts = text.split("```")
            text = parts[1].lstrip("json").strip() if len(parts) > 1 else text
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            return {"reinforcements": [], "improvement_plans": []}
        reinf = [
            {"agent_id": _normalize_agent_id(str(x["agent_id"])), "rule": str(x["rule"]).strip()[:240]}
            for x in (parsed.get("reinforcements") or [])
            if isinstance(x, dict) and x.get("agent_id") and x.get("rule")
        ][:3]
        plans = [
            {"agent_id": _normalize_agent_id(str(x["agent_id"])), "plan": str(x["plan"]).strip()[:260]}
            for x in (parsed.get("improvement_plans") or [])
            if isinstance(x, dict) and x.get("agent_id") and x.get("plan")
        ][:4]
        return {"reinforcements": reinf, "improvement_plans": plans}
    except Exception as exc:
        logger.warning(f"Dream Loop Trainer synthesis skipped: {exc}")
        return {"reinforcements": [], "improvement_plans": []}


def _persist_trainer_outcomes(outcomes: Dict[str, List[Dict[str, str]]]) -> Dict[str, int]:
    """Stores non-duplicate reinforcements and improvement plans in vector DB & agent_lessons."""
    reinforcements = outcomes.get("reinforcements") or []
    plans = outcomes.get("improvement_plans") or []
    if not reinforcements and not plans:
        return {"reinforced": 0, "plans_added": 0}

    sconn = sqlite3.connect(DB_PATH, timeout=30.0)
    sconn.row_factory = sqlite3.Row
    reinforced = 0
    plans_added = 0
    try:
        existing_lessons_by_agent: Dict[str, List[str]] = defaultdict(list)
        for r in sconn.execute("SELECT agent_name, rule FROM agent_lessons").fetchall():
            existing_lessons_by_agent[_normalize_agent_id(r["agent_name"])].append(r["rule"] or "")

        existing_vecs_by_agent: Dict[str, List[str]] = defaultdict(list)
        vconn = vector_memory.get_db_connection()
        try:
            for ag_id, content in vconn.execute("SELECT agent_id, content FROM agent_memories").fetchall():
                existing_vecs_by_agent[_normalize_agent_id(ag_id)].append(content or "")
        finally:
            vconn.close()

        with sconn:
            for item in reinforcements:
                ag, rule = _normalize_agent_id(item["agent_id"]), item["rule"]
                if not any(_is_near_duplicate(rule, prev) for prev in existing_vecs_by_agent[ag]):
                    vector_memory.store_memory(
                        agent_id=ag,
                        content=rule,
                        category="domain_knowledge",
                        metadata={"source": "dream_loop_reinforcement"},
                    )
                    existing_vecs_by_agent[ag].append(rule)
                    reinforced += 1

            for item in plans:
                ag, plan = _normalize_agent_id(item["agent_id"]), item["plan"]
                if not any(_is_near_duplicate(plan, prev) for prev in existing_vecs_by_agent[ag]):
                    vector_memory.store_memory(
                        agent_id=ag,
                        content=plan,
                        category="operational_rule",
                        metadata={"source": "dream_loop_improvement_plan"},
                    )
                    existing_vecs_by_agent[ag].append(plan)
                    plans_added += 1
                if not any(_is_near_duplicate(plan, prev) for prev in existing_lessons_by_agent[ag]):
                    sconn.execute(
                        "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, 'dream_loop', datetime('now'))",
                        (ag, plan),
                    )
                    existing_lessons_by_agent[ag].append(plan)

        return {"reinforced": reinforced, "plans_added": plans_added}
    finally:
        sconn.close()


def _count_permanent_lessons() -> int:
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    try:
        return int(conn.execute("SELECT COUNT(*) FROM agent_lessons WHERE source != 'dream_loop'").fetchone()[0])
    finally:
        conn.close()


def _check_post_run_invariants(perm_lessons_before: int) -> List[str]:
    """Verifies hard bounds after compaction so silent bloat or deletion fails loudly."""
    violations: List[str] = []
    sconn = sqlite3.connect(DB_PATH, timeout=30.0)
    try:
        perm_after = int(sconn.execute("SELECT COUNT(*) FROM agent_lessons WHERE source != 'dream_loop'").fetchone()[0])
        if perm_after < perm_lessons_before:
            violations.append(
                f"permanent_lessons_dropped:{perm_lessons_before}->{perm_after}"
            )
        for ag, cnt in sconn.execute(
            "SELECT agent_name, COUNT(*) FROM agent_lessons WHERE source = 'dream_loop' GROUP BY agent_name"
        ).fetchall():
            if cnt > MAX_DREAM_LESSONS_PER_AGENT:
                violations.append(f"lesson_cap_exceeded:{ag}={cnt}>{MAX_DREAM_LESSONS_PER_AGENT}")
        total_dream_lessons = int(
            sconn.execute("SELECT COUNT(*) FROM agent_lessons WHERE source = 'dream_loop'").fetchone()[0]
        )
        if total_dream_lessons > len(OFFICE_PERSONAS) * MAX_DREAM_LESSONS_PER_AGENT:
            violations.append(f"total_dream_lessons_high:{total_dream_lessons}")
    finally:
        sconn.close()

    vconn = vector_memory.get_db_connection()
    try:
        counts: Dict[str, int] = defaultdict(int)
        for ag_id, content in vconn.execute(
            "SELECT agent_id, content FROM agent_memories WHERE category IN ('operational_rule', 'domain_knowledge')"
        ).fetchall():
            if _is_dream_memory_content(content):
                counts[_normalize_agent_id(ag_id)] += 1
        for ag, cnt in counts.items():
            if cnt > MAX_DREAM_MEMORIES_PER_AGENT:
                violations.append(f"memory_cap_exceeded:{ag}={cnt}>{MAX_DREAM_MEMORIES_PER_AGENT}")
    finally:
        vconn.close()

    return violations


async def run_dream_loop(hours_back: int = 24) -> Dict[str, Any]:
    """Executes the full Quality Team nightly Dream Loop."""
    start_ts = time.time()
    _backup_databases()
    perm_lessons_before = _count_permanent_lessons()
    audit = _collect_daily_audit(hours_back=hours_back)
    cleanup = _deduplicate_feedback_and_compact_vectors()
    evaluations = await _auditor_evaluate_executions(audit)
    trainer_outcomes = await _trainer_reinforce_and_plan(evaluations)
    persisted = _persist_trainer_outcomes(trainer_outcomes)
    stats = vector_memory.get_memory_stats()
    total_memories = int(stats.get("total_memories", 0))
    violations = _check_post_run_invariants(perm_lessons_before)

    # Guardrail #1: flag zero-op compaction while memory pool is bloated as DEGRADED
    if cleanup["pruned_vectors"] == 0 and total_memories > 150:
        violations.append(f"zero_pruned_high_memory:{total_memories}>150")

    flow_status = "DEGRADED" if violations else "SUCCESS"
    duration_ms = int((time.time() - start_ts) * 1000)

    summary = (
        f"Dream Loop {flow_status}: reviewed {len(evaluations)} agents, "
        f"pruned {cleanup['pruned_vectors']} stale/dup vectors, "
        f"pruned {cleanup['pruned_lessons']} stale/dup lessons, "
        f"deduped {cleanup['deduped_feedback']} feedback rows, "
        f"reinforced {persisted['reinforced']} wins, added {persisted['plans_added']} improvement plans. "
        f"Total memories: {total_memories}."
    )
    if violations:
        summary += f" Violations: {', '.join(violations)}."

    try:
        upsert_action_task(
            issue_key="dream_loop_health",
            title="Dream Loop compaction/invariant warning" if violations else "Dream Loop healthy",
            description="; ".join(violations) if violations else "All Dream Loop invariants passed.",
            priority="high" if violations else "low",
            category="system",
            source="dream_loop",
            agent_name="auditor",
            status="open" if violations else "resolved",
            metadata={"violations": violations, "total_memories": total_memories},
        )
    except Exception as exc:
        logger.warning("Failed to upsert dream_loop_health action task: %s", exc)

    log_request_flow(
        flow_id=f"dream_loop_{int(time.time())}",
        source="dream_loop",
        title="Quality Team — Nightly Dream Loop & Training",
        status=flow_status,
        agents_involved=["Audrey Chen", "Elena Vance"],
        steps=[
            {
                "step": "Per-Agent Execution Review & Vector Compaction",
                "agent": "Audrey Chen",
                "action": f"Evaluated {len(evaluations)} agents; pruned {cleanup['pruned_vectors']} vectors & {cleanup['pruned_lessons']} lessons",
                "status": "ok",
            },
            {
                "step": "Reinforcement & Improvement Plans",
                "agent": "Elena Vance",
                "action": f"Reinforced {persisted['reinforced']} wins; created {persisted['plans_added']} improvement plans",
                "status": "ok",
            },
            {
                "step": "Post-Run Invariant Gate",
                "agent": "Audrey Chen",
                "action": "All invariants passed" if not violations else f"Violations: {', '.join(violations)}",
                "status": "ok" if not violations else "error",
            },
        ],
        result_summary=summary,
        duration_ms=duration_ms,
        category="system",
    )
    return {
        "ok": not violations,
        "status": flow_status,
        "violations": violations,
        "summary": summary,
        "agents_evaluated": len(evaluations),
        "cleanup": cleanup,
        "persisted": persisted,
        "memory_stats": stats,
        "audit_logs_stale": audit.get("audit_logs_stale", False),
        "duration_ms": duration_ms,
    }
