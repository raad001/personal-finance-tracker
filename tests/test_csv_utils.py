"""Unit tests for CSV import/export round-trips and error reporting."""

from finance_tracker.csv_utils import (
    export_transactions_csv,
    generate_csv_template,
    parse_transactions_csv,
)
from finance_tracker.models import TransactionRecord


def test_csv_export_and_import_round_trip() -> None:
    txs = [
        TransactionRecord(1, "2026-12-01", "income", "Salary", 68000.0, "Bank Transfer", "Monthly pay", ""),
        TransactionRecord(2, "2026-12-02", "expense", "Groceries", 1450.5, "Cash", "Rice, oil", ""),
    ]
    csv_text = export_transactions_csv(txs)
    rows, errors = parse_transactions_csv(csv_text.encode("utf-8"))

    assert errors == []
    assert len(rows) == 2
    assert rows[0]["tx_type"] == "income"
    assert rows[1]["amount"] == 1450.5
    assert rows[1]["note"] == "Rice, oil"


def test_csv_template_is_valid() -> None:
    template = generate_csv_template()
    rows, errors = parse_transactions_csv(template.encode("utf-8"))
    assert errors == []
    assert len(rows) == 2


def test_csv_reports_row_errors_cleanly() -> None:
    bad_csv = (
        "date,type,category,amount,payment_method,note\n"
        "2026-12-01,expense,Groceries,500,Cash,Valid row\n"
        "invalid-date,expense,Groceries,500,Cash,Bad date\n"
        "2026-12-02,expense,Groceries,-10,Cash,Negative amount\n"
    ).encode("utf-8")

    rows, errors = parse_transactions_csv(bad_csv)
    assert len(rows) == 1
    assert len(errors) == 2
    assert errors[0].startswith("Row 3:")
    assert errors[1].startswith("Row 4:")
