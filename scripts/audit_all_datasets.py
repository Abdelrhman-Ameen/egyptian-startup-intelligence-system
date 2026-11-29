"""Audit the ten acquired dataset families without changing their source files."""
from pathlib import Path
import hashlib
import itertools
import json
import re
import unicodedata
import zipfile
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pyreadstat

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'research/2026-10-08'
RAW, PROC = BASE / 'raw', BASE / 'processed'
OUT = ROOT / 'reports/dataset_review'
TABLE = OUT / 'tables'
FIG = OUT / 'figures'
for p in [OUT, TABLE, FIG]:
    p.mkdir(parents=True, exist_ok=True)

def save_json(name, value):
    (OUT / f'{name}.json').write_text(json.dumps(value, indent=2, ensure_ascii=False, default=str), encoding='utf-8')

def read_zip(archive, member=None, **kwargs):
    with zipfile.ZipFile(RAW / archive) as z:
        member = member or next(n for n in z.namelist() if n.endswith('.csv'))
        with z.open(member) as f:
            try:
                df = pd.read_csv(f, low_memory=False, **kwargs)
            except UnicodeDecodeError:
                with z.open(member) as f2:
                    df = pd.read_csv(f2, low_memory=False, encoding='latin1', **kwargs)
    df.columns = df.columns.str.strip()
    return df

def load_all():
    spain, _ = pyreadstat.read_sav(ROOT / 'research/2026-10-23/spain_technology_ventures/raw/technology_entrepreneurs.sav')
    data = {'spain': spain}
    for i in range(1, 6):
        data[f'poland_{i}year'] = pd.read_csv(PROC / f'uci_poland_{i}year.csv', na_values=['?'])
    data['taiwan'] = pd.read_csv(PROC / 'uci_taiwan_bankruptcy.csv')
    data['taiwan'].columns = data['taiwan'].columns.str.strip()
    objects = read_zip('kaggle_crunchbase_2013.zip', 'objects.csv')
    data['crunchbase_2013'] = objects.loc[objects.entity_type.eq('Company')].copy()
    data['crunchbase_outcomes'] = read_zip('kaggle_crunchbase_outcomes.zip')
    data['crunchbase_investments'] = read_zip('kaggle_crunchbase_investments.zip').dropna(how='all')
    for k in ['crunchbase_outcomes', 'crunchbase_investments']:
        s = data[k]['funding_total_usd'].astype('string').str.replace(',', '', regex=False).str.strip()
        data[k]['funding_total_usd'] = pd.to_numeric(s, errors='coerce')
    data['startup_success'] = read_zip('kaggle_startup_success.zip')
    idea = json.loads((RAW / 'ideaproof_startup_failures.json').read_text(encoding='utf-8'))
    data['ideaproof'] = pd.DataFrame(idea['records']).replace('', np.nan)
    for c in ['founded','failed','funding_raised_usd_millions']:
        data['ideaproof'][c] = pd.to_numeric(data['ideaproof'][c], errors='coerce')
    yc = pd.DataFrame(json.loads((RAW / 'yc_companies.json').read_text(encoding='utf-8')))
    for c in yc.columns:
        if yc[c].map(lambda x:isinstance(x,(list,dict))).any():
            yc[c] = yc[c].map(lambda x:json.dumps(x, ensure_ascii=False) if isinstance(x,(list,dict)) else x)
    data['yc'] = yc.replace('', np.nan)
    data['worldbank'] = pd.read_csv(PROC / 'mena_emerging_macro_annual_long.csv')
    data['worldbank_egypt'] = pd.read_csv(PROC / 'egypt_macro_annual_long.csv')
    return data

def counts(s):
    return {str(k):int(v) for k,v in s.fillna('<missing>').value_counts().items()}

def dates(s):
    return pd.to_datetime(s, errors='coerce', format='mixed')

def bh(p):
    p=np.asarray(p); order=np.argsort(p); q=np.empty(len(p))
    q[order]=np.minimum(1,np.minimum.accumulate((p[order]*len(p)/np.arange(1,len(p)+1))[::-1])[::-1])
    return q

