from pathlib import Path
import json

import pandas as pd
import plotly.express as px
import streamlit as st


# ============================================================
# UAE ECONOMIC INTELLIGENCE MONITOR
# ============================================================

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"

OBS_FILE = DATA_DIR / "observations.csv"
META_FILE = DATA_DIR / "refresh_status.json"
GGO_FILE = DATA_DIR / "ggo_uae_observations.csv"

st.set_page_config(
    page_title="UAE Economic Intelligence Monitor",
    page_icon="🇦🇪",
    layout="wide"
)

st.title("🇦🇪 UAE Economic Intelligence Monitor")
st.caption(
    "Macroeconomic monitoring | Economic performance | "
    "Fiscal stability | External competitiveness"
)
st.info(
    "Debt and current-account history use IMF World Economic Outlook "
    "October 2026 actuals through 2025. Government revenue and expenditure "
    "are shown separately from the IMF Government Finance dataset."
)


# ============================================================
# INDICATOR DEFINITIONS
# ============================================================

METRICS = {
    "gdp_growth": {
        "name": "Real GDP Growth",
        "category": "Economic Growth",
        "unit": "% year-on-year",
        "frequency": "Annual",
        "source": "World Bank",
        "code": "NY.GDP.MKTP.KD.ZG",
        "kind": "higher",
        "good": "Above 3%",
        "okay": "1% to 3%",
        "poor": "Below 1% or negative",
        "meaning": (
            "Measures the expansion of the UAE economy. Higher growth "
            "generally supports business activity, employment, household "
            "income and investment."
        )
    },
    "non_oil_growth": {
        "name": "Non-oil GDP Growth",
        "category": "Economic Growth",
        "unit": "% year-on-year",
        "frequency": "Annual",
        "source": "FCSC",
        "code": "Official FCSC series",
        "kind": "higher",
        "good": "Above 4%",
        "okay": "2% to 4%",
        "poor": "Below 2% or negative",
        "meaning": (
            "Measures growth outside the oil sector. Strong growth indicates "
            "diversification into tourism, logistics, manufacturing, finance "
            "and trade."
        )
    },
    "inflation": {
        "name": "Consumer Price Inflation",
        "category": "Price & Employment",
        "unit": "% year-on-year",
        "frequency": "Annual",
        "source": "World Bank",
        "code": "FP.CPI.TOTL.ZG",
        "kind": "inflation",
        "good": "0% to 2%",
        "okay": "2% to 4%",
        "poor": "Above 4% or deflation",
        "meaning": (
            "Measures how quickly consumer prices increase. High inflation "
            "reduces purchasing power and increases operating costs."
        )
    },
    "unemployment": {
        "name": "Unemployment Rate",
        "category": "Price & Employment",
        "unit": "% of labour force",
        "frequency": "Annual",
        "source": "World Bank",
        "code": "SL.UEM.TOTL.ZS",
        "kind": "lower",
        "good": "Below 3%",
        "okay": "3% to 5%",
        "poor": "Above 5%",
        "meaning": (
            "Measures the share of the labour force unable to find work. "
            "Higher unemployment can weaken household income and demand."
        )
    },
    "government_debt": {
        "name": "General Government Gross Debt",
        "category": "Fiscal & Monetary",
        "unit": "% of GDP",
        "frequency": "Annual",
        "source": "IMF World Economic Outlook (October 2026)",
        "code": "GGXWDG_NGDP",
        "kind": "lower",
        "good": "Below 40%",
        "okay": "40% to 60%",
        "poor": "Above 60%",
        "meaning": (
            "Measures gross debt of the general government sector relative "
            "to GDP. This has a broader institutional coverage than central "
            "government debt, so it should not be directly spliced with the "
            "previous World Bank central-government series."
        )
    },
    "current_account": {
        "name": "Current Account Balance",
        "category": "External Sector",
        "unit": "% of GDP",
        "frequency": "Annual",
        "source": "IMF World Economic Outlook (October 2026)",
        "code": "BCA_NGDPD",
        "kind": "higher",
        "good": "Above 3%",
        "okay": "0% to 3%",
        "poor": "Below 0%",
        "meaning": (
            "Measures the current account balance as a share of GDP. A "
            "surplus means receipts from current external transactions "
            "exceed payments; it is an important measure of external balance."
        )
    },
    "policy_rate": {
        "name": "CBUAE Base Rate",
        "category": "Fiscal & Monetary",
        "unit": "% per annum",
        "frequency": "As announced",
        "source": "Central Bank of the UAE",
        "code": "CBUAE official series",
        "kind": "context",
        "good": "Context-dependent",
        "okay": "Context-dependent",
        "poor": "Context-dependent",
        "meaning": (
            "Influences borrowing costs across the UAE. The dirham's US dollar "
            "peg means UAE monetary policy generally follows US Federal Reserve policy."
        )
    },
    "fdi": {
        "name": "Net FDI Inflows",
        "category": "External Sector",
        "unit": "% of GDP",
        "frequency": "Annual",
        "source": "World Bank",
        "code": "BX.KLT.DINV.WD.GD.ZS",
        "kind": "higher",
        "good": "Above 3%",
        "okay": "1% to 3%",
        "poor": "Below 1% or net outflows",
        "meaning": (
            "Measures net foreign direct investment inflows relative to GDP. "
            "FDI can bring capital, technology, employment and international connections."
        )
    }
}


