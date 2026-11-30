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

st.set_page_config(
    page_title="UAE Economic Monitor",
    page_icon="🇦🇪",
    layout="wide"
)

# ============================================================
# 2. ECONOMIC INDICATORS
# ============================================================

METRICS = {

    "gdp_growth": {
        "name": "Real GDP growth",
        "unit": "% year-on-year",
        "frequency": "Annual",
        "source": "World Bank - World Development Indicators",
        "code": "NY.GDP.MKTP.KD.ZG",
        "kind": "higher",
        "good": "Above 3%",
        "okay": "1% to 3%",
        "poor": "Below 1% or negative",
        "meaning": (
            "Measures how quickly the UAE economy is expanding. "
            "Strong growth generally supports employment, incomes, "
            "business investment and consumer spending."
        )
    },

    "non_oil_growth": {
        "name": "Non-oil GDP growth",
        "unit": "% year-on-year",
        "frequency": "Annual",
        "source": "UAE Federal Competitiveness and Statistics Centre",
        "code": "FCSC official series",
        "kind": "higher",
        "good": "Above 4%",
        "okay": "2% to 4%",
        "poor": "Below 2% or negative",
        "meaning": (
            "Measures economic growth outside the oil sector. "
            "Strong non-oil growth indicates diversification into "
            "tourism, manufacturing, logistics, finance and trade."
        )
    },

    "inflation": {
        "name": "Consumer price inflation",
        "unit": "% year-on-year",
        "frequency": "Annual",
        "source": "World Bank - World Development Indicators",
        "code": "FP.CPI.TOTL.ZG",
        "kind": "inflation",
        "good": "0% to 2%",
        "okay": "2% to 4%",
        "poor": "Above 4% or negative",
        "meaning": (
            "Measures how quickly consumer prices increase. "
            "High inflation reduces purchasing power and increases "
            "household and business costs."
        )
    },

    "unemployment": {
        "name": "Unemployment rate",
        "unit": "% of labour force",
        "frequency": "Annual",
        "source": "World Bank - World Development Indicators",
        "code": "SL.UEM.TOTL.ZS",
        "kind": "lower",
        "good": "Below 3%",
        "okay": "3% to 5%",
        "poor": "Above 5%",
        "meaning": (
            "Measures the share of the labour force actively "
            "looking for work but unable to find employment. "
            "Higher unemployment can weaken household income "
            "and consumer spending."
        )
    },

    "government_debt": {
        "name": "Central government debt",
        "unit": "% of GDP",
        "frequency": "Annual",
        "source": "World Bank - World Development Indicators",
        "code": "GC.DOD.TOTL.GD.ZS",
        "kind": "lower",
        "good": "Below 40%",
        "okay": "40% to 60%",
        "poor": "Above 60%",
        "meaning": (
            "Compares central government debt with the size of "
            "the economy. Higher debt can increase interest costs "
            "and reduce future fiscal flexibility. This is not "
            "the same as consolidated UAE general government debt."
        )
    },

    "current_account": {
        "name": "Current account balance",
        "unit": "% of GDP",
        "frequency": "Annual",
        "source": "World Bank - World Development Indicators",
        "code": "BN.CAB.XOKA.GD.ZS",
        "kind": "higher",
        "good": "Surplus above 3%",
        "okay": "0% to 3%",
        "poor": "Deficit below 0%",
        "meaning": (
            "Measures the UAE's external economic balance, "
            "including trade, services, income and transfers. "
            "A surplus means more money is earned from external "
            "transactions than is spent."
        )
    },

    "policy_rate": {
        "name": "CBUAE base rate",
        "unit": "% per annum",
        "frequency": "As announced",
        "source": "Central Bank of the UAE",
        "code": "CBUAE official series",
        "kind": "context",
        "good": "Context-dependent",
        "okay": "Context-dependent",
        "poor": "Context-dependent",
        "meaning": (
            "Influences borrowing costs across the economy. "
            "The UAE dirham is pegged to the US dollar, so "
            "UAE monetary policy generally follows US Federal "
            "Reserve interest-rate movements."
        )
    },

    "fdi": {
        "name": "Net FDI inflows",
        "unit": "% of GDP",
        "frequency": "Annual",
        "source": "World Bank - World Development Indicators",
        "code": "BX.KLT.DINV.WD.GD.ZS",
        "kind": "higher",
        "good": "Above 3%",
        "okay": "1% to 3%",
        "poor": "Below 1% or net outflows",
        "meaning": (
            "Measures net foreign direct investment relative "
            "to GDP. Strong inflows can bring capital, technology, "
            "employment and international business connections."
        )
    }
}


# ============================================================
# 3. DATA LOADING
# ============================================================

def load_data():

    if not OBS_FILE.exists():
        return pd.DataFrame()

    try:

        df = pd.read_csv(OBS_FILE)

        if df.empty:
            return pd.DataFrame()

        required = {"metric", "date", "value"}

        if not required.issubset(df.columns):
            st.error("Observations CSV has missing required columns.")
            return pd.DataFrame()

        df["date"] = pd.to_datetime(
            df["date"], errors="coerce"
        )

        df["value"] = pd.to_numeric(
            df["value"], errors="coerce"
        )

        df = df.dropna(
            subset=["date", "value", "metric"]
        )

        return df.sort_values(["metric", "date"])

    except Exception as e:

        st.error(f"Unable to load observations: {e}")

        return pd.DataFrame()


