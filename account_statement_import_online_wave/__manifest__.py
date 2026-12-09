# Copyright 2026 Koffi Modeste Junior
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Online Bank Statements: Wave",
    "summary": "Pull Wave mobile money transactions through the Wave Balance API",
    "version": "19.0.1.0.0",
    "category": "Accounting",
    "website": "https://github.com/Junmodeste/odoo-mobile-money-statement-import",
    "author": "Koffi Modeste Junior",
    "license": "AGPL-3",
    "installable": True,
    "depends": ["account_statement_import_online"],
    "data": ["views/online_bank_statement_provider.xml"],
}