# ============================================================
# DATA LOADING
# ============================================================

@st.cache_data
def load_data():
    if not OBS_FILE.exists():
        return pd.DataFrame()

    try:
        data = pd.read_csv(OBS_FILE)
        required = {"metric", "date", "value"}

        if data.empty or not required.issubset(data.columns):
            return pd.DataFrame()

        data["date"] = pd.to_datetime(data["date"], errors="coerce")
        data["value"] = pd.to_numeric(data["value"], errors="coerce")
        data = data.dropna(subset=["metric", "date", "value"])

        if "source" not in data.columns:
            data["source"] = "Not specified"

        return data.sort_values(["metric", "date"]).reset_index(drop=True)

    except Exception as exc:
        st.error(f"Unable to load economic observations: {exc}")
        return pd.DataFrame()


@st.cache_data
def load_status():
    if not META_FILE.exists():
        return {}
    try:
        return json.loads(META_FILE.read_text())
    except Exception:
        return {}


@st.cache_data
def load_ggo_data():
    if not GGO_FILE.exists():
        return pd.DataFrame()

    try:
        ggo_data = pd.read_csv(GGO_FILE)

        required = {
            "indicator_code", "indicator_name", "date", "time_period",
            "frequency", "value", "value_scale"
        }

        if ggo_data.empty or not required.issubset(ggo_data.columns):
            return pd.DataFrame()

        ggo_data["date"] = pd.to_datetime(ggo_data["date"], errors="coerce")
        ggo_data["value"] = pd.to_numeric(ggo_data["value"], errors="coerce")
        ggo_data = ggo_data.dropna(subset=["date", "value"])

        # Source file values are millions of AED. Dashboard values are billions.
        ggo_data["value_aed_bn"] = ggo_data["value"] / 1000

        return ggo_data.sort_values("date").reset_index(drop=True)

    except Exception as exc:
        st.error(f"Unable to load IMF GGO data: {exc}")
        return pd.DataFrame()


df = load_data()
refresh = load_status()
ggo = load_ggo_data()

if df.empty:
    st.error("No economic observations available. Check data/observations.csv.")
    st.stop()


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def freshness(observation_date):
    today_utc = pd.Timestamp.now(tz="UTC").tz_localize(None)
    age_days = (today_utc - pd.Timestamp(observation_date)).days

    if age_days <= 730:
        return "Current", "🟢", age_days
    if age_days <= 1095:
        return "Aging", "🟡", age_days
    return "Stale", "🔴", age_days


