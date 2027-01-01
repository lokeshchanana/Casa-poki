"""
Unified Hybrid Action Center & Google Tasks Sync
================================================
Central task & escalation engine for Casa-poki agents and Lokesh's daily work:
  1. Stores rich tasks in SQLite (`action_tasks` in agent_system.db) with priority,
     category, source, agent_name, deterministic `issue_key` deduplication, and
     auto-resolution tracking.
  2. Automatically mirrors High Priority, Needs-Input, and Agent/Infra/HA blocker
     tasks to Google Tasks ("Casa-Poki Agent Alerts") so Lokesh gets native phone
     alerts even if local services go offline.
  3. Auto-resolves tasks in BOTH SQLite and Google Tasks when underlying issues
     recover (e.g. Uptime Kuma UP, HA healthy, unread Gmail answered).
  4. Supports two-way completion sync from Google Tasks -> Check-in Dashboard.
"""

import hashlib
import logging
import re
from typing import Any, Dict, List, Optional

from state_store import (
    get_action_task,
    list_action_tasks,
    list_open_tasks_by_prefix,
    resolve_action_task,
    update_action_task_fields,
    upsert_action_task,
)
import workspace_tools

logger = logging.getLogger("task_hub")

URGENT_KEYWORDS = (
    "urgent", "asap", "immediately", "action required", "past due", "overdue",
    "escrow", "closing", "inspection", "earnest", "offer", "counteroffer",
    "addendum", "lender", "underwriting", "wire", "title", "sign", "docusign",
    "showing", "tour", "client", "lead", "down", "failed", "offline", "522",
)

NOISE_SENDERS = (
    "noreply@", "no-reply@", "newsletter@", "notifications@", "mailer-daemon",
    "marketing@", "updates@", "digest@", "promo@",
)

IGNORED_EMAIL_SUBJECT_PATTERNS = (
    "your showing confirmed",
    "your showing request viewed",
    "feedback requested",
    "appointment reminder",
)


def _should_sync_to_google(
    priority: str,
    category: str,
    status: str,
    explicit_sync: Optional[bool] = None,
) -> bool:
    if explicit_sync is not None:
        return explicit_sync
    if status == "needs_input":
        return True
    if priority == "high":
        return True
    if category in ("agent_blocker", "infra", "ha"):
        return True
    return False


def _format_google_notes(task: Dict[str, Any]) -> str:
    parts = []
    if task.get("priority"):
        parts.append(f"Priority: {task['priority'].upper()}")
    if task.get("category") or task.get("source"):
        parts.append(f"Source: {task.get('category', '')} / {task.get('source', '')}".strip(" /"))
    if task.get("agent_name"):
        parts.append(f"Agent: {task['agent_name']}")
    if task.get("description"):
        parts.append("")
        parts.append(task["description"])
    if task.get("action_url"):
        parts.append("")
        parts.append(f"Link: {task['action_url']}")
    parts.append("")
    parts.append(f"Key: {task.get('issue_key', '')}")
    return "\n".join(parts).strip()


async def _push_task_to_google(task: Dict[str, Any]) -> Dict[str, Any]:
    """Creates or updates the linked Google Task for `task`."""
    if not workspace_tools.has_tasks_scope():
        return {
            "ok": False,
            "skipped": True,
            "needs_reauth": True,
            "reason": "Google Tasks scope not authorized yet.",
        }

    title_prefix = "[HIGH] " if task.get("priority") == "high" else ""
    gt_title = f"{title_prefix}{task['title']}"
    gt_notes = _format_google_notes(task)

    existing_gt_id = task.get("google_task_id") or ""
    existing_tl_id = task.get("google_tasklist_id") or None

    if existing_gt_id:
        res = await workspace_tools.tasks_update_item(
            task_id=existing_gt_id,
            title=gt_title,
            notes=gt_notes,
            status="needsAction",
            tasklist_id=existing_tl_id,
        )
        if res.get("ok"):
            return {"ok": True, "action": "updated", "google_task_id": existing_gt_id}
        # If task was deleted in Google Tasks, fall through and recreate it
        if res.get("status_code") not in (404, 410):
            return res

    created = await workspace_tools.tasks_create_item(
        title=gt_title,
        notes=gt_notes,
        tasklist_id=existing_tl_id,
    )
    if created.get("ok"):
        gt_task = created.get("task") or {}
        gt_id = gt_task.get("id", "")
        tl_id = created.get("tasklist_id", "")
        if gt_id:
            update_action_task_fields(
                task["id"],
                google_task_id=gt_id,
                google_tasklist_id=tl_id,
            )
            task["google_task_id"] = gt_id
            task["google_tasklist_id"] = tl_id
        return {"ok": True, "action": "created", "google_task_id": gt_id}
    return created