def load_status():

    if not META_FILE.exists():
        return {}

    try:

        return json.loads(
            META_FILE.read_text()
        )

    except Exception:

        return {}


# ============================================================
# 4. PERFORMANCE CLASSIFICATION
# ============================================================

def classify(metric, value):

    if metric == "gdp_growth":

        if value > 3:
            return "Good", "🟢"

        elif value >= 1:
            return "Okay", "🟡"

        return "Poor", "🔴"

    if metric == "non_oil_growth":

        if value > 4:
            return "Good", "🟢"

        elif value >= 2:
            return "Okay", "🟡"

        return "Poor", "🔴"

    if metric == "inflation":

        if 0 <= value <= 2:
            return "Good", "🟢"

        elif 0 <= value <= 4:
            return "Okay", "🟡"

        return "Poor", "🔴"

    if metric == "unemployment":

        if value < 3:
            return "Good", "🟢"

        elif value <= 5:
            return "Okay", "🟡"

        return "Poor", "🔴"

    if metric == "government_debt":

        if value < 40:
            return "Good", "🟢"

        elif value <= 60:
            return "Okay", "🟡"

        return "Poor", "🔴"

    if metric == "current_account":

        if value > 3:
            return "Good", "🟢"

        elif value >= 0:
            return "Okay", "🟡"

        return "Poor", "🔴"

    if metric == "fdi":

        if value > 3:
            return "Good", "🟢"

        elif value >= 1:
            return "Okay", "🟡"

        return "Poor", "🔴"

    return "Context-dependent", "⚪"


# ============================================================
# 5. LATEST OBSERVATIONS
# ============================================================

def latest_observation(df, metric):

    series = df[
        df["metric"] == metric
    ].sort_values("date")

    if series.empty:
        return None

    return series.iloc[-1]


def trend_direction(df, metric):

    series = df[
        df["metric"] == metric
    ].sort_values("date")

    if len(series) < 2:
        return "Insufficient history"

    previous = float(series.iloc[-2]["value"])
    latest = float(series.iloc[-1]["value"])

    change = latest - previous

    if abs(change) < 0.01:
        return "Stable"

    if metric in ["inflation", "unemployment", "government_debt"]:

        return "Improving" if change < 0 else "Deteriorating"

    if metric in ["gdp_growth", "non_oil_growth", "fdi", "current_account"]:

        return "Improving" if change > 0 else "Deteriorating"

    return "Changed"


# ============================================================
# 6. DASHBOARD HEADER
# ============================================================

st.title("🇦🇪 UAE Economic Monitor")

st.caption(
    "Macroeconomic intelligence dashboard | "
    "Official and internationally comparable economic indicators"
)

df = load_data()
refresh = load_status()

if df.empty:

    st.error(
        "No observations available. Check data/observations.csv "
        "in your GitHub repository."
    )

    st.stop()


# ============================================================
# 7. REFRESH STATUS
# ============================================================

st.subheader("Data refresh status")

c1, c2, c3 = st.columns(3)

c1.metric(
    "Last successful refresh (UTC)",
    refresh.get(
        "last_successful_refresh_utc",
        "Not recorded"
    )
)

c2.metric(
    "Latest observation",
    refresh.get(
        "latest_observation_date",
        "Not available"
    )
)

