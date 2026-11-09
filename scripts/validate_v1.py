"""Reproducible V1 numerical audit matrix. Run after pytest; writes machine-readable evidence."""
from dataclasses import replace
from pathlib import Path
import json
import hashlib
import importlib.metadata
import platform
import numpy as np
import pandas as pd
from rothopt.model import load_scenario, terminal_wealth
from rothopt.optimize import optimize
from rothopt.benchmarks import benchmark
from rothopt.validation import audit_ledger


def main():
    s,t,r=load_scenario('config/example.json')
    out=Path('results/audit');out.mkdir(parents=True,exist_ok=True)
    cases={
        'example':s,
        'zero_traditional':replace(s,traditional=0),
        'all_accounts_zero':replace(s,traditional=0,roth=0,taxable_cash=0),
        'zero_returns':replace(s,ira_return=0,roth_return=0,cash_return_net=0),
        'lower_heir_income':replace(s,heir_income=30000),
        'similar_heir_income':replace(s,heir_income=60000),
        'higher_heir_income':replace(s,heir_income=600000),
        'high_owner_low_heir':replace(s,owner_income=400000,heir_income=30000),
        'large_ira_100m':replace(s,traditional=1e8),
        'numerical_stress_1trillion':replace(s,traditional=1e12),
        'zero_starting_tax_cash':replace(s,taxable_cash=0),
        'one_owner_year':replace(s,death_year=s.start_year),
        'owner_death_age_85':replace(s,death_year=2041),
        'final_year_99pct_traditional_loss':replace(s,ira_return=[.05]*14+[-.99]),
        'variable_returns_and_income':replace(s,ira_return=[-.1,.12,.03,.05,.02]*3,
            roth_return=[.1,-.05,.07,.02,.03]*3,cash_return_net=[.01,.02,0,.03,.02]*3,
            owner_income=[0,20000,100000,0,40000],heir_income=[200000,0,0,60000,90000,200000,0,70000,0,100000],bracket_indexing=.025),
    }
    rows,solver_rows=[],[]
    for name,case in cases.items():
        solution=optimize(case,t,r)
        frames={'optimized':solution.annual}
        for policy in ('no_conversion','bracket_fill','equal_conversion'):
            frames[policy]=benchmark(case,t,r,policy)
        frames['no_conversion_level_heir']=benchmark(case,t,r,inherited='level_fraction')
        for policy,frame in frames.items():
            ref=audit_ledger(case,t,r,frame)
            wealth=terminal_wealth(frame)
            if abs(ref['reference_terminal_wealth']-wealth)>.02 or wealth>solution.wealth+.02:
                raise RuntimeError(f'Wealth/objective comparison failed: {name}/{policy}')
            rows.append(dict(case=name,strategy=policy,terminal_wealth=wealth,
                             total_conversions=float(frame.conversion.sum()),**ref))
        solver_rows.append(dict(case=name,**solution.diagnostics))
    variants=[]
    for method in ('highs','highs-ds','highs-ipm'):
        for presolve in (True,False):
            solution=optimize(s,t,r,method=method,presolve=presolve)
            evidence=audit_ledger(s,t,r,solution.annual)
            variants.append(dict(wealth=solution.wealth,**solution.diagnostics,**evidence))
    wealth_spread=max(x['wealth'] for x in variants)-min(x['wealth'] for x in variants)
    if wealth_spread>.02:
        raise RuntimeError('Solver algorithm/presolve sensitivity exceeds two cents')
    before=replace(s,owner_birth_year=1965,heir_birth_year=1995)
    try:
        optimize(before,t,r)
    except ValueError as e:
        before_status=dict(status='explicitly rejected; not implemented',reason=str(e))
    else:
        raise RuntimeError('Unsupported before-RBD scenario was silently accepted')
    pd.DataFrame(rows).to_csv(out/'scenario_checks.csv',index=False)
    summary=dict(scenario_count=len(cases),ledger_count=len(rows),all_ledger_checks_passed=True,
                 maximum_balance_error_dollars=max(x['max_balance_error_dollars'] for x in rows),
                 maximum_tax_error_dollars=max(x['max_tax_error_dollars'] for x in rows),
                 maximum_conservation_error_dollars=max(x['max_conservation_error_dollars'] for x in rows),
                 maximum_feasibility_violation_dollars=max(x['max_feasibility_violation_dollars'] for x in rows),
                 solver_variant_wealth_spread_dollars=wealth_spread,before_rbd=before_status,
                 note='High-balance cases are numerical stress tests. Estate and other omitted taxes are not modeled.')
    (out/'validation_summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    (out/'solver_checks.json').write_text(json.dumps(solver_rows,indent=2,allow_nan=False)+'\n')
    (out/'solver_variants.json').write_text(json.dumps(variants,indent=2,allow_nan=False)+'\n')
    files = [Path('data/Columbia_Roth_Project_Model_Variables.xlsx'), *Path('src/rothopt').glob('*.py'),
             *Path('config').glob('*.json'), *Path('tests').glob('*.py'), *Path('scripts').glob('*.py')]
    manifest = dict(python=platform.python_version(),
                    packages={name:importlib.metadata.version(name) for name in ('numpy','pandas','scipy','openpyxl','pytest')},
                    sha256={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(files)})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    main()
