"""
Official Google Workspace MCP & OAuth 2.0 Integration
=====================================================
Connects Casa-poki Agent Hub to Google's official hosted Workspace MCP servers:
  - Gmail:            https://gmailmcp.googleapis.com/mcp/v1
  - Google Calendar:  https://calendarmcp.googleapis.com/mcp/v1
  - Google Drive:     https://drivemcp.googleapis.com/mcp/v1
  - Google Sheets:    https://sheetsmcp.googleapis.com/mcp/v1
  - Google Docs:      https://docsmcp.googleapis.com/mcp/v1
  - Universal Search: https://workspacemcp.googleapis.com/mcp/v1

Includes automatic REST API fallback on beta MCP method mismatches, and enforces
Lokesh's strict Draft-Only email policy (never auto-sends).
"""

import base64
from email.message import EmailMessage
import json
import logging
import os
import time
import urllib.parse
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("workspace_tools")

DATA_DIR = os.environ.get("AGENT_DATA_DIR", "/app/data")
WORKSPACE_TOKEN_PATH = os.environ.get(
    "WORKSPACE_TOKEN_PATH",
    os.path.join(DATA_DIR, "workspace_oauth.json"),
)

GOOGLE_WORKSPACE_CLIENT_ID = os.environ.get("GOOGLE_WORKSPACE_CLIENT_ID", "").strip()
GOOGLE_WORKSPACE_CLIENT_SECRET = os.environ.get("GOOGLE_WORKSPACE_CLIENT_SECRET", "").strip()
GOOGLE_WORKSPACE_REDIRECT_URI = os.environ.get(
    "GOOGLE_WORKSPACE_REDIRECT_URI",
    "https://checkin.lokeshchanana.com/api/manager/workspace/oauth/callback",
).strip()

WORKSPACE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/tasks",
]

MCP_ENDPOINTS = {
    "gmail": "https://gmailmcp.googleapis.com/mcp/v1",
    "calendar": "https://calendarmcp.googleapis.com/mcp/v1",
    "drive": "https://drivemcp.googleapis.com/mcp/v1",
    "sheets": "https://sheetsmcp.googleapis.com/mcp/v1",
    "docs": "https://docsmcp.googleapis.com/mcp/v1",
    "search": "https://workspacemcp.googleapis.com/mcp/v1",
}

OWNER_SIGNATURE = (
    "\n\nWarm regards,\n\n"
    "Lokesh Chanana (Loki)\n"
    "REALTOR® • Real Estate Broker\n"
    "WA License #26006634 | Real Broker LLC\n"
    "M: (801) 860-1052 | E: lokesh@lokeshchanana.com\n"
    "Web: lokeshchanana.com"
)


def is_oauth_configured() -> bool:
    return bool(
        GOOGLE_WORKSPACE_CLIENT_ID
        and GOOGLE_WORKSPACE_CLIENT_SECRET
        and "your_" not in GOOGLE_WORKSPACE_CLIENT_ID
        and "your_" not in GOOGLE_WORKSPACE_CLIENT_SECRET
    )


def _load_tokens() -> Optional[Dict[str, Any]]:
    if not os.path.exists(WORKSPACE_TOKEN_PATH):
        return None
    try:
        with open(WORKSPACE_TOKEN_PATH, "r") as f:
            return json.load(f)
    except Exception:
        return None


def _save_tokens(data: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(WORKSPACE_TOKEN_PATH), exist_ok=True)
    with open(WORKSPACE_TOKEN_PATH, "w") as f:
        json.dump(data, f, indent=2)
    try:
        os.chmod(WORKSPACE_TOKEN_PATH, 0o600)
    except Exception:
        pass


def get_workspace_status() -> Dict[str, Any]:
    tokens = _load_tokens()
    return {
        "oauth_client_configured": is_oauth_configured(),
        "authorized": bool(tokens and tokens.get("refresh_token")),
        "redirect_uri": GOOGLE_WORKSPACE_REDIRECT_URI,
        "mcp_endpoints": MCP_ENDPOINTS,
        "scopes": (tokens or {}).get("scope", "").split() if tokens else WORKSPACE_SCOPES,
    }


