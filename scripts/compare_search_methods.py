"""Equal-controls five-method benchmark. No external services or production model changes."""
from pathlib import Path
import json,argparse
import pandas as pd
import overnight_research as o
from overnight_research import *
from scipy.optimize import minimize,dual_annealing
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
        if method=='powell':
            minimize(objective,x0,method='Powell',bounds=[(0.,1.)]*d,options=dict(maxfev=budget,maxiter=budget,xtol=1e-5,ftol=1e-10))
        elif method=='dual_annealing':
            dual_annealing(objective,[(0.,1.)]*d,x0=x0,seed=seed,maxfun=budget,maxiter=100000,no_local_search=True)
        elif method=='differential_evolution':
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

if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=ROOT/'results/search_comparison');ap.add_argument('--reference',type=Path,default=ROOT/'reports/optimization/winner_summary.csv');ap.add_argument('--budget',type=int,default=2048);ap.add_argument('--seed',type=int,default=4515);ap.add_argument('--case');args=ap.parse_args()
 OUT=args.output;OUT.mkdir(parents=True,exist_ok=True);scope=o.load_workbook_scope();controls=json.loads((o.ROOT/'results/twelve_case_baseline/run_inputs.json').read_text())['policies'];rows=[]
 # Rotate method order between cases to reduce persistent ordering effects.
 methods=['coordinate_pattern','differential_evolution','sobol_local','dual_annealing','powell']
 for i,(case,paths) in enumerate(controls.items()):
  if args.case and case!=args.case:continue
  h=scope.households[case[0]];e=scope.heirs[case.split('-')[1]]
  for strategy,control in paths.items():
   for method in methods[i%5:]+methods[:i%5]:
    policy,stats=optimize(h,e,o.Policy(**control),method,args.seed,args.budget)
    if policy is not None:
     replay=o.safe(h,e,policy,True)
     if replay is None or abs(replay.real-stats['best'])>.01:raise ValueError('Replay mismatch')
    rows.append(dict(case=case,strategy=strategy,**{k:v for k,v in stats.items() if k!='trace'}));pd.DataFrame(rows).to_csv(OUT/'runs.csv',index=False);print(case,strategy,method,stats.get('best'),flush=True)
 df=pd.DataFrame(rows);ref=pd.read_csv(args.reference).set_index('case');summ=[]
 for method,g in df.groupby('method'):
  w=g.sort_values('best').groupby('case').tail(1).set_index('case');rr=ref.loc[w.index]
  summ.append(dict(method=method,runs=len(g),seconds=g.seconds.sum(),mean_seconds_per_client=g.seconds.sum()/len(w),evaluations=int(g.evaluations.sum()),median_evaluations_per_pathway=float(g.evaluations.median()),median_gap_pct=float(((rr.wealth_2026-w.best)/rr.wealth_2026*100).median()),mean_gap_pct=float(((rr.wealth_2026-w.best)/rr.wealth_2026*100).mean()),cases_improved=int(((w.best-df.groupby('case').initial.max().loc[w.index])>.01).sum()),path_matches=int((w.strategy==rr.winner).sum()),max_replay_tolerance=.01))
 (OUT/'summary.json').write_text(json.dumps(summ,indent=2));print(json.dumps(summ),flush=True)
