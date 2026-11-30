"""UAE macro data refresh pipeline.

Uses the World Bank Indicators API for internationally comparable annual series.
The IMF DataMapper endpoint returned HTTP 403 in the first GitHub Actions run,
so this version does not depend on it. FCSC non-oil GDP growth and CBUAE base
rate remain optional official-source entries in data/manual_series.csv.
"""
from pathlib import Path
from datetime import datetime, timezone
import json
import logging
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
HEADERS = {"User-Agent": "uae-economy-monitor/1.1"}

# World Bank WDI indicator codes. Note: debt series is central-government
# debt, not general-government debt; the dashboard/README explicitly labels it.
WB_SERIES = {
    "gdp_growth": ("NY.GDP.MKTP.KD.ZG", "GDP growth (annual %)"),
    "inflation": ("FP.CPI.TOTL.ZG", "Inflation, consumer prices (annual %)"),
    "unemployment": ("SL.UEM.TOTL.ZS", "Unemployment, total (% of total labor force) (modeled ILO estimate)"),
    "government_debt": ("GC.DOD.TOTL.GD.ZS", "Central government debt, total (% of GDP)"),
    "current_account": ("BN.CAB.XOKA.GD.ZS", "Current account balance (% of GDP)"),
    "fdi": ("BX.KLT.DINV.WD.GD.ZS", "Foreign direct investment, net inflows (% of GDP)"),
}
LABELS = {
    "gdp_growth": "Real GDP growth",
    "inflation": "Consumer price inflation",
    "unemployment": "Unemployment rate",
    "government_debt": "Central government debt",
    "current_account": "Current account balance",
    "fdi": "Net FDI inflows",
    "non_oil_growth": "Non-oil GDP growth",
    "policy_rate": "CBUAE base rate",
}

def get_json(url):
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()

def fetch_world_bank(metric, code, description):
    url = (
        f"https://api.worldbank.org/v2/country/ARE/indicator/{code}"
        "?format=json&per_page=100"
    )
    payload = get_json(url)
    if not isinstance(payload, list) or len(payload) < 2:
        raise ValueError(f"Unexpected World Bank response for {code}: {url}")
    observations = payload[1]
    if not observations:
        raise ValueError(f"No observations published for {code}: {url}")
    rows = []
    for item in observations:
        if item.get("value") is None:
            continue
        year = int(item["date"])
        rows.append({
            "metric": metric,
            "metric_name": LABELS[metric],
            "date": f"{year}-12-31",
            "value": float(item["value"]),
            "source": "World Bank, World Development Indicators",
            "source_code": code,
            "source_url": url,
            "frequency": "Annual",
            "status_type": "actual",
        })
    if not rows:
        raise ValueError(f"Series {code} returned no non-null observations")
    return rows

def fetch_manual():
    if not MANUAL_PATH.exists():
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
            "metric": metric,
            "metric_name": LABELS[metric],
            "date": date.strftime("%Y-%m-%d"),
            "value": float(value),
            "source": str(r["source"]),
            "source_code": "Manual official-source entry",
            "source_url": str(r["source_url"]),
            "frequency": str(r["frequency"]),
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
        raise ValueError("Validation failed: invalid date or numeric value.")
    df = df.sort_values("date").drop_duplicates(["metric", "date"], keep="last")
    bounds = {
        "unemployment": (0, 100),
        "inflation": (-30, 100),
        "government_debt": (0, 300),
        "policy_rate": (-2, 30),
        "non_oil_growth": (-50, 100),
        "gdp_growth": (-50, 100),
        "current_account": (-100, 100),
        "fdi": (-100, 100),
    }
    for metric, group in df.groupby("metric"):
        low, high = bounds.get(metric, (-1e9, 1e9))
        if ((group["value"] < low) | (group["value"] > high)).any():
            raise ValueError(f"Sanity check failed for {metric}: expected {low} to {high}.")
    return df.sort_values(["metric", "date"])

def main():
    started = datetime.now(timezone.utc)
    rows, errors, warnings = [], [], []
    for metric, (code, description) in WB_SERIES.items():
        try:
            result = fetch_world_bank(metric, code, description)
            rows.extend(result)
            logging.info("World Bank %s: retrieved %d observations", code, len(result))
        except Exception as exc:
            errors.append(f"World Bank {code}: {exc}")
            logging.exception("Failed World Bank series %s", code)

    try:
        manual_rows = fetch_manual()
        rows.extend(manual_rows)
        if not manual_rows:
            warnings.append(
                "Non-oil GDP growth and CBUAE base rate are not yet populated. "
                "Add verified FCSC/CBUAE observations to data/manual_series.csv."
            )
    except Exception as exc:
        errors.append(f"Manual series: {exc}")
        logging.exception("Failed manual series")

    if not rows:
        raise RuntimeError("No data retrieved. " + " | ".join(errors))

    fresh = validate(rows)

    # Preserve previously cached observations for series that failed this run.
    if OBS_PATH.exists():
        try:
            old = pd.read_csv(OBS_PATH)
            failed_metrics = set()
            for metric, (code, _) in WB_SERIES.items():
                if any(code in err for err in errors):
                    failed_metrics.add(metric)
            if any(err.startswith("Manual series:") for err in errors):
                failed_metrics.update(["non_oil_growth", "policy_rate"])
            if not old.empty and failed_metrics:
                old = old[old["metric"].isin(failed_metrics)].copy()
                combined = pd.concat([old, fresh], ignore_index=True)
                combined["date"] = pd.to_datetime(combined["date"], errors="coerce")
                fresh = combined.drop_duplicates(["metric", "date"], keep="last")
        except Exception as exc:
            warnings.append(f"Could not merge previous cache: {exc}")

    fresh["date"] = pd.to_datetime(fresh["date"]).dt.strftime("%Y-%m-%d")
    fresh.to_csv(OBS_PATH, index=False)
    latest = pd.to_datetime(fresh["date"]).max().strftime("%Y-%m-%d")
    finished = datetime.now(timezone.utc)
    available = sorted(fresh["metric"].unique().tolist())
    status = {
        "status": "SUCCESS_WITH_WARNINGS" if errors or warnings else "SUCCESS",
        "last_successful_refresh_utc": finished.isoformat(timespec="seconds"),
        "refresh_started_utc": started.isoformat(timespec="seconds"),
        "latest_observation_date": latest,
        "row_count": int(len(fresh)),
        "metrics_available": available,
        "errors": errors,
        "warnings": warnings,
        "validation": "Passed date/value parsing, duplicate handling and broad sanity bounds.",
        "source_note": "World Bank WDI is used for six automated annual series. FCSC and CBUAE series are optional manual inputs.",
    }
    STATUS_PATH.write_text(json.dumps(status, indent=2))
    logging.info(
        "Refresh complete: %d rows; %d metrics; latest observation %s; status %s",
        len(fresh), len(available), latest, status["status"]
    )
    # Partial data is a successful refresh if at least one series was retrieved.
    # Individual missing series are visible in status/errors and dashboard cards.
    return status

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logging.exception("Refresh failed")
        STATUS_PATH.write_text(json.dumps({
            "status": "FAILED",
            "last_attempt_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "error": str(exc),
        }, indent=2))
        sys.exit(1)
