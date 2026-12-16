"""Reconcile saved 12-case ledgers without calling production tax functions.
This is a targeted formula review, not a full independent tax-return replay.
"""
from pathlib import Path
import json, math, hashlib, html, argparse
import pandas as pd
from rothopt.scope_v2 import load_workbook_scope
ROOT=Path(__file__).resolve().parents[1]

def marginal(x, edges, rates):
    cuts=[0,*edges,float('inf')]
    return sum(max(0,min(x,b)-a)*r for a,b,r in zip(cuts,cuts[1:],rates))

def ma_death(gross,f):
    if gross<=2e6*f:return 0.
    edges=[40000,90000,140000,240000,440000,640000,840000,1040000,1540000,2040000,2540000,3040000,3540000,4040000,5040000,6040000,7040000,8040000,9040000,10040000]
    rates=[0,.008,.016,.024,.032,.04,.048,.056,.064,.072,.08,.088,.096,.104,.112,.12,.128,.136,.144,.152,.16]
    return max(0,marginal(gross/f-60000,edges,rates)-99600)*f

def ny_income(income,gains,status,exclusion,f):
    agi=max(0,income+gains-exclusion)/f
    if status=='single':
        sd=8000;edges=[8500,11700,13900,80650,215400,1077550,5e6,25e6]
        bases=[0,332,473,586,4191,12141,71198,449714,2509714]
        cutoff=215400;lowrate=.059;starts=[215400,1077550,5e6];fixed=[567,2614,32786];benefits=[2047,30172,32500]
    else:
        sd=16050;edges=[17150,23600,27900,161550,323200,2155350,5e6,25e6]
        bases=[0,669,953,1174,8391,17928,143430,417939,2477939]
        cutoff=161550;lowrate=.054;starts=[161550,323200,2155350,5e6];fixed=[333,1140,4211,64561];benefits=[807,3071,60350,32500]
    ti=max(0,agi-sd);lower=[0,*edges];rates=[.039,.044,.0515,.054,.059,.0685,.0965,.103,.109]
    j=sum(ti>x for x in edges);tax=bases[j]+(ti-lower[j])*rates[j]
    if agi>25e6:tax=ti*.109
    elif agi>107650:
        if ti<=cutoff:tax+=(lowrate*ti-tax)*round(min(1,(agi-107650)/50000),4)
        else:
            k=sum(ti>x for x in starts)-1
            tax+=fixed[k]+benefits[k]*round(min(1,max(0,(agi-starts[k])/50000)),4)
    return tax*f

