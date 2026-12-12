import asyncio
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from infra_tools import (
    check_uptime_kuma,
    handle_infra_alert,
    list_docker_containers,
    restart_container,
)
from multimodal import save_and_extract_attachment
from n8n_catalog import get_n8n_workflows
from orchestrator import (
    DEFAULT_MODEL,
    DEFAULT_TASK_BUDGET,
    resume_approved_tool,
    run_multi_agent_pipeline,
)
from state_store import (
    add_lesson,
    cancel_post_close_drip,
    clear_chat_history,
    delete_lesson,
    get_chat_history,
    get_office_floor_state,
    get_recent_request_flows,
    get_request_flow_stats,
    get_system_summary,
    init_store,
    list_chat_sessions,
)
import vector_memory
from webhooks import (
    handle_bill_intake,
    handle_communication_intake,
    handle_open_house_sign_in,
    handle_payment_intake,
    handle_website_contact,
    sync_email_lifecycle_updates,
)
from tools import (
    _direct_enroll_buyer_post_close,
    _direct_list_post_close_drips,
    _direct_process_post_close_drips,
)
import social_db
from social_router import router as social_router
from webhooks_router import router as webhooks_router
from brevo_sync import sync_twenty_to_brevo
from workspace_tools import exchange_workspace_code, get_workspace_auth_url, get_workspace_status