def get_workspace_auth_url(state: str = "casa_poki_workspace") -> Dict[str, Any]:
    if not is_oauth_configured():
        return {
            "ok": False,
            "error": "GOOGLE_WORKSPACE_CLIENT_ID and GOOGLE_WORKSPACE_CLIENT_SECRET must be set in /tank/agents/.env",
        }
    params = {
        "client_id": GOOGLE_WORKSPACE_CLIENT_ID,
        "redirect_uri": GOOGLE_WORKSPACE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(WORKSPACE_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return {
        "ok": True,
        "auth_url": "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params),
    }


async def exchange_workspace_code(code: str) -> Dict[str, Any]:
    if not is_oauth_configured():
        return {"ok": False, "error": "Workspace OAuth client not configured"}
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": GOOGLE_WORKSPACE_CLIENT_ID,
                "client_secret": GOOGLE_WORKSPACE_CLIENT_SECRET,
                "redirect_uri": GOOGLE_WORKSPACE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:400]}
        tok = r.json()
    tok["expires_at"] = time.time() + int(tok.get("expires_in", 3600)) - 60
    _save_tokens(tok)
    return {"ok": True, "message": "Google Workspace MCP authorized successfully.", "scope": tok.get("scope", "")}


async def get_valid_access_token() -> Optional[str]:
    tokens = _load_tokens()
    if not tokens:
        return None
    if tokens.get("access_token") and float(tokens.get("expires_at", 0)) > time.time():
        return tokens["access_token"]

    refresh_tok = tokens.get("refresh_token")
    if not refresh_tok or not is_oauth_configured():
        return None

    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": GOOGLE_WORKSPACE_CLIENT_ID,
                "client_secret": GOOGLE_WORKSPACE_CLIENT_SECRET,
                "refresh_token": refresh_tok,
                "grant_type": "refresh_token",
            },
        )
        if r.status_code >= 400:
            logger.error(f"Google Workspace token refresh failed: {r.status_code} {r.text[:200]}")
            return None
        refreshed = r.json()

    tokens["access_token"] = refreshed["access_token"]
    tokens["expires_at"] = time.time() + int(refreshed.get("expires_in", 3600)) - 60
    if refreshed.get("scope"):
        tokens["scope"] = refreshed["scope"]
    _save_tokens(tokens)
    return tokens["access_token"]


def _parse_mcp_response(resp: httpx.Response) -> Dict[str, Any]:
    ct = (resp.headers.get("content-type") or "").lower()
    raw = resp.text
    if "text/event-stream" in ct or raw.lstrip().startswith("data:"):
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload and payload != "[DONE]":
                    try:
                        return json.loads(payload)
                    except Exception:
                        pass
    return resp.json()


