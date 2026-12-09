# Copyright 2026 Koffi Modeste Junior
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import io
import json
from datetime import datetime
from unittest.mock import patch
from urllib.error import HTTPError

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..models.online_bank_statement_provider import OnlineBankStatementProvider

EMPTY_PAGE = {"items": [], "page_info": {"has_next_page": False, "end_cursor": None}}

# Fictitious data shaped like the Wave Balance API (https://docs.wave.com/balance-api).
PAGES = {
    ("2026-12-02", None): {
        "date": "2026-12-02",
        "page_info": {"start_cursor": None, "end_cursor": "c1", "has_next_page": True},
        "items": [
            {
                "timestamp": "2026-12-02T09:15:00Z",
                "transaction_id": "T_DEMO_0001",
                "amount": "49500",
                "fee": "500",
                "currency": "XOF",
                "counterparty_name": "Client Fictif A",
                "counterparty_mobile": "+2250700000000",
            },
            {
                "timestamp": "2026-12-02T10:00:00Z",
                "transaction_id": "T_DEMO_0002",
                "amount": "-10",
                "fee": "0",
                "currency": "EUR",
            },
        ],
    },
    ("2026-12-02", "c1"): {
        "date": "2026-12-02",
        "page_info": {"start_cursor": "c1", "end_cursor": "c2", "has_next_page": False},
        "items": [
            {
                "timestamp": "2026-12-02T11:30:00Z",
                "transaction_id": "T_DEMO_0003",
                "amount": "-20200",
                "fee": "200",
                "currency": "XOF",
                "payment_reason": "Achat fournitures",
                "client_reference": "PO-0042",
            },
            {
                "timestamp": "2026-12-02T12:00:00Z",
                "transaction_id": "T_DEMO_0001",
                "amount": "-49500",
                "fee": "-500",
                "currency": "XOF",
                "is_reversal": True,
            },
        ],
    },
    # Outside the pulled period: fetched (extra day) but filtered by the OCA base.
    ("2026-12-03", None): {
        "date": "2026-12-03",
        "page_info": {"has_next_page": False, "end_cursor": None},
        "items": [
            {
                "timestamp": "2026-12-03T08:00:00Z",
                "transaction_id": "T_DEMO_0004",
                "amount": "1000",
                "fee": "0",
                "currency": "XOF",
            },
        ],
    },
}


def fake_wave_api_get(path, params):
    assert path == "/v1/transactions"
    return PAGES.get((params["date"], params.get("after")), EMPTY_PAGE)


