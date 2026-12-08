"""SQLite persistence layer for transactions, categories, budgets, and settings."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator

from finance_tracker.config import DEFAULT_CATEGORIES, DEFAULT_CURRENCY_CODE, DEFAULT_DB_PATH
from finance_tracker.models import BudgetRecord, TransactionRecord
from finance_tracker.validation import (
    ValidationError,
    validate_amount,
    validate_category,
    validate_currency_code,
    validate_date,
    validate_month,
    validate_transaction_payload,
    validate_tx_type,
)


class FinanceDB:
    """Local SQLite storage engine with strict validation and safe defaults."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tx_date TEXT NOT NULL,
                    tx_type TEXT NOT NULL CHECK(tx_type IN ('income', 'expense')),
                    category TEXT NOT NULL,
                    amount REAL NOT NULL CHECK(amount > 0),
                    payment_method TEXT NOT NULL DEFAULT 'Cash',
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_transactions_date
                    ON transactions(tx_date DESC);

                CREATE INDEX IF NOT EXISTS idx_transactions_type_cat
                    ON transactions(tx_type, category);

                CREATE TABLE IF NOT EXISTS budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    month TEXT NOT NULL,
                    category TEXT NOT NULL,
                    limit_amount REAL NOT NULL CHECK(limit_amount > 0),
                    UNIQUE(month, category)
                );

                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    tx_type TEXT NOT NULL CHECK(tx_type IN ('income', 'expense')),
                    is_default INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(name, tx_type)
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES ('currency', ?)",
                (DEFAULT_CURRENCY_CODE,),
            )
            for tx_type, names in DEFAULT_CATEGORIES.items():
                for name in names:
                    conn.execute(
                        "INSERT OR IGNORE INTO categories (name, tx_type, is_default) VALUES (?, ?, 1)",
                        (name, tx_type),
                    )

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    def get_setting(self, key: str, default: str | None = None) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, str(value)),
            )

    def get_currency(self) -> str:
        code = self.get_setting("currency", DEFAULT_CURRENCY_CODE) or DEFAULT_CURRENCY_CODE
        try:
            return validate_currency_code(code)
        except ValidationError:
            return DEFAULT_CURRENCY_CODE

    def set_currency(self, currency_code: str) -> str:
        validated = validate_currency_code(currency_code)
        self.set_setting("currency", validated)
        return validated

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------
    def get_categories(self, tx_type: str | None = None) -> list[str]:
        with self._connect() as conn:
            if tx_type is not None:
                valid_type = validate_tx_type(tx_type)
                rows = conn.execute(
                    "SELECT name FROM categories WHERE tx_type = ? ORDER BY is_default DESC, name ASC",
                    (valid_type,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT DISTINCT name FROM categories ORDER BY name ASC"
                ).fetchall()
        return [row["name"] for row in rows]

    def add_category(self, name: str, tx_type: str) -> str:
        clean_name = validate_category(name)
        valid_type = validate_tx_type(tx_type)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM categories WHERE LOWER(name) = LOWER(?) AND tx_type = ?",
                (clean_name, valid_type),
            ).fetchone()
            if existing:
                raise ValidationError(f"Category '{clean_name}' already exists for {valid_type}.")
            conn.execute(
                "INSERT INTO categories (name, tx_type, is_default) VALUES (?, ?, 0)",
                (clean_name, valid_type),
            )
        return clean_name

    def delete_category(self, name: str, tx_type: str) -> bool:
        clean_name = validate_category(name)
        valid_type = validate_tx_type(tx_type)
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM categories WHERE name = ? AND tx_type = ? AND is_default = 0",
                (clean_name, valid_type),
            )
            return cur.rowcount > 0

    def _ensure_category_exists(self, conn: sqlite3.Connection, name: str, tx_type: str) -> None:
        conn.execute(
            "INSERT OR IGNORE INTO categories (name, tx_type, is_default) VALUES (?, ?, 0)",
            (name, tx_type),
        )

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------
    def add_transaction(
        self,
        tx_date: str | date | datetime,
        tx_type: str,
        category: str,
        amount: float | int | str,
        payment_method: str | None = "Cash",
        note: str | None = "",
    ) -> int:
        payload = validate_transaction_payload(tx_date, tx_type, category, amount, payment_method, note)
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as conn:
            self._ensure_category_exists(conn, str(payload["category"]), str(payload["tx_type"]))
            cur = conn.execute(
                """
                INSERT INTO transactions (tx_date, tx_type, category, amount, payment_method, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["tx_date"],
                    payload["tx_type"],
                    payload["category"],
                    payload["amount"],
                    payload["payment_method"],
                    payload["note"],
                    now_iso,
                ),
            )
            return int(cur.lastrowid)

    def bulk_add_transactions(self, items: list[dict[str, object]]) -> int:
        """Validate and insert multiple transactions atomically."""
        validated = [
            validate_transaction_payload(
                item["tx_date"],  # type: ignore[arg-type]
                str(item["tx_type"]),
                str(item["category"]),
                item["amount"],  # type: ignore[arg-type]
                str(item.get("payment_method", "Cash")),
                str(item.get("note", "")),
            )
            for item in items
        ]
        if not validated:
            return 0
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as conn:
            for payload in validated:
                self._ensure_category_exists(conn, str(payload["category"]), str(payload["tx_type"]))
            conn.executemany(
                """
                INSERT INTO transactions (tx_date, tx_type, category, amount, payment_method, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        p["tx_date"],
                        p["tx_type"],
                        p["category"],
                        p["amount"],
                        p["payment_method"],
                        p["note"],
                        now_iso,
                    )
                    for p in validated
                ],
            )
        return len(validated)

    def update_transaction(
        self,
        tx_id: int,
        tx_date: str | date | datetime,
        tx_type: str,
        category: str,
        amount: float | int | str,
        payment_method: str | None = "Cash",
        note: str | None = "",
    ) -> bool:
        payload = validate_transaction_payload(tx_date, tx_type, category, amount, payment_method, note)
        with self._connect() as conn:
            self._ensure_category_exists(conn, str(payload["category"]), str(payload["tx_type"]))
            cur = conn.execute(
                """
                UPDATE transactions
                SET tx_date = ?, tx_type = ?, category = ?, amount = ?, payment_method = ?, note = ?
                WHERE id = ?
                """,
                (
                    payload["tx_date"],
                    payload["tx_type"],
                    payload["category"],
                    payload["amount"],
                    payload["payment_method"],
                    payload["note"],
                    int(tx_id),
                ),
            )
            return cur.rowcount > 0

    def delete_transaction(self, tx_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM transactions WHERE id = ?", (int(tx_id),))
            return cur.rowcount > 0

    def get_transaction(self, tx_id: int) -> TransactionRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM transactions WHERE id = ?", (int(tx_id),)).fetchone()
            return self._row_to_transaction(row) if row else None

    def list_transactions(
        self,
        month: str | None = None,
        start_date: str | date | None = None,
        end_date: str | date | None = None,
        tx_type: str | None = None,
        categories: list[str] | None = None,
        payment_methods: list[str] | None = None,
        search: str | None = None,
    ) -> list[TransactionRecord]:
        clauses: list[str] = []
        params: list[object] = []

        if month:
            valid_month = validate_month(month)
            clauses.append("substr(tx_date, 1, 7) = ?")
            params.append(valid_month)
        if start_date:
            clauses.append("tx_date >= ?")
            params.append(validate_date(start_date))
        if end_date:
            clauses.append("tx_date <= ?")
            params.append(validate_date(end_date))
        if tx_type and tx_type != "all":
            clauses.append("tx_type = ?")
            params.append(validate_tx_type(tx_type))
        if categories:
            placeholders = ", ".join("?" for _ in categories)
            clauses.append(f"category IN ({placeholders})")
            params.extend(categories)
        if payment_methods:
            placeholders = ", ".join("?" for _ in payment_methods)
            clauses.append(f"payment_method IN ({placeholders})")
            params.extend(payment_methods)
        if search and search.strip():
            term = f"%{search.strip()}%"
            clauses.append("(LOWER(note) LIKE LOWER(?) OR LOWER(category) LIKE LOWER(?) OR LOWER(payment_method) LIKE LOWER(?))")
            params.extend([term, term, term])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM transactions {where_sql} ORDER BY tx_date DESC, id DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_transaction(row) for row in rows]

    def list_available_months(self) -> list[str]:
        """Return distinct YYYY-MM months present in transactions or budgets, newest first."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT substr(tx_date, 1, 7) AS month FROM transactions
                UNION
                SELECT DISTINCT month FROM budgets
                ORDER BY month DESC
                """
            ).fetchall()
        return [row["month"] for row in rows if row["month"]]

    def count_transactions(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM transactions").fetchone()
            return int(row["cnt"]) if row else 0

    @staticmethod
    def _row_to_transaction(row: sqlite3.Row) -> TransactionRecord:
        return TransactionRecord(
            id=int(row["id"]),
            tx_date=str(row["tx_date"]),
            tx_type=str(row["tx_type"]),
            category=str(row["category"]),
            amount=float(row["amount"]),
            payment_method=str(row["payment_method"]),
            note=str(row["note"]),
            created_at=str(row["created_at"]),
        )

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------
    def upsert_budget(self, month: str, category: str, limit_amount: float | int | str) -> int:
        valid_month = validate_month(month)
        valid_cat = validate_category(category)
        valid_limit = validate_amount(limit_amount, field_name="Budget limit")
        with self._connect() as conn:
            self._ensure_category_exists(conn, valid_cat, "expense")
            conn.execute(
                """
                INSERT INTO budgets (month, category, limit_amount)
                VALUES (?, ?, ?)
                ON CONFLICT(month, category) DO UPDATE SET limit_amount = excluded.limit_amount
                """,
                (valid_month, valid_cat, valid_limit),
            )
            row = conn.execute(
                "SELECT id FROM budgets WHERE month = ? AND category = ?",
                (valid_month, valid_cat),
            ).fetchone()
            return int(row["id"])

    def delete_budget(self, month: str, category: str) -> bool:
        valid_month = validate_month(month)
        valid_cat = validate_category(category)
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM budgets WHERE month = ? AND category = ?",
                (valid_month, valid_cat),
            )
            return cur.rowcount > 0

    def list_budgets(self, month: str | None = None) -> list[BudgetRecord]:
        with self._connect() as conn:
            if month:
                valid_month = validate_month(month)
                rows = conn.execute(
                    "SELECT * FROM budgets WHERE month = ? ORDER BY category ASC",
                    (valid_month,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM budgets ORDER BY month DESC, category ASC"
                ).fetchall()
        return [
            BudgetRecord(
                id=int(row["id"]),
                month=str(row["month"]),
                category=str(row["category"]),
                limit_amount=float(row["limit_amount"]),
            )
            for row in rows
        ]

    def copy_budgets(self, from_month: str, to_month: str) -> int:
        """Copy all budgets from one month to another, updating existing categories."""
        src = validate_month(from_month)
        dst = validate_month(to_month)
        if src == dst:
            raise ValidationError("Source and target months must be different.")
        source_budgets = self.list_budgets(src)
        for item in source_budgets:
            self.upsert_budget(dst, item.category, item.limit_amount)
        return len(source_budgets)

    # ------------------------------------------------------------------
    # Demo Data & Reset
    # ------------------------------------------------------------------
    def clear_all_data(self) -> None:
        """Delete all transactions and budgets while keeping settings & default categories."""
        with self._connect() as conn:
            conn.execute("DELETE FROM transactions")
            conn.execute("DELETE FROM budgets")
            conn.execute("DELETE FROM categories WHERE is_default = 0")

    def seed_demo_data(self, reference_date: date | None = None, reset: bool = False) -> int:
        """Populate realistic BDT sample transactions across the past 4 months plus budgets."""
        if reset:
            self.clear_all_data()

        ref = reference_date or date.today()
        months = _shift_months(ref, 4)  # oldest -> newest (current month)
        sample_rows: list[dict[str, object]] = []

        for idx, (year, month) in enumerate(months):
            max_day = ref.day if idx == len(months) - 1 else 28

            def d(day: int) -> str:
                return date(year, month, min(day, max_day)).isoformat()

            # Income
            sample_rows.append(
                {
                    "tx_date": d(1),
                    "tx_type": "income",
                    "category": "Salary",
                    "amount": 68000,
                    "payment_method": "Bank Transfer",
                    "note": "Monthly software & ops salary",
                }
            )
            if idx % 2 == 0 or idx == len(months) - 1:
                sample_rows.append(
                    {
                        "tx_date": d(14),
                        "tx_type": "income",
                        "category": "Freelance",
                        "amount": 16500 + idx * 1500,
                        "payment_method": "bKash / Nagad / Mobile Wallet",
                        "note": "Client Python automation milestone",
                    }
                )

            # Fixed & recurring expenses
            sample_rows.extend(
                [
                    {
                        "tx_date": d(2),
                        "tx_type": "expense",
                        "category": "Rent & Housing",
                        "amount": 18000,
                        "payment_method": "Bank Transfer",
                        "note": "Apartment rent + service charge",
                    },
                    {
                        "tx_date": d(5),
                        "tx_type": "expense",
                        "category": "Utilities & Internet",
                        "amount": 3650 + (idx * 120),
                        "payment_method": "bKash / Nagad / Mobile Wallet",
                        "note": "DESCO electricity, gas & fiber internet",
                    },
                    {
                        "tx_date": d(6),
                        "tx_type": "expense",
                        "category": "Groceries",
                        "amount": 5400 + (idx * 250),
                        "payment_method": "Cash",
                        "note": "Weekly kitchen market & Shwapno",
                    },
                    {
                        "tx_date": d(10),
                        "tx_type": "expense",
                        "category": "Transport",
                        "amount": 2250 + (idx * 150),
                        "payment_method": "bKash / Nagad / Mobile Wallet",
                        "note": "Metro rail pass, rickshaw & rideshare",
                    },
                    {
                        "tx_date": d(12),
                        "tx_type": "expense",
                        "category": "Dining & Tea",
                        "amount": 1850 + (idx * 300),
                        "payment_method": "Debit / Credit Card",
                        "note": "Coffee & team lunch",
                    },
                ]
            )

            # Only add late-month items if current month has progressed or it's a past month
            if max_day >= 16:
                sample_rows.extend(
                    [
                        {
                            "tx_date": d(16),
                            "tx_type": "expense",
                            "category": "Groceries",
                            "amount": 4200,
                            "payment_method": "Debit / Credit Card",
                            "note": "Rice, oil, vegetables & dairy restock",
                        },
                        {
                            "tx_date": d(18),
                            "tx_type": "expense",
                            "category": "Health & Pharmacy",
                            "amount": 1350,
                            "payment_method": "Cash",
                            "note": "Vitamins & pharmacy essentials",
                        },
                    ]
                )
            if max_day >= 22:
                sample_rows.extend(
                    [
                        {
                            "tx_date": d(20),
                            "tx_type": "expense",
                            "category": "Education",
                            "amount": 2400,
                            "payment_method": "Debit / Credit Card",
                            "note": "Technical books & online course",
                        },
                        {
                            "tx_date": d(22),
                            "tx_type": "expense",
                            "category": "Family & Gifts",
                            "amount": 4500,
                            "payment_method": "bKash / Nagad / Mobile Wallet",
                            "note": "Sent home for parents",
                        },
                        {
                            "tx_date": d(24),
                            "tx_type": "expense",
                            "category": "Entertainment",
                            "amount": 1200 + idx * 200,
                            "payment_method": "bKash / Nagad / Mobile Wallet",
                            "note": "Movie tickets & streaming",
                        },
                    ]
                )

        inserted = self.bulk_add_transactions(sample_rows)

        current_month = f"{ref.year:04d}-{ref.month:02d}"
        sample_budgets = {
            "Rent & Housing": 18500,
            "Groceries": 10000,
            "Dining & Tea": 3000,
            "Transport": 3500,
            "Utilities & Internet": 4500,
            "Health & Pharmacy": 2500,
            "Entertainment": 2000,
        }
        for cat, limit_val in sample_budgets.items():
            self.upsert_budget(current_month, cat, limit_val)

        return inserted


def _shift_months(ref: date, count: int) -> list[tuple[int, int]]:
    """Return `count` (year, month) tuples ending at `ref`'s month, oldest first."""
    total_months = ref.year * 12 + (ref.month - 1)
    result: list[tuple[int, int]] = []
    for offset in range(count - 1, -1, -1):
        m_idx = total_months - offset
        y, m0 = divmod(m_idx, 12)
        result.append((y, m0 + 1))
    return result
