from pathlib import Path
import json
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
OBS_FILE = DATA_DIR / "observations.csv"
META_FILE = DATA_DIR / "refresh_status.json"

st.set_page_config(page_title="UAE Economy Monitor", page_icon="🇦🇪", layout="wide")

METRICS = {
    "gdp_growth": {
        "name": "Real GDP growth", "unit": "% year-on-year", "frequency": "Annual",
        "source": "IMF World Economic Outlook (WEO)", "kind": "higher",
        "good": "Above 3%", "okay": "1% to 3%", "poor": "Below 1% or negative",
        "meaning": "Shows how quickly the whole economy is expanding. Strong growth usually supports jobs, incomes and business activity.",
        "code": "NGDP_RPCH"
    },
    "non_oil_growth": {
        "name": "Non-oil GDP growth", "unit": "% year-on-year", "frequency": "Annual",
        "source": "UAE Federal Competitiveness and Statistics Centre (FCSC)", "kind": "higher",
        "good": "Above 4%", "okay": "2% to 4%", "poor": "Below 2% or negative",
        "meaning": "Shows whether sectors outside oil—such as tourism, trade, finance and manufacturing—are expanding. Sustained growth makes the economy less dependent on oil.",
        "code": "FCSC manual series"
    },
    "inflation": {
        "name": "Consumer price inflation", "unit": "% year-on-year", "frequency": "Annual",
        "source": "IMF World Economic Outlook (WEO)", "kind": "inflation",
        "good": "0% to 2%", "okay": "2% to 4%", "poor": "Above 4% or deflation below 0%",
        "meaning": "Measures how quickly the typical basket of goods and services becomes more expensive. High inflation reduces purchasing power and raises business costs.",
        "code": "PCPIPCH"
    },
    "unemployment": {
        "name": "Unemployment rate", "unit": "% of labour force", "frequency": "Annual",
        "source": "World Bank, World Development Indicators", "kind": "lower",
        "good": "Below 3%", "okay": "3% to 5%", "poor": "Above 5%",
        "meaning": "Shows the share of people in the labour force who are actively looking for work but cannot find a job. Higher unemployment can weaken household income and demand.",
        "code": "SL.UEM.TOTL.ZS"
    },
    "government_debt": {
        "name": "General government gross debt", "unit": "% of GDP", "frequency": "Annual",
        "source": "IMF World Economic Outlook (WEO)", "kind": "lower",
        "good": "Below 40%", "okay": "40% to 60%", "poor": "Above 60%",
        "meaning": "Compares public debt with the size of the economy. Higher debt can increase future interest costs and reduce room for government spending. UAE emirate-level and federal coverage can differ across sources.",
        "code": "GGXWDG_NGDP"
    },
    "current_account": {
        "name": "Current account balance", "unit": "% of GDP", "frequency": "Annual",
        "source": "IMF World Economic Outlook (WEO)", "kind": "higher",
        "good": "Surplus above 3%", "okay": "0% to 3%", "poor": "Deficit below 0%",
        "meaning": "Summarises trade in goods and services, income and transfers with the rest of the world. A surplus means the country earns more from these external transactions than it spends.",
        "code": "BCA_NGDPD"
    },
    "policy_rate": {
        "name": "CBUAE base rate", "unit": "% per annum", "frequency": "As announced / daily policy setting",
        "source": "Central Bank of the UAE (CBUAE); manual official-source CSV input", "kind": "context",
        "good": "Context-dependent", "okay": "Context-dependent", "poor": "Context-dependent",
        "meaning": "Influences short-term borrowing costs and tracks the UAE's monetary-policy stance. Because the dirham is pegged to the US dollar, the rate generally moves in line with US Federal Reserve policy. There is no universally good or bad level.",
        "code": "Manual official series"
    },
    "fdi": {
        "name": "Net FDI inflows", "unit": "% of GDP", "frequency": "Annual",
        "source": "World Bank, World Development Indicators", "kind": "higher",
        "good": "Above 3%", "okay": "1% to 3%", "poor": "Below 1% or net outflows",
        "meaning": "Measures net foreign direct investment relative to the economy. Strong inflows can bring capital, technology, jobs and international business links.",
        "code": "BX.KLT.DINV.WD.GD.ZS"
    },
}

