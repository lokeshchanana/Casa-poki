"""
Dream Loop — Nightly Auditor Memory Consolidation, Vector DB Compaction,
and Per-Agent Training Generator.

Assigned to Audrey Chen (auditor) via `.agents/skills/dream-loop/SKILL.md`.
"""

import json
import logging
import os
import shutil
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from llm_gateway import call_llm_chat, select_model_tier
from state_store import DB_PATH, log_request_flow
import vector_memory

logger = logging.getLogger("dream_loop")

LOCAL_TZ = ZoneInfo("America/Los_Angeles")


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


def _collect_daily_audit(hours_back: int = 24) -> Dict[str, Any]:
    """Collects last-24h activity and anomalies across agent_system.db."""
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours_back)).strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        flows = conn.execute(
            "SELECT source, status, COUNT(*) as cnt FROM request_flows WHERE created_at >= ? GROUP BY source, status",
            (cutoff,),
        ).fetchall()
        zero_contact_emails = conn.execute(
            "SELECT COUNT(*) FROM request_flows WHERE created_at >= ? AND source='Communication: email' AND result_summary LIKE '%0 contacts%'",
            (cutoff,),
        ).fetchone()[0]
        ha_degraded = conn.execute(
            "SELECT COUNT(*) FROM ha_health_logs WHERE created_at >= ? AND status='DEGRADED'",
            (cutoff,),
        ).fetchone()[0]
        stalled_revisions = conn.execute(
            "SELECT id, platform, title, revision_notes FROM social_posts WHERE status='REVISION_REQUESTED'"
        ).fetchall()
        failed_audits = conn.execute(
            "SELECT routed_agent, audit_status, quality_score, findings FROM audit_logs WHERE created_at >= ? AND (audit_status != 'PASS' OR quality_score < 8)",
            (cutoff,),
        ).fetchall()
        new_feedback = conn.execute(
            "SELECT id, post_id, feedback_type, reason_tag, lesson, platform FROM social_feedback_memory WHERE created_at >= ?",
            (cutoff,),
        ).fetchall()

        return {
            "cutoff_utc": cutoff,
            "flow_counts": [dict(r) for r in flows],
            "zero_contact_emails": zero_contact_emails,
            "ha_degraded_count": ha_degraded,
            "stalled_revisions": [dict(r) for r in stalled_revisions],
            "failed_audits": [dict(r) for r in failed_audits],
            "new_feedback": [dict(r) for r in new_feedback],
        }
    finally:
        conn.close()


def _deduplicate_feedback_and_compact_vectors() -> Dict[str, int]:
    """Deduplicates social_feedback_memory and prunes stale/duplicate vector memories."""
    sconn = sqlite3.connect(DB_PATH, timeout=30.0)
    deduped_fb = 0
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
        stale_ids = [r[0] for r in stale_rows]
        if stale_ids:
            with vconn:
                ph = ",".join("?" for _ in stale_ids)
                vconn.execute(f"DELETE FROM agent_vectors WHERE memory_id IN ({ph})", stale_ids)
                vconn.execute(f"DELETE FROM agent_memories WHERE id IN ({ph})", stale_ids)
            pruned = len(stale_ids)
    finally:
        vconn.close()

    return {"deduped_feedback": deduped_fb, "pruned_vectors": pruned}


