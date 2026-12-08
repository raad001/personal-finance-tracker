# 💸 TakaTrack — Personal Finance Tracker

A beginner-friendly, **100% local**, privacy-first personal finance tracker built with **Python**, **Streamlit**, **SQLite**, and **Plotly**.

No bank logins, no cloud accounts, and no external APIs—your financial data stays in a local SQLite file (`data/finance.db`) on your machine.

---

## ✨ Features

- **BDT (`৳`) Default Currency (Configurable)**: Formatted for Bangladeshi Taka out of the box, with instant switching to `USD ($)`, `EUR (€)`, `GBP (£)`, `INR (₹)`, or `JPY (¥)`.
- **Income & Expense Ledger**: Add, edit, delete, and search transactions with categories, payment methods (Cash, bKash/Nagad, Bank Transfer, Card), and notes.
- **Interactive Plotly Dashboard**:
  - KPI summary cards (Total Income, Total Expenses, Net Cashflow, Savings Rate)
  - Monthly Income vs. Expense + Net Cashflow trend chart
  - Spending by Category donut chart
  - Daily Expense area trend & Monthly Summary table
- **Monthly Category Budgets**: Set category spending limits per month, copy budgets between months, and see live progress bars with **On Track**, **Near Limit (`>= 80%`)**, and **Over Budget (`> 100%`)** alerts.
- **CSV Import & Export**: Export filtered views or your entire ledger to CSV, download a starter CSV template, and import CSV files with row-by-row validation previews.
- **Sensible Empty States & Demo Data**: Clean onboarding screen with a one-click **Load Sample BDT Data** button so you can explore charts immediately.

---

## Quick Start for First-Time Users

New to **TakaTrack**? You don't need an account or complex setup to start—follow these steps to get comfortable in a few minutes:

1. **Choose Your Currency and Month**
   - Confirm your currency (**BDT** is ready out of the box) and select the month you want to track.
2. **Add a Few Starter Transactions**
   - Log 3–5 recent everyday expenses or income items first—choose the type (`expense` or `income`), pick a category, enter the amount, and save.
   - Review the list to see how entries appear and where to manage them.
3. **Set Budgets for Your Top Categories**
   - Open the **Budgets** tab and set monthly limits for 2–3 key expense categories to start.
   - Moving into a new month? Use the budget copy feature to carry over last month's limits instead of starting from scratch.
4. **Check Budget Utilization Regularly**
   - View the comparison chart and per-category progress bars to see how much you've spent, what percentage of your limit is used, and how much remains.
5. **Keep a Lightweight Routine**
   - Log transactions every couple of days and check **Budget Utilization** once or twice a week, then adjust next month's limits based on what actually happened.

## 🚀 Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/personal-finance-tracker.git
cd personal-finance-tracker
```

### 2. Create a virtual environment & install dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Run the web app

```bash
streamlit run app.py
```

Streamlit will open the app locally in your browser (usually `http://localhost:8501`).

---

## 🧪 Run the Test Suite

```bash
pytest -v
```

---

## 🧱 Architecture

The codebase separates UI rendering from storage, validation, analytics, and charting so beginners can read or modify any layer independently:

```text
personal-finance-tracker/
├── app.py                        # Streamlit UI (tabs, sidebar filters, forms, empty states)
├── .streamlit/config.toml        # Light theme & typography config
├── finance_tracker/
│   ├── config.py                 # Currencies (BDT default), categories, money formatter
│   ├── models.py                 # Typed dataclasses (TransactionRecord, BudgetRecord, BudgetProgress)
│   ├── validation.py             # Strict input/CSV validators & ValidationError
│   ├── database.py               # SQLite CRUD, schema setup, settings, & BDT sample data seeder
│   ├── analytics.py              # Pure pandas/Python aggregations & budget utilization logic
│   ├── csv_utils.py              # CSV export, template builder, & validated CSV parser
│   └── charts.py                 # Plotly Express / Graph Objects chart builders
├── tests/
│   ├── test_validation.py        # Input validation unit tests
│   ├── test_database.py          # SQLite CRUD, filtering, budgets & demo data tests
│   ├── test_analytics.py         # KPI, monthly cashflow & budget alert tests
│   ├── test_charts.py            # Plotly chart builder, formatting & app compile tests
│   └── test_csv_utils.py         # CSV export/import round-trip & error reporting tests
├── requirements.txt
└── .gitignore                    # Keeps data/*.db and .venv out of Git
```

### Data Flow
1. **UI (`app.py`)** captures user actions (forms, filters, CSV uploads) and passes inputs to `FinanceDB` or `csv_utils`.
2. **Validation (`validation.py`)** normalizes dates (`YYYY-MM-DD`), amounts (`> 0`, 2 decimals), categories, and currency codes, raising `ValidationError` with human-readable messages on invalid input.
3. **Persistence (`database.py`)** stores transactions, categories, budgets, and preferences in `data/finance.db` (SQLite).
4. **Analytics & Charts (`analytics.py`, `charts.py`)** transform `TransactionRecord` lists into DataFrames and interactive Plotly figures.

---

## 🛠️ How to Extend This Project

Here are beginner-friendly ideas you can add next:

1. **Add a New Currency**: Add an entry to `CURRENCIES` in `finance_tracker/config.py` (for example `"CAD": CurrencySpec("CAD", "CA$", "Canadian Dollar")`).
2. **Add Recurring Transactions**: Create a `recurring_rules` table in `finance_tracker/database.py` (e.g., monthly rent or salary) and a helper button on the Transactions tab to auto-post due entries.
3. **Savings Goals Tracker**: Add a `goals` table (`name`, `target_amount`, `saved_amount`, `target_date`) and render progress cards alongside Budgets.
4. **Payment Method Breakdown Chart**: Reuse `category_breakdown()` logic in `finance_tracker/analytics.py` grouped by `payment_method` to visualize Cash vs. bKash/Nagad vs. Card spending.

---

## 🔒 Privacy & GitHub Publishing Notes

- `.gitignore` automatically excludes `data/`, `*.db`, and `.venv/` so your personal transactions are **never** accidentally pushed to GitHub.
- No external network calls, telemetry, or bank credentials are used anywhere in the code.
