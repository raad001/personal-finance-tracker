"""TakaTrack — Beginner-friendly, local-first personal finance tracker built with Streamlit."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from finance_tracker.analytics import (
    category_breakdown,
    compute_budget_progress,
    compute_kpis,
    daily_spending_series,
    monthly_cashflow_summary,
)
from finance_tracker.charts import (
    build_budget_comparison_chart,
    build_category_donut_chart,
    build_cashflow_chart,
    build_daily_trend_chart,
)
from finance_tracker.config import (
    APP_SUBTITLE,
    APP_TITLE,
    CURRENCIES,
    DEFAULT_DB_PATH,
    PAYMENT_METHODS,
    format_money,
)
from finance_tracker.csv_utils import (
    export_transactions_csv,
    generate_csv_template,
    parse_transactions_csv,
)
from finance_tracker.database import FinanceDB
from finance_tracker.models import TransactionRecord
from finance_tracker.validation import ValidationError

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="💸",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_custom_styles() -> None:
    """Apply clean, modern styling on top of Streamlit defaults."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
        }
        .hero-banner {
            background: linear-gradient(135deg, #0F766E 0%, #115E59 60%, #134E4A 100%);
            color: #FFFFFF;
            padding: 1.25rem 1.5rem;
            border-radius: 14px;
            margin-bottom: 1.25rem;
            box-shadow: 0 6px 20px rgba(15, 118, 110, 0.16);
        }
        .hero-banner h1 {
            margin: 0;
            font-size: 1.6rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: #FFFFFF;
        }
        .hero-banner p {
            margin: 0.3rem 0 0 0;
            opacity: 0.9;
            font-size: 0.95rem;
            color: #E2E8F0;
        }
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1rem 1.15rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        .kpi-label {
            font-size: 0.8rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
            margin-bottom: 0.35rem;
        }
        .kpi-value {
            font-size: 1.5rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.82rem;
            color: #64748B;
            margin-top: 0.25rem;
        }
        .empty-card {
            background: #FFFFFF;
            border: 1px dashed #CBD5E1;
            border-radius: 14px;
            padding: 2rem 1.5rem;
            text-align: center;
            margin: 1rem 0;
        }
        .status-pill {
            display: inline-block;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
        }
        .pill-ok { background: #DCFCE7; color: #166534; }
        .pill-warn { background: #FEF3C7; color: #92400E; }
        .pill-over { background: #FFE4E6; color: #9F1239; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_db() -> FinanceDB:
    """Return a cached FinanceDB instance for the local SQLite database."""
    if "db_path" not in st.session_state:
        st.session_state["db_path"] = str(DEFAULT_DB_PATH)
    return FinanceDB(st.session_state["db_path"])


def render_kpi_card(label: str, value: str, subtitle: str, accent_color: str = "#0F172A") -> None:
    """Render a clean KPI card."""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value" style="color: {accent_color};">{value}</div>
            <div class="kpi-sub">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(db: FinanceDB) -> tuple[str, dict[str, object]]:
    """Render sidebar settings, filters, and local data management controls."""
    with st.sidebar:
        st.markdown("### ⚙️ Preferences")
        current_currency = db.get_currency()
        currency_codes = list(CURRENCIES.keys())
        selected_currency = st.selectbox(
            "Display Currency",
            options=currency_codes,
            index=currency_codes.index(current_currency),
            format_func=lambda code: f"{CURRENCIES[code].symbol} {code} — {CURRENCIES[code].name}",
        )
        if selected_currency != current_currency:
            db.set_currency(selected_currency)
            st.rerun()

        st.divider()
        st.markdown("### 🔍 Filters")
        available_months = db.list_available_months()
        today_month = date.today().strftime("%Y-%m")
        if today_month not in available_months:
            available_months = [today_month] + available_months

        scope_mode = st.radio(
            "Time Range",
            options=["Single Month", "All Time", "Custom Dates"],
            index=1 if len(available_months) > 1 else 0,
            horizontal=True,
        )

        selected_month: str | None = None
        start_date: date | None = None
        end_date: date | None = None

        if scope_mode == "Single Month":
            selected_month = st.selectbox("Month", options=available_months, index=0)
        elif scope_mode == "Custom Dates":
            col_a, col_b = st.columns(2)
            with col_a:
                start_date = st.date_input("From", value=date.today().replace(day=1))
            with col_b:
                end_date = st.date_input("To", value=date.today())

        tx_type_filter = st.selectbox(
            "Transaction Type",
            options=["all", "expense", "income"],
            format_func=lambda v: {"all": "All Types", "expense": "Expenses Only", "income": "Income Only"}[v],
        )

        all_categories = db.get_categories(None if tx_type_filter == "all" else tx_type_filter)
        selected_categories = st.multiselect("Categories", options=all_categories, default=[])

        selected_methods = st.multiselect("Payment Methods", options=PAYMENT_METHODS, default=[])
        search_text = st.text_input("Search Notes / Category", placeholder="e.g. groceries, bKash, salary")

        st.divider()
        st.markdown("### 🧪 Sample Data & Storage")
        st.caption("All data stays 100% local in `data/finance.db`. No bank logins or cloud sync.")

        col_seed, col_clear = st.columns(2)
        with col_seed:
            if st.button("Load Demo", use_container_width=True, help="Add realistic BDT sample transactions"):
                added = db.seed_demo_data(reset=False)
                st.toast(f"Added {added} sample transactions and monthly budgets!", icon="✅")
                st.rerun()
        with col_clear:
            confirm_clear = st.checkbox("Confirm reset", value=False)
            if st.button(
                "Clear Data",
                use_container_width=True,
                disabled=not confirm_clear,
                type="secondary",
                help="Check 'Confirm reset' first to delete all transactions and budgets",
            ):
                db.clear_all_data()
                st.toast("Cleared all transactions and budgets.", icon="🗑️")
                st.rerun()

    filters: dict[str, object] = {
        "scope_mode": scope_mode,
        "month": selected_month,
        "start_date": start_date,
        "end_date": end_date,
        "tx_type": tx_type_filter,
        "categories": selected_categories,
        "payment_methods": selected_methods,
        "search": search_text,
    }
    return selected_currency, filters


def render_overview_tab(
    db: FinanceDB,
    filtered_txs: list[TransactionRecord],
    total_tx_count: int,
    currency_code: str,
    filters: dict[str, object],
) -> None:
    """Render KPI cards, interactive Plotly charts, and monthly summary table."""
    if total_tx_count == 0:
        st.markdown(
            """
            <div class="empty-card">
                <h3>Welcome to TakaTrack 👋</h3>
                <p style="color:#475569; max-width:560px; margin:0.5rem auto 1rem auto;">
                    Your local ledger is currently empty. Add your first income or expense in the
                    <b>Transactions</b> tab, import a CSV file, or load realistic BDT sample data to explore the dashboard.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("✨ Load Sample BDT Data", type="primary", use_container_width=True):
                added = db.seed_demo_data(reset=True)
                st.toast(f"Loaded {added} sample transactions!", icon="🎉")
                st.rerun()
        return

    if not filtered_txs:
        st.info("No transactions match your current sidebar filters. Try clearing a category filter or switching to 'All Time'.")
        return

    kpis = compute_kpis(filtered_txs)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_kpi_card(
            "Total Income",
            format_money(float(kpis["income"]), currency_code),
            f"{sum(1 for t in filtered_txs if t.tx_type == 'income')} income entries",
            accent_color="#059669",
        )
    with col2:
        render_kpi_card(
            "Total Expenses",
            format_money(float(kpis["expense"]), currency_code),
            f"{sum(1 for t in filtered_txs if t.tx_type == 'expense')} expense entries",
            accent_color="#E11D48",
        )
    with col3:
        net_val = float(kpis["net"])
        render_kpi_card(
            "Net Cashflow",
            format_money(net_val, currency_code, signed=True),
            "Surplus" if net_val >= 0 else "Deficit",
            accent_color="#0F766E" if net_val >= 0 else "#E11D48",
        )
    with col4:
        rate = float(kpis["savings_rate"])
        render_kpi_card(
            "Savings Rate",
            f"{rate:.1f}%",
            f"{kpis['transaction_count']} matching transactions",
            accent_color="#0F766E" if rate >= 20 else "#D97706" if rate >= 0 else "#E11D48",
        )

    st.markdown("")
    monthly_df = monthly_cashflow_summary(filtered_txs)
    expense_cat_df = category_breakdown(filtered_txs, tx_type="expense")

    left_col, right_col = st.columns([1.35, 1])
    with left_col:
        st.subheader("Monthly Cashflow")
        if monthly_df.empty:
            st.caption("Not enough data for monthly comparison yet.")
        else:
            st.plotly_chart(build_cashflow_chart(monthly_df, currency_code), use_container_width=True)

    with right_col:
        st.subheader("Spending by Category")
        if expense_cat_df.empty:
            st.info("No expense transactions in the current view.")
        else:
            st.plotly_chart(
                build_category_donut_chart(expense_cat_df, currency_code, center_label="Expenses"),
                use_container_width=True,
            )

    daily_df = daily_spending_series(filtered_txs, tx_type="expense")
    col_trend, col_table = st.columns([1.15, 1])
    with col_trend:
        st.subheader("Daily Expense Trend")
        if daily_df.empty:
            st.info("No expense dates to plot.")
        else:
            st.plotly_chart(build_daily_trend_chart(daily_df, currency_code), use_container_width=True)

    with col_table:
        st.subheader("Monthly Summary")
        if monthly_df.empty:
            st.caption("No monthly summary available.")
        else:
            display_monthly = monthly_df.copy()
            display_monthly["Income"] = display_monthly["income"].map(lambda v: format_money(v, currency_code))
            display_monthly["Expense"] = display_monthly["expense"].map(lambda v: format_money(v, currency_code))
            display_monthly["Net"] = display_monthly["net"].map(
                lambda v: format_money(v, currency_code, signed=True)
            )
            display_monthly["Savings %"] = display_monthly["savings_rate"].map(lambda v: f"{v:.1f}%")
            st.dataframe(
                display_monthly[["month", "Income", "Expense", "Net", "Savings %"]].rename(
                    columns={"month": "Month"}
                ),
                use_container_width=True,
                hide_index=True,
            )

    # Budget spotlight for active month if budgets exist
    active_month = str(filters.get("month") or (monthly_df["month"].iloc[-1] if not monthly_df.empty else date.today().strftime("%Y-%m")))
    all_month_txs = db.list_transactions(month=active_month)
    month_budgets = db.list_budgets(month=active_month)
    progress = compute_budget_progress(all_month_txs, month_budgets, active_month)
    if progress:
        st.subheader(f"Budget Watch ({active_month})")
        alerts = [p for p in progress if p.status in ("warning", "exceeded")]
        if alerts:
            for item in alerts:
                if item.status == "exceeded":
                    st.error(
                        f"**{item.category}** exceeded budget: spent {format_money(item.spent_amount, currency_code)} "
                        f"of {format_money(item.limit_amount, currency_code)} ({item.utilization_pct:.1f}%)."
                    )
                else:
                    st.warning(
                        f"**{item.category}** is near limit: spent {format_money(item.spent_amount, currency_code)} "
                        f"of {format_money(item.limit_amount, currency_code)} ({item.utilization_pct:.1f}%)."
                    )
        st.plotly_chart(build_budget_comparison_chart(progress, currency_code), use_container_width=True)


def render_transactions_tab(
    db: FinanceDB,
    filtered_txs: list[TransactionRecord],
    currency_code: str,
) -> None:
    """Render transaction creation form, ledger table, and edit/delete controls."""
    st.subheader("Add New Transaction")
    with st.container(border=True):
        c1, c2, c3 = st.columns([1, 1, 1.3])
        with c1:
            tx_type = st.radio("Type", options=["expense", "income"], horizontal=True, key="add_tx_type")
        with c2:
            tx_date = st.date_input("Date", value=date.today(), key="add_tx_date")
        with c3:
            categories = db.get_categories(tx_type)
            category_choice = st.selectbox(
                "Category",
                options=categories + ["+ Custom category..."],
                key="add_tx_category",
            )

        custom_category = ""
        if category_choice == "+ Custom category...":
            custom_category = st.text_input("New Category Name", placeholder="e.g. Side Hustle, Pet Care")

        c4, c5, c6 = st.columns([1, 1.1, 1.6])
        with c4:
            amount_str = st.text_input(
                f"Amount ({CURRENCIES[currency_code].symbol})",
                placeholder="e.g. 1250",
                key="add_tx_amount",
            )
        with c5:
            payment_method = st.selectbox("Payment Method", options=PAYMENT_METHODS, key="add_tx_method")
        with c6:
            note = st.text_input("Note (optional)", placeholder="Short description", key="add_tx_note")

        if st.button("Save Transaction", type="primary"):
            chosen_category = custom_category if category_choice == "+ Custom category..." else category_choice
            try:
                new_id = db.add_transaction(
                    tx_date=tx_date,
                    tx_type=tx_type,
                    category=chosen_category,
                    amount=amount_str,
                    payment_method=payment_method,
                    note=note,
                )
                st.success(f"Saved transaction #{new_id} ({chosen_category}).")
                st.rerun()
            except ValidationError as exc:
                st.error(str(exc))

    st.markdown("")
    st.subheader("Transaction Ledger")
    if not filtered_txs:
        st.info("No transactions to display. Add one above or adjust your filters in the sidebar.")
        return

    rows = [
        {
            "ID": tx.id,
            "Date": tx.tx_date,
            "Type": tx.tx_type.title(),
            "Category": tx.category,
            "Amount": format_money(tx.amount if tx.tx_type == "income" else -tx.amount, currency_code, signed=True),
            "Method": tx.payment_method,
            "Note": tx.note,
        }
        for tx in filtered_txs
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with st.expander("✏️ Edit or Delete a Transaction"):
        tx_lookup = {
            tx.id: f"#{tx.id} | {tx.tx_date} | {tx.tx_type.title()} | {tx.category} | {format_money(tx.amount, currency_code)}"
            for tx in filtered_txs
        }
        selected_id = st.selectbox(
            "Choose transaction",
            options=list(tx_lookup.keys()),
            format_func=lambda tid: tx_lookup[tid],
        )
        target = next(tx for tx in filtered_txs if tx.id == selected_id)

        ec1, ec2, ec3 = st.columns(3)
        with ec1:
            edit_date = st.date_input("Date", value=date.fromisoformat(target.tx_date), key=f"edit_date_{target.id}")
        with ec2:
            edit_type = st.selectbox(
                "Type",
                options=["expense", "income"],
                index=0 if target.tx_type == "expense" else 1,
                key=f"edit_type_{target.id}",
            )
        with ec3:
            edit_cats = db.get_categories(edit_type)
            if target.category not in edit_cats:
                edit_cats = [target.category] + edit_cats
            edit_cat = st.selectbox(
                "Category",
                options=edit_cats,
                index=edit_cats.index(target.category),
                key=f"edit_cat_{target.id}",
            )

        ec4, ec5, ec6 = st.columns([1, 1.1, 1.5])
        with ec4:
            edit_amount = st.text_input("Amount", value=f"{target.amount:.2f}", key=f"edit_amt_{target.id}")
        with ec5:
            methods = PAYMENT_METHODS if target.payment_method in PAYMENT_METHODS else [target.payment_method] + PAYMENT_METHODS
            edit_method = st.selectbox(
                "Payment Method",
                options=methods,
                index=methods.index(target.payment_method),
                key=f"edit_method_{target.id}",
            )
        with ec6:
            edit_note = st.text_input("Note", value=target.note, key=f"edit_note_{target.id}")

        btn_save, btn_del = st.columns([1, 1])
        with btn_save:
            if st.button("Update Transaction", type="primary", use_container_width=True, key=f"upd_{target.id}"):
                try:
                    db.update_transaction(
                        tx_id=target.id,
                        tx_date=edit_date,
                        tx_type=edit_type,
                        category=edit_cat,
                        amount=edit_amount,
                        payment_method=edit_method,
                        note=edit_note,
                    )
                    st.success(f"Updated transaction #{target.id}.")
                    st.rerun()
                except ValidationError as exc:
                    st.error(str(exc))
        with btn_del:
            if st.button("Delete Transaction", type="secondary", use_container_width=True, key=f"del_{target.id}"):
                db.delete_transaction(target.id)
                st.toast(f"Deleted transaction #{target.id}.", icon="🗑️")
                st.rerun()


def render_budgets_tab(db: FinanceDB, currency_code: str) -> None:
    """Render monthly category budget planner, progress meters, and category manager."""
    available_months = db.list_available_months()
    today_month = date.today().strftime("%Y-%m")
    if today_month not in available_months:
        available_months = [today_month] + available_months

    col_m, col_copy = st.columns([1, 1.5])
    with col_m:
        budget_month = st.selectbox("Budget Month", options=available_months, index=0, key="budget_month_sel")
    with col_copy:
        other_months = [m for m in available_months if m != budget_month]
        if other_months:
            c_src, c_btn = st.columns([1, 1])
            with c_src:
                src_month = st.selectbox("Copy budgets from", options=other_months, key="copy_budget_src")
            with c_btn:
                st.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
                if st.button("Copy Budgets", use_container_width=True):
                    copied = db.copy_budgets(src_month, budget_month)
                    if copied == 0:
                        st.info(f"No budgets found in {src_month} to copy.")
                    else:
                        st.success(f"Copied {copied} budget(s) from {src_month} to {budget_month}.")
                        st.rerun()

    st.subheader(f"Set Budget for {budget_month}")
    with st.container(border=True):
        b1, b2, b3 = st.columns([1.2, 1, 0.8])
        expense_cats = db.get_categories("expense")
        with b1:
            b_cat = st.selectbox("Expense Category", options=expense_cats, key="budget_cat")
        with b2:
            b_limit = st.text_input(
                f"Monthly Limit ({CURRENCIES[currency_code].symbol})",
                placeholder="e.g. 10000",
                key="budget_limit",
            )
        with b3:
            st.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
            if st.button("Save Budget", type="primary", use_container_width=True):
                try:
                    db.upsert_budget(budget_month, b_cat, b_limit)
                    st.success(f"Saved budget for {b_cat} ({budget_month}).")
                    st.rerun()
                except ValidationError as exc:
                    st.error(str(exc))

    month_txs = db.list_transactions(month=budget_month)
    month_budgets = db.list_budgets(month=budget_month)
    progress = compute_budget_progress(month_txs, month_budgets, budget_month)

    st.markdown("")
    st.subheader("Budget Utilization")
    if not progress:
        st.info(f"No budgets configured for {budget_month} yet. Set a limit above to track spending progress.")
    else:
        st.plotly_chart(
            build_budget_comparison_chart(progress, currency_code),
            use_container_width=True,
            key="budget_comparison_chart",
        )
        for item in progress:
            pill_cls = {"on_track": "pill-ok", "warning": "pill-warn", "exceeded": "pill-over"}[item.status]
            pill_label = {"on_track": "On Track", "warning": "Near Limit", "exceeded": "Over Budget"}[item.status]
            c_info, c_bar, c_del = st.columns([1.4, 2, 0.5])
            with c_info:
                st.markdown(
                    f"**{item.category}** &nbsp; <span class='status-pill {pill_cls}'>{pill_label}</span><br>"
                    f"<span style='color:#64748B;font-size:0.85rem'>"
                    f"{format_money(item.spent_amount, currency_code)} / {format_money(item.limit_amount, currency_code)} "
                    f"({item.utilization_pct:.1f}%)</span>",
                    unsafe_allow_html=True,
                )
            with c_bar:
                st.progress(min(item.utilization_pct / 100.0, 1.0))
                rem_text = (
                    f"{format_money(item.remaining_amount, currency_code)} remaining"
                    if item.remaining_amount >= 0
                    else f"{format_money(abs(item.remaining_amount), currency_code)} over limit"
                )
                st.caption(rem_text)
            with c_del:
                if st.button("Remove", key=f"rm_budget_{item.month}_{item.category}"):
                    db.delete_budget(item.month, item.category)
                    st.rerun()

    st.divider()
    st.subheader("Manage Custom Categories")
    cat_c1, cat_c2, cat_c3 = st.columns([1, 1.4, 0.8])
    with cat_c1:
        new_cat_type = st.selectbox("Category Type", options=["expense", "income"], key="new_cat_type")
    with cat_c2:
        new_cat_name = st.text_input("Category Name", placeholder="e.g. Tuition, Dividends", key="new_cat_name")
    with cat_c3:
        st.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
        if st.button("Add Category", use_container_width=True):
            try:
                added_name = db.add_category(new_cat_name, new_cat_type)
                st.success(f"Added {new_cat_type} category '{added_name}'.")
                st.rerun()
            except ValidationError as exc:
                st.error(str(exc))


def render_csv_tab(db: FinanceDB, filtered_txs: list[TransactionRecord]) -> None:
    """Render CSV export, template download, and validated CSV import."""
    col_exp, col_imp = st.columns([1, 1.3])

    with col_exp:
        st.subheader("Export Transactions")
        st.write("Download your ledger as a portable CSV file for backups, Excel, or Google Sheets.")
        all_txs = db.list_transactions()
        st.download_button(
            label=f"⬇️ Export Filtered View ({len(filtered_txs)} rows)",
            data=export_transactions_csv(filtered_txs),
            file_name="takatrack_filtered.csv",
            mime="text/csv",
            use_container_width=True,
            disabled=len(filtered_txs) == 0,
        )
        st.download_button(
            label=f"⬇️ Export Full Ledger ({len(all_txs)} rows)",
            data=export_transactions_csv(all_txs),
            file_name="takatrack_all.csv",
            mime="text/csv",
            use_container_width=True,
            disabled=len(all_txs) == 0,
        )
        st.download_button(
            label="📄 Download Sample CSV Template",
            data=generate_csv_template(),
            file_name="takatrack_template.csv",
            mime="text/csv",
            use_container_width=True,
        )

    with col_imp:
        st.subheader("Import from CSV")
        st.caption(
            "Required columns: `date` (YYYY-MM-DD), `type` (`income` or `expense`), `category`, `amount`. "
            "Optional: `payment_method`, `note`."
        )
        uploaded = st.file_uploader("Choose a CSV file", type=["csv"])
        if uploaded is not None:
            valid_rows, errors = parse_transactions_csv(uploaded.getvalue())
            if errors:
                with st.expander(f"⚠️ Found {len(errors)} validation issue(s)", expanded=True):
                    for err in errors[:25]:
                        st.write(f"- {err}")
                    if len(errors) > 25:
                        st.write(f"...and {len(errors) - 25} more.")

            if valid_rows:
                st.success(f"Validated {len(valid_rows)} ready-to-import row(s).")
                preview_df = pd.DataFrame(valid_rows).head(10)
                st.dataframe(preview_df, use_container_width=True, hide_index=True)
                if st.button(f"Import {len(valid_rows)} Valid Row(s)", type="primary"):
                    inserted = db.bulk_add_transactions(valid_rows)
                    st.success(f"Imported {inserted} transaction(s) into your local database!")
                    st.rerun()


def main() -> None:
    inject_custom_styles()
    db = get_db()
    currency_code, filters = render_sidebar(db)

    st.markdown(
        f"""
        <div class="hero-banner">
            <h1>💸 {APP_TITLE}</h1>
            <p>{APP_SUBTITLE} • Active Currency: <b>{CURRENCIES[currency_code].symbol} {currency_code}</b></p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    total_tx_count = db.count_transactions()
    filtered_txs = db.list_transactions(
        month=filters["month"],  # type: ignore[arg-type]
        start_date=filters["start_date"],  # type: ignore[arg-type]
        end_date=filters["end_date"],  # type: ignore[arg-type]
        tx_type=str(filters["tx_type"]),
        categories=filters["categories"] or None,  # type: ignore[arg-type]
        payment_methods=filters["payment_methods"] or None,  # type: ignore[arg-type]
        search=str(filters["search"]),
    )

    tab_overview, tab_transactions, tab_budgets, tab_csv = st.tabs(
        ["📊 Overview", "💳 Transactions", "🎯 Budgets & Categories", "📁 Import / Export"]
    )

    with tab_overview:
        render_overview_tab(db, filtered_txs, total_tx_count, currency_code, filters)
    with tab_transactions:
        render_transactions_tab(db, filtered_txs, currency_code)
    with tab_budgets:
        render_budgets_tab(db, currency_code)
    with tab_csv:
        render_csv_tab(db, filtered_txs)


if __name__ == "__main__":
    main()