async def _synthesize_trainings(audit: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    Uses Elena Vance (trainer) — collaborating with Audrey Chen (auditor) —
    to distill concise per-agent trainings and self-improve Trainer's own
    pedagogical rules when agents repeat mistakes.
    """
    has_anomalies = (
        audit["zero_contact_emails"] > 0
        or audit["ha_degraded_count"] >= 20
        or len(audit["stalled_revisions"]) > 0
        or len(audit["failed_audits"]) > 0
        or len(audit["new_feedback"]) > 0
    )
    if not has_anomalies:
        return []

    trainer_meta = vector_memory.query_memories(
        query="how to write effective agent trainings and prevent repeat mistakes",
        agent_id="trainer",
        top_k=3,
    )
    meta_str = "\n".join(f"- {m['content']}" for m in trainer_meta) if trainer_meta else "None yet."

    prompt = (
        "You are Elena Vance, Agent Learning & Skill Trainer (Quality Team with Audrey Chen).\n"
        "Audrey's Dream Loop audit found the anomalies below. Using your past meta-learnings:\n"
        f"{meta_str}\n\n"
        "Output ONLY a JSON array of up to 4 concise, non-duplicate trainings/skill updates:\n"
        "- Valid agent_id values: homeassistant, tax_auditor, mailman, intake, marketing, "
        "content_producer, social_ops, social_scout, cma, avatar_artist, finance, it, trainer.\n"
        "- Include an entry for agent_id='trainer' ONLY if you discovered a better way to phrase, "
        "scope, or reinforce rules so agents don't repeat mistakes.\n"
        'Schema: [{"agent_id": "...", "rule": "<=240 chars actionable rule"}]\n'
        "If no new rule is needed, output [].\n\n"
        f"Audrey's Audit Outcome:\n{json.dumps(audit, default=str)[:3000]}"
    )
    try:
        res = await call_llm_chat(
            messages=[{"role": "user", "content": prompt}],
            model=select_model_tier("fast"),
            task_id=f"dream_loop_{int(time.time())}",
            agent_name="trainer",
        )
        raw = (res.get("content") or "").strip()
        if "```" in raw:
            raw = raw.split("```")[1].lstrip("json").strip()
        parsed = json.loads(raw)
        if not isinstance(parsed, list):
            return []
        return [
            {"agent_id": str(item["agent_id"]).strip(), "rule": str(item["rule"]).strip()[:260]}
            for item in parsed
            if isinstance(item, dict) and item.get("agent_id") and item.get("rule")
        ][:3]
    except Exception as exc:
        logger.warning(f"Dream Loop LLM training synthesis skipped: {exc}")
        return []


def _persist_trainings(trainings: List[Dict[str, str]]) -> int:
    """Stores new unique trainings in agent_memory.db and agent_lessons."""
    if not trainings:
        return 0

    added = 0
    sconn = sqlite3.connect(DB_PATH, timeout=30.0)
    sconn.row_factory = sqlite3.Row
    try:
        existing_lessons = {
            (r["agent_name"], r["rule"])
            for r in sconn.execute("SELECT agent_name, rule FROM agent_lessons").fetchall()
        }
        vconn = vector_memory.get_db_connection()
        try:
            existing_vecs = {
                (r[0], r[1])
                for r in vconn.execute("SELECT agent_id, content FROM agent_memories").fetchall()
            }
        finally:
            vconn.close()

        with sconn:
            for item in trainings:
                ag, rule = item["agent_id"], item["rule"]
                if (ag, rule) not in existing_vecs:
                    vector_memory.store_memory(
                        agent_id=ag,
                        content=rule,
                        category="operational_rule",
                        metadata={"source": "dream_loop"},
                    )
                    existing_vecs.add((ag, rule))
                    added += 1
                if (ag, rule) not in existing_lessons:
                    sconn.execute(
                        "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, 'dream_loop', datetime('now'))",
                        (ag, rule),
                    )
                    existing_lessons.add((ag, rule))
        return added
    finally:
        sconn.close()


async def run_dream_loop(hours_back: int = 24) -> Dict[str, Any]:
    """Executes the full nightly Dream Loop audit, compaction, and training cycle."""
    start_ts = time.time()
    _backup_databases()
    audit = _collect_daily_audit(hours_back=hours_back)
    cleanup = _deduplicate_feedback_and_compact_vectors()
    trainings = await _synthesize_trainings(audit)
    trainings_added = _persist_trainings(trainings)
    stats = vector_memory.get_memory_stats()
    duration_ms = int((time.time() - start_ts) * 1000)

    summary = (
        f"Dream Loop complete: pruned {cleanup['pruned_vectors']} stale/dup vectors, "
        f"deduped {cleanup['deduped_feedback']} feedback rows, "
        f"added {trainings_added} new trainings. Total memories: {stats.get('total_memories', 0)}."
    )
    log_request_flow(
        flow_id=f"dream_loop_{int(time.time())}",
        source="dream_loop",
        title="Quality Team — Nightly Dream Loop & Training",
        status="SUCCESS",
        agents_involved=["Audrey Chen", "Elena Vance"],
        steps=[
            {"step": "Dream Loop Audit & Compaction", "agent": "Audrey Chen", "action": f"Audited {hours_back}h telemetry & compacted vectors", "status": "ok"},
            {"step": "Agent Trainings & Self-Improvement", "agent": "Elena Vance", "action": summary, "status": "ok"},
        ],
        result_summary=summary,
        duration_ms=duration_ms,
        category="system",
    )
    return {
        "ok": True,
        "summary": summary,
        "cleanup": cleanup,
        "trainings_added": trainings_added,
        "memory_stats": stats,
        "duration_ms": duration_ms,
    }
