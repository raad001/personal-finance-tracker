"""Typed data models for transactions, budgets, and analytics summaries."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TransactionRecord:
    """Represents a stored income or expense transaction."""

    id: int
    tx_date: str
    tx_type: str
    category: str
    amount: float
    payment_method: str
    note: str
    created_at: str


@dataclass(frozen=True)
class BudgetRecord:
    """Represents a monthly spending limit for a category."""

    id: int
    month: str
    category: str
    limit_amount: float


@dataclass(frozen=True)
class BudgetProgress:
    """Computed spending progress against a monthly category budget."""

    month: str
    category: str
    limit_amount: float
    spent_amount: float
    remaining_amount: float
    utilization_pct: float
    status: str  # "on_track", "warning", "exceeded"
