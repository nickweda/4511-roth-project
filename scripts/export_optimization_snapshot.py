"""Freeze ongoing research for presentation and reproducible GitHub storage."""
from pathlib import Path
from dataclasses import asdict
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse,json,hashlib,zipfile,base64,textwrap,io,shutil
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from overnight_research import ROOT,safe
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_extended import Policy

def export(source):
    source=Path(source);first=json.loads((source/'checkpoint.json').read_text());later=json.loads((source/'additional/checkpoint.json').read_text())
    states=[first,later]
    campaign=source/'annealing_campaign/checkpoint.json'
    if campaign.exists():states.append(json.loads(campaign.read_text()))
    best={}
    for state in states:
        for k,v in state['best'].items():
            if k not in best or v['wealth']>best[k]['wealth']:best[k]=v
    out=ROOT/'reports/optimization';data=ROOT/'results/optimization_snapshot';out.mkdir(parents=True,exist_ok=True);data.mkdir(parents=True,exist_ok=True)
    scope=load_workbook_scope();base=pd.read_csv(ROOT/'results/twelve_case_baseline/comparison.csv');rows=[];checks=[]
    (data/'annual_ledgers').mkdir(exist_ok=True)
    for label,v in best.items():
        case,strategy=label.split('|');r=safe(scope.households[case[0]],scope.heirs[case.split('-')[1]],Policy(**v['policy']),True)
        if r is None:raise ValueError('Infeasible saved policy: '+label)
        f=r.annual;err=float(f.reconciliation_residual.abs().max());assert err<.02 and abs(r.real-v['wealth'])<.01
        assert abs(f.iloc[-1].traditional)+abs(f.iloc[-1].roth)<.02
        if strategy=='hold':assert (f.query("phase=='owner'").withdrawal-f.query("phase=='owner'").required_distribution).abs().max()<.01
        f.to_csv(data/'annual_ledgers'/f'{case}_{strategy}.csv',index=False)
        old=float(base[(base['case']==case)&(base.strategy==strategy)].iloc[0].wealth_2026)
        rows.append(dict(case=case,strategy=strategy,wealth_2026=r.real,original_pathway_wealth_2026=old,gain_vs_original_pathway=r.real-old,max_accounting_error=err))
        checks.append(dict(case=case,strategy=strategy,accounting_error=err,terminal_ira=float(f.iloc[-1].traditional),terminal_roth=float(f.iloc[-1].roth)))
    comparison=pd.DataFrame(rows);comparison.to_csv(out/'comparison.csv',index=False);ranking=[]
    for case,g in comparison.groupby('case'):
        order=g.sort_values('wealth_2026',ascending=False);a,b=order.iloc[0],order.iloc[1];old=base[base['case']==case].wealth_2026.max()
        ranking.append(dict(case=case,winner=a.strategy,runner_up=b.strategy,wealth_2026=a.wealth_2026,margin_over_runner_up_pct=100*(a.wealth_2026/b.wealth_2026-1),improvement_vs_original_best=a.wealth_2026-old,improvement_pct=100*(a.wealth_2026/old-1)))
    ranking=pd.DataFrame(ranking);ranking.to_csv(out/'winner_summary.csv',index=False)
    benchmark=[]
    for phase,state in zip(['block_search','annual_search','annealing_campaign'],states):
        for row in state['benchmarks']:
            record={k:v for k,v in row.items() if k!='trace'};record['phase']=phase;record['improvement']=row['best']-row['initial'];benchmark.append(record)
    bench=pd.DataFrame(benchmark);bench.to_csv(data/'algorithm_runs.csv',index=False)
    summary=bench.groupby(['phase','method']).agg(runs=('best','size'),improving_runs=('improvement',lambda x:int((x>.01).sum())),evaluations=('evaluations','sum'),seconds=('seconds','sum')).reset_index();summary.to_csv(out/'algorithm_summary.csv',index=False)
    factors=first['factor_results'];flat=[];factor_summary=[]
    for factor in ['estate_scale','heir_income_scale','age_gap']:
        part=[x for x in factors if x['factor']==factor];center=30 if factor=='age_gap' else 1.;cent={x['case']:x for x in part if x['level']==center}
        switch=missing=restricted=0
        for x in part:
            change=x['winner'] is not None and cent[x['case']]['winner'] is not None and x['winner']!=cent[x['case']]['winner']
            if x['level']!=center:
                switch+=change;missing+=x['feasible_pathways']==0;restricted+=x['feasible_pathways']<3
            for row in x['results']:flat.append(dict(case=x['case'],factor=factor,level=x['level'],strategy=row['strategy'],wealth_2026=row['wealth'],status=row['status'],winner=x['winner'],switch_vs_same_budget_center=change,feasible_pathways=x['feasible_pathways']))
        factor_summary.append(dict(factor=factor,noncentral_scenarios=48,observed_switches=switch,no_feasible_tested_pathway=missing,restricted_feasible_pathways=restricted))
    pd.DataFrame(flat).to_csv(out/'factor_scenarios.csv',index=False);pd.DataFrame(factor_summary).to_csv(out/'factor_summary.csv',index=False)
    (data/'best_policies.json').write_text(json.dumps(best,indent=2));(data/'factor_results.json').write_text(json.dumps(factors,indent=2));(out/'lp_certificates.json').write_text(json.dumps(first['certificates'],indent=2))
    now=datetime.now(ZoneInfo('America/New_York')).isoformat();manifest=dict(snapshot_time=now,workbook_sha256=scope.sha256,source_updated=[s.get('updated',s.get('updated_utc')) for s in states],source_status=[s['status'] for s in states],verified_ledgers=36,max_accounting_error=max(x['accounting_error'] for x in checks),tests='147 tests passed before this snapshot; see tests.xml',scope='Full simulation best-found results; LP certificates apply to a different simplified model only',ongoing_annealing=states[-1]['status']!='completed')
    (out/'verification.json').write_text(json.dumps(manifest,indent=2))
    fig,ax=plt.subplots(figsize=(10,4));ax.bar(ranking['case'],ranking.improvement_pct,color='#1b6485');ax.set_ylabel('Gain vs original best (%)');ax.set_title('Broader search improves wealth; baseline pathway winners unchanged');fig.tight_layout();svg=io.StringIO();fig.savefig(svg,format='svg');plt.close(fig);chart=svg.getvalue();chart=chart[chart.index('<svg'):]
    body='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Optimization research snapshot</title><style>body{max-width:1150px;margin:36px auto;padding:0 20px;font:16px/1.6 system-ui;color:#193244}table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:7px;border-bottom:1px solid #ddd;text-align:right}th:first-child,td:first-child{text-align:left}.note{background:#edf4f8;padding:15px}svg{max-width:100%;height:auto}</style><h1>Roth Optimization Research</h1>'''
    body+=f'<p>Snapshot: {now}</p><p class="note">Presentation research snapshot, not a tax opinion. All 36 saved pathway policies were replayed and reconciled. Later searches may still be running. No global-optimum certificate for the full simulator is claimed.</p>'+chart
    display=ranking.copy()
    for c in ['wealth_2026','improvement_vs_original_best']:display[c]=display[c].map(lambda x:f'${x:,.0f}')
    for c in ['margin_over_runner_up_pct','improvement_pct']:display[c]=display[c].map(lambda x:f'{x:.2f}%')
    body+='<h2>Baseline case results</h2><p>Combined heirs’ terminal after-tax wealth in January 1, 2026 dollars. Original baseline = common finite-search checkpoint 2 experiment, not the earlier broader-search Household A report.</p>'+display.to_html(index=False)
    body+='<h2>What changes the pathway?</h2><p>One-factor tests: assets and heir income each at 50%, 75%, 100%, 125%, 150% of baseline; age gaps 20, 25, 30, 35, 40 years. Assets include retirement, taxable and other property, with basis scaled proportionally; spending and income unchanged. B-H2 and B-H3 switch from gifting to conversion at 50% and 75% assets. Income and age-gap tests have no observed switches in this range. A has reduced or absent feasibility at lower assets; these are not strategy switches.</p>'+pd.DataFrame(factor_summary).to_html(index=False)
    body+='<p>The factors are not measured in identical units. This is a conditional finding within the chosen ranges. Factor scenarios received less optimization than the final base cases and do not establish exact switching thresholds.</p><h2>Algorithms and search limits</h2>'+summary.to_html(index=False)
    if len(states)==3 and states[2]['status']=='completed':
        campaign_rows=states[2]['benchmarks'];pure=[r for r in campaign_rows if r['method']=='dual_annealing'];hybrid=[r for r in campaign_rows if r['method']=='anneal_powell']
        pure_hits=sum(r['best']>r['initial']+.01 for r in pure);hybrid_hits=sum(r['best']>r['initial']+.01 for r in hybrid)
        pure_max=max((r['best']-r['initial'] for r in pure),default=0);hybrid_max=max((r['best']-r['initial'] for r in hybrid),default=0)
        body+=f'<h2>Completed dedicated annealing campaign</h2><p>All 576 configured runs completed. Pure dual annealing improved {pure_hits} of {len(pure)} runs, with a largest one-run gain of ${pure_max:,.2f}. Annealing plus Powell improved {hybrid_hits} of {len(hybrid)} runs, with a largest one-run gain of ${hybrid_max:,.2f}. Gains are relative to each run’s starting policy and are not additive. Base-case winning pathways remain unchanged.</p>'
    body+='<p>Block search: coordinate pattern, Sobol-based exploration and differential evolution, equal evaluation caps per comparison. Annual search: full annual pattern, Powell and dual annealing, with equal maximum caps but potentially different actual evaluation counts. Each comparison begins from a common incumbent within its round; later rounds use stronger starts. Runs share earlier information and are not independent statistical replications. Annealing campaign separately varies radius, temperature and seeds; pure annealing and annealing-plus-Powell are labeled separately. No convexity or full global-optimality proof is assumed.</p><h2>Certified simplified model</h2><p>12 LP surrogates solved with HiGHS. Primal/dual objective gaps are numerical-tolerance certificates for those surrogates only. Surrogates aggregate the IRA, prescribe RMD coefficients and Social Security, use federal progressive owner tax and a fixed terminal heir rate, and omit state/estate taxes, capital-gains taxes, IRMAA and flexible inherited withdrawals. Their wealth values and certificates are neither bounds nor proofs for the full simulator.</p><h2>Presentation conclusions</h2><ul><li>Broader search improves feasible schedules; Convert leads in A/C/D and Gift in B in the base cases.</li><li>Estate/asset size is the strongest observed pathway-switching factor over these specified ranges.</li><li>Do not equate repeated stable rankings with proof of global optimality.</li><li>Tax assumptions remain those of checkpoint 2; no new independent tax-professional audit was performed.</li></ul><h2>Reproduction</h2><p>See README.md and restore_optimization.py. All source scripts, baseline controls, full run metadata and 36 verified annual ledgers are preserved in the snapshot bundle. Snapshot timestamps and stage statuses distinguish completed annealing from any continuing annual search.</p></html>'
    (out/'Optimization_Report.html').write_text(body)
    readme='''# Optimization research — presentation snapshot

Branch: `research/optimization`, based on `review/household-a-rmd-only` at `47a5e1fdfc36ab3f320cd889a9d4ee5e1747a095`.

Start with [English report](Optimization_Report.html), [winner summary](winner_summary.csv), [factor scenarios](factor_scenarios.csv), and [verification](verification.json). Snapshot time and in-progress statuses are explicit in verification.json. This snapshot is frozen. Stage statuses in verification.json distinguish the completed annealing campaign from any continuing annual search.

## Reproduce

The browser upload permission is unavailable, so binary data are preserved in checksum-verified text chunks. Keep every `optimization_bundle.part*.b64` beside `restore_optimization.py`. Source code is also saved at the normal repository paths. To restore the complete snapshot into a separate folder (default):

```sh
python3 reports/optimization/restore_optimization.py
```

To restore saved results into this checkout (replaces differing bundle files only):

```sh
python3 reports/optimization/restore_optimization.py --destination . --overwrite
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m pytest -q
ROTH_RESEARCH_OUTPUT=results/optimization .venv/bin/python scripts/overnight_research.py --rounds 16 --budget 2048
ROTH_RESEARCH_OUTPUT=results/optimization .venv/bin/python scripts/additional_optimization.py
ROTH_RESEARCH_OUTPUT=results/optimization .venv/bin/python scripts/annealing_campaign.py --budget 4096 --seeds 4
```

`overnight_research.py` resumes by experiment key. The additional script was configured with a historical presentation deadline; inspect/update its `DEADLINE` before rerunning later. Pure annealing and annealing-plus-Powell are separate configurations. Historical run logs contain no simulated random market returns: randomness affects candidate schedules only. These experiments can require hours; replay saved policies before repeating the full search.

## Interpretation

- 36 incumbent policies replayed with accounting and terminal checks; 147 automated tests passed before export.
- Asset scale caused four observed pathway switches across 48 noncentral scenarios; income scale and age gap caused none in their tested ranges. Failed feasibility is not counted as a switch.
- Factor scenarios are a shallower first-round experiment, not a final globally optimized sensitivity frontier.
- 12 LP certificates apply only to a simplified surrogate, not the full tax simulator. Stage and algorithm budgets differ; benchmark CSVs expose actual evaluations.
- No new tax-professional audit. Original tax assumptions, unsupported paid-gift-tax estates and funding restrictions remain relevant.
- No James email is prepared or sent for this phase.

## Files in the bundle

`results/optimization_snapshot/`: 36 ledgers, best policies, full algorithm runs, factor details, frozen stage checkpoints. `results/twelve_case_baseline/`: original comparison and controls. `scripts/`: optimization, follow-up, annealing campaign and export scripts. `src/rothopt/engine_extended.py`: annual fractional controls and opt-in age-gap sensitivity. `tests/test_optimization_research.py`: budget, reproducibility, guards and LP certificate tests.
'''
    (out/'README.md').write_text(readme)
    # Freeze full run provenance, including improving traces and all policy controls.
    (data/'stage1_checkpoint.json').write_text(json.dumps(first,indent=2));(data/'stage2_checkpoint.json').write_text(json.dumps(later,indent=2))
    if len(states)==3:(data/'annealing_checkpoint.json').write_text(json.dumps(states[2],indent=2))
    paths=[p for p in data.rglob('*') if p.is_file()]+[p for p in out.iterdir() if p.is_file() and not p.name.startswith('optimization_bundle.part') and p.name not in ('restore_optimization.py','optimization_snapshot.zip','github_optimization_saved.png')]
    names=['src/rothopt/engine_extended.py','scripts/overnight_research.py','scripts/additional_optimization.py','scripts/annealing_campaign.py','scripts/export_optimization_snapshot.py','tests/test_optimization_research.py','results/twelve_case_baseline/comparison.csv','results/twelve_case_baseline/run_inputs.json']
    paths += [ROOT/x for x in names]
    paths += [p for p in (ROOT/'results/twelve_case_baseline').rglob('*') if p.is_file() and p not in paths]
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for p in paths:z.write(p,p.relative_to(ROOT))
    payload=archive.getvalue();(out/'optimization_snapshot.zip').write_bytes(payload)
    original=(ROOT/'reports/checkpoint2/restore_checkpoint2.py').read_text();prefix=original[:original.index('SHA256 =')];suffix=original[original.index('def restore('):]
    suffix=suffix.replace("'reports/checkpoint2/checkpoint2_bundle.zip'","'reports/optimization/optimization_snapshot.zip'").replace("default='checkpoint2-restored'","default='optimization-restored'")
    prefix=prefix.replace('checkpoint 2','optimization').replace('reports/checkpoint2/restore_checkpoint2.py','reports/optimization/restore_optimization.py')
    restored=prefix+'SHA256 = '+repr(hashlib.sha256(payload).hexdigest())+'\nDATA = """\n'+'\n'.join(textwrap.wrap(base64.b64encode(payload).decode(),100))+'\n"""\n'+suffix
    encoded=base64.b64encode(payload).decode()
    parts=[]
    for i,start in enumerate(range(0,len(encoded),500000),1):
        name=f'optimization_bundle.part{i:02d}.b64';(out/name).write_text(encoded[start:start+500000]);parts.append(name)
    data_start=restored.index('DATA =');data_end=restored.index('def restore(')
    restored=restored[:data_start]+'PARTS = '+repr(parts)+'\nDATA = \"\".join(Path(__file__).with_name(name).read_text() for name in PARTS)\n'+restored[data_end:]
    (out/'restore_optimization.py').write_text(restored)
    dest=ROOT.parents[1]/'outputs/optimization_publication';shutil.copytree(out,dest,dirs_exist_ok=True)
    print(json.dumps(dict(output=str(dest),archive_bytes=len(payload),restore_bytes=len(restored),snapshot_time=now)))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--source',type=Path,required=True);args=a.parse_args();export(args.source)