def load_data():
    """
    Load the latest economic observations directly from GitHub.
    Avoid caching empty datasets when the pipeline has not yet run.
    """

    if not OBS_FILE.exists():
        st.warning(f"Data file not found: {OBS_FILE}")
        return pd.DataFrame()

    try:
        df = pd.read_csv(OBS_FILE)

        if df.empty:
            return pd.DataFrame()

        required_columns = {"metric", "date", "value"}

        missing = required_columns - set(df.columns)

        if missing:
            st.error(f"Missing CSV columns: {missing}")
            return pd.DataFrame()

        df["date"] = pd.to_datetime(
            df["date"], errors="coerce"
        )

        df["value"] = pd.to_numeric(
            df["value"], errors="coerce"
        )

        df = df.dropna(subset=["date", "value"])

        return df

    except Exception as e:
        st.error(f"Unable to load economic observations: {e}")
        return pd.DataFrame()

def load_status():
    if META_FILE.exists():
        try:
            return json.loads(META_FILE.read_text())
        except Exception:
            pass
    return {}

def status_for(metric, value):
    cfg = METRICS[metric]
    kind = cfg["kind"]
    if kind == "context":
        return "Context-dependent", "⚪"
    if kind == "higher":
        if metric == "current_account":
            return ("Good", "🟢") if value > 3 else (("Okay", "🟡") if value >= 0 else ("Poor", "🔴"))
        if metric == "gdp_growth":
            return ("Good", "🟢") if value > 3 else (("Okay", "🟡") if value >= 1 else ("Poor", "🔴"))
        if metric == "non_oil_growth":
            return ("Good", "🟢") if value > 4 else (("Okay", "🟡") if value >= 2 else ("Poor", "🔴"))
        if metric == "fdi":
            return ("Good", "🟢") if value > 3 else (("Okay", "🟡") if value >= 1 else ("Poor", "🔴"))
    if kind == "lower":
        if metric == "unemployment":
            return ("Good", "🟢") if value < 3 else (("Okay", "🟡") if value <= 5 else ("Poor", "🔴"))
        if metric == "government_debt":
            return ("Good", "🟢") if value < 40 else (("Okay", "🟡") if value <= 60 else ("Poor", "🔴"))
    if kind == "inflation":
        return ("Good", "🟢") if 0 <= value <= 2 else (("Okay", "🟡") if 2 < value <= 4 else ("Poor", "🔴"))
    return ("Review", "⚪")

st.title("🇦🇪 UAE Economic Monitor")
st.caption("A simple macroeconomic dashboard. Values are shown with their own observation dates; the refresh timestamp is reported separately.")

df = load_data()
refresh = load_status()

c1, c2, c3 = st.columns(3)
c1.metric("Last successful data refresh (UTC)", refresh.get("last_successful_refresh_utc", "Not yet recorded"))
c2.metric("Latest observation in dataset", refresh.get("latest_observation_date", "Not available"))
c3.metric("Refresh result", refresh.get("status", "No refresh record"))

if refresh.get("warnings"):
    with st.expander("Data quality notes / warnings", expanded=False):
        for warning in refresh["warnings"]:
            st.warning(warning)

if df.empty:
    st.error("No observations found. Run `python data_pipeline.py` locally or wait for the GitHub Actions refresh.")
    st.stop()

# Default sample window: 10 years of context, or all available data if shorter.
max_date = df["date"].max()
min_available = df["date"].min()
default_start = max(min_available, max_date - pd.DateOffset(years=10))
st.sidebar.header("Dashboard controls")
date_range = st.sidebar.slider(
    "Sample period",
    min_value=min_available.date(),
    max_value=max_date.date(),
    value=(default_start.date(), max_date.date()),
    format="YYYY-MM-DD"
)
show_forecasts = st.sidebar.checkbox("Show IMF forecast observations", value=False)
selected_start = pd.Timestamp(date_range[0])
selected_end = pd.Timestamp(date_range[1]) + pd.Timedelta(days=1)

view = df[(df["date"] >= selected_start) & (df["date"] < selected_end)].copy()
if not show_forecasts and "status_type" in view.columns:
    view = view[view["status_type"].fillna("actual").str.lower() != "forecast"]

