from pathlib import Path
import json

import pandas as pd
import plotly.express as px
import streamlit as st


# ============================================================
# 1. CONFIGURATION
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


# ============================================================
# 2. INDICATOR DEFINITIONS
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
            "Measures the expansion of the UAE economy. "
            "Higher growth generally supports business activity, "
            "employment, household income and investment."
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
            "Measures growth outside the oil sector. "
            "Strong growth indicates diversification into "
            "tourism, logistics, manufacturing, finance and trade."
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
            "Measures how quickly consumer prices increase. "
            "High inflation reduces purchasing power and "
            "increases operating costs for businesses."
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
            "Measures the share of the labour force unable "
            "to find work. Higher unemployment can weaken "
            "household income and consumer demand."
        )
    },

    "government_debt": {
        "name": "Central Government Debt",
        "category": "Fiscal & Monetary",
        "unit": "% of GDP",
        "frequency": "Annual",
        "source": "World Bank",
        "code": "GC.DOD.TOTL.GD.ZS",
        "kind": "lower",
        "good": "Below 40%",
        "okay": "40% to 60%",
        "poor": "Above 60%",
        "meaning": (
            "Measures central government debt relative to GDP. "
            "Higher debt can increase interest costs and reduce "
            "future fiscal flexibility. It does not represent "
            "consolidated general government debt."
        )
    },

    "current_account": {
        "name": "Current Account Balance",
        "category": "External Sector",
        "unit": "% of GDP",
        "frequency": "Annual",
        "source": "World Bank",
        "code": "BN.CAB.XOKA.GD.ZS",
        "kind": "higher",
        "good": "Above 3%",
        "okay": "0% to 3%",
        "poor": "Below 0%",
        "meaning": (
            "Measures the UAE's external economic balance. "
            "A surplus means the country earns more from "
            "external transactions than it spends."
        )
    },

    "policy_rate": {
        "name": "CBUAE Base Rate",
        "category": "Fiscal & Monetary",
        "unit": "% per annum",
        "frequency": "As announced",
        "source": "Central Bank of UAE",
        "code": "CBUAE official series",
        "kind": "context",
        "good": "Context-dependent",
        "okay": "Context-dependent",
        "poor": "Context-dependent",
        "meaning": (
            "Influences borrowing costs across the UAE. "
            "The dirham's US dollar peg means UAE monetary "
            "policy generally follows US Federal Reserve policy."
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
            "Measures net foreign direct investment relative "
            "to GDP. Strong inflows can bring capital, "
            "technology, employment and international connections."
        )
    }
}


# ============================================================
# 3. LOAD DATA
# ============================================================

@st.cache_data
def load_data():

    if not OBS_FILE.exists():
        return pd.DataFrame()

    try:
        data = pd.read_csv(OBS_FILE)

        if data.empty:
            return pd.DataFrame()

        required = {"metric", "date", "value"}

        if not required.issubset(data.columns):
            return pd.DataFrame()

        data["date"] = pd.to_datetime(
            data["date"],
            errors="coerce"
        )

        data["value"] = pd.to_numeric(
            data["value"],
            errors="coerce"
        )

        data = data.dropna(
            subset=["metric", "date", "value"]
        )

        return data.sort_values(["metric", "date"])

    except Exception as e:
        st.error(f"Unable to load economic observations: {e}")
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
        ggo = pd.read_csv(GGO_FILE)

        required = {
            "indicator_code",
            "indicator_name",
            "date",
            "time_period",
            "frequency",
            "value",
            "value_scale"
        }

        if ggo.empty or not required.issubset(ggo.columns):
            return pd.DataFrame()

        ggo["date"] = pd.to_datetime(
            ggo["date"],
            errors="coerce"
        )

        ggo["value"] = pd.to_numeric(
            ggo["value"],
            errors="coerce"
        )

        ggo = ggo.dropna(
            subset=["date", "value"]
        )

        # Original values are in millions of AED.
        # Convert to billions of AED for display.
        ggo["value_aed_bn"] = ggo["value"] / 1000

        return ggo.sort_values("date")

    except Exception as e:
        st.error(f"Unable to load IMF GGO data: {e}")
        return pd.DataFrame()


