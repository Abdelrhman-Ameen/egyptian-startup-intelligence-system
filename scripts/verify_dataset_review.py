"""Independent checks of saved review counts, fold isolation and metrics."""
import hashlib
import json
import numpy as np
import pandas as pd
import nbformat
from sklearn.metrics import roc_auc_score,average_precision_score,confusion_matrix
from audit_all_datasets import ROOT,OUT,TABLE,PROC,read_zip

def main():
    profiles=json.loads((OUT/'profiles.json').read_text(encoding='utf-8'))
    expected={'spain':(175,47),'taiwan':(6819,96),'crunchbase_2013':(196553,40),'crunchbase_outcomes':(66368,14),'crunchbase_investments':(49438,39),'startup_success':(923,49),'ideaproof':(1028,15),'yc':(6279,29),'worldbank':(19872,8)}
    for k,(n,p) in expected.items():assert (profiles[k]['rows'],profiles[k]['columns'])==(n,p)
    assert sum(profiles[f'poland_{i}year']['rows'] for i in range(1,6))==43405
    for item in json.loads((OUT/'source_manifest.json').read_text(encoding='utf-8')):
        assert hashlib.sha256((ROOT/item['path']).read_bytes()).hexdigest()==item['sha256']
    cached={};verified_predictions=0;verified_experiments=set()
    for stem,pred_name,fold_name in [('benchmark','benchmark_oof_predictions.csv','benchmark_folds.csv'),('missingness_benchmark','missingness_benchmark_predictions.csv','missingness_benchmark_folds.csv')]:
        results=pd.read_csv(TABLE/f'{stem}_results.csv',float_precision='round_trip');preds=pd.read_csv(TABLE/pred_name,float_precision='round_trip');folds=pd.read_csv(TABLE/fold_name)
        assert not folds.duplicated(['experiment','row']).any()
        for exp,ff in folds.groupby('experiment'):
            if exp.startswith('poland'):
                if exp.startswith('poland_1y_'):i=5
                else:i=int(exp.split('file')[1][0])
                key=f'poland{i}'
                if key not in cached:cached[key]=pd.read_csv(PROC/f'uci_poland_{i}year.csv',na_values=['?'])
                d=cached[key];target=d['class'].to_numpy();g=pd.util.hash_pandas_object(d.drop(columns='class'),index=False).to_numpy()
            elif exp.startswith('taiwan'):
                if 'taiwan' not in cached:cached['taiwan']=pd.read_csv(PROC/'uci_taiwan_bankruptcy.csv')
                d=cached['taiwan'];target=d.iloc[:,0].to_numpy();g=pd.util.hash_pandas_object(d.iloc[:,1:],index=False).to_numpy()
            else:
                if 'success' not in cached:cached['success']=read_zip('kaggle_startup_success.zip')
                d=cached['success'];target=d.status.eq('closed').astype(int).to_numpy();g=d.id.to_numpy()
            assert set(ff.row)==set(range(len(d)))
            assert np.array_equal(ff.sort_values('row').target.to_numpy(),target)
            check=pd.DataFrame({'group':g[ff.row.to_numpy()],'fold':ff.fold.to_numpy()})
            assert check.groupby('group').fold.nunique().max()==1
        for (exp,model),g in preds.groupby(['experiment','model']):
            assert not g.row.duplicated().any();assert g.probability.between(0,1).all()
            r=results.loc[results.experiment.eq(exp)&results.model.eq(model)].iloc[0]
            assert len(g)==r.n and g.target.sum()==r.positive
            assert np.isclose(roc_auc_score(g.target,g.probability),r.roc_auc)
            assert np.isclose(average_precision_score(g.target,g.probability),r.average_precision)
            tn,fp,fn,tp=confusion_matrix(g.target,g.probability>=.5).ravel()
            assert (tn,fp,fn,tp)==tuple(r[['tn','fp','fn','tp']].astype(int))
            verified_predictions+=len(g);verified_experiments.add(exp)
    f=pd.read_csv(TABLE/'funding_temporal_predictions.csv',float_precision='round_trip');r=pd.read_csv(TABLE/'funding_temporal_benchmark.csv',float_precision='round_trip')
    assert pd.to_datetime(f.date).between('2011-01-01','2012-12-12').all()
    for model,g in f.groupby('model'):
        assert not g.object_id.duplicated().any()
        for subset,part in [('global_test',g),('regional_test',g.loc[g.regional])]:
            row=r.loc[r.model.eq(model)&r.subset.eq(subset)].iloc[0]
            assert len(part)==row.test_rows and part.target.sum()==row.positive
            assert np.isclose(roc_auc_score(part.target,part.probability),row.roc_auc)
            assert np.isclose(average_precision_score(part.target,part.probability),row.average_precision)
    candidates=pd.read_csv(TABLE/'cb2013_first_round_feasibility.csv')
    assert not candidates.object_id.duplicated().any()
    start=pd.to_datetime(candidates.date);nxt=pd.to_datetime(candidates.next_date)
    derived=(nxt.notna()&(nxt<=start+pd.DateOffset(years=1))).astype(int)
    assert np.array_equal(derived.to_numpy(),candidates.next_round_within_12m.to_numpy())
    examples=pd.read_csv(TABLE/'illustrative_scenarios_NOT_observed_data.csv')
    assert np.allclose(examples.net_burn_egp_per_month,examples.monthly_cash_payments_egp-examples.monthly_cash_receipts_egp)
    assert np.allclose(examples.simple_runway_months,examples.opening_cash_egp/examples.net_burn_egp_per_month)
    notebook=nbformat.read(ROOT/'notebooks/02_datasets_simulation_review.ipynb',as_version=4);nbformat.validate(notebook)
    code=[c for c in notebook.cells if c.cell_type=='code']
    assert all(c.execution_count is not None for c in code)
    assert not [o for c in code for o in c.outputs if o.output_type=='error']
    report=(OUT/'dataset_simulation_review_ar.html').read_text(encoding='utf-8')
    expected_images=1+sum(len(s['figures']) for s in json.loads((OUT/'review_narrative.json').read_text(encoding='utf-8')))
    images=report.count('data:image/png;base64,');assert images==expected_images,images
    for path in TABLE.glob('*.csv'):assert path.stat().st_size>0
    manifest=json.loads((OUT/'analysis_manifest.json').read_text())
    for script,digest in manifest['scripts'].items():assert hashlib.sha256((ROOT/'scripts'/script).read_bytes()).hexdigest()==digest
    result={'passed':True,'dataset_families':10,'profiled_tables':len(profiles),'validated_cv_experiments':len(verified_experiments),'verified_cv_predictions':verified_predictions,'verified_temporal_test_predictions':len(f),'fold_group_isolation':True,'metrics_recomputed':True,'notebook_code_cells':len(code),'notebook_errors':0,'embedded_report_images':images,'source_and_script_hashes_verified':True,'illustrative_scenarios_reconciled':True}
    (OUT/'validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
