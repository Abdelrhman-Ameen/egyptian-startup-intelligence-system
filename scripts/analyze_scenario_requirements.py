"""Analytical examples for the proposed simulation contract, not observed firms.

These deterministic schedules are design evidence. They do not train an ML
model, estimate demand responses, or constitute a deployed financial product.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/phase2_review';TABLE=OUT/'tables';FIG=OUT/'figures'

def project(*, receipts=200000., payments=300000., cash=1000000., floor=200000.,
            fx_change=0., fx_cost_share=.4, fx_receipt_share=0., expense_cut=0.,
            hiring_month=None, monthly_hiring=0., hiring_setup=0.,
            funding_month=None, funding=0., delayed_receipts=False,
            rate_change_pp=0., floating_debt=1000000.):
    rows=[]
    for month in range(1,13):
        opening=cash
        # Receipts and payments already include the ordinary interest/tax/capex
        # assumed for the baseline. Only stated scenario deltas are added here.
        inflow=receipts*(1+fx_change*fx_receipt_share)
        if delayed_receipts:
            if month==2: inflow-=100000.
            if month==4: inflow+=100000.
        operating=payments*(1-expense_cut)*(1+fx_change*fx_cost_share)
        payroll=monthly_hiring if hiring_month and month>=hiring_month else 0.
        setup=hiring_setup if month==hiring_month else 0.
        interest_delta=floating_debt*(rate_change_pp/100)/12
        equity=funding if month==funding_month else 0.
        outflow=operating+payroll+setup+interest_delta
        cash=opening+inflow+equity-outflow
        rows.append(dict(month=month,opening_cash=opening,cash_receipts=inflow,base_scenario_payments=operating,
                         additional_payroll=payroll,one_off_cost=setup,interest_delta=interest_delta,equity_inflow=equity,
                         total_payments=outflow,closing_cash=cash,below_floor=cash<floor,depleted=cash<=0,
                         note='Synthetic assumptions; negative cash is an unmet financing need, not feasible cash on hand.'))
    return pd.DataFrame(rows)

def main():
    TABLE.mkdir(parents=True,exist_ok=True);FIG.mkdir(parents=True,exist_ok=True)
    cases={'Baseline':{},'Expenses -20%':{'expense_cut':.2},
           'Hiring from month 3':{'hiring_month':3,'monthly_hiring':50000.,'hiring_setup':20000.},
           'FX +30%, 40% USD costs':{'fx_change':.3},
           '500k equity at month 9':{'funding_month':9,'funding':500000.},
           '100k receipt delayed 2 months':{'delayed_receipts':True},
           'Floating rate +2 pp':{'rate_change_pp':2.}}
    schedules=[];summary=[]
    for name,args in cases.items():
        d=project(**args);d.insert(0,'scenario',name);schedules.append(d)
        breached=d.loc[d.below_floor,'month'];empty=d.loc[d.depleted,'month']
        summary.append(dict(scenario=name,month12_cash=d.closing_cash.iloc[-1],minimum_cash=d.closing_cash.min(),
                            first_month_below_200k=int(breached.iloc[0]) if len(breached) else None,
                            first_month_cash_nonpositive=int(empty.iloc[0]) if len(empty) else None,
                            additional_cash_needed_upfront_to_keep_200k=max(0,200000-d.closing_cash.min()),
                            total_receipts=d.cash_receipts.sum(),total_payments=d.total_payments.sum(),equity=d.equity_inflow.sum()))
        assert np.allclose(d.closing_cash,d.opening_cash+d.cash_receipts+d.equity_inflow-d.total_payments)
        assert np.allclose(d.opening_cash.iloc[1:],d.closing_cash.iloc[:-1])
    sched=pd.concat(schedules,ignore_index=True);summ=pd.DataFrame(summary)
    sched.to_csv(TABLE/'synthetic_monthly_schedules.csv',index=False);summ.to_csv(TABLE/'synthetic_scenario_outcomes.csv',index=False)
    base=schedules[0];delay=schedules[5]
    assert np.isclose(base.closing_cash.iloc[-1],-200000.)
    assert np.isclose(summ.iloc[0].additional_cash_needed_upfront_to_keep_200k,400000.)
    assert np.isclose(base.cash_receipts.sum(),delay.cash_receipts.sum())
    assert np.isclose(base.closing_cash.iloc[-1],delay.closing_cash.iloc[-1])
    # Equal annual receipts can still cause a temporary cash shortfall.
    low_base=project(cash=350000.);low_delay=project(cash=350000.,delayed_receipts=True)
    timing=pd.DataFrame({'month':low_base.month,'baseline_cash':low_base.closing_cash,'delayed_receipt_cash':low_delay.closing_cash})
    timing.to_csv(TABLE/'synthetic_collection_timing.csv',index=False)
    assert low_base.loc[1,'closing_cash']==150000 and low_delay.loc[1,'closing_cash']==50000
    assert low_base.loc[2,'closing_cash']==50000 and low_delay.loc[2,'closing_cash']==-50000

    # A coherent immediate balance-sheet change can move ratio groups differently.
    before=dict(assets=1000000.,liabilities=600000.,equity=400000.,current_assets=500000.,current_liabilities=300000.,
                inventory=100000.,receivables=200000.,cash=200000.,net_profit_last12m=40000.,sales_last12m=1200000.)
    after={**before,'assets':1300000.,'equity':700000.,'current_assets':800000.,'cash':500000.}
    ratios=[]
    for label,d in [('Before equity injection',before),('Immediately after 300k equity',after)]:
        assert d['assets']==d['liabilities']+d['equity']
        ratios.append(dict(scenario=label,**d,debt_to_assets=d['liabilities']/d['assets'],
                            current_ratio=d['current_assets']/d['current_liabilities'],
                            net_profit_to_assets=d['net_profit_last12m']/d['assets'],
                            note='Mechanical mixed stock/last-12-month-flow illustration; no causal ML prediction.'))
    pd.DataFrame(ratios).to_csv(TABLE/'synthetic_coherent_ratio_change.csv',index=False)
    grid=[]
    for fx in [0,.1,.2,.3,.4]:
        for cut in [0,.1,.2,.3]:
            d=project(fx_change=fx,expense_cut=cut)
            grid.append(dict(fx_increase_pct=fx*100,expense_cut_pct=cut*100,month12_cash=d.closing_cash.iloc[-1],
                             funding_needed_for_200k_floor=max(0,200000-d.closing_cash.min())))
    pd.DataFrame(grid).to_csv(TABLE/'synthetic_stress_grid.csv',index=False)
    fig,axes=plt.subplots(1,2,figsize=(14,5),layout='constrained')
    for name in ['Baseline','Expenses -20%','Hiring from month 3','FX +30%, 40% USD costs','500k equity at month 9']:
        h=sched.loc[sched.scenario.eq(name)];axes[0].plot(h.month,h.closing_cash/1000,marker='.',label=name)
    axes[0].axhline(0,color='black',lw=1);axes[0].axhline(200,color='gray',ls='--',label='200k cash floor');axes[0].legend(fontsize=7)
    axes[0].set(xlabel='Month',ylabel='End-month cash / funding shortfall (EGP thousands)',title='Illustrative scenarios; fixed receipts unless specified')
    axes[1].plot(timing.month,timing.baseline_cash/1000,label='350k opening cash: baseline',marker='.')
    axes[1].plot(timing.month,timing.delayed_receipt_cash/1000,label='100k collection delayed: month 2 to 4',marker='.')
    axes[1].axhline(0,color='black',lw=1);axes[1].set(xlabel='Month',ylabel='End-month cash / shortfall (EGP thousands)',title='Same annual receipts, earlier cash shortfall');axes[1].legend(fontsize=8)
    fig.suptitle('Synthetic design examples. These are not company observations or learned forecasts.')
    fig.savefig(FIG/'07_monthly_scenarios.png',dpi=145);plt.close(fig)
    g=pd.DataFrame(grid).pivot(index='expense_cut_pct',columns='fx_increase_pct',values='funding_needed_for_200k_floor')/1000
    fig,ax=plt.subplots(figsize=(8,4.5),layout='constrained');im=ax.imshow(g,cmap='Greys',vmin=0)
    for i in range(len(g)):
        for j in range(len(g.columns)):
            val=g.iloc[i,j];ax.text(j,i,f'{val:,.0f}',ha='center',va='center',color='white' if val>g.to_numpy().max()*.7 else 'black')
    ax.set_xticks(range(len(g.columns)),[f'{x:.0f}%' for x in g.columns]);ax.set_yticks(range(len(g)),[f'{x:.0f}%' for x in g.index]);ax.set(xlabel='FX increase (40% of payments in USD)',ylabel='Proportional payment reduction',title='Synthetic grid: cash needed to keep 200k floor\nEGP thousands; no scenario probabilities assigned')
    fig.colorbar(im,ax=ax);fig.savefig(FIG/'08_stress_grid.png',dpi=145);plt.close(fig)
    (OUT/'scenario_protocol.json').write_text(json.dumps({'purpose':'Design feasibility and input requirements only','data_status':'All figures in synthetic_* tables are invented illustrations, not observed records.',
      'baseline':{'opening_cash_egp':1000000,'monthly_cash_receipts_egp':200000,'monthly_cash_payments_egp':300000,'cash_floor_egp':200000,'horizon_months':12},
      'assumptions':['Cash receipts are already cash, not accrual revenue.','Baseline payments include ordinary obligations; scenario additions are deltas.','FX share is 40% of payments, 0% of receipts; no hedge.','Costs and collections remain as stated; no learned demand elasticity.','Funding arrives at the start of its stated month.','Negative balances show a financing gap; they do not imply continued operations without funding.','Monthly endpoints cannot rule out an intramonth shortfall.','A rate increase of 2 percentage points is applied to fixed 1m floating debt immediately, with no principal amortization.','Expense cuts and FX multiply in the combined grid; all other drivers are fixed.'],
      'checks':'Cash rollforward, annual reconciliation, timing example and balance-sheet identity passed.'},indent=2),encoding='utf-8')
    print(summ.to_string(index=False))

if __name__=='__main__':main()