app = FastAPI(title="Multi-Agent Manager Hub (Manager + IT + Auditor + Social Studio)")
app.include_router(social_router)
app.include_router(webhooks_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    chatInput: str
    sessionId: Optional[str] = "manager_default"
    tokenBudget: Optional[int] = DEFAULT_TASK_BUDGET
    attachments: Optional[List[Dict[str, Any]]] = None


class ApprovalRequest(BaseModel):
    approvalId: str
    decision: str
    editedArgs: Optional[Dict[str, Any]] = None


class LessonRequest(BaseModel):
    agent_name: str
    rule: str


class HealRequest(BaseModel):
    container_name: str


class MemoryStoreRequest(BaseModel):
    agent_id: str = "manager"
    content: str
    category: str = "domain_knowledge"


class MemoryQueryRequest(BaseModel):
    query: str
    agent_id: Optional[str] = None
    category: Optional[str] = None
    top_k: Optional[int] = 4


@app.on_event("startup")
def on_startup() -> None:
    init_store()
    social_db.init_social_db()
    vector_memory.init_vector_memory_db()
    import seo_tools
    seo_tools.init_seo_db()
    asyncio.create_task(_post_close_scheduler_loop())
    asyncio.create_task(_email_lifecycle_scheduler_loop())
    asyncio.create_task(_dream_loop_scheduler_loop())
    asyncio.create_task(_seo_weekly_audit_loop())
    asyncio.create_task(_rezen_sync_scheduler_loop())


async def _seo_weekly_audit_loop() -> None:
    """
    Weekly automated SEO audit for Samira Patel (seo_strategist) +
    6-hour cleanup of temporary public GBP Drive image permissions.
    """
    import time as _time
    import seo_tools
    import social_gbp_drive

    await asyncio.sleep(90)
    while True:
        try:
            await social_gbp_drive.cleanup_published_gbp_assets(max_age_hours=72)
        except Exception as exc:
            print(f"[gbp_cleanup] error: {exc}")
        try:
            last_ts = seo_tools.get_last_audit_timestamp()
            if last_ts is None or (_time.time() - last_ts) >= 7 * 24 * 3600:
                await seo_tools.audit_website(check_live=True)
        except Exception as exc:
            print(f"[seo_weekly_audit] error: {exc}")
        await asyncio.sleep(6 * 3600)


async def _dream_loop_scheduler_loop() -> None:
    """
    Nightly Dream Loop scheduler for Audrey Chen (auditor): runs every night
    at 02:30 AM America/Los_Angeles to audit daily agent runs, compact
    agent_memory.db, and generate per-agent trainings.
    """
    import dream_loop

    while True:
        wait_secs = dream_loop.seconds_until_next_run(target_hour=2, target_minute=30)
        await asyncio.sleep(wait_secs)
        try:
            await dream_loop.run_dream_loop(hours_back=24)
        except Exception:
            pass


@app.post("/api/manager/dream-loop/run")
async def trigger_dream_loop(hours_back: int = 24) -> dict:
    import dream_loop

    return await dream_loop.run_dream_loop(hours_back=hours_back)


async def _email_lifecycle_scheduler_loop() -> None:
    """
    Background worker that runs once per day (every 24 hours) for Silas Drake + Miles Miller
    to scan lokesh@lokeshchanana.com (last 48h, read-only BODY.PEEK[]) and sync
    real estate lifecycle updates to Twenty CRM.
    """
    await asyncio.sleep(45)
    while True:
        try:
            await sync_email_lifecycle_updates(days_back=2, max_messages=60)
        except Exception:
            pass
        await asyncio.sleep(86400)


@app.post("/api/manager/email/lifecycle-sync")
async def trigger_email_lifecycle_sync(days_back: int = 2) -> dict:
    return await sync_email_lifecycle_updates(days_back=days_back)


async def _post_close_scheduler_loop() -> None:
    """
    Background worker that runs every hour to check active buyer post-close
    drip enrollments and deliver scheduled Brevo templates.
    """
    await asyncio.sleep(15)
    while True:
        try:
            await _direct_process_post_close_drips({})
        except Exception as e:
            pass
        await asyncio.sleep(3600)


async def _rezen_sync_scheduler_loop() -> None:
    """
    Background worker that runs every 6 hours to sync Real Broker (reZEN)
    transactions into Twenty CRM, check closing deadlines, and refresh
    lokeshchanana.com track record stats.
    """
    import rezen_tools

    await asyncio.sleep(60)
    while True:
        try:
            await rezen_tools.sync_rezen_to_twenty()
        except Exception as exc:
            print(f"[rezen_sync] error: {exc}")
        await asyncio.sleep(6 * 3600)


@app.post("/api/manager/rezen/sync")
async def trigger_rezen_sync() -> dict:
    import rezen_tools

    return await rezen_tools.sync_rezen_to_twenty()


@app.get("/api/manager/rezen/financials")
async def get_rezen_financials(reconcile: bool = False) -> dict:
    import rezen_tools

    if reconcile:
        return await rezen_tools.reconcile_rezen_with_bigcapital()
    return await rezen_tools.get_rezen_financial_summary()


@app.get("/api/manager/health")
def health() -> dict:
    return {"status": "ok", "model": DEFAULT_MODEL}


@app.get("/api/manager/dashboard")
def dashboard() -> dict:
    summary = get_system_summary()
    workflows = get_n8n_workflows()
    return {
        "model": DEFAULT_MODEL,
        "workflows": workflows,
        **summary,
    }


@app.get("/api/manager/office/floor-state")
def office_floor_state() -> dict:
    return get_office_floor_state()


@app.get("/api/manager/office/flows")
def office_flows(
    limit: int = 200,
    category: Optional[str] = None,
    exclude_category: Optional[str] = None,
    agent: Optional[str] = None,
    search: Optional[str] = None,
) -> list:
    return get_recent_request_flows(
        limit=limit,
        category=category,
        exclude_category=exclude_category,
        agent=agent,
        search=search,
    )


@app.get("/api/manager/office/flow-stats")
def office_flow_stats() -> dict:
    return get_request_flow_stats()


@app.get("/api/manager/office/containers")
def office_containers() -> dict:
    return list_docker_containers()


@app.get("/api/manager/office/monitors")
def office_monitors() -> dict:
    return check_uptime_kuma()


@app.post("/api/manager/office/heal")
def manual_heal(req: HealRequest) -> dict:
    res = restart_container(req.container_name)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@app.post("/api/manager/lessons")
def create_lesson(req: LessonRequest) -> dict:
    saved = add_lesson(req.agent_name, req.rule, source="manual_ui")
    return {"ok": True, "lesson": saved}


@app.delete("/api/manager/lessons/{lesson_id}")
def remove_lesson(lesson_id: int) -> dict:
    deleted = delete_lesson(lesson_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return {"ok": True}


# =============================================================================
# Vector Memory Database Endpoints
# =============================================================================

@app.get("/api/manager/memory/stats")
def memory_stats() -> dict:
    return vector_memory.get_memory_stats()


@app.post("/api/manager/memory/store")
def memory_store(req: MemoryStoreRequest) -> dict:
    res = vector_memory.store_memory(
        agent_id=req.agent_id,
        content=req.content,
        category=req.category,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@app.post("/api/manager/memory/query")
def memory_query(req: MemoryQueryRequest) -> dict:
    matches = vector_memory.query_memories(
        query=req.query,
        agent_id=req.agent_id,
        category=req.category,
        top_k=req.top_k or 4,
    )
    return {"ok": True, "query": req.query, "matches": matches, "count": len(matches)}


@app.get("/api/manager/chat/sessions")
async def manager_chat_sessions(limit: int = 30):
    return {"ok": True, "sessions": list_chat_sessions(limit=limit)}


@app.get("/api/manager/chat/history")
async def manager_chat_history(sessionId: Optional[str] = "manager_primary", limit: int = 50):
    msgs = get_chat_history(sessionId or "manager_primary", limit=limit)
    return {"ok": True, "sessionId": sessionId, "messages": msgs}


@app.delete("/api/manager/chat/history")
async def manager_delete_chat_history(sessionId: Optional[str] = "manager_primary"):
    clear_chat_history(sessionId or "manager_primary")
    return {"ok": True, "sessionId": sessionId}


@app.post("/api/manager/chat")
async def manager_chat(req: ChatRequest):
    if not req.chatInput or not req.chatInput.strip():
        raise HTTPException(status_code=400, detail="chatInput is required")

    budget = req.tokenBudget or DEFAULT_TASK_BUDGET
    return StreamingResponse(
        run_multi_agent_pipeline(
            user_message=req.chatInput.strip(),
            session_id=req.sessionId or "manager_primary",
            token_budget=budget,
            attachments=req.attachments,
        ),
        media_type="application/x-ndjson",
    )


@app.post("/api/manager/upload")
async def manager_upload(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    res = save_and_extract_attachment(
        filename=file.filename or "upload.bin",
        content_bytes=raw,
        content_type=file.content_type or "",
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Upload failed"))
    return res


@app.post("/api/manager/chat/approve")
async def manager_chat_approve(req: ApprovalRequest) -> dict:
    res = await resume_approved_tool(
        approval_id=req.approvalId,
        decision=req.decision,
        edited_args=req.editedArgs,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Approval failed"))
    return res


@app.get("/api/manager/workspace/status")
def workspace_status() -> dict:
    return get_workspace_status()


@app.get("/api/manager/workspace/oauth/url")
def workspace_oauth_url() -> dict:
    res = get_workspace_auth_url()
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "OAuth not configured"))
    return res


@app.get("/api/manager/workspace/oauth/callback")
async def workspace_oauth_callback(code: Optional[str] = None, error: Optional[str] = None):
    if error or not code:
        return HTMLResponse(
            f"<h3>Google Workspace Authorization Failed</h3><p>{error or 'Missing authorization code'}</p>",
            status_code=400,
        )
    res = await exchange_workspace_code(code)
    if not res.get("ok"):
        return HTMLResponse(
            f"<h3>Token Exchange Failed</h3><pre>{res.get('error')}</pre>",
            status_code=400,
        )
    return HTMLResponse(
        "<h2>✅ Google Workspace MCP Connected!</h2>"
        "<p>Gmail (Read &amp; Drafts), Calendar, Drive, Sheets, Docs, Search Console, and Google Tasks are now authorized for Casa-poki agents.</p>"
        "<p>You can close this tab and return to <a href='https://checkin.lokeshchanana.com'>Manager Chat</a>.</p>"
    )


# =============================================================================
# Hybrid Action Center & Google Tasks Endpoints
# =============================================================================

@app.get("/api/manager/tasks")
async def api_list_action_tasks(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 150,
) -> dict:
    from state_store import list_action_tasks
    from workspace_tools import get_workspace_status, has_tasks_scope
    tasks = list_action_tasks(status=status, priority=priority, category=category, limit=limit)
    active = [t for t in tasks if t["status"] in ("open", "needs_input")]
    ws = get_workspace_status()
    return {
        "ok": True,
        "tasks": tasks,
        "counts": {
            "total": len(tasks),
            "active": len(active),
            "high_priority": sum(1 for t in active if t["priority"] == "high"),
            "needs_input": sum(1 for t in active if t["status"] == "needs_input"),
            "resolved": sum(1 for t in tasks if t["status"] in ("resolved", "dismissed")),
        },
        "google_tasks": {
            "connected": bool(ws.get("authorized")),
            "has_tasks_scope": has_tasks_scope(),
        },
    }


@app.post("/api/manager/tasks")
async def api_create_action_task(req: Request) -> dict:
    import uuid
    from task_hub import create_or_update_task
    body = await req.json()
    title = (body.get("title") or "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="title is required")
    issue_key = (body.get("issue_key") or "").strip() or f"manual:{uuid.uuid4().hex[:10]}"
    return await create_or_update_task(
        issue_key=issue_key,
        title=title,
        description=body.get("description") or "",
        priority=body.get("priority") or "normal",
        category=body.get("category") or "work",
        source=body.get("source") or "manual",
        agent_name=body.get("agent_name") or "",
        status=body.get("status") or "open",
        auto_resolvable=bool(body.get("auto_resolvable", False)),
        action_url=body.get("action_url") or "",
        sync_to_google=body.get("sync_to_google"),
    )


@app.patch("/api/manager/tasks/{task_id}")
async def api_update_action_task(task_id: str, req: Request) -> dict:
    from state_store import get_action_task, update_action_task_fields
    from task_hub import auto_resolve_task, reopen_task
    body = await req.json()
    existing = get_action_task(task_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Task not found")
    new_status = body.get("status")
    if new_status in ("resolved", "dismissed"):
        return await auto_resolve_task(
            task_id,
            resolution_note=body.get("resolution_note") or ("Dismissed by user." if new_status == "dismissed" else "Marked resolved by user."),
            status=new_status,
        )
    if new_status in ("open", "needs_input") and existing.get("status") in ("resolved", "dismissed"):
        res = await reopen_task(task_id)
        return res
    allowed = {k: v for k, v in body.items() if k in ("title", "description", "priority", "category", "status", "action_url")}
    updated = update_action_task_fields(task_id, **allowed)
    return {"ok": True, "task": updated}


@app.delete("/api/manager/tasks/{task_id}")
async def api_delete_action_task(task_id: str) -> dict:
    from state_store import delete_action_task, get_action_task
    import workspace_tools
    existing = get_action_task(task_id)
    if existing and existing.get("google_task_id") and workspace_tools.has_tasks_scope():
        try:
            await workspace_tools.tasks_delete_item(
                existing["google_task_id"],
                existing.get("google_tasklist_id") or None,
            )
        except Exception:
            pass
    deleted = delete_action_task(task_id)
    return {"ok": deleted, "deleted_id": task_id}


@app.post("/api/manager/tasks/sync")
async def api_sync_action_tasks(req: Request) -> dict:
    from task_hub import scan_gmail_for_action_tasks, sync_with_google_tasks
    try:
        body = await req.json()
    except Exception:
        body = {}
    include_gmail = bool(body.get("scan_gmail", False))
    google_res = await sync_with_google_tasks()
    gmail_res = await scan_gmail_for_action_tasks(max_results=int(body.get("gmail_limit") or 12)) if include_gmail else {"skipped": True}
    # Run a second Google sync if Gmail added new high-priority tasks
    if include_gmail and google_res.get("ok"):
        google_res = await sync_with_google_tasks()
    return {"ok": True, "google_sync": google_res, "gmail_scan": gmail_res}


@app.post("/api/manager/tasks/sms-ingest")
async def api_ingest_sms_task(req: Request) -> dict:
    from task_hub import ingest_sms_task
    body = await req.json()
    sender = body.get("sender") or body.get("from") or "Unknown"
    message = body.get("message") or body.get("body") or body.get("text") or ""
    return await ingest_sms_task(
        sender=sender,
        message=message,
        priority=body.get("priority"),
        metadata=body.get("metadata") or {},
    )


# =============================================================================
# Inbound Webhook Endpoints (Direct to Agent Hub)
# =============================================================================

@app.post("/webhook/open-house-sign-in")
async def webhook_open_house(req: Request) -> JSONResponse:
    try:
        body = await req.json()
    except Exception:
        body = {}
    result = await handle_open_house_sign_in(body)
    return JSONResponse(content=result)


@app.post("/webhook/website-contact")
async def webhook_website_contact(req: Request) -> JSONResponse:
    try:
        body = await req.json()
    except Exception:
        body = {}
    result = await handle_website_contact(body)
    return JSONResponse(content=result)


@app.post("/webhook/infra-alert")
@app.post("/api/agent/webhook/infra-alert")
async def webhook_infra_alert(req: Request) -> JSONResponse:
    try:
        body = await req.json()
    except Exception:
        body = {}
    result = await handle_infra_alert(body)
    return JSONResponse(content=result)


@app.post("/webhook/twenty-brevo-sync")
async def webhook_brevo_sync(req: Request) -> JSONResponse:
    res = await sync_twenty_to_brevo()
    return JSONResponse(content=res)


@app.post("/webhook/post-close-enroll")
async def webhook_post_close_enroll(req: Request) -> JSONResponse:
    try:
        body = await req.json()
    except Exception:
        body = {}
    res = await _direct_enroll_buyer_post_close(body)
    return JSONResponse(content=res)


@app.post("/webhook/post-close-process")
async def webhook_post_close_process(req: Request) -> JSONResponse:
    try:
        body = await req.json()
    except Exception:
        body = {}
    res = await _direct_process_post_close_drips(body)
    return JSONResponse(content=res)


@app.get("/api/marketing/post-close-drips")
async def api_list_post_close_drips() -> JSONResponse:
    res = await _direct_list_post_close_drips({})
    return JSONResponse(content=res)


@app.post("/webhook/bill-intake")
async def webhook_bill_intake(req: Request) -> JSONResponse:
    try:
        body = await req.json()
    except Exception:
        body = {}
    result = await handle_bill_intake(body)
    return JSONResponse(content=result)


@app.post("/webhook/payment-intake")
async def webhook_payment_intake(req: Request) -> JSONResponse:
    try:
        body = await req.json()
    except Exception:
        body = {}
    result = await handle_payment_intake(body)
    return JSONResponse(content=result)


@app.post("/webhook/communication-intake")
async def webhook_communication_intake(req: Request) -> JSONResponse:
    try:
        body = await req.json()
    except Exception:
        body = {}
    result = await handle_communication_intake(body)
    return JSONResponse(content=result)


@app.on_event("startup")
async def _start_brevo_sync_scheduler() -> None:
    async def _loop() -> None:
        await asyncio.sleep(60)
        while True:
            try:
                await sync_twenty_to_brevo()
            except Exception as exc:
                print(f"[brevo_sync] Scheduled sync error: {exc}")
            await asyncio.sleep(6 * 3600)

    asyncio.create_task(_loop())
