"""Tests for Plotly chart builders and app module integrity."""

from pathlib import Path
import py_compile

from finance_tracker.analytics import (
    category_breakdown,
    compute_budget_progress,
    daily_spending_series,
    monthly_cashflow_summary,
)
from finance_tracker.charts import (
    build_budget_comparison_chart,
    build_category_donut_chart,
    build_cashflow_chart,
    build_daily_trend_chart,
)
from finance_tracker.config import format_money
from finance_tracker.database import FinanceDB


def test_plotly_charts_build_from_demo_data(tmp_path: Path) -> None:
    db = FinanceDB(tmp_path / "charts.db")
    db.seed_demo_data(reset=True)
    txs = db.list_transactions()
    months = db.list_available_months()
    budgets = db.list_budgets(month=months[0])

    monthly_df = monthly_cashflow_summary(txs)
    cat_df = category_breakdown(txs, tx_type="expense")
    daily_df = daily_spending_series(txs, tx_type="expense")
    progress = compute_budget_progress(txs, budgets, months[0])

    fig_cashflow = build_cashflow_chart(monthly_df, "BDT")
    fig_donut = build_category_donut_chart(cat_df, "BDT")
    fig_daily = build_daily_trend_chart(daily_df, "BDT")
    fig_budget = build_budget_comparison_chart(progress, "BDT")

    assert len(fig_cashflow.data) == 3
    assert len(fig_donut.data) == 1
    assert len(fig_daily.data) == 1
    assert len(fig_budget.data) == 2
    assert fig_cashflow.layout.yaxis.tickprefix == "৳"


def test_format_money_currencies() -> None:
    assert format_money(12500, "BDT") == "৳12,500.00"
    assert format_money(-500.5, "BDT") == "-৳500.50"
    assert format_money(250, "USD", signed=True) == "+$250.00"
    assert format_money(1000, "JPY") == "¥1,000"


def test_app_entrypoint_compiles_cleanly() -> None:
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    py_compile.compile(str(app_path), doraise=True)