TARGETS = {'spain':'Survival_2014','taiwan':'Bankrupt?', 'startup_success':'labels'}
TARGETS.update({f'poland_{i}year':'class' for i in range(1,6)})

def profile(name, df):
    numeric = df.select_dtypes(include='number')
    result={'rows':len(df),'columns':len(df.columns),'cells':int(df.size),
            'missing_cells':int(df.isna().sum().sum()),'missing_pct':float(df.isna().sum().sum()/df.size*100),
            'exact_duplicate_rows':int(df.duplicated().sum()),
            'constant_columns':df.columns[df.nunique(dropna=True)<=1].tolist(),
            'complete_rows':int(df.notna().all(axis=1).sum()),
            'numeric_columns':len(numeric.columns),'columns_list':df.columns.tolist()}
    info=[]
    for col in df:
        s=df[col]; row={'dataset':name,'feature':col,'dtype':str(s.dtype),'missing':int(s.isna().sum()),'missing_pct':float(s.isna().mean()*100),'unique':int(s.nunique())}
        if pd.api.types.is_numeric_dtype(s):
            finite=pd.to_numeric(s, errors='coerce').astype(float).replace([np.inf,-np.inf],np.nan).dropna()
            row.update({'infinite':int(np.isinf(s.astype(float)).sum()),'zero':int(s.eq(0).sum()),'negative':int(s.lt(0).sum())})
            if len(finite):
                q=finite.quantile([0,.01,.25,.5,.75,.99,1]);row.update(dict(zip(['min','p01','p25','median','p75','p99','max'],q.tolist())))
                iqr=q.loc[.75]-q.loc[.25]
                row['iqr_flagged']=int(((finite<q.loc[.25]-1.5*iqr)|(finite>q.loc[.75]+1.5*iqr)).sum())
                row['outside_0_1']=int(((finite<0)|(finite>1)).sum())
        else:
            row['top_values']=json.dumps(s.value_counts().head(5).to_dict(),ensure_ascii=False,default=str)
        info.append(row)
    pd.DataFrame(info).to_csv(TABLE/f'{name}_columns.csv',index=False)
    if 'status' in df: result['status']=counts(df.status)
    if 'country_code' in df:
        scope=pd.read_csv(PROC/'country_scope_reference.csv')
        regional=set(scope.loc[scope.in_project_scope,'country_code'])
        mena=set(scope.loc[scope.in_project_mena,'country_code'])
        result['geography']={'known':int(df.country_code.notna().sum()),'unique':int(df.country_code.nunique()),'regional':int(df.country_code.isin(regional).sum()),'mena':int(df.country_code.isin(mena).sum()),'egypt':int(df.country_code.eq('EGY').sum()),'top':counts(df.country_code.head(0))}
        result['geography']['top']=dict(list(counts(df.country_code).items())[:12])
        if 'status' in df:
            for label, mask in [('regional',df.country_code.isin(regional)),('mena',df.country_code.isin(mena)),('egypt',df.country_code.eq('EGY'))]:
                result['geography'][label+'_status']=counts(df.loc[mask,'status'])
            df.groupby(['country_code','status'],dropna=False).size().rename('rows').reset_index().to_csv(TABLE/f'{name}_country_status.csv',index=False)
    timeline=[]
    for c in df:
        if c.endswith('_at') and not pd.api.types.is_numeric_dtype(df[c]):
            dt=dates(df[c]); timeline.append({'feature':c,'present':int(df[c].notna().sum()),'parsed':int(dt.notna().sum()),'min':str(dt.min()),'max':str(dt.max()),'jan_1':int((dt.dt.month.eq(1)&dt.dt.day.eq(1)).sum()),'after_retrieval':int(dt.gt('2026-10-08').sum())})
    result['dates']=timeline
    target=TARGETS.get(name)
    if target in df:
        y=pd.to_numeric(df[target],errors='coerce');result['target']=counts(y)
        result['feature_duplicate_rows']=int(df.drop(columns=target).duplicated().sum())
        h=pd.util.hash_pandas_object(df.drop(columns=target),index=False)
        result['conflicting_duplicate_feature_groups']=int(pd.DataFrame({'h':h,'y':y}).groupby('h').y.nunique().gt(1).sum())
        effects=[]
        for c in numeric.columns.difference([target]):
            a=df.loc[y.eq(1),c].replace([np.inf,-np.inf],np.nan).dropna()
            b=df.loc[y.eq(0),c].replace([np.inf,-np.inf],np.nan).dropna()
            if min(len(a),len(b))<3 or df[c].nunique()<2:continue
            test=mannwhitneyu(a,b,alternative='two-sided')
            effects.append({'feature':c,'n_positive':len(a),'n_negative':len(b),'positive_median':a.median(),'negative_median':b.median(),'rank_biserial':2*test.statistic/(len(a)*len(b))-1,'p':test.pvalue})
        if effects:
            e=pd.DataFrame(effects);e['q_bh']=bh(e.p);e['abs_effect']=e.rank_biserial.abs();e.sort_values('abs_effect',ascending=False).to_csv(TABLE/f'{name}_associations.csv',index=False)
        corr=numeric.corr(method='spearman'); upper=corr.where(np.triu(np.ones(corr.shape),1).astype(bool)).stack().rename('spearman').reset_index()
        upper.columns=['feature1','feature2','spearman'];upper['absolute']=upper.spearman.abs();upper.sort_values('absolute',ascending=False).to_csv(TABLE/f'{name}_correlations.csv',index=False)
        result['correlation_pairs_above_095']=int(upper.absolute.gt(.95).sum())
    return result

