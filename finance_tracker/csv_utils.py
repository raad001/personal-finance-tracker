"""CSV import, export, and template utilities with row-level validation."""

from __future__ import annotations

import csv
import io

from finance_tracker.models import TransactionRecord
from finance_tracker.validation import ValidationError, validate_transaction_payload

CSV_EXPORT_COLUMNS = ["date", "type", "category", "amount", "payment_method", "note"]

_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "tx_date": ("date", "tx_date", "transaction_date"),
    "tx_type": ("type", "tx_type", "transaction_type"),
    "category": ("category", "cat"),
    "amount": ("amount", "value", "total"),
    "payment_method": ("payment_method", "method", "account", "wallet"),
    "note": ("note", "notes", "description", "memo"),
}


def export_transactions_csv(transactions: list[TransactionRecord]) -> str:
    """Serialize transactions to a UTF-8 CSV string."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_EXPORT_COLUMNS)
    for tx in transactions:
        writer.writerow(
            [
                tx.tx_date,
                tx.tx_type,
                tx.category,
                f"{tx.amount:.2f}",
                tx.payment_method,
                tx.note,
            ]
        )
    return buffer.getvalue()


def generate_csv_template() -> str:
    """Create a starter CSV file showing the expected columns and sample values."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_EXPORT_COLUMNS)
    writer.writerow(["2026-12-01", "income", "Salary", "68000.00", "Bank Transfer", "Monthly salary"])
    writer.writerow(["2026-12-03", "expense", "Groceries", "2450.00", "Cash", "Weekly vegetables & rice"])
    return buffer.getvalue()


def parse_transactions_csv(raw_bytes: bytes) -> tuple[list[dict[str, object]], list[str]]:
    """Parse and validate CSV bytes into normalized transaction payloads and row errors."""
    if not raw_bytes:
        return [], ["The uploaded CSV file is empty."]

    text = _decode_bytes(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return [], ["CSV file is missing a header row."]

    header_map = _resolve_headers(reader.fieldnames)
    missing_required = [
        col for col in ("tx_date", "tx_type", "category", "amount") if col not in header_map
    ]
    if missing_required:
        friendly = ", ".join(col.replace("tx_", "") for col in missing_required)
        return [], [f"Missing required column(s): {friendly}. Expected header: {', '.join(CSV_EXPORT_COLUMNS)}."]

    valid_rows: list[dict[str, object]] = []
    errors: list[str] = []

    for row_num, raw_row in enumerate(reader, start=2):
        # Skip completely blank lines gracefully
        if not any((val or "").strip() for val in raw_row.values()):
            continue
        try:
            payload = validate_transaction_payload(
                tx_date=raw_row.get(header_map["tx_date"], ""),
                tx_type=raw_row.get(header_map["tx_type"], ""),
                category=raw_row.get(header_map["category"], ""),
                amount=raw_row.get(header_map["amount"], ""),
                payment_method=raw_row.get(header_map["payment_method"], "Cash")
                if "payment_method" in header_map
                else "Cash",
                note=raw_row.get(header_map["note"], "") if "note" in header_map else "",
            )
            valid_rows.append(payload)
        except ValidationError as exc:
            errors.append(f"Row {row_num}: {exc}")

    if not valid_rows and not errors:
        errors.append("CSV file contains a header but no transaction rows.")

    return valid_rows, errors


def _decode_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _resolve_headers(fieldnames: list[str]) -> dict[str, str]:
    normalized = {name.strip().lower().replace(" ", "_"): name for name in fieldnames if name}
    resolved: dict[str, str] = {}
    for canonical, aliases in _COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalized:
                resolved[canonical] = normalized[alias]
                break
    return resolved
