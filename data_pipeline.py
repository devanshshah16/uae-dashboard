"""Fetch UAE macroeconomic series and write normalized observations.

Automated sources:
- IMF DataMapper public API: WEO annual series.
- World Bank Indicators API: WDI annual series.

Two UAE-specific series are deliberately loaded from data/manual_series.csv:
- Non-oil GDP growth (FCSC)
- CBUAE policy/base rate

This avoids silently scraping PDFs or inventing an unofficial endpoint. Add new
official observations to the template when the authority publishes them.
"""
from pathlib import Path
from datetime import datetime, timezone
import json
import logging
import os
import sys
import requests
import pandas as pd

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
OBS_PATH = DATA / "observations.csv"
STATUS_PATH = DATA / "refresh_status.json"
MANUAL_PATH = DATA / "manual_series.csv"
TIMEOUT = 30
HEADERS = {"User-Agent": "uae-economy-monitor/1.0 (public statistical dashboard)"}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

IMF_SERIES = {
    "gdp_growth": ("NGDP_RPCH", "Real GDP growth, annual percent change"),
    "inflation": ("PCPIPCH", "Inflation, average consumer prices, annual percent change"),
    "government_debt": ("GGXWDG_NGDP", "General government gross debt, percent of GDP"),
    "current_account": ("BCA_NGDPD", "Current account balance, percent of GDP"),
}
WB_SERIES = {
    "unemployment": ("SL.UEM.TOTL.ZS", "Unemployment, total (% of total labor force) (modeled ILO estimate)"),
    "fdi": ("BX.KLT.DINV.WD.GD.ZS", "Foreign direct investment, net inflows (% of GDP)"),
}
LABELS = {
    "gdp_growth": "Real GDP growth",
    "inflation": "Consumer price inflation",
    "government_debt": "General government gross debt",
    "current_account": "Current account balance",
    "unemployment": "Unemployment rate",
    "fdi": "Net FDI inflows",
    "non_oil_growth": "Non-oil GDP growth",
    "policy_rate": "CBUAE base rate",
}

def get_json(url):
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()

def fetch_imf(metric, code, description):
    url = f"https://www.imf.org/external/datamapper/api/v1/{code}/ARE"
    payload = get_json(url)
    values = payload.get("values", {}).get(code, {}).get("ARE", {})
    rows = []
    if not isinstance(values, dict) or not values:
        raise ValueError(f"IMF returned no values for {code}: {url}")
    current_year = datetime.now(timezone.utc).year
    for year, value in values.items():
        try:
            y = int(year)
            v = float(value)
        except (TypeError, ValueError):
            continue
        rows.append({
            "metric": metric, "metric_name": LABELS[metric],
            "date": f"{y}-12-31", "value": v,
            "source": "IMF World Economic Outlook (DataMapper)",
            "source_code": code, "source_url": url,
            "frequency": "Annual",
            "status_type": "forecast" if y > current_year else "actual_or_estimate",
        })
    if not rows:
        raise ValueError(f"IMF series {code} contained no parseable observations")
    return rows

def fetch_world_bank(metric, code, description):
    url = f"https://api.worldbank.org/v2/country/ARE/indicator/{code}?format=json&per_page=100"
    payload = get_json(url)
    if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
        raise ValueError(f"World Bank returned no observations for {code}: {url}")
    rows = []
    for item in payload[1]:
        if item.get("value") is None:
            continue
        rows.append({
            "metric": metric, "metric_name": LABELS[metric],
            "date": f"{int(item['date'])}-12-31", "value": float(item["value"]),
            "source": "World Bank, World Development Indicators",
            "source_code": code, "source_url": url,
            "frequency": "Annual", "status_type": "actual",
        })
    if not rows:
        raise ValueError(f"World Bank series {code} contained no usable observations")
    return rows

def fetch_manual():
    if not MANUAL_PATH.exists():
        logging.warning("Manual series file not found; non-oil GDP and policy rate will be absent.")
        return []
    df = pd.read_csv(MANUAL_PATH, comment="#")
    required = {"metric", "date", "value", "source", "source_url", "frequency"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"manual_series.csv missing columns: {sorted(missing)}")
    rows = []
    for _, r in df.dropna(subset=["metric", "date", "value"]).iterrows():
        metric = str(r["metric"]).strip()
        if metric not in ("non_oil_growth", "policy_rate"):
            logging.warning("Skipping unsupported manual metric: %s", metric)
            continue
        date = pd.to_datetime(r["date"], errors="coerce")
        value = pd.to_numeric(r["value"], errors="coerce")
        if pd.isna(date) or pd.isna(value):
            logging.warning("Skipping invalid manual row: %s", r.to_dict())
            continue
        rows.append({
            "metric": metric, "metric_name": LABELS[metric],
            "date": date.strftime("%Y-%m-%d"), "value": float(value),
            "source": str(r["source"]), "source_code": "Manual official-source entry",
            "source_url": str(r["source_url"]), "frequency": str(r["frequency"]),
            "status_type": "actual",
        })
    return rows

