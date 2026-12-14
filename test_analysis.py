import pandas as pd
from analysis import prepare

def sample():
    return pd.DataFrame({'InvoiceNo':['1','C2','3','4'],'StockCode':['x']*4,'Quantity':[2,-1,1,1],
        'UnitPrice':[10.,10.,10.,10.],'InvoiceDate':['2011-01-01','2011-01-02','2011-02-01','2011-12-01'],'CustomerID':[1,1,None,1]})

def test_returns_and_anonymous_revenue_remain():
    ledger,rfm,cohorts,q=prepare(sample())
    assert ledger.revenue_cents.sum()==2000
    assert rfm.loc['1','monetary_cents']==2000
    assert len(ledger)==3 and len(rfm)==1
    assert q['rows_on_or_after_reference']==1

def test_reference_date_prevents_future_features():
    raw=sample();before=prepare(raw)[1]
    raw.loc[3,'Quantity']=999999
    pd.testing.assert_frame_equal(before,prepare(raw)[1])

def test_first_cohort_active_fraction_is_one():
    assert prepare(sample())[2].iloc[0,0]==1