df = load_data()
refresh = load_status()
ggo = load_ggo_data()

if df.empty:
    st.error(
        "No economic observations available. "
        "Check data/observations.csv."
    )
    st.stop()


# ============================================================
# 4. DATA FRESHNESS
# ============================================================

def freshness(date):

    today = pd.Timestamp.now(tz="UTC").tz_localize(None)
    age = (today - pd.Timestamp(date)).days

    if age <= 730:
        return "Current", "🟢", age

    elif age <= 1095:
        return "Aging", "🟡", age

    return "Stale", "🔴", age


# ============================================================
# 5. ECONOMIC PERFORMANCE CLASSIFICATION
# ============================================================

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


# ============================================================
# 6. LATEST OBSERVATION
# ============================================================

def latest_observation(metric):

    series = df[
        df["metric"] == metric
    ].sort_values("date")

    if series.empty:
        return None

    return series.iloc[-1]


# ============================================================
# 7. TREND CALCULATION
# ============================================================

def calculate_trend(metric):

    series = df[
        df["metric"] == metric
    ].sort_values("date")

    if len(series) < 2:
        return "Insufficient history"

    latest = series.iloc[-1]
    previous = series.iloc[-2]

    latest_date = pd.Timestamp(latest["date"])
    previous_date = pd.Timestamp(previous["date"])

    gap = (latest_date - previous_date).days

    if gap > 550:
        return "Insufficient comparable history"

    status, _, _ = freshness(latest_date)

    if status == "Stale":
        return "Stale observation"

    change = float(latest["value"]) - float(previous["value"])

    if abs(change) < 0.01:
        return "Stable"

    if metric in [
        "gdp_growth",
        "non_oil_growth",
        "fdi",
        "current_account"
    ]:
        return "Improving" if change > 0 else "Deteriorating"

    if metric in [
        "unemployment",
        "government_debt"
    ]:
        return "Improving" if change < 0 else "Deteriorating"

    if metric == "inflation":

        previous_distance = abs(float(previous["value"]) - 2)
        latest_distance = abs(float(latest["value"]) - 2)

        return (
            "Improving"
            if latest_distance < previous_distance
            else "Moving away from 2% reference"
        )

    return "Context-dependent"


# ============================================================
# 8. DATA REFRESH STATUS
# ============================================================

st.subheader("Data refresh status")

a, b, c = st.columns(3)

a.metric(
    "Last successful refresh (UTC)",
    refresh.get("last_successful_refresh_utc", "Not recorded")
)

b.metric(
    "Latest observation in dataset",
    refresh.get("latest_observation_date", "Not available")
)

c.metric(
    "Pipeline result",
    refresh.get("status", "Unknown")
)

if refresh.get("errors"):
    with st.expander("Data retrieval errors"):
        for error in refresh["errors"]:
            st.error(error)

if refresh.get("warnings"):
    with st.expander("Data quality warnings"):
        for warning in refresh["warnings"]:
            st.warning(warning)


# ============================================================
# 9. SIDEBAR CONTROLS
# ============================================================

st.sidebar.header("Dashboard Controls")

