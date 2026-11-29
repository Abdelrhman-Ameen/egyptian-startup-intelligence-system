"""Fixed exploratory benchmarks, with preprocessing fitted inside each fold.

No model is deployed. Financial files have no entity/year keys for independent
company or temporal validation. Exact duplicate feature vectors share a fold.
"""
from pathlib import Path
import json
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score, balanced_accuracy_score, precision_score, recall_score, f1_score, brier_score_loss, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler, OneHotEncoder
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from audit_all_datasets import ROOT, PROC, OUT, TABLE, FIG, read_zip, dates, save_json

def signed_log(x):return np.sign(x)*np.log1p(np.abs(x))

def metrics(y,p):
    pred=p>=.5;tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    return {'roc_auc':roc_auc_score(y,p),'average_precision':average_precision_score(y,p),'balanced_accuracy':balanced_accuracy_score(y,pred),'accuracy':float((pred==y).mean()),'precision':precision_score(y,pred,zero_division=0),'recall':recall_score(y,pred,zero_division=0),'f1':f1_score(y,pred,zero_division=0),'brier':brier_score_loss(y,p),'tn':int(tn),'fp':int(fp),'fn':int(fn),'tp':int(tp),'mean_probability':float(np.mean(p))}

def models():
    return {
        'logistic':Pipeline([('log',FunctionTransformer(signed_log)),('impute',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)),('scale',StandardScaler()),('model',LogisticRegression(C=.3,class_weight='balanced',max_iter=3000))]),
        'hist_gradient_boosting':Pipeline([('impute',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)),('model',HistGradientBoostingClassifier(max_iter=150,max_leaf_nodes=15,min_samples_leaf=25,l2_regularization=5,class_weight='balanced',early_stopping=False,random_state=42))])}

def cv_numeric(name,X,y,groups=None):
    X=X.astype(float).replace([np.inf,-np.inf],np.nan);y=np.asarray(y,dtype=int)
    if groups is None:groups=pd.util.hash_pandas_object(X,index=False).to_numpy()
    splits=list(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(X,y,groups))
    all_rows=[];predrows=[];foldrows=[];warnrows=[]
    for fold,(tr,te) in enumerate(splits):
        assert not set(groups[tr])&set(groups[te])
        foldrows.extend({'experiment':name,'row':int(i),'fold':fold,'target':int(y[i])} for i in te)
    for model_name,model in models().items():
        p=np.full(len(y),np.nan)
        for fold,(tr,te) in enumerate(splits):
            fitted=clone(model)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always');fitted.fit(X.iloc[tr],y[tr])
            warnrows.extend({'experiment':name,'model':model_name,'fold':fold,'warning':str(w.message)} for w in caught)
            p[te]=fitted.predict_proba(X.iloc[te])[:,1]
        assert np.isfinite(p).all()
        grouping='company id' if name.startswith('startup_success') else 'exact feature vector'
        all_rows.append({'experiment':name,'model':model_name,'n':len(y),'positive':int(y.sum()),'prevalence':float(y.mean()),'features':X.shape[1],'evaluation':f'5-fold grouped by {grouping}; seed 42',**metrics(y,p)})
        predrows.extend({'experiment':name,'model':model_name,'row':i,'target':int(y[i]),'probability':float(p[i])} for i in range(len(y)))
        print(name,model_name,'AUC',round(roc_auc_score(y,p),4),'AP',round(average_precision_score(y,p),4),flush=True)
    baseline=np.empty(len(y))
    for tr,te in splits:baseline[te]=y[tr].mean()
    all_rows.append({'experiment':name,'model':'training_prevalence','n':len(y),'positive':int(y.sum()),'prevalence':float(y.mean()),'features':0,'evaluation':f'5-fold grouped by {grouping}; seed 42',**metrics(y,baseline)})
    return all_rows,predrows,foldrows,warnrows

