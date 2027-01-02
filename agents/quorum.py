"""
All-Agent Quorum Execution Engine for Casa-poki agent-hub.

Runs a read-only parallel vote across all 15 OFFICE_PERSONAS specialists
(bounded by a semaphore), enforces Hard-Block authority for `auditor`
(Audrey Chen) and `tax_auditor` (Victor Sterling), tallies votes and
average scores, preserves minority dissent/caveats, and persists every
session + individual vote in SQLite (`agent_system.db`).
"""

import asyncio
import json
import logging
import re
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from llm_gateway import call_llm_chat
from state_store import OFFICE_PERSONAS, get_lessons, log_audit_result, save_quorum_session
import vector_memory

logger = logging.getLogger("quorum")

HARD_BLOCK_AGENTS = frozenset({"auditor", "tax_auditor"})
_JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)


def _extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    raw = (text or "").strip()
    if not raw:
        return None
    # Direct parse first
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass
    # Strip markdown fences or leading/trailing prose
    match = _JSON_BLOCK_RE.search(raw)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _normalize_scores(raw_scores: Any, options: List[str]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    if not isinstance(raw_scores, dict):
        return out
    opt_lookup = {o.strip().lower(): o for o in options}
    for k, v in raw_scores.items():
        canonical = opt_lookup.get(str(k).strip().lower(), str(k).strip())
        try:
            num = float(v)
        except (TypeError, ValueError):
            continue
        out[canonical] = max(0.0, min(10.0, round(num, 2)))
    return out


def _normalize_vote(raw_vote: Any, options: List[str]) -> str:
    val = str(raw_vote or "").strip()
    if not val:
        return "ABSTAIN"
    if val.upper().startswith("ABSTAIN"):
        return "ABSTAIN"
    for opt in options:
        if val.lower() == opt.lower():
            return opt
    for opt in options:
        if opt.lower() in val.lower():
            return opt
    return val


async def _collect_single_vote(
    persona: Dict[str, str],
    quorum_id: str,
    task_id: str,
    decision: str,
    options: List[str],
    context_data: str,
    semaphore: asyncio.Semaphore,
) -> Dict[str, Any]:
    agent_id = persona["id"]
    agent_name = persona["name"]
    role = persona.get("role", "")
    can_hard_block = agent_id in HARD_BLOCK_AGENTS

    async with semaphore:
        start_ts = time.time()
        try:
            memories = vector_memory.query_memories(query=decision, agent_id=agent_id, top_k=2)
            mem_str = "\n".join(f"- {m['content']}" for m in memories) if memories else "None"
        except Exception:
            mem_str = "None"

        scoped_lessons = [
            l["rule"]
            for l in get_lessons()
            if l.get("agent_name") in (agent_id, "global", "all")
        ][:3]
        lessons_str = ("\nScoped Rules:\n" + "\n".join(f"- {r}" for r in scoped_lessons)) if scoped_lessons else ""

        options_str = "\n".join(f"- {opt}" for opt in options)
        hard_block_note = (
            "\nYou have HARD-BLOCK authority. Set \"hard_block\": true ONLY for a concrete safety, "
            "privacy, zero-spend/free-tier, legal, or compliance violation."
            if can_hard_block
            else "\nSet \"hard_block\": false (only Auditor and Tax Auditor may issue hard blocks)."
        )

        system_prompt = (
            f"You are {agent_name}, {role} in the Casa-poki 15-agent All-Agent Quorum.\n"
            f"This is a READ-ONLY voting turn. Do not propose calling mutation tools.\n"
            f"{lessons_str}\nRelevant Memory:\n{mem_str}\n"
            f"{hard_block_note}\n"
            "Return ONLY a valid JSON object matching this exact schema:\n"
            "{\n"
            '  "vote": "<exact option string or ABSTAIN>",\n'
            '  "scores": {"<option>": 0-10},\n'
            '  "key_insight": "<concise evidence-based catch under 35 words>",\n'
            '  "caveat": "<one risk or mitigation under 25 words>",\n'
            '  "hard_block": false,\n'
            '  "abstain": false\n'
            "}"
        )

        user_prompt = (
            f"Quorum ID: {quorum_id}\n"
            f"Decision: {decision}\n"
            f"Options:\n{options_str}\n"
            f"Context:\n{context_data or '(none provided)'}\n\n"
            "Cast your vote strictly as JSON."
        )

        try:
            resp = await call_llm_chat(
                task_id=task_id,
                agent_name=agent_id,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                tools=None,
                max_tokens=350,
                temperature=0.1,
                model_tier="fast",
            )
            raw_text = (resp.get("content") or "").strip()
            tokens_used = int((resp.get("metrics") or {}).get("total_tokens") or 0)
        except Exception as exc:
            logger.warning("Quorum vote failed for %s: %s", agent_id, exc)
            raw_text = f"ERROR: {exc}"
            tokens_used = 0

        latency_ms = int((time.time() - start_ts) * 1000)
        parsed = _extract_json_object(raw_text)
        now = datetime.utcnow().isoformat() + "Z"

        if not parsed:
            fallback_insight = raw_text[:180].replace("\n", " ") if raw_text else "No response returned."
            return {
                "agent_id": agent_id,
                "agent_name": agent_name,
                "vote": "ABSTAIN",
                "scores": {},
                "key_insight": fallback_insight,
                "caveat": "Unparseable JSON vote; treated as ABSTAIN.",
                "hard_block": False,
                "abstain": True,
                "raw_response": raw_text,
                "tokens_used": tokens_used,
                "latency_ms": latency_ms,
                "created_at": now,
            }

        vote = _normalize_vote(parsed.get("vote"), options)
        abstain = bool(parsed.get("abstain")) or vote == "ABSTAIN"
        if abstain:
            vote = "ABSTAIN"
        hard_block = bool(parsed.get("hard_block")) and can_hard_block
        scores = _normalize_scores(parsed.get("scores"), options)

        return {
            "agent_id": agent_id,
            "agent_name": agent_name,
            "vote": vote,
            "scores": scores,
            "key_insight": str(parsed.get("key_insight") or "").strip()[:300],
            "caveat": str(parsed.get("caveat") or "").strip()[:240],
            "hard_block": hard_block,
            "abstain": abstain,
            "raw_response": raw_text,
            "tokens_used": tokens_used,
            "latency_ms": latency_ms,
            "created_at": now,
        }


def compute_quorum_tally(options: List[str], votes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregates vote counts, average scores, hard blocks, winner, and minority dissent."""
    vote_tally: Dict[str, int] = {opt: 0 for opt in options}
    vote_tally["ABSTAIN"] = 0
    score_buckets: Dict[str, List[float]] = {opt: [] for opt in options}
    hard_block_reasons: List[str] = []

    for v in votes:
        choice = v.get("vote") or "ABSTAIN"
        vote_tally[choice] = vote_tally.get(choice, 0) + 1
        for opt, sc in (v.get("scores") or {}).items():
            score_buckets.setdefault(opt, []).append(float(sc))
        if v.get("hard_block") and v.get("agent_id") in HARD_BLOCK_AGENTS:
            reason = v.get("caveat") or v.get("key_insight") or "Compliance/safety violation flagged"
            hard_block_reasons.append(f"{v.get('agent_name', v.get('agent_id'))}: {reason}")

    avg_scores: Dict[str, float] = {
        opt: round(sum(vals) / len(vals), 2)
        for opt, vals in score_buckets.items()
        if vals
    }

    non_abstain_options = [opt for opt in options if vote_tally.get(opt, 0) > 0]
    if non_abstain_options:
        winning_option = max(
            non_abstain_options,
            key=lambda opt: (vote_tally.get(opt, 0), avg_scores.get(opt, 0.0)),
        )
    elif avg_scores:
        winning_option = max(avg_scores.keys(), key=lambda opt: avg_scores[opt])
    else:
        winning_option = "NO_CONSENSUS"

    hard_blocked = len(hard_block_reasons) > 0
    status = "hard_blocked" if hard_blocked else "completed"

    minority_dissent = [
        {
            "agent_id": v["agent_id"],
            "agent_name": v["agent_name"],
            "vote": v["vote"],
            "key_insight": v["key_insight"],
            "caveat": v["caveat"],
        }
        for v in votes
        if not v.get("abstain") and v.get("vote") != winning_option
    ]

    caveats = [
        {
            "agent_id": v["agent_id"],
            "agent_name": v["agent_name"],
            "caveat": v["caveat"],
            "hard_block": bool(v.get("hard_block")),
        }
        for v in votes
        if v.get("caveat")
    ]

    return {
        "winning_option": winning_option,
        "vote_tally": vote_tally,
        "avg_scores": avg_scores,
        "hard_blocked": hard_blocked,
        "hard_block_reasons": hard_block_reasons,
        "status": status,
        "minority_dissent": minority_dissent,
        "caveats": caveats,
    }


async def run_quorum(
    decision: str,
    options: List[str],
    context_data: str = "",
    initiated_by: str = "manager",
    task_id: Optional[str] = None,
    agent_ids: Optional[List[str]] = None,
    max_concurrency: int = 5,
) -> Dict[str, Any]:
    """
    Executes a parallel All-Agent Quorum across all 15 OFFICE_PERSONAS
    (or an explicit subset of agent_ids), tallies results, persists to SQLite,
    and returns the full summary + individual votes.
    """
    clean_decision = (decision or "").strip()
    clean_options = [str(o).strip() for o in (options or []) if str(o).strip()]
    if not clean_decision:
        raise ValueError("decision is required")
    if len(clean_options) < 2:
        raise ValueError("at least 2 options are required for a quorum vote")

    quorum_id = f"qrm_{uuid.uuid4().hex[:12]}"
    resolved_task_id = task_id or quorum_id
    created_at = datetime.utcnow().isoformat() + "Z"

    if agent_ids:
        wanted = {a.strip().lower() for a in agent_ids if a.strip()}
        roster = [p for p in OFFICE_PERSONAS if p["id"] in wanted]
    else:
        roster = list(OFFICE_PERSONAS)

    if not roster:
        raise ValueError("no matching agents found in OFFICE_PERSONAS")

    semaphore = asyncio.Semaphore(max(1, min(int(max_concurrency), 15)))
    votes = await asyncio.gather(
        *[
            _collect_single_vote(
                persona=p,
                quorum_id=quorum_id,
                task_id=resolved_task_id,
                decision=clean_decision,
                options=clean_options,
                context_data=context_data,
                semaphore=semaphore,
            )
            for p in roster
        ]
    )

    tally = compute_quorum_tally(clean_options, votes)
    tokens_used = sum(int(v.get("tokens_used") or 0) for v in votes)
    completed_at = datetime.utcnow().isoformat() + "Z"

    session = {
        "quorum_id": quorum_id,
        "task_id": resolved_task_id,
        "initiated_by": initiated_by or "manager",
        "decision": clean_decision,
        "options": clean_options,
        "context_summary": (context_data or "")[:2000],
        "winning_option": tally["winning_option"],
        "vote_tally": tally["vote_tally"],
        "avg_scores": tally["avg_scores"],
        "hard_blocked": tally["hard_blocked"],
        "hard_block_reasons": tally["hard_block_reasons"],
        "status": tally["status"],
        "tokens_used": tokens_used,
        "created_at": created_at,
        "completed_at": completed_at,
    }

    saved = save_quorum_session(session, list(votes))
    saved["minority_dissent"] = tally["minority_dissent"]
    saved["caveats"] = tally["caveats"]

    try:
        log_audit_result(
            task_id=resolved_task_id,
            user_request=f"Quorum: {clean_decision}"[:500],
            routed_agent=initiated_by or "manager",
            workflow_id=quorum_id,
            audit_status="FAIL" if tally["hard_blocked"] else "PASS",
            quality_score=0 if tally["hard_blocked"] else 10,
            findings=(
                f"Quorum {quorum_id}: winner={tally['winning_option']} "
                f"tally={tally['vote_tally']} hard_blocked={tally['hard_blocked']}"
                + (
                    f" | Hard blocks: {'; '.join(tally['hard_block_reasons'])}"
                    if tally["hard_block_reasons"]
                    else ""
                )
            ),
        )
    except Exception as exc:
        logger.warning("Failed to log quorum audit result: %s", exc)

    return saved