@tagged("post_install", "-at_install")
class TestWaveProvider(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        xof = cls.env.ref("base.XOF")
        xof.active = True
        cls.journal = cls.env["account.journal"].create(
            {
                "name": "Wave",
                "type": "bank",
                "code": "WAVE",
                "currency_id": xof.id,
                "bank_statements_source": "online",
            }
        )
        cls.provider = cls.env["online.bank.statement.provider"].create(
            {
                "name": "Wave test",
                "service": "wave",
                "password": "wave_sn_prod_DEMO",
                "journal_id": cls.journal.id,
                "tz": "UTC",
            }
        )

    def _patch_api(self):
        return patch.object(
            OnlineBankStatementProvider, "_wave_api_get", side_effect=fake_wave_api_get
        )

    def test_service_available(self):
        services = dict(self.provider._get_available_services())
        self.assertEqual(services["wave"], "Wave")

    def test_obtain_statement_data(self):
        with self._patch_api() as api:
            lines, values = self.provider._obtain_statement_data(
                datetime(2026, 12, 2), datetime(2026, 12, 3)
            )
        self.assertEqual(values, {})
        # One extra day on each side, plus the second page of 2026-12-02.
        called = [
            (c.args[1]["date"], c.args[1].get("after")) for c in api.call_args_list
        ]
        self.assertEqual(
            called,
            [
                ("2026-12-01", None),
                ("2026-12-02", None),
                ("2026-12-02", "c1"),
                ("2026-12-03", None),
            ],
        )
        by_id = {line["unique_import_id"]: line for line in lines}
        # The EUR transaction is skipped: the journal is in XOF.
        self.assertEqual(
            sorted(by_id),
            ["T_DEMO_0001", "T_DEMO_0001-reversal", "T_DEMO_0003", "T_DEMO_0004"],
        )
        payment = by_id["T_DEMO_0001"]
        self.assertEqual(payment["amount"], 49500.0)
        self.assertEqual(payment["date"], datetime(2026, 12, 2, 9, 15))
        self.assertEqual(payment["payment_ref"], "Client Fictif A")
        self.assertEqual(payment["partner_name"], "Client Fictif A")
        self.assertEqual(payment["ref"], "T_DEMO_0001")
        self.assertEqual(payment["narration"], "Wave fees: 500")
        # Phone numbers never reach the database.
        self.assertNotIn("counterparty_mobile", json.loads(payment["raw_data"]))
        self.assertNotIn("+2250700000000", payment["raw_data"])
        purchase = by_id["T_DEMO_0003"]
        self.assertEqual(purchase["amount"], -20200.0)
        self.assertEqual(purchase["payment_ref"], "Achat fournitures")
        self.assertEqual(purchase["ref"], "PO-0042")
        self.assertNotIn("partner_name", purchase)
        reversal = by_id["T_DEMO_0001-reversal"]
        self.assertEqual(reversal["amount"], -49500.0)
        self.assertEqual(reversal["payment_ref"], "Reversal: T_DEMO_0001")
        self.assertNotIn("narration", by_id["T_DEMO_0004"])

    def test_pull_creates_statement_without_duplicates(self):
        with self._patch_api():
            self.provider._pull(datetime(2026, 12, 2), datetime(2026, 12, 3))
            self.provider._pull(datetime(2026, 12, 2), datetime(2026, 12, 3))
        st_lines = self.env["account.bank.statement.line"].search(
            [("journal_id", "=", self.journal.id)]
        )
        # T_DEMO_0004 (2026-12-03) is outside the period; the second pull adds nothing.
        self.assertEqual(len(st_lines), 3)
        self.assertEqual(sum(st_lines.mapped("amount")), -20200.0)
        self.assertEqual(len(st_lines.statement_id), 1)

    def test_http_error_shows_wave_code_only(self):
        body = json.dumps(
            {"error": {"code": "invalid-auth", "message": "x", "httpcode": 401}}
        ).encode()
        error = HTTPError(
            "https://api.wave.com", 401, "Unauthorized", {}, io.BytesIO(body)
        )
        with (
            patch("urllib.request.urlopen", side_effect=error),
            self.assertRaisesRegex(UserError, "invalid-auth") as ctx,
        ):
            self.provider._obtain_statement_data(
                datetime(2026, 12, 2), datetime(2026, 12, 3)
            )
        self.assertNotIn("wave_sn_prod_DEMO", str(ctx.exception))

    def test_request_sends_bearer_key(self):
        response = io.BytesIO(json.dumps(EMPTY_PAGE).encode())
        with patch("urllib.request.urlopen", return_value=response) as urlopen:
            self.provider._wave_api_get("/v1/transactions", {"date": "2026-12-02"})
        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url, "https://api.wave.com/v1/transactions?date=2026-12-02"
        )
        self.assertEqual(
            request.get_header("Authorization"), "Bearer wave_sn_prod_DEMO"
        )

    def test_missing_key(self):
        self.provider.password = False
        with self.assertRaises(UserError):
            self.provider._wave_api_get("/v1/transactions", {"date": "2026-12-02"})

    def test_french_labels(self):
        self.env["res.lang"]._activate_lang("fr_FR")
        self.env["ir.module.module"]._load_module_terms(
            ["account_statement_import_online_wave"], ["fr_FR"]
        )
        provider = self.provider.with_context(lang="fr_FR")
        tx = PAGES[("2026-12-02", "c1")]["items"][1]
        line = provider._wave_prepare_line(dict(tx, fee="-500"))
        self.assertEqual(line["narration"], "Frais Wave : -500")
        self.assertEqual(line["payment_ref"], "Annulation : T_DEMO_0001")