def classify(metric, value):
    if metric == "gdp_growth":
        if value > 3:
            return "Good", "🟢"
        if value >= 1:
            return "Okay", "🟡"
        return "Poor", "🔴"

    if metric == "non_oil_growth":
        if value > 4:
            return "Good", "🟢"
        if value >= 2:
            return "Okay", "🟡"
        return "Poor", "🔴"

    if metric == "inflation":
        if 0 <= value <= 2:
            return "Good", "🟢"
        if 0 <= value <= 4:
            return "Okay", "🟡"
        return "Poor", "🔴"

    if metric == "unemployment":
        if value < 3:
            return "Good", "🟢"
        if value <= 5:
            return "Okay", "🟡"
        return "Poor", "🔴"

    if metric == "government_debt":
        if value < 40:
            return "Good", "🟢"
        if value <= 60:
            return "Okay", "🟡"
        return "Poor", "🔴"

    if metric == "current_account":
        if value > 3:
            return "Good", "🟢"
        if value >= 0:
            return "Okay", "🟡"
        return "Poor", "🔴"

    if metric == "fdi":
        if value > 3:
            return "Good", "🟢"
        if value >= 1:
            return "Okay", "🟡"
        return "Poor", "🔴"

    return "Context-dependent", "⚪"


def latest_observation(metric):
    series = df[df["metric"] == metric].sort_values("date")
    if series.empty:
        return None
    return series.iloc[-1]


def calculate_trend(metric):
    series = df[df["metric"] == metric].sort_values("date")

    if len(series) < 2:
        return "Insufficient history"

    latest_row = series.iloc[-1]
    previous_row = series.iloc[-2]

    latest_date = pd.Timestamp(latest_row["date"])
    previous_date = pd.Timestamp(previous_row["date"])

    if (latest_date - previous_date).days > 550:
        return "Insufficient comparable history"

    freshness_label, _, _ = freshness(latest_date)
    if freshness_label == "Stale":
        return "Stale observation"

    latest_value = float(latest_row["value"])
    previous_value = float(previous_row["value"])
    change = latest_value - previous_value

    if abs(change) < 0.01:
        return "Stable"

    if metric in ["gdp_growth", "non_oil_growth", "fdi", "current_account"]:
        return "Improving" if change > 0 else "Deteriorating"

    if metric in ["unemployment", "government_debt"]:
        return "Improving" if change < 0 else "Deteriorating"

    if metric == "inflation":
        old_distance = abs(previous_value - 2)
        new_distance = abs(latest_value - 2)
        return "Improving" if new_distance < old_distance else "Moving away from 2% reference"

    return "Context-dependent"


def format_date_axis(fig):
    """Keep historical chart axes as real dates, with readable date labels."""
    fig.update_xaxes(type="date", tickformat="%Y", automargin=True)
    fig.update_layout(
        margin=dict(l=10, r=10, t=60, b=10),
        hovermode="x unified"
    )
    return fig


# ============================================================
# DATA REFRESH STATUS
# ============================================================

st.subheader("Data refresh status")
col_a, col_b, col_c = st.columns(3)

col_a.metric(
    "Last successful refresh (UTC)",
    refresh.get("last_successful_refresh_utc", "Not recorded")
)
col_b.metric(
    "Latest observation in dataset",
    refresh.get("latest_observation_date", "Not available")
)
col_c.metric("Pipeline result", refresh.get("status", "Unknown"))

if refresh.get("errors"):
    with st.expander("Data retrieval errors"):
        for error in refresh["errors"]:
            st.error(error)

if refresh.get("warnings"):
    with st.expander("Data quality warnings"):
        for warning in refresh["warnings"]:
            st.warning(warning)


# ============================================================
# SIDEBAR: HISTORICAL PERIOD FILTER
# ============================================================

st.sidebar.header("Dashboard Controls")

period_options = [
    "Latest Available",
    "Last 24 Hours",
    "Last Week",
    "Last Month",
    "Last Year",
    "Last 5 Years"
]

selected_period = st.sidebar.selectbox(
    "Select historical period",
    period_options,
    index=0
)

today_utc = pd.Timestamp.now(tz="UTC").tz_localize(None)
latest_dataset_date = df["date"].max()

if selected_period == "Latest Available":
    view = df.copy()
    st.sidebar.success(
        "Showing all available historical observations. "
        "Scorecards show the latest published value."
    )
