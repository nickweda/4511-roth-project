"""Queued follow-up: new algorithms and full annual controls, never overwrite first study.
Starts after the original process releases its lock. Hard stop at reporting deadline.
"""
from pathlib import Path
from dataclasses import replace,asdict
from datetime import datetime
from zoneinfo import ZoneInfo
import json,time,fcntl,os,traceback
import numpy as np
import pandas as pd
from scipy.optimize import minimize,dual_annealing
from overnight_research import safe,atomic,ROOT,OUT
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_extended import Policy
EXTRA=OUT/'additional';DEADLINE=datetime(2026,12,14,10,50,tzinfo=ZoneInfo('America/New_York'))
class BudgetDone(Exception):pass

def run_method(h,e,p,method,seed,budget,stop_at=DEADLINE):
    start=time.monotonic();baseline=safe(h,e,p,True)
    if baseline is None:raise ValueError('Saved incumbent infeasible')
    owners=baseline.annual.query("phase=='owner'");n=len(owners);nf=0 if p.strategy=='hold' else n
    available=np.maximum(0,owners.opening_traditional.to_numpy()*1.06-owners.required_distribution.to_numpy())
    flow=owners.conversion.to_numpy() if p.strategy=='convert' else owners.gift.to_numpy()
    fractions=np.divide(flow,available,out=np.zeros(n),where=available>0)
    heir=p.withdrawal_fractions or (tuple(1/(10-k) for k in range(9)) if p.pattern=='even' else (0.,)*9)
    roth=(p.roth_fractions or (0.,)*10)[:9]
    x0=np.array((list(fractions) if nf else [])+list(heir)+list(roth)+([float(p.capped)] if p.strategy=='gift' else []))
    def decode(x):
        x=np.clip(x,0,1);kw=dict(targets=None,withdrawal_fractions=tuple(x[nf:nf+9]),roth_fractions=tuple(x[nf+9:nf+18])+(0.,))
        if p.strategy=='convert':kw.update(conversion_amounts=None,conversion_fractions=tuple(x[:n]))
        if p.strategy=='gift':kw.update(gift_fractions=tuple(x[:n]),capped=bool(x[-1]>=.5))
        return replace(p,**kw)
    calls=bad=0;best=p;value=baseline.real;trace=[];rng=np.random.default_rng(seed)
    def objective(x):
        nonlocal calls,bad,best,value
        if calls>=budget or datetime.now(ZoneInfo('America/New_York'))>=stop_at:raise BudgetDone
        calls+=1;policy=decode(x);r=safe(h,e,policy)
        if r is None:bad+=1;return 1e20
        if r.real>value+.001:best=policy;value=r.real;trace.append([calls,value])
        return -r.real/max(1,baseline.real)
    try:
        objective(x0)
        if method=='powell':
            minimize(objective,x0,method='Powell',bounds=[(0,1)]*len(x0),options=dict(maxfev=budget,maxiter=budget,xtol=1e-5,ftol=1e-10))
        elif method=='dual_annealing':
            dual_annealing(objective,[(0,1)]*len(x0),x0=x0,seed=seed,maxfun=budget,maxiter=100000,no_local_search=True)
        elif method=='full_annual_pattern':
            x=x0.copy();inc=objective(x);step=.1
            while True:
                improved=False
                for j in rng.permutation(len(x)):
                    for v in sorted(set([0.,1.,float(np.clip(x[j]-step,0,1)),float(np.clip(x[j]+step,0,1))])):
                        z=x.copy();z[j]=v;score=objective(z)
                        if score<inc:inc=score;x=z;improved=True
                if not improved:
                    step*=.5
                    if step<.0005:
                        x=np.clip(x+rng.normal(0,.025,len(x)),0,1);inc=objective(x);step=.025
        else:raise ValueError(method)
    except BudgetDone:pass
    return best,dict(method=method,seed=seed,budget=budget,evaluations=calls,infeasible=bad,initial=baseline.real,best=value,seconds=time.monotonic()-start,trace=trace)

