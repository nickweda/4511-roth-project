"""Run from repository root: python scripts/run_example.py [--scenario config/example.json]."""
from pathlib import Path
import argparse
import json
import os
os.environ.setdefault('MPLCONFIGDIR','/tmp/rothopt-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from rothopt.model import load_scenario, terminal_wealth
from rothopt.optimize import optimize
from rothopt.benchmarks import benchmark


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenario', default='config/example.json')
    parser.add_argument('--output', default='results')
    args = parser.parse_args()
    out = Path(args.output); out.mkdir(parents=True,exist_ok=True)
    s,t,r = load_scenario(args.scenario)
    result = optimize(s,t,r)
    frames = {'optimized':result.annual}
    for policy in ('no_conversion','bracket_fill','equal_conversion'):
        frames[policy] = benchmark(s,t,r,policy)
    frames['no_conversion_level_heir'] = benchmark(s,t,r,inherited='level_fraction')
    frames['no_conversion_optimized_heir'] = optimize(s,t,r,fixed_conversions=[0]*s.owner_years,
        fixed_owner_withdrawals=frames['no_conversion'].owner_withdrawal[:s.owner_years].tolist()).annual
    rows = []
    for name,f in frames.items():
        f.to_csv(out/f'{name}_annual.csv',index=False)
        rows.append(dict(strategy=name,terminal_year=s.death_year+10,terminal_wealth=terminal_wealth(f),
                         total_conversions=f.conversion.sum(),owner_incremental_tax=f[f.phase=='owner'].incremental_tax.sum(),
                         heir_incremental_tax=f[f.phase=='heir'].incremental_tax.sum()))
    comparison = pd.DataFrame(rows).sort_values('terminal_wealth',ascending=False)
    comparison.to_csv(out/'comparison.csv',index=False)
    (out/'solver_diagnostics.json').write_text(json.dumps(result.diagnostics,indent=2)+'\n')
    # Snapshot every input alongside outputs for reproducibility.
    from dataclasses import asdict
    (out/'run_inputs.json').write_text(json.dumps({'scenario':asdict(s),'tax':t,'rules':r},indent=2)+'\n')
    fig,axes = plt.subplots(3,1,figsize=(10,11))
    f = result.annual
    axes[0].bar(f.year,f.conversion,label='Roth conversion')
    axes[0].bar(f.year,f.heir_withdrawal,label='Inherited traditional withdrawal')
    axes[0].legend(); axes[0].set_ylabel('Annual dollars')
    for field in ('traditional','roth','taxable_cash'):
        axes[1].plot(f.year,f[field],label=field)
    axes[1].legend(); axes[1].set_ylabel('Year-end dollars')
    axes[2].barh(comparison.strategy,comparison.terminal_wealth)
    axes[2].set_xlabel(f'After-tax terminal dollars, December 31 {s.death_year+10}')
    fig.tight_layout(); fig.savefig(out/'comparison.png',dpi=150); plt.close(fig)
    print(comparison.to_string(index=False,float_format=lambda x:f'{x:,.2f}'))
    print(json.dumps(result.diagnostics,indent=2))

if __name__ == '__main__':
    main()