else:
    if selected_period == "Last 24 Hours":
        period_start = today_utc - pd.Timedelta(hours=24)
    elif selected_period == "Last Week":
        period_start = today_utc - pd.Timedelta(days=7)
    elif selected_period == "Last Month":
        period_start = today_utc - pd.DateOffset(months=1)
    elif selected_period == "Last Year":
        period_start = today_utc - pd.DateOffset(years=1)
    else:
        period_start = today_utc - pd.DateOffset(years=5)

    view = df[
        (df["date"] >= period_start) &
        (df["date"] <= today_utc)
    ].copy()

    st.sidebar.caption(
        f"{period_start.strftime('%d %b %Y')} – "
        f"{today_utc.strftime('%d %b %Y')}"
    )

    if view.empty:
        st.sidebar.warning(
            "No observations were published in this time window. "
            "Many UAE macroeconomic indicators are annual."
        )
    else:
        st.sidebar.success(f"{len(view):,} observations in this period.")

st.sidebar.caption(
    "Scorecards always show the latest available published figures. "
    "The period selector filters historical charts only. "
    "Latest Available does not mean real-time data."
)


# ============================================================
# EXECUTIVE OVERVIEW
# ============================================================

st.divider()
st.header("Executive Economic Overview")

good = okay = poor = stale = missing = current = 0

for metric_key, metric_config in METRICS.items():
    if metric_config["kind"] == "context":
        continue

    row = latest_observation(metric_key)

    if row is None:
        missing += 1
        continue

    freshness_label, _, _ = freshness(row["date"])
    if freshness_label == "Stale":
        stale += 1
        continue

    current += 1
    performance, _ = classify(metric_key, float(row["value"]))

    if performance == "Good":
        good += 1
    elif performance == "Okay":
        okay += 1
    elif performance == "Poor":
        poor += 1

overview_cols = st.columns(5)
overview_cols[0].metric("Usable indicators", current)
overview_cols[1].metric("Good", good)
overview_cols[2].metric("Okay", okay)
overview_cols[3].metric("Poor", poor)
overview_cols[4].metric("Stale / Missing", stale + missing)

st.caption(
    "Only non-stale indicators are included in the performance summary. "
    "Missing and stale indicators are excluded. Classifications are "
    "analytical heuristics, not official government targets."
)


# ============================================================
# DATA QUALITY OVERVIEW
# ============================================================

st.subheader("Data quality overview")

quality_rows = []

for metric_key, metric_config in METRICS.items():
    row = latest_observation(metric_key)

    if row is None:
        quality_rows.append({
            "Indicator": metric_config["name"],
            "Coverage": "Unavailable",
            "Latest observation": "Unavailable",
            "Value": "Unavailable",
            "Data freshness": "Missing",
            "Performance": "Not assessed",
            "Source": metric_config["source"]
        })
        continue

    freshness_label, freshness_icon, age_days = freshness(row["date"])

    if freshness_label == "Stale":
        performance = "Not assessed"
    elif metric_config["kind"] == "context":
        performance = "Context-dependent"
    else:
        performance, _ = classify(metric_key, float(row["value"]))

    metric_history = df[df["metric"] == metric_key]
    coverage = (
        f"{metric_history['date'].min().year}–"
        f"{metric_history['date'].max().year} "
        f"({len(metric_history)} obs.)"
    )

    quality_rows.append({
        "Indicator": metric_config["name"],
        "Coverage": coverage,
        "Latest observation": row["date"].strftime("%Y-%m-%d"),
        "Value": f"{float(row['value']):,.2f} {metric_config['unit']}",
        "Data freshness": f"{freshness_icon} {freshness_label}",
        "Performance": performance,
        "Source": row.get("source", metric_config["source"])
    })

quality_df = pd.DataFrame(quality_rows)

st.dataframe(
    quality_df,
    use_container_width=True,
    hide_index=True,
    height=310,
    column_config={
        "Indicator": st.column_config.TextColumn(width="medium"),
        "Coverage": st.column_config.TextColumn(width="medium"),
        "Latest observation": st.column_config.TextColumn(width="small"),
        "Value": st.column_config.TextColumn(width="medium"),
        "Data freshness": st.column_config.TextColumn(width="small"),
        "Performance": st.column_config.TextColumn(width="small"),
        "Source": st.column_config.TextColumn(width="medium")
    }
)