c3.metric(
    "Pipeline status",
    refresh.get(
        "status",
        "Unknown"
    )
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
# 8. SIDEBAR CONTROLS
# ============================================================

st.sidebar.title("Dashboard controls")

min_date = df["date"].min()
max_date = df["date"].max()

default_start = max(
    min_date,
    max_date - pd.DateOffset(years=10)
)

date_range = st.sidebar.slider(
    "Historical sample period",
    min_value=min_date.date(),
    max_value=max_date.date(),
    value=(
        default_start.date(),
        max_date.date()
    ),
    format="YYYY-MM-DD"
)

selected_start = pd.Timestamp(date_range[0])

selected_end = (
    pd.Timestamp(date_range[1])
    + pd.Timedelta(days=1)
)

view = df[
    (df["date"] >= selected_start)
    & (df["date"] < selected_end)
].copy()

st.sidebar.divider()

st.sidebar.caption(
    "The slider changes the historical chart period. "
    "Latest KPI values always use the latest available observation."
)


# ============================================================
# 9. EXECUTIVE ECONOMIC SUMMARY
# ============================================================

st.subheader("Executive economic overview")

good_count = 0
okay_count = 0
poor_count = 0
available_count = 0

for key, cfg in METRICS.items():

    if cfg["kind"] == "context":
        continue

    row = latest_observation(df, key)

    if row is None:
        continue

    available_count += 1

    label, emoji = classify(
        key,
        float(row["value"])
    )

    if label == "Good":
        good_count += 1

    elif label == "Okay":
        okay_count += 1

    elif label == "Poor":
        poor_count += 1


a, b, c, d = st.columns(4)

a.metric("Indicators available", available_count)

b.metric("Good", good_count)

c.metric("Needs monitoring", okay_count)

d.metric("Requires attention", poor_count)

st.caption(
    "Classifications use simplified analytical thresholds. "
    "They are not official UAE government targets or credit ratings. "
    "The indicators are not combined into a single economic score."
)


# ============================================================
# 10. ECONOMIC SCORECARD
# ============================================================

st.divider()

st.subheader("Economic scorecard")

cols = st.columns(4)

for i, (key, cfg) in enumerate(METRICS.items()):

    row = latest_observation(df, key)

    with cols[i % 4]:

        st.markdown(f"### {cfg['name']}")

        if row is None:

            st.metric(
                "Latest observation",
                "N/A"
            )

            st.warning(
                "No published observation available. "
                "Check source availability."
            )

        else:

            value = float(row["value"])

            label, emoji = classify(
                key,
                value
            )

            st.metric(
                "Latest value",
                f"{value:,.2f} {cfg['unit']}"
            )

            st.caption(
                f"{emoji} **{label}**"
            )

            st.caption(
                f"Observation date: {row['date'].date()}"
            )

            direction = trend_direction(df, key)

            st.caption(
                f"Trend: **{direction}**"
            )

        st.caption(
            f"🟢 Good: {cfg['good']}"
        )

        st.caption(
            f"🟡 Okay: {cfg['okay']}"
        )

        st.caption(
            f"🔴 Poor: {cfg['poor']}"
        )

        with st.expander("Why this matters"):

            st.write(cfg["meaning"])

            st.write(f"**Unit:** {cfg['unit']}")

            st.write(f"**Frequency:** {cfg['frequency']}")

            st.write(f"**Source:** {cfg['source']}")

            st.write(f"**Series code:** `{cfg['code']}`")

            if row is not None:

                st.write(
                    f"**Latest observation:** {row['date'].date()}"
                )

                if "source_url" in row:

                    st.write(
                        f"**Source URL:** {row['source_url']}"
                    )


# ============================================================
# 11. HISTORICAL ECONOMIC TRENDS
# ============================================================

st.divider()

st.subheader("Historical economic trends")

for key, cfg in METRICS.items():

    series = view[
        view["metric"] == key
    ].sort_values("date")

    with st.expander(
        f"{cfg['name']} | Historical trend",
        expanded=key in [
            "gdp_growth",
            "inflation",
            "unemployment"
        ]
    ):

        if series.empty:

            st.info(
                "No observations available in the selected period."
            )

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
            hovermode="x unified"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        latest = series.iloc[-1]

        st.caption(
            f"Units: {cfg['unit']} | "
            f"Frequency: {cfg['frequency']} | "
            f"Source: {cfg['source']} | "
            f"Latest observation: {latest['date'].date()}"
        )

        st.write(cfg["meaning"])


# ============================================================
# 12. DATA METHODOLOGY
# ============================================================

st.divider()

st.subheader("Data methodology and interpretation")

with st.expander("How to interpret this dashboard"):

    st.markdown("""
    **GDP growth**

    Annual percentage change in real GDP, as published by the World Bank.
    Higher growth generally indicates economic expansion.

    **Inflation**

    Annual percentage change in consumer prices.
    This is an inflation rate, not the CPI index level.

    **Unemployment**

    Percentage of the total labour force unemployed.
    This series uses the World Bank's modeled ILO estimate.

    **Government debt**

    Central government debt as a percentage of GDP.
    This must not be confused with consolidated general government debt.

    **Current account**

    Current account balance expressed as a percentage of GDP.
    Positive values represent a surplus; negative values represent a deficit.

    **FDI**

    Net foreign direct investment inflows as a percentage of GDP.
    Negative values can indicate net outflows.

    **Exchange rate**

    No exchange-rate chart is currently included.
    If introduced, quotation will be AED per 1 USD (AED/USD).
    The UAE dirham is pegged at approximately AED 3.6725 per USD.

    **Index rebasing**

    No indices are rebased in this dashboard.
    Published growth rates and GDP ratios are shown in their original units.

    **Frequency**

    World Bank observations are annual.
    Daily pipeline refreshes do not mean the underlying economic
    statistics are updated daily.

    **Performance classifications**

    Good/Okay/Poor thresholds are simplified analytical heuristics.
    They are not official UAE government targets.
    """)


# ============================================================
# 13. DOWNLOAD DATA
# ============================================================

st.divider()

st.subheader("Download economic data")

with st.expander("Download source observations and metadata"):

    st.download_button(
        "Download observations CSV",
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


# ============================================================
# 14. FOOTER
# ============================================================

st.divider()

st.caption(
    "UAE Economic Monitor | Data sources: World Bank, "
    "Federal Competitiveness and Statistics Centre, "
    "Central Bank of the UAE. "
    "Source availability and publication schedules vary."
)
