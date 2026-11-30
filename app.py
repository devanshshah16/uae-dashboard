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

st.title("🇦🇪 UAE Economy Dashboard")
st.caption(
    "A clear, plain-English view of the UAE economy"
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

    if metric == "policy_rate":
        return "Context-dependent", "⚪"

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
# SIMPLE, PLAIN-LANGUAGE DASHBOARD
# ============================================================

def plain_interpretation(metric, value):
    """Explain each measure in everyday economic language."""
    if metric == "gdp_growth":
        if value > 3:
            return "The economy is expanding at a solid pace. Businesses may see stronger demand and more opportunities."
        if value > 0:
            return "The economy is growing, but at a more moderate pace. Watch whether growth accelerates or slows."
        return "The economy is shrinking. This can put pressure on jobs, sales and business investment."

    if metric == "non_oil_growth":
        if value > 4:
            return "Non-oil activity is expanding strongly, supporting diversification beyond oil."
        if value >= 0:
            return "Non-oil activity is growing, but the pace is moderate."
        return "Non-oil activity is contracting, which may indicate weaker momentum in the wider economy."

    if metric == "inflation":
        if value < 0:
            return "Average prices are falling. This is called deflation; it can help consumers in the short term but may signal weak demand."
        if value <= 2:
            return "Prices are rising slowly. This generally makes household and business costs easier to plan."
        if value <= 4:
            return "Prices are rising at a noticeable pace. Households and businesses may feel some cost pressure."
        return "Prices are rising quickly. This can reduce purchasing power and increase operating costs."

    if metric == "unemployment":
        if value < 3:
            return "A relatively small share of people in the labour force are looking for work but cannot find a job."
        if value <= 5:
            return "Unemployment is moderate. It is useful to monitor whether it is rising or falling."
        return "A larger share of the labour force is unable to find work, which can weaken household income and spending."

    if metric == "government_debt":
        if value < 40:
            return "General government gross debt is relatively low compared with the size of the economy. This can leave more room to respond to shocks."
        if value <= 60:
            return "Debt is a meaningful share of the economy. The ability to service it depends on revenues, interest costs and economic growth."
        return "Debt is high relative to the economy. Interest costs and future borrowing needs deserve closer attention."

    if metric == "current_account":
        if value > 3:
            return "The UAE receives more from trade, income and transfers with the rest of the world than it pays out. This is an external surplus."
        if value >= 0:
            return "The external account is around balance or in modest surplus. Receipts from abroad are broadly keeping pace with payments."
        return "The UAE is paying more abroad than it receives through current external transactions. This is an external deficit."

    if metric == "fdi":
        if value > 3:
            return "Net foreign investment is a sizeable share of the economy. It can bring capital, expertise, technology and jobs."
        if value >= 1:
            return "The UAE is receiving net foreign investment, but the inflow is moderate relative to GDP."
        return "Net foreign investment is low or negative relative to GDP. Look at the trend and the types of investment involved."

    if metric == "policy_rate":
        return "The policy rate influences borrowing costs. Because the dirham is pegged to the US dollar, UAE rates generally move in line with US monetary policy."
    return "No plain-language interpretation is available for this indicator."


def short_label(metric, value):
    """Use cautious labels; these are dashboard guideposts, not official ratings."""
    if metric in ["gdp_growth", "non_oil_growth", "fdi", "current_account"]:
        if metric == "current_account":
            return ("Surplus" if value > 0 else "Deficit" if value < 0 else "Balanced")
        if metric == "fdi":
            return ("Strong inflow" if value > 3 else "Positive inflow" if value > 0 else "Net outflow")
        if value > (3 if metric == "gdp_growth" else 4):
            return "Faster growth"
        if value > 0:
            return "Growing"
        return "Contracting"
    if metric == "inflation":
        return "Falling prices" if value < 0 else "Low inflation" if value <= 2 else "Moderate inflation" if value <= 4 else "High inflation"
    if metric == "unemployment":
        return "Lower unemployment" if value < 3 else "Moderate unemployment" if value <= 5 else "Higher unemployment"
    if metric == "government_debt":
        return "Lower debt ratio" if value < 40 else "Moderate debt ratio" if value <= 60 else "Higher debt ratio"
    return "Context-dependent"


def observation_age_text(date_value):
    days = max(0, (pd.Timestamp.now(tz="UTC").tz_localize(None) - pd.Timestamp(date_value)).days)
    return f"{pd.Timestamp(date_value).year} data · {days:,} days since observation"


def status_badge(metric_key, value):
    """Show an indicative traffic-light reading, not an official rating."""
    label, _ = classify(metric_key, value)

    if label == "Good":
        color, background, symbol = "#146c43", "#d1e7dd", "●"
    elif label == "Okay":
        color, background, symbol = "#8a5a00", "#fff3cd", "●"
    elif label == "Poor":
        color, background, symbol = "#b02a37", "#f8d7da", "●"
    else:
        color, background, symbol = "#495057", "#e2e3e5", "●"

    st.markdown(
        f'<span style="display:inline-block;padding:5px 11px;'
        f'border-radius:14px;background:{background};color:{color};'
        f'font-weight:700;font-size:0.82rem;">{symbol} {label}</span>',
        unsafe_allow_html=True
    )


def metric_card(metric_key, config):
    row = latest_observation(metric_key)
    st.markdown(f"#### {config['name']}")

    if row is None:
        st.info("Data not available yet")
        st.caption(
            "This indicator is on the dashboard's roadmap. It will appear "
            "once a verified official observation is added."
        )
        return

    value = float(row["value"])
    st.metric("Latest published figure", f"{value:,.2f} {config['unit']}")
    status_badge(metric_key, value)
    st.caption(f"{observation_age_text(row['date'])} · {row.get('source', config['source'])}")
    st.write(f"**In simple terms:** {plain_interpretation(metric_key, value)}")
    st.caption(f"Reading: {short_label(metric_key, value)}")

    with st.expander("What does this measure?"):
        st.write(config["meaning"])
        st.write(f"**How often it is published:** {config['frequency']}")
        st.write(
            f"**Traffic-light guideposts:** Good: {config['good']} · "
            f"Okay: {config['okay']} · Poor: {config['poor']}"
        )
        st.caption(
            "These thresholds are dashboard interpretation rules, not official "
            "targets. A favourable reading does not by itself prove the economy "
            "is healthy, and some indicators (especially interest rates and "
            "external surpluses) require context."
        )
        st.write(f"**Source:** {row.get('source', config['source'])}")
        st.write(f"**Series:** `{row.get('source_code', config['code'])}`")
        if metric_key in ["government_debt", "current_account"]:
            st.write("**IMF vintage:** October 2026 WEO. Actual observations only; forecasts are excluded.")
        if "source_url" in row and pd.notna(row["source_url"]):
            st.write(f"**Source reference:** {row['source_url']}")


# Data refresh status, placed in a compact expandable panel.
with st.expander("Data update and reliability", expanded=False):
    status_cols = st.columns(3)
    status_cols[0].metric(
        "Last pipeline refresh (UTC)",
        str(refresh.get("last_successful_refresh_utc", "Not recorded"))[:19].replace("T", " ")
    )
    status_cols[1].metric(
        "Latest observation in dataset",
        refresh.get("latest_observation_date", "Not available")
    )
    status_cols[2].metric("Pipeline result", refresh.get("status", "Unknown"))

    if refresh.get("errors"):
        for error in refresh["errors"]:
            st.error(error)
    if refresh.get("warnings"):
        for warning in refresh["warnings"]:
            st.warning(warning)

# Sidebar: only use periods that make sense for mostly annual macro data.
st.sidebar.header("Explore the data")
period_options = ["All available history", "Last 5 years", "Last 10 years"]
selected_period = st.sidebar.selectbox("Chart time range", period_options, index=0)
today_utc = pd.Timestamp.now(tz="UTC").tz_localize(None)

if selected_period == "All available history":
    view = df.copy()
elif selected_period == "Last 5 years":
    view = df[df["date"] >= today_utc - pd.DateOffset(years=5)].copy()
else:
    view = df[df["date"] >= today_utc - pd.DateOffset(years=10)].copy()

st.sidebar.caption(
    "Most indicators are published annually. The cards always show the "
    "latest available published figure; this selector changes the charts only."
)

# Header explanation: make the dashboard understandable without prior economics knowledge.
st.divider()
st.header("UAE economy at a glance")
st.write(
    "This dashboard tracks the UAE economy using official and international "
    "data. The figures below answer seven practical questions: Is the economy "
    "growing? Are prices rising? Are people finding work? How much debt does "
    "government carry? Is money flowing into the country? And how much is the "
    "government collecting and spending?"
)
st.info(
    "**How to read this page:** Each card shows the latest published figure, "
    "when it relates to, and what it means in everyday language. A newer "
    "pipeline refresh does not mean the underlying statistic is new. "
    "Most national economic statistics are published annually or quarterly."
)

# Explain the traffic-light guide before showing the headline metrics.
st.markdown(
    "**Indicator guide**  "
    '<span style="color:#198754;font-weight:700;">🟢 Good</span> · '
    '<span style="color:#b58105;font-weight:700;">🟡 Okay</span> · '
    '<span style="color:#dc3545;font-weight:700;">🔴 Poor</span> · '
    "Grey means context-dependent or not rated.",
    unsafe_allow_html=True
)
st.caption(
    "These are simplified guideposts for quick interpretation, not official "
    "government ratings or a complete assessment of economic health. "
    "Thresholds differ by indicator and should be interpreted alongside trends, "
    "data quality and the wider economic context."
)

# Headline metrics: make the key numbers visible immediately.
headline_metrics = [
    ("gdp_growth", "Economic growth"),
    ("inflation", "Price increases"),
    ("unemployment", "Unemployment"),
    ("government_debt", "Government debt"),
    ("current_account", "External balance"),
    ("fdi", "Foreign investment"),
]
headline_cols = st.columns(3)
for index, (metric_key, label) in enumerate(headline_metrics):
    row = latest_observation(metric_key)
    with headline_cols[index % 3]:
        if row is None:
            st.metric(label, "Not available")
        else:
            config = METRICS[metric_key]
            metric_value = float(row["value"])
            st.metric(
                label,
                f"{metric_value:,.2f}%",
                help=f"{config['name']}. {plain_interpretation(metric_key, metric_value)}"
            )
            status_badge(metric_key, metric_value)
            st.caption(f"Latest: {pd.Timestamp(row['date']).year}")

st.divider()
st.header("Understand the key indicators")
st.write(
    "Start with these indicators to understand the overall health of the "
    "economy. No single number tells the whole story; read them together."
)

sections = [
    ("1. Is the economy growing?", ["gdp_growth", "non_oil_growth"]),
    ("2. Are prices and jobs stable?", ["inflation", "unemployment"]),
    ("3. Is government debt manageable?", ["government_debt", "policy_rate"]),
    ("4. Is the UAE earning and attracting money from abroad?", ["current_account", "fdi"]),
]

for title, keys in sections:
    st.subheader(title)
    cols = st.columns(2)
    for idx, metric_key in enumerate(keys):
        with cols[idx]:
            metric_card(metric_key, METRICS[metric_key])

st.divider()
st.header("Data coverage and quality")
st.write(
    "This table shows how far back the available history goes and the date "
    "of the latest published figure. It helps distinguish a recent automated "
    "refresh from a recent economic observation."
)

quality_rows = []
for metric_key, config in METRICS.items():
    series = df[df["metric"] == metric_key].sort_values("date")
    if series.empty:
        quality_rows.append({
            "Indicator": config["name"],
            "History available": "Not yet available",
            "Latest data year": "—",
            "Latest value": "—",
            "Source": config["source"],
        })
    else:
        last = series.iloc[-1]
        quality_rows.append({
            "Indicator": config["name"],
            "History available": f"{series['date'].min().year}–{series['date'].max().year} ({len(series)} observations)",
            "Latest data year": str(pd.Timestamp(last["date"]).year),
            "Latest value": f"{float(last['value']):,.2f} {config['unit']}",
            "Source": last.get("source", config["source"]),
        })

st.dataframe(pd.DataFrame(quality_rows), use_container_width=True, hide_index=True)

# Existing IMF GGO government-finance section follows below.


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
# HISTORICAL TRENDS — FULL DATE RANGE AND SIMPLE EXPLANATIONS
# ============================================================

st.divider()
st.header("How the economy has changed over time")
st.write(
    "These charts show whether each indicator is improving, weakening or "
    "remaining broadly stable. The horizontal axis uses calendar years so "
    "the full historical period is visible and easy to compare."
)

if view.empty:
    st.info("No observations are available for this chart selection.")
else:
    chart_order = [
        "gdp_growth", "inflation", "unemployment", "government_debt",
        "current_account", "fdi", "non_oil_growth", "policy_rate"
    ]

    for metric_key in chart_order:
        config = METRICS[metric_key]
        series = view[view["metric"] == metric_key].sort_values("date").copy()

        with st.expander(config["name"], expanded=metric_key in [
            "gdp_growth", "government_debt", "current_account"
        ]):
            if series.empty:
                st.info(
                    "No observations are available for this indicator in the "
                    "selected chart period. This is not necessarily an error; "
                    "some official series have not yet been added."
                )
                continue

            # Numeric calendar year avoids date-axis rendering issues and
            # displays the entire available annual series.
            series["year"] = series["date"].dt.year
            fig = px.line(
                series,
                x="year",
                y="value",
                markers=True,
                title=config["name"],
                hover_data={"date": True, "source": True, "year": False}
            )
            fig.update_traces(line=dict(width=3), marker=dict(size=7))
            fig.update_layout(
                height=390,
                xaxis_title="Year",
                yaxis_title=config["unit"],
                margin=dict(l=15, r=15, t=55, b=15),
                hovermode="x unified"
            )
            fig.update_xaxes(
                type="linear",
                dtick=5 if len(series) > 15 else 1,
                tickformat="d",
                automargin=True
            )
            st.plotly_chart(fig, use_container_width=True)

            latest_series_row = series.iloc[-1]
            st.write(
                f"**Latest figure ({int(latest_series_row['year'])}):** "
                f"{float(latest_series_row['value']):,.2f} {config['unit']}."
            )
            st.write(
                f"**What it means:** "
                f"{plain_interpretation(metric_key, float(latest_series_row['value']))}"
            )
            st.caption(
                f"History: {int(series['year'].min())}–{int(series['year'].max())} "
                f"· {len(series)} observations · "
                f"Source: {latest_series_row.get('source', config['source'])}"
            )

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
