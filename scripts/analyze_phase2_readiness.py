"""Second-pass diagnostics driven by saved first-pass results. No model fitting.

Bootstrap intervals condition on already-fitted out-of-fold scores. They are not
uncertainty intervals for Egyptian companies or for the full training procedure.
"""
from pathlib import Path
import hashlib
import json
import math
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
FIRST = ROOT / 'reports/dataset_review'
SRC = FIRST / 'tables'
PROC = ROOT / 'research/2026-10-08/processed'
OUT = ROOT / 'reports/phase2_review'
TABLE, FIG = OUT / 'tables', OUT / 'figures'
for p in [TABLE, FIG]: p.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
INPUTS = {}

def read(path):
    INPUTS[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return pd.read_csv(path, float_precision='round_trip', na_values=['?'])

def save(name, data):
    pd.DataFrame(data).to_csv(TABLE / f'{name}.csv', index=False)

def jsave(name, data):
    (OUT / f'{name}.json').write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding='utf-8')

def wilson(k, n):
    if not n: return (np.nan, np.nan)
    z=1.95996398454; p=k/n; den=1+z*z/n
    center=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return center-half, center+half

def stats(y, p, threshold=.5):
    y=np.asarray(y, dtype=int); p=np.asarray(p); pred=p>=threshold
    tp=int(((y==1)&pred).sum()); fp=int(((y==0)&pred).sum())
    pos=int(y.sum()); n=len(y); prev=pos/n
    return dict(n=n,positive=pos,prevalence=prev,
                auc=roc_auc_score(y,p) if 0<pos<n else np.nan,
                ap=average_precision_score(y,p) if pos else np.nan,
                mean_score=float(p.mean()),brier=brier_score_loss(y,p),
                baseline_brier=prev*(1-prev),precision=tp/(tp+fp) if tp+fp else np.nan,
                recall=tp/pos if pos else np.nan,tp=tp,fp=fp,fn=pos-tp,tn=n-pos-fp,
                small_positive_group=pos<20)

def bins(frame, name, model):
    q=frame.copy();q['bin']=pd.qcut(q.probability, q=10, duplicates='drop')
    out=[]
    for b,g in q.groupby('bin', observed=True):
        low,high=wilson(int(g.target.sum()),len(g))
        out.append(dict(experiment=name,model=model,bin=str(b),n=len(g),positive=int(g.target.sum()),
                        mean_score=g.probability.mean(),observed_rate=g.target.mean(),wilson_low=low,wilson_high=high))
    return out

def conditional_bootstrap(y, p, groups, repeats=800):
    """Cluster resampling of exact financial vectors; row-wise for distinct events."""
    y=np.asarray(y,dtype=int);p=np.asarray(p);groups=np.asarray(groups)
    uniq, inv=np.unique(groups,return_inverse=True)
    rng=np.random.default_rng(20261106);values=[]
    for _ in range(repeats):
        counts=rng.multinomial(len(uniq),np.full(len(uniq),1/len(uniq)))
        weights=counts[inv]
        if (weights[y==1].sum()==0) or (weights[y==0].sum()==0): continue
        values.append([roc_auc_score(y,p,sample_weight=weights),average_precision_score(y,p,sample_weight=weights)])
    arr=np.asarray(values);lo,hi=np.quantile(arr,[.025,.975],axis=0)
    return dict(auc_low=lo[0],auc_high=hi[0],ap_low=lo[1],ap_high=hi[1],bootstrap_repeats=len(arr))