# ============================================================
# ECONOMIC PERFORMANCE SCORECARD
# ============================================================

st.divider()
st.header("Economic Performance Scorecard")

categories = [
    "Economic Growth",
    "Price & Employment",
    "Fiscal & Monetary",
    "External Sector"
]

for category in categories:
    st.subheader(category)

    category_metrics = [
        (key, config)
        for key, config in METRICS.items()
        if config["category"] == category
    ]

    scorecard_cols = st.columns(2)

    for index, (metric_key, config) in enumerate(category_metrics):
        row = latest_observation(metric_key)

        with scorecard_cols[index % 2]:
            st.markdown(f"### {config['name']}")

            if row is None:
                st.warning("No published observation available.")
                continue

            value = float(row["value"])
            freshness_label, freshness_icon, age_days = freshness(row["date"])

            if freshness_label == "Stale":
                performance, emoji = "Not assessed", "⚪"
            elif config["kind"] == "context":
                performance, emoji = "Context-dependent", "⚪"
            else:
                performance, emoji = classify(metric_key, value)

            st.metric(
                "Latest published value",
                f"{value:,.2f} {config['unit']}"
            )
            st.write(f"{emoji} **Performance: {performance}**")
            st.write(f"{freshness_icon} **Data freshness: {freshness_label}**")
            st.caption(
                f"Observation: {row['date'].date()} | "
                f"Approximately {age_days:,} days old"
            )

            if freshness_label == "Stale":
                st.error(
                    "Historical observation only. Excluded from the "
                    "executive assessment."
                )
            else:
                st.write(f"**Direction:** {calculate_trend(metric_key)}")

            st.caption(
                f"Good: {config['good']} | Okay: {config['okay']} | "
                f"Poor: {config['poor']}"
            )

            with st.expander("Why this matters and data details"):
                st.write(config["meaning"])
                st.write(f"**Unit:** {config['unit']}")
                st.write(f"**Frequency:** {config['frequency']}")
                st.write(f"**Source:** {row.get('source', config['source'])}")
                st.write(f"**Series code:** `{row.get('source_code', config['code'])}`")
                if metric_key in ["government_debt", "current_account"]:
                    st.write("**Data vintage:** IMF WEO October 2026")
                    st.write("**Data status:** Actual observations only; forecasts excluded")
                if "source_url" in row and pd.notna(row["source_url"]):
                    st.write(f"**Source URL:** {row['source_url']}")

    st.divider()


# ============================================================
# GOVERNMENT FINANCE & FISCAL POSITION
# ============================================================

st.header("Government Finance & Fiscal Position")
st.caption(
    "Source: IMF Government Finance Statistics / General Government "
    "Operations (GGO) snapshot. This is separate from the IMF WEO debt "
    "and current-account indicators. Monetary values are converted from "
    "millions to billions of AED."
)

if ggo.empty:
    st.warning(
        "IMF Government Finance data is unavailable. "
        "Check data/ggo_uae_observations.csv."
    )
