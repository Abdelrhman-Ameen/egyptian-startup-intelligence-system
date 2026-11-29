"""Additional controls for missingness, ratio consistency and source overlap."""
import json
import numpy as np
import pandas as pd
from audit_all_datasets import ROOT,PROC,OUT,TABLE,read_zip,save_json
from benchmark_dataset_candidates import cv_numeric

def main():
    results=[];predictions=[];folds=[];warnings=[];missing=[];identities=[]
    for i in range(1,6):
        d=pd.read_csv(PROC/f'uci_poland_{i}year.csv',na_values=['?']);x=d.drop(columns='class')
        groups=pd.util.hash_pandas_object(x,index=False).to_numpy()
        r,p,f,w=cv_numeric(f'poland_file{i}_missingness_only',x.isna().astype(float),d['class'],groups)
        results+=r;predictions+=p;folds+=f;warnings+=w
        for label,g in d.groupby('class'):
            for c in x:
                missing.append({'file':i,'target':label,'feature':c,'n':len(g),'missing':int(g[c].isna().sum()),'missing_pct':float(g[c].isna().mean()*100)})
        tests={'liabilities_plus_equity_over_assets':(d.Attr2+d.Attr10,pd.Series(1,index=d.index)),
               'liabilities_assets_times_inverse':(d.Attr2*d.Attr17,pd.Series(1,index=d.index)),
               'working_capital_identity':(d.Attr3,(d.Attr4-1)*d.Attr51),
               'net_margin_times_sales_assets':(d.Attr23*d.Attr9,d.Attr1),
               'net_margin_times_total_sales_assets':(d.Attr23*d.Attr36,d.Attr1)}
        for name,(a,b) in tests.items():
            m=a.notna()&b.notna()&np.isfinite(a)&np.isfinite(b)
            identities.append({'file':i,'identity':name,'observed_pairs':int(m.sum()),'within_2pct_plus_0002':int(np.isclose(a[m],b[m],rtol=.02,atol=.002).sum()),'median_absolute_error':float((a[m]-b[m]).abs().median()),'interpretation':'Diagnostic of stated ratio definitions; deviations do not alone establish data errors.'})
    pd.DataFrame(results).to_csv(TABLE/'missingness_benchmark_results.csv',index=False)
    pd.DataFrame(predictions).to_csv(TABLE/'missingness_benchmark_predictions.csv',index=False)
    pd.DataFrame(folds).to_csv(TABLE/'missingness_benchmark_folds.csv',index=False)
    pd.DataFrame(missing).to_csv(TABLE/'poland_missingness_by_target.csv',index=False)
    pd.DataFrame(identities).to_csv(TABLE/'poland_ratio_identity_audit.csv',index=False)
    save_json('control_warnings',warnings)
    # Entity keys, not just identical rows, must share folds in the selected startup sample.
    s=read_zip('kaggle_startup_success.zip')
    dup=s.loc[s.id.duplicated(keep=False),['id','name','status','funding_total_usd','founded_at','first_funding_at']]
    dup.to_csv(TABLE/'startup_success_duplicate_entities.csv',index=False)
    # Three spot checks. These are examples, not a full verification of 1,028 events.
    evidence=[
      {'company':'Grab Holdings','local_failed_year':2024,'classification':'Operating company; the local row does not establish a shutdown','evidence':'Company published operating results for the year ended 31 December 2024.','source':'https://investors.grab.com/news-and-events/news-details/2025/Grab-Reports-Fourth-Quarter-and-Full-Year-2024-Results-2025-v9rBPVmWY5/default.aspx'},
      {'company':'WeWork','local_failed_year':2023,'classification':'Chapter 11 restructuring; not permanent closure','evidence':'Company announcement filed with SEC states emergence from Chapter 11 on 11 June 2024.','source':'https://www.sec.gov/Archives/edgar/data/1813756/000119312524159419/d803133dex993.htm'},
      {'company':'N26 US','local_failed_year':2022,'classification':'US market exit, not closure of the global parent','evidence':'Company announced US operations would end on 11 January 2022 while continuing European operations. The same statement reports about USD 1.8 billion raised, not the local row USD 9 billion; dates and scope still require reconciliation.','source':'https://n26.com/en-it/press/press-release/n26-to-discontinue-us-operations'}]
    pd.DataFrame(evidence).to_csv(TABLE/'ideaproof_primary_source_spot_checks.csv',index=False)
    print('Controls completed',flush=True)

if __name__=='__main__':main()
