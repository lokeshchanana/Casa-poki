"""
Real Broker (reZEN) API integration for agent-hub.
Provides:
1. Async RezenClient (yenta + arrakis read-only endpoints)
2. reZEN -> Twenty CRM transaction sync & deadline alerts
3. reZEN -> Bigcapital commission & cap reconciliation (Fiona / Victor)
4. Privacy-safe (non-PII) track record JSON export for lokeshchanana.com
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("agent-hub.rezen")

YENTA_BASE = "https://yenta.therealbrokerage.com"
ARRAKIS_BASE = "https://arrakis.therealbrokerage.com"

DEFAULT_TRACK_RECORD_PATH = "/workspace/real-estate-public/rezen_track_record.json"
FALLBACK_TRACK_RECORD_PATH = "/app/data/rezen_track_record.json"


def _load_rezen_api_key() -> str:
    key = os.getenv("REZEN_API_KEY", "").strip()
    if key and key != "your_rezen_api_key_here":
        return key
    env_path = Path("/tank/agents/.env")
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == "REZEN_API_KEY":
                    val = v.strip().strip('"').strip("'")
                    if val and val != "your_rezen_api_key_here":
                        return val
    return ""


def _money_amount(val: Any) -> float:
    if isinstance(val, dict):
        return float(val.get("amount") or 0.0)
    if isinstance(val, (int, float)):
        return float(val)
    return 0.0


def _map_lifecycle_to_deal_stage(tx: Dict[str, Any]) -> str:
    if tx.get("terminated"):
        return "TERMINATED"
    if tx.get("closed"):
        return "CLOSED_WON"
    ls = tx.get("lifecycleState") or {}
    state = (ls.get("stateV2") or ls.get("state") or "").upper()
    if "TERMINAT" in state or "CANCEL" in state:
        return "TERMINATED"
    if "CLOSED" in state or "SETTLED" in state or "PAID" in state:
        return "CLOSED_WON"
    if "LISTING" in state:
        return "ACTIVE_LISTING"
    if "OPEN" in state or "UNDER" in state or "CONTRACT" in state or "ESCROW" in state or "PENDING" in state:
        return "UNDER_CONTRACT"
    return "UNDER_CONTRACT"


def _map_deal_type(tx: Dict[str, Any]) -> str:
    rep = (tx.get("representationType") or tx.get("transactionType") or "").upper()
    if "LIST" in rep or "SELL" in rep:
        return "Seller"
    return "Buyer"


def _format_address(tx: Dict[str, Any]) -> str:
    addr = tx.get("address") or {}
    if isinstance(addr, dict):
        one_line = (addr.get("oneLine") or "").strip()
        if one_line:
            return one_line
        parts = [addr.get("street"), addr.get("city"), addr.get("state"), addr.get("zip")]
        joined = ", ".join(p.strip() for p in parts if p and str(p).strip())
        if joined:
            return joined
    return (tx.get("propertySlug") or tx.get("code") or tx.get("id") or "Unknown Property").strip()


class RezenClient:
    """Async client for Real Broker reZEN (yenta + arrakis) APIs."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        self._api_key = api_key
        self._yenta_id: Optional[str] = None

    @property
    def api_key(self) -> str:
        if not self._api_key:
            self._api_key = _load_rezen_api_key()
        return self._api_key

    def _headers(self) -> Dict[str, str]:
        if not self.api_key:
            raise RuntimeError("REZEN_API_KEY is not configured in environment or /tank/agents/.env")
        return {
            "X-API-KEY": self.api_key,
            "Accept": "application/json",
        }

    async def _get(self, url: str, params: Optional[Dict[str, Any]] = None) -> Any:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(url, headers=self._headers(), params=params)
            resp.raise_for_status()
            return resp.json()

    async def get_yenta_id(self) -> str:
        if self._yenta_id:
            return self._yenta_id
        data = await self._get(f"{YENTA_BASE}/api/v1/agents/me")
        yid = data.get("id")
        if not yid:
            raise RuntimeError("Could not resolve agent yentaId from /api/v1/agents/me")
        self._yenta_id = yid
        return yid

    async def get_current_transactions(self) -> Dict[str, Any]:
        yid = await self.get_yenta_id()
        return await self._get(f"{ARRAKIS_BASE}/api/v1/transactions/participant/{yid}/current")

    async def get_transactions_by_group(
        self, lifecycle_group: str = "CLOSED", page_size: int = 50
    ) -> List[Dict[str, Any]]:
        yid = await self.get_yenta_id()
        data = await self._get(
            f"{ARRAKIS_BASE}/api/v1/transactions/participant/{yid}/transactions/{lifecycle_group}",
            params={"pageNumber": 0, "pageSize": page_size},
        )
        if isinstance(data, dict):
            return data.get("transactions") or data.get("content") or data.get("items") or []
        if isinstance(data, list):
            return data
        return []

    async def get_all_transactions(self) -> Dict[str, List[Dict[str, Any]]]:
        """Fetch open and closed transactions, deduplicating across /current and paged group endpoints."""
        current = await self.get_current_transactions()
        open_map: Dict[str, Dict[str, Any]] = {}
        closed_map: Dict[str, Dict[str, Any]] = {}

        for tx in current.get("openTransactions") or []:
            if tx.get("id"):
                open_map[tx["id"]] = tx
        for tx in current.get("closedTransactions") or []:
            if tx.get("id"):
                closed_map[tx["id"]] = tx

        for group, target_map in (("OPEN", open_map), ("CLOSED", closed_map)):
            try:
                rows = await self.get_transactions_by_group(group, page_size=50)
                for tx in rows:
                    if tx.get("id") and tx["id"] not in target_map:
                        target_map[tx["id"]] = tx
            except Exception as exc:
                logger.warning("Failed fetching %s group transactions: %s", group, exc)

        return {
            "open": list(open_map.values()),
            "closed": list(closed_map.values()),
        }

    async def get_transaction(self, tx_id: str) -> Dict[str, Any]:
        return await self._get(f"{ARRAKIS_BASE}/api/v1/transactions/{tx_id}")

    async def get_payout_explanation(self, tx_id: str) -> Dict[str, Any]:
        return await self._get(f"{ARRAKIS_BASE}/api/v1/transactions/{tx_id}/payout-explanation")

    async def get_income_overview(self, period: str = "current") -> Dict[str, Any]:
        yid = await self.get_yenta_id()
        return await self._get(f"{ARRAKIS_BASE}/api/v1/income/overview/{yid}/{period}")

    async def get_cap_info(self) -> Dict[str, Any]:
        yid = await self.get_yenta_id()
        return await self._get(f"{ARRAKIS_BASE}/api/v1/agent/{yid}/cap-info")

    async def get_tax_docs(self, year: int) -> Any:
        yid = await self.get_yenta_id()
        return await self._get(f"{ARRAKIS_BASE}/api/v2/tax-docs/{yid}/{year}")