else:
    verified_indicators = {
        "GR_G14_GG_XDC": "Revenue",
        "GE_G14_GG_XDC": "Expense",
        "GRT_G14_GG_XDC": "Taxes",
        "GRO_G14_GG_XDC": "Other revenue",
        "GRS_G14_GG_XDC": "Social contributions",
        "GRG_G14_GG_XDC": "Grants received"
    }

    fiscal = ggo[
        ggo["indicator_code"].isin(verified_indicators.keys())
    ].copy()

    fiscal["indicator_name"] = fiscal["indicator_code"].map(verified_indicators)

    frequency = st.radio(
        "Reporting frequency",
        ["Quarterly", "Annual"],
        horizontal=True,
        key="ggo_frequency"
    )

    fiscal = fiscal[
        fiscal["frequency"].astype(str).str.lower() == frequency.lower()
    ].copy()

    if fiscal.empty:
        st.warning(f"No verified {frequency.lower()} government finance observations found.")
    else:
        pivot = fiscal.pivot_table(
            index=["date", "time_period"],
            columns="indicator_name",
            values="value_aed_bn",
            aggfunc="last"
        ).reset_index()

        pivot = pivot.sort_values("date").reset_index(drop=True)

        if pivot.empty:
            st.warning("No government finance observations available.")
        else:
            latest = pivot.iloc[-1]

            def get_value(row, metric):
                if metric not in row.index or pd.isna(row[metric]):
                    return None
                return float(row[metric])

            revenue = get_value(latest, "Revenue")
            expense = get_value(latest, "Expense")

            operating_balance = (
                revenue - expense
                if revenue is not None and expense is not None
                else None
            )

            def calculate_fiscal_yoy(metric):
                if metric not in pivot.columns:
                    return None

                periods_back = 4 if frequency == "Quarterly" else 1
                previous_index = len(pivot) - 1 - periods_back

                if previous_index < 0:
                    return None

                current_value = pivot.iloc[-1][metric]
                previous_value = pivot.iloc[previous_index][metric]

                if pd.isna(current_value) or pd.isna(previous_value):
                    return None
                if float(previous_value) == 0:
                    return None

                return (float(current_value) / float(previous_value) - 1) * 100

            revenue_growth = calculate_fiscal_yoy("Revenue")
            expense_growth = calculate_fiscal_yoy("Expense")

            st.subheader("Fiscal Performance")
            st.caption(f"Latest observation: {latest['time_period']}")

            fiscal_cols = st.columns(4)

            if revenue is not None:
                fiscal_cols[0].metric(
                    "Government Revenue",
                    f"AED {revenue:,.2f} bn",
                    f"{revenue_growth:+.2f}% YoY" if revenue_growth is not None else None
                )

            if expense is not None:
                fiscal_cols[1].metric(
                    "Government Expense",
                    f"AED {expense:,.2f} bn",
                    f"{expense_growth:+.2f}% YoY" if expense_growth is not None else None
                )

            if operating_balance is not None:
                fiscal_cols[2].metric(
                    "Revenue − Expense",
                    f"AED {operating_balance:,.2f} bn"
                )

            if revenue not in (None, 0) and operating_balance is not None:
                fiscal_cols[3].metric(
                    "Revenue less Expense / Revenue",
                    f"{operating_balance / revenue * 100:.2f}%"
                )

            st.caption(
                "Revenue minus expense is an operating-balance proxy, not the "
                "overall fiscal balance. It excludes the separate treatment "
                "of net acquisition of non-financial assets."
            )

            # Revenue versus expenditure
            st.divider()
            st.subheader("Government Revenue vs Expenditure")

            total_columns = [
                name for name in ["Revenue", "Expense"]
                if name in pivot.columns
            ]

            if total_columns:
                chart_data = pivot.melt(
                    id_vars=["date", "time_period"],
                    value_vars=total_columns,
                    var_name="Indicator",
                    value_name="AED Billions"
                )

                fig = px.line(
                    chart_data,
                    x="date",
                    y="AED Billions",
                    color="Indicator",
                    markers=True,
                    hover_data=["time_period"],
                    title="Government Revenue and Expenditure"
                )
                fig.update_layout(
                    height=420,
                    xaxis_title="Period",
                    yaxis_title="AED billions"
                )
                format_date_axis(fig)
                st.plotly_chart(fig, use_container_width=True)

            # Operating balance
            st.divider()
            st.subheader("Government Operating Balance")

            if {"Revenue", "Expense"}.issubset(pivot.columns):
                balance_data = pivot.copy()
                balance_data["Operating Balance"] = (
                    balance_data["Revenue"] - balance_data["Expense"]
                )

                fig = px.bar(
                    balance_data,
                    x="date",
                    y="Operating Balance",
                    hover_data=["time_period"],
                    title="Revenue Less Expense"
                )
                fig.add_hline(y=0, line_dash="dash")
                fig.update_layout(
                    height=350,
                    xaxis_title="Period",
                    yaxis_title="AED billions"
                )
                format_date_axis(fig)
                st.plotly_chart(fig, use_container_width=True)

            # Revenue composition
            st.divider()
            st.subheader("Government Revenue Composition")

            components = [
                "Taxes", "Other revenue",
                "Social contributions", "Grants received"
            ]
            available_components = [
                name for name in components if name in pivot.columns
            ]

            if available_components:
                composition = pivot.melt(
                    id_vars=["date", "time_period"],
                    value_vars=available_components,
                    var_name="Revenue Category",
                    value_name="AED Billions"
                )

                fig = px.area(
                    composition,
                    x="date",
                    y="AED Billions",
                    color="Revenue Category",
                    title="Composition of Government Revenue",
                    hover_data=["time_period"]
                )
                fig.update_layout(
                    height=400,
                    xaxis_title="Period",
                    yaxis_title="AED billions"
                )
                format_date_axis(fig)
                st.plotly_chart(fig, use_container_width=True)

            # Revenue breakdown with explicit formatting
            st.subheader("Latest Revenue Breakdown")

            breakdown_rows = []
            for metric in available_components:
                amount = get_value(latest, metric)
                if amount is None:
                    continue

                share = (
                    amount / revenue * 100
                    if revenue not in (None, 0)
                    else None
                )

                breakdown_rows.append({
                    "Revenue Category": metric,
                    "Amount (AED bn)": amount,
                    "Share of Total Revenue": share
                })

            if breakdown_rows:
                breakdown_df = pd.DataFrame(breakdown_rows)
                st.dataframe(
                    breakdown_df,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "Revenue Category": st.column_config.TextColumn(width="medium"),
                        "Amount (AED bn)": st.column_config.NumberColumn(
                            format="%.2f"
                        ),
                        "Share of Total Revenue": st.column_config.NumberColumn(
                            format="%.2f%%"
                        )
                    }
                )
            else:
                st.info("Revenue component values are not available for the latest period.")

            # Year-on-year growth
            st.divider()
            st.subheader("Revenue and Expenditure Growth")

            growth_data = pivot.copy()
            for metric in ["Revenue", "Expense"]:
                if metric in growth_data.columns:
                    periods_back = 4 if frequency == "Quarterly" else 1
                    growth_data[f"{metric} Growth (%)"] = (
                        growth_data[metric].pct_change(
                            periods=periods_back,
                            fill_method=None
                        ) * 100
                    )

            growth_columns = [
                name for name in ["Revenue Growth (%)", "Expense Growth (%)"]
                if name in growth_data.columns
            ]

            if growth_columns:
                growth_chart_data = growth_data.melt(
                    id_vars=["date", "time_period"],
                    value_vars=growth_columns,
                    var_name="Indicator",
                    value_name="Growth (%)"
                )

                fig = px.line(
                    growth_chart_data,
                    x="date",
                    y="Growth (%)",
                    color="Indicator",
                    markers=True,
                    hover_data=["time_period"],
                    title="Year-on-Year Growth"
                )
                fig.add_hline(y=0, line_dash="dash")
                fig.update_layout(
                    height=350,
                    xaxis_title="Period",
                    yaxis_title="Growth (%)"
                )
                format_date_axis(fig)
                st.plotly_chart(fig, use_container_width=True)

            with st.expander("View underlying IMF Government Finance observations"):
                display_pivot = pivot.sort_values("date", ascending=False).copy()
                st.dataframe(
                    display_pivot,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        name: st.column_config.NumberColumn(format="%.2f")
                        for name in display_pivot.select_dtypes(include="number").columns
                    }
                )

            st.caption(
                "Source: IMF General Government Operations (GGO). Original "
                "observations are in millions of AED and converted to billions "
                "for presentation. Only six indicators with verified names "
                "are displayed. Unmapped series are excluded pending metadata "
                "verification. The dataset is a downloaded snapshot and is "
                "not yet automatically refreshed."
            )