def main():
    results=[];predictions=[];folds=[];warnings_all=[]
    startup_only='--startup-only' in sys.argv
    if startup_only:
        for filename,target in [('benchmark_results.csv',results),('benchmark_oof_predictions.csv',predictions),('benchmark_folds.csv',folds)]:
            previous=pd.read_csv(TABLE/filename)
            target.extend(previous.loc[~previous.experiment.str.startswith('startup_success')].to_dict('records'))
    for i in ([] if startup_only else range(1,6)):
        d=pd.read_csv(PROC/f'uci_poland_{i}year.csv',na_values=['?'])
        x=d.drop(columns='class');y=d['class']
        r,p,f,w=cv_numeric(f'poland_file{i}_horizon{6-i}',x,y);results+=r;predictions+=p;folds+=f;warnings_all+=w
    # Prespecified interpretable ratios from an ordinary balance sheet / income statement.
    if not startup_only:
        d=pd.read_csv(PROC/'uci_poland_5year.csv',na_values=['?'])
        cols=[f'Attr{i}' for i in [1,2,3,4,7,9,10,23,40,46,51,58,63]]
        groups=pd.util.hash_pandas_object(d.drop(columns='class'),index=False).to_numpy()
        r,p,f,w=cv_numeric('poland_1y_13_business_ratios',d[cols],d['class'],groups);results+=r;predictions+=p;folds+=f;warnings_all+=w
        d=pd.read_csv(PROC/'uci_taiwan_bankruptcy.csv');d.columns=d.columns.str.strip()
        r,p,f,w=cv_numeric('taiwan_95_features',d.drop(columns='Bankrupt?'),d['Bankrupt?']);results+=r;predictions+=p;folds+=f;warnings_all+=w
        # Sparse accounting inputs are a sensitivity, not raw deployable ratios.
        cols=['ROA(A) before interest and % after tax','Debt ratio %','Current Ratio','Working Capital to Total Assets','Cash/Total Assets','Net Income to Total Assets','Total Asset Turnover','Cash Flow to Total Assets','Retained Earnings to Total Assets']
        groups=pd.util.hash_pandas_object(d.drop(columns='Bankrupt?'),index=False).to_numpy()
        r,p,f,w=cv_numeric('taiwan_9_accounting_features',d[cols],d['Bankrupt?'],groups);results+=r;predictions+=p;folds+=f;warnings_all+=w
    # Retrospective selected-outcome benchmark; current aggregate features have uncertain time.
    d=read_zip('kaggle_startup_success.zip');y=d.status.eq('closed').astype(int)
    cols=['age_first_funding_year','age_last_funding_year','age_first_milestone_year','age_last_milestone_year','relationships','funding_rounds','funding_total_usd','milestones','has_VC','has_angel','has_roundA','has_roundB','has_roundC','has_roundD','avg_participants','is_top500','is_CA','is_NY','is_MA','is_TX','is_otherstate','is_software','is_web','is_mobile','is_enterprise','is_advertising','is_gamesvideo','is_ecommerce','is_biotech','is_consulting','is_othercategory']
    groups=pd.factorize(d.id)[0]
    r,p,f,w=cv_numeric('startup_success_retrospective_NOT_forecast',d[cols],y,groups);results+=r;predictions+=p;folds+=f;warnings_all+=w
    cols2=['age_first_funding_year','is_CA','is_NY','is_MA','is_TX','is_otherstate','is_software','is_web','is_mobile','is_enterprise','is_advertising','is_gamesvideo','is_ecommerce','is_biotech','is_consulting','is_othercategory']
    r,p,f,w=cv_numeric('startup_success_reduced_still_selected',d[cols2],y,groups);results+=r;predictions+=p;folds+=f;warnings_all+=w
    # A closure-date availability feature reveals the outcome; measure, never recommend it.
    leak=d.closed_at.notna().astype(float)
    results.append({'experiment':'startup_success_closure_date_LEAKAGE','model':'date_present_rule_INVALID','n':len(y),'positive':int(y.sum()),'prevalence':float(y.mean()),'features':1,'evaluation':'tautological audit, not forecasting',**metrics(y,leak)})
    pd.DataFrame(results).to_csv(TABLE/'benchmark_results.csv',index=False)
    pd.DataFrame(predictions).to_csv(TABLE/'benchmark_oof_predictions.csv',index=False)
    pd.DataFrame(folds).to_csv(TABLE/'benchmark_folds.csv',index=False)
    save_json('benchmark_warnings',warnings_all)
    save_json('benchmark_protocol',{'random_seed':42,'folds':5,'exact_duplicate_feature_groups_kept_together':True,'preprocessing_fitted_on_training_folds_only':True,'smote':False,'hyperparameter_search':False,'threshold':.5,'class_weight':'balanced','calibrated_probabilities':False,'true_company_ids_available_financial_data':False,'independent_time_or_country_test_financial_data':False,'poland_small_features':[f'Attr{i}' for i in [1,2,3,4,7,9,10,23,40,46,51,58,63]],'primary_result':'pooled out-of-fold metrics, one fixed 5-fold partition','limitations':'Internal exploratory comparison. No claim of Egyptian startup probability calibration or causal intervention effects.'})
    res=pd.DataFrame(results);panel=res.loc[res.model.eq('hist_gradient_boosting')].copy()
    fig,axes=plt.subplots(1,2,figsize=(14,6),layout='constrained')
    labels=panel.experiment.str.replace('_',' ')
    axes[0].barh(labels[::-1],panel.roc_auc.iloc[::-1],color='#596b79');axes[0].axvline(.5,color='gray',ls='--');axes[0].set_xlim(0,1);axes[0].set_title('ROC-AUC: different targets, not a suitability ranking')
    axes[1].barh(labels[::-1],panel.average_precision.iloc[::-1],color='#ac3434');axes[1].scatter(panel.prevalence.iloc[::-1],labels[::-1],color='black',label='Positive prevalence');axes[1].set_xlim(0,1);axes[1].set_title('Average precision and prevalence');axes[1].legend()
    fig.savefig(FIG/'benchmark_comparison.png',dpi=145);plt.close(fig)
    print('Benchmarks complete',flush=True)

if __name__=='__main__':main()
