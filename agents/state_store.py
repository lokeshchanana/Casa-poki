import contextlib
import json
import os
import re
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

DATA_DIR = os.environ.get("AGENT_DATA_DIR", "/app/data")
BACKLOG_DIR = os.environ.get("AGENT_BACKLOG_DIR", "/app/backlog/missing_capabilities")
DB_PATH = os.path.join(DATA_DIR, "agent_system.db")


def init_store() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(BACKLOG_DIR, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS token_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            agent_name TEXT NOT NULL,
            model TEXT NOT NULL,
            prompt_tokens INTEGER DEFAULT 0,
            completion_tokens INTEGER DEFAULT 0,
            total_tokens INTEGER DEFAULT 0,
            tokens_per_sec REAL DEFAULT 0.0,
            duration_ms INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS agent_lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_name TEXT NOT NULL,
            rule TEXT NOT NULL,
            source TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            user_request TEXT NOT NULL,
            routed_agent TEXT NOT NULL,
            workflow_id TEXT,
            audit_status TEXT NOT NULL,
            quality_score INTEGER DEFAULT 0,
            findings TEXT NOT NULL,
            missing_capability TEXT,
            spec_file TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS agent_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT,
            user_feedback TEXT NOT NULL,
            target_agent TEXT DEFAULT 'auditor',
            action_taken TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            tool_calls TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS request_flows (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            flow_id TEXT NOT NULL UNIQUE,
            source TEXT NOT NULL,
            title TEXT NOT NULL,
            status TEXT NOT NULL,
            agents_involved TEXT NOT NULL,
            steps TEXT NOT NULL,
            payload_preview TEXT,
            result_summary TEXT,
            duration_ms INTEGER DEFAULT 0,
            category TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )

    try:
        cur.execute("ALTER TABLE request_flows ADD COLUMN category TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    # Clean up retired legacy rules and ensure v2 native rules
    cur.execute(
        """
        DELETE FROM agent_lessons
        WHERE source IN ('system_seed', 'auditor_spec_actual_budget')
           OR rule LIKE '%Actual Budget%'
           OR rule LIKE '%Relaticle%'
           OR rule LIKE '%active n8n workflow%'
        """
    )
    cur.execute("SELECT COUNT(*) FROM agent_lessons WHERE source = 'v2_seed'")
    if cur.fetchone()[0] == 0:
        now = datetime.utcnow().isoformat() + "Z"
        seed_lessons = [
            (
                "manager",
                "Use native Agent Hub tools (Twenty CRM, Bigcapital, Mailman, HA, Social Studio, Web Search) and delegate_to_agent directly.",
                "v2_seed",
                now,
            ),
            (
                "it_agent",
                "Never fabricate API responses or container statuses. Always inspect live Docker/Uptime Kuma/HA telemetry before reporting.",
                "v2_seed",
                now,
            ),
            (
                "auditor",
                "Verify zero hallucinations against tool output, zero stray communications, and that the user's question is completely answered.",
                "v2_seed",
                now,
            ),
        ]
        cur.executemany(
            "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, ?)",
            seed_lessons,
        )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS processed_communications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT UNIQUE NOT NULL,
            source TEXT NOT NULL,
            sender TEXT,
            subject TEXT,
            event_type TEXT,
            client_name TEXT,
            client_id TEXT,
            deal_id TEXT,
            details TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS post_close_drips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contact_id TEXT NOT NULL UNIQUE,
            deal_id TEXT,
            email TEXT NOT NULL,
            first_name TEXT,
            last_name TEXT,
            property_address TEXT,
            close_date TEXT NOT NULL,
            is_new_construction INTEGER DEFAULT 0,
            status TEXT DEFAULT 'ACTIVE',
            sent_templates TEXT DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS post_close_drip_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            drip_id INTEGER NOT NULL,
            contact_id TEXT NOT NULL,
            template_id INTEGER NOT NULL,
            day_offset INTEGER NOT NULL,
            sent_at TEXT NOT NULL,
            status TEXT NOT NULL,
            response_details TEXT
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS processed_drive_bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id TEXT UNIQUE NOT NULL,
            file_name TEXT NOT NULL,
            vendor_name TEXT,
            amount REAL,
            bill_date TEXT,
            bill_id INTEGER,
            status TEXT NOT NULL,
            details TEXT,
            processed_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS processed_email_bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT UNIQUE NOT NULL,
            sender TEXT,
            subject TEXT,
            vendor_name TEXT,
            amount REAL,
            bill_date TEXT,
            due_date TEXT,
            bill_id INTEGER,
            status TEXT NOT NULL,
            details TEXT,
            processed_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS ha_health_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            status TEXT NOT NULL,
            ha_version TEXT,
            total_entities INTEGER DEFAULT 0,
            critical_unavailable INTEGER DEFAULT 0,
            broken_automations INTEGER DEFAULT 0,
            persistent_alerts INTEGER DEFAULT 0,
            issues_json TEXT,
            actions_taken_json TEXT,
            summary TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS tax_audit_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reference_no TEXT UNIQUE NOT NULL,
            vendor_name TEXT NOT NULL,
            bill_date TEXT NOT NULL,
            due_date TEXT,
            subtotal REAL DEFAULT 0.0,
            tax_amount REAL DEFAULT 0.0,
            total_amount REAL DEFAULT 0.0,
            category TEXT,
            payment_status TEXT NOT NULL,
            payment_method TEXT,
            bigcapital_bill_id INTEGER,
            bigcapital_payment_id INTEGER,
            proof_status TEXT NOT NULL,
            proof_path TEXT,
            proof_sha256 TEXT,
            gdrive_file_id TEXT,
            gdrive_folder_id TEXT,
            source_type TEXT,
            source_id TEXT,
            audit_notes TEXT,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS tax_audit_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            auditor_name TEXT NOT NULL,
            audit_status TEXT NOT NULL,
            total_bills_checked INTEGER DEFAULT 0,
            verified_count INTEGER DEFAULT 0,
            flagged_count INTEGER DEFAULT 0,
            duplicates_found INTEGER DEFAULT 0,
            unsettled_paid_found INTEGER DEFAULT 0,
            findings_json TEXT,
            summary TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pending_approvals (
            approval_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            task_id TEXT NOT NULL,
            agent_name TEXT NOT NULL,
            tool_name TEXT NOT NULL,
            arguments_json TEXT NOT NULL,
            summary TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING',
            created_at TEXT NOT NULL,
            resolved_at TEXT
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS session_plans (
            session_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL,
            steps_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS tool_artifacts (
            artifact_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            tool_name TEXT NOT NULL,
            full_json TEXT NOT NULL,
            row_count INTEGER DEFAULT 0,
            summary TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS session_summaries (
            session_id TEXT PRIMARY KEY,
            summary TEXT NOT NULL,
            compacted_up_to_id INTEGER DEFAULT 0,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS search_quota_usage (
            provider TEXT NOT NULL,
            month_key TEXT NOT NULL,
            day_key TEXT NOT NULL,
            credits_used INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (provider, day_key)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS search_cache (
            cache_key TEXT PRIMARY KEY,
            provider TEXT NOT NULL,
            query TEXT NOT NULL,
            response_json TEXT NOT NULL,
            expires_at REAL NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS action_tasks (
            id TEXT PRIMARY KEY,
            issue_key TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            priority TEXT NOT NULL DEFAULT 'normal',
            category TEXT NOT NULL DEFAULT 'work',
            source TEXT NOT NULL DEFAULT 'manual',
            agent_name TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            auto_resolvable INTEGER NOT NULL DEFAULT 1,
            action_url TEXT DEFAULT '',
            metadata TEXT DEFAULT '{}',
            google_task_id TEXT DEFAULT '',
            google_tasklist_id TEXT DEFAULT '',
            resolution_note TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            resolved_at TEXT DEFAULT ''
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS quorum_sessions (
            quorum_id TEXT PRIMARY KEY,
            task_id TEXT DEFAULT '',
            initiated_by TEXT NOT NULL DEFAULT 'manager',
            decision TEXT NOT NULL,
            options_json TEXT NOT NULL,
            context_summary TEXT DEFAULT '',
            winning_option TEXT DEFAULT '',
            vote_tally_json TEXT NOT NULL DEFAULT '{}',
            avg_scores_json TEXT NOT NULL DEFAULT '{}',
            hard_blocked INTEGER NOT NULL DEFAULT 0,
            hard_block_reasons_json TEXT NOT NULL DEFAULT '[]',
            status TEXT NOT NULL DEFAULT 'completed',
            tokens_used INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            completed_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS quorum_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quorum_id TEXT NOT NULL,
            agent_id TEXT NOT NULL,
            agent_name TEXT NOT NULL,
            vote TEXT NOT NULL,
            scores_json TEXT NOT NULL DEFAULT '{}',
            key_insight TEXT DEFAULT '',
            caveat TEXT DEFAULT '',
            hard_block INTEGER NOT NULL DEFAULT 0,
            abstain INTEGER NOT NULL DEFAULT 0,
            raw_response TEXT DEFAULT '',
            tokens_used INTEGER NOT NULL DEFAULT 0,
            latency_ms INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (quorum_id) REFERENCES quorum_sessions(quorum_id)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS discovery_ideas (
            idea_id TEXT PRIMARY KEY,
            discovered_by TEXT NOT NULL DEFAULT 'innovation_scout',
            target_team TEXT NOT NULL DEFAULT 'both',
            category TEXT NOT NULL DEFAULT 'website_feature',
            title TEXT NOT NULL,
            source_url TEXT DEFAULT '',
            visual_summary TEXT DEFAULT '',
            visual_artifact_path TEXT DEFAULT '',
            proposal TEXT NOT NULL,
            quorum_id TEXT DEFAULT '',
            decision TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    conn.commit()
    conn.close()


def log_token_usage(
    task_id: str,
    agent_name: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    tokens_per_sec: float,
    duration_ms: int,
) -> Dict[str, Any]:
    init_store()
    total = prompt_tokens + completion_tokens
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO token_ledger
        (task_id, agent_name, model, prompt_tokens, completion_tokens, total_tokens, tokens_per_sec, duration_ms, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            task_id,
            agent_name,
            model,
            prompt_tokens,
            completion_tokens,
            total,
            round(tokens_per_sec, 2),
            duration_ms,
            now,
        ),
    )
    conn.commit()
    conn.close()
    return {
        "agent": agent_name,
        "model": model,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total,
        "tokens_per_sec": round(tokens_per_sec, 1),
        "duration_ms": duration_ms,
    }


def get_lessons(agent_name: Optional[str] = None) -> List[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    if agent_name:
        cur.execute(
            """
            SELECT id, agent_name, rule, source, created_at
            FROM agent_lessons
            WHERE agent_name IN (?, 'global', 'all')
            ORDER BY
                CASE WHEN source = 'dream_loop' THEN 1 ELSE 0 END ASC,
                id DESC
            LIMIT 15
            """,
            (agent_name,),
        )
    else:
        cur.execute(
            """
            SELECT id, agent_name, rule, source, created_at
            FROM agent_lessons
            ORDER BY
                CASE WHEN source = 'dream_loop' THEN 1 ELSE 0 END ASC,
                id DESC
            LIMIT 50
            """
        )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "agent_name": r[1],
            "rule": r[2],
            "source": r[3],
            "created_at": r[4],
        }
        for r in rows
    ]


def add_lesson(agent_name: str, rule: str, source: str = "auditor_feedback") -> Dict[str, Any]:
    init_store()
    rule_clean = rule.strip()
    if not rule_clean:
        return {}
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    # Avoid exact duplicates
    cur.execute(
        "SELECT id FROM agent_lessons WHERE agent_name = ? AND rule = ?",
        (agent_name, rule_clean),
    )
    existing = cur.fetchone()
    if existing:
        conn.close()
        return {"id": existing[0], "agent_name": agent_name, "rule": rule_clean, "source": source, "created_at": now}

    cur.execute(
        "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, ?)",
        (agent_name, rule_clean, source, now),
    )
    new_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": new_id,
        "agent_name": agent_name,
        "rule": rule_clean,
        "source": source,
        "created_at": now,
    }


def delete_lesson(lesson_id: int) -> bool:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM agent_lessons WHERE id = ?", (lesson_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def log_audit_result(
    task_id: str,
    user_request: str,
    routed_agent: str,
    workflow_id: Optional[str],
    audit_status: str,
    quality_score: int,
    findings: str,
    missing_capability: Optional[str] = None,
    spec_file: Optional[str] = None,
) -> None:
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO audit_logs
        (task_id, user_request, routed_agent, workflow_id, audit_status, quality_score, findings, missing_capability, spec_file, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            task_id,
            user_request,
            routed_agent,
            workflow_id,
            audit_status,
            quality_score,
            findings,
            missing_capability,
            spec_file,
            now,
        ),
    )
    conn.commit()
    conn.close()


def get_last_audit_record() -> Optional[Dict[str, Any]]:
    """Returns the most recent execution audit record."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT id, task_id, user_request, routed_agent, workflow_id, audit_status, quality_score, findings, created_at FROM audit_logs ORDER BY id DESC LIMIT 1"
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def update_audit_status(
    task_id: str, new_status: str, new_score: int, additional_finding: str
) -> bool:
    """Updates an existing audit record with human feedback or re-evaluation."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE audit_logs
        SET audit_status = ?,
            quality_score = ?,
            findings = findings || ' | User Feedback: ' || ?
        WHERE task_id = ?
        """,
        (new_status, new_score, additional_finding, task_id),
    )
    updated = cur.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def add_agent_feedback(
    user_feedback: str,
    task_id: Optional[str] = None,
    target_agent: str = "auditor",
    action_taken: str = "",
) -> Dict[str, Any]:
    """Records direct human feedback or quality notes for agents/Auditor."""
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO agent_feedback (task_id, user_feedback, target_agent, action_taken, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (task_id, user_feedback.strip(), target_agent, action_taken, now),
    )
    feedback_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": feedback_id,
        "task_id": task_id,
        "user_feedback": user_feedback,
        "target_agent": target_agent,
        "action_taken": action_taken,
        "created_at": now,
    }


def save_missing_workflow_spec(spec: Dict[str, Any], user_request: str, auditor_findings: str) -> Dict[str, Any]:
    """
    Writes a structured Markdown specification file to BACKLOG_DIR so the user
    can ask Antigravity to build the missing capability.
    """
    init_store()
    raw_name = spec.get("workflow_name") or spec.get("capability_name") or "missing_workflow"
    slug = re.sub(r"[^a-z0-9]+", "_", raw_name.lower()).strip("_") or "workflow_spec"
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    filename = f"{slug}.md"
    filepath = os.path.join(BACKLOG_DIR, filename)
    host_path = f"/home/lokesh/Casa-poki/agents/backlog/missing_capabilities/{filename}"

    webhook_path = spec.get("webhook_path") or slug.replace("_", "-")
    domain = spec.get("domain") or "general"
    trigger_type = spec.get("trigger_type") or "Webhook (POST)"
    required_inputs = spec.get("required_inputs") or ["payload"]
    recommended_steps = spec.get("recommended_steps") or [
        "Webhook Trigger",
        "Native Python Handler",
        "JSON Response",
    ]
    expected_output = spec.get("expected_output") or "JSON object with { ok: true, data: ... }"
    priority = spec.get("priority") or "Medium"
    existing_inactive_id = spec.get("existing_inactive_workflow_id")

    md_content = f"""# Missing Capability Spec: {raw_name}

- **Generated By:** Manager Agent (following Auditor Agent `MISSING_CAPABILITY` report)
- **Timestamp:** {now_str}
- **Domain / Target Agent:** `{domain}`
- **Priority:** `{priority}`
- **Status:** `PENDING_ANTIGRAVITY_BUILD`

## 1. Original User Request
> {user_request}

## 2. Auditor & IT Agent Gap Report
{auditor_findings}

## 3. Proposed Architecture
- **Capability Name:** `{raw_name}`
- **Trigger Type:** `{trigger_type}`
- **Endpoint:** `POST /webhooks/{webhook_path}`

### Expected Input JSON Payload
```json
{json.dumps({k: f"<{k}>" for k in (required_inputs if isinstance(required_inputs, list) else [str(required_inputs)])}, indent=2)}
```

### Recommended Steps
{chr(10).join(f"{idx+1}. **{node}**" for idx, node in enumerate(recommended_steps if isinstance(recommended_steps, list) else [str(recommended_steps)]))}

### Expected Output JSON Schema
```json
{{
  "ok": true,
  "capability": "{slug}",
  "result": "{expected_output}"
}}
```

## 4. Antigravity Build Prompt
Copy and paste this to Antigravity:
> Implement the native capability specified in `{host_path}` in Agent Hub.
"""

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(md_content)

    # Also update index.json in BACKLOG_DIR
    index_path = os.path.join(BACKLOG_DIR, "index.json")
    index_data: List[Dict[str, Any]] = []
    if os.path.exists(index_path):
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                index_data = json.load(f)
        except Exception:
            index_data = []

    record = {
        "slug": slug,
        "workflow_name": raw_name,
        "domain": domain,
        "webhook_path": f"/webhook/{webhook_path}",
        "priority": priority,
        "existing_inactive_workflow_id": existing_inactive_id,
        "user_request": user_request,
        "auditor_findings": auditor_findings,
        "required_inputs": required_inputs,
        "recommended_steps": recommended_steps,
        "expected_output": expected_output,
        "file_name": filename,
        "host_path": host_path,
        "antigravity_prompt": f"Implement the native capability specified in {host_path} in Agent Hub.",
        "updated_at": now_str,
    }

    # Replace if slug already exists, else prepend
    index_data = [item for item in index_data if item.get("slug") != slug]
    index_data.insert(0, record)

    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index_data, f, indent=2)

    return record


def get_backlog_specs() -> List[Dict[str, Any]]:
    init_store()
    index_path = os.path.join(BACKLOG_DIR, "index.json")
    if not os.path.exists(index_path):
        return []
    try:
        with open(index_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def get_system_summary() -> Dict[str, Any]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute(
        """
        SELECT agent_name,
               COUNT(*) as calls,
               COALESCE(SUM(prompt_tokens), 0),
               COALESCE(SUM(completion_tokens), 0),
               COALESCE(SUM(total_tokens), 0),
               COALESCE(AVG(tokens_per_sec), 0.0)
        FROM token_ledger
        GROUP BY agent_name
        """
    )
    by_agent = [
        {
            "agent": r[0],
            "calls": r[1],
            "prompt_tokens": r[2],
            "completion_tokens": r[3],
            "total_tokens": r[4],
            "avg_tokens_per_sec": round(r[5], 1),
        }
        for r in cur.fetchall()
    ]

    cur.execute(
        "SELECT COALESCE(SUM(total_tokens), 0), COALESCE(AVG(tokens_per_sec), 0.0) FROM token_ledger"
    )
    tot_row = cur.fetchone()

    cur.execute(
        """
        SELECT id, task_id, user_request, routed_agent, workflow_id, audit_status, quality_score, findings, missing_capability, spec_file, created_at
        FROM audit_logs
        ORDER BY id DESC
        LIMIT 20
        """
    )
    recent_audits = [
        {
            "id": r[0],
            "task_id": r[1],
            "user_request": r[2],
            "routed_agent": r[3],
            "workflow_id": r[4],
            "audit_status": r[5],
            "quality_score": r[6],
            "findings": r[7],
            "missing_capability": r[8],
            "spec_file": r[9],
            "created_at": r[10],
        }
        for r in cur.fetchall()
    ]

    cur.execute(
        """
        SELECT id, task_id, user_feedback, target_agent, action_taken, created_at
        FROM agent_feedback
        ORDER BY id DESC
        LIMIT 10
        """
    )
    recent_feedback = [
        {
            "id": r[0],
            "task_id": r[1],
            "user_feedback": r[2],
            "target_agent": r[3],
            "action_taken": r[4],
            "created_at": r[5],
        }
        for r in cur.fetchall()
    ]

    conn.close()

    return {
        "token_stats": {
            "total_tokens_all_time": tot_row[0] if tot_row else 0,
            "avg_tokens_per_sec": round(tot_row[1], 1) if tot_row else 0.0,
            "budget_per_task": 250000,
            "throughput_target_tok_s": 500,
            "by_agent": by_agent,
        },
        "lessons": get_lessons(),
        "recent_audits": recent_audits,
        "recent_feedback": recent_feedback,
        "missing_workflows_backlog": get_backlog_specs(),
        "search_quota": get_search_quota_status(),
    }


def add_chat_message(
    session_id: str,
    role: str,
    content: str,
    tool_calls: Optional[Any] = None,
) -> None:
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    tc_json = json.dumps(tool_calls) if tool_calls else None
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO chat_history (session_id, role, content, tool_calls, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (session_id, role, content, tc_json, now),
    )
    conn.commit()
    conn.close()


def get_chat_history(session_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT role, content, tool_calls, created_at
        FROM chat_history
        WHERE session_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (session_id, limit),
    )
    rows = cur.fetchall()
    conn.close()

    history = []
    for r in reversed(rows):
        msg: Dict[str, Any] = {"role": r[0], "content": r[1], "created_at": r[3]}
        if r[2]:
            try:
                msg["tool_calls"] = json.loads(r[2])
            except Exception:
                pass
        history.append(msg)
    return history


def clear_chat_history(session_id: str) -> None:
    init_store()
    with contextlib.closing(sqlite3.connect(DB_PATH)) as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM chat_history WHERE session_id = ?", (session_id,))
        conn.commit()


def list_chat_sessions(limit: int = 30) -> List[Dict[str, Any]]:
    """Lists all server-persisted Manager chat sessions ordered by most recent activity."""
    init_store()
    with contextlib.closing(sqlite3.connect(DB_PATH)) as conn:
        cur = conn.cursor()
        rows = cur.execute(
            """
            SELECT
                session_id,
                COUNT(*) as msg_count,
                MAX(created_at) as last_active,
                (
                    SELECT content FROM chat_history c2
                    WHERE c2.session_id = chat_history.session_id AND c2.role = 'user'
                    ORDER BY c2.id DESC LIMIT 1
                ) as last_user_prompt
            FROM chat_history
            GROUP BY session_id
            ORDER BY MAX(id) DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [
        {
            "session_id": r[0],
            "message_count": r[1],
            "last_active": r[2],
            "preview": (r[3] or "Conversation")[:60],
        }
        for r in rows
    ]


def categorize_request_flow(
    source: str,
    title: str,
    agents_involved: List[str],
    payload_preview: Any = None,
) -> str:
    """Deterministically categorizes an agent request flow for log filtering."""
    blob = " ".join([
        str(source or ""),
        str(title or ""),
        " ".join(str(a) for a in (agents_involved or [])),
        json.dumps(payload_preview) if isinstance(payload_preview, (dict, list)) else str(payload_preview or ""),
    ]).lower()

    if any(k in blob for k in ("hannah reed", "ha_guardian", "ha_health", "ha_fix", "home assistant", "homeassistant", "ha.lokeshchanana.com")):
        return "home_assistant"
    if any(k in blob for k in ("uptime kuma", "infra alert", "healed service", "ian torres", "docker", "self-heal", "auto-heal", "beszel")):
        return "infra"
    if any(k in blob for k in ("fiona banks", "victor sterling", "bigcapital", "tax_audit", "finance_", "invoice", "bill", "expense", "expanse", "receipt", "tax")):
        return "finance"
    if any(k in blob for k in ("silas drake", "mailman", "inbox", "email triage", "unread email")):
        return "email"
    if any(k in blob for k in ("maya reyes", "carter hayes", "cma", "mls", "post-close", "drip", "marketing", "listing")):
        return "marketing"
    if any(k in blob for k in ("miles miller", "twenty crm", "open house", "search_contacts", "create_contact", "update_contact", "crm", "lead", "intake")):
        return "crm"
    return "general"


def log_request_flow(
    flow_id: str,
    source: str,
    title: str,
    status: str,
    agents_involved: List[str],
    steps: List[Dict[str, Any]],
    payload_preview: Optional[Any] = None,
    result_summary: Optional[str] = None,
    duration_ms: int = 0,
    category: Optional[str] = None,
) -> None:
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    agents_json = json.dumps(agents_involved)
    steps_json = json.dumps(steps)
    payload_str = json.dumps(payload_preview) if isinstance(payload_preview, (dict, list)) else str(payload_preview or "")
    resolved_cat = category or categorize_request_flow(source, title, agents_involved, payload_preview)

    with contextlib.closing(sqlite3.connect(DB_PATH)) as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT OR REPLACE INTO request_flows (
                flow_id, source, title, status, agents_involved, steps, payload_preview, result_summary, duration_ms, category, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (flow_id, source, title, status, agents_json, steps_json, payload_str, result_summary or "", duration_ms, resolved_cat, now),
        )
        conn.commit()


def _backfill_flow_categories(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT id, source, title, agents_involved, payload_preview FROM request_flows WHERE category IS NULL OR category = ''"
    ).fetchall()
    if not rows:
        return
    for row_id, src, title, agents_raw, payload_raw in rows:
        try:
            agents = json.loads(agents_raw) if agents_raw else []
        except Exception:
            agents = []
        cat = categorize_request_flow(src, title, agents, payload_raw)
        cur.execute("UPDATE request_flows SET category = ? WHERE id = ?", (cat, row_id))
    conn.commit()


def get_recent_request_flows(
    limit: int = 200,
    category: Optional[str] = None,
    exclude_category: Optional[str] = None,
    agent: Optional[str] = None,
    search: Optional[str] = None,
) -> List[Dict[str, Any]]:
    init_store()
    where_clauses = []
    params: List[Any] = []

    if category and category != "all":
        where_clauses.append("category = ?")
        params.append(category)
    if exclude_category:
        where_clauses.append("category != ?")
        params.append(exclude_category)
    if agent and agent != "all":
        where_clauses.append("LOWER(agents_involved) LIKE ?")
        params.append(f"%{agent.lower()}%")
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        where_clauses.append(
            "(LOWER(title) LIKE ? OR LOWER(source) LIKE ? OR LOWER(agents_involved) LIKE ? OR LOWER(result_summary) LIKE ? OR LOWER(payload_preview) LIKE ?)"
        )
        params.extend([q, q, q, q, q])

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    safe_limit = max(1, min(int(limit or 200), 500))
    params.append(safe_limit)

    with contextlib.closing(sqlite3.connect(DB_PATH)) as conn:
        _backfill_flow_categories(conn)
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT flow_id, source, title, status, agents_involved, steps, payload_preview, result_summary, duration_ms, category, created_at
            FROM request_flows
            {where_sql}
            ORDER BY id DESC
            LIMIT ?
            """,
            params,
        )
        rows = cur.fetchall()

    flows = []
    for r in rows:
        try:
            agents = json.loads(r[4])
        except Exception:
            agents = []
        try:
            steps = json.loads(r[5])
        except Exception:
            steps = []
        try:
            payload = json.loads(r[6])
        except Exception:
            payload = r[6]

        flows.append({
            "flow_id": r[0],
            "source": r[1],
            "title": r[2],
            "status": r[3],
            "agents_involved": agents,
            "steps": steps,
            "payload_preview": payload,
            "result_summary": r[7],
            "duration_ms": r[8],
            "category": r[9] or categorize_request_flow(r[1], r[2], agents, payload),
            "created_at": r[10],
        })
    return flows


def get_request_flow_stats() -> Dict[str, Any]:
    """Returns total count, per-category counts, and per-agent counts across all logged flows."""
    init_store()
    with contextlib.closing(sqlite3.connect(DB_PATH)) as conn:
        _backfill_flow_categories(conn)
        cur = conn.cursor()
        rows = cur.execute("SELECT category, agents_involved FROM request_flows").fetchall()

    category_counts: Dict[str, int] = {}
    agent_counts: Dict[str, int] = {}
    total = len(rows)
    non_ha_total = 0

    for cat, agents_raw in rows:
        c = cat or "general"
        category_counts[c] = category_counts.get(c, 0) + 1
        if c != "home_assistant":
            non_ha_total += 1
        try:
            agents = json.loads(agents_raw) if agents_raw else []
        except Exception:
            agents = []
        seen_in_row = set()
        for a in agents:
            name = str(a).strip()
            if name and name not in seen_in_row:
                seen_in_row.add(name)
                agent_counts[name] = agent_counts.get(name, 0) + 1

    return {
        "total": total,
        "non_ha_total": non_ha_total,
        "category_counts": category_counts,
        "agent_counts": agent_counts,
    }


OFFICE_PERSONAS = [
    {
        "id": "it",
        "name": "Ian Torres",
        "role": "IT Systems & Infrastructure Guardian",
        "station": "Server Pod & Telemetry Desk",
        "avatar": "💻",
        "color": "emerald",
        "default_activity": "Auditing Docker containers & Uptime Kuma monitors",
    },
    {
        "id": "auditor",
        "name": "Audrey Chen",
        "role": "Quality Assurance & Compliance Auditor",
        "station": "Audit & Review Station",
        "avatar": "📋",
        "color": "amber",
        "default_activity": "Verifying tool call outputs & running nightly Dream Loop audits",
    },
    {
        "id": "trainer",
        "name": "Elena Vance",
        "role": "Agent Learning & Skill Trainer",
        "station": "Quality & Training Academy",
        "avatar": "🎓",
        "color": "violet",
        "default_activity": "Updating agent learnings, skills, and self-improving training effectiveness",
    },
    {
        "id": "intake",
        "name": "Miles Miller",
        "role": "Client Intake & Communications",
        "station": "Front Reception & Webhook Gateway",
        "avatar": "📨",
        "color": "blue",
        "default_activity": "Processing Open House sign-ins & website inquiries",
    },
    {
        "id": "finance",
        "name": "Fiona Banks",
        "role": "Financial Controller & Bigcapital Manager",
        "station": "Ledger & Financial Controller Desk",
        "avatar": "📊",
        "color": "teal",
        "default_activity": "Managing bills, payables, and Bigcapital finances at finance.lokeshchanana.com",
    },
    {
        "id": "marketing",
        "name": "Maya Reyes",
        "role": "Creative Director & Listing Promotions",
        "station": "Marketing Creative Studio",
        "avatar": "🎨",
        "color": "rose",
        "default_activity": "Drafting open house announcements & marketing collateral",
    },
    {
        "id": "cma",
        "name": "Carter Hayes",
        "role": "Real Estate Analyst & CMA Specialist",
        "station": "Market Valuation Lab",
        "avatar": "🏡",
        "color": "violet",
        "default_activity": "Analyzing Northwest MLS comps & valuation models",
    },
    {
        "id": "homeassistant",
        "name": "Hannah Reed",
        "role": "Home Assistant Guardian & Smart Home Engineer",
        "station": "Smart Home & HA Control Pod",
        "avatar": "🏠",
        "color": "cyan",
        "default_activity": "Monitoring Home Assistant (192.168.1.251) & auto-healing entities",
    },
    {
        "id": "tax_auditor",
        "name": "Victor Sterling",
        "role": "Independent CPA & IRS Tax Compliance Auditor",
        "station": "Tax & Forensic Audit Desk",
        "avatar": "⚖️",
        "color": "amber",
        "default_activity": "Auditing Fiona's Bigcapital ledger & verifying IRS proof archive",
    },
    {
        "id": "social_scout",
        "name": "Devon Brooks",
        "role": "WA Market & Viral Trends Scout",
        "station": "Social Media Wing • Trends Desk",
        "avatar": "📡",
        "color": "sky",
        "default_activity": "Tracking Greater Seattle market stats & viral Reels formats",
    },
    {
        "id": "avatar_artist",
        "name": "Nadia Kapoor",
        "role": "Animated Avatar Studio & Photo Curator",
        "station": "Social Media Wing • Avatar Lab",
        "avatar": "🎭",
        "color": "fuchsia",
        "default_activity": "Curating Google Photos & Loki's Animated Avatar Pack",
    },
    {
        "id": "content_producer",
        "name": "Leo Bennett",
        "role": "Multi-Platform Content Producer",
        "station": "Social Media Wing • Render Bay",
        "avatar": "🎬",
        "color": "orange",
        "default_activity": "Rendering 4:5 carousels & 9:16 talking-avatar Reels",
    },
    {
        "id": "social_ops",
        "name": "Priya Nair",
        "role": "Social Analytics, Cadence & Approval Desk",
        "station": "Social Media Wing • Analytics Hub",
        "avatar": "📈",
        "color": "lime",
        "default_activity": "Optimizing Pacific Time cadence & Postiz approval queue",
    },
    {
        "id": "seo_strategist",
        "name": "Samira Patel",
        "role": "Technical & On-Page SEO Lead",
        "station": "SEO & Local Search Wing • Site & GSC Lab",
        "avatar": "🔍",
        "color": "indigo",
        "default_activity": "Auditing lokeshchanana.com routes, schemas, sitemap & GSC rankings",
    },
    {
        "id": "gbp_local",
        "name": "Noah Lindqvist",
        "role": "Drive-Assisted GBP & Local Pack Manager",
        "station": "SEO & Local Search Wing • Local Pack Desk",
        "avatar": "📍",
        "color": "emerald",
        "default_activity": "Staging UTM-tagged GBP Drive updates & drafting review replies",
    },
    {
        "id": "innovation_scout",
        "name": "Mateo Cruz",
        "role": "Innovation Scout, Visual Trends Analyst & Quorum Devil's Advocate",
        "station": "Discovery Lab & Red-Team Desk (SEO + Social)",
        "avatar": "🔭",
        "color": "indigo",
        "default_activity": "Scouting web UX, tools & viral Reels visually and red-teaming quorum votes",
    },
]


def get_office_floor_state() -> Dict[str, Any]:
    """
    Computes real-time persona states based on recent events and idle habits.
    """
    flows = get_recent_request_flows(limit=10)
    
    # Check if any flow happened within the last 3 minutes
    now = datetime.utcnow()
    active_agent_names = set()
    
    for f in flows:
        try:
            created_dt = datetime.fromisoformat(f["created_at"].replace("Z", "+00:00")).replace(tzinfo=None)
            diff_sec = (now - created_dt).total_seconds()
            if diff_sec < 180: # Active in last 3 mins
                for a in f.get("agents_involved", []):
                    active_agent_names.add(a.lower())
        except Exception:
            pass

    # Assign dynamic statuses
    agents_state = []
    for p in OFFICE_PERSONAS:
        p_name_lower = p["name"].lower()
        is_active = any(p_name_lower in a or p["id"] in a for a in active_agent_names)
        
        # Idle status variations: coffee break, watercooler, reviewing notes
        minute = now.minute + hash(p["id"]) % 60
        if is_active:
            status = "active"
            status_text = "Processing request..."
            activity = f"Handling live task from recent flow"
        else:
            status = "idle"
            if minute % 4 == 0:
                status_text = "Coffee Break"
                activity = "Grabbing an espresso in the kitchen ☕"
            elif minute % 4 == 1:
                status_text = "Watercooler Chat"
                activity = "Chatting about current Bellevue market trends 🗣️"
            elif minute % 4 == 2:
                status_text = "Desk Research"
                activity = p["default_activity"]
            else:
                status_text = "At Desk"
                activity = "Monitoring incoming queue & reviewing logs 📖"

        agents_state.append({
            **p,
            "status": status,
            "status_text": status_text,
            "current_activity": activity,
        })

    return {
        "timestamp": now.isoformat() + "Z",
        "agents": agents_state,
        "recent_flows": flows,
    }


def is_communication_processed(message_id: str) -> bool:
    if not message_id:
        return False
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM processed_communications WHERE message_id = ?", (message_id,))
    row = cur.fetchone()
    conn.close()
    return bool(row)


def record_processed_communication(
    message_id: str,
    source: str,
    sender: str,
    subject: str,
    event_type: str,
    client_name: Optional[str] = None,
    client_id: Optional[str] = None,
    deal_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    if not message_id:
        return
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    details_str = json.dumps(details or {}) if isinstance(details, dict) else str(details or "")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO processed_communications 
        (message_id, source, sender, subject, event_type, client_name, client_id, deal_id, details, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (message_id, source, sender, subject, event_type, client_name, client_id, deal_id, details_str, now),
    )
    conn.commit()
    conn.close()


# =============================================================================
# Buyer Post-Close Drip Automation State Helpers
# =============================================================================

def enroll_post_close_drip(
    contact_id: str,
    email: str,
    first_name: str,
    last_name: str,
    property_address: str,
    close_date: str,
    is_new_construction: bool = False,
    deal_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Enrolls or updates a buyer contact into the Post-Close Drip Automation.
    """
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    is_new_const_int = 1 if is_new_construction else 0
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO post_close_drips
        (contact_id, deal_id, email, first_name, last_name, property_address, close_date, is_new_construction, status, sent_templates, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', '[]', ?, ?)
        ON CONFLICT(contact_id) DO UPDATE SET
            deal_id=excluded.deal_id,
            email=excluded.email,
            first_name=excluded.first_name,
            last_name=excluded.last_name,
            property_address=excluded.property_address,
            close_date=excluded.close_date,
            is_new_construction=excluded.is_new_construction,
            status='ACTIVE',
            updated_at=excluded.updated_at
        """,
        (contact_id, deal_id, email.lower().strip(), first_name, last_name, property_address, close_date, is_new_const_int, now, now),
    )
    drip_id = cur.lastrowid
    conn.commit()
    conn.close()

    return {
        "ok": True,
        "drip_id": drip_id,
        "contact_id": contact_id,
        "email": email.lower().strip(),
        "close_date": close_date,
        "is_new_construction": bool(is_new_construction),
        "status": "ACTIVE",
    }


def get_active_post_close_drips() -> List[Dict[str, Any]]:
    """
    Returns all active buyer post-close drip enrollments.
    """
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, contact_id, deal_id, email, first_name, last_name, property_address, 
               close_date, is_new_construction, status, sent_templates, created_at, updated_at
        FROM post_close_drips
        WHERE status = 'ACTIVE'
        ORDER BY id ASC
        """
    )
    rows = cur.fetchall()
    conn.close()

    results = []
    for r in rows:
        item = dict(r)
        item["is_new_construction"] = bool(item["is_new_construction"])
        try:
            item["sent_templates"] = json.loads(item["sent_templates"])
        except Exception:
            item["sent_templates"] = []
        results.append(item)
    return results


def get_post_close_drip_by_contact(contact_id_or_email: str) -> Optional[Dict[str, Any]]:
    """
    Retrieves a drip enrollment by contact_id or email.
    """
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, contact_id, deal_id, email, first_name, last_name, property_address, 
               close_date, is_new_construction, status, sent_templates, created_at, updated_at
        FROM post_close_drips
        WHERE contact_id = ? OR email = ?
        LIMIT 1
        """,
        (contact_id_or_email, contact_id_or_email.lower().strip()),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    item = dict(row)
    item["is_new_construction"] = bool(item["is_new_construction"])
    try:
        item["sent_templates"] = json.loads(item["sent_templates"])
    except Exception:
        item["sent_templates"] = []
    return item


def record_post_close_drip_send(
    drip_id: int,
    contact_id: str,
    template_id: int,
    day_offset: int,
    status: str = "SENT",
    details: str = "",
) -> None:
    """
    Logs an email send and appends the template_id to sent_templates.
    """
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # 1. Log entry
    cur.execute(
        """
        INSERT INTO post_close_drip_logs
        (drip_id, contact_id, template_id, day_offset, sent_at, status, response_details)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (drip_id, contact_id, template_id, day_offset, now, status, details),
    )

    # 2. Update sent_templates in post_close_drips
    cur.execute("SELECT sent_templates FROM post_close_drips WHERE id = ?", (drip_id,))
    row = cur.fetchone()
    sent_list = []
    if row and row[0]:
        try:
            sent_list = json.loads(row[0])
        except Exception:
            sent_list = []
    if template_id not in sent_list:
        sent_list.append(template_id)
        cur.execute(
            "UPDATE post_close_drips SET sent_templates = ?, updated_at = ? WHERE id = ?",
            (json.dumps(sent_list), now, drip_id),
        )

    conn.commit()
    conn.close()


def cancel_post_close_drip(contact_id_or_email: str) -> bool:
    """
    Cancels or unsubscribes a contact from the drip automation.
    """
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE post_close_drips
        SET status = 'CANCELLED', updated_at = ?
        WHERE contact_id = ? OR email = ?
        """,
        (now, contact_id_or_email, contact_id_or_email.lower().strip()),
    )
    changed = cur.rowcount > 0
    conn.commit()
    conn.close()
    return changed


def is_drive_bill_processed(file_id: str) -> bool:
    """Checks if a Google Drive bill file has already been processed into Bigcapital."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id FROM processed_drive_bills WHERE file_id = ?", (file_id,))
    row = cur.fetchone()
    conn.close()
    return row is not None


def record_processed_drive_bill(
    file_id: str,
    file_name: str,
    vendor_name: str,
    amount: float,
    bill_date: str,
    bill_id: Optional[int] = None,
    status: str = "PROCESSED",
    details: Optional[str] = None,
) -> int:
    """Records or updates a processed Google Drive bill record in the local database."""
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO processed_drive_bills (file_id, file_name, vendor_name, amount, bill_date, bill_id, status, details, processed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(file_id) DO UPDATE SET
            file_name = excluded.file_name,
            vendor_name = excluded.vendor_name,
            amount = excluded.amount,
            bill_date = excluded.bill_date,
            bill_id = excluded.bill_id,
            status = excluded.status,
            details = excluded.details,
            processed_at = excluded.processed_at
        """,
        (file_id, file_name, vendor_name, amount, bill_date, bill_id, status, details, now),
    )
    last_id = cur.lastrowid
    conn.commit()
    conn.close()
    return last_id


def list_processed_drive_bills(limit: int = 50) -> List[Dict[str, Any]]:
    """Returns recent processed Google Drive bills from the database."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM processed_drive_bills ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_processed_drive_bill(file_id: str) -> bool:
    """Removes a processed drive bill entry (e.g. for re-processing or test cleanup)."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM processed_drive_bills WHERE file_id = ?", (file_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def is_email_bill_processed(message_id: str) -> bool:
    """Checks if an email bill/statement has already been processed into Bigcapital."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id FROM processed_email_bills WHERE message_id = ?", (message_id,))
    row = cur.fetchone()
    conn.close()
    return row is not None


def record_processed_email_bill(
    message_id: str,
    sender: str,
    subject: str,
    vendor_name: str,
    amount: float,
    bill_date: str,
    due_date: Optional[str] = None,
    bill_id: Optional[int] = None,
    status: str = "PROCESSED",
    details: Optional[str] = None,
) -> int:
    """Records or updates a processed email bill record in the local database."""
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO processed_email_bills (message_id, sender, subject, vendor_name, amount, bill_date, due_date, bill_id, status, details, processed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(message_id) DO UPDATE SET
            sender = excluded.sender,
            subject = excluded.subject,
            vendor_name = excluded.vendor_name,
            amount = excluded.amount,
            bill_date = excluded.bill_date,
            due_date = excluded.due_date,
            bill_id = excluded.bill_id,
            status = excluded.status,
            details = excluded.details,
            processed_at = excluded.processed_at
        """,
        (message_id, sender, subject, vendor_name, amount, bill_date, due_date or bill_date, bill_id, status, details, now),
    )
    last_id = cur.lastrowid
    conn.commit()
    conn.close()
    return last_id


def list_processed_email_bills(limit: int = 50) -> List[Dict[str, Any]]:
    """Returns recent processed email bills from the database."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM processed_email_bills ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_processed_email_bill(message_id: str) -> bool:
    """Removes a processed email bill entry (e.g. for re-processing or testing)."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM processed_email_bills WHERE message_id = ?", (message_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def log_ha_health_event(
    status: str,
    ha_version: Optional[str] = None,
    total_entities: int = 0,
    critical_unavailable: int = 0,
    broken_automations: int = 0,
    persistent_alerts: int = 0,
    issues: Optional[List[Dict[str, Any]]] = None,
    actions_taken: Optional[List[Dict[str, Any]]] = None,
    summary: Optional[str] = None,
) -> int:
    """Persists a Home Assistant health audit / auto-heal event in agent_system.db."""
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO ha_health_logs (
            status, ha_version, total_entities, critical_unavailable,
            broken_automations, persistent_alerts, issues_json,
            actions_taken_json, summary, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            status,
            ha_version,
            total_entities,
            critical_unavailable,
            broken_automations,
            persistent_alerts,
            json.dumps(issues or []),
            json.dumps(actions_taken or []),
            summary or "",
            now,
        ),
    )
    row_id = cur.lastrowid
    conn.commit()
    conn.close()
    return row_id


def list_ha_health_logs(limit: int = 20) -> List[Dict[str, Any]]:
    """Returns recent Home Assistant health & remediation logs."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM ha_health_logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_processed_email_bill(message_id: str) -> Optional[Dict[str, Any]]:
    """Returns an existing processed_email_bills row by message_id."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM processed_email_bills WHERE message_id = ?", (message_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_processed_drive_bill(file_id: str) -> Optional[Dict[str, Any]]:
    """Returns an existing processed_drive_bills row by file_id."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM processed_drive_bills WHERE file_id = ?", (file_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def upsert_tax_audit_entry(
    reference_no: str,
    vendor_name: str,
    bill_date: str,
    due_date: Optional[str] = None,
    subtotal: float = 0.0,
    tax_amount: float = 0.0,
    total_amount: float = 0.0,
    category: str = "General Expense",
    payment_status: str = "PAID",
    payment_method: str = "",
    bigcapital_bill_id: Optional[int] = None,
    bigcapital_payment_id: Optional[int] = None,
    proof_status: str = "VERIFIED_RECEIPT",
    proof_path: str = "",
    proof_sha256: str = "",
    gdrive_file_id: str = "",
    gdrive_folder_id: str = "1x3OD-FQAHWMyQnXEGal6WLj8-cHKFtYo",
    source_type: str = "email",
    source_id: str = "",
    audit_notes: str = "",
) -> int:
    """Upserts a canonical expense/audit record into tax_audit_ledger."""
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO tax_audit_ledger (
            reference_no, vendor_name, bill_date, due_date, subtotal, tax_amount,
            total_amount, category, payment_status, payment_method,
            bigcapital_bill_id, bigcapital_payment_id, proof_status, proof_path,
            proof_sha256, gdrive_file_id, gdrive_folder_id, source_type,
            source_id, audit_notes, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(reference_no) DO UPDATE SET
            vendor_name = excluded.vendor_name,
            bill_date = excluded.bill_date,
            due_date = excluded.due_date,
            subtotal = excluded.subtotal,
            tax_amount = excluded.tax_amount,
            total_amount = excluded.total_amount,
            category = excluded.category,
            payment_status = excluded.payment_status,
            payment_method = excluded.payment_method,
            bigcapital_bill_id = COALESCE(excluded.bigcapital_bill_id, tax_audit_ledger.bigcapital_bill_id),
            bigcapital_payment_id = COALESCE(excluded.bigcapital_payment_id, tax_audit_ledger.bigcapital_payment_id),
            proof_status = excluded.proof_status,
            proof_path = CASE WHEN excluded.proof_path != '' THEN excluded.proof_path ELSE tax_audit_ledger.proof_path END,
            proof_sha256 = CASE WHEN excluded.proof_sha256 != '' THEN excluded.proof_sha256 ELSE tax_audit_ledger.proof_sha256 END,
            gdrive_file_id = CASE WHEN excluded.gdrive_file_id != '' THEN excluded.gdrive_file_id ELSE tax_audit_ledger.gdrive_file_id END,
            gdrive_folder_id = excluded.gdrive_folder_id,
            source_type = excluded.source_type,
            source_id = excluded.source_id,
            audit_notes = excluded.audit_notes,
            updated_at = excluded.updated_at
        """,
        (
            reference_no,
            vendor_name,
            bill_date,
            due_date or bill_date,
            round(float(subtotal or 0.0), 2),
            round(float(tax_amount or 0.0), 2),
            round(float(total_amount or 0.0), 2),
            category,
            payment_status,
            payment_method,
            bigcapital_bill_id,
            bigcapital_payment_id,
            proof_status,
            proof_path,
            proof_sha256,
            gdrive_file_id,
            gdrive_folder_id,
            source_type,
            source_id,
            audit_notes,
            now,
        ),
    )
    row_id = cur.lastrowid
    conn.commit()
    conn.close()
    return row_id


def get_tax_audit_entry(reference_no: str) -> Optional[Dict[str, Any]]:
    """Fetches a tax_audit_ledger entry by canonical reference_no."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM tax_audit_ledger WHERE reference_no = ?", (reference_no,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def list_tax_audit_ledger(limit: int = 200) -> List[Dict[str, Any]]:
    """Lists all entries in tax_audit_ledger ordered by bill_date DESC."""
    init_store()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM tax_audit_ledger ORDER BY bill_date DESC, id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def log_tax_audit_report(
    auditor_name: str,
    audit_status: str,
    total_bills_checked: int,
    verified_count: int,
    flagged_count: int,
    duplicates_found: int,
    unsettled_paid_found: int,
    findings: List[Dict[str, Any]],
    summary: str,
) -> int:
    """Logs an independent CPA/TaxMan audit report from Victor Sterling."""
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO tax_audit_reports (
            auditor_name, audit_status, total_bills_checked, verified_count,
            flagged_count, duplicates_found, unsettled_paid_found,
            findings_json, summary, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            auditor_name,
            audit_status,
            total_bills_checked,
            verified_count,
            flagged_count,
            duplicates_found,
            unsettled_paid_found,
            json.dumps(findings),
            summary,
            now,
        ),
    )
    row_id = cur.lastrowid
    conn.commit()
    conn.close()
    return row_id


# =============================================================================
# v2.0 State Helpers: HITL Approvals, Todo Plans, Artifacts, Compaction & Search Quota
# =============================================================================

def create_pending_approval(
    approval_id: str,
    session_id: str,
    task_id: str,
    agent_name: str,
    tool_name: str,
    arguments: Dict[str, Any],
    summary: str,
) -> Dict[str, Any]:
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    args_json = json.dumps(arguments or {})
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO pending_approvals
        (approval_id, session_id, task_id, agent_name, tool_name, arguments_json, summary, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
        """,
        (approval_id, session_id, task_id, agent_name, tool_name, args_json, summary, now),
    )
    conn.commit()
    conn.close()
    return {
        "approval_id": approval_id,
        "session_id": session_id,
        "task_id": task_id,
        "agent_name": agent_name,
        "tool_name": tool_name,
        "arguments": arguments or {},
        "summary": summary,
        "status": "PENDING",
        "created_at": now,
    }


def get_pending_approval(approval_id: str) -> Optional[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT approval_id, session_id, task_id, agent_name, tool_name, arguments_json, summary, status, created_at, resolved_at
        FROM pending_approvals WHERE approval_id = ?
        """,
        (approval_id,),
    )
    r = cur.fetchone()
    conn.close()
    if not r:
        return None
    return {
        "approval_id": r[0],
        "session_id": r[1],
        "task_id": r[2],
        "agent_name": r[3],
        "tool_name": r[4],
        "arguments": json.loads(r[5] or "{}"),
        "summary": r[6],
        "status": r[7],
        "created_at": r[8],
        "resolved_at": r[9],
    }


def resolve_pending_approval(approval_id: str, status: str) -> Optional[Dict[str, Any]]:
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "UPDATE pending_approvals SET status = ?, resolved_at = ? WHERE approval_id = ?",
        (status, now, approval_id),
    )
    conn.commit()
    conn.close()
    return get_pending_approval(approval_id)


def upsert_session_plan(session_id: str, task_id: str, steps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO session_plans (session_id, task_id, steps_json, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(session_id) DO UPDATE SET
            task_id = excluded.task_id,
            steps_json = excluded.steps_json,
            updated_at = excluded.updated_at
        """,
        (session_id, task_id, json.dumps(steps), now),
    )
    conn.commit()
    conn.close()
    return steps


def get_session_plan(session_id: str) -> List[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT steps_json FROM session_plans WHERE session_id = ?", (session_id,))
    r = cur.fetchone()
    conn.close()
    if not r:
        return []
    try:
        return json.loads(r[0] or "[]")
    except Exception:
        return []


def save_tool_artifact(
    artifact_id: str,
    session_id: str,
    tool_name: str,
    full_json: str,
    row_count: int,
    summary: str,
) -> Dict[str, Any]:
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO tool_artifacts
        (artifact_id, session_id, tool_name, full_json, row_count, summary, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (artifact_id, session_id, tool_name, full_json, row_count, summary, now),
    )
    conn.commit()
    conn.close()
    return {"artifact_id": artifact_id, "tool_name": tool_name, "row_count": row_count, "summary": summary}


def get_tool_artifact(artifact_id: str) -> Optional[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT artifact_id, session_id, tool_name, full_json, row_count, summary, created_at
        FROM tool_artifacts WHERE artifact_id = ?
        """,
        (artifact_id,),
    )
    r = cur.fetchone()
    conn.close()
    if not r:
        return None
    return {
        "artifact_id": r[0],
        "session_id": r[1],
        "tool_name": r[2],
        "full_json": r[3],
        "row_count": r[4],
        "summary": r[5],
        "created_at": r[6],
    }


def get_session_summary(session_id: str) -> Optional[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT summary, compacted_up_to_id, updated_at FROM session_summaries WHERE session_id = ?",
        (session_id,),
    )
    r = cur.fetchone()
    conn.close()
    if not r:
        return None
    return {"summary": r[0], "compacted_up_to_id": r[1], "updated_at": r[2]}


def upsert_session_summary(session_id: str, summary: str, compacted_up_to_id: int) -> None:
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO session_summaries (session_id, summary, compacted_up_to_id, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(session_id) DO UPDATE SET
            summary = excluded.summary,
            compacted_up_to_id = excluded.compacted_up_to_id,
            updated_at = excluded.updated_at
        """,
        (session_id, summary, compacted_up_to_id, now),
    )
    conn.commit()
    conn.close()


def reserve_search_quota(
    provider: str,
    credits: int = 1,
    monthly_limit: int = 900,
    daily_limit: int = 35,
) -> Dict[str, Any]:
    """
    Atomically reserves free-tier search quota in SQLite BEFORE any external API request.
    Hard-blocks if daily or monthly free-tier safety cap would be exceeded.
    """
    init_store()
    now_dt = datetime.utcnow()
    month_key = now_dt.strftime("%Y-%m")
    day_key = now_dt.strftime("%Y-%m-%d")
    now = now_dt.isoformat() + "Z"

    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()
        cur.execute(
            "SELECT COALESCE(SUM(credits_used), 0) FROM search_quota_usage WHERE provider = ? AND month_key = ?",
            (provider, month_key),
        )
        month_used = int(cur.fetchone()[0] or 0)

        cur.execute(
            "SELECT COALESCE(credits_used, 0) FROM search_quota_usage WHERE provider = ? AND day_key = ?",
            (provider, day_key),
        )
        row_day = cur.fetchone()
        day_used = int(row_day[0] or 0) if row_day else 0

        if month_used + credits > monthly_limit or day_used + credits > daily_limit:
            conn.rollback()
            return {
                "allowed": False,
                "provider": provider,
                "month_used": month_used,
                "monthly_limit": monthly_limit,
                "day_used": day_used,
                "daily_limit": daily_limit,
                "reason": "free_tier_cap_reached",
            }

        cur.execute(
            """
            INSERT INTO search_quota_usage (provider, month_key, day_key, credits_used, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(provider, day_key) DO UPDATE SET
                credits_used = search_quota_usage.credits_used + excluded.credits_used,
                updated_at = excluded.updated_at
            """,
            (provider, month_key, day_key, credits, now),
        )
        conn.commit()
        return {
            "allowed": True,
            "provider": provider,
            "month_used": month_used + credits,
            "monthly_limit": monthly_limit,
            "day_used": day_used + credits,
            "daily_limit": daily_limit,
        }
    finally:
        conn.close()


def get_search_quota_status(monthly_limit: int = 900, daily_limit: int = 35) -> Dict[str, Any]:
    init_store()
    now_dt = datetime.utcnow()
    month_key = now_dt.strftime("%Y-%m")
    day_key = now_dt.strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    out: Dict[str, Any] = {}
    for provider in ("tavily", "brave"):
        cur.execute(
            "SELECT COALESCE(SUM(credits_used), 0) FROM search_quota_usage WHERE provider = ? AND month_key = ?",
            (provider, month_key),
        )
        m_used = int(cur.fetchone()[0] or 0)
        cur.execute(
            "SELECT COALESCE(credits_used, 0) FROM search_quota_usage WHERE provider = ? AND day_key = ?",
            (provider, day_key),
        )
        r_d = cur.fetchone()
        d_used = int(r_d[0] or 0) if r_d else 0
        out[provider] = {
            "month_used": m_used,
            "monthly_limit": monthly_limit,
            "day_used": d_used,
            "daily_limit": daily_limit,
            "remaining_today": max(0, daily_limit - d_used),
            "remaining_month": max(0, monthly_limit - m_used),
        }
    conn.close()
    return out


def get_cached_search(cache_key: str) -> Optional[Dict[str, Any]]:
    init_store()
    import time as _t
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT response_json, expires_at FROM search_cache WHERE cache_key = ?",
        (cache_key,),
    )
    r = cur.fetchone()
    conn.close()
    if not r or float(r[1]) < _t.time():
        return None
    try:
        return json.loads(r[0])
    except Exception:
        return None


def set_cached_search(cache_key: str, provider: str, query: str, response_data: Dict[str, Any], ttl_seconds: int = 900) -> None:
    init_store()
    import time as _t
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO search_cache (cache_key, provider, query, response_json, expires_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (cache_key, provider, query, json.dumps(response_data), _t.time() + ttl_seconds),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Unified Action Tasks (Hybrid Check-in Dashboard + Google Tasks Sync)
# ---------------------------------------------------------------------------

def _row_to_action_task(row: tuple) -> Dict[str, Any]:
    (
        tid, issue_key, title, description, priority, category, source,
        agent_name, status, auto_resolvable, action_url, metadata,
        google_task_id, google_tasklist_id, resolution_note,
        created_at, updated_at, resolved_at,
    ) = row
    try:
        meta_obj = json.loads(metadata) if metadata else {}
    except Exception:
        meta_obj = {}
    return {
        "id": tid,
        "issue_key": issue_key,
        "title": title,
        "description": description or "",
        "priority": priority or "normal",
        "category": category or "work",
        "source": source or "manual",
        "agent_name": agent_name or "",
        "status": status or "open",
        "auto_resolvable": bool(auto_resolvable),
        "action_url": action_url or "",
        "metadata": meta_obj,
        "google_task_id": google_task_id or "",
        "google_tasklist_id": google_tasklist_id or "",
        "resolution_note": resolution_note or "",
        "created_at": created_at,
        "updated_at": updated_at,
        "resolved_at": resolved_at or "",
    }


_ACTION_TASK_COLS = (
    "id, issue_key, title, description, priority, category, source, "
    "agent_name, status, auto_resolvable, action_url, metadata, "
    "google_task_id, google_tasklist_id, resolution_note, "
    "created_at, updated_at, resolved_at"
)


def get_action_task(task_id_or_key: str) -> Optional[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        f"SELECT {_ACTION_TASK_COLS} FROM action_tasks WHERE id = ? OR issue_key = ?",
        (task_id_or_key, task_id_or_key),
    )
    r = cur.fetchone()
    conn.close()
    return _row_to_action_task(r) if r else None


def upsert_action_task(
    issue_key: str,
    title: str,
    description: str = "",
    priority: str = "normal",
    category: str = "work",
    source: str = "manual",
    agent_name: str = "",
    status: str = "open",
    auto_resolvable: bool = True,
    action_url: str = "",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Creates or updates an action task keyed by `issue_key` (prevents duplicate alerts)."""
    import uuid
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    meta_json = json.dumps(metadata or {})
    prio = priority if priority in ("high", "normal", "low") else "normal"
    st = status if status in ("open", "needs_input", "resolved", "dismissed") else "open"

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(f"SELECT {_ACTION_TASK_COLS} FROM action_tasks WHERE issue_key = ?", (issue_key,))
    existing = cur.fetchone()

    if existing:
        ex = _row_to_action_task(existing)
        # Reopen if it was previously resolved/dismissed and is being re-triggered as open/needs_input
        new_resolved_at = "" if st in ("open", "needs_input") else ex.get("resolved_at", "")
        cur.execute(
            """
            UPDATE action_tasks
            SET title = ?, description = ?, priority = ?, category = ?, source = ?,
                agent_name = ?, status = ?, auto_resolvable = ?, action_url = ?,
                metadata = ?, updated_at = ?, resolved_at = ?
            WHERE id = ?
            """,
            (
                title,
                description or ex["description"],
                prio,
                category or ex["category"],
                source or ex["source"],
                agent_name or ex["agent_name"],
                st,
                1 if auto_resolvable else 0,
                action_url or ex["action_url"],
                meta_json,
                now,
                new_resolved_at,
                ex["id"],
            ),
        )
        tid = ex["id"]
        created_new = ex["status"] in ("resolved", "dismissed") and st in ("open", "needs_input")
    else:
        tid = f"tsk_{uuid.uuid4().hex[:10]}"
        cur.execute(
            """
            INSERT INTO action_tasks (
                id, issue_key, title, description, priority, category, source,
                agent_name, status, auto_resolvable, action_url, metadata,
                google_task_id, google_tasklist_id, resolution_note,
                created_at, updated_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', '', ?, ?, '')
            """,
            (
                tid, issue_key, title, description, prio, category, source,
                agent_name, st, 1 if auto_resolvable else 0, action_url, meta_json,
                now, now,
            ),
        )
        created_new = True

    conn.commit()
    cur.execute(f"SELECT {_ACTION_TASK_COLS} FROM action_tasks WHERE id = ?", (tid,))
    row = cur.fetchone()
    conn.close()
    res = _row_to_action_task(row)
    res["_newly_opened"] = created_new
    return res


def update_action_task_fields(task_id: str, **fields: Any) -> Optional[Dict[str, Any]]:
    init_store()
    allowed = {
        "title", "description", "priority", "category", "status",
        "action_url", "google_task_id", "google_tasklist_id", "resolution_note",
        "resolved_at", "metadata",
    }
    updates = []
    values = []
    for k, v in fields.items():
        if k not in allowed:
            continue
        if k == "metadata" and isinstance(v, dict):
            v = json.dumps(v)
        updates.append(f"{k} = ?")
        values.append(v)
    if not updates:
        return get_action_task(task_id)
    now = datetime.utcnow().isoformat() + "Z"
    updates.append("updated_at = ?")
    values.append(now)
    values.append(task_id)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE action_tasks SET {', '.join(updates)} WHERE id = ? OR issue_key = ?",
        (*values, task_id),
    )
    conn.commit()
    conn.close()
    return get_action_task(task_id)


def resolve_action_task(
    task_id_or_key: str,
    resolution_note: str = "",
    status: str = "resolved",
) -> Optional[Dict[str, Any]]:
    init_store()
    existing = get_action_task(task_id_or_key)
    if not existing:
        return None
    now = datetime.utcnow().isoformat() + "Z"
    st = status if status in ("resolved", "dismissed") else "resolved"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE action_tasks
        SET status = ?, resolution_note = ?, updated_at = ?, resolved_at = ?
        WHERE id = ?
        """,
        (st, resolution_note or existing.get("resolution_note", ""), now, now, existing["id"]),
    )
    conn.commit()
    conn.close()
    return get_action_task(existing["id"])


def list_action_tasks(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    init_store()
    clauses = []
    params: List[Any] = []
    if status:
        if status == "active":
            clauses.append("status IN ('open', 'needs_input')")
        else:
            clauses.append("status = ?")
            params.append(status)
    if priority:
        clauses.append("priority = ?")
        params.append(priority)
    if category:
        clauses.append("category = ?")
        params.append(category)

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = (
        f"SELECT {_ACTION_TASK_COLS} FROM action_tasks {where_sql} "
        "ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END, "
        "updated_at DESC LIMIT ?"
    )
    params.append(limit)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(sql, tuple(params))
    rows = cur.fetchall()
    conn.close()
    return [_row_to_action_task(r) for r in rows]


def list_open_tasks_by_prefix(prefix: str) -> List[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        f"SELECT {_ACTION_TASK_COLS} FROM action_tasks "
        "WHERE issue_key LIKE ? AND status IN ('open', 'needs_input')",
        (f"{prefix}%",),
    )
    rows = cur.fetchall()
    conn.close()
    return [_row_to_action_task(r) for r in rows]


def delete_action_task(task_id: str) -> bool:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM action_tasks WHERE id = ? OR issue_key = ?", (task_id, task_id))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def save_quorum_session(session: Dict[str, Any], votes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Persists a quorum session and all individual agent votes into SQLite."""
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    quorum_id = str(session["quorum_id"])
    created_at = str(session.get("created_at") or now)
    completed_at = str(session.get("completed_at") or now)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO quorum_sessions (
            quorum_id, task_id, initiated_by, decision, options_json,
            context_summary, winning_option, vote_tally_json, avg_scores_json,
            hard_blocked, hard_block_reasons_json, status, tokens_used,
            created_at, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            quorum_id,
            str(session.get("task_id") or ""),
            str(session.get("initiated_by") or "manager"),
            str(session.get("decision") or ""),
            json.dumps(session.get("options") or []),
            str(session.get("context_summary") or "")[:2000],
            str(session.get("winning_option") or ""),
            json.dumps(session.get("vote_tally") or {}),
            json.dumps(session.get("avg_scores") or {}),
            1 if session.get("hard_blocked") else 0,
            json.dumps(session.get("hard_block_reasons") or []),
            str(session.get("status") or "completed"),
            int(session.get("tokens_used") or 0),
            created_at,
            completed_at,
        ),
    )
    cur.execute("DELETE FROM quorum_votes WHERE quorum_id = ?", (quorum_id,))
    for v in votes:
        cur.execute(
            """
            INSERT INTO quorum_votes (
                quorum_id, agent_id, agent_name, vote, scores_json,
                key_insight, caveat, hard_block, abstain, raw_response,
                tokens_used, latency_ms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                quorum_id,
                str(v.get("agent_id") or ""),
                str(v.get("agent_name") or ""),
                str(v.get("vote") or "ABSTAIN"),
                json.dumps(v.get("scores") or {}),
                str(v.get("key_insight") or ""),
                str(v.get("caveat") or ""),
                1 if v.get("hard_block") else 0,
                1 if v.get("abstain") else 0,
                str(v.get("raw_response") or "")[:4000],
                int(v.get("tokens_used") or 0),
                int(v.get("latency_ms") or 0),
                str(v.get("created_at") or completed_at),
            ),
        )
    conn.commit()
    conn.close()
    return {**session, "created_at": created_at, "completed_at": completed_at, "votes": votes}


def _row_to_quorum_session(row: tuple) -> Dict[str, Any]:
    return {
        "quorum_id": row[0],
        "task_id": row[1],
        "initiated_by": row[2],
        "decision": row[3],
        "options": json.loads(row[4] or "[]"),
        "context_summary": row[5],
        "winning_option": row[6],
        "vote_tally": json.loads(row[7] or "{}"),
        "avg_scores": json.loads(row[8] or "{}"),
        "hard_blocked": bool(row[9]),
        "hard_block_reasons": json.loads(row[10] or "[]"),
        "status": row[11],
        "tokens_used": int(row[12] or 0),
        "created_at": row[13],
        "completed_at": row[14],
    }


def list_quorum_sessions(limit: int = 20) -> List[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT quorum_id, task_id, initiated_by, decision, options_json,
               context_summary, winning_option, vote_tally_json, avg_scores_json,
               hard_blocked, hard_block_reasons_json, status, tokens_used,
               created_at, completed_at
        FROM quorum_sessions
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (max(1, min(int(limit), 100)),),
    )
    rows = cur.fetchall()
    conn.close()
    return [_row_to_quorum_session(r) for r in rows]


def get_quorum_session(quorum_id: str) -> Optional[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT quorum_id, task_id, initiated_by, decision, options_json,
               context_summary, winning_option, vote_tally_json, avg_scores_json,
               hard_blocked, hard_block_reasons_json, status, tokens_used,
               created_at, completed_at
        FROM quorum_sessions
        WHERE quorum_id = ?
        """,
        (quorum_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return None
    session = _row_to_quorum_session(row)
    cur.execute(
        """
        SELECT agent_id, agent_name, vote, scores_json, key_insight,
               caveat, hard_block, abstain, raw_response, tokens_used,
               latency_ms, created_at
        FROM quorum_votes
        WHERE quorum_id = ?
        ORDER BY id ASC
        """,
        (quorum_id,),
    )
    vote_rows = cur.fetchall()
    conn.close()
    session["votes"] = [
        {
            "agent_id": vr[0],
            "agent_name": vr[1],
            "vote": vr[2],
            "scores": json.loads(vr[3] or "{}"),
            "key_insight": vr[4],
            "caveat": vr[5],
            "hard_block": bool(vr[6]),
            "abstain": bool(vr[7]),
            "raw_response": vr[8],
            "tokens_used": int(vr[9] or 0),
            "latency_ms": int(vr[10] or 0),
            "created_at": vr[11],
        }
        for vr in vote_rows
    ]
    return session


def save_discovery_idea(idea: Dict[str, Any]) -> Dict[str, Any]:
    """Inserts or updates a discovery idea proposed by innovation_scout."""
    init_store()
    now = datetime.utcnow().isoformat() + "Z"
    idea_id = str(idea["idea_id"])
    created_at = str(idea.get("created_at") or now)
    updated_at = now
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO discovery_ideas (
            idea_id, discovered_by, target_team, category, title, source_url,
            visual_summary, visual_artifact_path, proposal, quorum_id,
            decision, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            idea_id,
            str(idea.get("discovered_by") or "innovation_scout"),
            str(idea.get("target_team") or "both"),
            str(idea.get("category") or "website_feature"),
            str(idea.get("title") or ""),
            str(idea.get("source_url") or ""),
            str(idea.get("visual_summary") or "")[:4000],
            str(idea.get("visual_artifact_path") or ""),
            str(idea.get("proposal") or "")[:6000],
            str(idea.get("quorum_id") or ""),
            str(idea.get("decision") or "pending"),
            created_at,
            updated_at,
        ),
    )
    conn.commit()
    conn.close()
    return {**idea, "created_at": created_at, "updated_at": updated_at}


def list_discovery_ideas(target_team: Optional[str] = None, limit: int = 25) -> List[Dict[str, Any]]:
    init_store()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    lim = max(1, min(int(limit), 100))
    if target_team and target_team.strip().lower() in ("seo", "social", "both"):
        cur.execute(
            """
            SELECT idea_id, discovered_by, target_team, category, title, source_url,
                   visual_summary, visual_artifact_path, proposal, quorum_id,
                   decision, created_at, updated_at
            FROM discovery_ideas
            WHERE target_team = ? OR target_team = 'both'
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (target_team.strip().lower(), lim),
        )
    else:
        cur.execute(
            """
            SELECT idea_id, discovered_by, target_team, category, title, source_url,
                   visual_summary, visual_artifact_path, proposal, quorum_id,
                   decision, created_at, updated_at
            FROM discovery_ideas
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (lim,),
        )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "idea_id": r[0],
            "discovered_by": r[1],
            "target_team": r[2],
            "category": r[3],
            "title": r[4],
            "source_url": r[5],
            "visual_summary": r[6],
            "visual_artifact_path": r[7],
            "proposal": r[8],
            "quorum_id": r[9],
            "decision": r[10],
            "created_at": r[11],
            "updated_at": r[12],
        }
        for r in rows
    ]






