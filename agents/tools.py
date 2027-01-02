import base64
import json
import logging
import os
import re
import time
from datetime import datetime, date
from typing import Any, Dict, List, Optional
import httpx

import vector_memory
from bigcapital_tools import bigcapital_client
import state_store

logger = logging.getLogger("agent_tools")

# Twenty CRM Direct Integration Config
TWENTY_BASE_URL = os.environ.get("TWENTY_BASE_URL", "http://192.168.1.240:8085")
TWENTY_API_KEY = os.environ.get("TWENTY_API_KEY", "")

# Brevo API & Post-Close Automation Config
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
BREVO_POST_CLOSE_LIST_ID = int(os.environ.get("BREVO_POST_CLOSE_LIST_ID", "14"))
BREVO_BASE_URL = "https://api.brevo.com"

# 1-Year Buyer Post-Close Drip Cadence (Day 280 / Template 13 is skipped per user instruction)
BUYER_POST_CLOSE_SCHEDULE = [
    {"day": 1, "template_id": 5, "name": "Day 1: Welcome & Immediate Priorities"},
    {"day": 5, "template_id": 6, "name": "Day 5: Home Maintenance Guide"},
    {"day": 8, "template_id": 7, "name": "Day 8: Top Home Security Tips"},
    {"day": 14, "template_id": 8, "name": "Day 14: Estate Planning & Will Reminder"},
    {"day": 21, "template_id": 9, "name": "Day 21: Energy Efficiency & Rebates"},
    {"day": 45, "template_id": 10, "name": "Day 45: WA Construction & Permit Guide"},
    {"day": 55, "template_id": 11, "name": "Day 55: Top 10 High-ROI Improvements"},
    {"day": 90, "template_id": 12, "name": "Day 90: 3-Month Check-In"},
    {"day": 300, "template_id": 14, "name": "Day 300: Annual Insurance Review"},
    {"day": 330, "template_id": 15, "name": "Day 330: Annual Home Value Review (CMA)"},
    {"day": 330, "template_id": 17, "name": "New Construction: 11-Month Builder Warranty", "new_construction_only": True},
    {"day": 360, "template_id": 16, "name": "Day 360: Happy 1-Year Housiversary"},
]


def _get_crm_headers() -> Dict[str, str]:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if TWENTY_API_KEY:
        headers["Authorization"] = f"Bearer {TWENTY_API_KEY}"
    return headers


async def crm_get(endpoint: str, timeout: float = 15.0) -> Dict[str, Any]:
    url = f"{TWENTY_BASE_URL}{endpoint}"
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.get(url, headers=_get_crm_headers())
        resp.raise_for_status()
        return resp.json()


async def crm_post(endpoint: str, payload: Dict[str, Any], timeout: float = 15.0) -> Dict[str, Any]:
    url = f"{TWENTY_BASE_URL}{endpoint}"
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, headers=_get_crm_headers(), json=payload)
        resp.raise_for_status()
        return resp.json()


async def crm_patch(endpoint: str, payload: Dict[str, Any], timeout: float = 15.0) -> Dict[str, Any]:
    url = f"{TWENTY_BASE_URL}{endpoint}"
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.patch(url, headers=_get_crm_headers(), json=payload)
        resp.raise_for_status()
        return resp.json()


async def crm_delete(endpoint: str, timeout: float = 15.0) -> Dict[str, Any]:
    url = f"{TWENTY_BASE_URL}{endpoint}"
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.delete(url, headers=_get_crm_headers())
        resp.raise_for_status()
        return resp.json() if resp.content else {"ok": True}