rezen_client = RezenClient()


def map_rezen_tx_to_crm(tx: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a reZEN transaction object into Twenty CRM manage_opportunities args."""
    return {
        "action": "create",
        "property_address": _format_address(tx),
        "deal_type": _map_deal_type(tx),
        "deal_stage": _map_lifecycle_to_deal_stage(tx),
        "close_date": tx.get("closingDate") or None,
        "amount": _money_amount(tx.get("price")) or None,
    }


def check_rezen_deadlines(
    open_transactions: List[Dict[str, Any]], today: Optional[date] = None
) -> List[Dict[str, Any]]:
    """Inspect open reZEN transactions for upcoming closing dates or compliance flags."""
    ref_day = today or date.today()
    alerts: List[Dict[str, Any]] = []
    for tx in open_transactions:
        addr = _format_address(tx)
        closing_str = tx.get("closingDate")
        if closing_str:
            try:
                close_dt = date.fromisoformat(str(closing_str)[:10])
                days_left = (close_dt - ref_day).days
                if days_left <= 7:
                    urgency = "OVERDUE" if days_left < 0 else ("TODAY" if days_left == 0 else "SOON")
                    alerts.append(
                        {
                            "type": "closing_deadline",
                            "urgency": urgency,
                            "days_left": days_left,
                            "closing_date": str(close_dt),
                            "property_address": addr,
                            "transaction_id": tx.get("id"),
                        }
                    )
            except ValueError:
                pass
        if tx.get("errors") or tx.get("builderErrors"):
            alerts.append(
                {
                    "type": "compliance_warning",
                    "urgency": "ACTION_REQUIRED",
                    "property_address": addr,
                    "transaction_id": tx.get("id"),
                    "errors": tx.get("errors") or tx.get("builderErrors"),
                }
            )
    return alerts


async def export_rezen_track_record(
    tx_data: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    income_all: Optional[Dict[str, Any]] = None,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Export strictly non-PII aggregate track record stats for lokeshchanana.com.
    Never writes client names, emails, phone numbers, commission amounts, or street numbers.
    """
    if tx_data is None:
        tx_data = await rezen_client.get_all_transactions()
    if income_all is None:
        income_all = await rezen_client.get_income_overview("all")

    closed_txs = tx_data.get("closed") or []
    open_txs = tx_data.get("open") or []

    tx_volume = sum(_money_amount(tx.get("price")) for tx in closed_txs)
    cities: List[str] = []
    seen_cities = set()
    for tx in closed_txs:
        addr = tx.get("address") or {}
        city = (addr.get("city") or "").strip()
        state = (addr.get("state") or "").strip()
        if city:
            label = f"{city}, {state}" if state else city
            if label.lower() not in seen_cities:
                seen_cities.add(label.lower())
                cities.append(label)

    closed_count = max(len(closed_txs), int(income_all.get("numTransactions") or 0))
    payload = {
        "closedCount": closed_count,
        "openCount": len(open_txs),
        "totalVolume": round(tx_volume, 2),
        "cities": cities,
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }

    target = Path(output_path or DEFAULT_TRACK_RECORD_PATH)
    if not target.parent.exists():
        target = Path(FALLBACK_TRACK_RECORD_PATH)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        written_path = str(target)
    except OSError as exc:
        logger.warning("Could not write %s (%s); falling back to %s", target, exc, FALLBACK_TRACK_RECORD_PATH)
        fb = Path(FALLBACK_TRACK_RECORD_PATH)
        fb.parent.mkdir(parents=True, exist_ok=True)
        fb.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        written_path = str(fb)

    return {"ok": True, "path": written_path, "track_record": payload}


async def sync_rezen_to_twenty(client: Optional[RezenClient] = None) -> Dict[str, Any]:
    """
    Sync open & closed reZEN transactions into Twenty CRM, check closing deadlines,
    and refresh the website track record JSON.
    """
    from tools import _direct_manage_opportunities

    cli = client or rezen_client
    tx_data = await cli.get_all_transactions()
    all_txs = (tx_data.get("open") or []) + (tx_data.get("closed") or [])

    synced = 0
    errors: List[Dict[str, Any]] = []
    for tx in all_txs:
        crm_args = map_rezen_tx_to_crm(tx)
        try:
            res = await _direct_manage_opportunities(crm_args)
            if res.get("ok"):
                synced += 1
            else:
                errors.append({"tx_id": tx.get("id"), "error": res.get("error")})
        except Exception as exc:
            errors.append({"tx_id": tx.get("id"), "error": str(exc)})

    alerts = check_rezen_deadlines(tx_data.get("open") or [])
    income_all = await cli.get_income_overview("all")
    track_res = await export_rezen_track_record(tx_data=tx_data, income_all=income_all)
    bc_income_res = await sync_rezen_income_to_bigcapital(client=cli)

    return {
        "ok": True,
        "tool": "rezen_sync_crm",
        "open_count": len(tx_data.get("open") or []),
        "closed_count": len(tx_data.get("closed") or []),
        "synced_to_twenty": synced,
        "crm_errors": errors,
        "deadline_alerts": alerts,
        "track_record": track_res.get("track_record"),
        "track_record_path": track_res.get("path"),
        "bigcapital_income_sync": bc_income_res,
    }


async def get_rezen_financial_summary(client: Optional[RezenClient] = None) -> Dict[str, Any]:
    """Fetch agent's reZEN income overview (current + all-time), cap progress, and recent closed deals."""
    cli = client or rezen_client
    income_current = await cli.get_income_overview("current")
    income_all = await cli.get_income_overview("all")
    cap_info = await cli.get_cap_info()
    tx_data = await cli.get_all_transactions()

    closed_summaries = []
    for tx in tx_data.get("closed") or []:
        closed_summaries.append(
            {
                "id": tx.get("id"),
                "code": tx.get("code"),
                "address": _format_address(tx),
                "closing_date": tx.get("closingDate"),
                "sale_price": _money_amount(tx.get("price")),
                "gross_commission": _money_amount(tx.get("grossCommission")),
                "invoice_number": tx.get("commissionInvoiceNumber"),
            }
        )

    cap_amt = _money_amount(cap_info.get("capAmount"))
    cap_paid = _money_amount(cap_info.get("capAmountPaid"))
    return {
        "ok": True,
        "tool": "rezen_financial_summary",
        "current_year": {
            "gross_commission": _money_amount(income_current.get("grossCommission")),
            "net_commission": _money_amount(income_current.get("netCommission")),
            "pending_gross_commission": _money_amount(income_current.get("pendingTotalCommission")),
            "pending_net_commission": _money_amount(income_current.get("pendingNetCommission")),
            "equity_purchased": _money_amount(income_current.get("equityPurchased")),
            "revshare_earnings": _money_amount(income_current.get("revShareEarnings")),
            "num_transactions": income_current.get("numTransactions", 0),
        },
        "all_time": {
            "gross_commission": _money_amount(income_all.get("grossCommission")),
            "net_commission": _money_amount(income_all.get("netCommission")),
            "equity_purchased": _money_amount(income_all.get("equityPurchased")),
            "revshare_earnings": _money_amount(income_all.get("revShareEarnings")),
            "num_transactions": income_all.get("numTransactions", 0),
        },
        "cap": {
            "capped": bool(cap_info.get("capped")),
            "cap_amount": cap_amt,
            "cap_paid": cap_paid,
            "cap_remaining": round(max(0.0, cap_amt - cap_paid), 2),
            "anniversary_date": cap_info.get("anniversaryDate"),
        },
        "closed_transactions": closed_summaries,
    }


def _parse_payout_explanation(explanation: str, fallback_gross: float) -> Dict[str, float]:
    """Extract Gross-to-Net commission breakdown from reZEN participant explanation text."""
    def _extract(pattern: str) -> float:
        m = re.search(pattern, explanation, re.IGNORECASE)
        if not m:
            return 0.0
        try:
            return round(float(m.group(1).replace(",", "")), 2)
        except Exception:
            return 0.0

    agent_gross = _extract(r"receiving a gross amount of USD\s*([0-9,]+(?:\.[0-9]+)?)")
    if agent_gross <= 0:
        agent_gross = round(fallback_gross, 2)

    real_split = _extract(r"Your Real split is USD\s*([0-9,]+(?:\.[0-9]+)?)")
    brokerage_fee = _extract(r"paying brokerage fee USD\s*([0-9,]+(?:\.[0-9]+)?)")
    cbr_fee = _extract(r"your CBR Fee is USD\s*([0-9,]+(?:\.[0-9]+)?)")
    equity_contrib = _extract(r"Pre-Cap Equity contribution is USD\s*([0-9,]+(?:\.[0-9]+)?)")
    withheld_tax = _extract(r"paying total taxes of USD\s*([0-9,]+(?:\.[0-9]+)?)")

    deductions = round(real_split + brokerage_fee + cbr_fee + equity_contrib + withheld_tax, 2)
    net_payout = round(max(0.0, agent_gross - deductions), 2)
    return {
        "agent_gross": agent_gross,
        "real_split": real_split,
        "brokerage_fee": brokerage_fee,
        "cbr_fee": cbr_fee,
        "equity_contrib": equity_contrib,
        "withheld_tax": withheld_tax,
        "deductions": deductions,
        "net_payout": net_payout,
    }


async def sync_rezen_income_to_bigcapital(
    client: Optional[RezenClient] = None,
) -> Dict[str, Any]:
    """
    Automatically record closed/settled reZEN commission income into Bigcapital
    using the Gross-to-Net pattern (Gross Commission - Brokerage Deductions = Net Payout)
    and settle the invoice as PAID. Deduplicates against existing Bigcapital sale invoices.
    """
    from bigcapital_tools import bigcapital_client

    cli = client or rezen_client
    tx_data = await cli.get_all_transactions()
    closed_txs = tx_data.get("closed") or []
    existing_invoices = await bigcapital_client.list_sale_invoices(limit=200)

    created: List[Dict[str, Any]] = []
    skipped: List[str] = []
    errors: List[Dict[str, Any]] = []

    for tx in closed_txs:
        state = ((tx.get("lifecycleState") or {}).get("state") or "").upper()
        if state and state not in ("SETTLED", "CLOSED"):
            continue

        code = tx.get("code") or ""
        inv_num = tx.get("commissionInvoiceNumber") or ""
        addr = _format_address(tx)
        addr_prefix = addr.split(",")[0].strip().lower() if addr else ""
        closing_date = tx.get("closingDate") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        tx_gross = _money_amount(tx.get("grossCommission"))

        # Deduplicate against existing Bigcapital sale invoices
        already_exists = False
        for inv in existing_invoices:
            haystack = " ".join(
                str(inv.get(k) or "")
                for k in ("invoice_no", "reference_no", "invoice_message")
            ).lower()
            if (code and code.lower() in haystack) or (inv_num and inv_num.lower() in haystack) or (addr_prefix and addr_prefix in haystack):
                already_exists = True
                break

        if already_exists:
            skipped.append(code or inv_num)
            continue

        # Fetch detailed payout explanation for Gross-to-Net breakdown
        explanation_text = ""
        try:
            exp_res = await cli.get_payout_explanation(tx["id"])
            for pe in exp_res.get("participantExplanations") or []:
                if "lokesh" in (pe.get("participantName") or "").lower():
                    explanation_text = pe.get("explanation") or ""
                    break
            if not explanation_text and exp_res.get("participantExplanations"):
                explanation_text = exp_res["participantExplanations"][0].get("explanation") or ""
        except Exception as exc:
            logger.warning("Could not fetch payout explanation for %s: %s", code, exc)

        bd = _parse_payout_explanation(explanation_text, fallback_gross=tx_gross)
        if bd["agent_gross"] <= 0:
            errors.append({"code": code, "error": "Gross commission is 0.0"})
            continue

        msg = (
            f"{addr} | reZEN {code} | Gross: ${bd['agent_gross']:,.2f} | "
            f"Real Split: -${bd['real_split']:,.2f} | Brokerage Fee: -${bd['brokerage_fee']:,.2f} | "
            f"CBR Fee: -${bd['cbr_fee']:,.2f} | Pre-Cap Equity: -${bd['equity_contrib']:,.2f} | "
            f"Withheld Tax: -${bd['withheld_tax']:,.2f} | Net Payout: ${bd['net_payout']:,.2f}"
        )

        res = await bigcapital_client.create_commission_invoice(
            customer_name="Real Broker LLC",
            invoice_date=closing_date,
            gross_amount=bd["agent_gross"],
            deductions_amount=bd["deductions"],
            reference_no=code or inv_num,
            invoice_no=inv_num or None,
            description=f"Real Estate Commission - {addr} ({code})",
            invoice_message=msg,
            deposit_account_id=1000,
        )
        if res.get("ok"):
            created.append({"code": code, "address": addr, **res})
        else:
            errors.append({"code": code, "error": res.get("error")})

    return {
        "ok": len(errors) == 0,
        "created_count": len(created),
        "skipped_count": len(skipped),
        "created": created,
        "skipped": skipped,
        "errors": errors,
    }


async def reconcile_rezen_with_bigcapital(
    client: Optional[RezenClient] = None,
) -> Dict[str, Any]:
    """
    Compare reZEN closed transactions & commissions against Bigcapital sales invoices
    to highlight matched deals vs. closed commissions not yet recorded in Bigcapital.
    """
    from bigcapital_tools import bigcapital_client

    summary = await get_rezen_financial_summary(client=client)
    closed_deals = summary.get("closed_transactions") or []

    bc_invoices: List[Dict[str, Any]] = []
    bc_error: Optional[str] = None
    try:
        bc_invoices = await bigcapital_client.list_sale_invoices(limit=200)
    except Exception as exc:
        bc_error = str(exc)
        logger.warning("Could not fetch Bigcapital sales invoices: %s", exc)

    matched: List[Dict[str, Any]] = []
    missing_in_bigcapital: List[Dict[str, Any]] = []

    for deal in closed_deals:
        inv_num = (deal.get("invoice_number") or "").lower()
        code = (deal.get("code") or "").lower()
        addr_prefix = (deal.get("address") or "").split(",")[0].strip().lower()
        gross = deal.get("gross_commission") or 0.0

        found = None
        for inv in bc_invoices:
            haystack = " ".join(
                str(inv.get(k) or "")
                for k in ("invoice_no", "reference_no", "note", "invoice_message")
            ).lower()
            if (inv_num and inv_num in haystack) or (code and code in haystack) or (addr_prefix and addr_prefix in haystack):
                found = inv
                break
            inv_amt = float(inv.get("total") or inv.get("balance") or 0.0)
            if gross > 0 and abs(inv_amt - gross) < 1.0:
                found = inv
                break

        if found:
            matched.append(
                {
                    "rezen_code": deal.get("code"),
                    "address": deal.get("address"),
                    "gross_commission": gross,
                    "bigcapital_invoice_id": found.get("id"),
                    "bigcapital_invoice_no": found.get("invoice_no"),
                }
            )
        else:
            missing_in_bigcapital.append(deal)

    return {
        "ok": True,
        "tool": "rezen_reconcile_bigcapital",
        "bigcapital_fetch_error": bc_error,
        "bigcapital_invoice_count": len(bc_invoices),
        "matched_count": len(matched),
        "missing_in_bigcapital_count": len(missing_in_bigcapital),
        "matched": matched,
        "missing_in_bigcapital": missing_in_bigcapital,
        "cap": summary["cap"],
        "current_year": summary["current_year"],
        "all_time": summary["all_time"],
    }


REZEN_TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "rezen_sync_crm",
            "description": "Sync open and closed Real Broker (reZEN) transactions into Twenty CRM, check upcoming closing deadlines, and refresh lokeshchanana.com track record stats.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rezen_financial_summary",
            "description": "Retrieve Lokesh's Real Broker (reZEN) gross/net commission overview, cap progress, and closed deal list.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rezen_reconcile_bigcapital",
            "description": "Reconcile closed Real Broker (reZEN) transactions and commissions against Bigcapital sales invoices and report any missing entries or cap progress.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


async def execute_rezen_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "rezen_sync_crm":
        return await sync_rezen_to_twenty()
    if name == "rezen_financial_summary":
        return await get_rezen_financial_summary()
    if name == "rezen_reconcile_bigcapital":
        return await reconcile_rezen_with_bigcapital()
    return {"ok": False, "tool": name, "error": f"Unknown rezen tool: {name}"}

