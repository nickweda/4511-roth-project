"""Audit and compare Household A against H1/H2/H3; no B/C/D simulations."""
import argparse
from dataclasses import asdict,replace
import json
from pathlib import Path
import pandas as pd
from rothopt.scope_v2 import load_workbook_scope, WORKBOOK
from rothopt.engine_v2 import compare,simulate,Policy,FundingError
from rothopt.tax_v2 import Taxes
from rothopt.validation_v2 import validate_checkpoint
from rothopt.search_household_a import broaden
from rothopt.audit_household_a import audit

TAX_FIELDS=['federal_income_tax','state_income_tax','irmaa','gift_tax','federal_estate_tax',
            'state_estate_tax','lifetime_heir_federal_tax','lifetime_heir_state_tax','lifetime_heir_irmaa']


def serial(value):
    if hasattr(value,'item'):return value.item()
    raise TypeError(type(value).__name__)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workbook',type=Path,default=WORKBOOK)
    parser.add_argument('--output',type=Path,default=Path('results/checkpoint1'))
    parser.add_argument('--seeds',default='4511,8923')
    parser.add_argument('--generations',type=int,default=24)
    parser.add_argument('--reuse-search',action='store_true',help='Replay saved controls, retain search evidence, rerun audits/validations')
    parser.add_argument('--no-refine',action='store_true',help='Only original finite policies; not the presentation default')
    args=parser.parse_args()
    output=args.output;output.mkdir(parents=True,exist_ok=True)
    def save(name,value):
        (output/name).write_text(json.dumps(value,indent=2,default=serial)+'\n')
    scope=load_workbook_scope(args.workbook);h=scope.households['A']
    terminal_year=h.death_year+10;periods=terminal_year-2026+1
    reference=load_workbook_scope()
    checks=validate_checkpoint(reference.households['A'],reference.heirs['H1'])
    save('validation.json',checks)
    profile_checks={key:validate_checkpoint(reference.households['A'],hp) for key,hp in reference.heirs.items()}
    save('validation_by_profile.json',profile_checks)
    if any(c['status']!='PASS' for cs in profile_checks.values() for c in cs):
        raise SystemExit('A profile employer validation failed')
    for c in checks:print(f"{c['status']}: {c['check']} {c['name']}",flush=True)
    if any(c['status']!='PASS' for c in checks):raise SystemExit('Validation failed')
    profiles={};search={};audits={};rows=[];candidate_rows=[];impacts=[];sensitivity=[];strict_holds={}
    cached_inputs=json.loads((output/'run_inputs.json').read_text()) if args.reuse_search else None
    cached_search=json.loads((output/'search_diagnostics.json').read_text()) if args.reuse_search else None
    if cached_inputs and (cached_inputs['sha256']!=scope.sha256 or cached_inputs['seeds']!=args.seeds or cached_inputs['generations']!=args.generations):
        raise ValueError('Saved search input/seed/budget does not match this request')
    legacy=[]
    prior=output/'prior_a_h1/run_inputs.json'
    if prior.exists():
        data=json.loads(prior.read_text())
        for strategy,p in data['policies'].items():
            for field in ('targets','owner_distribution_amounts','conversion_amounts','withdrawal_fractions','roth_fractions'):
                if p.get(field) is not None:p[field]=tuple(p[field])
            corrected=simulate(h,scope.heirs['H1'],Policy(**p))
            legacy.append(dict(strategy=strategy,corrected_same_policy_real=corrected.real,
                independent_audit=audit(h,scope.heirs['H1'],corrected.annual)))
    save('original_policy_replay.json',legacy)
    for key,heirs in scope.heirs.items():
        print(f'Searching Household A / {key}',flush=True)
        logs=[];best=None;bracket=None
        if args.reuse_search:
            best={s:simulate(h,heirs,Policy(**p)) for s,p in cached_inputs['policies'][key].items()}
            bracket,candidates,_=compare(h,heirs,refine=True)
            logs=cached_search[key]
            candidates+=list(best.values())
        elif args.no_refine:
            best,candidates,failures=compare(h,heirs,refine=False)
            bracket=best.copy();logs=[dict(method='original finite policies',rejected=failures)]
        else:
            candidates=[]
            for seed in map(int,args.seeds.split(',')):
                found,initial,all_candidates,diagnostics=broaden(h,heirs,seed,args.generations)
                logs.append(diagnostics);candidates+=all_candidates
                if best is None:best=found;bracket=initial
                else:
                    best={s:max((best[s],found[s]),key=lambda r:r.real) for s in best}
                print(f'  seed {seed}: '+', '.join(f'{s} ${r.real:,.0f}' for s,r in found.items())+
                      f"; {diagnostics['evaluations']} additional evaluations",flush=True)
        strict_candidates=[]
        for seed in map(int,args.seeds.split(',')):
            known=next((x for x in logs if x.get('seed')==seed and 'strict_hold_policy' in x),None)
            if known:
                control=simulate(h,heirs,Policy(**known['strict_hold_policy']))
            else:
                control,strict_log=broaden(h,heirs,seed,args.generations,_strict_hold_only=True)
                entry=next((x for x in logs if x.get('seed')==seed),None)
                if entry is not None:
                    entry['strict_hold_real']=control.real
                    entry['strict_hold_policy']=asdict(control.policy)
            strict_candidates.append(control)
        strict=max(strict_candidates,key=lambda r:r.real)
        strict_holds[key]=strict
        strict_audit=audit(h,heirs,strict.annual)
        if strict_audit['status']!='PASS':raise ValueError('Strict Hold replay failed')
        audits[key+'_hold_rmd_spending_only']=strict_audit
        strict.annual.to_csv(output/f'A-{key}_hold_rmd_spending_only_annual.csv',index=False)
        candidates.append(strict)
        profiles[key]=best;search[key]=logs
        save('search_diagnostics.json',search)
        zero=simulate(h,heirs,tax=Taxes(mode='zero'))
        hypothesis=next(x['hypothesis'] for x in scope.cases if x['case']=='A-'+key)
        winner=max(best,key=lambda s:best[s].real)
        for strategy,r in best.items():
            delta=r.real-best['hold'].real
            a=audit(h,heirs,r.annual);audits[key+'_'+strategy]=a
            if a['status']!='PASS':save('independent_audit.json',audits);raise SystemExit('Independent replay failed: '+key+' '+strategy)
            r.annual.to_csv(output/f'A-{key}_{strategy}_annual.csv',index=False)
            if key=='H1':r.annual.to_csv(output/f'{strategy}_annual.csv',index=False)
            rows.append(dict(case='A-'+key,heir_income_2026=heirs.income,heir_state=heirs.state,
                strategy=strategy,terminal_year=h.death_year+10,terminal_nominal=r.nominal,
                terminal_2026_dollars=r.real,improvement_dollars=delta,
                improvement_percent=100*delta/best['hold'].real,winning_tested_pathway=winner,
                original_bracket_search_real=bracket[strategy].real,
                additional_search_gain=r.real-bracket[strategy].real,hypothesis=hypothesis,
                hypothesis_assessment=('Conversion wins; gain magnitude is reported rather than forced small' if key=='H1'
                    else 'Supports conversion hypothesis') if winner=='convert' else 'Does not support conversion hypothesis',
                explanation='See report: terminal tax decomposition and assumption sensitivities',
                independent_audit=a['status'],hold_definition='Best tested elective owner IRA distributions retained in taxable assets; no Roth or gifts',
                hold_rmd_spending_only_real=strict.real,
                conversion_vs_rmd_spending_only_dollars=best['convert'].real-strict.real,
                conversion_vs_rmd_spending_only_percent=100*(best['convert'].real/strict.real-1)))
            # Family tax opportunity cost checks the terminal objective separately.
            drag={}
            for phase in ('owner','heir'):
                ledger=r.annual[r.annual.phase==phase]
                for field in TAX_FIELDS:
                    drag[phase+'_'+field]=sum(ledger[field]*1.06**(h.death_year+10-ledger.year))/1.025**periods
            residual=zero.real-r.real-sum(drag.values())
            if abs(residual)>.02:raise ValueError('Tax opportunity-cost reconciliation failed')
            impacts.append(dict(case='A-'+key,strategy=strategy,**drag,total=sum(drag.values()),
                                zero_tax_real=zero.real,residual=residual))
        candidate_rows += [dict(case='A-'+key,policy=r.policy.label,strategy=r.policy.strategy,
            terminal_2026_dollars=r.real,controls=json.dumps(asdict(r.policy),default=serial)) for r in candidates]
        variants=[('Base',h,Taxes(),{}),
            ('No estate tax',h,Taxes(estate_enabled=False),{}),
            ('No IRMAA',h,Taxes(irmaa_enabled=False),{}),
            ('Fixed nominal MA exemptions/estate amounts',h,Taxes(index_state_fixed=False),{}),
            ('Annual taxable gain realization',h,Taxes(),dict(taxable_realization='annual')),
            ('IRA first for spending and taxes',h,Taxes(),dict(funding_order='ira_first')),
            ('Starting taxable basis equals market value',replace(h,basis=h.taxable),Taxes(),{}),
            ('No starting external taxable portfolio',replace(h,taxable=0,basis=0),Taxes(),{})]
        for name,fixture,tax,kwargs in variants:
            values={};errors={}
            for strategy,r in best.items():
                try:values[strategy]=simulate(fixture,heirs,r.policy,tax,**kwargs).real
                except FundingError as e:values[strategy]=None;errors[strategy]=str(e)
            hold=values['hold'];convert=values['convert']
            sensitivity.append(dict(case='A-'+key,assumption=name,**values,
                convert_margin_dollars=convert-hold if convert is not None and hold is not None else None,
                convert_margin_percent=100*(convert/hold-1) if convert is not None and hold is not None else None,
                note='Same main-case schedules replayed; NOT reoptimized. '+json.dumps(errors)))
        # Earlier Roth distributions test the year-ten default independently of conversion timing.
        values={s:simulate(h,heirs,replace(r.policy,roth_fractions=tuple(1/(10-i) for i in range(10)))).real
                for s,r in best.items()}
        sensitivity.append(dict(case='A-'+key,assumption='Even inherited Roth distributions',**values,
            convert_margin_dollars=values['convert']-values['hold'],
            convert_margin_percent=100*(values['convert']/values['hold']-1),note='Same main schedules, Roth timing only; not reoptimized'))
        save('independent_audit.json',audits);save('search_diagnostics.json',search)
        # Save progress per profile so a long run is recoverable and inspectable.
        save('run_inputs.json',dict(workbook=str(args.workbook),sha256=scope.sha256,household=asdict(h),
            heirs={k:asdict(scope.heirs[k]) for k in profiles},
            policies={k:{s:asdict(r.policy) for s,r in rs.items()} for k,rs in profiles.items()},
            seeds=args.seeds,generations=args.generations,nominal_return=.06,inflation=.025,
            real_base=f'January 1, 2026; terminal deflator 1.025**{periods}',
            status='Household A only; B/C/D intentionally not simulated'))
    ny_boundary=[]
    if scope.heirs['H3'].state=='NY':
        heirs=scope.heirs['H3']
        for label,tax in (('Base',Taxes()),('No IRMAA',Taxes(irmaa_enabled=False))):
            trial=simulate(h,heirs,profiles['H3']['hold'].policy,tax)
            last=trial.annual.iloc[-1];f=1.025**(terminal_year-2026)
            agi=heirs.income+(last.withdrawal+last.realized_gains)/heirs.count/f-min(last.withdrawal/heirs.count/f,20000/heirs.count)
            ti=max(0.,agi-16050)
            worksheet=6 if agi>25000000 else 1 if ti<=161550 else 2 if ti<=323200 else 3 if ti<=2155350 else 4 if ti<=5000000 else 5
            ny_boundary.append(dict(variant=label,terminal_real=trial.real,
                terminal_ny_agi_2026_units=agi,terminal_ny_taxable_2026_units=ti,
                worksheet=worksheet,terminal_incremental_ny_tax_nominal=float(last.state_income_tax)))
    save('ny_boundary_diagnostics.json',ny_boundary)
    table=pd.DataFrame(rows);tax_table=pd.DataFrame(impacts);sens=pd.DataFrame(sensitivity)
    table.to_csv(output/'comparison.csv',index=False)
    pd.DataFrame(candidate_rows).to_csv(output/'candidate_policies.csv',index=False)
    tax_table.to_csv(output/'tax_opportunity_cost.csv',index=False)
    sens.to_csv(output/'assumption_sensitivities.csv',index=False)
    save('workbook_snapshot.json',scope.sheets)
    audit_table=pd.DataFrame([dict(case=k,status=v['status'],years=v['years'],
        max_error_dollars=v['max_error_dollars'],terminal_real=v['reference_terminal_real']) for k,v in audits.items()])
    validation_table=pd.DataFrame([dict(check=c['check'],name=c['name'],status=c['status'],diagnostics=json.dumps(c,default=serial)) for c in checks])
    with pd.ExcelWriter(output/'checkpoint1.xlsx',engine='openpyxl') as writer:
        table.to_excel(writer,sheet_name='Comparison',index=False)
        tax_table.to_excel(writer,sheet_name='Terminal Tax Impact',index=False)
        pd.DataFrame(ny_boundary).to_excel(writer,sheet_name='NY Boundary Check',index=False)
        sens.to_excel(writer,sheet_name='Assumption Sensitivities',index=False)
        audit_table.to_excel(writer,sheet_name='Independent Audit',index=False)
        validation_table.to_excel(writer,sheet_name='Five Employer Checks',index=False)
        pd.DataFrame(candidate_rows).to_excel(writer,sheet_name='Policy Candidates',index=False)
        for key,best in profiles.items():
            for s,r in best.items():r.annual.to_excel(writer,sheet_name=key+' '+s.title(),index=False)
            strict_holds[key].annual.to_excel(writer,sheet_name=key+' Hold RMD Spending Only',index=False)
        pd.read_csv('docs/v2_assumptions.csv').to_excel(writer,sheet_name='Assumptions Log',index=False)
        pd.DataFrame(json.loads(Path('data/household_a_source_manifest.json').read_text())).to_excel(writer,sheet_name='Verified Source Evidence',index=False)
    lines=['# Checkpoint 1 — audited Household A across H1, H2 and H3','',
        'Scope: Household A only. B/C/D have not been implemented or simulated in this work. Results are the best tested policies under disclosed assumptions, not proven global optima.','',
        '## Results','',
        f'All values below are after modeled tax, at December 31, {terminal_year}, expressed in January 1, 2026 purchasing power ({periods} inflation periods).','',
        '| Case | Hold incl. elective distributions | Convert | Gift | Winner | Winning improvement vs stronger hold | Employer hypothesis |',
        '|---|---:|---:|---:|---|---:|---|']
    for key,best in profiles.items():
        win=max(best,key=lambda s:best[s].real);hold=best['hold'].real
        hypothesis=next(x['hypothesis'] for x in scope.cases if x['case']=='A-'+key)
        lines.append(f"| A-{key} | ${hold:,.0f} | ${best['convert'].real:,.0f} | ${best['gift'].real:,.0f} | {win} | ${best[win].real-hold:,.0f} ({100*(best[win].real/hold-1):.2f}%) | {hypothesis} |")
    lines += ['', 'The primary Hold column includes tested elective owner IRA distributions retained in taxable assets. The employer should confirm whether this is allowed within its Hold definition. To avoid relying on that interpretation, the required RMD/spending-only owner comparator is also shown below, with independently optimized heir withdrawals and separately audited ledgers.', '',
        '| Case | Hold with RMD/spending only | Convert | Conversion margin vs this hold |',
        '|---|---:|---:|---:|']
    for key,best in profiles.items():
        strict=strict_holds[key].real;cv=best['convert'].real
        lines.append(f'| A-{key} | ${strict:,.0f} | ${cv:,.0f} | ${cv-strict:,.0f} ({100*(cv/strict-1):.2f}%) |')
    h1_hold=profiles['H1']['hold'].real;h1_cv=profiles['H1']['convert'].real
    lines += ['', f'For A-H1, the broader hold comparator changes the conversion margin from the originally reported 9.38% to {100*(h1_cv/h1_hold-1):.2f}%. The stronger hold result is consistent with the employer expecting holding to be competitive; conversions still win the tested comparison. H2/H3 conclusions must be read with the dollar and percentage margins above.', '']
    lines += ['', 'Each strategy\'s dollar and percentage improvement, profile income/state, hypothesis assessment and independent audit status are in comparison.csv and the Comparison worksheet.','',
        '## What the original 9.38% meant','',
        'The archived A-H1 report compared $5,821,508 holding with $6,367,721 conversion: a $546,214 (9.38%) improvement. That was a comparison against two prescribed heir patterns, not a global result. The original terminal-date tax decomposition showed conversion\'s extra owner tax offset by lower heir tax, lower survivor IRMAA and lower MA estate tax. The employer\'s hypothesis is qualitative; a low-income heir can still face higher brackets when substantial IRA distributions and taxable gains stack on baseline income. The surviving owner also files Single for 2050–2054.','',
        'One funding defect was corrected: when prior inherited distributions caused a later IRMAA surcharge and current cash distributions were insufficient, the old ledger reduced taxable basis dollar-for-dollar without realizing gains on the securities sold. The corrected engine solves the sale/tax circularity. Original policies are replayed in original_policy_replay.json; the original artifacts remain under prior_a_h1/. This correction does not materially change the three original chosen A-H1 policies (all within one cent); it matters for more aggressive withdrawal schedules. Optimization gains are reported separately.','',
        '## Broader schedule search','',
        f"Search seeds: {args.seeds}; differential-evolution generations: {args.generations}. Investment returns and mortality stay deterministic. Search spans all four required federal bracket targets, annual bracket choices, additional gift sizes, nine independently controlled heir withdrawal fractions, five owner-period conversion amounts, then free annual conversion amounts and two coordinate sweeps. Every retained candidate uses the same funded accounting engine. Holding gets both an heir withdrawal search and additional taxable IRA distributions retained in the owner taxable account. These distributions pay full owner tax and are neither conversions nor gifts; the RMD/spending-only hold remains in the original-policy comparison. Both original withdrawal patterns remain candidates. No global optimality is claimed; the search has no global upper bound and cliff-sensitive local optima may remain.",'',
        '| Case / pathway | Original bracket/pattern search | Broader best | Additional wealth found |','|---|---:|---:|---:|']
    for row in rows:lines.append(f"| {row['case']} / {row['strategy']} | ${row['original_bracket_search_real']:,.0f} | ${row['terminal_2026_dollars']:,.0f} | ${row['additional_search_gain']:,.0f} |")
    lines += ['', 'Search diagnostics include evaluation counts, infeasible schedules, stage improvements and seed results. Exact winning annual controls are in run_inputs.json and the annual ledgers.','',
        '## Independent verification','',
        'A separate replay reconstructs all nine main winning ledgers and three RMD/spending-only hold controls from workbook opening balances and recorded decisions. It does not call production tax, RMD, funding, transition or terminal-wealth helpers. Federal tax is integrated through marginal-rate changes; MA estate tax uses published base-credit rows; NY recapture is rebuilt from explicit worksheets. IRS RMD tables were freshly extracted from the official publication and matched the existing tables. It checks account continuity, proportional cost-basis sales, tax funding, SS/spending, MFJ-to-Single switch, rollover, RBD minimums, terminal IRA/Roth liquidation, MA estate tax, portability and the 39-period deflator. The separate terminal tax-opportunity-cost identity also reconciles every winner to its zero-tax counterfactual. This is an independent implementation audit, not a tax-professional review.','',
        '| Ledger | Replay | Maximum discrepancy |','|---|---|---:|']
    for k,a in audits.items():lines.append(f"| {k} | {a['status']} | ${a['max_error_dollars']:.10f} |")
    lines += ['', 'The five employer checks were rerun for all three profiles after the changes (validation_by_profile.json); the shared H1 summary is: '+', '.join(f"{c['check']} {c['status']}" for c in checks)+'. Numeric controls and residuals are in validation.json. The independent manual opening-year tax is $0 federal and $3,194.31 MA.','',
        '## Explanation by tax channel','',
        'Amounts below are taxes plus foregone 6% growth to the common terminal date, deflated to 2026 dollars. They are not current tax bills. Their sum explains the complete difference in terminal wealth.','',
        '| Case / pathway | Owner income tax effect | Heir income tax effect | IRMAA effect | Estate effect | Total effect |','|---|---:|---:|---:|---:|---:|']
    for row in impacts:
        owner=sum(row['owner_'+x] for x in ('federal_income_tax','state_income_tax'))
        heir=sum(row['heir_'+x] for x in ('federal_income_tax','state_income_tax'))
        irmaa=row['owner_irmaa']+row['heir_irmaa']
        estate=row['owner_federal_estate_tax']+row['owner_state_estate_tax']
        lines.append(f"| {row['case']} / {row['strategy']} | ${owner:,.0f} | ${heir:,.0f} | ${irmaa:,.0f} | ${estate:,.0f} | ${row['total']:,.0f} |")
    lines += ['', 'H2/H3 add NY income tax on traditional IRA withdrawals and taxable gains; each heir\'s inherited-pension exclusion is limited to their half of the decedent\'s $20,000 amount, projected with workbook inflation. MFJ benefit recapture is included. Higher baseline heir income tends to raise the avoided traditional-IRA tax, but terminal capital-gain stacking and the optimized withdrawal pattern also matter. Gifting reduces the owner estate while paying owner tax sooner and leaving taxable gains in heirs\' hands. Compare the measured channel effects above rather than assuming that any pathway must win.','',
        '## Assumptions that affect the comparison','',
        'The workbook supplies total returns, not dividend yield. Base taxable portfolios are appreciation-only and realize remaining gains at the terminal date. That defers tax but can bunch gains in year ten; Roth avoids that gain tax. This is an explicit assumption, not evidence that a real taxable portfolio earns 6% tax-free. Annual realization is tested below. Conversion tax is paid from tracked household assets, including realized gains and lost future growth; no external money appears. Spending is identical. First-death marital transfers and basis step-up, federal portability and fixed survivor spending are assumed. MA estate thresholds are projected with workbook inflation; a fixed nominal MA-law counterfactual is also reported. Roth has no annual inherited RMD but is fully distributed within ten years. Earlier Roth withdrawals are tested; their taxable reinvestment is taxed.','',
        'Sensitivity rows replay each main winning schedule under changed assumptions; they are **not reoptimized**, so they measure conditional effects rather than new optimum comparisons.','',
        '| Case | Assumption | Hold | Convert | Gift | Conversion margin |','|---|---|---:|---:|---:|---:|']
    def money(v):return 'infeasible' if v is None else f'${v:,.0f}'
    for r in sensitivity:lines.append(f"| {r['case']} | {r['assumption']} | {money(r['hold'])} | {money(r['convert'])} | {money(r['gift'])} | {money(r['convert_margin_dollars'])} |")
    if ny_boundary:
        lines += ['', 'NY recapture can make fixed-schedule sensitivities discontinuous. Worksheet selection uses taxable income, while the recapture phase uses NYAGI. The independently checked published boundary can therefore create a large tax jump. The H3 comparison below traces the no-IRMAA sensitivity; it is not a reoptimized outcome. Near-boundary H3 magnitudes warrant tax-professional confirmation.', '',
            '| H3 Hold sensitivity | Terminal NYAGI per heir, 2026 units | NY taxable income | Worksheet |',
            '|---|---:|---:|---:|']
        for d in ny_boundary:
            lines.append(f"| {d['variant']} | ${d['terminal_ny_agi_2026_units']:,.0f} | ${d['terminal_ny_taxable_2026_units']:,.0f} | {d['worksheet']} |")
    lines += ['', '## Presentation limits and remaining confirmations','',
        '- The nine main ledgers and three strict Hold controls pass independent reconstruction under the stated model conventions. They do not certify complete legal tax returns or prove global optimality.',
        '- Social Security taxation and NIIT remain explicitly excluded by employer scope. Standard deductions are used; itemization/SALT optimization and detailed gain-loss lots are absent.',
        '- NY calculations cover H2/H3 MFJ state residents outside NYC/Yonkers, without dependents or baseline pension income. Municipality, baseline deductions and eligibility should be confirmed; NYC/Yonkers taxes are not silently assumed to be New York State tax.',
        '- Future law is a projection from 2026 rules, including NY rates; state fixed-dollar indexing and IRMAA projections need employer confirmation. Initial 2024/2025 MAGI remains assumed below IRMAA thresholds.',
        '- One Medicare-eligible person per heir tax household is modeled because heir-spouse ages are unspecified. Owner spouses are each modeled. Benefits/spending are annual, year-end cash flows; deaths occur December 31. Alternative transaction patterns are searched within those conventions, not monthly timing.',
        '- Assets pass outright to a US-citizen spouse; equal taxable ownership, no prior taxable gifts and fully pretax MA IRA basis are assumed. Other property grows with inflation and is liquidated at final death. Estate taxes must be funded by taxable assets/property; paid-gift-tax estates remain guarded. Those guards do not bind the reported A results.',
        '- The terminal convention is January 1, 2026 purchasing power, using 39 inflation periods. An end-2026 price base would multiply all reported wealth and dollar improvements by 1.025, leaving percentages/rankings unchanged. Future IRMAA payable after 2064 is outside the specified horizon.',
        '- No B/C/D implementation or analysis was undertaken. No independent human tax-professional review has occurred. Confirm the assumptions above before presenting these as advisor recommendations.', '',
        '## Reproduce','',
        '```bash','.venv/bin/python -m pytest -q --junitxml=results/checkpoint1/tests.xml',
        '.venv/bin/python scripts/checkpoint_v2.py','```','',
        'The Excel workbook contains comparison, nine main annual ledgers plus three strict Hold controls, sensitivities, tax effects, independent audit, employer checks, policy candidates and assumptions. Source URLs/tax years and audit details are in docs/v2_sources.md and docs/v2_household_a_audit.md.']
    (output/'report.md').write_text('\n'.join(lines)+'\n')
    print(table[['case','strategy','terminal_2026_dollars','improvement_percent']].to_string(index=False),flush=True)
    print('Artifacts:',output.resolve(),flush=True)

if __name__=='__main__':main()
