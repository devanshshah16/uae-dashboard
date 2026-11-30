"""UAE macro data refresh pipeline.

World Bank WDI supplies six internationally comparable annual series.
An IMF WEO extract supplies general-government gross debt and current
account balance, replacing the less complete World Bank versions of those
two metrics. FCSC non-oil GDP growth and CBUAE base rate remain optional
manual entries in data/manual_series.csv.

The IMF extract is stored at data/weo_uae_observations.csv. It contains
actual observations only through the latest actual year identified in the
October 2026 WEO workbook; forecast years are excluded.
"""
from pathlib import Path
from datetime import datetime, timezone
import json
import logging
import sys

import pandas as pd
import requests

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

OBS_PATH = DATA / "observations.csv"
STATUS_PATH = DATA / "refresh_status.json"
MANUAL_PATH = DATA / "manual_series.csv"
WEO_PATH = DATA / "weo_uae_observations.csv"

TIMEOUT = 30
HEADERS = {"User-Agent": "uae-economy-monitor/1.2"}

WB_SERIES = {
    "gdp_growth": ("NY.GDP.MKTP.KD.ZG", "GDP growth (annual %)"),
    "inflation": ("FP.CPI.TOTL.ZG", "Inflation, consumer prices (annual %)"),
    "unemployment": (
        "SL.UEM.TOTL.ZS",
        "Unemployment, total (% of total labor force) (modeled ILO estimate)"
    ),
    # IMF WEO is used instead for these two metrics.
    "government_debt": ("GC.DOD.TOTL.GD.ZS", "Central government debt, total (% of GDP)"),
    "current_account": ("BN.CAB.XOKA.GD.ZS", "Current account balance (% of GDP)"),
    "fdi": ("BX.KLT.DINV.WD.GD.ZS", "Foreign direct investment, net inflows (% of GDP)"),
}

