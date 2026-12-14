# RetailLens

Customer cohorts and exploratory RFM segmentation.

Processed 541,909 transaction rows and built complete-month cohorts and RFM snapshots for 4,297 identified purchasing customers. SQL and pandas reconcile the signed ledger exactly. Two clusters were selected using sampled silhouette; bootstrap reassignment stability is reported, not called predictive accuracy.

Read [the report](reports/REPORT.md), [metrics](reports/metrics.json), [cohort table](reports/cohort_retention.csv) and [segment profiles](reports/segment_profiles.csv).

![Cohort activity](reports/cohorts.png)

The reference date is 1 December 2011; the incomplete final month is excluded. Negative-quantity returns remain in the signed revenue ledger. Anonymous purchases remain in aggregate revenue, while customer features require an ID. Monetary RFM measures positive purchase value rather than net customer lifetime value. Repeated exact rows are flagged but retained. No campaign revenue uplift is claimed.

Data: Chen, D. (2015), [Online Retail, UCI](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The script downloads the source workbook; raw rows/customer IDs are not committed. Model inputs are log-transformed and capped at the 99th percentile for exploratory segmentation; original-scale profiles and caps are recorded. Cohorts represent first observed purchase and subsequent observed activity, not guaranteed first-ever acquisition or subscription retention.

## Reproduce locally

Requires Python 3.12 for the tested environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python analysis.py
.\.venv\Scripts\python -m pytest -q
```

On Linux/macOS use `.venv/bin/python`. Data downloads require internet; unit/API contract tests use local synthetic fixtures. Generated aggregate reports are committed, while raw data and executable model artifacts are generated locally.

## Verification

The main pipeline and local tests were run on 14 December 2026. The included workflow runs offline tests; its presence alone does not certify a remote CI pass. These are portfolio prototypes, not production deployments. See `reports/environment.json` for the tested runtime.