period_options = [
    "Current Live",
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

today = pd.Timestamp.now(tz="UTC").tz_localize(None)

min_date = df["date"].min()
max_date = df["date"].max()

if selected_period == "Current Live":

    selected_start = min_date
    selected_end = max_date

    view = df.copy()

    st.sidebar.success(
        "Displaying the latest published indicator values "
        "and complete available historical data."
    )

else:

    if selected_period == "Last 24 Hours":
        selected_start = today - pd.Timedelta(hours=24)

    elif selected_period == "Last Week":
        selected_start = today - pd.Timedelta(days=7)

    elif selected_period == "Last Month":
        selected_start = today - pd.DateOffset(months=1)

    elif selected_period == "Last Year":
        selected_start = today - pd.DateOffset(years=1)

    elif selected_period == "Last 5 Years":
        selected_start = today - pd.DateOffset(years=5)

    selected_end = today

    view = df[
        (df["date"] >= selected_start)
        & (df["date"] <= selected_end)
    ].copy()

    st.sidebar.caption(
        f"Period: {selected_start.strftime('%d %b %Y')} "
        f"to {selected_end.strftime('%d %b %Y')}"
    )

    if view.empty:

        st.sidebar.warning(
            "No published observations are available "
            "for this period."
        )

        st.info(
            f"No historical observations were published "
            f"during the selected period: {selected_period}. "
            "Try a longer period."
        )

    else:

        st.sidebar.success(
            f"{len(view)} historical observations found."
        )

st.sidebar.caption(
    "Scorecards always display the latest available published "
    "figures. Historical charts follow your selected period. "
    "Current Live does not mean real-time data."
)


# ============================================================
# 10. EXECUTIVE ECONOMIC OVERVIEW
# ============================================================

st.divider()
st.header("Executive Economic Overview")

good = 0
okay = 0
poor = 0
stale = 0
missing = 0
current = 0

for key, cfg in METRICS.items():

    if cfg["kind"] == "context":
        continue

    row = latest_observation(key)

    if row is None:
        missing += 1
        continue

    freshness_label, _, _ = freshness(row["date"])

    if freshness_label == "Stale":
        stale += 1
        continue

    current += 1

    performance, _ = classify(
        key,
        float(row["value"])
    )

    if performance == "Good":
        good += 1
    elif performance == "Okay":
        okay += 1
    elif performance == "Poor":
        poor += 1

cols = st.columns(5)

cols[0].metric("Usable indicators", current)
cols[1].metric("Good", good)
cols[2].metric("Okay", okay)
cols[3].metric("Poor", poor)
cols[4].metric("Stale / Missing", stale + missing)

st.caption(
    "Only indicators with non-stale observations are included "
    "in the performance summary. Missing and stale indicators "
    "are excluded. These classifications are analytical "
    "heuristics, not official government targets."
)


# ============================================================
# 11. DATA QUALITY OVERVIEW
# ============================================================

st.subheader("Data quality overview")

quality_rows = []

for key, cfg in METRICS.items():

    row = latest_observation(key)

    if row is None:
        quality_rows.append({
            "Indicator": cfg["name"],
            "Latest observation": "Unavailable",
            "Data freshness": "Missing",
            "Performance": "Not assessed",
            "Source": cfg["source"]
        })
        continue

    fresh_label, fresh_icon, age = freshness(row["date"])

    if fresh_label == "Stale":
        performance = "Not assessed"
    else:
        performance, _ = classify(
            key,
            float(row["value"])
        )

    quality_rows.append({
        "Indicator": cfg["name"],
        "Latest observation": row["date"].strftime("%Y-%m-%d"),
        "Data freshness": f"{fresh_icon} {fresh_label}",
        "Performance": performance,
        "Source": row.get("source", cfg["source"])
    })

quality_df = pd.DataFrame(quality_rows)

st.dataframe(
    quality_df,
    use_container_width=True,
    hide_index=True
)


# ============================================================
# 12. ECONOMIC PERFORMANCE SCORECARD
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
        (key, cfg)
        for key, cfg in METRICS.items()
        if cfg["category"] == category
    ]

    columns = st.columns(2)

    for i, (key, cfg) in enumerate(category_metrics):

        row = latest_observation(key)

        with columns[i % 2]:

            st.markdown(f"### {cfg['name']}")

            if row is None:
                st.warning("No published observation available.")
                continue

            value = float(row["value"])

            fresh_label, fresh_icon, age = freshness(row["date"])

            if fresh_label == "Stale":
                performance = "Not assessed"
                emoji = "⚪"
            else:
                performance, emoji = classify(
                    key,
                    value
                )

            st.metric(
                "Latest published value",
                f"{value:,.2f} {cfg['unit']}"
            )

            st.write(f"{emoji} **Performance: {performance}**")
            st.write(f"{fresh_icon} **Data freshness: {fresh_label}**")

            st.caption(
                f"Observation: {row['date'].date()} | "
                f"Approximately {age} days old"
            )

            if fresh_label == "Stale":
                st.error(
                    "Historical observation only. "
                    "Excluded from the executive assessment."
                )
            else:
                st.write(
                    f"**Direction:** {calculate_trend(key)}"
                )

            st.caption(
                f"Good: {cfg['good']} | "
                f"Okay: {cfg['okay']} | "
                f"Poor: {cfg['poor']}"
            )

            with st.expander("Why this matters and data details"):

                st.write(cfg["meaning"])
                st.write(f"**Unit:** {cfg['unit']}")
                st.write(f"**Frequency:** {cfg['frequency']}")
                st.write(
                    f"**Source:** {row.get('source', cfg['source'])}"
                )
                st.write(f"**Series code:** `{cfg['code']}`")

                if "source_url" in row:
                    st.write(f"**Source URL:** {row['source_url']}")

    st.divider()