def audit_startups(data):
    result={}; cb=data['crunchbase_2013']; out=data['crunchbase_outcomes']; inv=data['crunchbase_investments']; suc=data['startup_success']
    for name in ['crunchbase_2013','crunchbase_outcomes','crunchbase_investments','startup_success']:
        df=data[name]; f=dates(df.founded_at); first=dates(df.first_funding_at);last=dates(df.last_funding_at)
        r={'funding_before_founding':int((first<f).sum()),'last_before_first':int((last<first).sum()),'zero_funding':int(df.funding_total_usd.eq(0).sum()),'missing_funding':int(df.funding_total_usd.isna().sum()),'negative_funding':int(df.funding_total_usd.lt(0).sum()),'founded_before_1980':int(f.lt('1980-01-01').sum()),'founding_jan1_pct_of_known':float(((f.dt.month==1)&(f.dt.day==1)).sum()/max(f.notna().sum(),1)*100)}
        key='id' if name in ['crunchbase_2013','startup_success'] else 'permalink'
        r['duplicate_identifier']=int(df[key].duplicated().sum())
        if 'closed_at' in df:
            closed=dates(df.closed_at);isclosed=df.status.eq('closed')
            r.update({'closed_with_date':int((isclosed&closed.notna()).sum()),'closed_without_date':int((isclosed&closed.isna()).sum()),'nonclosed_with_close_date':int((~isclosed&closed.notna()).sum()),'closed_before_founded':int((closed<f).sum()),'funding_after_closure':int((last>closed).sum())})
        df.groupby('status',dropna=False).agg(n=('status','size'),funding_known=('funding_total_usd','count'),median_funding=('funding_total_usd','median'),median_rounds=('funding_rounds','median')).to_csv(TABLE/f'{name}_status_funding.csv')
        result[name]=r
    result['startup_success']['label_status']=pd.crosstab(suc.labels,suc.status).to_dict()
    result['startup_success']['id_object_id_equal']=bool(suc.id.equals(suc.object_id))
    result['startup_success']['negative_ages']={c:int(suc[c].lt(0).sum()) for c in suc if c.startswith('age_')}
    result['startup_success']['state_disagreements']=int((suc.state_code.ne(suc['state_code.1'])&suc['state_code.1'].notna()).sum())
    result['startup_success']['id_overlap_cb2013']=int(suc.id.isin(cb.id).sum())
    cross=suc.merge(cb[['id','status']],on='id',suffixes=('_success','_2013'))
    result['startup_success']['overlap_status_agree']=int(cross.status_success.eq(cross.status_2013).sum())
    norm=lambda s:s.astype('string').str.lower().str.strip().str.replace('/company/','/organization/',regex=False).str.rstrip('/')
    frames={k:pd.DataFrame({'key':norm(data[k].permalink),'status':data[k].status}) for k in ['crunchbase_2013','crunchbase_outcomes','crunchbase_investments']}
    overlaps=[]
    for a,b in itertools.combinations(frames,2):
        aa=frames[a].dropna(subset=['key']).drop_duplicates('key');bb=frames[b].dropna(subset=['key']).drop_duplicates('key'); m=aa.merge(bb,on='key',suffixes=('_a','_b'))
        overlaps.append({'a':a,'b':b,'matched_permalinks':len(m),'status_agrees':int(m.status_a.eq(m.status_b).sum()),'status_differs_or_missing':int(m.status_a.ne(m.status_b).sum())})
        pd.crosstab(m.status_a,m.status_b).to_csv(TABLE/f'overlap_{a}_{b}_status.csv')
    pd.DataFrame(overlaps).to_csv(TABLE/'source_overlap.csv',index=False)
    result['overlaps']=overlaps
    # Funding type totals and named rounds describe overlapping dimensions, not additive cash.
    types=['seed','venture','equity_crowdfunding','undisclosed','convertible_note','debt_financing','angel','grant','private_equity','post_ipo_equity','post_ipo_debt','secondary_market','product_crowdfunding']
    type_sum=inv[types].sum(axis=1,min_count=1);known=inv.funding_total_usd.notna()
    result['crunchbase_investments']['type_sum_matches_total']=int(np.isclose(type_sum[known],inv.loc[known,'funding_total_usd'],rtol=1e-5,atol=1).sum())
    result['crunchbase_investments']['total_known']=int(known.sum())
    result['crunchbase_investments']['round_sums_exceed_venture']=int((inv[[f'round_{c}' for c in 'ABCDEFGH']].sum(axis=1)>inv.venture+1).sum())
    result['crunchbase_investments']['all_round_type_amounts_zero']=int(inv[types].eq(0).all(axis=1).sum())
    rounds=read_zip('kaggle_crunchbase_2013.zip','funding_rounds.csv'); investments=read_zip('kaggle_crunchbase_2013.zip','investments.csv')
    related={};scope=pd.read_csv(PROC/'country_scope_reference.csv');region=set(scope.loc[scope.in_project_scope,'country_code'])
    company_region=cb.set_index('id').country_code.isin(region)
    for member in ['funding_rounds.csv','investments.csv','acquisitions.csv','ipos.csv','milestones.csv','relationships.csv','degrees.csv','offices.csv','people.csv','funds.csv']:
        d=read_zip('kaggle_crunchbase_2013.zip',member)
        rr={'rows':len(d),'columns':len(d.columns),'duplicates':int(d.duplicated().sum())}
        key=next((k for k in ['object_id','funded_object_id','acquired_object_id','relationship_object_id'] if k in d),None)
        if key:
            rr['unique_entities']=int(d[key].nunique());rr['rows_matched_company']=int(d[key].isin(cb.id).sum());rr['regional_rows']=int(d[key].isin(company_region[company_region].index).sum())
        if member=='funding_rounds.csv':
            rdate=dates(d.funded_at)
            rr.update({'known_dates':int(rdate.notna().sum()),'duplicate_company_date_type':int(d.duplicated(['object_id','funded_at','funding_round_type']).sum()),'first_date':str(rdate.min()),'last_date':str(rdate.max()),'positive_amounts':int(d.raised_amount_usd.gt(0).sum()),'zero_amounts':int(d.raised_amount_usd.eq(0).sum()),'missing_amounts':int(d.raised_amount_usd.isna().sum()),'positive_pre_money':int(d.pre_money_valuation_usd.gt(0).sum()),'positive_post_money':int(d.post_money_valuation_usd.gt(0).sum()),'source_url_present':int(d.source_url.notna().sum()),'missing_participants':int(d.participants.isna().sum())})
            rr['round_types']=counts(d.funding_round_type)
            merged=d.merge(cb[['id','founded_at','closed_at','country_code']],left_on='object_id',right_on='id',how='left',suffixes=('','_company'))
            rr['round_before_founding']=int((dates(merged.funded_at)<dates(merged.founded_at)).sum());rr['round_after_closure']=int((dates(merged.funded_at)>dates(merged.closed_at)).sum())
            by=d.assign(year=rdate.dt.year).groupby('year').agg(rounds=('id','size'),positive_amount=('raised_amount_usd',lambda x:int(x.gt(0).sum())),median_positive_usd=('raised_amount_usd',lambda x:x[x>0].median()))
            by.to_csv(TABLE/'cb2013_funding_by_year.csv')
            d.groupby('funding_round_type').agg(rows=('id','size'),positive=('raised_amount_usd',lambda x:int(x.gt(0).sum())),median_positive_usd=('raised_amount_usd',lambda x:x[x>0].median())).to_csv(TABLE/'cb2013_funding_by_type.csv')
        related[member]=rr
    result['cb2013_relational_tables']=related
    # Event-time audit for a 12-month funding question. Negative means no recorded round.
    eligible=rounds.assign(date=dates(rounds.funded_at)).dropna(subset=['date'])
    eligible=eligible.loc[eligible.object_id.isin(cb.id)&eligible.date.between('1990-01-01','2012-12-31')].copy()
    all_events=rounds.assign(date=dates(rounds.funded_at)).dropna(subset=['date']).sort_values(['object_id','date'])
    event_days=all_events.drop_duplicates(['object_id','date']).copy()
    event_days['next_date']=event_days.groupby('object_id').date.shift(-1)
    first=event_days.groupby('object_id',as_index=False).first()
    # .first would skip NaT in next_date; preserve the actual first event row instead.
    first=event_days.drop_duplicates('object_id',keep='first').copy()
    observed_end = all_events.date.max()
    first=first.loc[first.object_id.isin(cb.id)&first.date.between('1990-01-01',observed_end-pd.DateOffset(years=1))].copy()
    first['next_round_within_12m']=(first.next_date.notna()&(first.next_date<=first.date+pd.DateOffset(years=1))).astype(int)
    first=first.merge(cb[['id','country_code','category_code','founded_at','created_at']],left_on='object_id',right_on='id',suffixes=('','_company'))
    first['regional']=first.country_code.isin(region);first['age_at_first_round_years']=(first.date-dates(first.founded_at)).dt.days/365.25
    first['record_available_by_round']=dates(first.created_at)<=first.date
    first['company_record_available_by_round']=dates(first.created_at_company)<=first.date
    first[['object_id','date','next_date','next_round_within_12m','country_code','category_code','raised_amount_usd','age_at_first_round_years','regional','record_available_by_round','company_record_available_by_round']].to_csv(TABLE/'cb2013_first_round_feasibility.csv',index=False)
    result['funding_target_feasibility']={'assumed_followup_cutoff':str(observed_end.date())+'; last recorded round date, not verified complete coverage','rows_first_round_1990_2012':len(first),'positive_12m':int(first.next_round_within_12m.sum()),'regional_rows':int(first.regional.sum()),'regional_positive':int(first.loc[first.regional,'next_round_within_12m'].sum()),'egypt_rows':int(first.country_code.eq('EGY').sum()),'egypt_positive':int(first.loc[first.country_code.eq('EGY'),'next_round_within_12m'].sum()),'negative_age':int(first.age_at_first_round_years.lt(0).sum()),'round_record_available_by_event':int(first.record_available_by_round.sum()),'company_record_available_by_event':int(first.company_record_available_by_round.sum())}
    return result

