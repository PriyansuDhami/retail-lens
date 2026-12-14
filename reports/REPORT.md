# RetailLens findings

Processed 541,909 transaction rows; 4,297 identified purchasing customers qualified before 2011-12-01.
Selected 2 exploratory clusters; sampled silhouette 0.425; mean bootstrap assignment ARI 0.974.
SQL and pandas reconcile exactly to 933,620,404 signed revenue cents under the documented policy.

## Policy and limitations

- Positive-price nonzero-quantity lines before the reference date form the signed ledger; negative-quantity returns remain negative. Nonpositive prices are reported and excluded.
- Anonymous transactions remain in revenue, but cannot enter customer cohorts or RFM.
- Purchase frequency/monetary features use positive non-cancellation invoices; monetary is gross positive purchasing value, not net lifetime value.
- Exact duplicate rows are counted but retained because identical item lines may be legitimate transactions.
- The cutoff excludes the incomplete December 2011 month. Acquisition is first observed purchase, not necessarily a customer's first-ever purchase.
- Cohort cells beyond available follow-up remain missing. Repeat activity is not subscription retention or a causal effect.
- Log-transform and 99th-percentile winsorization are modeling choices; all segment profiles report original-scale medians.
- Clustering diagnostics are exploratory; no ground-truth segment accuracy, campaign uplift or revenue improvement is claimed.

![Cohorts](cohorts.png)
