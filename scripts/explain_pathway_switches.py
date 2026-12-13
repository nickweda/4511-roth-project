"""Controlled mechanism experiments; fixed-policy effects separated from re-search.
Research counterfactuals are not claims about changes in applicable law.
"""
from pathlib import Path
from dataclasses import replace,asdict
import json,os,time,traceback
import pandas as pd
import numpy as np
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_extended import simulate,Policy,FundingError
from rothopt.tax_extended import ExtendedTaxes
ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path(os.environ.get('ROTH_RESEARCH_OUTPUT',str(ROOT/'results/optimization')))
OUT=SOURCE/'mechanism_experiments'

def run():
    OUT.mkdir(parents=True,exist_ok=True);scope=load_workbook_scope()
    snapshots=[json.loads((SOURCE/'additional/checkpoint.json').read_text())]
    if (SOURCE/'annealing_campaign/checkpoint.json').exists():snapshots.append(json.loads((SOURCE/'annealing_campaign/checkpoint.json').read_text()))
    best={}
    for snap in snapshots:
        for key,item in snap['best'].items():
            if key not in best or item['wealth']>best[key]['wealth']:best[key]=item
    (OUT/'starting_policies.json').write_text(json.dumps(best,indent=2))
    statefile=OUT/'checkpoint.json'
    if statefile.exists():state=json.loads(statefile.read_text());best=state['starting_policies']
    else:state=dict(done=[],rows=[],status='running',starting_policies=best)
    def save():
        tmp=statefile.with_suffix('.tmp');tmp.write_text(json.dumps(state,indent=2));tmp.replace(statefile)
        pd.DataFrame(state['rows']).to_csv(OUT/'results.csv',index=False)
    for case in sorted(set(k.split('|')[0] for k in best)):
        h0=scope.households[case[0]];e0=scope.heirs[case.split('-')[1]]
        scenarios=[('baseline','unchanged',h0,e0,ExtendedTaxes()),('no_death_taxes','off',h0,e0,ExtendedTaxes(estate_enabled=False))]
        liquid=sum(p.ira for p in h0.people)+h0.taxable;ira=sum(p.ira for p in h0.people)
        for share in [.1,.3,.6,.9]:
            target=liquid*share;scale=target/ira
            h=replace(h0,people=tuple(replace(p,ira=p.ira*scale) for p in h0.people),taxable=liquid-target,basis=(liquid-target)*(h0.basis/h0.taxable))
            scenarios.append(('ira_share_of_ira_plus_taxable',str(share),h,e0,ExtendedTaxes()))
        if e0.state=='NY':scenarios.append(('heir_state','FL instead of NY',h0,replace(e0,state='FL'),ExtendedTaxes()))
        for spending in [.75,1.25]:scenarios.append(('spending_scale',str(spending),replace(h0,spending=h0.spending*spending),e0,ExtendedTaxes()))
        if h0.key=='B':
            for scale in [.7,.8,.85,.9,.95]:
                h=replace(h0,people=tuple(replace(p,ira=p.ira*scale) for p in h0.people),roth=h0.roth*scale,taxable=h0.taxable*scale,basis=h0.basis*scale,other=h0.other*scale)
                scenarios.append(('B_asset_scale_threshold',str(scale),h,e0,ExtendedTaxes()))
        for factor,level,h,e,tax in scenarios:
            tag=case+'|'+factor+'|'+level
            if tag in state['done']:continue
            for strategy in ['hold','convert','gift']:
                calls=0;bad=0;selected=None;wealth=-float('inf');fixed=None
                def evaluate(p):
                    nonlocal calls,bad,selected,wealth
                    calls+=1
                    try:r=simulate(h,e,p,tax,hold_rmd_only=strategy=='hold',keep_ledger=False)
                    except (FundingError,NotImplementedError):bad+=1;return None
                    if r.real>wealth+.001:wealth=r.real;selected=p
                    return r
                starting=Policy(**best[case+'|'+strategy]['policy']);r=evaluate(starting);fixed=r.real if r else None
                # Re-search each scenario with common simple feasible starting alternatives.
                if strategy=='hold':candidates=[Policy(pattern=p) for p in ['even','rmd_lump']]
                elif strategy=='convert':candidates=[Policy('convert',bracket=b,pattern=p) for b in [.12,.22,.24,.32] for p in ['even','rmd_lump']]
                else:candidates=[Policy('gift',fraction=f,capped=c,pattern=p) for f in [.005,.025,.1,.5] for c in [True,False] for p in ['even','rmd_lump']]
                for candidate in candidates:evaluate(candidate)
                if selected:
                    initial=selected
                    for x in [0.,.025,.05,.1,.2,.5,1.]:evaluate(replace(initial,withdrawal_fractions=(x,)*9))
                    # Two heir-withdrawal coordinate passes; common design, no causal attribution to optimizer.
                    for direction in [range(9),reversed(range(9))]:
                        for j in direction:
                            current=selected;fracs=list(current.withdrawal_fractions or (tuple(1/(10-k) for k in range(9)) if current.pattern=='even' else (0.,)*9))
                            for x in [0.,.05,.1,.25,.5,1.]:
                                v=fracs.copy();v[j]=x;evaluate(replace(current,withdrawal_fractions=tuple(v)))
                    final=simulate(h,e,selected,tax,hold_rmd_only=strategy=='hold')
                    assert final.annual.reconciliation_residual.abs().max()<.02
                    ledger=final.annual;death=ledger[ledger.phase=='owner'].iloc[-1]
                    record=dict(case=case,factor=factor,level=level,strategy=strategy,wealth_2026=wealth,fixed_policy_wealth_2026=fixed,status='feasible',evaluations=calls,infeasible_evaluations=bad,owner_federal_estate_tax=float(death.federal_estate_tax),owner_state_death_tax=float(death.state_estate_tax),annual_conversion_nominal_sum=float(ledger.conversion.sum()),policy=asdict(selected))
                else:record=dict(case=case,factor=factor,level=level,strategy=strategy,wealth_2026=None,fixed_policy_wealth_2026=fixed,status='no feasible tested policy',evaluations=calls,infeasible_evaluations=bad)
                state['rows'].append(record)
            state['done'].append(tag);save();print(tag,'complete',flush=True)
    frame=pd.DataFrame(state['rows']);ranking=[]
    for (case,factor,level),g in frame.groupby(['case','factor','level']):
        valid=g[g.status=='feasible'].sort_values('wealth_2026',ascending=False)
        fixed=g.dropna(subset=['fixed_policy_wealth_2026']).sort_values('fixed_policy_wealth_2026',ascending=False)
        ranking.append(dict(case=case,factor=factor,level=level,winner=valid.iloc[0].strategy if len(valid) else None,runner_up=valid.iloc[1].strategy if len(valid)>1 else None,margin_pct=100*(valid.iloc[0].wealth_2026/valid.iloc[1].wealth_2026-1) if len(valid)>1 else None,fixed_policy_winner=fixed.iloc[0].strategy if len(fixed) else None,feasible_pathways=len(valid)))
    rankings=pd.DataFrame(ranking);rankings.to_csv(OUT/'scenario_rankings.csv',index=False)
    base=rankings[rankings.factor=='baseline'].set_index('case').winner
    rankings['switch_vs_same_search_baseline']=[r.winner is not None and r.winner!=base[r.case] for r in rankings.itertuples()]
    rankings.to_csv(OUT/'scenario_rankings.csv',index=False)
    state['status']='completed';save();print('MECHANISM EXPERIMENTS COMPLETE',flush=True)
if __name__=='__main__':
    try:run()
    except Exception:
        OUT.mkdir(parents=True,exist_ok=True);(OUT/'ERROR.txt').write_text(traceback.format_exc());raise