def audit_financial(data):
    rows=[]; hashes={}; result={}
    for i in range(1,6):
        key=f'poland_{i}year';d=data[key];x=d.drop(columns='class')
        h=pd.util.hash_pandas_object(x,index=False);hashes[key]=set(h)
        rows.append({'file':key,'horizon_years':6-i,'rows':len(d),'bankrupt':int(d['class'].sum()),'bankrupt_pct':float(d['class'].mean()*100),'complete_rows':int(x.notna().all(axis=1).sum()),'complete_bankrupt':int(d.loc[x.notna().all(axis=1),'class'].sum()),'missing_pct':float(x.isna().mean().mean()*100),'most_missing':x.isna().mean().idxmax(),'most_missing_pct':float(x.isna().mean().max()*100),'duplicate_features':int(h.duplicated().sum())})
    pd.DataFrame(rows).to_csv(TABLE/'poland_horizons.csv',index=False)
    intersections=[{'a':a,'b':b,'exact_feature_vectors_shared':len(hashes[a]&hashes[b])} for a,b in itertools.combinations(hashes,2)]
    pd.DataFrame(intersections).to_csv(TABLE/'poland_cross_file_duplicates.csv',index=False)
    result['poland']=rows;result['cross_file_exact_matches']=intersections
    t=data['taiwan']; features=t.drop(columns='Bankrupt?')
    result['taiwan']={'constant':features.columns[features.nunique()<=1].tolist(),'features_entirely_in_0_1':int(((features.min()>=0)&(features.max()<=1)).sum()),'features_above_1e6':features.columns[features.max()>1e6].tolist(),'large_values_counts':{c:int(features[c].gt(1e6).sum()) for c in features if features[c].max()>1e6}}
    return result

