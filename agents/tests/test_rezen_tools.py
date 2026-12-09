import asyncio
import json
import sys
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rezen_tools


def test_map_rezen_tx_to_crm_variants():
    buyer_open = {
        "id": "tx-1",
        "address": {"oneLine": "123 Main St, Seattle, WA 98101"},
        "price": {"amount": 750000.0},
        "closingDate": "2026-12-20",
        "closed": False,
        "terminated": False,
        "transactionType": "SALE",
        "lifecycleState": {"stateV2": "OPEN"},
    }
    mapped = rezen_tools.map_rezen_tx_to_crm(buyer_open)
    assert mapped["property_address"] == "123 Main St, Seattle, WA 98101"
    assert mapped["deal_type"] == "Buyer"
    assert mapped["deal_stage"] == "UNDER_CONTRACT"
    assert mapped["amount"] == 750000.0
    assert mapped["close_date"] == "2026-12-20"

    seller_closed = {
        "id": "tx-2",
        "address": {"street": "456 Oak Ave", "city": "Renton", "state": "WA", "zip": "98056"},
        "price": {"amount": 800000.0},
        "closed": True,
        "representationType": "LISTING",
    }
    mapped2 = rezen_tools.map_rezen_tx_to_crm(seller_closed)
    assert mapped2["deal_type"] == "Seller"
    assert mapped2["deal_stage"] == "CLOSED_WON"

    term = {"id": "tx-3", "terminated": True, "address": {"oneLine": "789 Pine St"}}
    assert rezen_tools.map_rezen_tx_to_crm(term)["deal_stage"] == "TERMINATED"


def test_check_rezen_deadlines():
    today = date(2026, 12, 8)
    txs = [
        {"id": "a", "address": {"oneLine": "100 First St"}, "closingDate": "2026-12-11"},
        {"id": "b", "address": {"oneLine": "200 Second St"}, "closingDate": "2026-12-30", "errors": ["Missing CDA"]},
    ]
    alerts = rezen_tools.check_rezen_deadlines(txs, today=today)
    assert len(alerts) == 2
    assert alerts[0]["type"] == "closing_deadline"
    assert alerts[0]["urgency"] == "SOON"
    assert alerts[0]["days_left"] == 3
    assert alerts[1]["type"] == "compliance_warning"


def test_export_rezen_track_record_non_pii(tmp_path):
    out = tmp_path / "rezen_track_record.json"
    tx_data = {
        "open": [{"id": "o1"}],
        "closed": [
            {"id": "c1", "address": {"city": "Puyallup", "state": "WA", "street": "8610 63rd Ave E"}, "price": {"amount": 650000}},
            {"id": "c2", "address": {"city": "Renton", "state": "WA", "street": "277 Edmonds Ave SE"}, "price": {"amount": 800000}},
        ],
    }
    income_all = {"numTransactions": 2, "grossCommission": {"amount": 30150.0}}
    res = asyncio.run(
        rezen_tools.export_rezen_track_record(
            tx_data=tx_data, income_all=income_all, output_path=str(out)
        )
    )
    assert res["ok"] is True
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["closedCount"] == 2
    assert data["openCount"] == 1
    assert data["totalVolume"] == 1450000.0
    assert data["cities"] == ["Puyallup, WA", "Renton, WA"]
    # Ensure no PII or commission leaks
    raw = out.read_text(encoding="utf-8")
    assert "30150" not in raw
    assert "8610" not in raw


def test_reconcile_rezen_with_bigcapital():
    fake_client = AsyncMock()
    fake_client.get_income_overview.side_effect = [
        {"grossCommission": {"amount": 15000}, "netCommission": {"amount": 12000}, "numTransactions": 1},
        {"grossCommission": {"amount": 30150}, "netCommission": {"amount": 23343.68}, "numTransactions": 2},
    ]
    fake_client.get_cap_info.return_value = {
        "capped": False,
        "capAmount": {"amount": 12000},
        "capAmountPaid": {"amount": 4522.5},
        "anniversaryDate": "2027-04-01",
    }
    fake_client.get_all_transactions.return_value = {
        "open": [],
        "closed": [
            {
                "id": "tx-1",
                "code": "TX100",
                "address": {"oneLine": "123 Maple St, Renton, WA"},
                "closingDate": "2026-09-15",
                "price": {"amount": 800000},
                "grossCommission": {"amount": 15150},
                "commissionInvoiceNumber": "INV-100",
            },
            {
                "id": "tx-2",
                "code": "TX200",
                "address": {"oneLine": "456 Cedar Ave, Puyallup, WA"},
                "closingDate": "2026-12-03",
                "price": {"amount": 650000},
                "grossCommission": {"amount": 15000},
                "commissionInvoiceNumber": "INV-200",
            },
        ],
    }

    with patch("bigcapital_tools.bigcapital_client._request", new_callable=AsyncMock) as mock_bc:
        mock_bc.return_value = {
            "ok": True,
            "status": 200,
            "data": {
                "sales_invoices": [
                    {"id": 11, "invoice_no": "INV-100", "total": 15150.0, "note": "TX100"}
                ]
            },
        }
        res = asyncio.run(rezen_tools.reconcile_rezen_with_bigcapital(client=fake_client))

    assert res["ok"] is True
    assert res["matched_count"] == 1
    assert res["missing_in_bigcapital_count"] == 1
    assert res["missing_in_bigcapital"][0]["code"] == "TX200"
    assert res["cap"]["cap_remaining"] == 7477.5