st.subheader("Economic scorecard")
cols = st.columns(4)
for i, (key, cfg) in enumerate(METRICS.items()):
    series = view[view["metric"] == key].sort_values("date")
    latest_all = df[df["metric"] == key].sort_values("date")
    with cols[i % 4]:
        st.markdown(f"**{cfg['name']}**")
        if series.empty:
            st.metric("Latest value in selected period", "N/A")
            st.caption("No data in this period. For manual indicators, populate the template CSV.")
        else:
            row = series.iloc[-1]
            label, emoji = status_for(key, float(row["value"]))
            st.metric("Latest value", f"{row['value']:,.2f} {cfg['unit']}")
            st.caption(f"{emoji} **{label}** · Observation: {row['date'].date()}")
        st.caption(f"**Good:** {cfg['good']}  \n**Okay:** {cfg['okay']}  \n**Poor:** {cfg['poor']}")
        with st.expander("Why this matters / data details"):
            st.write(cfg["meaning"])
            st.write(f"**Unit:** {cfg['unit']}")
            st.write(f"**Frequency:** {cfg['frequency']}")
            st.write(f"**Source:** {cfg['source']}")
            st.write(f"**Series code:** `{cfg['code']}`")
            if not latest_all.empty:
                st.write(f"**Latest available observation:** {latest_all.iloc[-1]['date'].date()}")
                st.write(f"**Observation source URL:** {latest_all.iloc[-1].get('source_url', '')}")

st.divider()
st.subheader("Economic trends")
for key, cfg in METRICS.items():
    series = view[view["metric"] == key].sort_values("date")
    with st.expander(f"{cfg['name']} — trend, units and source", expanded=(key in ["gdp_growth", "non_oil_growth", "inflation"])):
        if series.empty:
            st.info("No observations available for this indicator in the selected period.")
            continue
        fig = px.line(series, x="date", y="value", markers=True,
                      title=cfg["name"], hover_data=["source", "status_type"])
        fig.update_layout(xaxis_title="Observation date", yaxis_title=cfg["unit"], height=320)
        st.plotly_chart(fig, use_container_width=True)
        last = series.iloc[-1]
        st.caption(
            f"**Units:** {cfg['unit']} · **Frequency:** {cfg['frequency']} · "
            f"**Source:** {cfg['source']} · **Latest observation:** {last['date'].date()} · "
            f"**Value:** {last['value']:,.2f}"
        )
        st.write(cfg["meaning"])

st.divider()
st.subheader("Data methodology")
st.markdown("""
- **Growth rates:** GDP and non-oil GDP growth are annual percentage changes as published by the source. The pipeline does not calculate growth again.
- **Inflation:** IMF average consumer-price inflation, annual percentage change. This is not a monthly CPI index level.
- **Debt and current account:** Ratios expressed as a percentage of GDP, as published by the IMF.
- **FDI:** World Bank net FDI inflows as a percentage of GDP. Net inflows can be negative.
- **Exchange-rate convention:** No exchange-rate chart is included in this eight-indicator dashboard. If added, use **AED per 1 USD** (AED/USD) and label it explicitly. The UAE dirham is pegged at approximately AED 3.6725 per USD; do not confuse this with USD per AED (the inverse quotation).
- **Index rebasing:** No index is rebased in this dashboard. Percentage rates and ratios are displayed in their published units.
- **Actuals vs forecasts:** IMF DataMapper may include forecast years. Forecasts are flagged and hidden by default where the source data identifies them. Treat IMF WEO data as a vintage that changes when the WEO is updated.
- **Thresholds:** Good/Okay/Poor bands are simple dashboard heuristics for interpretation, not official UAE government targets, credit ratings or policy rules. For debt, fiscal coverage and emirate/federal definitions matter.
""")

with st.expander("Download the underlying observations"):
    st.download_button("Download observations.csv", df.to_csv(index=False).encode("utf-8"),
                       file_name="uae_economic_observations.csv", mime="text/csv")
    st.download_button("Download refresh_status.json", json.dumps(refresh, indent=2).encode("utf-8"),
                       file_name="refresh_status.json", mime="application/json")