def main():
    EXTRA.mkdir(parents=True,exist_ok=True)
    own=(EXTRA/'run.lock').open('w')
    try:fcntl.flock(own,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise SystemExit('Follow-up already running')
    (EXTRA/'run.pid').write_text(str(os.getpid()))
    atomic(EXTRA/'status.json',dict(status='queued; waiting for first study lock',deadline=DEADLINE.isoformat()))
    first=(OUT/'run.lock').open('a');fcntl.flock(first,fcntl.LOCK_EX)
    original=json.loads((OUT/'checkpoint.json').read_text())
    if original.get('status')!='completed':raise RuntimeError('First study stopped before completion; inspect original ERROR.txt before follow-up')
    # Hold the shared lock while following up, preventing an accidental duplicate main study.
    statepath=EXTRA/'checkpoint.json'
    state=json.loads(statepath.read_text()) if statepath.exists() else dict(done=[],best=original['best'].copy(),benchmarks=[],status='running')
    scope=load_workbook_scope();cases=sorted(set(k.split('|')[0] for k in state['best']))
    def save():
        state['updated']=datetime.now(ZoneInfo('America/New_York')).isoformat();atomic(statepath,state)
    roundno=0
    while datetime.now(ZoneInfo('America/New_York'))<DEADLINE:
        progress=False
        # Prioritize close winners: same annual flexibility for each pathway.
        ordered=sorted(cases,key=lambda c: sorted([state['best'][c+'|'+s]['wealth'] for s in ('hold','convert','gift')],reverse=True)[0]/sorted([state['best'][c+'|'+s]['wealth'] for s in ('hold','convert','gift')],reverse=True)[1]-1)
        for case in ordered:
            for strategy in ('hold','convert','gift'):
                label=case+'|'+strategy;initial=Policy(**state['best'][label]['policy'])
                # All three methods receive the same incumbent within a round.
                for method in ('full_annual_pattern','powell','dual_annealing'):
                    key=f'{case}|{strategy}|{method}|{roundno}'
                    if key in state['done']:continue
                    if datetime.now(ZoneInfo('America/New_York'))>=DEADLINE:break
                    selected,stats=run_method(scope.households[case[0]],scope.heirs[case.split('-')[1]],initial,method,18511+roundno,4096)
                    stats['key']=key;state['benchmarks'].append(stats)
                    if stats['best']>state['best'][label]['wealth']:state['best'][label]=dict(policy=asdict(selected),wealth=stats['best'])
                    state['done'].append(key);save();progress=True;print(key,stats['best'],flush=True)
        roundno+=1
        # If resumed, completed rounds are skipped without evaluations.
        if not progress and roundno>1000:break
    rows=[];(EXTRA/'annual_ledgers').mkdir(exist_ok=True)
    for label,v in state['best'].items():
        case,strategy=label.split('|');r=safe(scope.households[case[0]],scope.heirs[case.split('-')[1]],Policy(**v['policy']),True)
        assert r is not None and r.annual.reconciliation_residual.abs().max()<.02
        if strategy=='hold':assert (r.annual.query("phase=='owner'").withdrawal-r.annual.query("phase=='owner'").required_distribution).abs().max()<.01
        r.annual.to_csv(EXTRA/'annual_ledgers'/f'{case}_{strategy}.csv',index=False)
        rows.append(dict(case=case,strategy=strategy,wealth_2026=r.real))
    pd.DataFrame(rows).to_csv(EXTRA/'comparison.csv',index=False)
    pd.DataFrame([{k:v for k,v in r.items() if k!='trace'} for r in state['benchmarks']]).to_csv(EXTRA/'algorithm_benchmarks.csv',index=False)
    state['status']='reporting deadline reached';save();atomic(EXTRA/'status.json',dict(status=state['status'],experiments=len(state['done'])));print('FOLLOW-UP COMPLETE',flush=True)
if __name__=='__main__':
    try:main()
    except Exception:
        EXTRA.mkdir(parents=True,exist_ok=True);(EXTRA/'ERROR.txt').write_text(traceback.format_exc());raise
