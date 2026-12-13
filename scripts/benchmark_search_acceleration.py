"""Reproduce initialization and exact-cache pilots using one maintained command."""
from pathlib import Path
from datetime import datetime,timezone
import argparse
ROOT=Path(__file__).resolve().parents[1]

def benchmark_initialization(out,case=None,budget=128,seeds=(110,220,330)):
 from additional_optimization import run_method,safe,Policy,load_workbook_scope
 from pathlib import Path
 import numpy as np,pandas as pd,json,time
 OUT=out;OUT.mkdir(parents=True,exist_ok=True)
 scope=load_workbook_scope();rows=[]
 for hk,h in scope.households.items():
  for ek,e in scope.heirs.items():
   if case and hk+'-'+ek!=case:continue
   n=h.death_year-2026+1
   for s in ('hold','convert','gift'):
    grid=([Policy(pattern=z) for z in ('even','rmd_lump')] if s=='hold' else [Policy(s,bracket=b,pattern=z) for z in ('even','rmd_lump') for b in (.12,.22,.24,.32)] if s=='convert' else [Policy(s,capped=c,fraction=f,pattern=z) for z in ('even','rmd_lump') for c in (True,False) for f in (.025,.05,.1,.2,.5,1.)])
    for seed in seeds:
     for mode in ('warm_grid','random'):
      start=time.monotonic();best=None;value=-float('inf');rng=np.random.default_rng(seed)
      for i in range(len(grid)):
       p=grid[i] if mode=='warm_grid' else Policy(s,conversion_fractions=tuple(rng.random(n)) if s=='convert' else None,gift_fractions=tuple(rng.random(n)) if s=='gift' else None,capped=bool(rng.integers(2)),withdrawal_fractions=tuple(rng.random(9)),roth_fractions=tuple(rng.random(9))+(0.,))
       r=safe(h,e,p)
       if r is not None and r.real>value:best=p;value=r.real
      initial=value;stats={}
      if best is not None:
       best,stats=run_method(h,e,best,'full_annual_pattern',seed,budget-len(grid),stop_at=datetime.max.replace(tzinfo=timezone.utc));value=stats['best']
      rows.append(dict(case=hk+'-'+ek,strategy=s,seed=seed,mode=mode,budget=budget,feasible=best is not None,initial=initial if np.isfinite(initial) else None,wealth=value if np.isfinite(value) else None,seconds=time.monotonic()-start))
      pd.DataFrame(rows).to_csv(OUT/'runs.csv',index=False);print(hk,ek,s,seed,mode,value,flush=True)
 df=pd.DataFrame(rows);w=df[df.feasible].sort_values('wealth').groupby(['case','seed','mode']).tail(1);w.to_csv(OUT/'winners.csv',index=False)
 pivot=w.pivot(index=['case','seed'],columns='mode',values='wealth');delta=(pivot.warm_grid/pivot.random-1)*100
 summary=dict(status='complete',budget_per_pathway=budget,seeds=list(seeds),runs=len(df),comparisons=len(delta),warm_win_count=int((delta>1e-8).sum()),ties=int((delta.abs()<=1e-8).sum()),median_wealth_gain_pct=float(delta.median()),min_gain_pct=float(delta.min()),max_gain_pct=float(delta.max()))
 ref=pd.read_csv(ROOT/'reports/optimization/winner_summary.csv').set_index('case')
 for mode in ('warm_grid','random'):
  t=w[w['mode']==mode].copy();t['reference']=t['case'].map(ref.wealth_2026);t['gap_pct']=(t.reference-t.wealth)/t.reference*100
  summary[mode+'_median_client_seconds']=float(df[df['mode']==mode].groupby(['case','seed']).seconds.sum().median());summary[mode+'_median_reference_gap_pct']=float(t.gap_pct.median());summary[mode+'_max_reference_gap_pct']=float(t.gap_pct.max());summary[mode+'_reference_winner_match']=int(sum(t.strategy==t['case'].map(ref.winner)))
 (OUT/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary),flush=True)


def benchmark_cache(out,selected_case=None,budget=512):
 import additional_optimization as a
 from pathlib import Path
 import json,time,pandas as pd
 from dataclasses import asdict
 scope=a.load_workbook_scope();original_safe=a.safe
 source=json.loads((a.ROOT/'results/twelve_case_baseline/run_inputs.json').read_text())['policies'];rows=[]
 for case,paths in source.items():
  if selected_case and case!=selected_case:continue
  h=scope.households[case[0]];e=scope.heirs[case.split('-')[1]]
  for strategy,control in paths.items():
   p=a.Policy(**control)
   for cached in (False,True):
    cache={};counts={'calls':0,'hits':0}
    def safe(h,e,policy,ledger=False):
     if ledger:return original_safe(h,e,policy,True)
     key=repr(policy)
     if cached and key in cache:counts['hits']+=1;return cache[key]
     counts['calls']+=1;r=original_safe(h,e,policy,False)
     if cached:cache[key]=r
     return r
    a.safe=safe;t=time.monotonic();best,stats=a.run_method(h,e,p,'full_annual_pattern',4511,budget,stop_at=datetime.max.replace(tzinfo=timezone.utc))
    rows.append(dict(case=case,strategy=strategy,cached=cached,seconds=time.monotonic()-t,wealth=stats['best'],**counts));print(rows[-1],flush=True)
 a.safe=original_safe
 out.mkdir(parents=True,exist_ok=True);df=pd.DataFrame(rows);df.to_csv(out/'cache_runs.csv',index=False)
 u=df[~df.cached].set_index(['case','strategy']);c=df[df.cached].set_index(['case','strategy'])
 s=dict(pairs=len(u),budget_per_pathway=budget,max_wealth_difference=float((u.wealth-c.wealth).abs().max()),uncached_model_calls=int(u.calls.sum()),cached_model_calls=int(c.calls.sum()),cache_hits=int(c.hits.sum()),model_call_reduction_pct=float((1-c.calls.sum()/u.calls.sum())*100),uncached_seconds=float(u.seconds.sum()),cached_seconds=float(c.seconds.sum()),speedup=float(u.seconds.sum()/c.seconds.sum()))
 (out/'cache_summary.json').write_text(json.dumps(s,indent=2));print(s,flush=True)


if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--experiment',choices=['initialization','cache','both'],default='both');ap.add_argument('--output',type=Path,default=ROOT/'results/speed_pilot');ap.add_argument('--case');ap.add_argument('--budget',type=int);args=ap.parse_args()
 if args.experiment in ('initialization','both'):benchmark_initialization(args.output,args.case,args.budget or 128)
 if args.experiment in ('cache','both'):benchmark_cache(args.output,args.case,args.budget or 512)
