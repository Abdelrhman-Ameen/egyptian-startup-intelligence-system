"""Retrospective next-recorded-round experiment, not a real-time backtest.

The source is incomplete and historically backfilled. No recorded second round
does not establish that a company could not raise. Current country/sector fields
have no historical versions. This tests a research question, not deployment.
"""
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder,StandardScaler,FunctionTransformer
from audit_all_datasets import TABLE,save_json
from benchmark_dataset_candidates import signed_log,metrics

def main():
    d=pd.read_csv(TABLE/'cb2013_first_round_feasibility.csv')
    d['date']=pd.to_datetime(d.date)
    d['raised_amount_usd']=d.raised_amount_usd.where(d.raised_amount_usd>0)
    eligible=d.age_at_first_round_years.between(0,15)&d.country_code.notna()
    sample=d.loc[eligible].copy()
    train=sample.loc[sample.date.between('2000-01-01','2009-12-31')].copy()
    test=sample.loc[sample.date.between('2011-01-01','2012-12-12')].copy()
    assert not set(train.object_id)&set(test.object_id)
    num=['raised_amount_usd','age_at_first_round_years'];cat=['country_code','category_code']
    prep=ColumnTransformer([
        ('numeric',Pipeline([('log',FunctionTransformer(signed_log)),('fill',SimpleImputer(strategy='median',add_indicator=True)),('scale',StandardScaler())]),num),
        ('category',Pipeline([('fill',SimpleImputer(strategy='most_frequent')),('encode',OneHotEncoder(handle_unknown='ignore',min_frequency=10,sparse_output=False))]),cat)])
    candidates={'logistic':LogisticRegression(C=.3,class_weight='balanced',max_iter=3000),
                'hist_gradient_boosting':HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=10,min_samples_leaf=30,l2_regularization=5,class_weight='balanced',early_stopping=False,random_state=42)}
    y=train.next_round_within_12m.to_numpy();rows=[];pred=[]
    for name,est in candidates.items():
        model=Pipeline([('prep',clone(prep)),('model',est)])
        model.fit(train[num+cat],y);p=model.predict_proba(test[num+cat])[:,1]
        for subset,mask in [('global_test',np.ones(len(test),dtype=bool)),('regional_test',test.regional.to_numpy())]:
            yy=test.loc[mask,'next_round_within_12m'].to_numpy()
            rows.append({'model':name,'subset':subset,'train_rows':len(train),'test_rows':int(mask.sum()),'positive':int(yy.sum()),'test_prevalence':float(yy.mean()),**metrics(yy,p[mask])})
        pred.extend({'model':name,'object_id':r.object_id,'date':str(r.date.date()),'target':int(r.next_round_within_12m),'probability':float(prob),'regional':bool(r.regional)} for r,prob in zip(test.itertuples(),p))
    pd.DataFrame(rows).to_csv(TABLE/'funding_temporal_benchmark.csv',index=False)
    pd.DataFrame(pred).to_csv(TABLE/'funding_temporal_predictions.csv',index=False)
    save_json('funding_temporal_protocol',{'eligible_rows':len(sample),'eligible_positive':int(sample.next_round_within_12m.sum()),'eligible_regional':int(sample.regional.sum()),'eligible_regional_positive':int(sample.loc[sample.regional,'next_round_within_12m'].sum()),'training_rows':len(train),'training_positive':int(train.next_round_within_12m.sum()),'test_rows':len(test),'training_window':'2000-2009 first observed funding event','test_window':'2011-01-01 through 2012-12-12','gap_year':2010,'input_features':num+cat,'rule':'Known geography and firm age at first observed round between 0 and 15 years; source zero amounts treated as unknown.','outcome':'Another distinct recorded funding date within the following calendar year.','limitations':['Last recorded event is not proof of complete follow-up.','Historical records were backfilled.','Country and sector are snapshot fields, not verified as-of values.','First recorded funding event may not be the first true funding event.','No causal intervention effect or Egyptian calibration.','This audit does not resolve original data reuse rights.']})
    print(pd.DataFrame(rows)[['model','subset','train_rows','test_rows','positive','roc_auc','average_precision']].to_string(index=False))

if __name__=='__main__':main()