# ============================================================
# HISTORICAL ECONOMIC TRENDS
# ============================================================

st.divider()
st.header("Historical Economic Trends")
st.caption(
    "The charts below use the complete available history for each indicator "
    "when Latest Available is selected. Annual indicators will not populate "
    "short date windows such as Last Week or Last Month."
)

if view.empty:
    st.info(
        "No observations are available for the selected period. "
        "Choose a longer period or select Latest Available."
    )
else:
    for metric_key, config in METRICS.items():
        series = view[view["metric"] == metric_key].sort_values("date")

        with st.expander(
            config["name"],
            expanded=metric_key in ["gdp_growth", "inflation", "unemployment"]
        ):
            if series.empty:
                st.info(
                    "No observations for this indicator in the selected period. "
                    "This is expected for short windows because most indicators "
                    "are published annually."
                )
                continue

            # Use actual date values and explicitly enforce a date axis.
            fig = px.line(
                series,
                x="date",
                y="value",
                markers=True,
                title=config["name"],
                hover_data=["source"]
            )
            fig.update_layout(
                xaxis_title="Observation date",
                yaxis_title=config["unit"],
                height=370
            )
            format_date_axis(fig)
            st.plotly_chart(fig, use_container_width=True)

            latest_series_row = series.iloc[-1]
            st.caption(
                f"Units: {config['unit']} | Frequency: {config['frequency']} | "
                f"Source: {latest_series_row.get('source', config['source'])} | "
                f"Latest observation in chart: {latest_series_row['date'].date()}"
            )
            st.write(config["meaning"])


