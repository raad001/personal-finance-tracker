"""Unit tests for analytics, monthly summaries, and budget progress."""

from finance_tracker.analytics import (
    category_breakdown,
    compute_budget_progress,
    compute_kpis,
    daily_spending_series,
    monthly_cashflow_summary,
)
from finance_tracker.models import BudgetRecord, TransactionRecord


def _sample_transactions() -> list[TransactionRecord]:
    return [
        TransactionRecord(1, "2026-11-01", "income", "Salary", 60000.0, "Bank Transfer", "", ""),
        TransactionRecord(2, "2026-11-05", "expense", "Rent & Housing", 18000.0, "Bank Transfer", "", ""),
        TransactionRecord(3, "2026-12-01", "income", "Salary", 60000.0, "Bank Transfer", "", ""),
        TransactionRecord(4, "2026-12-03", "expense", "Groceries", 8500.0, "Cash", "", ""),
        TransactionRecord(5, "2026-12-04", "expense", "Dining & Tea", 3500.0, "Cash", "", ""),
    ]


def test_compute_kpis_and_monthly_summary() -> None:
    txs = _sample_transactions()
    kpis = compute_kpis(txs)
    assert kpis["income"] == 120000.0
    assert kpis["expense"] == 30000.0
    assert kpis["net"] == 90000.0
    assert kpis["savings_rate"] == 75.0

    monthly = monthly_cashflow_summary(txs)
    assert list(monthly["month"]) == ["2026-11", "2026-12"]
    assert list(monthly["net"]) == [42000.0, 48000.0]


def test_category_breakdown_and_daily_series() -> None:
    txs = _sample_transactions()
    cats = category_breakdown(txs, tx_type="expense")
    assert cats.iloc[0]["category"] == "Rent & Housing"
    assert cats.iloc[0]["share_pct"] == 60.0

    daily = daily_spending_series(txs, tx_type="expense")
    assert list(daily["tx_date"]) == ["2026-11-05", "2026-12-03", "2026-12-04"]
    assert float(daily["cumulative_amount"].iloc[-1]) == 30000.0


def test_compute_budget_progress_statuses() -> None:
    txs = _sample_transactions()
    budgets = [
        BudgetRecord(1, "2026-12", "Groceries", 10000.0),      # 85% -> warning
        BudgetRecord(2, "2026-12", "Dining & Tea", 3000.0),    # 116.7% -> exceeded
        BudgetRecord(3, "2026-12", "Transport", 2000.0),       # 0% -> on_track
    ]
    progress = compute_budget_progress(txs, budgets, "2026-12")
    by_cat = {p.category: p for p in progress}

    assert by_cat["Groceries"].status == "warning"
    assert by_cat["Dining & Tea"].status == "exceeded"
    assert by_cat["Dining & Tea"].remaining_amount == -500.0
    assert by_cat["Transport"].status == "on_track"
