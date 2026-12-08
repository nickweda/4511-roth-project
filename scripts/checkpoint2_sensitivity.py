"""Same-controls robustness checks; these scenarios are not reoptimized."""
from pathlib import Path
import json
import pandas as pd
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_extended import simulate,Policy,FundingError
from rothopt.tax_extended import ExtendedTaxes
ROOT=Path(__file__).resolve().parents[1]
def run():
    s=load_workbook_scope();saved=json.loads((ROOT/'results/twelve_case_baseline/run_inputs.json').read_text());rows=[]
    for name,tax,use_ird in [('baseline',ExtendedTaxes(),True),('state estate amounts held at 2026 levels',ExtendedTaxes(index_state_fixed=False),True),('no 691(c) deduction',ExtendedTaxes(),False)]:
        for case,policies in saved['policies'].items():
            for strategy,control in policies.items():
                try:
                    r=simulate(s.households[case[0]],s.heirs[case.split('-')[1]],Policy(**control),tax,hold_rmd_only=strategy=='hold',use_ird=use_ird)
                    rows.append(dict(scenario=name,case=case,strategy=strategy,wealth_2026=r.real,status='feasible'))
                except FundingError as e:rows.append(dict(scenario=name,case=case,strategy=strategy,wealth_2026=None,status=str(e)))
    frame=pd.DataFrame(rows);out=ROOT/'reports/checkpoint2';out.mkdir(parents=True,exist_ok=True);frame.to_csv(out/'same_controls_sensitivity.csv',index=False)
    wins=[]
    for (scenario,case),g in frame.groupby(['scenario','case']):
        g=g[g.status=='feasible'].sort_values('wealth_2026',ascending=False)
        wins.append(dict(scenario=scenario,case=case,winner=g.iloc[0].strategy if len(g) else 'none',feasible_pathways=len(g),margin_dollars=g.iloc[0].wealth_2026-g.iloc[1].wealth_2026 if len(g)>1 else None))
    pd.DataFrame(wins).to_csv(out/'sensitivity_winners.csv',index=False)
    return frame
if __name__=='__main__':
    result=run();print(result.groupby(['scenario','status']).size().to_string())
