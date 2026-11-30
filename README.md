# UAE Economic Monitor (Streamlit)

A GitHub-ready Streamlit dashboard for monitoring eight macroeconomic indicators for the United Arab Emirates.

## Included indicators

| Metric | Series | Source | Frequency | Automated? |
|---|---|---|---|---|
| Real GDP growth | `NGDP_RPCH` | IMF WEO DataMapper | Annual | Yes |
| Non-oil GDP growth | FCSC national accounts series | FCSC | Annual | Manual CSV entry |
| CPI inflation | `PCPIPCH` | IMF WEO DataMapper | Annual | Yes |
| Unemployment | `SL.UEM.TOTL.ZS` | World Bank WDI | Annual | Yes |
| General government gross debt | `GGXWDG_NGDP` | IMF WEO DataMapper | Annual | Yes |
| Current account balance | `BCA_NGDPD` | IMF WEO DataMapper | Annual | Yes |
| CBUAE base rate | Official base-rate series | CBUAE | As announced | Manual CSV entry |
| Net FDI inflows | `BX.KLT.DINV.WD.GD.ZS` | World Bank WDI | Annual | Yes |

**Important:** The two manually entered series are intentionally not fabricated or scraped from PDF files. Add official observations to `data/manual_series.csv` after checking the FCSC/CBUAE publication. The dashboard labels the source and observation date. The rest of the indicators refresh automatically through public APIs.

## Run locally

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows
# .venv\Scripts\activate

pip install -r requirements.txt
python data_pipeline.py
streamlit run app.py
```

## Publish on GitHub and deploy

1. Create a new GitHub repository.
2. Upload all files in this folder.
3. In GitHub, open **Settings → Actions → General** and allow workflows to create and approve pull requests / write repository contents if your organization restricts write permissions. The workflow has `contents: write`.
4. Open **Actions → Refresh UAE macro data → Run workflow** once to test it.
5. Deploy `app.py` on Streamlit Community Cloud, selecting this repository and `app.py` as the entry point.
6. The GitHub Action runs daily at 04:17 UTC, pulls data, validates it, updates `data/observations.csv` and `data/refresh_status.json`, and commits the refreshed cache. Streamlit reads the latest committed cache.
7. Check the GitHub Actions run log for each refresh. A failed run exits non-zero. The dashboard separately displays the last successful refresh timestamp and the latest observation date.

GitHub scheduled workflows can be delayed during high load. The daily job is a polling schedule, not a guarantee that the statistical source publishes data daily. It checks for new observations daily; the underlying annual series only changes when the publisher releases or revises data.

## Source APIs and primary-source pages

- IMF DataMapper API documentation: https://www.imf.org/external/datamapper/api/help
- IMF UAE profile: https://www.imf.org/external/datamapper/profile/ARE
- World Bank Indicators API documentation: https://datahelpdesk.worldbank.org/knowledgebase/articles/889392
- FCSC National Summary Data Page: https://fcsc.gov.ae/national-summary-data/
- CBUAE Research & Statistics: https://centralbank.ae/en/research-and-statistics/
- CBUAE latest statistics: https://centralbank.ae/en/research-and-statistics/latest-statistics/

## Data definitions and transformations

- IMF real GDP growth: annual percent change, as supplied by IMF WEO. No second growth calculation is applied.
- Non-oil GDP growth: enter the published FCSC annual percent growth value. Do not enter non-oil GDP level or non-oil share in this growth series.
- Inflation: IMF average consumer prices, annual percent change. This is an inflation rate, not a CPI index level.
- Unemployment: World Bank WDI modeled ILO estimate, percent of total labour force. It may differ from a national administrative/labour-force measure.
- Government debt: IMF general government gross debt as percent of GDP. Coverage and revisions can differ from federal-only or individual-emirate debt.
- Current account: IMF current account balance as percent of GDP; positive is surplus, negative is deficit.
- FDI: World Bank net FDI inflows as percent of GDP. Net FDI can be negative.
- Policy rate: enter the CBUAE base rate in percent per annum as published. Do not enter a US Fed target range unless clearly relabelled.
- No index is rebased. All series are displayed in the units published by their source.
- No FX chart is included. If one is added, use AED per USD (AED/USD), meaning how many dirhams buy one US dollar. The peg is approximately AED 3.6725 per USD. USD per AED is the inverse quotation and must not be mixed into the same chart.
- IMF DataMapper WEO series may include forecasts. The dashboard defaults to hiding future-year forecasts. WEO values are annual and can be revised between releases.

## Manual series input

Edit `data/manual_series.csv` and add rows with these exact columns:

```csv
metric,date,value,source,source_url,frequency
non_oil_growth,2025-12-31,REPLACE_WITH_PUBLISHED_VALUE,FCSC,https://fcsc.gov.ae/national-summary-data/,Annual
policy_rate,2026-11-30,REPLACE_WITH_PUBLISHED_VALUE,CBUAE,https://centralbank.ae/en/research-and-statistics/,As announced
```

These are format examples only. Replace placeholders with verified values before saving. Dates should represent the observation/reference date, not the date you downloaded the file.

## Status bands

Good/Okay/Poor thresholds are transparent rules of thumb intended for quick interpretation. They are not official UAE government targets, credit ratings, or policy prescriptions. Inflation and interest rates are context-dependent; the policy-rate card is intentionally neutral. A surplus/deficit, debt ratio or unemployment rate must be interpreted with its definition, coverage and economic context.

## Refresh verification and troubleshooting

- A successful run creates `data/refresh_status.json`, with UTC refresh time, latest observation date, row count, metrics present, warnings and validation result.
- The dashboard shows refresh time separately from each series' latest observation date.
- The pipeline checks HTTP status, parseable observations, duplicate metric/date pairs and broad value sanity bounds.
- One provider failing does not erase its previous cached series if a previous cache exists. The status file records warnings/errors.
- If the pipeline has never run successfully, run it locally or trigger the GitHub workflow manually.
- If GitHub Actions cannot push, check repository Actions permissions and branch protection.
- If IMF or World Bank changes its API schema, inspect the failing action log and update the parser.

## Limitations to understand

This is an automatically refreshed **annual macro dashboard**, not a real-time market terminal. GDP, inflation, debt, current account, unemployment and FDI are released with statistical lags. Daily polling only ensures the dashboard checks regularly for newly published or revised values. The two UAE-specific manual series require you to enter official source observations unless you later build a stable, documented FCSC/CBUAE machine-readable connector.
