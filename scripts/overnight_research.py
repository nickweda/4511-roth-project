"""Checkpointed deterministic optimization and one-factor policy-boundary experiments.
No external services. Resume by skipping completed experiment keys. Atomic checkpoints.
"""
from pathlib import Path
from dataclasses import replace,asdict
import argparse,json,time,traceback,hashlib,fcntl,os
from datetime import datetime,timezone
import numpy as np
import pandas as pd
from scipy.optimize import differential_evolution,linprog
from scipy.stats import qmc
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_extended import simulate,Policy,FundingError
from rothopt.tax_v2 import RMD
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('ROTH_RESEARCH_OUTPUT', str(ROOT/'results/optimization')))
class BudgetDone(Exception):pass

def atomic(path,obj):
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(obj,indent=2,allow_nan=False));tmp.replace(path)

def safe(h,e,p,ledger=False):
    try:return simulate(h,e,p,hold_rmd_only=p.strategy=='hold',keep_ledger=ledger,allow_age_gap=True)
    except (FundingError,NotImplementedError):return None

def optimize(h,e,p,method,seed,budget):
    start=time.monotonic();base=safe(h,e,p,True)
    if base is None:return None,dict(status='initial policy infeasible',evaluations=0,seconds=0)
    n=h.death_year-2026+1;owners=base.annual.query("phase == 'owner'")
    blocks=min(6,n);groups=np.minimum(np.arange(n)*blocks//n,blocks-1)
    available=np.maximum(0,owners.opening_traditional.to_numpy()*1.06-owners.required_distribution.to_numpy())
    flow=owners.conversion.to_numpy() if p.strategy=='convert' else owners.gift.to_numpy()
    annual=np.divide(flow,available,out=np.zeros(n),where=available>0) if p.strategy!='hold' else np.zeros(n)
    # Annual values retain the incumbent shape; block offsets span all fractions.
    nf=0 if p.strategy=='hold' else blocks
    heir=p.withdrawal_fractions or (tuple(1/(10-k) for k in range(9)) if p.pattern=='even' else (0.,)*9)
    roth=(p.roth_fractions or (0.,)*10)[:9]
    x0=np.array([.5]*nf+list(heir)+list(roth)+([float(p.capped)] if p.strategy=='gift' else []))
    def decode(x):
        kw=dict(targets=None,withdrawal_fractions=tuple(x[nf:nf+9]),roth_fractions=tuple(x[nf+9:nf+18])+(0.,))
        if p.strategy=='convert':kw.update(conversion_amounts=None,conversion_fractions=tuple(np.clip(annual+2*(x[:nf][groups]-.5),0,1)))
        if p.strategy=='gift':kw.update(gift_fractions=tuple(np.clip(annual+2*(x[:nf][groups]-.5),0,1)),capped=bool(x[-1]>=.5))
        return replace(p,**kw)
    best=p;value=base.real;calls=0;bad=0;trace=[];rng=np.random.default_rng(seed)
    def objective(x):
        nonlocal best,value,calls,bad
        if calls>=budget:raise BudgetDone
        candidate=decode(np.clip(x,0,1));calls+=1;r=safe(h,e,candidate)
        if r is None:bad+=1;score=-1e30
        else:score=r.real
        if score>value+.001:best=candidate;value=score;trace.append([calls,value])
        return -score/max(1,base.real)
    d=len(x0)
    try:
        objective(x0)
        if method=='differential_evolution':
            population=qmc.LatinHypercube(d,seed=seed).random(max(10,2*d));population[0]=x0
            differential_evolution(objective,[(0.,1.)]*d,init=population,seed=seed,maxiter=100000,polish=False,tol=0,atol=0,updating='immediate')
        elif method=='sobol_local':
            points=qmc.Sobol(d,scramble=True,seed=seed).random_base2(int(np.ceil(np.log2(budget))))
            for i in range(budget):
                # Half global coverage, half perturbations around the initial candidate.
                objective(points[i] if i%2 else np.clip(x0+(points[i]-.5)*.35,0,1))
        elif method=='coordinate_pattern':
            x=x0.copy();inc=objective(x);step=.25
            while True:
                improved=False
                for j in rng.permutation(d):
                    for v in sorted(set([0.,1.,float(np.clip(x[j]-step,0,1)),float(np.clip(x[j]+step,0,1))])):
                        z=x.copy();z[j]=v;score=objective(z)
                        if score<inc:inc=score;x=z;improved=True
                if not improved:
                    step*=.5
                    if step<.005:x=np.clip(x+rng.normal(0,.1,d),0,1);inc=objective(x);step=.125
        else:raise ValueError(method)
    except BudgetDone:pass
    return best,dict(status='budget exhausted' if calls>=budget else 'solver stopped',evaluations=calls,infeasible=bad,seconds=time.monotonic()-start,initial=base.real,best=value,trace=trace,method=method,seed=seed,budget=budget)

def certificate(h,e):
    # A separate LP surrogate: aggregate IRA, fixed owner RMD coefficients,
    # federal progressive taxes only; cash has no capital-gains tax, flat terminal heir tax.
    n=h.death_year-2026+1;nv=5*n;I=lambda t:t;R=lambda t:n+t;C=lambda t:2*n+t;U=lambda t:3*n+t;T=lambda t:4*n+t
    eq=[];rhs=[];ub=[];br=[];g=1.06;initial=[sum(p.ira for p in h.people),h.roth,h.taxable]
    config=json.loads((ROOT/'config/tax_2026.json').read_text());rates=config['rates']
    for t in range(n):
        y=2026+t;f=1.025**t;alive=[p for p in h.people if p.death_year>=y];person=max(alive,key=lambda p:y-p.birth)
        age=y-person.birth;rmd=1/float(RMD['uniform'][str(min(120,age))]) if age>=(73 if person.birth<1960 else 75) else 0.
        row=np.zeros(nv);row[I(t)]=1;row[U(t)]=1
        if t:row[I(t-1)]=-(g-rmd)
        eq.append(row);rhs.append((g-rmd)*initial[0] if not t else 0)
        row=np.zeros(nv);row[R(t)]=1;row[U(t)]=-1
        if t:row[R(t-1)]=-g
        eq.append(row);rhs.append(g*initial[1] if not t else 0)
        ss=sum(p.ss for p in alive)*f  # surrogate: fixed claimed benefits; no survivor rule
        row=np.zeros(nv);row[C(t)]=1;row[T(t)]=1
        if t:row[C(t-1)]=-g;row[I(t-1)]=-rmd
        eq.append(row);rhs.append(ss-h.spending*f+(g*initial[2]+rmd*initial[0] if not t else 0))
        status='mfj' if len(alive)==2 else 'single';cfg=config['statuses'][status];ded=(cfg['standard_deduction']+cfg['aged_additional']*len(alive))*f
        edges=[x*f for x in cfg['thresholds']];lower=0.;acc=0.
        for k,rate in enumerate(rates):
            row=np.zeros(nv);row[U(t)]=rate;row[T(t)]=-1
            if t:row[I(t-1)]=rate*rmd
            ub.append(row);br.append(rate*(ded+lower)-acc-(rate*rmd*initial[0] if not t else 0))
            if k<len(edges):acc+=(edges[k]-lower)*rate;lower=edges[k]
    heir_rate=.12 if e.income<1e5 else .24 if e.income<4e5 else .37
    factor=1.06**10/1.025**(n+10);c=np.zeros(nv);c[I(n-1)]=-(1-heir_rate)*factor;c[R(n-1)]=-factor;c[C(n-1)]=-factor
    a=np.array(eq);b=np.array(rhs);au=np.array(ub);bu=np.array(br)
    res=linprog(c,A_ub=au,b_ub=bu,A_eq=a,b_eq=b,bounds=(0,None),method='highs')
    result=dict(status=int(res.status),message=res.message,scope='LP surrogate only; NOT bound/certificate for full tax simulator',flat_terminal_heir_rate=heir_rate)
    if res.success:
        dual=float(b@res.eqlin.marginals+bu@res.ineqlin.marginals)
        result.update(optimal_wealth=-float(res.fun),dual_objective=dual,absolute_primal_dual_gap=abs(float(res.fun)-dual),max_equality_error=float(np.max(abs(a@res.x-b))),max_inequality_violation=float(max(0,np.max(au@res.x-bu))),conversion_schedule=list(map(float,res.x[3*n:4*n])))
    return result

def main(rounds,budget):
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'run.lock').open('w')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise SystemExit('Another research process is already running')
    (OUT/'run.pid').write_text(str(os.getpid()))
    scope=load_workbook_scope();source=json.loads((ROOT/'results/twelve_case_baseline/run_inputs.json').read_text())
    statepath=OUT/'checkpoint.json';state=json.loads(statepath.read_text()) if statepath.exists() else dict(done=[],benchmarks=[],best={},factor_results=[],certificates={},status='running')
    def save():
        state['updated_utc']=datetime.now(timezone.utc).isoformat();atomic(statepath,state)
    def trial(key,h,e,p,method,seed,limit):
        if key in state['done']:return
        selected,stats=optimize(h,e,p,method,seed,limit);stats['key']=key;state['benchmarks'].append(stats)
        if selected:
            label=key.split('|')[0]+'|'+p.strategy;old=state['best'].get(label)
            if not old or stats['best']>old['wealth']:state['best'][label]=dict(policy=asdict(selected),wealth=stats['best'])
        state['done'].append(key);save();print(key,stats.get('best'),flush=True)
    # Independent algorithms share the SAME original incumbent within each comparison round.
    for roundno in range(rounds):
        for case,policies in source['policies'].items():
            h=scope.households[case[0]];e=scope.heirs[case.split('-')[1]]
            for strategy,control in policies.items():
                start=Policy(**control) if roundno==0 else Policy(**state['best'][case+'|'+strategy]['policy'])
                for method in ('coordinate_pattern','sobol_local','differential_evolution'):
                    trial(f'{case}|{strategy}|{method}|{roundno}',h,e,start,method,4511+roundno*100+len(case),budget)
        # Do factors after first full baseline round, so they cannot be starved by long refinement.
        if roundno==0:
            for case,policies in source['policies'].items():
                h0=scope.households[case[0]];e0=scope.heirs[case.split('-')[1]]
                # Equal ±50% financial stress, age gap ±10 years; not common units.
                for factor,values in [('estate_scale',[.5,.75,1.,1.25,1.5]),('heir_income_scale',[.5,.75,1.,1.25,1.5]),('age_gap',[20,25,30,35,40])]:
                    for level in values:
                        tag=f'{case}|factor|{factor}|{level}'
                        if tag in state['done']:continue
                        h=h0;e=e0
                        if factor=='estate_scale':h=replace(h0,people=tuple(replace(p,ira=p.ira*level) for p in h0.people),roth=h0.roth*level,taxable=h0.taxable*level,basis=h0.basis*level,other=h0.other*level)
                        elif factor=='heir_income_scale':e=replace(e0,income=e0.income*level)
                        else:e=replace(e0,age_gap=int(level))
                        rows=[]
                        for strategy,control in policies.items():
                            candidates=[Policy(**control),Policy(**state['best'][case+'|'+strategy]['policy'])]
                            # Rebuild feasible alternatives for changed spending-to-assets and incomes.
                            if strategy=='convert':candidates += [Policy('convert',bracket=b,pattern=p) for b in (.12,.22,.24,.32) for p in ('even','rmd_lump')]
                            elif strategy=='gift':candidates += [Policy('gift',fraction=f,capped=c,pattern=p) for f in (.005,.025,.1,.5) for c in (True,False) for p in ('even','rmd_lump')]
                            else:candidates += [Policy(pattern=p) for p in ('even','rmd_lump')]
                            feasible=[(safe(h,e,p),p) for p in candidates];feasible=[(r,p) for r,p in feasible if r is not None]
                            if not feasible:rows.append(dict(strategy=strategy,wealth=None,status='no feasible tested policy'));continue
                            initial,p=max(feasible,key=lambda z:z[0].real)
                            best,stats=optimize(h,e,p,'coordinate_pattern',9811,max(160,budget//2))
                            rows.append(dict(strategy=strategy,wealth=stats['best'],status='feasible',evaluations=stats['evaluations'],policy=asdict(best)))
                        valid=sorted((r for r in rows if r['wealth'] is not None),key=lambda r:r['wealth'],reverse=True)
                        state['factor_results'].append(dict(case=case,factor=factor,level=level,results=rows,winner=valid[0]['strategy'] if valid else None,margin_percent=100*(valid[0]['wealth']/valid[1]['wealth']-1) if len(valid)>1 else None,feasible_pathways=len(valid)))
                        state['done'].append(tag);save();print(tag,valid[0]['strategy'] if valid else 'infeasible',flush=True)
            for case in source['policies']:
                if case not in state['certificates']:state['certificates'][case]=certificate(scope.households[case[0]],scope.heirs[case.split('-')[1]]);save()
    # Final full-ledger replays, accounting validation and rankings.
    ledgers=OUT/'annual_ledgers';ledgers.mkdir(exist_ok=True);rows=[]
    for case in source['policies']:
        values=[]
        for strategy in ('hold','convert','gift'):
            entry=state['best'][case+'|'+strategy];r=safe(scope.households[case[0]],scope.heirs[case.split('-')[1]],Policy(**entry['policy']),True)
            assert r is not None and r.annual.reconciliation_residual.abs().max()<.02
            assert abs(r.annual.iloc[-1].traditional)+abs(r.annual.iloc[-1].roth)<.02
            if strategy=='hold':assert (r.annual.query("phase == 'owner'").withdrawal-r.annual.query("phase == 'owner'").required_distribution).abs().max()<.01
            r.annual.to_csv(ledgers/f'{case}_{strategy}.csv',index=False);values.append((strategy,r.real))
        order=sorted(values,key=lambda v:v[1],reverse=True)
        for strategy,wealth in values:rows.append(dict(case=case,strategy=strategy,wealth_2026=wealth,winner=order[0][0],runner_up=order[1][0],margin_percent=100*(order[0][1]/order[1][1]-1)))
    pd.DataFrame(rows).to_csv(OUT/'optimized_comparison.csv',index=False)
    pd.DataFrame([{k:v for k,v in b.items() if k!='trace'} for b in state['benchmarks']]).to_csv(OUT/'algorithm_benchmarks.csv',index=False)
    atomic(OUT/'certificates.json',state['certificates']);state['status']='completed';save();print('COMPLETE',flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--rounds',type=int,default=8);a.add_argument('--budget',type=int,default=1024);args=a.parse_args()
    try:main(args.rounds,args.budget)
    except Exception:
        OUT.mkdir(parents=True,exist_ok=True);(OUT/'ERROR.txt').write_text(traceback.format_exc());raise
