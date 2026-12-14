"""Retail cohorts and exploratory RFM segmentation; monetary reconciliation in cents."""
from pathlib import Path
import hashlib
import json
import sqlite3
import urllib.request
import zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, adjusted_rand_score
from sklearn.preprocessing import StandardScaler

REFERENCE = pd.Timestamp('2011-12-01')
URL = 'https://archive.ics.uci.edu/static/public/352/online+retail.zip'


def prepare(raw, reference=REFERENCE):
    required={'InvoiceNo','StockCode','Quantity','UnitPrice','InvoiceDate','CustomerID'}
    if required-set(raw):raise ValueError('Missing required transaction columns')
    x=raw.copy();x['InvoiceDate']=pd.to_datetime(x.InvoiceDate,errors='raise')
    if x[['Quantity','UnitPrice','InvoiceDate']].isna().any().any():raise ValueError('Missing numeric/date values')
    if not np.isfinite(x[['Quantity','UnitPrice']].to_numpy(dtype=float)).all():raise ValueError('Nonfinite numeric values')
    if not (x.Quantity%1==0).all():raise ValueError('Quantity must be integral')
    # Preserve signed returns and legitimate repeated item lines. Flag exact duplicates, do not silently drop.
    quality={'input_rows':len(x),'exact_duplicate_rows':int(x.duplicated().sum()),
             'anonymous_rows':int(x.CustomerID.isna().sum()),'nonpositive_price_rows':int((x.UnitPrice<=0).sum()),
             'reference_date':str(reference),'rows_on_or_after_reference':int((x.InvoiceDate>=reference).sum())}
    x=x.loc[(x.InvoiceDate<reference)&(x.UnitPrice>0)&(x.Quantity!=0)].copy()
    x['unit_cents']=np.rint(x.UnitPrice*100).astype('int64')
    x['revenue_cents']=x.Quantity.astype('int64')*x.unit_cents
    x['is_cancellation']=x.InvoiceNo.astype(str).str.upper().str.startswith('C')
    purchases=x.loc[(x.Quantity>0)&~x.is_cancellation&x.CustomerID.notna()].copy()
    purchases['customer']=purchases.CustomerID.astype('int64').astype(str)
    rfm=purchases.groupby('customer').agg(last_purchase=('InvoiceDate','max'),frequency=('InvoiceNo','nunique'),monetary_cents=('revenue_cents','sum'))
    rfm['recency']=(reference.normalize()-rfm.last_purchase.dt.normalize()).dt.days
    rfm=rfm.drop(columns='last_purchase')
    months=purchases.InvoiceDate.dt.to_period('M')
    purchases['month']=months.astype(str)
    first=purchases.groupby('customer').month.min()
    purchases['cohort']=purchases.customer.map(first)
    purchases['age']=[(pd.Period(m,'M')-pd.Period(c,'M')).n for m,c in zip(purchases.month,purchases.cohort)]
    cohort=purchases.groupby(['cohort','age']).customer.nunique().unstack()
    retention=cohort.div(cohort[0],axis=0)
    return x,rfm,retention,quality