# ============================================================
# 13. GOVERNMENT FINANCE & FISCAL POSITION
# ============================================================

st.header("Government Finance & Fiscal Position")

st.caption(
    "Source: IMF General Government Operations (GGO). "
    "Monetary values are converted from millions to billions of AED."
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
        ggo["indicator_code"].isin(
            verified_indicators.keys()
        )
    ].copy()

    fiscal["indicator_name"] = fiscal[
        "indicator_code"
    ].map(verified_indicators)

    frequency = st.radio(
        "Reporting frequency",
        ["Quarterly", "Annual"],
        horizontal=True,
        key="ggo_frequency"
    )

    fiscal = fiscal[
        fiscal["frequency"].astype(str).str.lower()
        == frequency.lower()
    ].copy()

    if fiscal.empty:

        st.warning(
            f"No verified {frequency.lower()} government finance "
            "observations were found."
        )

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

                if metric not in row.index:
                    return None

                value = row[metric]

                if pd.isna(value):
                    return None

                return float(value)


            revenue = get_value(latest, "Revenue")
            expense = get_value(latest, "Expense")

            operating_balance = None

            if revenue is not None and expense is not None:
                operating_balance = revenue - expense


            # ------------------------------------------------
            # YEAR-ON-YEAR GROWTH
            # ------------------------------------------------

            def calculate_yoy(metric):

                if metric not in pivot.columns:
                    return None

                periods_back = 4 if frequency == "Quarterly" else 1

                current_index = len(pivot) - 1
                previous_index = current_index - periods_back

                if previous_index < 0:
                    return None

                current_value = pivot.iloc[current_index][metric]
                previous_value = pivot.iloc[previous_index][metric]

                if pd.isna(current_value) or pd.isna(previous_value):
                    return None

                if previous_value == 0:
                    return None

                return (
                    (float(current_value) / float(previous_value)) - 1
                ) * 100


            revenue_growth = calculate_yoy("Revenue")
            expense_growth = calculate_yoy("Expense")


            # ------------------------------------------------
            # FISCAL PERFORMANCE CARDS
            # ------------------------------------------------

            st.subheader("Fiscal Performance")

            st.caption(
                f"Latest observation: {latest['time_period']}"
            )

            c1, c2, c3, c4 = st.columns(4)

            if revenue is not None:
                c1.metric(
                    "Government Revenue",
                    f"AED {revenue:,.2f} bn",
                    (
                        f"{revenue_growth:+.2f}% YoY"
                        if revenue_growth is not None
                        else None
                    )
                )

            if expense is not None:
                c2.metric(
                    "Government Expense",
                    f"AED {expense:,.2f} bn",
                    (
                        f"{expense_growth:+.2f}% YoY"
                        if expense_growth is not None
                        else None
                    )
                )

            if operating_balance is not None:
                c3.metric(
                    "Revenue - Expense",
                    f"AED {operating_balance:,.2f} bn"
                )

            if (
                operating_balance is not None
                and revenue is not None
                and revenue != 0
            ):
                balance_margin = (
                    operating_balance / revenue
                ) * 100

                c4.metric(
                    "Revenue less Expense / Revenue",
                    f"{balance_margin:.2f}%"
                )

            st.caption(
                "Revenue minus expense is an operating-balance proxy, "
                "not the overall fiscal balance. It excludes the "
                "separate treatment of net acquisition of non-financial "
                "assets. Do not interpret it as the government's "
                "complete fiscal surplus."
            )


            # ------------------------------------------------
            # REVENUE VS EXPENDITURE
            # ------------------------------------------------

            st.divider()
            st.subheader("Government Revenue vs Expenditure")

            total_columns = [
                metric for metric in ["Revenue", "Expense"]
                if metric in pivot.columns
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
                    yaxis_title="AED billions",
                    hovermode="x unified"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )


            # ------------------------------------------------
            # OPERATING BALANCE
            # ------------------------------------------------

            st.divider()
            st.subheader("Government Operating Balance")

            if (
                "Revenue" in pivot.columns
                and "Expense" in pivot.columns
            ):

                balance_data = pivot.copy()

                balance_data["Operating Balance"] = (
                    balance_data["Revenue"]
                    - balance_data["Expense"]
                )

                fig = px.bar(
                    balance_data,
                    x="date",
                    y="Operating Balance",
                    hover_data=["time_period"],
                    title="Revenue Less Expense"
                )

                fig.add_hline(
                    y=0,
                    line_dash="dash"
                )

                fig.update_layout(
                    height=350,
                    xaxis_title="Period",
                    yaxis_title="AED billions"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )


            # ------------------------------------------------
            # REVENUE COMPOSITION
            # ------------------------------------------------

            st.divider()
            st.subheader("Government Revenue Composition")

            components = [
                "Taxes",
                "Other revenue",
                "Social contributions",
                "Grants received"
            ]

            available_components = [
                metric for metric in components
                if metric in pivot.columns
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
                    yaxis_title="AED billions",
                    hovermode="x unified"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )


            # ------------------------------------------------
            # REVENUE BREAKDOWN TABLE
            # ------------------------------------------------

            st.subheader("Latest Revenue Breakdown")

            breakdown = []

            for metric in available_components:

                value = get_value(latest, metric)

                if value is not None:

                    share = (
                        value / revenue * 100
                        if revenue is not None and revenue != 0
                        else None
                    )

                    breakdown.append({
                        "Revenue Category": metric,
                        "AED Billions": round(value, 2),
                        "Share of Revenue (%)": (
                            round(share, 2)
                            if share is not None
                            else None
                        )
                    })

            if breakdown:

                st.dataframe(
                    pd.DataFrame(breakdown),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "Revenue Category": st.column_config.TextColumn(
                            "Revenue Category",
                            width="large"
                        ),
                        "AED Billions": st.column_config.NumberColumn(
                            "Value (AED bn)",
                            format="%.2f"
                        ),
                        "Share of Revenue (%)": st.column_config.NumberColumn(
                            "Share of Revenue",
                            format="%.2f%%"
                        )
                    }
                )


            # ------------------------------------------------
            # YEAR-ON-YEAR GROWTH CHART
            # ------------------------------------------------

            st.divider()
            st.subheader("Revenue and Expenditure Growth")

            growth_data = pivot.copy()

            for metric in ["Revenue", "Expense"]:

                if metric in growth_data.columns:

                    periods_back = (
                        4 if frequency == "Quarterly" else 1
                    )

                    growth_data[
                        f"{metric} Growth (%)"
                    ] = (
                        growth_data[metric].pct_change(
                            periods=periods_back,
                            fill_method=None
                        ) * 100
                    )

            growth_columns = [
                col for col in [
                    "Revenue Growth (%)",
                    "Expense Growth (%)"
                ]
                if col in growth_data.columns
            ]

            if growth_columns:

                growth_chart = growth_data.melt(
                    id_vars=["date", "time_period"],
                    value_vars=growth_columns,
                    var_name="Indicator",
                    value_name="Growth (%)"
                )

                fig = px.line(
                    growth_chart,
                    x="date",
                    y="Growth (%)",
                    color="Indicator",
                    markers=True,
                    hover_data=["time_period"],
                    title="Year-on-Year Growth"
                )

                fig.add_hline(
                    y=0,
                    line_dash="dash"
                )

                fig.update_layout(
                    height=350,
                    xaxis_title="Period",
                    yaxis_title="Growth (%)"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )


            # ------------------------------------------------
            # UNDERLYING DATA
            # ------------------------------------------------

            st.divider()

            with st.expander(
                "View underlying IMF Government Finance observations"
            ):

                st.dataframe(
                    pivot.sort_values(
                        "date",
                        ascending=False
                    ),
                    use_container_width=True,
                    hide_index=True
                )

            st.caption(
                "Source: IMF General Government Operations (GGO). "
                "Original observations are in millions of AED and "
                "converted to billions for presentation. "
                "Only six indicators with verified names are displayed. "
                "Unmapped series are excluded pending metadata verification. "
                "The dataset is a downloaded snapshot and is not yet "
                "automatically refreshed."
            )