def audit_other(data):
    result={};idea=data['ideaproof'];yc=data['yc'];w=data['worldbank'];eg=data['worldbank_egypt']
    text=idea[['name','failure_reason','lesson']].fillna('').agg(' '.join,axis=1)
    patterns={'valuation_or_downround':r'valuation|down.?round|markdown|write.?down','acquisition_or_sale':r'acqui|sold|sale|merg','bankruptcy_or_insolvency':r'bankrupt|insolven|chapter 11|administration','shutdown_or_closure':r'shut|closed|closure|ceased','still_operating_wording':r'still operat|continues to operat|remain.*operat|not.*shut|not.*fail|survived|survives','non_usd_currency_in_text':r'AUD|EUR|GBP|INR|CAD|\bRs\b|crore|yuan|rupee|RMB'}
    flag=pd.DataFrame({'name':idea.name,'failed':idea.failed,'country':idea.country,'failure_reason':idea.failure_reason,'lesson':idea.lesson,'url':idea.url})
    for k,p in patterns.items():flag[k]=text.str.contains(p,case=False,regex=True)
    flag.to_csv(TABLE/'ideaproof_event_wording_audit.csv',index=False)
    result['ideaproof']={'countries':counts(idea.country),'year_min':int(idea.failed.min()),'year_max':int(idea.failed.max()),'negative_lifetimes':int((idea.failed<idea.founded).sum()),'same_year_lifetimes':int(idea.failed.eq(idea.founded).sum()),'future_failed_year':int(idea.failed.gt(2026).sum()),'duplicate_names':int(idea.name.str.lower().duplicated().sum()),'duplicate_slugs':int(idea.slug.duplicated().sum()),'wording_flags_nonexclusive':{k:int(flag[k].sum()) for k in patterns},'empty_peak_valuation':int(idea.peak_valuation.isna().sum()),'empty_peak_employees':int(idea.employees_at_peak.isna().sum()),'failure_reason_unique':int(idea.failure_reason.nunique()),'funding_zero':int(idea.funding_raised_usd_millions.eq(0).sum()),'external_evidence_columns':[c for c in idea if 'source' in c]}
    idea.failure_reason.value_counts().rename('rows').head(30).to_csv(TABLE/'ideaproof_failure_reasons.csv')
    yc['batch_year']=pd.to_numeric(yc.batch.str.extract(r'(\d{4})')[0],errors='coerce')
    yc.groupby(['batch_year','status'],dropna=False).size().rename('rows').reset_index().to_csv(TABLE/'yc_cohort_status.csv',index=False)
    yc.groupby(['industry','status'],dropna=False).size().rename('rows').reset_index().to_csv(TABLE/'yc_industry_status.csv',index=False)
    regional=pd.read_csv(PROC/'yc_mena_emerging_location_candidates.csv');egypt=pd.read_csv(PROC/'yc_egypt_location_candidates.csv')
    result['yc']={'status':counts(yc.status),'regional_rows':len(regional),'regional_status':counts(regional.status),'egypt_rows':len(egypt),'egypt_status':counts(egypt.status),'zero_team_size':int(yc.team_size.eq(0).sum()),'negative_team_size':int(yc.team_size.lt(0).sum()),'duplicate_id':int(yc.id.duplicated().sum()),'duplicate_slug':int(yc.slug.duplicated().sum()),'batch_year_min':float(yc.batch_year.min()),'batch_year_max':float(yc.batch_year.max()),'missing_batch_year':int(yc.batch_year.isna().sum()),'no_company_founding_date':'founded_at' not in yc,'has_closure_date':'closed_at' in yc,'app_answers_present':int(yc.app_answers.notna().sum())}
    checks=[]
    for name,d in [('regional',w),('egypt',eg)]:
        for code,g in d.groupby('indicator_code'):
            known=g[g.value.notna()]
            checks.append({'extract':name,'indicator':code,'description':g.indicator_name.iloc[0],'slots':len(g),'known':len(known),'missing_pct':float(g.value.isna().mean()*100),'first_year':int(known.year.min()) if len(known) else None,'latest_year':int(known.year.max()) if len(known) else None,'countries':int(g.country_code.nunique()),'countries_with_value':int(known.country_code.nunique()),'min':known.value.min(),'max':known.value.max()})
    pd.DataFrame(checks).to_csv(TABLE/'macro_coverage.csv',index=False)
    w.assign(known=w.value.notna()).groupby(['year','indicator_code']).agg(known=('known','sum'),slots=('known','size')).reset_index().to_csv(TABLE/'macro_coverage_by_year.csv',index=False)
    egypt_recent=eg.loc[eg.year.ge(2015)].pivot(index='year',columns='indicator_code',values='value');egypt_recent.to_csv(TABLE/'egypt_macro_2015_2025.csv')
    keys=['country_code','year','indicator_code']; merged=w.merge(eg,on=keys,suffixes=('_regional','_egypt'))
    same=np.isclose(merged.value_regional,merged.value_egypt,equal_nan=True)
    result['worldbank']={'regional_rows':len(w),'countries':int(w.country_code.nunique()),'indicators':int(w.indicator_code.nunique()),'years':[int(w.year.min()),int(w.year.max())],'known_values':int(w.value.notna().sum()),'duplicate_keys':int(w.duplicated(keys).sum()),'egypt_rows':len(eg),'egypt_known':int(eg.value.notna().sum()),'egypt_indicators':int(eg.indicator_code.nunique()),'overlapping_slots':len(merged),'overlap_equal_including_missing':int(same.sum()),'source_vintages':counts(w.source_last_updated),'coverage':checks}
    return result

