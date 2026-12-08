"""Interactive Plotly chart builders styled for a clean, modern finance UI."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from finance_tracker.config import CATEGORY_COLORS, CURRENCIES, DEFAULT_CURRENCY_CODE
from finance_tracker.models import BudgetProgress


def _currency_prefix(currency_code: str) -> str:
    return CURRENCIES.get(currency_code, CURRENCIES[DEFAULT_CURRENCY_CODE]).symbol


def _apply_base_layout(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=36, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, -apple-system, sans-serif", size=13, color="#0F172A"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(0,0,0,0)",
        ),
        hoverlabel=dict(bgcolor="#0F172A", font_color="#FFFFFF", font_size=12),
    )
    return fig


def build_cashflow_chart(monthly_df: pd.DataFrame, currency_code: str = DEFAULT_CURRENCY_CODE) -> go.Figure:
    """Grouped bar chart of monthly Income vs Expense with a Net Savings line overlay."""
    sym = _currency_prefix(currency_code)
    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            name="Income",
            x=monthly_df["month"],
            y=monthly_df["income"],
            marker_color="#059669",
            marker_cornerradius=6,
            hovertemplate=f"<b>%{{x}}</b><br>Income: {sym}%{{y:,.2f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Expense",
            x=monthly_df["month"],
            y=monthly_df["expense"],
            marker_color="#E11D48",
            marker_cornerradius=6,
            hovertemplate=f"<b>%{{x}}</b><br>Expense: {sym}%{{y:,.2f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            name="Net Cashflow",
            x=monthly_df["month"],
            y=monthly_df["net"],
            mode="lines+markers",
            line=dict(color="#0F766E", width=3),
            marker=dict(size=8, color="#0F766E", line=dict(width=2, color="#FFFFFF")),
            hovertemplate=f"<b>%{{x}}</b><br>Net: {sym}%{{y:,.2f}}<extra></extra>",
        )
    )

    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="", showgrid=False, type="category")
    fig.update_yaxes(
        title_text="",
        tickprefix=sym,
        gridcolor="rgba(148, 163, 184, 0.2)",
        zerolinecolor="rgba(148, 163, 184, 0.4)",
    )
    return _apply_base_layout(fig, height=370)


def build_category_donut_chart(
    cat_df: pd.DataFrame,
    currency_code: str = DEFAULT_CURRENCY_CODE,
    center_label: str = "Total",
) -> go.Figure:
    """Donut chart showing spending or income distribution across categories."""
    sym = _currency_prefix(currency_code)
    total = float(cat_df["amount"].sum()) if not cat_df.empty else 0.0
    colors = [CATEGORY_COLORS[i % len(CATEGORY_COLORS)] for i in range(len(cat_df))]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=cat_df["category"],
                values=cat_df["amount"],
                hole=0.62,
                marker=dict(colors=colors, line=dict(color="#FFFFFF", width=2)),
                textinfo="percent",
                textposition="inside",
                hovertemplate=(
                    f"<b>%{{label}}</b><br>{sym}%{{value:,.2f}} (%{{percent}})<extra></extra>"
                ),
            )
        ]
    )
    fig.add_annotation(
        text=f"<span style='font-size:12px;color:#64748B'>{center_label}</span><br>"
        f"<b style='font-size:16px;color:#0F172A'>{sym}{total:,.0f}</b>",
        x=0.5,
        y=0.5,
        showarrow=False,
    )
    _apply_base_layout(fig, height=370)
    fig.update_layout(
        legend=dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=1.02),
        margin=dict(l=8, r=8, t=24, b=8),
    )
    return fig


def build_budget_comparison_chart(
    progress_items: list[BudgetProgress],
    currency_code: str = DEFAULT_CURRENCY_CODE,
) -> go.Figure:
    """Horizontal bar chart comparing actual spending vs monthly budget limits."""
    sym = _currency_prefix(currency_code)
    items = list(reversed(progress_items))
    categories = [item.category for item in items]
    spent = [item.spent_amount for item in items]
    limits = [item.limit_amount for item in items]
    status_colors = {
        "on_track": "#0F766E",
        "warning": "#D97706",
        "exceeded": "#E11D48",
    }
    colors = [status_colors.get(item.status, "#0F766E") for item in items]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Budget Limit",
            y=categories,
            x=limits,
            orientation="h",
            marker=dict(color="rgba(148, 163, 184, 0.28)", cornerradius=6),
            hovertemplate=f"<b>%{{y}}</b><br>Budget: {sym}%{{x:,.2f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Actual Spent",
            y=categories,
            x=spent,
            orientation="h",
            marker=dict(color=colors, cornerradius=6),
            hovertemplate=f"<b>%{{y}}</b><br>Spent: {sym}%{{x:,.2f}}<extra></extra>",
        )
    )

    fig.update_layout(barmode="overlay")
    fig.update_xaxes(tickprefix=sym, gridcolor="rgba(148, 163, 184, 0.2)")
    fig.update_yaxes(showgrid=False)
    height = max(280, 56 * len(items) + 80)
    return _apply_base_layout(fig, height=height)


def build_daily_trend_chart(daily_df: pd.DataFrame, currency_code: str = DEFAULT_CURRENCY_CODE) -> go.Figure:
    """Area chart showing daily spending over the selected period."""
    sym = _currency_prefix(currency_code)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            name="Daily Expense",
            x=daily_df["tx_date"],
            y=daily_df["amount"],
            mode="lines+markers",
            fill="tozeroy",
            fillcolor="rgba(15, 118, 110, 0.12)",
            line=dict(color="#0F766E", width=2.5),
            marker=dict(size=6, color="#0F766E"),
            hovertemplate=f"<b>%{{x}}</b><br>Spent: {sym}%{{y:,.2f}}<extra></extra>",
        )
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(tickprefix=sym, gridcolor="rgba(148, 163, 184, 0.2)")
    return _apply_base_layout(fig, height=320)
