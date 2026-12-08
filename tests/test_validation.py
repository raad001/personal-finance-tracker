"""Unit tests for input validation helpers."""

from datetime import date
import pytest

from finance_tracker.validation import (
    ValidationError,
    validate_amount,
    validate_category,
    validate_currency_code,
    validate_date,
    validate_month,
    validate_note,
    validate_tx_type,
)


def test_validate_date_accepts_iso_and_date_objects() -> None:
    assert validate_date("2026-12-08") == "2026-12-08"
    assert validate_date(date(2026, 1, 5)) == "2026-01-05"
    assert validate_date("08/12/2026") == "2026-12-08"


def test_validate_date_rejects_invalid_and_empty() -> None:
    with pytest.raises(ValidationError):
        validate_date("")
    with pytest.raises(ValidationError):
        validate_date("not-a-date")
    with pytest.raises(ValidationError):
        validate_date("1800-01-01")


def test_validate_month() -> None:
    assert validate_month("2026-12") == "2026-12"
    with pytest.raises(ValidationError):
        validate_month("2026-13")
    with pytest.raises(ValidationError):
        validate_month("12-2026")


def test_validate_tx_type() -> None:
    assert validate_tx_type(" Income ") == "income"
    assert validate_tx_type("EXPENSE") == "expense"
    with pytest.raises(ValidationError):
        validate_tx_type("transfer")


def test_validate_amount_parses_symbols_and_rejects_non_positive() -> None:
    assert validate_amount("৳12,500.50") == 12500.50
    assert validate_amount(100) == 100.0
    assert validate_amount("99.995") == 100.0

    for bad in ("", "abc", 0, -50, float("nan"), float("inf"), True):
        with pytest.raises(ValidationError):
            validate_amount(bad)


def test_validate_category_note_and_currency() -> None:
    assert validate_category("  Dining  &  Tea ") == "Dining & Tea"
    with pytest.raises(ValidationError):
        validate_category("   ")

    assert validate_note(None) == ""
    with pytest.raises(ValidationError):
        validate_note("x" * 251)

    assert validate_currency_code("bdt") == "BDT"
    with pytest.raises(ValidationError):
        validate_currency_code("XYZ")
