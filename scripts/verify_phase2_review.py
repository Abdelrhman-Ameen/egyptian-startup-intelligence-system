"""Independent arithmetic, provenance and artifact checks for second-pass review."""
from pathlib import Path
import ast
import base64
import hashlib
import json
import math
import numpy as np
import pandas as pd
import nbformat
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss,confusion_matrix

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/phase2_review';T=OUT/'tables'
def read(name):return pd.read_csv(T/(name+'.csv'),float_precision='round_trip')
def main():
    protocol=json.loads((OUT/'analysis_protocol.json').read_text(encoding='utf-8'))
    for path,digest in protocol['inputs_sha256'].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
    for item in json.loads((ROOT/'reports/dataset_review/source_manifest.json').read_text(encoding='utf-8')):
        assert hashlib.sha256((ROOT/item['path']).read_bytes()).hexdigest()==item['sha256'],item['path']
    manifest=json.loads((OUT/'deliverable_manifest.json').read_text())
    for path,digest in manifest['scripts_sha256'].items():assert hashlib.sha256((ROOT/'scripts'/path).read_bytes()).hexdigest()==digest,path
    p=pd.read_csv(ROOT/'reports/dataset_review/tables/benchmark_oof_predictions.csv',float_precision='round_trip')
    diag=read('score_diagnostics');cal=read('calibration_bins');top=read('top_risk_concentration')
    for r in diag.itertuples():
        h=p.loc[p.experiment.eq(r.experiment)&p.model.eq(r.model)]
        assert len(h)==r.n and int(h.target.sum())==r.positive
        assert np.isclose(roc_auc_score(h.target,h.probability),r.auc)
        assert np.isclose(average_precision_score(h.target,h.probability),r.ap)
        assert np.isclose(brier_score_loss(h.target,h.probability),r.brier)
        assert 0<=r.auc_low<=r.auc_high<=1 and r.bootstrap_repeats==800
        b=cal.loc[cal.experiment.eq(r.experiment)&cal.model.eq(r.model)]
        assert b.n.sum()==r.n and b.positive.sum()==r.positive
        assert np.isclose(np.average(b.mean_score,weights=b.n),h.probability.mean())
        assert np.isclose(np.average(b.observed_rate,weights=b.n),h.target.mean())
        for rr in top.loc[top.experiment.eq(r.experiment)&top.model.eq(r.model)].itertuples():
            k=math.ceil(rr.fraction*len(h));s=h.sort_values(['probability','row'],ascending=[False,True]).head(k)
            assert k==rr.n and int(s.target.sum())==rr.positive
    for r in read('threshold_diagnostics_NOT_selected').itertuples():
        h=p.loc[p.experiment.eq(r.experiment)&p.model.eq(r.model)]
        tn,fp,fn,tp=confusion_matrix(h.target,h.probability>=r.threshold,labels=[0,1]).ravel()
        assert (tn,fp,fn,tp)==(r.tn,r.fp,r.fn,r.tp)
    pol=pd.read_csv(ROOT/'research/2026-10-08/processed/uci_poland_5year.csv',na_values=['?'])
    missing=pol.drop(columns='class').isna();strata=read('missingness_strata')
    for name,mask in [('all64_complete',~missing.any(axis=1)),('any64_missing',missing.any(axis=1)),('other_features_missing',missing.drop(columns='Attr37').any(axis=1))]:
        for r in strata.loc[strata.stratum.eq(name)].itertuples():
            h=p.loc[p.experiment.eq(r.experiment)&p.model.eq(r.model)].sort_values('row').loc[mask.to_numpy()]
            assert len(h)==r.n and int(h.target.sum())==r.positive
            assert np.isclose(roc_auc_score(h.target,h.probability),r.auc)
    raw=pd.read_csv(ROOT/'Data/raw/data.csv',float_precision='round_trip');raw.columns=raw.columns.str.strip()
    tai=pd.read_csv(ROOT/'research/2026-10-08/processed/uci_taiwan_bankruptcy.csv',float_precision='round_trip');tai.columns=tai.columns.str.strip()
    assert list(raw.columns)==list(tai.columns)
    assert np.allclose(raw.to_numpy(),tai.to_numpy(),rtol=1e-12,atol=1e-14)
    mask=tai.drop(columns='Bankrupt?').abs().ge(1e6).any(axis=1)
    assert mask.sum()==6761 and tai.loc[~mask,'Bankrupt?'].sum()==0
    candidates=pd.read_csv(ROOT/'reports/dataset_review/tables/cb2013_first_round_feasibility.csv')
    mask=candidates.age_at_first_round_years.between(0,15)&candidates.country_code.notna()&candidates.record_available_by_round&candidates.company_record_available_by_round
    assert mask.sum()==376 and candidates.loc[mask,'regional'].sum()==19 and candidates.loc[mask,'country_code'].eq('EGY').sum()==0
    cash=read('synthetic_monthly_schedules');summary=read('synthetic_scenario_outcomes')
    for r in summary.itertuples():
        h=cash.loc[cash.scenario.eq(r.scenario)].sort_values('month')
        assert len(h)==12 and np.allclose(h.opening_cash+h.cash_receipts+h.equity_inflow-h.total_payments,h.closing_cash)
        assert np.isclose(1000000+h.cash_receipts.sum()+h.equity_inflow.sum()-h.total_payments.sum(),h.closing_cash.iloc[-1])
        assert np.isclose(r.additional_cash_needed_upfront_to_keep_200k,max(0,200000-h.closing_cash.min()))
    for r in read('synthetic_stress_grid').itertuples():
        payments=300000*(1-r.expense_cut_pct/100)*(1+.4*r.fx_increase_pct/100)
        balances=1000000+np.arange(1,13)*(200000-payments)
        assert np.isclose(r.month12_cash,balances[-1])
        assert np.isclose(r.funding_needed_for_200k_floor,max(0,200000-balances.min()))
    ratios=read('synthetic_coherent_ratio_change')
    assert np.allclose(ratios.assets,ratios.liabilities+ratios.equity)
    assert np.allclose(ratios.net_profit_to_assets,ratios.net_profit_last12m/ratios.assets)
    chart=read('verified_missingness_chart_data')
    source=pd.read_csv(ROOT/'reports/dataset_review/tables/missingness_benchmark_results.csv')
    for r in chart.itertuples():
        ref=source.loc[source.experiment.eq(f'poland_file{6-r.horizon}_missingness_only')&source.model.eq('hist_gradient_boosting')].iloc[0]
        assert np.isclose(r.roc_auc_missing,ref.roc_auc)
    report=(OUT/'simulation_readiness_deep_dive_ar.html').read_text(encoding='utf-8')
    assert report.count('data:image/png;base64,')==8
    nb=nbformat.read(ROOT/'notebooks/03_simulation_readiness_deep_dive.ipynb',as_version=4);nbformat.validate(nb)
    code=[c for c in nb.cells if c.cell_type=='code']
    assert len(code)==14 and all(c.execution_count is not None for c in code)
    assert not [o for c in code for o in c.outputs if o.output_type=='error']
    assert len(read('dataset_decisions_phase2'))==10
    assert list(read('question_model_map').ID)==[f'Q{i}' for i in range(1,10)]
    assert len(read('reviewed_figure_notes'))==30
    newchart=(OUT/'figures/05_verified_missingness_control.png').read_bytes()
    assert newchart==(ROOT/'reports/dataset_review/figures/poland_missingness_control.png').read_bytes()
    oldnb=nbformat.read(ROOT/'notebooks/02_datasets_simulation_review.ipynb',as_version=4)
    encoded=base64.b64encode(newchart).decode()
    assert any(o.get('data',{}).get('image/png')==encoded for c in oldnb.cells for o in c.get('outputs',[]))
    assert encoded in (ROOT/'reports/dataset_review/dataset_simulation_review_ar.html').read_text(encoding='utf-8')
    fit_calls=[]
    for path in ['analyze_phase2_readiness.py','analyze_scenario_requirements.py']:
        tree=ast.parse((ROOT/'scripts'/path).read_text(encoding='utf-8'))
        fit_calls += [n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ['fit','fit_transform','fit_predict']]
    assert not fit_calls
    result={'passed':True,'source_and_result_hashes_verified':len(protocol['inputs_sha256']),
      'reviewed_original_notebooks':3,'reviewed_original_image_outputs':30,'new_notebook_executed_cells':14,'new_notebook_errors':0,
      'financial_model_score_sets_verified':len(diag),'synthetic_monthly_rows_reconciled':len(cash),'scenario_grid_cells_reconciled':len(read('synthetic_stress_grid')),
      'taiwan_team_file_matches_local_uci_data':True,'stale_chart_corrected_in_original_notebook_and_report':True,
      'new_models_fitted':0,'questions_proposed':9,'datasets_decided':10}
    (OUT/'validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