# ============================================================
# METHODOLOGY
# ============================================================

st.divider()
st.header("Methodology and Definitions")

with st.expander("Economic indicator methodology"):
    st.markdown("""
    **GDP growth:** Annual percentage change in real GDP, published by the World Bank.

    **Inflation:** Annual percentage change in consumer prices. This is not the CPI index level.

    **Unemployment:** World Bank modeled ILO estimate.

    **Government debt:** IMF WEO general-government gross debt as a percentage of GDP (series GGXWDG_NGDP). This has broader institutional coverage than central-government debt. The historical series shown here is the IMF WEO October 2026 vintage, with actual observations through 2025. Forecast years are excluded.

    **Current account:** IMF WEO current account balance as a percentage of GDP (series BCA_NGDPD). The historical series shown here is the IMF WEO October 2026 vintage, with actual observations through 2025. Forecast years are excluded.

    **FDI:** Net foreign direct investment inflows as a percentage of GDP.

    **Exchange rate:** No exchange rate is currently charted. The UAE dirham is pegged at approximately AED 3.6725 per USD.

    **Data frequency:** Most World Bank observations are annual. Daily pipeline execution does not mean daily statistical updates.

    **Data freshness:** Current means no more than two years old; Aging means two to three years; Stale means more than three years. These are dashboard monitoring conventions, not official publication-quality assessments.

    **Performance thresholds:** Good/Okay/Poor classifications are simplified analytical heuristics, not official UAE government targets or credit ratings.

    **Government finance:** IMF General Government Operations observations are displayed separately by reporting frequency. Monetary values are converted from millions to billions of AED. Revenue less expense is an operating-balance proxy, not the complete fiscal balance.

    **Source vintages:** The debt and current-account series come from the IMF World Economic Outlook October 2026 downloaded extract. The GitHub Actions workflow reads this committed extract during refresh; it does not automatically download a new WEO vintage when the IMF publishes one. The IMF observations in this dashboard are actuals only, not forecasts.

    **Period selector:** The selected period filters historical economic charts. Scorecards continue to display the latest available published observations. "Latest Available" does not mean real-time.
    """)


# ============================================================
# DOWNLOAD DATA
# ============================================================

st.divider()
st.header("Download Data")

with st.expander("Download underlying observations"):
    st.download_button(
        "Download economic observations CSV",
        df.to_csv(index=False).encode("utf-8"),
        file_name="uae_economic_observations.csv",
        mime="text/csv"
    )

    st.download_button(
        "Download refresh status JSON",
        json.dumps(refresh, indent=2).encode("utf-8"),
        file_name="refresh_status.json",
        mime="application/json"
    )

    if not ggo.empty:
        st.download_button(
            "Download government finance observations CSV",
            ggo.to_csv(index=False).encode("utf-8"),
            file_name="uae_government_finance_observations.csv",
            mime="text/csv"
        )


# ============================================================
# FOOTER
# ============================================================

st.divider()
st.caption(
    "UAE Economic Intelligence Monitor | World Bank | FCSC | "
    "Central Bank of the UAE | IMF"
)
