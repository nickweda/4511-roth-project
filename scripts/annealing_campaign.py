"""Finite, checkpointed annealing campaign; pure and hybrid results labeled separately."""
from additional_optimization import *
import argparse
def run_method(h,e,p,method,seed,budget,stop_at=DEADLINE,radius=1.,temperature=5230.):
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
        elif method in ('dual_annealing','anneal_powell'):
            bounds=[(max(0.,float(v)-radius),min(1.,float(v)+radius)) for v in x0]
            dual_annealing(objective,bounds,x0=x0,seed=seed,maxfun=budget,maxiter=100000,initial_temp=temperature,no_local_search=method!='anneal_powell',minimizer_kwargs=dict(method='Powell',bounds=bounds,options=dict(maxfev=512,xtol=1e-5,ftol=1e-10)))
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

def campaign(budget=4096,seeds=4):
    target=OUT/'annealing_campaign';target.mkdir(exist_ok=True)
    lock=(target/'run.lock').open('w')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise SystemExit('Campaign already running')
    (target/'run.pid').write_text(str(os.getpid()))
    path=target/'checkpoint.json'
    if path.exists():state=json.loads(path.read_text())
    else:
        prior=json.loads((OUT/'additional/checkpoint.json').read_text())
        state=dict(best=prior['best'].copy(),initial=prior['best'].copy(),done=[],benchmarks=[],status='running',budget=budget,seeds=seeds)
    scope=load_workbook_scope()
    configurations=[('dual_annealing',.02,1.),('dual_annealing',.1,10.),('dual_annealing',1.,100.),('anneal_powell',.1,10.)]
    def save():
        state['updated']=datetime.now(ZoneInfo('America/New_York')).isoformat();atomic(path,state)
        pd.DataFrame([{k:v for k,v in r.items() if k!='trace'} for r in state['benchmarks']]).to_csv(target/'benchmarks.csv',index=False)
    for number in range(seeds):
        for label,start in state['initial'].items():
            case,strategy=label.split('|')
            for method,radius,temp in configurations:
                key=f'{label}|{method}|radius={radius}|temp={temp}|seed={number}'
                if key in state['done']:continue
                selected,stats=run_method(scope.households[case[0]],scope.heirs[case.split('-')[1]],Policy(**start['policy']),method,78311+number,budget,radius=radius,temperature=temp)
                stats.update(key=key,radius=radius,temperature=temp)
                if stats['best']>state['best'][label]['wealth']:state['best'][label]=dict(policy=asdict(selected),wealth=stats['best'])
                state['benchmarks'].append(stats);state['done'].append(key);save();print(key,stats['best'],flush=True)
    ledgers=target/'annual_ledgers';ledgers.mkdir(exist_ok=True);rows=[]
    for label,v in state['best'].items():
        case,strategy=label.split('|');r=safe(scope.households[case[0]],scope.heirs[case.split('-')[1]],Policy(**v['policy']),True)
        assert r is not None and r.annual.reconciliation_residual.abs().max()<.02
        if strategy=='hold':assert (r.annual.query("phase=='owner'").withdrawal-r.annual.query("phase=='owner'").required_distribution).abs().max()<.01
        r.annual.to_csv(ledgers/f'{case}_{strategy}.csv',index=False)
        rows.append(dict(case=case,strategy=strategy,wealth_2026=r.real,gain_vs_start=r.real-state['initial'][label]['wealth']))
    pd.DataFrame(rows).to_csv(target/'comparison.csv',index=False)
    state['status']='completed';save();print('ANNEALING CAMPAIGN COMPLETE',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--budget',type=int,default=4096);p.add_argument('--seeds',type=int,default=4);a=p.parse_args()
    try:campaign(a.budget,a.seeds)
    except Exception:
        folder=OUT/'annealing_campaign';folder.mkdir(exist_ok=True);(folder/'ERROR.txt').write_text(traceback.format_exc());raise
