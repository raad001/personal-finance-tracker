"""Input and CSV validation helpers with clear, human-friendly errors."""

from __future__ import annotations

import math
import re
from datetime import date, datetime

from finance_tracker.config import CURRENCIES, TRANSACTION_TYPES

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_MIN_DATE = date(1970, 1, 1)
_MAX_DATE = date(2100, 12, 31)
_MAX_AMOUNT = 1_000_000_000_000.0  # 1 trillion


class ValidationError(ValueError):
    """Raised when user input or imported data fails validation."""


def validate_date(value: str | date | datetime) -> str:
    """Validate and normalize a date to ISO YYYY-MM-DD format."""
    if isinstance(value, datetime):
        parsed = value.date()
    elif isinstance(value, date):
        parsed = value
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            raise ValidationError("Date is required (expected YYYY-MM-DD).")
        parsed = _parse_date_string(cleaned)
    else:
        raise ValidationError("Date must be a valid date or YYYY-MM-DD string.")

    if parsed < _MIN_DATE or parsed > _MAX_DATE:
        raise ValidationError(f"Date must be between {_MIN_DATE.isoformat()} and {_MAX_DATE.isoformat()}.")
    return parsed.isoformat()


def _parse_date_string(raw: str) -> date:
    """Try common ISO and regional date formats cleanly."""
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValidationError(f"Invalid date '{raw}'. Use YYYY-MM-DD format (e.g. 2026-12-08).")


def validate_month(value: str) -> str:
    """Validate a month string in YYYY-MM format."""
    if not isinstance(value, str) or not _MONTH_RE.match(value.strip()):
        raise ValidationError("Month must be in YYYY-MM format (e.g. 2026-12).")
    return value.strip()


def validate_tx_type(value: str) -> str:
    """Validate transaction type ('income' or 'expense')."""
    if not isinstance(value, str):
        raise ValidationError("Transaction type must be 'income' or 'expense'.")
    cleaned = value.strip().lower()
    if cleaned not in TRANSACTION_TYPES:
        raise ValidationError(f"Transaction type must be one of: {', '.join(TRANSACTION_TYPES)}.")
    return cleaned


def validate_category(value: str) -> str:
    """Validate a category name."""
    if not isinstance(value, str):
        raise ValidationError("Category must be text.")
    cleaned = " ".join(value.strip().split())
    if not cleaned:
        raise ValidationError("Category cannot be empty.")
    if len(cleaned) > 60:
        raise ValidationError("Category must be 60 characters or fewer.")
    return cleaned


def validate_amount(value: float | int | str, field_name: str = "Amount") -> float:
    """Validate a positive monetary amount and round to 2 decimal places."""
    if isinstance(value, bool):
        raise ValidationError(f"{field_name} must be a positive number.")
    if isinstance(value, str):
        cleaned = value.strip().replace(",", "")
        for symbol in ("৳", "$", "€", "£", "₹", "¥"):
            cleaned = cleaned.replace(symbol, "")
        if not cleaned:
            raise ValidationError(f"{field_name} is required.")
        try:
            numeric = float(cleaned)
        except ValueError as exc:
            raise ValidationError(f"{field_name} '{value}' is not a valid number.") from exc
    elif isinstance(value, (int, float)):
        numeric = float(value)
    else:
        raise ValidationError(f"{field_name} must be a number.")

    if not math.isfinite(numeric):
        raise ValidationError(f"{field_name} must be a finite number.")
    if numeric <= 0:
        raise ValidationError(f"{field_name} must be greater than 0.")
    if numeric > _MAX_AMOUNT:
        raise ValidationError(f"{field_name} is too large.")

    rounded = round(numeric, 2)
    if rounded <= 0:
        raise ValidationError(f"{field_name} must be at least 0.01.")
    return rounded


def validate_payment_method(value: str | None) -> str:
    """Validate payment method, defaulting to 'Cash' if omitted."""
    if value is None:
        return "Cash"
    if not isinstance(value, str):
        raise ValidationError("Payment method must be text.")
    cleaned = " ".join(value.strip().split())
    if not cleaned:
        return "Cash"
    if len(cleaned) > 50:
        raise ValidationError("Payment method must be 50 characters or fewer.")
    return cleaned


def validate_note(value: str | None) -> str:
    """Validate and normalize an optional transaction note."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError("Note must be text.")
    cleaned = value.strip()
    if len(cleaned) > 250:
        raise ValidationError("Note must be 250 characters or fewer.")
    return cleaned


def validate_currency_code(value: str) -> str:
    """Validate that a currency code is supported."""
    if not isinstance(value, str):
        raise ValidationError("Currency code must be a string.")
    cleaned = value.strip().upper()
    if cleaned not in CURRENCIES:
        raise ValidationError(f"Unsupported currency '{value}'. Choose from: {', '.join(CURRENCIES)}.")
    return cleaned


def validate_transaction_payload(
    tx_date: str | date | datetime,
    tx_type: str,
    category: str,
    amount: float | int | str,
    payment_method: str | None = "Cash",
    note: str | None = "",
) -> dict[str, object]:
    """Validate all fields for a transaction and return normalized values."""
    return {
        "tx_date": validate_date(tx_date),
        "tx_type": validate_tx_type(tx_type),
        "category": validate_category(category),
        "amount": validate_amount(amount, field_name="Amount"),
        "payment_method": validate_payment_method(payment_method),
        "note": validate_note(note),
    }
