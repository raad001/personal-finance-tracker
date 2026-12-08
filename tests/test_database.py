"""Integration tests for SQLite persistence layer."""

from datetime import date
from pathlib import Path
import pytest

from finance_tracker.database import FinanceDB
from finance_tracker.validation import ValidationError


def test_default_currency_is_bdt_and_configurable(tmp_path: Path) -> None:
    db = FinanceDB(tmp_path / "test.db")
    assert db.get_currency() == "BDT"

    assert db.set_currency("USD") == "USD"
    assert db.get_currency() == "USD"


def test_transaction_crud_and_filters(tmp_path: Path) -> None:
    db = FinanceDB(tmp_path / "test.db")
    tx1 = db.add_transaction("2026-12-01", "income", "Salary", 65000, "Bank Transfer", "Dec salary")
    tx2 = db.add_transaction("2026-12-03", "expense", "Groceries", 2400, "Cash", "Shwapno market")
    tx3 = db.add_transaction("2026-11-28", "expense", "Transport", 450, "bKash / Nagad / Mobile Wallet", "Metro rail")

    assert db.count_transactions() == 3
    fetched = db.get_transaction(tx2)
    assert fetched is not None
    assert fetched.amount == 2400.0
    assert fetched.category == "Groceries"

    assert db.update_transaction(tx2, "2026-12-04", "expense", "Groceries", 2600, "Cash", "Updated note")
    assert db.get_transaction(tx2).amount == 2600.0  # type: ignore[union-attr]

    dec_only = db.list_transactions(month="2026-12")
    assert {t.id for t in dec_only} == {tx1, tx2}

    search_hits = db.list_transactions(search="metro")
    assert [t.id for t in search_hits] == [tx3]

    assert db.delete_transaction(tx3) is True
    assert db.count_transactions() == 2


def test_budgets_and_copy_budgets(tmp_path: Path) -> None:
    db = FinanceDB(tmp_path / "test.db")
    db.upsert_budget("2026-11", "Groceries", 9000)
    db.upsert_budget("2026-11", "Transport", 3000)

    nov_budgets = db.list_budgets("2026-11")
    assert len(nov_budgets) == 2

    copied = db.copy_budgets("2026-11", "2026-12")
    assert copied == 2
    assert len(db.list_budgets("2026-12")) == 2

    assert db.delete_budget("2026-12", "Transport") is True
    assert len(db.list_budgets("2026-12")) == 1


def test_custom_categories_and_demo_seed(tmp_path: Path) -> None:
    db = FinanceDB(tmp_path / "test.db")
    assert db.add_category("Pet Care", "expense") == "Pet Care"
    assert "Pet Care" in db.get_categories("expense")

    with pytest.raises(ValidationError):
        db.add_category("pet care", "expense")

    added = db.seed_demo_data(reference_date=date(2026, 12, 8), reset=True)
    assert added > 0
    assert db.count_transactions() == added
    assert len(db.list_budgets("2026-12")) > 0

    db.clear_all_data()
    assert db.count_transactions() == 0
    assert db.list_budgets() == []