def run(source,output):
    output.mkdir(parents=True,exist_ok=True)
    scope=load_workbook_scope();table=pd.read_csv(source/'comparison.csv');checks=[];rankings=[]
    rmd=json.loads((ROOT/'config/rmd_tables.json').read_text())['uniform']
    def check(case,strategy,year,name,actual,expected,tol=.03):
        error=abs(float(actual)-float(expected));checks.append(dict(case=case,strategy=strategy,year=int(year),check=name,actual=actual,expected=expected,error=error,passed=error<tol))
    for case,g in table.groupby('case'):
        ordered=g.sort_values('wealth_2026',ascending=False);a,b=ordered.iloc[0],ordered.iloc[1]
        rankings.append(dict(case=case,winner=a.strategy,runner_up=b.strategy,winner_wealth_2026=a.wealth_2026,runner_up_wealth_2026=b.wealth_2026,margin_dollars=a.wealth_2026-b.wealth_2026,margin_percent=100*(a.wealth_2026/b.wealth_2026-1),hypothesis=a.hypothesis))
        h=scope.households[case[0]];heir=scope.heirs[case.split('-')[1]]
        for strategy in ('hold','convert','gift'):
            path=source/'annual_ledgers'/f'{case}_{strategy}.csv';ledger=pd.read_csv(path);owner=ledger[ledger.phase=='owner']
            lifetime=[0.]*len(h.people);dsue=0.;balances=[p.ira for p in h.people]
            for row in owner.itertuples():
                y=row.year;f=1.025**(y-2026);alive=[j for j,p in enumerate(h.people) if p.death_year>=y]
                for j in alive:lifetime[j]+=max(0,row.gift/len(alive)-19000*f*heir.count)
                if h.state=='PA':check(case,strategy,y,'PA owner gains tax; eligible retirement excluded',row.state_income_tax,.0307*row.realized_gains)
                if h.state=='NY':
                    required=[balances[j]/float(rmd[str(min(120,y-p.birth))]) if j in alive and y-p.birth>=(73 if p.birth<1960 else 75) else 0 for j,p in enumerate(h.people)]
                    weights=[max(0,balances[j]*1.06-required[j]) for j in range(len(balances))]
                    moved=row.withdrawal-row.required_distribution+row.conversion;total=sum(weights)
                    exclusion=sum(min(20000*f,required[j]+moved*weights[j]/total) for j in alive) if total else min(row.required_distribution,20000*f*len(alive))
                    check(case,strategy,y,'NY owner income including per-person pension exclusion',row.state_income_tax,ny_income(row.withdrawal+row.conversion,row.realized_gains,row.status,exclusion,f))
                balances=[x*1.06 for x in balances]
                for j in alive:balances[j]-=row.required_distribution*(required[j]/sum(required)) if h.state=='NY' and sum(required) else 0
                if h.state=='NY':
                    total=sum(balances);removal=row.withdrawal-row.required_distribution+row.conversion
                    balances=[max(0,x*(1-removal/total)) if total else 0 for x in balances]
                for j,p in enumerate(h.people):
                    if p.death_year==y and y<h.death_year:
                        dsue=max(0,15e6*f-lifetime[j]);k=next(k for k in alive if k!=j);balances[k]+=balances[j];balances[j]=0
            death=owner.iloc[-1];f=1.025**(h.death_year-2026)
            gross=death.traditional+death.roth+death.taxable+death.other+death.federal_estate_tax+death.state_estate_tax
            if h.state=='MA':
                state=ma_death(gross,f);check(case,strategy,h.death_year,'MA estate tax reconstructed from post-tax balance',death.state_estate_tax,state)
                last=max(range(len(h.people)),key=lambda j:h.people[j].death_year)
                fed=.4*max(0,gross-state+lifetime[last]-15e6*f-dsue)
                check(case,strategy,h.death_year,'Federal estate tax including gifts and frozen DSUE',death.federal_estate_tax,fed)
                without=max(0,.4*max(0,gross-death.traditional-ma_death(gross-death.traditional,f)+lifetime[last]-15e6*f-dsue))
                pool=max(0,fed-without) if death.traditional>0 else 0
                for row in ledger[ledger.phase=='heir'].itertuples():
                    expected=pool*row.withdrawal/(row.opening_traditional*1.06) if row.opening_traditional else 0
                    check(case,strategy,row.year,'691(c) deduction pool allocation',row.ird_deduction,expected);pool-=expected
                check(case,strategy,int(ledger.iloc[-1].year),'691(c) deduction pool exhausted',pool,0)
            if h.state=='PA':check(case,strategy,h.death_year,'PA descendant inheritance and death-year gift addback',death.state_estate_tax,.045*(gross+max(0,death.gift-3000*heir.count)))
            if h.state=='NY':
                # Supplied D estates are below the projected exclusion; no cliff is exercised.
                assert gross<=7350000*f
                check(case,strategy,h.death_year,'NY D below projected estate exclusion',death.state_estate_tax,0)
            check(case,strategy,int(ledger.iloc[-1].year),'Saved terminal real wealth',float(g[g.strategy==strategy].iloc[0].wealth_2026),ledger.iloc[-1].ending_family/1.025**(int(ledger.iloc[-1].year)-2026+1))
    review=pd.DataFrame(checks);review.to_csv(output/'targeted_tax_review.csv',index=False)
    ranking=pd.DataFrame(rankings);ranking.to_csv(output/'winner_runner_up.csv',index=False)
    summary=dict(date='2026-12-08',checks=len(review),passed=int(review.passed.sum()),failed=int((~review.passed).sum()),maximum_error=float(review.error.max()),scope='Independent arithmetic/formula replay of selected tax channels; not a full tax audit or professional review',source_sha256=hashlib.sha256((source/'comparison.csv').read_bytes()).hexdigest())
    (output/'verification.json').write_text(json.dumps(summary,indent=2))
    if not review.passed.all():raise AssertionError(review[~review.passed].to_string(index=False))
    return ranking,summary
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=ROOT/'results/twelve_case_baseline');p.add_argument('--output',type=Path,default=ROOT/'reports/checkpoint2');a=p.parse_args();r,s=run(a.source,a.output);print(r.to_string(index=False));print(json.dumps(s,indent=2))
