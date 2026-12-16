"""Finite deterministic baseline for all employer cases, not global optimization."""
from dataclasses import asdict,replace
from pathlib import Path
import argparse,json
import pandas as pd
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_extended import simulate,Policy,FundingError
from rothopt.tax_extended import ExtendedTaxes

def run(output):
 output.mkdir(parents=True,exist_ok=True);(output/'annual_ledgers').mkdir(exist_ok=True)
 scope=load_workbook_scope();rows=[];rejected=[];policies={};sensitivity=[]
 for case in scope.cases:
  h=scope.households[case['household']];heir=scope.heirs[case['heirs']]
  candidates=[]
  def evaluate(p):
   try:
    r=simulate(h,heir,p,hold_rmd_only=p.strategy=='hold');candidates.append(r);return r
   except (FundingError,NotImplementedError) as e:
    rejected.append(dict(case=case['case'],policy=p.label,reason=str(e)));return None
  for pattern in ('even','rmd_lump'):
   evaluate(Policy(pattern=pattern))
   for b in (.12,.22,.24,.32):evaluate(Policy('convert',bracket=b,pattern=pattern))
   for cap in (True,False):
    for f in (.0025,.005,.01,.025,.05,.1,.2,.5,1.):evaluate(Policy('gift',capped=cap,fraction=f,pattern=pattern))
  best={s:max((r for r in candidates if r.policy.strategy==s),key=lambda r:r.real) for s in ('hold','convert','gift')}
  # Same refinement design for every household, no Household-A-specific block edges.
  current=best['convert'];targets=[current.policy.bracket]*(h.death_year-2026+1)
  for i in range(len(targets)):
   for b in (0.,.12,.22,.24,.32):
    if b==targets[i]:continue
    trial=targets.copy();trial[i]=b
    r=evaluate(replace(current.policy,targets=tuple(trial)))
    if r and r.real>current.real+.01:current=r;targets=trial
  best['convert']=current
  hold=best['hold'].real;winner=max(best,key=lambda s:best[s].real)
  ordered=sorted((r.real for r in best.values()),reverse=True)
  policies[case['case']]={s:asdict(r.policy) for s,r in best.items()}
  for strategy,r in best.items():
   f=r.annual;owner=f[f.phase=='owner']
   assert f.reconciliation_residual.abs().max()<.02
   if strategy=='hold':assert (owner.withdrawal-owner.required_distribution).abs().max()<.01
   assert abs(f.iloc[-1].traditional)+abs(f.iloc[-1].roth)<.02
   taxcols=['federal_income_tax','state_income_tax','irmaa','gift_tax','federal_estate_tax','state_estate_tax','lifetime_heir_federal_tax','lifetime_heir_state_tax','lifetime_heir_irmaa']
   check=(f.beginning_family+f.investment_growth+f.social_security-f.spending-f[taxcols].sum(axis=1)-f.ending_family).abs().max()
   assert check<.02
   openings=f[['opening_traditional','opening_roth','opening_taxable','opening_other','opening_heir_taxable']].sum(axis=1)
   continuity=(openings.iloc[1:].to_numpy()-f.ending_family.iloc[:-1].to_numpy())
   assert max(abs(continuity),default=0.)<.02
   f.to_csv(output/'annual_ledgers'/f"{case['case']}_{strategy}.csv",index=False)
   rows.append(dict(case=case['case'],strategy=strategy,wealth_2026=r.real,wealth_nominal=r.nominal,
    terminal_year=h.death_year+10,margin_vs_hold=r.real-hold,margin_percent=100*(r.real/hold-1),winner=winner,
    winner_margin_runner_up=ordered[0]-ordered[1],hypothesis=case['hypothesis'],max_balance_error=check,
    federal_estate_tax=float(f.federal_estate_tax.sum()),state_death_tax=float(f.state_estate_tax.sum()),
    ird_deduction=float(f.ird_deduction.sum()),gift_tax=float(f.gift_tax.sum()),
    status='finite baseline; accounting checked; not independent full tax audit'))
   if h.key=='B':
    no=simulate(h,heir,r.policy,hold_rmd_only=strategy=='hold',use_ird=False)
    sensitivity.append(dict(case=case['case'],strategy=strategy,assumption='No 691(c) deduction; saved controls not reoptimized',wealth_2026=no.real,base_wealth_2026=r.real))
  print(case['case'],winner,', '.join(f'{s}={r.real:,.0f}' for s,r in best.items()),flush=True)
 table=pd.DataFrame(rows);table.to_csv(output/'comparison.csv',index=False)
 pd.DataFrame(rejected).to_csv(output/'rejected_policies.csv',index=False)
 pd.DataFrame(sensitivity).to_csv(output/'ird_sensitivity.csv',index=False)
 (output/'run_inputs.json').write_text(json.dumps(dict(workbook_sha256=scope.sha256,policies=policies,
  return_nominal=.06,inflation=.025,method='finite grid + one annual conversion coordinate sweep; even or RMD-then-lump heir patterns'),indent=2))
 simple=table.pivot(index='case',columns='strategy',values='wealth_2026').round(0)
 html='<!doctype html><meta charset="utf-8"><title>Twelve-case preliminary baseline</title><style>body{font:16px/1.6 system-ui;max-width:1100px;margin:40px auto}table{border-collapse:collapse}th,td{padding:10px;border-bottom:1px solid #ddd}</style><h1>12-case preliminary deterministic baseline</h1><p>All wealth in January 1, 2026 dollars. Not comparable to the earlier broader-search A report: this run uses one common finite search design for all twelve cases. No global optimum or independent tax-professional review is claimed.</p>'+simple.to_html()+'<h2>Assumptions and remaining limits</h2><p>See extension_assumptions.md. Paid-gift-tax estates and estate-liquidity-shortfall schedules remain rejected, not silently treated as zero-tax. Rejections are logged. Estate-taxable B includes a modeled 691(c) deduction and a no-deduction sensitivity. PA and NY state rules are newly implemented; only implementation and accounting checks have been completed.</p>'
 (output/'Twelve_Case_Baseline.html').write_text(html)
 return table
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=Path('results/twelve_case_baseline'));run(p.parse_args().output)