async def create_or_update_task(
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
    sync_to_google: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Creates or updates an action task keyed by `issue_key` and syncs to Google Tasks
    when it is High Priority, Needs Input, or an Agent/Infra/HA blocker.
    """
    task = upsert_action_task(
        issue_key=issue_key,
        title=title,
        description=description,
        priority=priority,
        category=category,
        source=source,
        agent_name=agent_name,
        status=status,
        auto_resolvable=auto_resolvable,
        action_url=action_url,
        metadata=metadata,
    )

    google_sync: Dict[str, Any] = {"ok": True, "skipped": True, "reason": "not_required"}
    if _should_sync_to_google(task["priority"], task["category"], task["status"], sync_to_google):
        try:
            google_sync = await _push_task_to_google(task)
        except Exception as e:
            logger.warning("Google Tasks sync failed for %s: %s", issue_key, e)
            google_sync = {"ok": False, "error": str(e)}

    return {"ok": True, "task": task, "google_sync": google_sync}


async def auto_resolve_task(
    task_id_or_key: str,
    resolution_note: str = "Automatically resolved.",
    status: str = "resolved",
) -> Dict[str, Any]:
    """Marks a task resolved in SQLite and completes its linked Google Task if present."""
    existing = get_action_task(task_id_or_key)
    if not existing:
        return {"ok": False, "not_found": True, "key": task_id_or_key}

    if existing.get("status") in ("resolved", "dismissed") and status == existing.get("status"):
        return {"ok": True, "task": existing, "already_resolved": True}

    updated = resolve_action_task(
        task_id_or_key=existing["id"],
        resolution_note=resolution_note,
        status=status,
    )

    google_sync: Dict[str, Any] = {"ok": True, "skipped": True}
    gt_id = existing.get("google_task_id") or ""
    tl_id = existing.get("google_tasklist_id") or None
    if gt_id and workspace_tools.has_tasks_scope():
        try:
            google_sync = await workspace_tools.tasks_complete_item(
                task_id=gt_id,
                resolution_note=resolution_note,
                tasklist_id=tl_id,
            )
        except Exception as e:
            logger.warning("Failed to complete Google Task %s: %s", gt_id, e)
            google_sync = {"ok": False, "error": str(e)}

    return {"ok": True, "task": updated, "google_sync": google_sync}


async def reopen_task(task_id_or_key: str) -> Dict[str, Any]:
    existing = get_action_task(task_id_or_key)
    if not existing:
        return {"ok": False, "not_found": True}
    updated = update_action_task_fields(
        existing["id"],
        status="open",
        resolved_at="",
        resolution_note="",
    )
    if updated and updated.get("google_task_id") and workspace_tools.has_tasks_scope():
        await workspace_tools.tasks_update_item(
            task_id=updated["google_task_id"],
            status="needsAction",
            tasklist_id=updated.get("google_tasklist_id") or None,
        )
    return {"ok": True, "task": updated}


async def resolve_tasks_by_prefix(prefix: str, resolution_note: str = "Condition cleared.") -> List[Dict[str, Any]]:
    open_tasks = list_open_tasks_by_prefix(prefix)
    results = []
    for t in open_tasks:
        if t.get("auto_resolvable", True):
            res = await auto_resolve_task(t["id"], resolution_note=resolution_note)
            results.append(res)
    return results


async def sync_with_google_tasks() -> Dict[str, Any]:
    """
    Two-way sync:
      1. If Lokesh completed a linked task in Google Tasks, mark it resolved locally.
      2. If any active high-priority/needs_input/blocker task lacks a google_task_id, push it now.
    """
    if not workspace_tools.has_tasks_scope():
        return {
            "ok": False,
            "needs_reauth": True,
            "error": "Google Tasks scope not authorized yet. Visit /api/manager/workspace/oauth/url.",
        }

    gt_list = await workspace_tools.tasks_list_items(show_completed=True)
    if not gt_list.get("ok"):
        return gt_list

    gt_by_id = {item["id"]: item for item in gt_list.get("items", []) if item.get("id")}
    active_tasks = list_action_tasks(status="active", limit=200)

    resolved_from_google = 0
    pushed_to_google = 0

    for t in active_tasks:
        gt_id = t.get("google_task_id") or ""
        if gt_id and gt_id in gt_by_id:
            gt_item = gt_by_id[gt_id]
            if gt_item.get("status") == "completed":
                resolve_action_task(
                    t["id"],
                    resolution_note="Completed in Google Tasks.",
                    status="resolved",
                )
                resolved_from_google += 1
        elif not gt_id and _should_sync_to_google(t["priority"], t["category"], t["status"]):
            push_res = await _push_task_to_google(t)
            if push_res.get("ok"):
                pushed_to_google += 1

    return {
        "ok": True,
        "resolved_from_google": resolved_from_google,
        "pushed_to_google": pushed_to_google,
        "google_tasks_checked": len(gt_by_id),
    }


async def scan_gmail_for_action_tasks(max_results: int = 12) -> Dict[str, Any]:
    """
    Scans unread primary inbox emails via Google Workspace Gmail tools.
    Creates/updates `gmail:<msg_id>` tasks for actionable emails and auto-resolves
    any open `gmail:*` tasks whose messages are no longer unread.
    """
    list_res = await workspace_tools.workspace_gmail_list(
        query="is:unread in:inbox -category:promotions -category:social",
        max_results=max_results,
    )
    if not list_res.get("ok"):
        return list_res

    messages = list_res.get("messages") or []
    unread_ids = set()
    created_or_updated = 0

    for msg in messages:
        msg_id = msg.get("id") or ""
        if not msg_id:
            continue
        unread_ids.add(msg_id)
        detail = await workspace_tools.workspace_gmail_read(msg_id)
        if not detail.get("ok"):
            continue

        sender = (detail.get("from") or "").strip()
        subject = (detail.get("subject") or "(No Subject)").strip()
        snippet = (detail.get("snippet") or "").strip()
        sender_lower = sender.lower()

        if any(noise in sender_lower for noise in NOISE_SENDERS):
            continue

        subject_lower = subject.lower()
        if any(pat in subject_lower for pat in IGNORED_EMAIL_SUBJECT_PATTERNS):
            continue

        blob = f"{subject} {snippet}".lower()
        is_urgent = any(k in blob for k in URGENT_KEYWORDS)
        priority = "high" if is_urgent else "normal"

        await create_or_update_task(
            issue_key=f"gmail:{msg_id}",
            title=f"Email: {subject[:110]}",
            description=f"From: {sender}\n\n{snippet[:400]}",
            priority=priority,
            category="gmail",
            source="gmail_monitor",
            agent_name="Silas Drake",
            status="open",
            auto_resolvable=True,
            action_url=f"https://mail.google.com/mail/u/0/#inbox/{msg_id}",
            metadata={"message_id": msg_id, "sender": sender},
        )
        created_or_updated += 1

    # Auto-resolve any open gmail:* tasks that are no longer unread
    auto_resolved = 0
    for open_t in list_open_tasks_by_prefix("gmail:"):
        m_id = open_t["issue_key"].split("gmail:", 1)[1]
        if m_id not in unread_ids:
            await auto_resolve_task(
                open_t["id"],
                resolution_note="Email was read/archived in Gmail.",
            )
            auto_resolved += 1

    return {
        "ok": True,
        "unread_scanned": len(messages),
        "tasks_upserted": created_or_updated,
        "auto_resolved": auto_resolved,
    }


async def ingest_sms_task(
    sender: str,
    message: str,
    priority: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Ingests an inbound SMS webhook payload into the unified action_tasks pipeline."""
    clean_sender = (sender or "Unknown").strip()
    clean_msg = (message or "").strip()
    if not clean_msg:
        return {"ok": False, "error": "Empty SMS message."}

    digest = hashlib.sha1(f"{clean_sender}:{clean_msg[:120]}".encode("utf-8")).hexdigest()[:10]
    inferred_urgent = any(k in clean_msg.lower() for k in URGENT_KEYWORDS)
    prio = priority if priority in ("high", "normal", "low") else ("high" if inferred_urgent else "normal")

    preview = re.sub(r"\s+", " ", clean_msg)[:90]
    return await create_or_update_task(
        issue_key=f"sms:{clean_sender}:{digest}",
        title=f"SMS from {clean_sender}: {preview}",
        description=clean_msg,
        priority=prio,
        category="sms",
        source="sms_monitor",
        agent_name="Miles Miller",
        status="needs_input" if prio == "high" else "open",
        auto_resolvable=False,
        metadata={"sender": clean_sender, **(metadata or {})},
    )