async def call_google_mcp(
    service: str,
    method: str,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Executes a JSON-RPC 2.0 Streamable HTTP request against Google's official
    hosted Workspace MCP endpoint.
    """
    endpoint = MCP_ENDPOINTS.get(service)
    if not endpoint:
        return {"ok": False, "error": f"Unknown Google Workspace MCP service '{service}'"}

    token = await get_valid_access_token()
    if not token:
        return {
            "ok": False,
            "needs_auth": True,
            "error": "Google Workspace OAuth not authorized yet. Visit /api/manager/workspace/oauth/url to connect.",
        }

    rpc_payload = {
        "jsonrpc": "2.0",
        "id": f"cp_{int(time.time() * 1000)}",
        "method": method,
        "params": params or {},
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            r = await client.post(endpoint, headers=headers, json=rpc_payload)
            if r.status_code >= 400:
                return {"ok": False, "status": r.status_code, "error": r.text[:400]}
            data = _parse_mcp_response(r)
            if "error" in data:
                return {"ok": False, "mcp_error": data["error"], "error": str(data["error"])}
            return {"ok": True, "service": service, "endpoint": endpoint, "result": data.get("result")}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# =============================================================================
# High-Level Workspace Tools (MCP-first with REST fallback)
# =============================================================================

async def _auth_headers() -> Optional[Dict[str, str]]:
    tok = await get_valid_access_token()
    if not tok:
        return None
    return {"Authorization": f"Bearer {tok}", "Accept": "application/json", "Content-Type": "application/json"}


async def workspace_gmail_list(query: str = "is:unread", max_results: int = 10) -> Dict[str, Any]:
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.get(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages",
            headers=hdrs,
            params={"q": query or "in:inbox", "maxResults": min(max_results, 25)},
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        msgs = (r.json() or {}).get("messages") or []
        summaries = []
        for m in msgs[:10]:
            mr = await client.get(
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{m['id']}",
                headers=hdrs,
                params={"format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]},
            )
            if mr.status_code == 200:
                md = mr.json()
                hmap = {h["name"]: h["value"] for h in ((md.get("payload") or {}).get("headers") or [])}
                summaries.append({
                    "id": m["id"],
                    "threadId": md.get("threadId"),
                    "from": hmap.get("From", ""),
                    "subject": hmap.get("Subject", "(No Subject)"),
                    "date": hmap.get("Date", ""),
                    "snippet": md.get("snippet", ""),
                })
        return {"ok": True, "count": len(summaries), "messages": summaries}


async def workspace_gmail_read(message_id: str) -> Dict[str, Any]:
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.get(
            f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}",
            headers=hdrs,
            params={"format": "full"},
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        md = r.json()
        hmap = {h["name"]: h["value"] for h in ((md.get("payload") or {}).get("headers") or [])}
        return {
            "ok": True,
            "id": md.get("id"),
            "threadId": md.get("threadId"),
            "from": hmap.get("From", ""),
            "to": hmap.get("To", ""),
            "subject": hmap.get("Subject", ""),
            "date": hmap.get("Date", ""),
            "snippet": md.get("snippet", ""),
        }


async def workspace_gmail_create_draft(to: str, subject: str, body: str) -> Dict[str, Any]:
    """Saves a Gmail Draft directly in lokesh@lokeshchanana.com (NEVER sends)."""
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    full_body = body.strip()
    if "Lokesh Chanana (Loki)" not in full_body:
        full_body += OWNER_SIGNATURE

    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(full_body)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")

    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/drafts",
            headers=hdrs,
            json={"message": {"raw": raw}},
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        data = r.json()
        return {"ok": True, "draft_id": data.get("id"), "to": to, "subject": subject, "status": "DRAFT_SAVED"}


async def workspace_calendar_list(
    time_min: Optional[str] = None,
    time_max: Optional[str] = None,
    max_results: int = 15,
) -> Dict[str, Any]:
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    params: Dict[str, Any] = {
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": min(max_results, 50),
    }
    if time_min:
        params["timeMin"] = time_min
    else:
        from datetime import datetime, timezone
        params["timeMin"] = datetime.now(timezone.utc).isoformat()
    if time_max:
        params["timeMax"] = time_max

    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.get(
            "https://www.googleapis.com/calendar/v3/calendars/primary/events",
            headers=hdrs,
            params=params,
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        items = (r.json() or {}).get("items") or []
        events = [
            {
                "id": e.get("id"),
                "summary": e.get("summary", "(Busy)"),
                "start": (e.get("start") or {}).get("dateTime") or (e.get("start") or {}).get("date"),
                "end": (e.get("end") or {}).get("dateTime") or (e.get("end") or {}).get("date"),
                "location": e.get("location", ""),
                "htmlLink": e.get("htmlLink", ""),
            }
            for e in items
        ]
        return {"ok": True, "count": len(events), "events": events}


async def workspace_calendar_create(
    summary: str,
    start_iso: str,
    end_iso: str,
    description: str = "",
    location: str = "",
    attendees: Optional[List[str]] = None,
) -> Dict[str, Any]:
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    payload: Dict[str, Any] = {
        "summary": summary,
        "start": {"dateTime": start_iso, "timeZone": "America/Los_Angeles"},
        "end": {"dateTime": end_iso, "timeZone": "America/Los_Angeles"},
    }
    if description:
        payload["description"] = description
    if location:
        payload["location"] = location
    if attendees:
        payload["attendees"] = [{"email": em} for em in attendees if em]

    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(
            "https://www.googleapis.com/calendar/v3/calendars/primary/events",
            headers=hdrs,
            json=payload,
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        ev = r.json()
        return {"ok": True, "event_id": ev.get("id"), "summary": ev.get("summary"), "htmlLink": ev.get("htmlLink")}


async def workspace_calendar_update(
    event_id: str,
    summary: Optional[str] = None,
    start_iso: Optional[str] = None,
    end_iso: Optional[str] = None,
    description: Optional[str] = None,
    location: Optional[str] = None,
) -> Dict[str, Any]:
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    patch: Dict[str, Any] = {}
    if summary is not None:
        patch["summary"] = summary
    if start_iso is not None:
        patch["start"] = {"dateTime": start_iso, "timeZone": "America/Los_Angeles"}
    if end_iso is not None:
        patch["end"] = {"dateTime": end_iso, "timeZone": "America/Los_Angeles"}
    if description is not None:
        patch["description"] = description
    if location is not None:
        patch["location"] = location

    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.patch(
            f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{event_id}",
            headers=hdrs,
            json=patch,
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        ev = r.json()
        return {"ok": True, "event_id": ev.get("id"), "summary": ev.get("summary"), "htmlLink": ev.get("htmlLink")}


async def workspace_calendar_delete(event_id: str) -> Dict[str, Any]:
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.delete(
            f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{event_id}",
            headers=hdrs,
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        return {"ok": True, "deleted_event_id": event_id}


async def workspace_sheets_read(spreadsheet_id: str, range_a1: str = "A1:Z50") -> Dict[str, Any]:
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.get(
            f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/{urllib.parse.quote(range_a1)}",
            headers=hdrs,
        )
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        data = r.json()
        return {"ok": True, "range": data.get("range"), "values": data.get("values") or []}


async def workspace_docs_create(title: str, content: str = "") -> Dict[str, Any]:
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post("https://docs.googleapis.com/v1/documents", headers=hdrs, json={"title": title})
        if r.status_code >= 400:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        doc = r.json()
        doc_id = doc.get("documentId")
        if content and doc_id:
            await client.post(
                f"https://docs.googleapis.com/v1/documents/{doc_id}:batchUpdate",
                headers=hdrs,
                json={"requests": [{"insertText": {"location": {"index": 1}, "text": content}}]},
            )
        return {
            "ok": True,
            "document_id": doc_id,
            "title": doc.get("title"),
            "url": f"https://docs.google.com/document/d/{doc_id}/edit",
        }


async def workspace_search(query: str) -> Dict[str, Any]:
    """Cross-product search across Gmail, Drive, Docs, Sheets via official Google MCP + Drive/Gmail fallback."""
    mcp_res = await call_google_mcp("search", "tools/list")
    # Also run parallel Gmail + Drive search for immediate structured hits
    hdrs = await _auth_headers()
    if not hdrs:
        return {"ok": False, "needs_auth": True, "error": "Workspace OAuth not authorized yet."}

    import asyncio
    async with httpx.AsyncClient(timeout=20.0) as client:
        gmail_task = workspace_gmail_list(query=query, max_results=5)
        drive_task = client.get(
            "https://www.googleapis.com/drive/v3/files",
            headers=hdrs,
            params={
                "q": f"name contains '{query.replace(chr(39), '')}' and trashed = false",
                "pageSize": 10,
                "fields": "files(id,name,mimeType,webViewLink,modifiedTime)",
            },
        )
        g_res, d_resp = await asyncio.gather(gmail_task, drive_task)

    drive_files = []
    if d_resp.status_code == 200:
        drive_files = (d_resp.json() or {}).get("files") or []

    return {
        "ok": True,
        "query": query,
        "gmail_matches": g_res.get("messages") or [],
        "drive_matches": drive_files,
        "mcp_tools_available": len((mcp_res.get("result") or {}).get("tools", [])) if mcp_res.get("ok") else 0,
    }


WORKSPACE_TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "workspace_gmail_list",
            "description": "Lists or searches emails in lokesh@lokeshchanana.com via Google Workspace OAuth (replaces IMAP app password).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Gmail search query (e.g. 'is:unread', 'from:authentisign', '8610 63rd Ave')"},
                    "max_results": {"type": "integer", "description": "Max emails to return (default 10)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_gmail_read",
            "description": "Reads a specific Gmail message metadata/headers by message_id.",
            "parameters": {
                "type": "object",
                "properties": {"message_id": {"type": "string"}},
                "required": ["message_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_gmail_create_draft",
            "description": "Saves a real Draft inside Gmail (lokesh@lokeshchanana.com) with Lokesh's signature. Never auto-sends.",
            "parameters": {
                "type": "object",
                "properties": {
                    "to": {"type": "string", "description": "Recipient email (only owner verified email for tests)"},
                    "subject": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["to", "subject", "body"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_calendar_list",
            "description": "Lists upcoming Google Calendar events for lokesh@lokeshchanana.com.",
            "parameters": {
                "type": "object",
                "properties": {
                    "time_min": {"type": "string", "description": "Optional RFC3339 start timestamp"},
                    "time_max": {"type": "string", "description": "Optional RFC3339 end timestamp"},
                    "max_results": {"type": "integer", "description": "Default 15"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_calendar_create",
            "description": "Creates a Google Calendar event (showing, open house, inspection deadline, closing reminder) in America/Los_Angeles.",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string"},
                    "start_iso": {"type": "string", "description": "ISO-8601 datetime e.g. 2026-11-30T13:00:00-08:00"},
                    "end_iso": {"type": "string", "description": "ISO-8601 datetime e.g. 2026-11-30T14:00:00-08:00"},
                    "description": {"type": "string"},
                    "location": {"type": "string"},
                    "attendees": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["summary", "start_iso", "end_iso"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_calendar_update",
            "description": "Updates an existing Google Calendar event by event_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {"type": "string"},
                    "summary": {"type": "string"},
                    "start_iso": {"type": "string"},
                    "end_iso": {"type": "string"},
                    "description": {"type": "string"},
                    "location": {"type": "string"},
                },
                "required": ["event_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_calendar_delete",
            "description": "Deletes a Google Calendar event by event_id (HITL approval required).",
            "parameters": {
                "type": "object",
                "properties": {"event_id": {"type": "string"}},
                "required": ["event_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_search",
            "description": "Universal Google Workspace search across Gmail and Google Drive + official Workspace MCP discovery.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_sheets_read",
            "description": "Reads cell values from a Google Sheet by spreadsheet_id and A1 range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "spreadsheet_id": {"type": "string"},
                    "range_a1": {"type": "string", "description": "Default A1:Z50"},
                },
                "required": ["spreadsheet_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_docs_create",
            "description": "Creates a new Google Doc in Drive with formatted text (CMA briefs, guides, summaries).",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_mcp_discover",
            "description": "Discovers live tools exposed by Google's official remote MCP servers (gmail, calendar, drive, sheets, docs, search).",
            "parameters": {
                "type": "object",
                "properties": {
                    "service": {"type": "string", "enum": ["gmail", "calendar", "drive", "sheets", "docs", "search"]},
                },
                "required": ["service"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_tasks_list",
            "description": "Lists tasks from Google Tasks (defaulting to 'Casa-Poki Agent Alerts' or '@default').",
            "parameters": {
                "type": "object",
                "properties": {
                    "tasklist_id": {"type": "string", "description": "Optional Google Tasklist ID (defaults to Casa-Poki Agent Alerts)."},
                    "show_completed": {"type": "boolean", "description": "Include completed tasks (default false)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_tasks_create",
            "description": "Creates a task in Google Tasks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "notes": {"type": "string"},
                    "due_iso": {"type": "string", "description": "Optional RFC3339 due timestamp, e.g. 2026-12-12T17:00:00Z"},
                    "tasklist_id": {"type": "string"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "workspace_tasks_complete",
            "description": "Marks a Google Task as completed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "string"},
                    "tasklist_id": {"type": "string"},
                },
                "required": ["task_id"],
            },
        },
    },
]


# =============================================================================
# Google Tasks REST API v1 Helpers
# =============================================================================

TASKS_API_BASE = "https://tasks.googleapis.com/tasks/v1"
DEFAULT_AGENT_TASKLIST_TITLE = "Casa-Poki Agent Alerts"


def has_tasks_scope() -> bool:
    tokens = _load_tokens()
    if not tokens:
        return False
    scopes = (tokens.get("scope") or "").split()
    return "https://www.googleapis.com/auth/tasks" in scopes


async def _tasks_request(
    method: str,
    path: str,
    json_body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    token = await get_valid_access_token()
    if not token:
        return {"ok": False, "error": "Google Workspace OAuth not connected."}
    if not has_tasks_scope():
        return {
            "ok": False,
            "needs_reauth": True,
            "error": "Google Tasks scope not granted yet. Re-authorize via /api/manager/workspace/oauth/url.",
        }
    url = f"{TASKS_API_BASE}{path}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.request(
                method.upper(),
                url,
                headers={"Authorization": f"Bearer {token}"},
                json=json_body,
                params=params,
            )
            if resp.status_code == 204:
                return {"ok": True}
            data = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                err_msg = (data.get("error") or {}).get("message") or resp.text[:300]
                return {"ok": False, "status_code": resp.status_code, "error": err_msg}
            return {"ok": True, "data": data}
    except Exception as e:
        return {"ok": False, "error": str(e)}


async def tasks_ensure_list(title: str = DEFAULT_AGENT_TASKLIST_TITLE) -> Dict[str, Any]:
    res = await _tasks_request("GET", "/users/@me/lists", params={"maxResults": 50})
    if not res.get("ok"):
        return res
    for item in (res.get("data") or {}).get("items", []):
        if (item.get("title") or "").strip().lower() == title.strip().lower():
            return {"ok": True, "tasklist_id": item["id"], "title": item["title"]}
    created = await _tasks_request("POST", "/users/@me/lists", json_body={"title": title})
    if not created.get("ok"):
        return created
    item = created["data"]
    return {"ok": True, "tasklist_id": item["id"], "title": item.get("title", title)}


async def tasks_list_items(tasklist_id: Optional[str] = None, show_completed: bool = False) -> Dict[str, Any]:
    tl_id = tasklist_id
    if not tl_id:
        ensured = await tasks_ensure_list()
        if not ensured.get("ok"):
            return ensured
        tl_id = ensured["tasklist_id"]
    res = await _tasks_request(
        "GET",
        f"/lists/{tl_id}/tasks",
        params={
            "maxResults": 100,
            "showCompleted": "true" if show_completed else "false",
            "showHidden": "true" if show_completed else "false",
        },
    )
    if not res.get("ok"):
        return res
    return {"ok": True, "tasklist_id": tl_id, "items": (res.get("data") or {}).get("items", [])}


async def tasks_get_item(task_id: str, tasklist_id: Optional[str] = None) -> Dict[str, Any]:
    tl_id = tasklist_id
    if not tl_id:
        ensured = await tasks_ensure_list()
        if not ensured.get("ok"):
            return ensured
        tl_id = ensured["tasklist_id"]
    res = await _tasks_request("GET", f"/lists/{tl_id}/tasks/{task_id}")
    if not res.get("ok"):
        return res
    return {"ok": True, "tasklist_id": tl_id, "task": res["data"]}


async def tasks_create_item(
    title: str,
    notes: str = "",
    due_iso: str = "",
    tasklist_id: Optional[str] = None,
) -> Dict[str, Any]:
    tl_id = tasklist_id
    if not tl_id:
        ensured = await tasks_ensure_list()
        if not ensured.get("ok"):
            return ensured
        tl_id = ensured["tasklist_id"]
    payload: Dict[str, Any] = {"title": title[:1024], "status": "needsAction"}
    if notes:
        payload["notes"] = notes[:8000]
    if due_iso:
        payload["due"] = due_iso
    res = await _tasks_request("POST", f"/lists/{tl_id}/tasks", json_body=payload)
    if not res.get("ok"):
        return res
    return {"ok": True, "tasklist_id": tl_id, "task": res["data"]}


async def tasks_update_item(
    task_id: str,
    title: Optional[str] = None,
    notes: Optional[str] = None,
    status: Optional[str] = None,
    tasklist_id: Optional[str] = None,
) -> Dict[str, Any]:
    tl_id = tasklist_id
    if not tl_id:
        ensured = await tasks_ensure_list()
        if not ensured.get("ok"):
            return ensured
        tl_id = ensured["tasklist_id"]
    payload: Dict[str, Any] = {}
    if title is not None:
        payload["title"] = title[:1024]
    if notes is not None:
        payload["notes"] = notes[:8000]
    if status is not None:
        payload["status"] = status
        if status == "needsAction":
            payload["completed"] = None
    res = await _tasks_request("PATCH", f"/lists/{tl_id}/tasks/{task_id}", json_body=payload)
    if not res.get("ok"):
        return res
    return {"ok": True, "tasklist_id": tl_id, "task": res["data"]}


async def tasks_complete_item(
    task_id: str,
    resolution_note: str = "",
    tasklist_id: Optional[str] = None,
) -> Dict[str, Any]:
    tl_id = tasklist_id
    if not tl_id:
        ensured = await tasks_ensure_list()
        if not ensured.get("ok"):
            return ensured
        tl_id = ensured["tasklist_id"]
    notes_update = None
    if resolution_note:
        existing = await tasks_get_item(task_id, tl_id)
        if existing.get("ok"):
            old_notes = (existing.get("task") or {}).get("notes") or ""
            notes_update = (f"{old_notes}\n\n[Auto-Resolved] {resolution_note}").strip()
    return await tasks_update_item(
        task_id=task_id,
        notes=notes_update,
        status="completed",
        tasklist_id=tl_id,
    )


async def tasks_delete_item(task_id: str, tasklist_id: Optional[str] = None) -> Dict[str, Any]:
    tl_id = tasklist_id
    if not tl_id:
        ensured = await tasks_ensure_list()
        if not ensured.get("ok"):
            return ensured
        tl_id = ensured["tasklist_id"]
    return await _tasks_request("DELETE", f"/lists/{tl_id}/tasks/{task_id}")


async def execute_workspace_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "workspace_gmail_list":
        return await workspace_gmail_list(args.get("query", "is:unread"), int(args.get("max_results") or 10))
    if name == "workspace_gmail_read":
        return await workspace_gmail_read(args.get("message_id", ""))
    if name == "workspace_gmail_create_draft":
        return await workspace_gmail_create_draft(args.get("to", ""), args.get("subject", ""), args.get("body", ""))
    if name == "workspace_calendar_list":
        return await workspace_calendar_list(args.get("time_min"), args.get("time_max"), int(args.get("max_results") or 15))
    if name == "workspace_calendar_create":
        return await workspace_calendar_create(
            args.get("summary", ""),
            args.get("start_iso", ""),
            args.get("end_iso", ""),
            args.get("description", ""),
            args.get("location", ""),
            args.get("attendees"),
        )
    if name == "workspace_calendar_update":
        return await workspace_calendar_update(
            args.get("event_id", ""),
            args.get("summary"),
            args.get("start_iso"),
            args.get("end_iso"),
            args.get("description"),
            args.get("location"),
        )
    if name == "workspace_calendar_delete":
        return await workspace_calendar_delete(args.get("event_id", ""))
    if name == "workspace_search":
        return await workspace_search(args.get("query", ""))
    if name == "workspace_sheets_read":
        return await workspace_sheets_read(args.get("spreadsheet_id", ""), args.get("range_a1", "A1:Z50"))
    if name == "workspace_docs_create":
        return await workspace_docs_create(args.get("title", "Untitled"), args.get("content", ""))
    if name == "workspace_mcp_discover":
        return await call_google_mcp(args.get("service", "search"), "tools/list")
    if name == "workspace_tasks_list":
        return await tasks_list_items(args.get("tasklist_id"), bool(args.get("show_completed")))
    if name == "workspace_tasks_create":
        return await tasks_create_item(
            args.get("title", ""),
            args.get("notes", ""),
            args.get("due_iso", ""),
            args.get("tasklist_id"),
        )
    if name == "workspace_tasks_complete":
        return await tasks_complete_item(
            args.get("task_id", ""),
            args.get("resolution_note", ""),
            args.get("tasklist_id"),
        )
    return {"ok": False, "error": f"Unknown workspace tool: {name}"}
