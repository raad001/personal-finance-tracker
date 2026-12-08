"""Pure analytics functions for monthly summaries, category breakdowns, and budgets."""

from __future__ import annotations

import pandas as pd

from finance_tracker.models import BudgetProgress, BudgetRecord, TransactionRecord


def transactions_to_dataframe(transactions: list[TransactionRecord]) -> pd.DataFrame:
    """Convert TransactionRecord list to a normalized pandas DataFrame."""
    columns = ["id", "tx_date", "tx_type", "category", "amount", "payment_method", "note", "created_at"]
    if not transactions:
        return pd.DataFrame(columns=columns)
    df = pd.DataFrame([t.__dict__ for t in transactions], columns=columns)
    df["month"] = df["tx_date"].str.slice(0, 7)
    return df


def compute_kpis(transactions: list[TransactionRecord]) -> dict[str, float | int]:
    """Calculate total income, total expense, net cashflow, and savings rate."""
    income = sum(t.amount for t in transactions if t.tx_type == "income")
    expense = sum(t.amount for t in transactions if t.tx_type == "expense")
    net = income - expense
    savings_rate = (net / income * 100.0) if income > 0 else 0.0
    return {
        "income": round(income, 2),
        "expense": round(expense, 2),
        "net": round(net, 2),
        "savings_rate": round(savings_rate, 1),
        "transaction_count": len(transactions),
    }


def monthly_cashflow_summary(transactions: list[TransactionRecord]) -> pd.DataFrame:
    """Aggregate income, expense, net cashflow, and savings rate by YYYY-MM month."""
    columns = ["month", "income", "expense", "net", "savings_rate"]
    if not transactions:
        return pd.DataFrame(columns=columns)

    df = transactions_to_dataframe(transactions)
    pivoted = (
        df.pivot_table(
            index="month",
            columns="tx_type",
            values="amount",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reset_index()
        .sort_values("month")
    )
    if "income" not in pivoted.columns:
        pivoted["income"] = 0.0
    if "expense" not in pivoted.columns:
        pivoted["expense"] = 0.0

    pivoted["net"] = (pivoted["income"] - pivoted["expense"]).round(2)
    pivoted["savings_rate"] = pivoted.apply(
        lambda row: round((row["net"] / row["income"]) * 100.0, 1) if row["income"] > 0 else 0.0,
        axis=1,
    )
    return pivoted[columns].reset_index(drop=True)


def category_breakdown(transactions: list[TransactionRecord], tx_type: str = "expense") -> pd.DataFrame:
    """Summarize total amount, count, and share percentage per category for a given type."""
    columns = ["category", "amount", "tx_count", "share_pct"]
    filtered = [t for t in transactions if t.tx_type == tx_type]
    if not filtered:
        return pd.DataFrame(columns=columns)

    df = transactions_to_dataframe(filtered)
    grouped = (
        df.groupby("category", as_index=False)
        .agg(amount=("amount", "sum"), tx_count=("id", "count"))
        .sort_values("amount", ascending=False)
        .reset_index(drop=True)
    )
    total = float(grouped["amount"].sum())
    grouped["share_pct"] = ((grouped["amount"] / total) * 100.0).round(1) if total > 0 else 0.0
    grouped["amount"] = grouped["amount"].round(2)
    return grouped[columns]


def daily_spending_series(transactions: list[TransactionRecord], tx_type: str = "expense") -> pd.DataFrame:
    """Return daily totals and cumulative totals sorted by date."""
    columns = ["tx_date", "amount", "cumulative_amount"]
    filtered = [t for t in transactions if t.tx_type == tx_type]
    if not filtered:
        return pd.DataFrame(columns=columns)

    df = transactions_to_dataframe(filtered)
    daily = (
        df.groupby("tx_date", as_index=False)["amount"]
        .sum()
        .sort_values("tx_date")
        .reset_index(drop=True)
    )
    daily["amount"] = daily["amount"].round(2)
    daily["cumulative_amount"] = daily["amount"].cumsum().round(2)
    return daily[columns]


def compute_budget_progress(
    transactions: list[TransactionRecord],
    budgets: list[BudgetRecord],
    month: str,
) -> list[BudgetProgress]:
    """Compare monthly expenses against category budget limits."""
    month_budgets = [b for b in budgets if b.month == month]
    if not month_budgets:
        return []

    spent_by_cat: dict[str, float] = {}
    for tx in transactions:
        if tx.tx_type == "expense" and tx.tx_date.startswith(month):
            spent_by_cat[tx.category] = spent_by_cat.get(tx.category, 0.0) + tx.amount

    progress_list: list[BudgetProgress] = []
    for b in sorted(month_budgets, key=lambda item: item.category):
        spent = round(spent_by_cat.get(b.category, 0.0), 2)
        remaining = round(b.limit_amount - spent, 2)
        pct = round((spent / b.limit_amount) * 100.0, 1) if b.limit_amount > 0 else 0.0
        if spent > b.limit_amount:
            status = "exceeded"
        elif pct >= 80.0:
            status = "warning"
        else:
            status = "on_track"

        progress_list.append(
            BudgetProgress(
                month=month,
                category=b.category,
                limit_amount=round(b.limit_amount, 2),
                spent_amount=spent,
                remaining_amount=remaining,
                utilization_pct=pct,
                status=status,
            )
        )
    return progress_list