# =============================================================================
# Tool Schema Declarations (OpenAI / Gemini function calling format)
# =============================================================================

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_contacts",
            "description": "Search contacts in Twenty CRM with semantic keywords or compound criteria (can_email, missing phone, role, market). Also used for counting matching contacts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search keyword, contact name, email, phone, or 'all'. Defaults to 'all'.",
                    },
                    "can_email": {
                        "type": "boolean",
                        "description": "Filter by email permission: true if contact can be emailed, false if cannot be emailed.",
                    },
                    "phone_blank": {
                        "type": "boolean",
                        "description": "True to only return contacts with NO phone number (blank/empty).",
                    },
                    "email_present": {
                        "type": "boolean",
                        "description": "True to only return contacts that have a non-empty email address.",
                    },
                    "market": {
                        "type": "string",
                        "description": "Filter contacts by geographic market (e.g. South Seattle, Bellevue, Seattle, West Seattle).",
                    },
                    "role": {
                        "type": "string",
                        "description": "Filter contacts by role (Buyer, Seller, Customer, Real estate agent, etc.).",
                    },
                    "lead_source": {
                        "type": "string",
                        "description": "Filter contacts by lead source (Website, Open House, Sphere, Referral, etc.).",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of contacts to return (default 50, use up to 500 for counts).",
                    },
                    "sort_by": {
                        "type": "string",
                        "enum": ["created_at", "updated_at", "name"],
                        "description": "Sort field. Default 'created_at' so newest/recent records appear first.",
                    },
                    "order": {
                        "type": "string",
                        "enum": ["desc", "asc"],
                        "description": "Sort direction. Default 'desc' so newest/last records appear first.",
                    },
                    "count_mode": {
                        "type": "boolean",
                        "description": "Set to true if user is asking 'how many' or count inquiries.",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_contact",
            "description": "Create a new contact/lead in Twenty CRM directly. Supports standard contact details plus geographic market, lead source, and any custom attributes. Live service: only test with verified owner details.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Full name of the contact"},
                    "email": {"type": "string", "description": "Email address"},
                    "phone_number": {"type": "string", "description": "Phone number"},
                    "role": {
                        "type": "string",
                        "description": "Role: Customer, Buyer, Seller, Real estate agent, Vendor, Partner, etc.",
                    },
                    "market": {
                        "type": "string",
                        "description": "Geographic real estate market (e.g. South Seattle, Bellevue, Seattle, West Seattle, Maple Valley, Tacoma)",
                    },
                    "lead_source": {
                        "type": "string",
                        "description": "Lead source (e.g. Website, Open House, Sphere, Referral, Zillow, Redfin)",
                    },
                    "job_title": {"type": "string", "description": "Job title or occupation"},
                    "primary_property_address": {"type": "string", "description": "Primary property or interested address"},
                    "notes": {"type": "string", "description": "Optional notes to attach to the new contact"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_contact",
            "description": "Update an existing contact in Twenty CRM directly. Requires either contact_id or target_name, and dynamically forwards any updated fields (market, lead_source, role, job_title, address, notes, lifecycle_stage, phone, email, etc.) to Twenty CRM.",
            "parameters": {
                "type": "object",
                "properties": {
                    "contact_id": {
                        "type": "string",
                        "description": "Twenty CRM contact UUID (e.g. 21ec12cb-3cc7-4b96-be16-e0a21f4e0d87)",
                    },
                    "target_name": {
                        "type": "string",
                        "description": "Full name of the contact to update if ID is unknown",
                    },
                    "name": {
                        "type": "string",
                        "description": "New full name for the contact (if renaming)",
                    },
                    "phone_number": {"type": "string", "description": "New phone number"},
                    "email": {"type": "string", "description": "New email address"},
                    "can_email": {
                        "type": "string",
                        "description": "'True' or 'False' to update email permission",
                    },
                    "market": {
                        "type": "string",
                        "description": "Geographic market (e.g. South Seattle, Bellevue, Seattle, Maple Valley, Tacoma)",
                    },
                    "role": {
                        "type": "string",
                        "description": "Role: Customer, Buyer, Seller, Real estate agent, Vendor, Partner, etc.",
                    },
                    "lead_source": {
                        "type": "string",
                        "description": "Lead source (e.g. Website, Open House, Sphere, Referral)",
                    },
                    "job_title": {
                        "type": "string",
                        "description": "Professional occupation or title",
                    },
                    "lifecycle_stage": {
                        "type": "string",
                        "description": "Client lifecycle stage: Lead, Engaged, Active Client, Pending, Past Client",
                    },
                    "primary_property_address": {
                        "type": "string",
                        "description": "Current or target property address",
                    },
                    "notes": {
                        "type": "string",
                        "description": "Note content to attach to the contact",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "crm_entity_operation",
            "description": "Universal dynamic CRUD gateway for Twenty CRM. Performs direct operations (get, list, create, update, delete) on any Twenty CRM entity (people, opportunities, tasks, notes, noteTargets, taskTargets, companies) with arbitrary payload fields.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity": {
                        "type": "string",
                        "description": "The Twenty CRM entity collection to operate on (e.g. 'people', 'opportunities', 'tasks', 'notes', 'companies', 'noteTargets', 'taskTargets').",
                    },
                    "action": {
                        "type": "string",
                        "enum": ["get", "list", "create", "update", "delete"],
                        "description": "CRUD action to execute.",
                    },
                    "id": {
                        "type": "string",
                        "description": "Entity UUID (required for get, update, delete).",
                    },
                    "data": {
                        "type": "object",
                        "description": "Key-value attributes to create or update on the entity.",
                    },
                    "filter": {
                        "type": "string",
                        "description": "Optional URL query string or filter for list/get operations (e.g. 'limit=20&order=createdAt:desc').",
                    },
                },
                "required": ["entity", "action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_contact",
            "description": "Delete a contact from Twenty CRM by UUID or full name. Use with caution. Only delete verified test records.",
            "parameters": {
                "type": "object",
                "properties": {
                    "contact_id": {"type": "string", "description": "Twenty CRM contact UUID"},
                    "name": {"type": "string", "description": "Contact name if UUID unknown"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "manage_notes",
            "description": "List or add client interaction notes directly in Twenty CRM.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "create"],
                        "description": "'list' to view notes, 'create' to add a new note",
                    },
                    "target_name": {
                        "type": "string",
                        "description": "Contact name the note belongs to",
                    },
                    "contact_id": {"type": "string", "description": "Contact UUID"},
                    "title": {"type": "string", "description": "Note title / subject"},
                    "content": {"type": "string", "description": "Body / details of the note"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "manage_tasks",
            "description": "List or create follow-up tasks directly in Twenty CRM.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "create", "delete"],
                        "description": "'list' to view tasks, 'create' to add a new task, 'delete' to remove",
                    },
                    "title": {"type": "string", "description": "Task description/title"},
                    "priority": {
                        "type": "string",
                        "enum": ["LOW", "MEDIUM", "HIGH"],
                        "description": "Task priority",
                    },
                    "contact_id": {"type": "string", "description": "Optional contact UUID to link task to"},
                    "task_id": {"type": "string", "description": "Task ID if deleting"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "manage_opportunities",
            "description": "List active real estate deals / pipeline opportunities directly in Twenty CRM.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "create"],
                        "description": "'list' to view deals",
                    },
                    "name": {"type": "string", "description": "Deal / property name"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delegate_to_agent",
            "description": "Delegate a task, specialized analysis, or follow-up to another Casa-poki agent persona. Available target agents: 'manager', 'it', 'auditor', 'trainer' (Elena Vance - Agent Learning & Skill Trainer), 'intake', 'finance' (Fiona Banks), 'tax_auditor' (Victor Sterling - Independent CPA & Tax Compliance Auditor), 'marketing', 'cma', 'mailman', 'homeassistant' (Hannah Reed).",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_agent": {
                        "type": "string",
                        "enum": ["manager", "it", "auditor", "trainer", "intake", "finance", "tax_auditor", "marketing", "cma", "mailman", "homeassistant"],
                        "description": "The specialist agent to delegate this task to",
                    },
                    "task_description": {
                        "type": "string",
                        "description": "Detailed description of what the delegated specialist should do and return",
                    },
                    "context_data": {
                        "type": "string",
                        "description": "Optional context, data, or contact IDs needed for the sub-task",
                    },
                },
                "required": ["target_agent", "task_description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "store_memory",
            "description": "Store domain knowledge, market facts, client preferences, or operational resolutions into the persistent Vector Database.",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {
                        "type": "string",
                        "description": "The exact fact, insight, rule, or resolution knowledge to vectorize and store",
                    },
                    "category": {
                        "type": "string",
                        "enum": ["domain_knowledge", "market_intelligence", "operational_rule", "client_preference", "past_resolution"],
                        "description": "Category tag for the memory",
                    },
                },
                "required": ["content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_memory",
            "description": "Perform semantic similarity search on the Vector Database to retrieve past resolutions, domain specs, rules, and market comps.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural language question or search query for vector lookup",
                    },
                    "category": {
                        "type": "string",
                        "description": "Optional category filter",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "Number of top matching memories to retrieve (default 3)",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_record_bill",
            "description": "Record an incoming vendor bill or invoice in Bigcapital accounting (https://finance.lokeshchanana.com). Automatically resolves or creates vendors.",
            "parameters": {
                "type": "object",
                "properties": {
                    "vendor_name": {
                        "type": "string",
                        "description": "Name of the vendor, utility, or supplier (e.g. 'Puget Sound Energy', 'Comcast', 'King County Treasury')",
                    },
                    "amount": {
                        "type": "number",
                        "description": "Total amount of the bill in USD",
                    },
                    "due_date": {
                        "type": "string",
                        "description": "Due date in YYYY-MM-DD format (defaults to bill date or today)",
                    },
                    "bill_date": {
                        "type": "string",
                        "description": "Date bill was issued in YYYY-MM-DD format (defaults to today)",
                    },
                    "category": {
                        "type": "string",
                        "description": "Expense category (e.g. 'Utilities', 'Office', 'Software', 'Rent', 'Tax', 'Maintenance')",
                    },
                    "reference_no": {
                        "type": "string",
                        "description": "Invoice number or billing account reference",
                    },
                    "note": {
                        "type": "string",
                        "description": "Description, items breakdown, or payment instructions",
                    },
                    "auto_pay": {
                        "type": "boolean",
                        "description": "Set to true if the bill was already paid/deducted (single-step payment deduction) so Bigcapital creates both the Bill and Bill Payment atomically.",
                    },
                },
                "required": ["vendor_name", "amount"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_update_bill",
            "description": "Update an existing bill in Bigcapital accounting (amount, due_date, bill_date, note, reference_no, status, or vendor).",
            "parameters": {
                "type": "object",
                "properties": {
                    "bill_id": {
                        "type": "integer",
                        "description": "The Bigcapital Bill ID to update",
                    },
                    "vendor_name": {
                        "type": "string",
                        "description": "Optional: Vendor name to update to, or to identify bill if bill_id unknown",
                    },
                    "reference_no": {
                        "type": "string",
                        "description": "Invoice number or billing reference",
                    },
                    "amount": {
                        "type": "number",
                        "description": "New total amount in USD",
                    },
                    "due_date": {
                        "type": "string",
                        "description": "New due date in YYYY-MM-DD format",
                    },
                    "bill_date": {
                        "type": "string",
                        "description": "New bill issue date in YYYY-MM-DD format",
                    },
                    "note": {
                        "type": "string",
                        "description": "Updated description or notes",
                    },
                    "category": {
                        "type": "string",
                        "description": "Expense category (e.g. 'Utilities', 'Software', 'Rent')",
                    },
                    "open": {
                        "type": "boolean",
                        "description": "True if bill remains open/unpaid, False for draft or closed",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_manage_vendors",
            "description": "Manage vendor suppliers in Bigcapital (list, get, create, update, delete).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "get", "create", "update", "delete"],
                        "description": "Action to perform on vendors",
                    },
                    "vendor_id": {
                        "type": "integer",
                        "description": "Vendor ID (required for get, update, delete)",
                    },
                    "name": {
                        "type": "string",
                        "description": "Vendor display or company name",
                    },
                    "email": {
                        "type": "string",
                        "description": "Vendor billing or contact email",
                    },
                    "phone": {
                        "type": "string",
                        "description": "Vendor work phone number",
                    },
                    "note": {
                        "type": "string",
                        "description": "Vendor account notes or payment terms",
                    },
                    "company_name": {
                        "type": "string",
                        "description": "Official company legal name",
                    },
                    "website": {
                        "type": "string",
                        "description": "Vendor portal URL or website",
                    },
                    "address": {
                        "type": "string",
                        "description": "Billing address line 1",
                    },
                    "city": {
                        "type": "string",
                        "description": "Billing city",
                    },
                    "state": {
                        "type": "string",
                        "description": "Billing state",
                    },
                    "postcode": {
                        "type": "string",
                        "description": "Billing ZIP/postal code",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Number of vendors to list (default 50)",
                    },
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_manage_bill_payments",
            "description": "Inspect, list, or delete/void bill payment settlements in Bigcapital.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "get", "delete"],
                        "description": "Action to perform: 'list' payments, 'get' details, or 'delete' payment",
                    },
                    "payment_id": {
                        "type": "integer",
                        "description": "Payment ID (required for get or delete)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Number of payments to list (default 20)",
                    },
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_entity_operation",
            "description": "Universal dynamic CRUD gateway for Bigcapital accounting. Execute arbitrary operations (get, list, create, update, delete) against any Bigcapital collection (bills, vendors, bill-payments, accounts, items, customers, sale-invoices, expenses).",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity": {
                        "type": "string",
                        "enum": ["bills", "vendors", "bill-payments", "accounts", "items", "customers", "sale-invoices", "expenses"],
                        "description": "The Bigcapital entity collection to operate on",
                    },
                    "action": {
                        "type": "string",
                        "enum": ["get", "list", "create", "update", "delete"],
                        "description": "CRUD action to execute",
                    },
                    "id": {
                        "type": "string",
                        "description": "Record ID (required for get, update, delete)",
                    },
                    "data": {
                        "type": "object",
                        "description": "Key-value dictionary with payload attributes",
                    },
                    "filter": {
                        "type": "string",
                        "description": "Query or filter string for list operations",
                    },
                },
                "required": ["entity", "action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_record_payment",
            "description": "Record a payment or settlement for an open bill in Bigcapital accounting.",
            "parameters": {
                "type": "object",
                "properties": {
                    "bill_id": {
                        "type": "integer",
                        "description": "The Bigcapital Bill ID to apply payment towards",
                    },
                    "amount": {
                        "type": "number",
                        "description": "Payment amount in USD (optional, defaults to remaining bill balance)",
                    },
                    "payment_date": {
                        "type": "string",
                        "description": "Date payment was processed in YYYY-MM-DD format",
                    },
                    "statement": {
                        "type": "string",
                        "description": "Payment memo, check number, or bank reference",
                    },
                },
                "required": ["bill_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_list_bills",
            "description": "Query bills and payables from Bigcapital accounting. Supports viewing open, paid, or overdue bills.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "enum": ["all", "open", "due"],
                        "description": "Filter bills by status (default: 'all')",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of bills to retrieve (default: 20)",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_dashboard",
            "description": "Retrieve executive financial overview from Bigcapital: total accounts payable, open bills count, urgent dues, and app status.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_import_historical_bills",
            "description": "Batch-import historical bills into Bigcapital accounting. Used for backlog ingestion of past invoices and receipts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "bills": {
                        "type": "array",
                        "description": "List of historical bill objects with vendor_name, amount, bill_date, due_date, reference_no, note, and is_paid flag",
                        "items": {
                            "type": "object",
                            "properties": {
                                "vendor_name": {"type": "string"},
                                "amount": {"type": "number"},
                                "bill_date": {"type": "string"},
                                "due_date": {"type": "string"},
                                "reference_no": {"type": "string"},
                                "note": {"type": "string"},
                                "is_paid": {"type": "boolean"},
                            },
                            "required": ["vendor_name", "amount"],
                        },
                    },
                },
                "required": ["bills"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_scan_email_bills",
            "description": "Scans lokesh@lokeshchanana.com and its billing@lokeshchanana.com alias (including forwarded bills from other email addresses) for operating expense bills, statements, membership dues, software subscriptions, and receipts. Strictly excludes 2FA codes and real estate transaction documents (contracts, escrow orders, earnest money). Deduplicates and records valid overhead bills into Bigcapital accounting.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of candidate emails to scan. Defaults to 50.",
                    },
                    "force_reprocess": {
                        "type": "boolean",
                        "description": "Set to true to reprocess emails even if already recorded in the database. Defaults to false.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_scan_drive_bills",
            "description": "Scans the designated Google Drive folder for bills and receipts, performs OCR on PDF and image documents, extracts vendor, amount (reconciling Subtotal + Sales Tax = Total), date, and category, archives proof to the Tax Vault (/tank/bigcapital/tax_vault/2026 & Google Drive folder 1x3OD-FQAHWMyQnXEGal6WLj8-cHKFtYo), and ingests new bills into Bigcapital accounting with atomic payment settlement and deduplication.",
            "parameters": {
                "type": "object",
                "properties": {
                    "folder_id": {
                        "type": "string",
                        "description": "Google Drive folder ID to scan. Defaults to configured bills folder '1mj2jCnKsQGsdf4zV5R9dlr3SKthE3mNQ'.",
                    },
                    "force_reprocess": {
                        "type": "boolean",
                        "description": "Set to true to reprocess files even if they were already recorded in the database. Defaults to false.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finance_tax_audit",
            "description": "Victor Sterling (Independent CPA & IRS Tax Compliance Auditor) performs a full forensic tax audit of Fiona Banks' Bigcapital ledger and the Proof Archive (/tank/bigcapital/tax_vault/2026 & Google Drive folder 1x3OD-FQAHWMyQnXEGal6WLj8-cHKFtYo). Verifies zero duplicate invoices, 2-step accrual + payment settlement completeness, Subtotal + Sales Tax = Total reconciliation, return/refund netting, and physical proof presence (PDF/receipt + SHA-256 hash). Lists any flagged items missing invoice copies or payment receipts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "auto_fix_settlements": {
                        "type": "boolean",
                        "description": "Automatically settle paid bills that were erroneously left open (default true).",
                    },
                    "auto_remove_duplicates": {
                        "type": "boolean",
                        "description": "Automatically remove duplicate bills sharing the same reference_no (default true).",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ha_health_check",
            "description": "Hannah Reed (Home Assistant Guardian) performs a full diagnostic audit of Home Assistant (192.168.1.251:8123 / ha.lokeshchanana.com), checking API reachability, core state, configuration validity, unavailable critical entities, broken automations, persistent notifications, and companion smart-home containers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "persist_log": {
                        "type": "boolean",
                        "description": "Whether to record the audit snapshot in ha_health_logs (default true).",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ha_fix_issues",
            "description": "Hannah Reed (Home Assistant Guardian) safely diagnoses and auto-fixes detected Home Assistant issues: refreshes unavailable entities, reloads broken automations/integrations, restarts unhealthy companion containers (music-assistant, habridge), and performs a config-validated HA restart only if needed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "allow_restart": {
                        "type": "boolean",
                        "description": "Set to true only if a full Home Assistant core restart is explicitly requested or required (still gated on valid configuration.yaml). Defaults to false.",
                    },
                    "target_entities": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional list of specific entity_ids to force-refresh.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ha_call_service",
            "description": "Calls any Home Assistant service (e.g., homeassistant.reload_config_entry, homeassistant.update_entity, automation.reload, light.turn_on, switch.toggle) via the HA REST API.",
            "parameters": {
                "type": "object",
                "properties": {
                    "domain": {
                        "type": "string",
                        "description": "Service domain (e.g. 'homeassistant', 'automation', 'light', 'switch', 'hassio').",
                    },
                    "service": {
                        "type": "string",
                        "description": "Service name (e.g. 'update_entity', 'reload', 'reload_config_entry', 'turn_on').",
                    },
                    "service_data": {
                        "type": "object",
                        "description": "Optional JSON payload for the service call (e.g. {'entity_id': 'light.living_room'}).",
                    },
                },
                "required": ["domain", "service"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mailman_read_inbox",
            "description": "Silas Drake (Mail Courier & Dispatcher) connects to lokesh@lokeshchanana.com to fetch, read, and triage unread incoming emails, bringing structured email intelligence to Marcus Vance for routing (Finance bills to Fiona, CRM leads to Miles, CMA to Carter, marketing to Maya, or discarding spam).",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of recent unread emails to inspect (default 5)",
                    },
                    "filter_keyword": {
                        "type": "string",
                        "description": "Optional keyword or sender to filter emails by",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "enroll_buyer_post_close",
            "description": "Maya Reyes (Marketing Agent) enrolls a buyer client into the 1-Year Post-Close Smart Plan after closing on a home. Syncs contact to Brevo list 'Buyer Post-Close Drip', initializes attributes (CLOSE_DATE, PROPERTY_ADDRESS, IS_NEW_CONSTRUCTION), creates SQLite schedule tracking, and logs the smart plan activation note on the Twenty CRM contact timeline.",
            "parameters": {
                "type": "object",
                "properties": {
                    "contact_id": {"type": "string", "description": "Twenty CRM Person ID (optional if email or name provided)"},
                    "email": {"type": "string", "description": "Client email address"},
                    "name": {"type": "string", "description": "Client full name or first name"},
                    "close_date": {"type": "string", "description": "Closing date in YYYY-MM-DD format (defaults to today if omitted)"},
                    "property_address": {"type": "string", "description": "Purchased home address"},
                    "is_new_construction": {"type": "boolean", "description": "Whether the purchased property is new construction (eligible for 11-month builder warranty email)"},
                    "deal_id": {"type": "string", "description": "Optional Twenty CRM Opportunity / Deal ID"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_post_close_drips",
            "description": "Maya Reyes lists all active buyer clients enrolled in the Post-Close Smart Plan, showing days elapsed since closing, sent templates, and next scheduled touchpoints.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "process_post_close_drips",
            "description": "Maya Reyes evaluates all active buyer post-close enrollments against today's date, delivers due email templates via Brevo SMTP API, and attaches delivery verification notes to Twenty CRM contact records.",
            "parameters": {
                "type": "object",
                "properties": {
                    "force_contact_id": {"type": "string", "description": "Optional: test or process a single specific contact"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Live Web Search (Tavily/Brave free-tier capped at 900/mo & 35/day, with 15-min cache and free Google News RSS fallback). Returns ranked URLs, snippets, and structured citations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query string"},
                    "max_results": {"type": "integer", "description": "Max results (default 5)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "deep_search",
            "description": "Grok-style iterative DeepSearch: decomposes a complex question into parallel sub-queries, fetches top web pages, and returns verified facts + citations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string", "description": "Research question to investigate deeply"},
                    "depth": {"type": "integer", "description": "Research depth 1-2 (default 2)"},
                },
                "required": ["question"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_webpage",
            "description": "Fetches and extracts clean readable text from a public http/https URL (SSRF-protected).",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Public http/https URL"},
                    "max_chars": {"type": "integer", "description": "Max characters to extract (default 8000)"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_artifact",
            "description": "Searches or paginates a large tool output artifact stored by artifact_id so zero records are lost.",
            "parameters": {
                "type": "object",
                "properties": {
                    "artifact_id": {"type": "string", "description": "Artifact ID returned in a truncated tool preview"},
                    "query": {"type": "string", "description": "Optional substring filter"},
                    "offset": {"type": "integer", "description": "Pagination offset (default 0)"},
                    "limit": {"type": "integer", "description": "Max items per page (default 25)"},
                },
                "required": ["artifact_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "manage_plan",
            "description": "TodoWrite equivalent: creates or updates the visible step-by-step execution checklist for complex multi-step tasks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "steps": {
                        "type": "array",
                        "description": "List of plan steps with id, label, agent, and status (pending|in_progress|completed)",
                        "items": {"type": "object"},
                    },
                },
                "required": ["steps"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delegate_parallel",
            "description": "Dispatches multiple independent specialist subagents concurrently (in parallel) and collects all their reports in one turn.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tasks": {
                        "type": "array",
                        "description": "List of {target_agent, task_description, context_data} objects",
                        "items": {"type": "object"},
                    },
                },
                "required": ["tasks"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_quorum",
            "description": "Triggers the mandatory 16-agent All-Agent Quorum read-only parallel vote (including Mateo Cruz as Devil's Advocate and groupthink detection), persists the tally and all votes in SQLite, and enforces Hard-Block authority for auditor and tax_auditor.",
            "parameters": {
                "type": "object",
                "properties": {
                    "decision": {
                        "type": "string",
                        "description": "Clear statement of the big decision being voted on.",
                    },
                    "options": {
                        "type": "array",
                        "description": "List of at least 2 concrete options to evaluate.",
                        "items": {"type": "string"},
                    },
                    "context_data": {
                        "type": "string",
                        "description": "Relevant facts, evidence, constraints, or trade-offs for voters.",
                    },
                    "initiated_by": {
                        "type": "string",
                        "description": "Agent ID initiating the quorum (default: manager).",
                    },
                },
                "required": ["decision", "options"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "discover_web_ideas",
            "description": "Mateo Cruz (innovation_scout) searches free, zero-spend sources (DuckDuckGo, Hacker News, Reddit public JSON, design/SEO/social RSS) for new web features, UI design elements, tools, and viral social/reel formats without using Tavily or Brave.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Discovery search topic or trend query."},
                    "category": {"type": "string", "description": "One of: all, seo, social, design, tools."},
                    "max_results": {"type": "integer", "description": "Max items per source (default 8)."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_website_visuals",
            "description": "Mateo Cruz captures desktop & mobile screenshots of a public website via Playwright+Chromium, extracts DOM typography/colors/CTAs, and runs multimodal vision analysis.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Public http/https URL to visually inspect."},
                    "focus": {"type": "string", "description": "Visual or UX aspect to focus the critique on."},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_reel_visuals",
            "description": "Mateo Cruz dissects a public Instagram Reel, TikTok, or YouTube Short (or local MP4/image) into a 6-frame storyboard via yt-dlp+ffmpeg and runs multimodal vision analysis on hook, overlays, and pacing.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Public Reel/TikTok/Short URL."},
                    "local_media_path": {"type": "string", "description": "Optional local MP4 or image path."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_discovery_for_quorum",
            "description": "Saves Mateo Cruz's discovered idea and runs a 16-agent quorum voting strictly on: Implement in full, Implement partially, or Do not implement.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short descriptive title of the discovered idea."},
                    "target_team": {"type": "string", "description": "seo, social, or both."},
                    "category": {"type": "string", "description": "website_feature, design_element, tool, social_format, or viral_reel."},
                    "proposal": {"type": "string", "description": "Concrete proposal explaining what to build/adopt and why."},
                    "source_url": {"type": "string", "description": "Reference URL where the idea was found."},
                    "visual_summary": {"type": "string", "description": "Summary of visual teardown findings."},
                    "visual_artifact_path": {"type": "string", "description": "Path to saved screenshot or storyboard PNG."},
                },
                "required": ["title", "target_team", "category", "proposal"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "infra_list_containers",
            "description": "Ian Torres (IT Agent) lists all live Docker containers on Casa-poki with status and health.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "infra_check_monitors",
            "description": "Ian Torres (IT Agent) checks Uptime Kuma monitors for all Casa-poki services.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "infra_container_logs",
            "description": "Ian Torres (IT Agent) fetches recent tail logs for a specific Docker container.",
            "parameters": {
                "type": "object",
                "properties": {
                    "container_name": {"type": "string", "description": "Docker container name"},
                    "tail": {"type": "integer", "description": "Number of log lines (default 40)"},
                },
                "required": ["container_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "infra_restart_container",
            "description": "Ian Torres (IT Agent) restarts a Docker container (requires HITL approval; production real-estate is blocked).",
            "parameters": {
                "type": "object",
                "properties": {
                    "container_name": {"type": "string", "description": "Docker container name to restart"},
                },
                "required": ["container_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "manage_action_tasks",
            "description": "Creates, updates, lists, or auto-resolves tasks in Lokesh's Hybrid Action Center (Check-in Tasks Dashboard + Google Tasks sync for High Priority / Needs Input / Agent Blockers).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["create", "resolve", "list", "sync"],
                        "description": "'create' to open/update a task, 'resolve' to auto-resolve a task, 'list' to view open tasks, 'sync' to sync with Google Tasks & Gmail.",
                    },
                    "issue_key": {
                        "type": "string",
                        "description": "Deterministic key for deduplication (e.g. 'infra:cloudflared', 'agent:oauth_needed', 'work:client_followup'). Required for create/resolve.",
                    },
                    "title": {"type": "string", "description": "Short actionable title (required for create)."},
                    "description": {"type": "string", "description": "Details, diagnostics, or what input is needed."},
                    "priority": {"type": "string", "enum": ["high", "normal", "low"]},
                    "category": {"type": "string", "enum": ["agent_blocker", "infra", "ha", "gmail", "sms", "work", "crm"]},
                    "status": {"type": "string", "enum": ["open", "needs_input"]},
                    "resolution_note": {"type": "string", "description": "Note explaining how the issue was resolved (for resolve)."},
                },
                "required": ["action"],
            },
        },
    },
]

from social_tools import SOCIAL_TOOL_DEFINITIONS, execute_social_tool
from workspace_tools import WORKSPACE_TOOL_DEFINITIONS, execute_workspace_tool
from seo_tools import SEO_TOOL_DEFINITIONS, execute_seo_tool
from rezen_tools import REZEN_TOOL_DEFINITIONS, execute_rezen_tool
TOOL_SCHEMAS.extend(SOCIAL_TOOL_DEFINITIONS)
TOOL_SCHEMAS.extend(WORKSPACE_TOOL_DEFINITIONS)
TOOL_SCHEMAS.extend(SEO_TOOL_DEFINITIONS)
TOOL_SCHEMAS.extend(REZEN_TOOL_DEFINITIONS)


# =============================================================================
# Direct Twenty CRM Execution Handlers
# =============================================================================

def _snake_to_camel(s: str) -> str:
    """Converts snake_case string to camelCase. Leaves camelCase or single words unchanged."""
    if "_" not in s:
        return s
    parts = s.split("_")
    return parts[0] + "".join(x.capitalize() for x in parts[1:])


async def _direct_search_contacts(args: Dict[str, Any]) -> Dict[str, Any]:
    query = (args.get("query") or "all").strip().lower()
    limit = args.get("limit") or (500 if args.get("count_mode") else 50)
    
    # Twenty CRM REST API
    raw_res = await crm_get(f"/rest/people?limit=200&order=createdAt:desc")
    people = raw_res.get("data", {}).get("people", [])
    
    mapped_contacts: List[Dict[str, Any]] = []
    for p in people:
        if p.get("deletedAt"):
            continue
        first_name = (p.get("name") or {}).get("firstName") or ""
        last_name = (p.get("name") or {}).get("lastName") or ""
        full_name = f"{first_name} {last_name}".strip() or "Contact"
        email = (p.get("emails") or {}).get("primaryEmail") or ""
        phone = (p.get("phones") or {}).get("primaryPhoneNumber") or ""
        can_email_val = "True" if p.get("canEmail") else "False"
        
        c_obj = {
            "id": p.get("id"),
            "name": full_name,
            "company_id": p.get("companyId"),
            "phone": phone,
            "email": email,
            "role": p.get("contactRole") or "Customer",
            "can_email": can_email_val,
            "lead_source": p.get("leadSource") or "",
            "market": p.get("market") or "",
            "job_title": p.get("jobTitle") or "",
            "lifecycle_stage": p.get("lifecycleStage") or "",
            "partner_name": p.get("partnerName") or "",
            "address": p.get("primaryPropertyAddress") or "",
            "created_at": p.get("createdAt") or "",
            "created_date": (p.get("createdAt") or "")[:10],
            "updated_at": p.get("updatedAt") or "",
        }
        mapped_contacts.append(c_obj)

    # Sort contacts by created_at descending by default so recent contacts appear first
    sort_by = (args.get("sort_by") or "created_at").lower()
    order = (args.get("order") or "desc").lower()
    if sort_by in ("created_at", "date", "created"):
        mapped_contacts.sort(key=lambda c: c.get("created_at") or "", reverse=(order != "asc"))
    elif sort_by in ("updated_at", "updated", "recent_update"):
        mapped_contacts.sort(key=lambda c: c.get("updated_at") or "", reverse=(order != "asc"))
    elif sort_by == "name":
        mapped_contacts.sort(key=lambda c: (c.get("name") or "").lower(), reverse=(order == "desc"))
    else:
        mapped_contacts.sort(key=lambda c: c.get("created_at") or "", reverse=True)
        
    # Keyword filtering (ignore generic semantic query noise and inline filters like can_email:true)
    generic_query_patterns = [
        "all", "contacts", "users", "people", "list", "show all",
        "contacts can be emailed", "people who can be emailed",
        "can be emailed", "can email", "email", "phone",
        "can_email:true", "can_email:false", "can_email=true", "can_email=false"
    ]
    is_generic_query = (
        query in generic_query_patterns
        or query.startswith("can_email")
        or (":" in query and any(k in query for k in ["can_email", "phone", "email", "role", "market"]))
        or any(query.startswith(p) for p in ["contacts with", "people with", "who can", "contacts who"])
    )
    
    if query and not is_generic_query:
        mapped_contacts = [
            c for c in mapped_contacts
            if query in c["name"].lower()
            or query in c["email"].lower()
            or query in c["phone"].lower()
            or query in c["market"].lower()
            or query in c["lead_source"].lower()
            or query in c["job_title"].lower()
        ]
        
    # Structured criteria filtering
    if args.get("can_email") is not None:
        target_can_email = "True" if bool(args["can_email"]) else "False"
        mapped_contacts = [c for c in mapped_contacts if c["can_email"] == target_can_email]
        
    if args.get("phone_blank"):
        mapped_contacts = [c for c in mapped_contacts if not c["phone"] or c["phone"].strip() in ("", "N/A", "None")]
        
    if args.get("email_present"):
        mapped_contacts = [c for c in mapped_contacts if c["email"] and c["email"].strip() not in ("", "N/A", "None")]

    if args.get("market"):
        m_target = str(args["market"]).strip().lower()
        mapped_contacts = [c for c in mapped_contacts if m_target in (c.get("market") or "").lower()]

    if args.get("role"):
        r_target = str(args["role"]).strip().lower()
        mapped_contacts = [c for c in mapped_contacts if r_target in (c.get("role") or "").lower()]

    if args.get("lead_source"):
        ls_target = str(args["lead_source"]).strip().lower()
        mapped_contacts = [c for c in mapped_contacts if ls_target in (c.get("lead_source") or "").lower()]

    total_found = len(mapped_contacts)
    sliced = mapped_contacts[:limit]
    
    return {
        "ok": True,
        "tool": "search_contacts",
        "direct": True,
        "total_found": total_found,
        "contacts": sliced,
    }


async def _direct_create_contact(args: Dict[str, Any]) -> Dict[str, Any]:
    full_name = (args.get("name") or args.get("full_name") or "").strip()
    email_val = (args.get("email") or args.get("primary_email") or "").strip()
    phone_val = str(args.get("phone_number") or args.get("phone") or "").strip()
    
    if not full_name and not email_val and not phone_val:
        return {"ok": False, "tool": "create_contact", "error": "Name, email, or phone is required."}
        
    name_parts = full_name.split(" ", 1) if full_name else []
    first_name = name_parts[0] if name_parts else "New"
    last_name = name_parts[1] if len(name_parts) > 1 else "Lead"
    
    payload: Dict[str, Any] = {
        "name": {"firstName": first_name, "lastName": last_name},
        "leadSource": args.get("lead_source") or args.get("leadSource") or "AI Agent",
        "contactRole": args.get("role") or args.get("contactRole") or "Customer",
        "canEmail": True if args.get("can_email") is None else (str(args.get("can_email")).lower() in ("true", "1", "yes")),
    }
    if email_val:
        payload["emails"] = {"primaryEmail": email_val}
    if phone_val:
        digits = re.sub(r"[^0-9]", "", phone_val)
        clean_digits = digits[1:] if len(digits) == 11 and digits.startswith("1") else digits
        payload["phones"] = {
            "primaryPhoneCallingCode": "+1",
            "primaryPhoneCountryCode": "US",
            "primaryPhoneNumber": clean_digits,
        }
        
    alias_map = {
        "role": "contactRole",
        "contact_role": "contactRole",
        "source": "leadSource",
        "lead_source": "leadSource",
        "market": "market",
        "job_title": "jobTitle",
        "address": "primaryPropertyAddress",
        "property_address": "primaryPropertyAddress",
        "primary_property_address": "primaryPropertyAddress",
        "partner_name": "partnerName",
        "lifecycle_stage": "lifecycleStage",
        "past_client_type": "pastClientType",
    }
    for a_key, camel in alias_map.items():
        if args.get(a_key) is not None:
            payload[camel] = str(args[a_key]).strip()
            
    # Dynamic passthrough for any other fields
    excluded = {
        "name", "full_name", "first_name", "last_name",
        "email", "primary_email", "phone", "phone_number",
        "can_email", "tool", "direct", "sessionId", "session_id", "notes", "note"
    } | set(alias_map.keys())
    for k, v in args.items():
        if k not in excluded and v is not None:
            camel_k = _snake_to_camel(k)
            payload[camel_k] = v
            
    res = await crm_post("/rest/people", payload)
    new_person = res.get("data", {}).get("createPerson", {})
    new_id = new_person.get("id")
    
    note_content = args.get("notes") or args.get("note")
    if note_content and new_id:
        try:
            await _direct_manage_notes({
                "action": "create",
                "contact_id": new_id,
                "title": "Initial Contact Note",
                "content": str(note_content),
            })
        except Exception as ne:
            logger.warning(f"Could not attach note to new contact {new_id}: {ne}")

    return {
        "ok": True,
        "tool": "create_contact",
        "direct": True,
        "id": new_id,
        "name": full_name or f"{first_name} {last_name}",
        "contact": new_person,
        "fields_created": list(payload.keys()),
        "message": "Contact created successfully in Twenty CRM.",
    }


async def _direct_update_contact(args: Dict[str, Any]) -> Dict[str, Any]:
    target_id = args.get("contact_id")
    target_name = args.get("target_name")
    
    if not target_id:
        if not target_name:
            return {"ok": False, "tool": "update_contact", "error": "Either contact_id or target_name is required."}
        # Resolve target_name by searching
        search_res = await _direct_search_contacts({"query": target_name})
        contacts = search_res.get("contacts", [])
        if not contacts:
            return {"ok": False, "tool": "update_contact", "error": f"Contact '{target_name}' not found."}
        target_id = contacts[0]["id"]
        
    update_payload: Dict[str, Any] = {}
    new_name = (args.get("name") or args.get("new_name") or args.get("full_name") or "").strip()
    if new_name:
        parts = new_name.split(" ", 1)
        update_payload["name"] = {
            "firstName": parts[0],
            "lastName": parts[1] if len(parts) > 1 else "",
        }
    elif args.get("first_name") or args.get("last_name"):
        name_obj: Dict[str, str] = {}
        if args.get("first_name"):
            name_obj["firstName"] = str(args["first_name"]).strip()
        if args.get("last_name"):
            name_obj["lastName"] = str(args["last_name"]).strip()
        update_payload["name"] = name_obj

    phone_val = args.get("phone_number") or args.get("phone")
    if phone_val:
        digits = re.sub(r"[^0-9]", "", str(phone_val))
        clean_digits = digits[1:] if len(digits) == 11 and digits.startswith("1") else digits
        update_payload["phones"] = {
            "primaryPhoneCallingCode": "+1",
            "primaryPhoneCountryCode": "US",
            "primaryPhoneNumber": clean_digits,
        }

    email_val = args.get("email") or args.get("primary_email")
    if email_val:
        update_payload["emails"] = {"primaryEmail": str(email_val).strip()}

    boolean_fields = {
        "can_email": "canEmail",
        "search_active": "searchActive",
        "portal_active": "portalActive",
        "bba_signed": "bbaSigned",
        "home_maintenance_tips": "homeMaintenanceTips",
    }
    for b_key, camel in boolean_fields.items():
        if args.get(b_key) is not None:
            update_payload[camel] = str(args[b_key]).lower() in ("true", "1", "yes")

    alias_map = {
        "role": "contactRole",
        "contact_role": "contactRole",
        "source": "leadSource",
        "lead_source": "leadSource",
        "market": "market",
        "job_title": "jobTitle",
        "partner_name": "partnerName",
        "address": "primaryPropertyAddress",
        "property_address": "primaryPropertyAddress",
        "primary_property_address": "primaryPropertyAddress",
        "bba_signed_date": "bbaSignedDate",
        "bba_expiration_date": "bbaExpirationDate",
        "last_portal_activity_at": "lastPortalActivityAt",
        "past_client_type": "pastClientType",
    }
    for a_key, camel in alias_map.items():
        if args.get(a_key) is not None:
            update_payload[camel] = str(args[a_key]).strip()

    # Dynamic notes attachment
    note_content = args.get("notes") or args.get("note")
    if note_content and target_id:
        try:
            await _direct_manage_notes({
                "action": "create",
                "contact_id": target_id,
                "title": "Contact Note",
                "content": str(note_content),
            })
        except Exception as ne:
            logger.warning(f"Could not automatically attach note to contact {target_id}: {ne}")

    # Lifecycle Stage with Regression Guardrails
    new_stage = args.get("lifecycle_stage") or args.get("lifecycleStage")
    if new_stage:
        clean_new = str(new_stage).strip()
        stage_hierarchy = {
            "lead": 1,
            "engaged": 2,
            "active client": 3,
            "pending": 4,
            "past client": 5,
        }
        force_override = args.get("force_stage_update", False)
        if not force_override:
            try:
                curr_res = await crm_get(f"/rest/people/{target_id}")
                curr_person = curr_res.get("data", {}).get("person") or {}
                curr_stage = (curr_person.get("lifecycleStage") or "Lead").strip().lower()
                curr_rank = stage_hierarchy.get(curr_stage, 1)
                new_rank = stage_hierarchy.get(clean_new.lower(), 1)
                # Guardrail: Prevent downgrading unless explicitly forced
                if new_rank < curr_rank and curr_rank != 5:
                    logger.info(
                        f"Stage regression prevented for {target_id}: '{curr_stage}' ({curr_rank}) -> '{clean_new}' ({new_rank}). Retaining current stage."
                    )
                else:
                    update_payload["lifecycleStage"] = clean_new
            except Exception as e:
                logger.warning(f"Could not check current stage for regression guardrail: {e}")
                update_payload["lifecycleStage"] = clean_new
        else:
            update_payload["lifecycleStage"] = clean_new

    # Dynamic Passthrough for any other unhandled keys
    metadata_keys = {
        "contact_id", "target_name", "force_stage_update", "tool", "action",
        "direct", "sessionId", "session_id", "notes", "note",
        "name", "new_name", "full_name", "first_name", "last_name",
        "phone", "phone_number", "phoneNumber", "email", "primary_email",
        "lifecycle_stage", "lifecycleStage",
    }
    excluded_keys = metadata_keys | set(boolean_fields.keys()) | set(alias_map.keys())
    for k, v in args.items():
        if k not in excluded_keys and v is not None:
            camel_k = _snake_to_camel(k)
            update_payload[camel_k] = v

    if not update_payload:
        if note_content:
            return {
                "ok": True,
                "tool": "update_contact",
                "direct": True,
                "updated_id": target_id,
                "name": new_name or target_name,
                "fields_updated": ["notes"],
                "updated_values": {"notes": note_content},
                "message": f"Note attached to contact '{new_name or target_name}' successfully.",
            }
        return {"ok": False, "tool": "update_contact", "error": "No fields specified to update."}
        
    await crm_patch(f"/rest/people/{target_id}", update_payload)
    display_name = new_name or target_name or target_id
    return {
        "ok": True,
        "tool": "update_contact",
        "direct": True,
        "updated_id": target_id,
        "name": new_name or target_name,
        "fields_updated": list(update_payload.keys()),
        "updated_values": update_payload,
        "message": f"Contact '{display_name}' updated successfully in Twenty CRM.",
    }


async def _direct_delete_contact(args: Dict[str, Any]) -> Dict[str, Any]:
    target_id = args.get("contact_id")
    target_name = args.get("name")
    
    if not target_id:
        if not target_name:
            return {"ok": False, "tool": "delete_contact", "error": "Either contact_id or name is required."}
        search_res = await _direct_search_contacts({"query": target_name})
        contacts = search_res.get("contacts", [])
        if not contacts:
            return {"ok": False, "tool": "delete_contact", "error": f"Contact '{target_name}' not found."}
        target_id = contacts[0]["id"]
        
    await crm_delete(f"/rest/people/{target_id}")
    return {
        "ok": True,
        "tool": "delete_contact",
        "direct": True,
        "deleted_id": target_id,
        "message": "Contact deleted successfully from Twenty CRM.",
    }


async def _direct_manage_notes(args: Dict[str, Any]) -> Dict[str, Any]:
    action = (args.get("action") or "list").lower()
    
    if action == "create":
        title = args.get("title") or "Note"
        content = args.get("content") or ""
        contact_id = args.get("contact_id")
        target_name = args.get("target_name")
        
        if not contact_id and target_name:
            search_res = await _direct_search_contacts({"query": target_name})
            contacts = search_res.get("contacts", [])
            if contacts:
                contact_id = contacts[0]["id"]
                
        note_res = await crm_post("/rest/notes", {
            "title": title,
            "bodyV2": {"markdown": content},
        })
        note_id = note_res.get("data", {}).get("createNote", {}).get("id")
        
        if note_id and contact_id:
            try:
                await crm_post("/rest/noteTargets", {
                    "noteId": note_id,
                    "targetPersonId": contact_id,
                })
            except Exception as e:
                logger.warning(f"Could not link noteTarget: {e}")
                
        return {
            "ok": True,
            "tool": "manage_notes",
            "direct": True,
            "id": note_id,
            "title": title,
            "message": "Note created and attached successfully.",
        }
        
    # List notes
    raw_res = await crm_get("/rest/notes?limit=50&order=createdAt:desc")
    notes_list = raw_res.get("data", {}).get("notes", [])
    mapped_notes = [
        {
            "id": n.get("id"),
            "title": n.get("title"),
            "body": (n.get("bodyV2") or {}).get("markdown"),
            "created_at": n.get("createdAt"),
        }
        for n in notes_list
    ]
    return {
        "ok": True,
        "tool": "manage_notes",
        "direct": True,
        "total": len(mapped_notes),
        "notes": mapped_notes,
    }


async def _direct_manage_tasks(args: Dict[str, Any]) -> Dict[str, Any]:
    action = (args.get("action") or "list").lower()
    
    if action == "create":
        title = args.get("title") or "Follow-up Task"
        priority = args.get("priority", "MEDIUM")
        contact_id = args.get("contact_id")
        
        task_res = await crm_post("/rest/tasks", {
            "title": title,
            "bodyV2": {"markdown": f"Priority: {priority}"},
            "status": "TODO",
        })
        task_id = task_res.get("data", {}).get("createTask", {}).get("id")
        
        if task_id and contact_id:
            try:
                await crm_post("/rest/taskTargets", {
                    "taskId": task_id,
                    "targetPersonId": contact_id,
                })
            except Exception as e:
                logger.warning(f"Could not link taskTarget: {e}")
                
        return {
            "ok": True,
            "tool": "manage_tasks",
            "direct": True,
            "id": task_id,
            "title": title,
            "message": "Task created successfully.",
        }
        
    if action == "delete":
        task_id = args.get("task_id")
        if not task_id:
            return {"ok": False, "tool": "manage_tasks", "error": "task_id is required for deletion."}
        await crm_delete(f"/rest/tasks/{task_id}")
        return {"ok": True, "tool": "manage_tasks", "direct": True, "deleted_id": task_id}
        
    raw_res = await crm_get("/rest/tasks?limit=50&order=createdAt:desc")
    tasks_list = raw_res.get("data", {}).get("tasks", [])
    mapped_tasks = [
        {
            "id": t.get("id"),
            "title": t.get("title"),
            "status": t.get("status"),
            "description": (t.get("bodyV2") or {}).get("markdown"),
            "due_date": t.get("dueAt"),
        }
        for t in tasks_list
    ]
    return {
        "ok": True,
        "tool": "manage_tasks",
        "direct": True,
        "total": len(mapped_tasks),
        "tasks": mapped_tasks,
    }


def _normalize_street_key(addr: str) -> str:
    """Normalize street address for deduplicating deals across formatting variations."""
    if not addr:
        return ""
    street = addr.split(",")[0].strip().lower()
    street = re.sub(r"[^a-z0-9\s]", " ", street)
    replacements = {
        "avenue": "ave", "street": "st", "road": "rd", "court": "ct",
        "drive": "dr", "boulevard": "blvd", "lane": "ln", "place": "pl",
        "east": "e", "west": "w", "north": "n", "south": "s",
    }
    tokens = [replacements.get(t, t) for t in street.split()]
    return " ".join(tokens)


async def _direct_manage_opportunities(args: Dict[str, Any]) -> Dict[str, Any]:
    action = args.get("action", "list").lower()

    if action == "create":
        name = args.get("name")
        property_address = args.get("property_address") or name
        if not property_address:
            return {"ok": False, "tool": "manage_opportunities", "error": "Property address or name is required."}

        # Upsert check: reuse existing active deal for the same normalized street address
        norm_target = _normalize_street_key(property_address)
        if norm_target:
            try:
                existing_res = await crm_get("/rest/opportunities?limit=100&order=createdAt:desc")
                for opp in existing_res.get("data", {}).get("opportunities", []):
                    if opp.get("deletedAt"):
                        continue
                    if (opp.get("dealStage") or "").upper() in ("TERMINATED", "CLOSED_WON"):
                        continue
                    existing_addr = opp.get("propertyAddress") or opp.get("name") or ""
                    if _normalize_street_key(existing_addr) == norm_target:
                        update_args = dict(args)
                        update_args["action"] = "update"
                        update_args["opportunity_id"] = opp.get("id")
                        return await _direct_manage_opportunities(update_args)
            except Exception as ue:
                logger.warning(f"Deal upsert check failed, proceeding with create: {ue}")

        contact_id = args.get("contact_id")
        if not contact_id and args.get("target_name"):
            search_res = await _direct_search_contacts({"query": args["target_name"]})
            contacts = search_res.get("contacts", [])
            if contacts:
                contact_id = contacts[0]["id"]

        deal_type = args.get("deal_type", "Buyer")
        deal_stage = args.get("deal_stage", "OFFER_SUBMITTED" if deal_type == "Buyer" else "ACTIVE_LISTING")

        stage_mapping = {
            "SHOWING_PREP": "NEW",
            "ACTIVE_LISTING": "SCREENING",
            "OFFER_SUBMITTED": "PROPOSAL",
            "UNDER_CONTRACT": "MEETING",
            "INSPECTION_PHASE": "MEETING",
            "CLOSED_WON": "CUSTOMER",
            "TERMINATED": "NEW",
        }
        enum_stage = stage_mapping.get(deal_stage.upper(), "PROPOSAL")

        payload: Dict[str, Any] = {
            "name": f"[{deal_type}] {property_address}",
            "dealType": deal_type,
            "dealStage": deal_stage,
            "propertyAddress": property_address,
            "stage": enum_stage,
        }
        if contact_id:
            payload["pointOfContactId"] = contact_id
        if args.get("co_clients"):
            payload["coClients"] = args["co_clients"]
        if args.get("offer_date"):
            payload["offerDate"] = args["offer_date"]
        if args.get("mutual_acceptance_date"):
            payload["mutualAcceptanceDate"] = args["mutual_acceptance_date"]
        if args.get("inspection_date"):
            payload["inspectionDate"] = args["inspection_date"]
        if args.get("close_date"):
            payload["closeDate"] = args["close_date"]
        if args.get("escrow_company"):
            payload["escrowCompany"] = args["escrow_company"]
        if args.get("amount"):
            try:
                amt = float(args["amount"])
                payload["amount"] = {"amountMicros": int(amt * 1_000_000), "currencyCode": "USD"}
            except Exception:
                pass

        res = await crm_post("/rest/opportunities", payload)
        new_opp = res.get("data", {}).get("createOpportunity", {})
        opp_id = new_opp.get("id")

        # Promote contact stage to Pending if Under Contract or keep Active Client
        if contact_id:
            try:
                contact_stage = "Pending" if deal_stage in ("UNDER_CONTRACT", "INSPECTION_PHASE") else "Active Client"
                patch_payload = {
                    "primaryPropertyAddress": property_address,
                    "lifecycleStage": contact_stage,
                }
                if deal_type:
                    patch_payload["contactRole"] = deal_type
                await crm_patch(f"/rest/people/{contact_id}", patch_payload)
            except Exception as e:
                logger.warning(f"Could not update primary contact stage: {e}")

        return {
            "ok": True,
            "tool": "manage_opportunities",
            "action": "create",
            "id": opp_id,
            "name": payload["name"],
            "deal": new_opp,
            "message": f"Deal '{payload['name']}' created successfully in Twenty CRM.",
        }

    elif action == "update":
        opp_id = args.get("opportunity_id") or args.get("id")
        if not opp_id and args.get("name"):
            # Search by name or normalized street address
            raw_res = await crm_get("/rest/opportunities?limit=100")
            norm_q = _normalize_street_key(args["name"])
            for o in raw_res.get("data", {}).get("opportunities", []):
                if o.get("deletedAt"):
                    continue
                o_name = o.get("name") or ""
                o_addr = o.get("propertyAddress") or o_name
                if args["name"].lower() in o_name.lower() or (norm_q and norm_q == _normalize_street_key(o_addr)):
                    opp_id = o.get("id")
                    break

        if not opp_id:
            return {"ok": False, "tool": "manage_opportunities", "error": "Opportunity ID or name is required."}

        patch_payload: Dict[str, Any] = {}
        if args.get("property_address"):
            patch_payload["propertyAddress"] = args["property_address"]
        if args.get("deal_type"):
            patch_payload["dealType"] = args["deal_type"]
        if args.get("co_clients"):
            patch_payload["coClients"] = args["co_clients"]
        if args.get("offer_date"):
            patch_payload["offerDate"] = args["offer_date"]
        if args.get("mutual_acceptance_date"):
            patch_payload["mutualAcceptanceDate"] = args["mutual_acceptance_date"]
        if args.get("inspection_date"):
            patch_payload["inspectionDate"] = args["inspection_date"]
        if args.get("close_date"):
            patch_payload["closeDate"] = args["close_date"]
        if args.get("escrow_company"):
            patch_payload["escrowCompany"] = args["escrow_company"]
        if args.get("amount"):
            try:
                amt = float(args["amount"])
                patch_payload["amount"] = {"amountMicros": int(amt * 1_000_000), "currencyCode": "USD"}
            except Exception:
                pass

        deal_stage = args.get("deal_stage")
        if deal_stage:
            patch_payload["dealStage"] = deal_stage
            stage_mapping = {
                "SHOWING_PREP": "NEW",
                "ACTIVE_LISTING": "SCREENING",
                "OFFER_SUBMITTED": "PROPOSAL",
                "UNDER_CONTRACT": "MEETING",
                "INSPECTION_PHASE": "MEETING",
                "CLOSED_WON": "CUSTOMER",
                "TERMINATED": "NEW",
            }
            patch_payload["stage"] = stage_mapping.get(deal_stage.upper(), "PROPOSAL")

        res = await crm_patch(f"/rest/opportunities/{opp_id}", patch_payload)

        # Handle Fall-Through Protocol or Closing Synchronization
        if deal_stage:
            try:
                opp_details = await crm_get(f"/rest/opportunities/{opp_id}")
                opp_data = opp_details.get("data", {}).get("opportunity", {})
                poc_id = opp_data.get("pointOfContactId")
                dtype = opp_data.get("dealType") or "Buyer"
                addr = opp_data.get("propertyAddress") or opp_data.get("name")

                co_str = opp_data.get("coClients") or ""
                co_ids = re.findall(r"ID:\s*([0-9a-fA-F-]{36})", co_str)
                all_client_ids = [cid for cid in dict.fromkeys([poc_id] + co_ids) if cid]

                for cid in all_client_ids:
                    if deal_stage in ("UNDER_CONTRACT", "INSPECTION_PHASE"):
                        await crm_patch(f"/rest/people/{cid}", {
                            "lifecycleStage": "Pending",
                            "primaryPropertyAddress": addr,
                        })
                    elif deal_stage == "TERMINATED":
                        # Revert contact back to Active Client
                        await crm_patch(f"/rest/people/{cid}", {"lifecycleStage": "Active Client"})
                        logger.info(f"Fall-through protocol: Reverted contact '{cid}' to 'Active Client'.")
                    elif deal_stage == "CLOSED_WON":
                        # Mark contact as Past Client with Buyer/Seller segmentation
                        past_type = "Buyer" if "buyer" in dtype.lower() else "Seller"
                        is_maint_tips = (past_type == "Buyer")
                        await crm_patch(
                            f"/rest/people/{cid}",
                            {
                                "lifecycleStage": "Past Client",
                                "pastClientType": past_type,
                                "homeMaintenanceTips": is_maint_tips,
                                "primaryPropertyAddress": addr,
                            },
                        )
                        logger.info(
                            f"Closing finalized: Contact '{cid}' marked as Past Client ({past_type}, maintenance_tips={is_maint_tips})."
                        )
                        # Auto-Trigger Buyer Post-Close Smart Plan via Marketing Agent
                        if past_type == "Buyer":
                            c_date = opp_data.get("closeDate") or datetime.utcnow().strftime("%Y-%m-%d")
                            is_new_c = bool("new construction" in (opp_data.get("name") or "").lower())
                            enroll_res = await _direct_enroll_buyer_post_close({
                                "contact_id": cid,
                                "close_date": c_date,
                                "property_address": addr,
                                "deal_id": opp_id,
                                "is_new_construction": is_new_c,
                            })
                            logger.info(f"Auto-enrolled buyer into Post-Close Smart Plan: {enroll_res}")
            except Exception as e:
                logger.warning(f"Error handling post-deal stage synchronization: {e}")

        return {
            "ok": True,
            "tool": "manage_opportunities",
            "action": "update",
            "id": opp_id,
            "updated_fields": list(patch_payload.keys()),
            "message": f"Deal '{opp_id}' updated successfully in Twenty CRM.",
        }

    # Default: List deals
    raw_res = await crm_get("/rest/opportunities?limit=50&order=createdAt:desc")
    opps_list = raw_res.get("data", {}).get("opportunities", [])
    mapped_opps = [
        {
            "id": o.get("id"),
            "name": o.get("name"),
            "contact_id": o.get("pointOfContactId"),
            "deal_type": o.get("dealType"),
            "deal_stage": o.get("dealStage"),
            "property_address": o.get("propertyAddress"),
            "co_clients": o.get("coClients"),
            "close_date": o.get("closeDate"),
            "offer_date": o.get("offerDate"),
            "inspection_date": o.get("inspectionDate"),
            "stage": o.get("stage"),
        }
        for o in opps_list
    ]
    return {
        "ok": True,
        "tool": "manage_opportunities",
        "action": "list",
        "direct": True,
        "total": len(mapped_opps),
        "opportunities": mapped_opps,
    }


async def _direct_crm_entity_operation(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_entity = (args.get("entity") or "people").strip()
    entity_map = {
        "person": "people",
        "people": "people",
        "contact": "people",
        "contacts": "people",
        "opportunity": "opportunities",
        "opportunities": "opportunities",
        "deal": "opportunities",
        "deals": "opportunities",
        "task": "tasks",
        "tasks": "tasks",
        "note": "notes",
        "notes": "notes",
        "company": "companies",
        "companies": "companies",
        "notetarget": "noteTargets",
        "notetargets": "noteTargets",
        "note_target": "noteTargets",
        "note_targets": "noteTargets",
        "tasktarget": "taskTargets",
        "tasktargets": "taskTargets",
        "task_target": "taskTargets",
        "task_targets": "taskTargets",
    }
    entity = entity_map.get(raw_entity.lower(), raw_entity)
    action = (args.get("action") or "list").strip().lower()
    entity_id = args.get("id") or args.get("entity_id")
    data = args.get("data") or {}
    filter_val = args.get("filter") or args.get("query_params")

    # Normalize data dictionary keys
    normalized_data: Dict[str, Any] = {}
    if isinstance(data, dict):
        for k, v in data.items():
            if k in ("name", "full_name") and entity == "people" and isinstance(v, str):
                parts = v.strip().split(" ", 1)
                normalized_data["name"] = {"firstName": parts[0], "lastName": parts[1] if len(parts) > 1 else ""}
            elif k in ("phone", "phone_number") and entity == "people" and isinstance(v, str):
                digits = re.sub(r"[^0-9]", "", v)
                clean_digits = digits[1:] if len(digits) == 11 and digits.startswith("1") else digits
                normalized_data["phones"] = {
                    "primaryPhoneCallingCode": "+1",
                    "primaryPhoneCountryCode": "US",
                    "primaryPhoneNumber": clean_digits,
                }
            elif k in ("email", "primary_email") and entity == "people" and isinstance(v, str):
                normalized_data["emails"] = {"primaryEmail": v.strip()}
            elif k == "role" and entity == "people":
                normalized_data["contactRole"] = v
            else:
                camel_k = _snake_to_camel(k)
                normalized_data[camel_k] = v

    if action in ("get", "read", "find"):
        if entity_id:
            res = await crm_get(f"/rest/{entity}/{entity_id}")
            entity_data = res.get("data", {})
            return {
                "ok": True,
                "tool": "crm_entity_operation",
                "entity": entity,
                "action": "get",
                "id": entity_id,
                "data": entity_data,
                "message": f"Successfully retrieved {entity} record {entity_id}.",
            }
        else:
            query_str = f"?{filter_val}" if filter_val else "?limit=50&order=createdAt:desc"
            res = await crm_get(f"/rest/{entity}{query_str}")
            return {
                "ok": True,
                "tool": "crm_entity_operation",
                "entity": entity,
                "action": "list",
                "data": res.get("data", {}),
                "message": f"Successfully listed {entity} records.",
            }

    elif action in ("list", "search"):
        query_str = f"?{filter_val}" if filter_val else "?limit=50&order=createdAt:desc"
        res = await crm_get(f"/rest/{entity}{query_str}")
        return {
            "ok": True,
            "tool": "crm_entity_operation",
            "entity": entity,
            "action": "list",
            "data": res.get("data", {}),
            "message": f"Successfully listed {entity} records.",
        }

    elif action in ("create", "insert", "post"):
        if not normalized_data:
            return {"ok": False, "tool": "crm_entity_operation", "error": f"No data provided to create {entity}."}
        res = await crm_post(f"/rest/{entity}", normalized_data)
        created_data = res.get("data", {})
        created_id = None
        for val in created_data.values():
            if isinstance(val, dict) and "id" in val:
                created_id = val["id"]
                break
        return {
            "ok": True,
            "tool": "crm_entity_operation",
            "entity": entity,
            "action": "create",
            "id": created_id,
            "data": created_data,
            "message": f"Successfully created {entity} record (ID: {created_id}).",
        }

    elif action in ("update", "patch", "modify"):
        if not entity_id:
            return {"ok": False, "tool": "crm_entity_operation", "error": f"Entity ID is required to update {entity}."}
        if not normalized_data:
            return {"ok": False, "tool": "crm_entity_operation", "error": f"No fields provided to update {entity}."}
        res = await crm_patch(f"/rest/{entity}/{entity_id}", normalized_data)
        return {
            "ok": True,
            "tool": "crm_entity_operation",
            "entity": entity,
            "action": "update",
            "id": entity_id,
            "updated_fields": list(normalized_data.keys()),
            "data": res.get("data", {}),
            "message": f"Successfully updated {entity} record {entity_id}.",
        }

    elif action in ("delete", "remove"):
        if not entity_id:
            return {"ok": False, "tool": "crm_entity_operation", "error": f"Entity ID is required to delete {entity}."}
        res = await crm_delete(f"/rest/{entity}/{entity_id}")
        return {
            "ok": True,
            "tool": "crm_entity_operation",
            "entity": entity,
            "action": "delete",
            "id": entity_id,
            "message": f"Successfully deleted {entity} record {entity_id}.",
        }

    else:
        return {"ok": False, "tool": "crm_entity_operation", "error": f"Unsupported action '{action}' for entity '{entity}'."}


# =============================================================================
# Brevo Marketing & Buyer Post-Close Automation Handlers
# =============================================================================

def _brevo_headers() -> Dict[str, str]:
    return {
        "api-key": BREVO_API_KEY,
        "User-Agent": "Mozilla/5.0",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


async def _sync_contact_to_brevo_drip(
    email: str,
    first_name: str,
    last_name: str,
    property_address: str,
    close_date: str,
    is_new_construction: bool = False,
) -> Dict[str, Any]:
    url = f"{BREVO_BASE_URL}/v3/contacts"
    payload = {
        "email": email.strip().lower(),
        "attributes": {
            "FIRSTNAME": first_name or "",
            "LASTNAME": last_name or "",
            "ROLE": "Buyer",
            "CLOSE_DATE": close_date or "",
            "PROPERTY_ADDRESS": property_address or "",
            "IS_NEW_CONSTRUCTION": bool(is_new_construction),
        },
        "listIds": [BREVO_POST_CLOSE_LIST_ID],
        "updateEnabled": True,
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, headers=_brevo_headers(), json=payload)
            if resp.status_code in (200, 201, 204):
                return {"ok": True, "status": resp.status_code}
            logger.warning(f"Brevo contact sync returned {resp.status_code}: {resp.text}")
            return {"ok": False, "status": resp.status_code, "error": resp.text}
    except Exception as e:
        logger.error(f"Error syncing contact to Brevo: {e}")
        return {"ok": False, "error": str(e)}


async def _send_brevo_template(
    email: str,
    name: str,
    template_id: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    url = f"{BREVO_BASE_URL}/v3/smtp/email"
    payload: Dict[str, Any] = {
        "to": [{"email": email.strip().lower(), "name": name or "Valued Client"}],
        "templateId": int(template_id),
        "params": params or {},
    }
    if int(template_id) == 6:
        default_path = (
            "/app/assets/home-maintenance-guide-classic.pdf"
            if os.path.exists("/app/assets/home-maintenance-guide-classic.pdf")
            else "/home/lokesh/Casa-poki/agents/assets/home-maintenance-guide-classic.pdf"
        )
        guide_path = os.environ.get("MAINTENANCE_GUIDE_PDF_PATH", default_path)
        if os.path.exists(guide_path):
            with open(guide_path, "rb") as f:
                b64_pdf = base64.b64encode(f.read()).decode("ascii")
            payload["attachment"] = [
                {
                    "content": b64_pdf,
                    "name": "Home_Maintenance_Guide_Lokesh_Chanana.pdf",
                }
            ]
        else:
            logger.warning(f"Maintenance guide PDF not found at {guide_path}")
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, headers=_brevo_headers(), json=payload)
            if resp.status_code in (200, 201, 202):
                data = resp.json()
                return {"ok": True, "message_id": data.get("messageId"), "status": resp.status_code}
            return {"ok": False, "status": resp.status_code, "error": resp.text}
    except Exception as e:
        return {"ok": False, "error": str(e)}


async def _direct_enroll_buyer_post_close(args: Dict[str, Any]) -> Dict[str, Any]:
    contact_id = args.get("contact_id")
    email = args.get("email")
    name = args.get("name") or ""
    property_address = args.get("property_address") or ""
    deal_id = args.get("deal_id")
    is_new_construction = bool(args.get("is_new_construction", False))
    close_date = args.get("close_date") or datetime.utcnow().strftime("%Y-%m-%d")

    contact_data = None
    if contact_id:
        try:
            res = await crm_get(f"/rest/people/{contact_id}")
            contact_data = res.get("data", {}).get("person")
        except Exception:
            pass

    if not contact_data and email:
        search_res = await _direct_search_contacts({"query": email})
        contacts = search_res.get("contacts", [])
        if contacts:
            contact_data = contacts[0]
            contact_id = contact_data.get("id")

    if not contact_data and name:
        search_res = await _direct_search_contacts({"query": name})
        contacts = search_res.get("contacts", [])
        if contacts:
            contact_data = contacts[0]
            contact_id = contact_data.get("id")

    first_name = ""
    last_name = ""
    if contact_data:
        first_name = contact_data.get("firstName") or (contact_data.get("name", {}).get("firstName") if isinstance(contact_data.get("name"), dict) else "")
        last_name = contact_data.get("lastName") or (contact_data.get("name", {}).get("lastName") if isinstance(contact_data.get("name"), dict) else "")
        if not email:
            email = contact_data.get("email") or (contact_data.get("emails", {}).get("primaryEmail") if isinstance(contact_data.get("emails"), dict) else "")
        if not property_address:
            property_address = contact_data.get("primaryPropertyAddress") or contact_data.get("address") or ""
    elif name:
        parts = name.strip().split(" ", 1)
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ""

    if not email:
        return {"ok": False, "tool": "enroll_buyer_post_close", "error": "Client email is required to enroll in post-close smart plan."}

    full_name = f"{first_name} {last_name}".strip() or name or "Valued Client"

    brevo_sync = await _sync_contact_to_brevo_drip(
        email=email,
        first_name=first_name,
        last_name=last_name,
        property_address=property_address,
        close_date=close_date,
        is_new_construction=is_new_construction,
    )

    if not brevo_sync.get("ok"):
        return {
            "ok": False,
            "tool": "enroll_buyer_post_close",
            "email": email,
            "brevo_list_id": BREVO_POST_CLOSE_LIST_ID,
            "error": f"Failed to sync contact to Brevo List #{BREVO_POST_CLOSE_LIST_ID}: {brevo_sync.get('error', 'unknown error')}",
        }

    # Hosted Brevo Automation ("Buyer Post-Close 1-Year Drip") triggers directly on List #14;
    # do not queue a duplicate local agent-hub drip in state_store.

    if contact_id:
        try:
            note_content = (
                f"### 🏡 Buyer Post-Close Smart Plan Activated\n"
                f"- **Closing Date:** {close_date}\n"
                f"- **Property:** {property_address or 'N/A'}\n"
                f"- **New Construction:** {'Yes (11-Month Warranty active)' if is_new_construction else 'No'}\n"
                f"- **Brevo List:** `Buyer Post-Close Drip` (ID: {BREVO_POST_CLOSE_LIST_ID})\n"
                f"- **Delivery Engine:** Hosted Brevo Automation (`Buyer Post-Close 1-Year Drip`)\n"
                f"- **Sequence:** 12 automated homeowner touchpoints across Days 1–360 (Day 280 tax statement skipped per custom branding)."
            )
            note_res = await crm_post("/rest/notes", {"title": "Buyer Post-Close Smart Plan Activated", "body": note_content})
            note_id = note_res.get("data", {}).get("createNote", {}).get("id")
            if note_id:
                await crm_post("/rest/noteTargets", {"noteId": note_id, "targetPersonId": contact_id})
        except Exception as e:
            logger.warning(f"Could not attach activation note in Twenty CRM: {e}")

    return {
        "ok": True,
        "tool": "enroll_buyer_post_close",
        "client_name": full_name,
        "email": email,
        "contact_id": contact_id,
        "close_date": close_date,
        "property_address": property_address,
        "is_new_construction": is_new_construction,
        "brevo_list_id": BREVO_POST_CLOSE_LIST_ID,
        "brevo_sync_status": brevo_sync.get("ok"),
        "mode": "brevo_automation",
        "message": f"Successfully enrolled {full_name} ({email}) into Brevo List #{BREVO_POST_CLOSE_LIST_ID} (hosted Brevo Automation) starting from {close_date}.",
    }


async def _direct_list_post_close_drips(args: Dict[str, Any]) -> Dict[str, Any]:
    drips = state_store.get_active_post_close_drips()
    today = datetime.utcnow().date()
    formatted_drips = []

    for d in drips:
        try:
            c_date = datetime.strptime(d["close_date"], "%Y-%m-%d").date()
            days_elapsed = (today - c_date).days
        except Exception:
            days_elapsed = 0

        sent_ids = set(d.get("sent_templates", []))
        
        next_t = None
        for item in BUYER_POST_CLOSE_SCHEDULE:
            if item.get("new_construction_only") and not d.get("is_new_construction"):
                continue
            if item["template_id"] not in sent_ids:
                next_t = f"Day {item['day']} - {item['name']}"
                break

        full_name = f"{d.get('first_name', '')} {d.get('last_name', '')}".strip() or "Valued Client"
        formatted_drips.append({
            "id": d["id"],
            "contact_id": d["contact_id"],
            "name": full_name,
            "email": d["email"],
            "property_address": d.get("property_address") or "N/A",
            "close_date": d["close_date"],
            "days_elapsed": days_elapsed,
            "is_new_construction": d["is_new_construction"],
            "sent_count": len(sent_ids),
            "sent_templates": list(sent_ids),
            "next_template": next_t or "All 12 templates delivered",
        })

    return {
        "ok": True,
        "tool": "list_post_close_drips",
        "total": len(formatted_drips),
        "drips": formatted_drips,
    }


async def _direct_process_post_close_drips(args: Dict[str, Any]) -> Dict[str, Any]:
    force_cid = args.get("force_contact_id")
    drips = state_store.get_active_post_close_drips()
    if force_cid:
        drips = [d for d in drips if d["contact_id"] == force_cid or d["email"].lower() == force_cid.lower()]

    today = datetime.utcnow().date()
    sent_count = 0
    delivery_logs = []

    for d in drips:
        try:
            c_date = datetime.strptime(d["close_date"], "%Y-%m-%d").date()
            days_elapsed = (today - c_date).days
        except Exception:
            continue

        sent_ids = set(d.get("sent_templates", []))
        full_name = f"{d.get('first_name', '')} {d.get('last_name', '')}".strip() or "Valued Client"
        first_name = d.get("first_name") or (full_name.split(" ")[0] if full_name else "there")

        for item in BUYER_POST_CLOSE_SCHEDULE:
            day = item["day"]
            tid = item["template_id"]
            if item.get("new_construction_only") and not d.get("is_new_construction"):
                continue

            if days_elapsed >= day and tid not in sent_ids:
                send_res = await _send_brevo_template(
                    email=d["email"],
                    name=full_name,
                    template_id=tid,
                    params={"FIRSTNAME": first_name},
                )
                if send_res.get("ok"):
                    sent_count += 1
                    state_store.record_post_close_drip_send(
                        drip_id=d["id"],
                        contact_id=d["contact_id"],
                        template_id=tid,
                        day_offset=day,
                        status="SENT",
                        details=f"MessageID: {send_res.get('message_id')}",
                    )
                    sent_ids.add(tid)
                    delivery_logs.append(f"Sent Template {tid} ({item['name']}) to {d['email']} (Day {days_elapsed} since close)")

                    if d.get("contact_id") and not "@" in d.get("contact_id"):
                        try:
                            note_body = (
                                f"📬 **Buyer Post-Close Drip Email Delivered**\n"
                                f"- **Template:** `{item['name']}` (Brevo ID: `{tid}`)\n"
                                f"- **Schedule:** Day {day} (Delivered on day {days_elapsed})\n"
                                f"- **Message ID:** `{send_res.get('message_id')}`\n"
                                f"- **Sent Via:** Brevo SMTP API (lokesh@lokeshchanana.com)"
                            )
                            n_res = await crm_post("/rest/notes", {"title": f"Post-Close Email Sent: {item['name']}", "body": note_body})
                            nid = n_res.get("data", {}).get("createNote", {}).get("id")
                            if nid:
                                await crm_post("/rest/noteTargets", {"noteId": nid, "targetPersonId": d["contact_id"]})
                        except Exception as e:
                            logger.warning(f"Could not log email send note in Twenty CRM: {e}")
                else:
                    delivery_logs.append(f"Failed Template {tid} to {d['email']}: {send_res.get('error')}")

    return {
        "ok": True,
        "tool": "process_post_close_drips",
        "total_checked": len(drips),
        "sent_count": sent_count,
        "logs": delivery_logs,
        "summary": f"Delivered {sent_count} post-close drip email(s) across {len(drips)} client(s)." if sent_count else "All client drip schedules are currently up to date.",
    }


async def _execute_mailman_inbox(args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Silas Drake connects to lokesh@lokeshchanana.com via direct IMAP,
    fetching unread emails for Marcus Vance to route.
    """
    limit = args.get("limit") or 5
    filter_kw = args.get("filter_keyword")
    target_account = "lokesh@lokeshchanana.com"

    # Try direct IMAP if App Password is set in environment
    imap_user = os.environ.get("MAIL_IMAP_USER", target_account)
    imap_pass = os.environ.get("MAIL_IMAP_PASSWORD", "")
    if imap_pass:
        try:
            import email
            import imaplib
            from email.header import decode_header
            from bs4 import BeautifulSoup
            from state_store import is_communication_processed, record_processed_communication

            mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
            mail.login(imap_user, imap_pass.replace(" ", ""))
            mail.select("INBOX")
            status, messages = mail.search(None, "UNSEEN")
            mail_ids = messages[0].split()
            emails = []
            for mid in mail_ids[-limit:]:
                # Use BODY.PEEK[] so Silas reads without unintentionally clearing unread status
                res, msg_data = mail.fetch(mid, "(BODY.PEEK[])")
                for response_part in msg_data:
                    if isinstance(response_part, tuple):
                        msg = email.message_from_bytes(response_part[1])
                        
                        # Headers
                        raw_sub = msg.get("Subject", "")
                        decoded_list = decode_header(raw_sub)
                        subject = ""
                        if decoded_list:
                            sub_bytes, enc = decoded_list[0]
                            subject = sub_bytes.decode(enc or "utf-8", errors="ignore") if isinstance(sub_bytes, bytes) else str(sub_bytes)
                        from_ = msg.get("From", "Unknown")
                        to_ = msg.get("To", "")
                        cc_ = msg.get("Cc", "")
                        date_ = msg.get("Date", "")
                        msg_id = msg.get("Message-ID", f"imap_{mid.decode()}")

                        # Body extraction (Plain text or HTML)
                        plain_text = ""
                        html_text = ""
                        if msg.is_multipart():
                            for part in msg.walk():
                                ctype = part.get_content_type()
                                if ctype == "text/plain" and not plain_text:
                                    pl = part.get_payload(decode=True)
                                    if pl:
                                        plain_text = pl.decode(errors="ignore")[:3000]
                                elif ctype == "text/html" and not html_text:
                                    pl = part.get_payload(decode=True)
                                    if pl:
                                        try:
                                            soup = BeautifulSoup(pl.decode(errors="ignore"), "html.parser")
                                            html_text = soup.get_text(separator=" ", strip=True)[:3000]
                                        except Exception:
                                            html_text = pl.decode(errors="ignore")[:3000]
                        else:
                            pl = msg.get_payload(decode=True)
                            if pl:
                                raw_p = pl.decode(errors="ignore")[:3000]
                                if "<html" in raw_p.lower():
                                    try:
                                        soup = BeautifulSoup(raw_p, "html.parser")
                                        html_text = soup.get_text(separator=" ", strip=True)
                                    except Exception:
                                        html_text = raw_p
                                else:
                                    plain_text = raw_p

                        body = plain_text or html_text or ""
                        clean_body = re.sub(r"\s+", " ", body).strip()
                        is_already_processed = is_communication_processed(msg_id)

                        emails.append(
                            {
                                "id": mid.decode(),
                                "message_id": msg_id,
                                "sender": from_,
                                "to": to_,
                                "cc": cc_,
                                "subject": subject,
                                "date": date_,
                                "snippet": clean_body[:500],
                                "full_text": clean_body,
                                "is_processed": is_already_processed,
                            }
                        )
            mail.close()
            mail.logout()
            return {
                "ok": True,
                "tool": "mailman_read_inbox",
                "account": target_account,
                "status": "LIVE_FETCH",
                "source": "direct_imap",
                "emails": emails,
                "total_unread": len(mail_ids),
            }
        except Exception as imap_err:
            logger.warning(f"Direct IMAP fetch error for {target_account}: {imap_err}")

    # 3. Ready in office, awaiting credential linkage
    return {
        "ok": True,
        "tool": "mailman_read_inbox",
        "account": target_account,
        "status": "AWAITING_WORKSPACE_CREDENTIAL",
        "message": f"Silas Drake (Mailman) is active and in office, but waiting for Google Workspace credentials to connect to {target_account}.",
        "emails": [],
    }


# =============================================================================
# Tool Execution Dispatcher
# =============================================================================

async def execute_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Executes a typed tool call directly against Casa-poki services.
    """
    start_ts = time.time()

    if name == "store_memory":
        agent_id = args.get("agent_id") or "system"
        content = args.get("content") or ""
        cat = args.get("category") or "domain_knowledge"
        res = vector_memory.store_memory(agent_id=agent_id, content=content, category=cat)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "query_memory":
        q = args.get("query") or ""
        agent_id = args.get("agent_id")
        cat = args.get("category")
        top_k = args.get("top_k") or 3
        matches = vector_memory.query_memories(query=q, agent_id=agent_id, category=cat, top_k=top_k)
        return {
            "ok": True,
            "tool": name,
            "query": q,
            "matches": matches,
            "total_matches": len(matches),
            "duration_ms": int((time.time() - start_ts) * 1000),
        }

    # Bigcapital Financial Handlers
    if name == "finance_record_bill":
        res = await bigcapital_client.create_bill(
            vendor_name=args.get("vendor_name", ""),
            amount=args.get("amount", 0.0),
            due_date=args.get("due_date"),
            bill_date=args.get("bill_date"),
            category=args.get("category"),
            reference_no=args.get("reference_no"),
            note=args.get("note"),
            auto_pay=bool(args.get("auto_pay", False)),
        )
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_record_payment":
        res = await bigcapital_client.record_bill_payment(
            bill_id=args.get("bill_id"),
            amount=args.get("amount"),
            payment_date=args.get("payment_date"),
            statement=args.get("statement"),
        )
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_list_bills":
        res = await bigcapital_client.list_bills(
            status=args.get("status"),
            limit=args.get("limit", 20),
        )
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_dashboard":
        res = await bigcapital_client.get_financial_dashboard()
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_import_historical_bills":
        bills_data = args.get("bills", [])
        res = await bigcapital_client.import_historical_bills(bills_data)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_update_bill":
        res = await bigcapital_client.update_bill(**args)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_manage_vendors":
        res = await bigcapital_client.manage_vendors(**args)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_manage_bill_payments":
        res = await bigcapital_client.manage_bill_payments(**args)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_entity_operation":
        res = await bigcapital_client.entity_operation(**args)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_scan_drive_bills":
        from gdrive_bills_watcher import scan_and_ingest_drive_bills

        folder_id = args.get("folder_id")
        force_reprocess = args.get("force_reprocess", False)
        kwargs = {"force_reprocess": force_reprocess}
        if folder_id:
            kwargs["folder_id"] = folder_id
        res = await scan_and_ingest_drive_bills(**kwargs)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_scan_email_bills":
        from email_bills_watcher import scan_and_ingest_email_bills

        limit = args.get("limit", 50)
        force_reprocess = args.get("force_reprocess", False)
        res = await scan_and_ingest_email_bills(limit=limit, force_reprocess=force_reprocess)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "finance_tax_audit":
        from tax_auditor import run_independent_tax_audit

        auto_fix = bool(args.get("auto_fix_settlements", True))
        auto_rem = bool(args.get("auto_remove_duplicates", True))
        res = await run_independent_tax_audit(
            auto_fix_settlements=auto_fix,
            auto_remove_duplicates=auto_rem,
        )
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    # Home Assistant Guardian (Hannah Reed) Handlers
    if name == "ha_health_check":
        from ha_guardian import check_ha_health

        persist_log = args.get("persist_log", True)
        res = await check_ha_health(persist_log=persist_log)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "ha_fix_issues":
        from ha_guardian import heal_ha_issues

        allow_restart = bool(args.get("allow_restart", False))
        target_entities = args.get("target_entities")
        res = await heal_ha_issues(allow_restart=allow_restart, target_entities=target_entities)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    if name == "ha_call_service":
        from ha_guardian import ha_client

        domain = args.get("domain", "homeassistant")
        service = args.get("service", "check_config")
        service_data = args.get("service_data") or {}
        res = await ha_client.call_service(domain=domain, service=service, service_data=service_data)
        res["domain"] = domain
        res["service"] = service
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    # Mailman Inbox Handler
    if name == "mailman_read_inbox":
        res = await _execute_mailman_inbox(args)
        res["duration_ms"] = int((time.time() - start_ts) * 1000)
        return res

    # Direct Twenty CRM Handlers
    try:
        if name == "search_contacts":
            res = await _direct_search_contacts(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "create_contact":
            res = await _direct_create_contact(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "update_contact":
            res = await _direct_update_contact(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "delete_contact":
            res = await _direct_delete_contact(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "manage_notes":
            res = await _direct_manage_notes(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "manage_tasks":
            res = await _direct_manage_tasks(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "manage_action_tasks":
            from task_hub import auto_resolve_task, create_or_update_task, sync_with_google_tasks
            from state_store import list_action_tasks
            act = args.get("action", "list")
            if act == "create":
                issue_key = args.get("issue_key") or f"agent:{int(time.time())}"
                res = await create_or_update_task(
                    issue_key=issue_key,
                    title=args.get("title") or "Agent Needs Input",
                    description=args.get("description") or "",
                    priority=args.get("priority") or "high",
                    category=args.get("category") or "agent_blocker",
                    source="orchestrator",
                    agent_name="Agent Hub",
                    status=args.get("status") or "needs_input",
                )
            elif act == "resolve":
                res = await auto_resolve_task(
                    args.get("issue_key") or "",
                    resolution_note=args.get("resolution_note") or "Resolved by agent.",
                )
            elif act == "sync":
                res = await sync_with_google_tasks()
            else:
                res = {"ok": True, "tasks": list_action_tasks(status="active", limit=50)}
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "manage_opportunities":
            res = await _direct_manage_opportunities(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "crm_entity_operation":
            res = await _direct_crm_entity_operation(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "enroll_buyer_post_close":
            res = await _direct_enroll_buyer_post_close(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "list_post_close_drips":
            res = await _direct_list_post_close_drips(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "process_post_close_drips":
            res = await _direct_process_post_close_drips(args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name.startswith("social_"):
            res = await execute_social_tool(name, args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name.startswith("seo_"):
            res = await execute_seo_tool(name, args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name.startswith("workspace_"):
            res = await execute_workspace_tool(name, args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name.startswith("rezen_"):
            res = await execute_rezen_tool(name, args)
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            res["raw_payload_sent"] = args
            return res

        elif name == "web_search":
            from web_research import web_search as _web_search
            res = await _web_search(args.get("query", ""), max_results=int(args.get("max_results") or 5))
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "deep_search":
            from web_research import deep_search as _deep_search
            res = await _deep_search(args.get("question", ""), depth=int(args.get("depth") or 2))
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "fetch_webpage":
            from web_research import fetch_webpage as _fetch_webpage
            res = await _fetch_webpage(args.get("url", ""), max_chars=int(args.get("max_chars") or 8000))
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "inspect_artifact":
            from context_manager import inspect_artifact_data
            res = inspect_artifact_data(
                artifact_id=args.get("artifact_id", ""),
                query=args.get("query"),
                offset=int(args.get("offset") or 0),
                limit=int(args.get("limit") or 25),
            )
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "infra_list_containers":
            from infra_tools import list_docker_containers
            res = list_docker_containers()
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "infra_check_monitors":
            from infra_tools import check_uptime_kuma
            res = check_uptime_kuma()
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "infra_container_logs":
            from infra_tools import get_container_logs
            logs = get_container_logs(args.get("container_name", ""), tail=int(args.get("tail") or 40))
            return {"ok": True, "container_name": args.get("container_name"), "logs": logs, "duration_ms": int((time.time() - start_ts) * 1000)}

        elif name == "infra_restart_container":
            from infra_tools import restart_container
            res = restart_container(args.get("container_name", ""))
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "run_quorum":
            from quorum import run_quorum
            res = await run_quorum(
                decision=args.get("decision", ""),
                options=args.get("options") or [],
                context_data=args.get("context_data", ""),
                initiated_by=args.get("initiated_by", "manager"),
            )
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "discover_web_ideas":
            from discovery_tools import discover_web_ideas
            res = await discover_web_ideas(
                query=args.get("query", ""),
                category=args.get("category", "all"),
                max_results=int(args.get("max_results") or 8),
            )
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "inspect_website_visuals":
            from discovery_tools import inspect_website_visuals
            res = await inspect_website_visuals(
                url=args.get("url", ""),
                focus=args.get("focus", "design elements, interactive features, conversion UX, and visual hierarchy"),
            )
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "inspect_reel_visuals":
            from discovery_tools import inspect_reel_visuals
            res = await inspect_reel_visuals(
                url=args.get("url", ""),
                local_media_path=args.get("local_media_path", ""),
            )
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

        elif name == "submit_discovery_for_quorum":
            from discovery_tools import submit_discovery_for_quorum
            res = await submit_discovery_for_quorum(
                title=args.get("title", ""),
                target_team=args.get("target_team", "both"),
                category=args.get("category", "website_feature"),
                proposal=args.get("proposal", ""),
                source_url=args.get("source_url", ""),
                visual_summary=args.get("visual_summary", ""),
                visual_artifact_path=args.get("visual_artifact_path", ""),
            )
            res["duration_ms"] = int((time.time() - start_ts) * 1000)
            return res

    except Exception as direct_err:
        logger.warning(f"Direct Twenty CRM call failed for '{name}': {direct_err}")
        return {
            "ok": False,
            "tool": name,
            "error": f"Direct Twenty CRM call failed: {direct_err}",
            "duration_ms": int((time.time() - start_ts) * 1000),
        }

    return {"ok": False, "tool": name, "error": f"Unsupported tool: {name}"}


def format_tool_result(tool_name: str, result: Dict[str, Any], args: Dict[str, Any]) -> str:
    """
    Formats the tool output into clean, structured Markdown for the user.
    """
    if not result.get("ok", True) and "error" in result:
        return f"⚠️ **Operation Error (`{tool_name}`):** {result.get('error')}"

    if tool_name == "search_contacts":
        contacts = result.get("contacts") or []
        filters = (result.get("raw_payload_sent") or {}).get("filters") or {}

        # Apply deterministic filters if present
        if filters:
            if "can_email" in filters:
                expected_bool = filters["can_email"]
                contacts = [
                    c for c in contacts
                    if (str(c.get("can_email")).lower() == "true") == expected_bool
                ]
            if filters.get("phone_blank"):
                contacts = [
                    c for c in contacts
                    if not c.get("phone") or str(c.get("phone")).strip() in ("", "N/A", "None")
                ]
            if filters.get("email_present"):
                contacts = [
                    c for c in contacts
                    if c.get("email") and str(c.get("email")).strip() not in ("", "N/A", "None")
                ]

        total = result.get("total_found", len(contacts))
        is_count = args.get("count_mode") or (result.get("raw_payload_sent") or {}).get("count_mode")

        filter_parts = []
        if args.get("can_email") is not None or filters.get("can_email") is not None:
            filter_parts.append(f"can_email={args.get('can_email') if args.get('can_email') is not None else filters.get('can_email')}")
        if args.get("phone_blank") or filters.get("phone_blank"):
            filter_parts.append("phone=blank")
        if args.get("email_present") or filters.get("email_present"):
            filter_parts.append("email=present")
        filter_str = f" [Filters: {', '.join(filter_parts)}]" if filter_parts else ""

        if total == 0:
            count_line = "### CRM Contact Count: **0 matching contacts found**\n" if is_count else ""
            return f"{count_line}### CRM Contact Search\nNo matching contacts found in Twenty CRM{filter_str}."

        req_limit = args.get("limit") or (result.get("raw_payload_sent") or {}).get("limit")
        if is_count:
            title = f"### CRM Contact Count: **{total} matching contacts found**{filter_str}"
        elif req_limit and len(contacts) < total:
            title = f"### CRM Contacts (Showing {len(contacts)} of {total} verified records{filter_str})"
        else:
            title = f"### CRM Contacts (`{total}` verified records{filter_str})"

        lines = [f"{title}\n"]
        for c in contacts[:50]:
            lines.append(
                f"- **{c.get('name')}** (ID: `{c.get('id')}`)\n"
                f"  - Phone: `{c.get('phone') or 'N/A'}` | Email: `{c.get('email') or 'N/A'}`\n"
                f"  - Role: `{c.get('role') or 'Customer'}` | Can Email: `{c.get('can_email')}` | Market: `{c.get('market') or 'N/A'}`"
            )
        if total > len(contacts) and not req_limit and total > 50:
            lines.append(f"\n*...and {total - len(contacts)} more records.*")
        return "\n".join(lines)

    if tool_name == "create_contact":
        return (
            f"### Contact Created in Twenty CRM (Direct REST)\n"
            f"- **Name:** **{result.get('name') or args.get('name')}**\n"
            f"- **ID:** `{result.get('id')}`\n"
            f"- **Status:** {result.get('message', 'Created successfully')}"
        )

    if tool_name == "update_contact":
        contact_name = result.get("name") or args.get("name") or args.get("new_name") or args.get("target_name")
        contact_id = result.get("updated_id") or args.get("contact_id")
        fields_updated = result.get("fields_updated") or []
        updated_values = result.get("updated_values") or {}

        detail_lines = []
        for k, v in updated_values.items():
            if isinstance(v, dict):
                v_str = ", ".join(f"{sub_k}: {sub_v}" for sub_k, sub_v in v.items() if sub_v)
            else:
                v_str = str(v)
            detail_lines.append(f"  - **{k}:** `{v_str}`")

        details_block = ("\n" + "\n".join(detail_lines)) if detail_lines else ""
        fields_line = f"- **Updated Fields:** `{', '.join(fields_updated)}`{details_block}\n" if fields_updated else ""
        name_line = f"- **Contact:** **{contact_name}** (ID: `{contact_id}`)\n" if contact_name else f"- **Contact ID:** `{contact_id}`\n"
        return (
            f"### Contact Updated in Twenty CRM (Direct REST)\n"
            f"{name_line}"
            f"{fields_line}"
            f"- **Status:** {result.get('message', 'Updated successfully')}"
        )

    if tool_name == "crm_entity_operation":
        action = (result.get("action") or args.get("action") or "operation").upper()
        entity = result.get("entity") or args.get("entity") or "record"
        res_id = result.get("id") or args.get("id") or ""
        id_str = f" (ID: `{res_id}`)" if res_id else ""
        updated_fields = result.get("updated_fields") or []
        fields_line = f"- **Fields Affected:** `{', '.join(updated_fields)}`\n" if updated_fields else ""
        return (
            f"### Twenty CRM Operation: {action} `{entity}`{id_str}\n"
            f"{fields_line}"
            f"- **Status:** {result.get('message', 'Operation completed successfully.')}"
        )

    if tool_name == "delete_contact":
        return (
            f"### Contact Deleted from Twenty CRM (Direct REST)\n"
            f"- **Deleted ID:** `{result.get('deleted_id') or args.get('contact_id')}`\n"
            f"- **Status:** {result.get('message', 'Deleted successfully')}"
        )

    if tool_name == "manage_notes":
        notes = result.get("notes") or []
        if args.get("action") == "create" or "message" in result:
            return f"### CRM Note Added (Direct REST)\n- **Status:** {result.get('message', 'Note saved successfully')}"
        if not notes:
            return "### Twenty CRM Notes\nNo client notes found."
        lines = [f"### Twenty CRM Notes (`{len(notes)}` total)\n"]
        for n in notes[:10]:
            lines.append(f"- **{n.get('title')}** (`{n.get('id')}`) — Added: `{str(n.get('created_at'))[:10]}`")
        return "\n".join(lines)

    if tool_name == "manage_tasks":
        tasks = result.get("tasks") or []
        if not tasks:
            return "### Twenty CRM Tasks\nNo tasks found."
        lines = [f"### Twenty CRM Tasks (`{len(tasks)}` total)\n"]
        for t in tasks[:15]:
            lines.append(f"- **{t.get('title')}** — Status: **{t.get('status')}**")
        return "\n".join(lines)

    if tool_name == "manage_opportunities":
        opps = result.get("opportunities") or []
        if not opps:
            return "### Twenty CRM Opportunities\nNo active deals found."
        lines = [f"### Twenty CRM Opportunities (`{len(opps)}` total)\n"]
        for o in opps[:15]:
            lines.append(f"- **{o.get('name')}** — Stage: **{o.get('stage') or 'N/A'}**")
        return "\n".join(lines)

    if tool_name == "store_memory":
        return (
            f"### Vector Memory Saved\n"
            f"- **Memory ID:** `{result.get('memory_id')}`\n"
            f"- **Category:** `{result.get('category')}`\n"
            f"- **Content:** {result.get('content')}\n"
            f"- Vectorized with 384-dimensional embeddings in `agent_memory.db`."
        )

    if tool_name == "query_memory":
        matches = result.get("matches") or []
        if not matches:
            return f"### Vector Memory Search (`{result.get('query')}`)\nNo semantically similar memories found."
        lines = [f"### Vector Memory Recall (`{len(matches)}` matching entries for '{result.get('query')}')\n"]
        for m in matches:
            lines.append(
                f"- **[{m.get('agent_id').upper()} • {m.get('category')}]** (Similarity: {int(m.get('similarity', 0)*100)}%)\n"
                f"  {m.get('content')}"
            )
        return "\n".join(lines)

    if tool_name == "delegate_to_agent":
        return (
            f"### Task Delegated\n"
            f"- **Target Specialist:** `{args.get('target_agent')}`\n"
            f"- **Task:** {args.get('task_description')}\n"
            f"- **Result:** {result.get('response', 'Completed delegation')}"
        )

    if tool_name == "finance_record_bill":
        return (
            f"### 🧾 Bill Recorded in Bigcapital\n"
            f"- **Bill ID:** `#{result.get('bill_id')}`\n"
            f"- **Vendor:** **{result.get('vendor_name')}**\n"
            f"- **Amount:** **${result.get('amount', 0):,.2f} USD**\n"
            f"- **Bill Date:** `{result.get('bill_date')}` | **Due Date:** `{result.get('due_date')}`\n"
            f"- **Status:** `{result.get('status')}`\n"
            f"- **Portal:** [View in Bigcapital](https://finance.lokeshchanana.com)\n\n"
            f"{result.get('message', '')}"
        )

    if tool_name == "finance_record_payment":
        return (
            f"### 💳 Bill Payment Settled\n"
            f"- **Bill ID:** `#{result.get('bill_id')}`\n"
            f"- **Payment Amount:** **${result.get('amount', 0):,.2f} USD**\n"
            f"- **Payment ID:** `#{result.get('payment_id')}`\n"
            f"- **Portal:** [View in Bigcapital](https://finance.lokeshchanana.com)\n\n"
            f"{result.get('message', '')}"
        )

    if tool_name == "finance_list_bills":
        bills = result.get("bills", [])
        if not bills:
            return "### 🧾 Bigcapital Bills\nNo bills found matching query."
        lines = [f"### 🧾 Bigcapital Bills (`{len(bills)}` listed)\n"]
        lines.append("| ID | Vendor | Amount | Due Amount | Due Date | Status |")
        lines.append("|---|---|---|---|---|---|")
        for b in bills:
            v_name = b.get("vendor_name") or (b.get("vendor") or {}).get("display_name") or "Vendor"
            amt = float(b.get("amount") or b.get("total") or b.get("due_amount") or 0)
            due_amt = float(b.get("due_amount", 0) or 0)
            lines.append(
                f"| `#{b.get('id')}` | **{v_name}** | ${amt:,.2f} | "
                f"${due_amt:,.2f} | `{b.get('due_date')}` | `{b.get('status') or ('PAID' if due_amt == 0 else ('OVERDUE' if b.get('is_overdue') else 'OPEN'))}` |"
            )
        lines.append(f"\n[Open Bigcapital Portal](https://finance.lokeshchanana.com)")
        return "\n".join(lines)

    if tool_name == "finance_dashboard":
        return (
            f"### 📊 Financial Controller Dashboard\n"
            f"- **Portal:** [https://finance.lokeshchanana.com](https://finance.lokeshchanana.com)\n"
            f"- **Total Accounts Payable:** **${result.get('total_payable_usd', 0):,.2f} USD**\n"
            f"- **Open / Unpaid Bills:** `{result.get('total_open_bills', 0)}`\n"
            f"- **Urgent / Past Due:** `{result.get('urgent_due_bills', 0)}`\n"
            f"- **Settled Bills:** `{result.get('total_paid_bills', 0)}`\n"
        )

    if tool_name == "finance_import_historical_bills":
        return (
            f"### 📦 Historical Bills Ingestion Completed\n"
            f"- **Total Submitted:** `{result.get('total_submitted', 0)}`\n"
            f"- **Successfully Imported:** `{result.get('imported', 0)}`\n"
            f"- **Failed:** `{result.get('failed', 0)}`\n"
            f"- **Portal:** [View in Bigcapital](https://finance.lokeshchanana.com)"
        )

    if tool_name == "finance_update_bill":
        return (
            f"### 🧾 Bill Updated in Bigcapital\n"
            f"- **Bill ID:** `#{result.get('bill_id')}`\n"
            f"- **Amount:** **${result.get('amount', 0):,.2f} USD**\n"
            f"- **Due Date:** `{result.get('due_date')}` | **Bill Date:** `{result.get('bill_date')}`\n"
            f"- **Status:** `{result.get('status')}`\n"
            f"- **Note:** {result.get('note') or 'N/A'}\n"
            f"- **Portal:** [View in Bigcapital](https://finance.lokeshchanana.com)\n\n"
            f"{result.get('message', '')}"
        )

    if tool_name == "finance_manage_vendors":
        act = (result.get("action") or args.get("action") or "list").lower()
        if act == "list":
            vendors = result.get("vendors", [])
            if not vendors:
                return "### 🏢 Bigcapital Vendors\nNo vendors found matching query."
            lines = [f"### 🏢 Bigcapital Vendors (`{len(vendors)}` listed)\n"]
            lines.append("| ID | Name / Company | Email | Phone | Status |")
            lines.append("|---|---|---|---|---|")
            for v in vendors:
                name = v.get("display_name") or v.get("company_name") or "Vendor"
                lines.append(f"| `#{v.get('id')}` | **{name}** | `{v.get('email') or 'N/A'}` | `{v.get('work_phone') or 'N/A'}` | `{'Active' if v.get('active', True) else 'Inactive'}` |")
            lines.append(f"\n[Open Bigcapital Portal](https://finance.lokeshchanana.com)")
            return "\n".join(lines)
        return (
            f"### 🏢 Bigcapital Vendor Action: {act.upper()}\n"
            f"- **Vendor ID:** `#{result.get('vendor_id') or args.get('vendor_id') or 'N/A'}`\n"
            f"- **Vendor:** **{result.get('name') or args.get('name') or 'N/A'}**\n"
            f"- **Status:** {result.get('message', 'Operation successful')}\n"
            f"- **Portal:** [View in Bigcapital](https://finance.lokeshchanana.com)"
        )

    if tool_name == "finance_manage_bill_payments":
        act = (result.get("action") or args.get("action") or "list").lower()
        if act == "list":
            payments = result.get("payments", [])
            if not payments:
                return "### 💳 Bigcapital Bill Payments\nNo payments found."
            lines = [f"### 💳 Bigcapital Bill Payments (`{len(payments)}` listed)\n"]
            lines.append("| ID | Payment Number | Amount | Date | Reference |")
            lines.append("|---|---|---|---|---|")
            for p in payments:
                lines.append(f"| `#{p.get('id')}` | `{p.get('payment_number')}` | ${float(p.get('amount', 0)):,.2f} | `{p.get('payment_date')}` | `{p.get('reference_no') or 'N/A'}` |")
            lines.append(f"\n[Open Bigcapital Portal](https://finance.lokeshchanana.com)")
            return "\n".join(lines)
        return (
            f"### 💳 Bigcapital Payment Action: {act.upper()}\n"
            f"- **Payment ID:** `#{result.get('payment_id') or args.get('payment_id')}`\n"
            f"- **Status:** {result.get('message', 'Operation successful')}\n"
            f"- **Portal:** [View in Bigcapital](https://finance.lokeshchanana.com)"
        )

    if tool_name == "finance_entity_operation":
        action = (result.get("action") or args.get("action") or "operation").upper()
        entity = result.get("entity") or args.get("entity") or "record"
        res_id = result.get("id") or args.get("id") or ""
        id_str = f" (ID: `#{res_id}`)" if res_id else ""
        return (
            f"### 💼 Bigcapital Dynamic Operation: {action} `{entity}`{id_str}\n"
            f"- **Status:** {result.get('message', 'Operation completed successfully.')}\n"
            f"- **Portal:** [https://finance.lokeshchanana.com](https://finance.lokeshchanana.com)"
        )

    if tool_name == "finance_scan_drive_bills":
        scanned = result.get("scanned_count", 0)
        new_cnt = result.get("newly_ingested_count", 0)
        already_cnt = result.get("already_processed_count", 0)
        err_cnt = result.get("error_count", 0)
        folder = result.get("folder_id", "")
        lines = [
            f"### 📂 Google Drive Bills Scanner — Fiona Banks",
            f"- **Folder Scanned:** `{folder}`",
            f"- **Total Files Found:** {scanned}",
            f"- **Newly Ingested Bills:** {new_cnt}",
            f"- **Already Processed (Deduplicated):** {already_cnt}",
        ]
        if err_cnt > 0:
            lines.append(f"- **Errors/Flagged:** {err_cnt}")
        new_bills = result.get("new_bills", [])
        if new_bills:
            lines.append("\n**Newly Ingested & Auto-Settled Bills into Bigcapital:**")
            for b in new_bills:
                lines.append(
                    f"- **{b.get('vendor')}**: ${b.get('amount', 0.0):,.2f} "
                    f"(Subtotal: ${b.get('subtotal', 0.0):,.2f} + Tax: ${b.get('tax', 0.0):,.2f}, "
                    f"Date: `{b.get('bill_date')}`, Ref: `{b.get('reference_no')}`, Proof: `{b.get('proof_path')}`)"
                )
        if already_cnt > 0 and not new_bills:
            lines.append("\n*All scanned receipts in this folder have already been recorded into Bigcapital.*")
        lines.append(f"- **Accounting Portal:** [https://finance.lokeshchanana.com](https://finance.lokeshchanana.com)")
        return "\n".join(lines)

    if tool_name == "finance_scan_email_bills":
        scanned = result.get("scanned_count", 0)
        new_cnt = result.get("newly_ingested_count", 0)
        already_cnt = result.get("already_processed_count", 0)
        skipped_tx = result.get("skipped_transactions_count", 0)
        err_cnt = result.get("error_count", 0)
        account = result.get("account", "lokesh@lokeshchanana.com")
        lines = [
            f"### 📬 Email Bills Scanner — Fiona Banks & Victor Sterling (Independent Tax Auditor)",
            f"- **Mailbox Scanned:** `{account}`",
            f"- **Candidate Emails Evaluated:** {scanned}",
            f"- **Newly Ingested Operating Bills:** {new_cnt}",
            f"- **Already Processed (Deduplicated):** {already_cnt}",
            f"- **Transaction Documents Filtered (Excluded):** {skipped_tx}",
        ]
        if err_cnt > 0:
            lines.append(f"- **Errors/Flagged:** {err_cnt}")
        new_bills = result.get("new_bills", [])
        if new_bills:
            lines.append("\n**Newly Ingested Operating Bills into Bigcapital:**")
            for b in new_bills:
                lines.append(
                    f"- **{b.get('vendor')}**: ${b.get('amount', 0.0):,.2f} "
                    f"(Date: `{b.get('bill_date')}`, Ref: `{b.get('reference_no')}`, "
                    f"Settlement: `{b.get('payment_status')}`, Audit: `{b.get('audit_status')}`)"
                )
        netted = result.get("netted_returns", [])
        if netted:
            lines.append("\n**🔄 Returns & Refunds Reconciled (Net $0.00 Tax Impact):**")
            for r in netted:
                lines.append(
                    f"- **{r.get('vendor')}** (`{r.get('reference_no')}`): Refund `-${abs(r.get('refund_amount', 0)):,.2f}` "
                    f"on `{r.get('return_date')}` netted against original order `{r.get('original_reference_no')}` (`{r.get('action')}`)"
                )
        flagged = result.get("flagged_missing_proof", [])
        if flagged:
            lines.append("\n**🚩 Action Required — Expenses Flagged by Victor Sterling (Missing Proof):**")
            for f in flagged:
                amt_str = f"${float(f.get('amount') or 0):,.2f}" if f.get("amount") else "Amount Missing"
                lines.append(
                    f"- **{f.get('vendor')}** (`{f.get('reference_no')}`, Date: `{f.get('bill_date')}`, {amt_str}) — "
                    f"**`{f.get('audit_status')}`**: {f.get('missing_reason')}"
                )
        v_audit = result.get("victor_sterling_audit") or {}
        if v_audit:
            lines.append(
                f"\n**⚖️ Victor Sterling CPA Audit Verdict:** `{v_audit.get('audit_status')}` "
                f"(Verified Proofs: `{v_audit.get('verified_proof_count', 0)}`, "
                f"Flagged: `{v_audit.get('flagged_missing_proof_count', 0)}`, "
                f"Duplicate Groups: `{v_audit.get('duplicate_groups_found', 0)}`)"
            )
        if already_cnt > 0 and not new_bills:
            lines.append("\n*All scanned operating bills in this mailbox have already been recorded into Bigcapital.*")
        lines.append(f"- **Proof Archive (Google Drive):** [https://drive.google.com/drive/folders/1x3OD-FQAHWMyQnXEGal6WLj8-cHKFtYo](https://drive.google.com/drive/folders/1x3OD-FQAHWMyQnXEGal6WLj8-cHKFtYo)")
        lines.append(f"- **Accounting Portal:** [https://finance.lokeshchanana.com](https://finance.lokeshchanana.com)")
        return "\n".join(lines)

    if tool_name == "finance_tax_audit":
        status = result.get("audit_status", "PASS")
        icon = "🟢" if status == "PASS" else ("🟡" if status == "PASS_WITH_WARNINGS" else "🔴")
        lines = [
            f"### ⚖️ Independent CPA & IRS Tax Audit — Victor Sterling ({icon} `{status}`)",
            f"- **Active Bigcapital Bills Audited:** `{result.get('active_bigcapital_bills_count', 0)}`",
            f"- **Verified Deductions:** `{result.get('verified_count', 0)}` bills (**${float(result.get('total_verified_deductions', 0)):,.2f} USD**)",
            f"- **Flagged Missing Proof Items:** `{result.get('flagged_count', 0)}` (**${float(result.get('total_flagged_amount', 0)):,.2f} USD**)",
            f"- **Returns / Refunds Netted ($0.00 Net):** `{result.get('refunded_net_zero_count', 0)}`",
            f"- **Local ZFS Proof Vault:** `{result.get('local_tax_vault', '/tank/bigcapital/tax_vault')}`",
            f"- **Google Drive Proof Archive:** [{result.get('gdrive_archive_folder')}]({result.get('gdrive_archive_folder')})",
        ]
        rems = result.get("remediations_executed") or []
        if rems:
            lines.append("\n#### 🛠️ Auto-Remediations Executed")
            for rm in rems:
                lines.append(f"- {rm}")
        netted = result.get("refunded_items") or []
        if netted:
            lines.append("\n#### 🔄 Reconciled Returns & Refunds (`REFUNDED_NET_ZERO`)")
            for n in netted:
                lines.append(
                    f"- **{n.get('vendor_name')}** (`{n.get('reference_no')}`, Date: `{n.get('bill_date')}`): "
                    f"${float(n.get('total_amount', 0)):,.2f} — {n.get('audit_notes')}"
                )
        flagged = result.get("flagged_items") or []
        if flagged:
            lines.append("\n#### 🚩 Action Required — Missing Tax Substantiation (Please Provide to Clear Flag)")
            lines.append("| Date | Vendor | Reference | Amount | Status | What Is Needed |")
            lines.append("|---|---|---|---|---|---|")
            for f in flagged:
                amt = float(f.get("total_amount", 0) or 0)
                amt_str = f"${amt:,.2f}" if amt > 0 else "TBD (Clipped)"
                lines.append(
                    f"| `{f.get('bill_date')}` | **{f.get('vendor_name')}** | `{f.get('reference_no')}` | "
                    f"**{amt_str}** | `{f.get('proof_status')}` | {f.get('audit_notes')} |"
                )
        lines.append(f"\n[Open Bigcapital Accounting Portal](https://finance.lokeshchanana.com)")
        return "\n".join(lines)

    if tool_name == "ha_health_check":
        status = result.get("status", "UNKNOWN")
        icon = "🟢" if status == "HEALTHY" else ("🟡" if status == "DEGRADED" else "🔴")
        lines = [
            f"### 🏠 Home Assistant Health Audit — Hannah Reed ({icon} {status})",
            f"- **Instance:** `{result.get('ha_url', 'http://192.168.1.251:8123')}` ([https://ha.lokeshchanana.com](https://ha.lokeshchanana.com))",
            f"- **HA Version & State:** `{result.get('ha_version', 'unknown')}` (`{result.get('core_state', 'unknown')}`)",
            f"- **Config Valid:** `{result.get('config_valid')}`",
            f"- **Total Entities:** {result.get('total_entities', 0)} | **Critical Unavailable:** {result.get('critical_unavailable_count', 0)} | **Broken Automations:** {len(result.get('broken_automations', []))}",
        ]
        issues = result.get("issues", [])
        if issues:
            lines.append("\n**Detected Issues:**")
            for iss in issues[:10]:
                lines.append(f"- **[{iss.get('severity', 'info').upper()}]** {iss.get('message')}")
        else:
            lines.append("\n*All Home Assistant core services, automations, and critical entities are healthy.*")
        return "\n".join(lines)

    if tool_name == "ha_fix_issues":
        pre = result.get("pre_status", "UNKNOWN")
        post = result.get("post_status", "UNKNOWN")
        actions = result.get("actions_taken", [])
        lines = [
            f"### 🛠️ Home Assistant Auto-Remediation — Hannah Reed",
            f"- **Pre-Fix Status:** `{pre}` → **Post-Fix Status:** `{post}`",
            f"- **Actions Executed:** {len(actions)}",
        ]
        if actions:
            for act in actions:
                ok_str = "PASS" if act.get("ok") else "FAILED"
                lines.append(f"- `{act.get('action')}` ({ok_str})")
        else:
            lines.append("- *No remediation actions were needed; Home Assistant is operating normally.*")
        lines.append(f"- **Dashboard:** [https://ha.lokeshchanana.com](https://ha.lokeshchanana.com)")
        return "\n".join(lines)

    if tool_name == "ha_call_service":
        dom = result.get("domain", args.get("domain", ""))
        svc = result.get("service", args.get("service", ""))
        ok_str = "SUCCESS" if result.get("ok") else f"FAILED: {result.get('error')}"
        return (
            f"### 🏠 Home Assistant Service Call — Hannah Reed\n"
            f"- **Service:** `{dom}.{svc}`\n"
            f"- **Result:** {ok_str}"
        )

    if tool_name == "mailman_read_inbox":
        account = result.get("account", "lokesh@lokeshchanana.com")
        status = result.get("status")
        if status == "AWAITING_WORKSPACE_CREDENTIAL":
            return (
                f"### 📬 Silas Drake (Mail Courier & Dispatcher)\n"
                f"- **Mailbox Monitored:** `{account}`\n"
                f"- **Status:** In office and active, awaiting Google Workspace credential link.\n"
                f"- **Action:** Once Google Workspace credentials (IMAP App Password or OAuth) are linked, Silas Drake will fetch incoming emails and bring them directly to Marcus Vance for routing."
            )
        emails = result.get("emails") or []
        if not emails:
            return f"### 📬 Silas Drake (Mail Courier)\nChecked `{account}` inbox: No new unread emails found."
        lines = [f"### 📬 Silas Drake (Mail Courier) — Incoming Emails from `{account}` (`{len(emails)}` unread)\n"]
        for em in emails:
            lines.append(
                f"- **From:** `{em.get('sender')}`\n"
                f"  - **Subject:** {em.get('subject')}\n"
                f"  - **Date:** `{em.get('date')}`\n"
                f"  - **Preview:** {em.get('snippet') or 'N/A'}\n"
            )
        lines.append("\n*Silas Drake has delivered these emails to Marcus Vance for specialist triage.*")
        return "\n".join(lines)

    if tool_name == "enroll_buyer_post_close":
        return (
            f"### 🏡 Buyer Post-Close Smart Plan Activated\n"
            f"- **Client:** **{result.get('client_name')}** (`{result.get('email')}`)\n"
            f"- **Property Address:** `{result.get('property_address') or 'N/A'}`\n"
            f"- **Closing Date:** `{result.get('close_date')}`\n"
            f"- **New Construction:** `{'Yes (11-Month Warranty active)' if result.get('is_new_construction') else 'No'}`\n"
            f"- **Brevo List:** `Buyer Post-Close Drip` (ID: `{result.get('brevo_list_id')}`)\n"
            f"- **Sequence:** 12 touchpoints scheduled across Days 1–360 (Day 280 tax statement skipped per custom branding)\n"
            f"- **CRM Log:** Activation note attached to Twenty CRM contact timeline.\n\n"
            f"{result.get('message', '')}"
        )

    if tool_name == "list_post_close_drips":
        drips = result.get("drips", [])
        if not drips:
            return "### 🏡 Buyer Post-Close Smart Plan Enrollments\nNo active buyer drip enrollments found."
        lines = [f"### 🏡 Active Buyer Post-Close Drips (`{len(drips)}` clients enrolled)\n"]
        for d in drips:
            nc_tag = " [New Construction]" if d.get("is_new_construction") else ""
            lines.append(
                f"- **{d.get('name')}** (`{d.get('email')}`){nc_tag}\n"
                f"  - **Property:** `{d.get('property_address')}`\n"
                f"  - **Closed:** `{d.get('close_date')}` (`{d.get('days_elapsed')}` days ago)\n"
                f"  - **Progress:** {d.get('sent_count')} / 12 touchpoints sent\n"
                f"  - **Next Delivery:** `{d.get('next_template')}`\n"
            )
        return "\n".join(lines)

    if tool_name == "process_post_close_drips":
        logs = result.get("logs", [])
        lines = [
            f"### 📬 Buyer Post-Close Delivery Run Completed\n"
            f"- **Total Active Clients Checked:** `{result.get('total_checked', 0)}`\n"
            f"- **Emails Sent Today:** `{result.get('sent_count', 0)}`\n"
            f"- **Summary:** {result.get('summary', '')}\n"
        ]
        if logs:
            lines.append("**Activity Logs:**")
            for log_item in logs:
                lines.append(f"- {log_item}")
        return "\n".join(lines)

    if tool_name == "rezen_sync_crm":
        alerts = result.get("deadline_alerts") or []
        tr = result.get("track_record") or {}
        lines = [
            f"### 🏠 reZEN → Twenty CRM Sync Complete\n"
            f"- **Open Deals:** `{result.get('open_count', 0)}` | **Closed Deals:** `{result.get('closed_count', 0)}`\n"
            f"- **Synced to Twenty CRM:** `{result.get('synced_to_twenty', 0)}`\n"
            f"- **Track Record Export:** `{tr.get('closedCount', 0)}` closed, `${tr.get('totalVolume', 0):,.0f}` volume\n"
        ]
        if alerts:
            lines.append("**Upcoming Deadlines / Compliance Alerts:**")
            for a in alerts:
                lines.append(f"- [{a.get('urgency')}] {a.get('property_address')} ({a.get('type')})")
        return "\n".join(lines)

    if tool_name in ("rezen_financial_summary", "rezen_reconcile_bigcapital"):
        cur = result.get("current_year") or {}
        all_t = result.get("all_time") or {}
        cap = result.get("cap") or {}
        lines = [
            f"### 💰 Real Broker (reZEN) Financial & Cap Summary\n"
            f"- **Current Year Gross / Net:** `${cur.get('gross_commission', 0):,.2f}` / `${cur.get('net_commission', 0):,.2f}`\n"
            f"- **All-Time Gross / Net:** `${all_t.get('gross_commission', 0):,.2f}` / `${all_t.get('net_commission', 0):,.2f}` (`{all_t.get('num_transactions', 0)}` tx)\n"
            f"- **Cap Progress:** `${cap.get('cap_paid', 0):,.2f}` / `${cap.get('cap_amount', 0):,.2f}` (Remaining: `${cap.get('cap_remaining', 0):,.2f}`, Anniversary: `{cap.get('anniversary_date')}`)\n"
        ]
        if tool_name == "rezen_reconcile_bigcapital":
            lines.append(
                f"- **Bigcapital Reconciliation:** `{result.get('matched_count', 0)}` matched, "
                f"`{result.get('missing_in_bigcapital_count', 0)}` missing in Bigcapital"
            )
        return "\n".join(lines)

    return f"```json\n{json.dumps(result, indent=2)}\n```"
