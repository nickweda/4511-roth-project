"""Rule-seeded, cached screening prototype for the existing deterministic model.
Use --all for workbook cases, or --input household/heirs dataclass JSON.
All existing model tax, state, family, and liquidity restrictions still apply.
"""
from overnight_research import safe
from rothopt.engine_extended import Policy
from rothopt.scope_v2 import load_workbook_scope,Household,Heirs,Person
from dataclasses import replace,asdict
import argparse,json,time
from pathlib import Path
import numpy as np

def screen(h,e,budget=128,seed=110):
 if budget<32:raise ValueError('At least 32 candidate evaluations per pathway')
 start=time.monotonic();cache={};calls=hits=0;results=[]
 def evaluate(p,ledger=False):
  nonlocal calls,hits
  if ledger:return safe(h,e,p,True)
  key=repr(p)
  if key in cache:hits+=1;return cache[key]
  calls+=1;r=safe(h,e,p);value=None if r is None else r.real;cache[key]=value;return value
 for s in ('hold','convert','gift'):
  grid=([Policy(pattern=z) for z in ('even','rmd_lump')] if s=='hold' else [Policy(s,bracket=b,pattern=z) for z in ('even','rmd_lump') for b in (.12,.22,.24,.32)] if s=='convert' else [Policy(s,capped=c,fraction=f,pattern=z) for z in ('even','rmd_lump') for c in (True,False) for f in (.025,.05,.1,.2,.5,1.)])
  best=None;value=-float('inf')
  for p in grid:
   v=evaluate(p)
   if v is not None and v>value:value=v;best=p
  if best is None:
   results.append(dict(strategy=s,feasible=False));continue
  baseline=evaluate(best,True);owners=baseline.annual.query("phase=='owner'");n=len(owners);nf=0 if s=='hold' else n
  available=np.maximum(0,owners.opening_traditional.to_numpy()*1.06-owners.required_distribution.to_numpy())
  flow=owners.conversion.to_numpy() if s=='convert' else owners.gift.to_numpy()
  fractions=np.divide(flow,available,out=np.zeros(n),where=available>0)
  heir=best.withdrawal_fractions or (tuple(1/(10-k) for k in range(9)) if best.pattern=='even' else (0.,)*9);roth=(best.roth_fractions or (0.,)*10)[:9]
  x=np.array((list(fractions) if nf else [])+list(heir)+list(roth)+([float(best.capped)] if s=='gift' else []));template=best
  def decode(z):
   kw=dict(targets=None,withdrawal_fractions=tuple(z[nf:nf+9]),roth_fractions=tuple(z[nf+9:nf+18])+(0.,))
   if s=='convert':kw.update(conversion_amounts=None,conversion_fractions=tuple(z[:n]))
   if s=='gift':kw.update(gift_fractions=tuple(z[:n]),capped=bool(z[-1]>=.5))
   return replace(template,**kw)
  remaining=budget-len(grid);rng=np.random.default_rng(seed);step=.1;trace=[];current=-float('inf');used=0
  # Match the published pilot: count initial objective plus initial pattern evaluation.
  def trial(z):
   nonlocal used,best,value
   used+=1;p=decode(z);v=evaluate(p)
   if v is not None and v>value+.001:best=p;value=v;trace.append([used,value])
   return -float('inf') if v is None else v
  if used<remaining:current=trial(x)
  if used<remaining:current=trial(x)
  while used<remaining:
   improved=False
   for j in rng.permutation(len(x)):
    for v in sorted(set([0.,1.,float(np.clip(x[j]-step,0,1)),float(np.clip(x[j]+step,0,1))])):
     if used>=remaining:break
     z=x.copy();z[j]=v;score=trial(z)
     if score>current:current=score;x=z;improved=True
    if used>=remaining:break
   if not improved:
    step*=.5
    if step<.0005 and used<remaining:x=np.clip(x+rng.normal(0,.025,len(x)),0,1);current=trial(x);step=.025
  # Replay the retained policy using all annual accounting/constraint checks.
  verified=safe(h,e,best,True)
  if verified is None or abs(verified.real-value)>.01:raise ValueError('Policy replay mismatch')
  results.append(dict(strategy=s,feasible=True,wealth_2026=value,policy=asdict(best),candidate_evaluations=len(grid)+used))
 valid=sorted([r for r in results if r['feasible']],key=lambda r:r['wealth_2026'],reverse=True)
 return dict(winner=valid[0]['strategy'] if valid else None,margin_pct=(valid[0]['wealth_2026']/valid[1]['wealth_2026']-1)*100 if len(valid)>1 else None,pathways=results,seconds=time.monotonic()-start,model_calls=calls,cache_hits=hits,budget_per_pathway=budget,scope='Existing deterministic model only; screening result, not certified global optimum')
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--all',action='store_true');ap.add_argument('--case',default='A-H1');ap.add_argument('--input',type=Path);ap.add_argument('--budget',type=int,default=128);ap.add_argument('--seed',type=int,default=110);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();scope=load_workbook_scope()
 if args.input:
  data=json.loads(args.input.read_text());hd=data['household'];hd['people']=tuple(Person(**p) for p in hd['people']);cases={'custom':(Household(**hd),Heirs(**data['heirs']))}
 else:
  keys=[h+'-'+e for h in scope.households for e in scope.heirs] if args.all else [args.case];cases={k:(scope.households[k[0]],scope.heirs[k.split('-')[1]]) for k in keys}
 out={k:screen(h,e,args.budget,args.seed) for k,(h,e) in cases.items()};args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(out,indent=2));print(json.dumps({k:{a:v for a,v in r.items() if a!='pathways'} for k,r in out.items()},indent=2))
