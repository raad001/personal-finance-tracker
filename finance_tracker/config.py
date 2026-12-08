"""Application configuration, defaults, and supported currencies."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

APP_TITLE = "TakaTrack — Personal Finance Tracker"
APP_SUBTITLE = "Local-first personal budgeting & cashflow tracker"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "finance.db"


@dataclass(frozen=True)
class CurrencySpec:
    """Formatting metadata for a supported currency."""

    code: str
    symbol: str
    name: str
    decimals: int = 2


CURRENCIES: dict[str, CurrencySpec] = {
    "BDT": CurrencySpec(code="BDT", symbol="৳", name="Bangladeshi Taka", decimals=2),
    "USD": CurrencySpec(code="USD", symbol="$", name="US Dollar", decimals=2),
    "EUR": CurrencySpec(code="EUR", symbol="€", name="Euro", decimals=2),
    "GBP": CurrencySpec(code="GBP", symbol="£", name="British Pound", decimals=2),
    "INR": CurrencySpec(code="INR", symbol="₹", name="Indian Rupee", decimals=2),
    "JPY": CurrencySpec(code="JPY", symbol="¥", name="Japanese Yen", decimals=0),
}

DEFAULT_CURRENCY_CODE = "BDT"

TRANSACTION_TYPES = ("expense", "income")

DEFAULT_CATEGORIES: dict[str, list[str]] = {
    "expense": [
        "Rent & Housing",
        "Groceries",
        "Dining & Tea",
        "Transport",
        "Utilities & Internet",
        "Health & Pharmacy",
        "Shopping",
        "Education",
        "Entertainment",
        "Family & Gifts",
        "Other Expense",
    ],
    "income": [
        "Salary",
        "Freelance",
        "Business",
        "Investments",
        "Gift / Bonus",
        "Other Income",
    ],
}

PAYMENT_METHODS = [
    "Cash",
    "bKash / Nagad / Mobile Wallet",
    "Bank Transfer",
    "Debit / Credit Card",
    "Other",
]

CATEGORY_COLORS = [
    "#0F766E",
    "#0284C7",
    "#D97706",
    "#E11D48",
    "#7C3AED",
    "#059669",
    "#EA580C",
    "#4F46E5",
    "#0891B2",
    "#BE185D",
    "#64748B",
]


def format_money(amount: float, currency_code: str = DEFAULT_CURRENCY_CODE, signed: bool = False) -> str:
    """Format a numeric amount using the configured currency symbol."""
    spec = CURRENCIES.get(currency_code, CURRENCIES[DEFAULT_CURRENCY_CODE])
    abs_val = abs(amount)
    formatted = f"{abs_val:,.{spec.decimals}f}"
    if amount < 0:
        return f"-{spec.symbol}{formatted}"
    if signed and amount > 0:
        return f"+{spec.symbol}{formatted}"
    return f"{spec.symbol}{formatted}"