def run():
    root=Path(__file__).parent; raw=root/'data/raw';raw.mkdir(parents=True,exist_ok=True)
    archive=raw/'online-retail.zip'
    if not archive.exists():archive.write_bytes(urllib.request.urlopen(URL,timeout=90).read())
    with zipfile.ZipFile(archive) as z:
        names=[n for n in z.namelist() if n.endswith('.xlsx')]
        if len(names)!=1:raise ValueError('Expected one workbook')
        excel=raw/'online-retail.xlsx';excel.write_bytes(z.read(names[0]))
    frame=pd.read_excel(excel,engine='openpyxl')
    ledger,rfm,retention,quality=prepare(frame)
    reports=root/'reports';reports.mkdir(exist_ok=True)
    quality['archive_sha256']=hashlib.sha256(archive.read_bytes()).hexdigest()
    with sqlite3.connect(raw/'retail.sqlite') as conn:
        ledger[['InvoiceDate','revenue_cents']].to_sql('ledger',conn,index=False,if_exists='replace')
        sql_total=conn.execute('SELECT SUM(revenue_cents) FROM ledger').fetchone()[0]
        assert sql_total==int(ledger.revenue_cents.sum())
        monthly=pd.read_sql_query("SELECT substr(InvoiceDate,1,7) AS month, SUM(CASE WHEN revenue_cents>0 THEN revenue_cents ELSE 0 END) AS positive_line_cents, SUM(CASE WHEN revenue_cents<0 THEN revenue_cents ELSE 0 END) AS negative_line_cents, SUM(revenue_cents) AS net_cents FROM ledger GROUP BY month ORDER BY month",conn)
    # Exploratory segmentation; winsorization is recorded, not disguised as cleaning.
    f=rfm[['recency','frequency','monetary_cents']].astype(float)
    caps=f.quantile(.99);f=f.clip(upper=caps,axis=1)
    transformed=StandardScaler().fit_transform(np.log1p(f))
    scores={};models={}
    for k in range(2,6):
        m=KMeans(n_clusters=k,n_init=10,random_state=42).fit(transformed)
        scores[k]=float(silhouette_score(transformed,m.labels_,sample_size=min(1500,len(rfm)),random_state=42));models[k]=m
    k=max(scores,key=scores.get);model=models[k]
    stability=[];rng=np.random.default_rng(42)
    for _ in range(10):
        sample=transformed[rng.integers(0,len(transformed),len(transformed))]
        other=KMeans(n_clusters=k,n_init=5,random_state=17).fit(sample)
        stability.append(float(adjusted_rand_score(model.labels_,other.predict(transformed))))
    rfm['segment']=model.labels_
    profile=rfm.groupby('segment').agg(customers=('recency','size'),median_recency_days=('recency','median'),median_orders=('frequency','median'),median_positive_purchase_cents=('monetary_cents','median'))
    quality.update({'eligible_customers':len(rfm),'ledger_rows':len(ledger),'net_revenue_cents':int(sql_total),
                    'silhouette_by_k':scores,'selected_k':k,'bootstrap_ari_mean':float(np.mean(stability)),
                    'bootstrap_ari_min':float(np.min(stability)),'winsor_caps':caps.to_dict(),
                    'sql_reconciliation_passed':True})
    monthly.to_csv(reports/'monthly_revenue.csv',index=False)
    retention.to_csv(reports/'cohort_retention.csv')
    profile.to_csv(reports/'segment_profiles.csv')
    # Do not publish customer-level IDs or raw transaction rows.
    (reports/'metrics.json').write_text(json.dumps(quality,indent=2),encoding='utf-8')
    fig,ax=plt.subplots(figsize=(10,5));im=ax.imshow(retention.to_numpy(),vmin=0,vmax=1,cmap='Blues',aspect='auto')
    ax.set(yticks=range(len(retention)),yticklabels=retention.index,xlabel='Months after first observed purchase',ylabel='First observed purchase cohort',title='Observed repeat activity (not subscription retention)')
    fig.colorbar(im,ax=ax,label='Fraction active');fig.tight_layout();fig.savefig(reports/'cohorts.png',dpi=150);plt.close(fig)
    report=f"""# RetailLens findings

Processed {len(frame):,} transaction rows; {len(rfm):,} identified purchasing customers qualified before {REFERENCE.date()}.
Selected {k} exploratory clusters; sampled silhouette {scores[k]:.3f}; mean bootstrap assignment ARI {np.mean(stability):.3f}.
SQL and pandas reconcile exactly to {sql_total:,} signed revenue cents under the documented policy.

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
"""
    (reports/'REPORT.md').write_text(report,encoding='utf-8');print(json.dumps(quality,indent=2))


if __name__=='__main__':run()
