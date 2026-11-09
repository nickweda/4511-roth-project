"""Illustrative lower/similar/higher heir-income archetypes, all other inputs fixed."""
from dataclasses import replace
from pathlib import Path
import pandas as pd
from rothopt.model import load_scenario, terminal_wealth
from rothopt.optimize import optimize
from rothopt.benchmarks import benchmark


def main():
    s,t,r = load_scenario('config/example.json')
    rows = []
    for label,income in [('lower',30000),('similar',60000),('higher',180000)]:
        case = replace(s,heir_income=income)
        for policy in ('optimized','no_conversion','bracket_fill','equal_conversion'):
            f = optimize(case,t,r).annual if policy == 'optimized' else benchmark(case,t,r,policy)
            rows.append(dict(heir_income_scenario=label,heir_ordinary_income=income,strategy=policy,
                             terminal_year=s.death_year+10,terminal_wealth=terminal_wealth(f),
                             total_conversions=f.conversion.sum()))
    out = Path('results'); out.mkdir(exist_ok=True)
    frame = pd.DataFrame(rows)
    frame.to_csv(out/'heir_income_sensitivity.csv',index=False)
    print(frame.to_string(index=False,float_format=lambda x:f'{x:,.2f}'))

if __name__ == '__main__':
    main()