LABELS = {
    "gdp_growth": "Real GDP growth",
    "inflation": "Consumer price inflation",
    "unemployment": "Unemployment rate",
    "government_debt": "General government gross debt",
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


def fetch_imf_weo():
    if not WEO_PATH.exists():
        raise FileNotFoundError(
            "Missing data/weo_uae_observations.csv. Upload the IMF extract "
            "to the repository's data/ folder."
        )

    data = pd.read_csv(WEO_PATH)
    required = {
        "metric", "date", "value", "source", "source_code",
        "source_url", "frequency", "status_type"
    }
    missing = required - set(data.columns)
    if missing:
        raise ValueError(
            f"weo_uae_observations.csv missing columns: {sorted(missing)}"
        )

    data = data[data["metric"].isin(
        ["government_debt", "current_account"]
    )].copy()

    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data = data.dropna(subset=["date", "value"])

    # This file is deliberately restricted to actual observations.
    data = data[data["status_type"].astype(str).str.lower() == "actual"]

    expected_codes = {
        "government_debt": "GGXWDG_NGDP",
        "current_account": "BCA_NGDPD",
    }
    for metric, code in expected_codes.items():
        subset = data[data["metric"] == metric]
        if subset.empty:
            raise ValueError(f"No IMF WEO observations found for {metric}")
        if not (subset["source_code"] == code).all():
            raise ValueError(f"Unexpected IMF source code for {metric}")

    data["metric_name"] = data["metric"].map(LABELS)
    data["frequency"] = "Annual"
    return data[
        [
            "metric", "metric_name", "date", "value", "source",
            "source_code", "source_url", "frequency", "status_type"
        ]
    ].to_dict("records")


def fetch_manual():
    if not MANUAL_PATH.exists():
        return []

    manual = pd.read_csv(MANUAL_PATH, comment="#")
    required = {
        "metric", "date", "value", "source", "source_url", "frequency"
    }
    missing = required - set(manual.columns)
    if missing:
        raise ValueError(
            f"manual_series.csv missing columns: {sorted(missing)}"
        )

    rows = []
    for _, item in manual.dropna(
        subset=["metric", "date", "value"]
    ).iterrows():
        metric = str(item["metric"]).strip()

        if metric not in ("non_oil_growth", "policy_rate"):
            logging.warning("Skipping unsupported manual metric: %s", metric)
            continue

        date = pd.to_datetime(item["date"], errors="coerce")
        value = pd.to_numeric(item["value"], errors="coerce")

        if pd.isna(date) or pd.isna(value):
            logging.warning("Skipping invalid manual row: %s", item.to_dict())
            continue

        rows.append({
            "metric": metric,
            "metric_name": LABELS[metric],
            "date": date.strftime("%Y-%m-%d"),
            "value": float(value),
            "source": str(item["source"]),
            "source_code": "Manual official-source entry",
            "source_url": str(item["source_url"]),
            "frequency": str(item["frequency"]),
            "status_type": "actual",
        })

    return rows


def validate(rows):
    data = pd.DataFrame(rows)
    if data.empty:
        raise ValueError("No data rows were retrieved.")

    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data["value"] = pd.to_numeric(data["value"], errors="coerce")

    if data[["date", "value"]].isna().any().any():
        raise ValueError("Validation failed: invalid date or numeric value.")

    data = data.sort_values("date").drop_duplicates(
        ["metric", "date"], keep="last"
    )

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

    for metric, group in data.groupby("metric"):
        low, high = bounds.get(metric, (-1e9, 1e9))
        if ((group["value"] < low) | (group["value"] > high)).any():
            raise ValueError(
                f"Sanity check failed for {metric}: expected {low} to {high}."
            )

    return data.sort_values(["metric", "date"])


def main():
    started = datetime.now(timezone.utc)
    rows = []
    errors = []
    warnings = []

    # Retrieve the four World Bank metrics still used by the dashboard.
    for metric in ["gdp_growth", "inflation", "unemployment", "fdi"]:
        code, description = WB_SERIES[metric]
        try:
            result = fetch_world_bank(metric, code, description)
            rows.extend(result)
            logging.info(
                "World Bank %s: retrieved %d observations",
                code, len(result)
            )
        except Exception as exc:
            errors.append(f"World Bank {code}: {exc}")
            logging.exception("Failed World Bank series %s", code)

    # Use IMF WEO instead of the sparse World Bank debt/current-account series.
    try:
        imf_rows = fetch_imf_weo()
        rows.extend(imf_rows)
        logging.info("IMF WEO: retrieved %d observations", len(imf_rows))
    except Exception as exc:
        errors.append(f"IMF WEO: {exc}")
        logging.exception("Failed IMF WEO extract")

    try:
        manual_rows = fetch_manual()
        rows.extend(manual_rows)
        if not manual_rows:
            warnings.append(
                "Non-oil GDP growth and CBUAE base rate are not populated. "
                "Add verified FCSC/CBUAE observations to data/manual_series.csv."
            )
    except Exception as exc:
        errors.append(f"Manual series: {exc}")
        logging.exception("Failed manual series")

    if not rows:
        raise RuntimeError("No data retrieved. " + " | ".join(errors))

    fresh = validate(rows)

    # Preserve cached data for a metric if its source failed this run.
    if OBS_PATH.exists():
        try:
            old = pd.read_csv(OBS_PATH)
            failed_metrics = set()

            for metric in ["gdp_growth", "inflation", "unemployment", "fdi"]:
                code, _ = WB_SERIES[metric]
                if any(code in error for error in errors):
                    failed_metrics.add(metric)

            if any(error.startswith("IMF WEO:") for error in errors):
                failed_metrics.update(["government_debt", "current_account"])

            if any(error.startswith("Manual series:") for error in errors):
                failed_metrics.update(["non_oil_growth", "policy_rate"])

            if not old.empty and failed_metrics:
                old = old[old["metric"].isin(failed_metrics)].copy()
                combined = pd.concat([old, fresh], ignore_index=True)
                combined["date"] = pd.to_datetime(
                    combined["date"], errors="coerce"
                )
                fresh = combined.drop_duplicates(
                    ["metric", "date"], keep="last"
                )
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
        "validation": (
            "Passed date/value parsing, duplicate handling and broad sanity bounds."
        ),
        "source_note": (
            "World Bank WDI supplies GDP growth, inflation, unemployment and FDI. "
            "IMF WEO supplies general-government gross debt and current account. "
            "FCSC non-oil GDP growth and CBUAE base rate are optional manual inputs."
        ),
    }

    STATUS_PATH.write_text(json.dumps(status, indent=2))
    logging.info(
        "Refresh complete: %d rows; %d metrics; latest observation %s; status %s",
        len(fresh), len(available), latest, status["status"]
    )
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
