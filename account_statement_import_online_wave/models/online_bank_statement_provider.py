# Copyright 2026 Koffi Modeste Junior
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import json
import urllib.request
from datetime import datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

import pytz

from odoo import api, models
from odoo.exceptions import UserError

WAVE_API_BASE = "https://api.wave.com"
# Phone numbers of customers and employees: never copied into raw_data.
WAVE_PRIVATE_KEYS = ("counterparty_mobile", "business_user_mobile")


class OnlineBankStatementProvider(models.Model):
    _inherit = "online.bank.statement.provider"

    @api.model
    def _get_available_services(self):
        return super()._get_available_services() + [("wave", "Wave")]

    def _obtain_statement_data(self, date_since, date_until):
        self.ensure_one()
        if self.service != "wave":
            return super()._obtain_statement_data(date_since, date_until)
        if date_since.tzinfo:
            date_since = date_since.astimezone(pytz.utc).replace(tzinfo=None)
        if date_until.tzinfo:
            date_until = date_until.astimezone(pytz.utc).replace(tzinfo=None)
        currency = self.currency_id or self.company_id.currency_id
        lines = []
        # Wave does not document the time zone of its `date` filter: fetch one
        # extra day on each side. The OCA base keeps only the lines inside the
        # period and skips the ones already imported (unique_import_id).
        day = date_since.date() - timedelta(days=1)
        while day <= date_until.date():
            for tx in self._wave_api_get_all(day):
                if tx.get("currency") != currency.name:
                    continue
                lines.append(self._wave_prepare_line(tx))
            day += timedelta(days=1)
        return lines, {}

    def _wave_prepare_line(self, tx):
        reversal = bool(tx.get("is_reversal"))
        label = (
            tx.get("payment_reason")
            or tx.get("counterparty_name")
            or tx.get("transaction_type")
            or tx["transaction_id"]
        )
        if reversal:
            label = self.env._("Reversal: %(label)s", label=label)
        line = {
            # A reversal reuses the transaction id of the original transaction.
            "unique_import_id": tx["transaction_id"]
            + ("-reversal" if reversal else ""),
            "date": datetime.strptime(tx["timestamp"], "%Y-%m-%dT%H:%M:%SZ"),
            # Wave documents `amount` as the change on the wallet balance: the
            # net amount, fees already included.
            "amount": float(tx["amount"]),
            "payment_ref": label,
            "ref": tx.get("client_reference") or tx["transaction_id"],
            "raw_data": json.dumps(
                {k: v for k, v in tx.items() if k not in WAVE_PRIVATE_KEYS}
            ),
        }
        if tx.get("counterparty_name"):
            line["partner_name"] = tx["counterparty_name"]
        if tx.get("fee") and float(tx["fee"]):
            line["narration"] = self.env._("Wave fees: %(fee)s", fee=tx["fee"])
        return line

    def _wave_api_get_all(self, day):
        params = {"date": day.isoformat()}
        while True:
            page = self._wave_api_get("/v1/transactions", params)
            yield from page.get("items", [])
            page_info = page.get("page_info") or {}
            if not page_info.get("has_next_page"):
                break
            params = {"date": day.isoformat(), "after": page_info["end_cursor"]}

    def _wave_api_get(self, path, params):
        self.ensure_one()
        if not self.password:
            raise UserError(self.env._("Set the Wave API key on the provider."))
        request = urllib.request.Request(
            (self.api_base or WAVE_API_BASE) + path + "?" + urlencode(params)
        )
        request.add_header("Authorization", f"Bearer {self.password}")
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as e:
            # Only the Wave error code: the body is not trusted, the key is
            # never echoed.
            try:
                code = json.loads(e.read().decode("utf-8"))["error"]["code"]
            except (ValueError, KeyError, TypeError):
                code = e.code
            raise UserError(
                self.env._(
                    "Wave API call failed: %(path)s: %(code)s", path=path, code=code
                )
            ) from e
        except URLError as e:
            raise UserError(
                self.env._("Wave API unreachable: %(reason)s", reason=e.reason)
            ) from e