def main():
    pred=read(SRC/'benchmark_oof_predictions.csv');folds=read(SRC/'benchmark_folds.csv')
    reference=read(SRC/'benchmark_results.csv')
    pol=read(PROC/'uci_poland_5year.csv');tai=read(PROC/'uci_taiwan_bankruptcy.csv');tai.columns=tai.columns.str.strip()
    polx=pol.drop(columns='class');taix=tai.drop(columns='Bankrupt?')
    pg=pd.util.hash_pandas_object(polx,index=False).to_numpy();tg=pd.util.hash_pandas_object(taix,index=False).to_numpy()
    short=[f'Attr{i}' for i in [1,2,3,4,7,9,10,23,40,46,51,58,63]]
    focus={'poland_file5_horizon1':('Poland: 64 ratios',pol,pg),
           'poland_1y_13_business_ratios':('Poland: 13 ratios',pol,pg),
           'taiwan_95_features':('Taiwan: 95 features',tai,tg),
           'taiwan_9_accounting_features':('Taiwan: 9 features',tai,tg)}
    overall=[];cal=[];byfold=[];strata=[];top=[];thresholds=[]
    for exp,(label,raw,groups) in focus.items():
        for model in ['logistic','hist_gradient_boosting']:
            g=pred.loc[pred.experiment.eq(exp)&pred.model.eq(model)].sort_values('row').copy()
            assert np.array_equal(g.row,np.arange(len(raw)))
            assert np.array_equal(g.target,raw.iloc[:,-1] if exp.startswith('poland') else raw['Bankrupt?'])
            r=stats(g.target,g.probability);ref=reference.loc[reference.experiment.eq(exp)&reference.model.eq(model)].iloc[0]
            assert np.isclose(r['auc'],ref.roc_auc)
            boot=conditional_bootstrap(g.target,g.probability,groups)
            overall.append(dict(experiment=exp,label=label,model=model,**r,**boot))
            cal.extend(bins(g,exp,model))
            gg=g.merge(folds.loc[folds.experiment.eq(exp),['row','fold']],on='row',validate='one_to_one')
            for fold,part in gg.groupby('fold'):
                byfold.append(dict(experiment=exp,model=model,fold=int(fold),**stats(part.target,part.probability)))
            for threshold in [.05,.10,.20,.30,.50,.70,.90]:
                thresholds.append(dict(experiment=exp,model=model,threshold=threshold,**stats(g.target,g.probability,threshold)))
            order=g.sort_values(['probability','row'],ascending=[False,True])
            for frac in [.05,.10,.20]:
                h=order.head(math.ceil(frac*len(g))); low,high=wilson(int(h.target.sum()),len(h))
                top.append(dict(experiment=exp,model=model,fraction=frac,n=len(h),positive=int(h.target.sum()),
                                precision=h.target.mean(),recall=h.target.sum()/g.target.sum(),lift=h.target.mean()/g.target.mean(),
                                precision_wilson_low=low,precision_wilson_high=high,
                                selection_note='Post-hoc OOF ranking; descriptive, not a tuned deployment policy.'))
            if exp.startswith('poland'):
                missing=polx.isna().sum(axis=1)
                masks={'all64_complete':missing.eq(0),'any64_missing':missing.gt(0),
                       'only_Attr37_missing':polx.Attr37.isna()&missing.eq(1),
                       'other_features_missing':polx.drop(columns='Attr37').isna().any(axis=1),
                       'core13_complete':polx[short].notna().all(axis=1),
                       'core13_missing':polx[short].isna().any(axis=1),
                       'Attr21_missing':polx.Attr21.isna(),'Attr21_observed':polx.Attr21.notna()}
                for name,mask in masks.items():
                    part=g.loc[mask.to_numpy()]
                    strata.append(dict(experiment=exp,model=model,stratum=name,**stats(part.target,part.probability)))
            print(label,model,'diagnosed',flush=True)
    save('score_diagnostics',overall);save('calibration_bins',cal);save('fold_diagnostics',byfold)
    save('missingness_strata',strata);save('top_risk_concentration',top);save('threshold_diagnostics_NOT_selected',thresholds)

    # Does the accounting structure survive the basic identities required for a scenario?
    rules={
      'working_capital':(pol.Attr3,(pol.Attr4-1)*pol.Attr51),
      'balance_sheet':(pol.Attr2+pol.Attr10,pd.Series(1.,index=pol.index)),
      'profit_sales_Attr9':(pol.Attr23*pol.Attr9,pol.Attr1),
      'profit_total_sales_Attr36':(pol.Attr23*pol.Attr36,pol.Attr1)}
    flags=pd.DataFrame({'row':np.arange(len(pol)),'target':pol['class']})
    identities=[]
    for rule,(left,right) in rules.items():
        obs=left.notna()&right.notna()&np.isfinite(left)&np.isfinite(right)
        ok=obs&np.isclose(left,right,rtol=.02,atol=.002)
        flags[rule]=np.select([~obs,ok],['not_observed','consistent'],default='needs_definition_review')
        for state,part in flags.groupby(rule):
            identities.append({'identity':rule,'state':state,'n':len(part),'positive':int(part.target.sum()),'prevalence':part.target.mean()})
    save('accounting_identity_groups',identities);save('accounting_identity_row_flags',flags)
    memberships=polx.isna().apply(lambda r:'|'.join(r.index[r]) or 'complete',axis=1)
    patterns=pd.DataFrame({'pattern':memberships,'target':pol['class']}).groupby('pattern').target.agg(n='size',positive='sum').reset_index()
    patterns['prevalence']=patterns.positive/patterns.n;save('poland_missingness_patterns',patterns.sort_values('n',ascending=False))
    # Empirical ranges are diagnostic reference ranges, never automatic validity cutoffs.
    ranges=[]
    for col in short:
        s=pol[col];q=s.quantile([0,.01,.25,.5,.75,.99,1])
        ranges.append(dict(feature=col,observed=int(s.notna().sum()),missing=int(s.isna().sum()),negative=int(s.lt(0).sum()),zero=int(s.eq(0).sum()),
                           **dict(zip(['min','p01','p25','median','p75','p99','max'],q))))
    save('poland_core13_ranges',ranges)
    identity_scores=[]
    for exp in ['poland_file5_horizon1','poland_1y_13_business_ratios']:
        g=pred.loc[pred.experiment.eq(exp)&pred.model.eq('hist_gradient_boosting')].merge(flags,on=['row','target'],validate='one_to_one')
        for name in rules:
            for state,part in g.groupby(name):
                identity_scores.append(dict(experiment=exp,identity=name,state=state,**stats(part.target,part.probability)))
    save('accounting_identity_score_strata',identity_scores)

    # Taiwan: dropping all outlier rows would discard nearly the whole dataset.
    extremeness=taix.abs().ge(1e6);rows=[]
    for k,mask in [('any_feature_ge_1m',extremeness.any(axis=1)),('no_feature_ge_1m',~extremeness.any(axis=1))]:
        rows.append(dict(group=k,n=int(mask.sum()),positive=int(tai.loc[mask,'Bankrupt?'].sum())))
    save('taiwan_extreme_row_retention',rows)
    tai_ranges=[]
    for c in ['Current Ratio','Quick Ratio','Debt ratio %','Net Income to Total Assets','Cash/Total Assets','Working Capital to Total Assets','Total Asset Growth Rate']:
        for y,h in tai.groupby('Bankrupt?'):
            q=h[c].quantile([0,.01,.25,.5,.75,.99,1]);tai_ranges.append(dict(feature=c,target=y,n=len(h),ge_1m=int(h[c].abs().ge(1e6).sum()),**dict(zip(['min','p01','p25','median','p75','p99','max'],q))))
    save('taiwan_input_scale_by_target',tai_ranges)

    # Next-round event evidence and the quality of the historical availability proxy.
    candidates=read(SRC/'cb2013_first_round_feasibility.csv');candidates['date']=pd.to_datetime(candidates.date)
    eligible=candidates.age_at_first_round_years.between(0,15)&candidates.country_code.notna()
    flow=[]
    gates=[('first_pass_candidates',np.ones(len(candidates),dtype=bool)),('age_0_15_and_known_country',eligible),
           ('eligible_and_round_record_created_by_event',eligible&candidates.record_available_by_round),
           ('eligible_and_both_records_created_by_event',eligible&candidates.record_available_by_round&candidates.company_record_available_by_round)]
    for label,mask in gates:
        h=candidates.loc[mask];flow.append(dict(gate=label,n=len(h),positive=int(h.next_round_within_12m.sum()),regional=int(h.regional.sum()),egypt=int(h.country_code.eq('EGY').sum())))
    save('funding_availability_funnel',flow)
    funding=read(SRC/'funding_temporal_predictions.csv');funding['year']=pd.to_datetime(funding.date).dt.year
    funding_diag=[];funding_cal=[]
    train_prev=float(candidates.loc[eligible&candidates.date.between('2000-01-01','2009-12-31'),'next_round_within_12m'].mean())
    for model,g in funding.groupby('model'):
        for name,part in [('global',g),('regional',g.loc[g.regional])]:
            funding_diag.append(dict(model=model,subset=name,**stats(part.target,part.probability),
                                     training_prevalence=train_prev,training_prevalence_brier=brier_score_loss(part.target,np.full(len(part),train_prev)),
                                     **conditional_bootstrap(part.target,part.probability,part.object_id)))
            funding_cal.extend(bins(part,'funding_'+name,model))
        for year,part in g.groupby('year'):
            funding_diag.append(dict(model=model,subset=str(year),**stats(part.target,part.probability)))
    save('funding_score_diagnostics',funding_diag);save('funding_calibration_bins',funding_cal)
    cohorts=[]
    for label,mask in [('train_2000_2009',eligible&candidates.date.between('2000-01-01','2009-12-31')),
                       ('gap_2010',eligible&candidates.date.dt.year.eq(2010)),
                       ('test_2011_2012',eligible&candidates.date.between('2011-01-01','2012-12-12'))]:
        h=candidates.loc[mask];cohorts.append(dict(cohort=label,n=len(h),positive=int(h.next_round_within_12m.sum()),rate=h.next_round_within_12m.mean(),
                                                missing_or_zero_amount=int((h.raised_amount_usd.isna()|h.raised_amount_usd.le(0)).sum()),regional=int(h.regional.sum())))
    save('funding_cohorts',cohorts)

    macro=read(PROC/'egypt_macro_annual_long.csv');pivot=macro.pivot(index='year',columns='indicator_code',values='value').sort_index()
    fx=pivot['PA.NUS.FCRF'];lend=pivot['FR.INR.LEND']
    shocks=pd.DataFrame({'year':pivot.index,'fx_annual_mean_change_pct':fx.pct_change(fill_method=None).to_numpy()*100,
                         'inflation_pct':pivot['FP.CPI.TOTL.ZG'].to_numpy(),
                         'lending_change_percentage_points':lend.diff().to_numpy(),
                         'lending_rate_pct':lend.to_numpy(),'gdp_growth_pct':pivot['NY.GDP.MKTP.KD.ZG'].to_numpy()})
    save('egypt_historical_scenario_context',shocks.loc[shocks.year.between(2010,2025)])
    coverage=[]
    for code,g in macro.groupby('indicator_code'):
        obs=g.loc[g.value.notna()]; recent=g.loc[g.year.between(2015,2025)]
        coverage.append(dict(indicator=code,last_observed_year=int(obs.year.max()) if len(obs) else None,
                             observations_2015_2025=int(recent.value.notna().sum()),slots_2015_2025=len(recent),
                             units_source=g.indicator_name.iloc[0],source_vintage=g.source_last_updated.iloc[0]))
    save('egypt_context_readiness',coverage)

    # Charts draw from exported tables, with numeric labels and chart-data sidecars.
    diagnostics=pd.DataFrame(overall);cb=pd.DataFrame(cal)
    fig,axes=plt.subplots(1,2,figsize=(13,5),layout='constrained')
    for ax,exps in zip(axes,[list(focus)[:2],list(focus)[2:]]):
        for exp in exps:
            h=cb.loc[cb.experiment.eq(exp)&cb.model.eq('hist_gradient_boosting')]
            ax.plot(h.mean_score,h.observed_rate,'o-',label=focus[exp][0])
        ax.plot([0,1],[0,1],'--',color='#777',label='Reference: observed = predicted')
        ax.set(xlim=(0,1),ylim=(0,1),xlabel='Mean saved model score',ylabel='Observed bankruptcy fraction')
        ax.legend(fontsize=8);ax.set_title('Uncalibrated scores: OOF decile bins')
    fig.savefig(FIG/'01_reliability.png',dpi=145);plt.close(fig)
    h=pd.DataFrame(strata);h=h.loc[h.model.eq('hist_gradient_boosting')&h.stratum.isin(['all64_complete','any64_missing','only_Attr37_missing','other_features_missing'])]
    fig,axes=plt.subplots(1,2,figsize=(13,5),layout='constrained')
    for ax,metric in zip(axes,['auc','ap']):
        p=h.pivot(index='stratum',columns='experiment',values=metric)
        p.columns=['13 ratios' if '13_' in x else '64 ratios' for x in p.columns]
        p.plot.barh(ax=ax,color=['#a63838','#4c6575']);ax.set_xlim(0,1);ax.set_title('OOF '+metric.upper()+' by availability (overlapping subsets)')
        ax.set_ylabel('')
    fig.savefig(FIG/'02_missingness_strata.png',dpi=145);plt.close(fig)
    h=pd.DataFrame(top);h=h.loc[h.model.eq('hist_gradient_boosting')&h.fraction.eq(.1)]
    fig,ax=plt.subplots(figsize=(10,4),layout='constrained');bars=ax.barh([focus[e][0] for e in h.experiment],h.precision,color='#4c6575')
    ax.bar_label(bars,fmt='%.3f');ax.set(xlim=(0,1),xlabel='Observed bankruptcy fraction in top 10% of OOF scores',title='Ranking usefulness is different from probability accuracy')
    fig.savefig(FIG/'03_top_decile.png',dpi=145);plt.close(fig)
    h=pd.DataFrame(funding_diag);h=h.loc[h.model.eq('hist_gradient_boosting')&h.subset.isin(['global','regional'])]
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
    axes[0].errorbar(h.auc,h.subset,xerr=np.vstack([h.auc-h.auc_low,h.auc_high-h.auc]),fmt='o',capsize=5,color='#4c6575')
    axes[0].axvline(.5,color='gray',ls='--');axes[0].set(xlim=(.35,.75),xlabel='AUC; conditional 95% bootstrap interval',title='Next recorded round: saved temporal test')
    x=np.arange(len(h));axes[1].bar(x-.18,h.mean_score,width=.36,label='Mean score',color='#a63838');axes[1].bar(x+.18,h.prevalence,width=.36,label='Observed rate',color='#4c6575');axes[1].set_xticks(x,h.subset);axes[1].set_ylim(0,1);axes[1].legend();axes[1].set_title('Scores overstate event frequency in this test')
    fig.savefig(FIG/'04_funding_reliability.png',dpi=145);plt.close(fig)
    m=read(SRC/'missingness_benchmark_results.csv');full=reference.loc[reference.model.eq('hist_gradient_boosting')&reference.experiment.str.contains('horizon')].copy()
    full['horizon']=full.experiment.str.extract(r'horizon(\d+)').astype(int)
    m=m.loc[m.model.eq('hist_gradient_boosting')].copy();m['horizon']=6-m.experiment.str.extract(r'file(\d+)').astype(int)
    paired=full[['horizon','roc_auc']].merge(m[['horizon','roc_auc']],on='horizon',suffixes=('_full','_missing')).sort_values('horizon')
    save('verified_missingness_chart_data',paired)
    fig,ax=plt.subplots(figsize=(9,4),layout='constrained')
    for c,label,mark in [('roc_auc_full','64 values + indicators','o'),('roc_auc_missing','Missingness indicators only','s')]:
        ax.plot(paired.horizon,paired[c],marker=mark,label=label)
        for x,y in zip(paired.horizon,paired[c]):ax.annotate(f'{y:.3f}',(x,y),xytext=(0,8),textcoords='offset points',ha='center',fontsize=9)
    ax.set(ylim=(.65,1),xticks=[1,2,3,4,5],xlabel='Separate forecast horizons (years)',ylabel='Saved OOF ROC-AUC',title='Both curves: HistGradientBoosting; verified result tables');ax.legend(loc='lower left')
    fig.savefig(FIG/'05_verified_missingness_control.png',dpi=145);plt.close(fig)
    h=shocks.loc[shocks.year.between(2010,2025)]
    fig,axes=plt.subplots(1,3,figsize=(14,4),layout='constrained')
    for ax,col,title in zip(axes,['fx_annual_mean_change_pct','inflation_pct','lending_change_percentage_points'],['Change in annual mean EGP/USD (%)','Annual CPI inflation (%)','Lending-rate change (percentage points)']):
        ax.bar(h.year,h[col],color='#4c6575');ax.axhline(0,color='gray',lw=.7);ax.set_title(title,fontsize=10);ax.tick_params(axis='x',rotation=45)
    fig.suptitle('Egypt: historical context, not a forecast or fitted shock distribution')
    fig.savefig(FIG/'06_egypt_shocks.png',dpi=145);plt.close(fig)
    jsave('analysis_protocol',{'analysis_date':'2026-11-06','new_models_fitted':0,'existing_models_retrained':0,
        'bootstrap_replicates':800,'bootstrap_scope':'Conditional on saved OOF/test scores; exact feature-vector cluster bootstrap for financial tables. Does not resample model fitting, unknown company clusters or countries.',
        'calibration':'Diagnostic decile reliability only; no calibration mapping fitted.',
        'subgroups':'Post-hoc and some overlap. Missingness-stratified results are not models retrained on complete cases.',
        'thresholds':'Descriptive sensitivity only; not selected on test data for deployment.',
        'baseline_brier':'The baseline_brier column is the descriptive constant at the observed subgroup prevalence, not a fitted comparator. Funding also reports a true earlier-training-prevalence comparator.',
        'inputs_sha256':INPUTS})
    print('PHASE TWO COMPLETE. No new model fitting.',flush=True)
    print(pd.DataFrame(overall).loc[lambda x:x.model.eq('hist_gradient_boosting'),['label','auc','auc_low','auc_high','mean_score','prevalence','brier','baseline_brier']].to_string(index=False))
    print(pd.DataFrame(flow).to_string(index=False))

if __name__=='__main__': main()