def charts(data, profiles, financial):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    chosen=['spain','poland_5year','taiwan','crunchbase_2013','crunchbase_outcomes','crunchbase_investments','startup_success','ideaproof','yc','worldbank']
    for k in chosen:
        d=data[k];fig,ax=plt.subplots(1,2,figsize=(13,5),layout='constrained')
        if k in TARGETS:
            col=TARGETS[k];c=d[col].value_counts(dropna=False).sort_index();labs=[str(v) for v in c.index]
            if k=='spain':labs=['Not surviving (0)','Surviving (1)','Unknown']
            elif k in ['taiwan','poland_5year']:labs=['Not bankrupt (0)','Bankrupt (1)']
            elif k=='startup_success':labs=['Closed (0)','Acquired (1)']
            bars=ax[0].bar(labs,c.values,color=['#596b79','#ac3434','#a8a8a8'][:len(c)]);ax[0].bar_label(bars,fmt='%d');ax[0].set_title('Recorded outcome counts')
        elif 'status' in d:
            c=d.status.fillna('Unknown').value_counts();bars=ax[0].bar(c.index,c.values,color='#596b79');ax[0].bar_label(bars,fmt='%d');ax[0].set_title('Snapshot status counts');ax[0].tick_params(axis='x',rotation=20)
        elif k=='ideaproof':
            d.failed.value_counts().sort_index().plot.bar(ax=ax[0],color='#596b79');ax[0].set_title('Reported event year (events unverified)')
        else:
            cov=d.assign(known=d.value.notna()).groupby('year').known.mean()*100;ax[0].plot(cov.index,cov.values,color='#596b79');ax[0].set_title('Nonmissing regional macro slots (%)');ax[0].set_ylim(0,105)
        missing=d.isna().mean().sort_values(ascending=False).head(10)*100
        if missing.max()>0:
            ax[1].barh(missing.index[::-1],missing.values[::-1],color='#ac3434');ax[1].set_xlim(0,105);ax[1].set_xlabel('Missing values (%)');ax[1].set_title('Ten columns with most missing values')
        elif k=='taiwan':
            vals=d.select_dtypes('number').max().sort_values(ascending=False).head(10);ax[1].barh(vals.index[::-1],np.log10(vals.values[::-1]+1),color='#ac3434');ax[1].set_xlabel('log10(maximum + 1)');ax[1].set_title('Scale audit: zero missing does not mean clean units')
        else:ax[1].text(.2,.5,'No missing values in this extract',transform=ax[1].transAxes)
        fig.suptitle(k.replace('_',' ').title());fig.savefig(FIG/f'{k}_overview.png',dpi=145);plt.close(fig)
    f=pd.DataFrame(financial['poland']);fig,ax=plt.subplots(figsize=(8,4),layout='constrained');bars=ax.bar(f.horizon_years.astype(str),f.bankrupt_pct,color='#596b79');ax.bar_label(bars,fmt='%.2f%%');ax.set_xlabel('Prediction horizon in years (source definition)');ax.set_ylabel('Bankruptcy labels (%)');ax.set_title('Poland: files have different horizons and class prevalence');fig.savefig(FIG/'poland_horizons.png',dpi=145);plt.close(fig)
    yc=data['yc'];p=pd.crosstab(yc.batch_year,yc.status,normalize='index')*100;p.plot.area(stacked=True,figsize=(10,5),colormap='tab10');plt.title('YC snapshot status by batch year; not a survival curve');plt.ylabel('Share of listed profiles (%)');plt.tight_layout();plt.savefig(FIG/'yc_cohort_status.png',dpi=145);plt.close()

def main():
    data=load_all();profiles={}
    for k,d in data.items():
        print('Profiling',k,d.shape,flush=True);profiles[k]=profile(k,d)
        save_json('profiles',profiles)
    save_json('profiles',profiles)
    startups=audit_startups(data);save_json('startup_audit',startups)
    financial=audit_financial(data);save_json('financial_audit',financial)
    other=audit_other(data);save_json('other_audit',other)
    charts(data,profiles,financial)
    source_files=[p for p in RAW.iterdir() if p.suffix in ['.zip','.sav','.json']]
    manifest=[{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in source_files]
    save_json('source_manifest',manifest)
    print('Audit completed:',OUT,flush=True)

if __name__=='__main__':main()