def validate(rows):
    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError("No data rows were retrieved.")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    if df[["date", "value"]].isna().any().any():
        raise ValueError("Data validation failed: missing or non-numeric date/value.")
    if df.duplicated(["metric", "date"]).any():
        df = df.sort_values("date").drop_duplicates(["metric", "date"], keep="last")
    # Sanity bounds catch obvious unit/API mistakes without rejecting negative growth or FDI.
    bounds = {
        "unemployment": (0, 100), "inflation": (-30, 100),
        "government_debt": (0, 300), "policy_rate": (-2, 30),
        "non_oil_growth": (-50, 100), "gdp_growth": (-50, 100),
        "current_account": (-100, 100), "fdi": (-100, 100),
    }
    for metric, group in df.groupby("metric"):
        lo, hi = bounds.get(metric, (-1e9, 1e9))
        if ((group["value"] < lo) | (group["value"] > hi)).any():
            raise ValueError(f"Sanity check failed for {metric}; values outside {lo} to {hi}.")
    return df.sort_values(["metric", "date"])

def main():
    started = datetime.now(timezone.utc)
    all_rows, errors, warnings = [], [], []
    for metric, (code, desc) in IMF_SERIES.items():
        try:
            rows = fetch_imf(metric, code, desc)
            all_rows.extend(rows)
            logging.info("IMF %s: retrieved %s observations", code, len(rows))
        except Exception as exc:
            errors.append(f"IMF {code}: {exc}")
            logging.exception("Failed IMF series %s", code)
    for metric, (code, desc) in WB_SERIES.items():
        try:
            rows = fetch_world_bank(metric, code, desc)
            all_rows.extend(rows)
            logging.info("World Bank %s: retrieved %s observations", code, len(rows))
        except Exception as exc:
            errors.append(f"World Bank {code}: {exc}")
            logging.exception("Failed World Bank series %s", code)
    try:
        manual = fetch_manual()
        all_rows.extend(manual)
        if len(manual) == 0:
            warnings.append("No manual FCSC non-oil GDP growth or CBUAE base-rate observations found. Populate data/manual_series.csv.")
    except Exception as exc:
        errors.append(f"Manual series: {exc}")
        logging.exception("Failed manual series")
    if not all_rows:
        raise RuntimeError("Refresh failed: no data were retrieved. " + "; ".join(errors))
    df = validate(all_rows)
    # A partial API failure must not erase previously cached data for the affected metric.
    if OBS_PATH.exists() and errors:
        old = pd.read_csv(OBS_PATH)
        failed_metrics = set()
        for e in errors:
            if "NGDP_RPCH" in e: failed_metrics.add("gdp_growth")
            if "PCPIPCH" in e: failed_metrics.add("inflation")
            if "GGXWDG_NGDP" in e: failed_metrics.add("government_debt")
            if "BCA_NGDPD" in e: failed_metrics.add("current_account")
            if "SL.UEM.TOTL.ZS" in e: failed_metrics.add("unemployment")
            if "BX.KLT.DINV.WD.GD.ZS" in e: failed_metrics.add("fdi")
        df = df[~df["metric"].isin(failed_metrics)]
        if not old.empty:
            old["date"] = pd.to_datetime(old["date"], errors="coerce")
            df = pd.concat([old[old["metric"].isin(failed_metrics)], df], ignore_index=True)
            df = df.drop_duplicates(["metric", "date"], keep="last")
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df.to_csv(OBS_PATH, index=False)
    latest = pd.to_datetime(df["date"]).max().strftime("%Y-%m-%d")
    finished = datetime.now(timezone.utc)
    status = {
        "status": "SUCCESS_WITH_WARNINGS" if errors or warnings else "SUCCESS",
        "last_successful_refresh_utc": finished.isoformat(timespec="seconds"),
        "refresh_started_utc": started.isoformat(timespec="seconds"),
        "latest_observation_date": latest,
        "row_count": int(len(df)),
        "metrics_available": sorted(df["metric"].unique().tolist()),
        "errors": errors,
        "warnings": warnings,
        "validation": "Passed date/value parsing, duplicate handling and broad sanity bounds.",
    }
    STATUS_PATH.write_text(json.dumps(status, indent=2))
    logging.info("Refresh complete: %s rows; latest observation %s; status %s",
                 len(df), latest, status["status"])
    # Exit non-zero on total/critical failures so GitHub Actions flags the run.
    if len(df["metric"].unique()) < 4:
        raise RuntimeError("Refresh completed but fewer than four metrics are available.")
    return status

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logging.exception("Refresh failed")
        failure = {
            "status": "FAILED",
            "last_attempt_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "error": str(exc),
        }
        STATUS_PATH.write_text(json.dumps(failure, indent=2))
        sys.exit(1)