# ============================================================
# 14. HISTORICAL ECONOMIC TRENDS
# ============================================================

st.divider()
st.header("Historical Economic Trends")

for key, cfg in METRICS.items():

    series = view[
        view["metric"] == key
    ].sort_values("date")

    with st.expander(
        cfg["name"],
        expanded=key in [
            "gdp_growth",
            "inflation",
            "unemployment"
        ]
    ):

        if series.empty:
            st.info("No observations available for this period.")
            continue

        fig = px.line(
            series,
            x="date",
            y="value",
            markers=True,
            title=cfg["name"],
            hover_data=["source"]
        )

        fig.update_layout(
            xaxis_title="Observation date",
            yaxis_title=cfg["unit"],
            height=350,
            hovermode="x unified",
            xaxis={
                "tickformat": "%Y",
                "type": "date"
            }
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        last = series.iloc[-1]

        st.caption(
            f"Units: {cfg['unit']} | "
            f"Frequency: {cfg['frequency']} | "
            f"Source: {last.get('source', cfg['source'])} | "
            f"Latest observation: {last['date'].date()}"
        )

        st.write(cfg["meaning"])


# ============================================================
# 15. METHODOLOGY
# ============================================================

st.divider()
st.header("Methodology and Definitions")

with st.expander("Economic indicator methodology"):

    st.markdown("""
    **GDP growth:** Annual percentage change in real GDP.
    Published by the World Bank. No additional growth calculation
    is performed.

    **Inflation:** Annual percentage change in consumer prices.
    This is not the CPI index level.

    **Unemployment:** World Bank modeled ILO estimate.

    **Government debt:** Central government debt as a percentage
    of GDP. Not equivalent to consolidated general government debt.

    **Current account:** Current account balance as a percentage
    of GDP.

    **FDI:** Net foreign direct investment inflows as a percentage
    of GDP.

    **Exchange rate:** No exchange rate is currently charted.
    If introduced, use AED per 1 USD (AED/USD).
    The UAE dirham is pegged at approximately AED 3.6725 per USD.

    **Index rebasing:** No indices are rebased.

    **Data frequency:** Most World Bank observations are annual.
    Daily pipeline execution does not mean daily statistical updates.

    **Data freshness:** Current means no more than two years old;
    Aging means two to three years; Stale means more than three years.
    These are dashboard monitoring conventions, not official
    publication-quality assessments.

    **Performance thresholds:** Good/Okay/Poor classifications
    are simplified analytical heuristics, not official UAE
    government targets or credit ratings.

    **Government finance:** IMF General Government Operations
    observations are displayed separately by reporting frequency.
    Monetary values are converted from millions to billions of AED.
    Revenue less expense is an operating-balance proxy, not the
    complete fiscal balance.
    """)


# ============================================================
# 16. DOWNLOAD DATA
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
        json.dumps(
            refresh,
            indent=2
        ).encode("utf-8"),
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
# 17. FOOTER
# ============================================================

st.divider()

st.caption(
    "UAE Economic Intelligence Monitor | "
    "World Bank | FCSC | Central Bank of the UAE | IMF"
)
