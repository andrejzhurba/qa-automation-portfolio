import sqlite3
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "banking"


@pytest.fixture
def database():
    db = sqlite3.connect(":memory:")
    db.executescript((EXAMPLE / "schema.sql").read_text())
    db.executescript((EXAMPLE / "valid_data.sql").read_text())
    yield db
    db.close()


def findings(db):
    return set(db.execute((EXAMPLE / "audit.sql").read_text()).fetchall())


def test_valid_import_has_no_audit_findings(database):
    assert findings(database) == set()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (
            "UPDATE payments SET invoice_id='missing' WHERE id='pay-1'",
            ("ORPHAN_PAYMENT", "pay-1"),
        ),
        (
            "UPDATE payments SET currency='USD' WHERE id='pay-1'",
            ("PAYMENT_CURRENCY_MISMATCH", "pay-1"),
        ),
        (
            "UPDATE payments SET amount_minor=0 WHERE id='pay-1'",
            ("INVALID_AMOUNT", "pay-1"),
        ),
        (
            "UPDATE payments SET external_id='' WHERE id='pay-1'",
            ("EMPTY_EXTERNAL_ID", "pay-1"),
        ),
        (
            "UPDATE payments SET external_id='ext-1' WHERE id='pay-2'",
            ("DUPLICATE_EXTERNAL_ID", "ext-1"),
        ),
        (
            "UPDATE payments SET amount_minor=120000 WHERE id='pay-1'",
            ("OVERPAID_INVOICE", "inv-1"),
        ),
        (
            "UPDATE ledger_entries SET amount_minor=39999 WHERE id=2",
            ("UNBALANCED_LEDGER", "pay-1"),
        ),
        (
            "UPDATE ledger_entries SET payment_id='missing' WHERE id=1",
            ("ORPHAN_LEDGER", "1"),
        ),
        (
            "UPDATE invoices SET status='closed' WHERE id='inv-1'",
            ("CLOSED_INVOICE_WITH_BALANCE", "inv-1"),
        ),
        (
            "UPDATE ledger_entries SET currency='USD' WHERE id=1",
            ("LEDGER_CURRENCY_MISMATCH", "1"),
        ),
        (
            "DELETE FROM ledger_entries WHERE payment_id='pay-1'",
            ("LEDGER_AMOUNT_MISMATCH", "pay-1"),
        ),
    ],
)
def test_audit_reports_imported_inconsistency(database, change, expected):
    database.execute(change)
    assert expected in findings(database)


def test_exact_settlement_has_no_overpayment_or_balance_issue(database):
    database.execute(
        "UPDATE invoices SET face_value_minor=50000, status='closed' WHERE id='inv-1'"
    )
    assert findings(database) == set()
