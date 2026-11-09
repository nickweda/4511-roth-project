"""Audit checks independent of the production affine-tax/account implementation."""
from dataclasses import replace
from pathlib import Path
import copy
import hashlib
import json
import numpy as np
import pandas as pd
import pytest
from rothopt.model import load_scenario, simulate, terminal_wealth
from rothopt.benchmarks import benchmark
from rothopt.optimize import optimize
from rothopt.tax import income_tax
from rothopt.validation import sliced_income_tax as sliced_tax, audit_ledger

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def inputs():
    return load_scenario(ROOT/'config/example.json')


def test_year_ten_liquidation_after_severe_loss(inputs):
    s,t,r = inputs
    s = replace(s,ira_return=[.05]*14+[-.99])
    f = benchmark(s,t,r)
    result = optimize(s,t,r,fixed_conversions=f.conversion[:5].tolist(),
                      fixed_owner_withdrawals=f.owner_withdrawal[:5].tolist(),
                      fixed_heir_withdrawals=f.heir_withdrawal[5:].tolist())
    assert result.wealth == pytest.approx(terminal_wealth(f),abs=.02)


@pytest.mark.parametrize('balance',[0,1e6,1e8,1e10,1e12])
def test_balance_scale_and_analytic_identity(inputs,balance):
    s,t,r = inputs
    s = replace(s,traditional=balance,ira_return=0,roth_return=0,cash_return_net=0,owner_income=0,heir_income=0)
    t = copy.deepcopy(t)
    t['rates']=[.25]
    for p in t['statuses'].values():
        p.update(thresholds=[],standard_deduction=0,aged_additional=0)
    result = optimize(s,t,r)
    assert result.wealth == pytest.approx(s.taxable_cash+s.roth+.75*balance,rel=0,abs=.02)


@pytest.mark.parametrize('status',['single','mfj'])
@pytest.mark.parametrize('age',[40,65,80])
def test_independent_progressive_tax_reference(inputs,status,age):
    _,t,_ = inputs
    rng = np.random.default_rng(4511)
    p=t['statuses'][status]
    for year,indexing in [(2026,0),(2035,0),(2044,.025)]:
        factor=(1+indexing)**(year-2026)
        deduction=(p['standard_deduction']+(p['aged_additional'] if age>=65 else 0))*factor
        points=list(rng.uniform(0,2e6,25))
        points += [max(0,x*factor+deduction+eps) for x in [0,*p['thresholds']] for eps in [-.01,0,.01]]
        for gross in points:
            assert income_tax(gross,t,status,age,year,indexing) == pytest.approx(sliced_tax(gross,t,status,age,year,indexing),rel=0,abs=1e-7)


@pytest.mark.parametrize('which,bad',[('single',0),('single',-2),('single',float('nan')),('uniform',float('inf'))])
def test_reject_corrupted_rmd_table(inputs,which,bad):
    s,t,r=inputs
    r=copy.deepcopy(r)
    r[which]['49' if which=='single' else '74']=bad
    with pytest.raises(ValueError,match='divisor'):
        optimize(s,t,r)


def test_terminal_wealth_rejects_unliquidated_ira(inputs):
    f=benchmark(*inputs)
    f.loc[f.index[-1],'traditional']=10000
    with pytest.raises(ValueError,match='traditional'):
        terminal_wealth(f)


def test_terminal_wealth_rejects_nonfinite_assets(inputs):
    f=benchmark(*inputs)
    f.loc[f.index[-1],'taxable_cash']=float('nan')
    with pytest.raises(ValueError,match='finite'):
        terminal_wealth(f)


def test_registry_and_summary_reconcile():
    p=ROOT/'data/Columbia_Roth_Project_Model_Variables.xlsx'
    sheets=pd.read_excel(p,sheet_name=None)
    registry=json.loads((ROOT/'data/variable_registry.json').read_text())
    assert registry['sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
    variables=sheets['Variables']
    for _,row in sheets['Summary'].iloc[:-1].iterrows():
        selected=variables[variables.Module==row.Module]
        assert len(selected)==row['# Variables']
        for priority in ('Core','Phase 2','Optional'):
            assert (selected.Priority==priority).sum()==row[priority]


@pytest.mark.parametrize('owner_income,heir_income',[(0,0),(60000,30000),(60000,60000),(60000,180000),(400000,30000),(0,1000000)])
def test_independent_ledger_and_benchmark_equivalence(inputs,owner_income,heir_income):
    s,t,r=inputs
    s=replace(s,owner_income=owner_income,heir_income=heir_income)
    result=optimize(s,t,r)
    evidence=audit_ledger(s,t,r,result.annual)
    assert abs(evidence['reference_terminal_wealth']-result.wealth)<.02
    for policy in ('no_conversion','bracket_fill','equal_conversion'):
        for inherited in ('rmd_then_final','level_fraction'):
            f=benchmark(s,t,r,policy,inherited)
            ref=audit_ledger(s,t,r,f)
            assert terminal_wealth(f)==pytest.approx(ref['reference_terminal_wealth'],rel=0,abs=.02)
            assert result.wealth >= terminal_wealth(f)-.02
            # Same decisions must have identical wealth through the LP and simulator.
            fixed=optimize(s,t,r,fixed_conversions=f.conversion[:s.owner_years].tolist(),
                           fixed_owner_withdrawals=f.owner_withdrawal[:s.owner_years].tolist(),
                           fixed_heir_withdrawals=f.heir_withdrawal[s.owner_years:].tolist())
            assert fixed.wealth==pytest.approx(terminal_wealth(f),rel=0,abs=.02)


@pytest.mark.parametrize('method',['highs','highs-ds','highs-ipm'])
@pytest.mark.parametrize('presolve',[True,False])
def test_alternative_lp_algorithms_and_optimality_certificate(inputs,method,presolve):
    s,t,r=inputs
    a=optimize(s,t,r,method=method,presolve=presolve)
    assert a.wealth==pytest.approx(3054393.59605974,rel=0,abs=.02)
    assert a.diagnostics['primal_dual_gap_dollars']<.05
    assert a.diagnostics['stationarity_residual']<1e-7
    assert a.diagnostics['max_bound_violation_dollars']<.02
    audit_ledger(s,t,r,a.annual)


def test_before_rbd_is_explicitly_rejected(inputs):
    s,t,r=inputs
    s=replace(s,owner_birth_year=1965,heir_birth_year=1995,death_year=2034)
    with pytest.raises(ValueError,match='RMD age'):
        optimize(s,t,r)
    with pytest.raises(ValueError,match='RMD age'):
        benchmark(s,t,r)
    with pytest.raises(ValueError,match='RMD age'):
        simulate(s,t,r,[0]*5,[0]*5,[0]*10)


def test_reject_insufficient_final_distribution_and_year_one_rmd(inputs):
    s,t,r=inputs
    f=benchmark(s,t,r)
    c=f.conversion[:5].tolist(); d=f.owner_withdrawal[:5].tolist(); w=f.heir_withdrawal[5:].tolist()
    bad=w.copy(); bad[-1]-=100
    with pytest.raises(ValueError,match='RMD'):
        simulate(s,t,r,c,d,bad)
    bad=w.copy(); bad[0]=0
    with pytest.raises(ValueError,match='RMD'):
        simulate(s,t,r,c,d,bad)


def test_large_conversion_needs_real_tax_cash(inputs):
    s,t,r=inputs
    s=replace(s,death_year=s.start_year,ira_return=0,roth_return=0,cash_return_net=0,taxable_cash=1e6)
    d=s.traditional/25.5
    c=s.traditional-d
    result=optimize(s,t,r,fixed_conversions=[c],fixed_owner_withdrawals=[d])
    assert result.annual.iloc[0].traditional==pytest.approx(0,abs=.02)
    assert result.annual.iloc[0].roth==pytest.approx(s.roth+c,abs=.02)
    assert result.annual.iloc[0].taxable_cash==pytest.approx(s.taxable_cash+d-result.annual.iloc[0].incremental_tax)
    with pytest.raises(RuntimeError,match='Optimization failed'):
        optimize(replace(s,taxable_cash=0),t,r,fixed_conversions=[c],fixed_owner_withdrawals=[d])


def test_variable_returns_and_account_conservation(inputs):
    s,t,r=inputs
    rng=np.random.default_rng(4511)
    s=replace(s,ira_return=rng.uniform(-.15,.15,15).tolist(),roth_return=rng.uniform(-.1,.2,15).tolist(),
              cash_return_net=rng.uniform(0,.03,15).tolist(),owner_income=[0,20000,100000,0,40000],
              heir_income=[200000,0,0,60000,90000,200000,0,70000,0,100000],bracket_indexing=.025)
    result=optimize(s,t,r)
    audit_ledger(s,t,r,result.annual)
    wrong=result.annual.copy()
    wrong.loc[0,'roth']+=1
    with pytest.raises(ValueError,match='audit failed'):
        audit_ledger(s,t,r,wrong)


def test_empty_accounts_and_terminal_date_guards(inputs):
    s,t,r=inputs
    zero=replace(s,traditional=0,roth=0,taxable_cash=0)
    assert optimize(zero,t,r).wealth==pytest.approx(0)
    f=benchmark(s,t,r)
    with pytest.raises(ValueError,match='terminal evaluation'):
        terminal_wealth(f.iloc[:-1])
    with pytest.raises(ValueError,match='calendar'):
        audit_ledger(s,t,r,f.iloc[:-1])


@pytest.mark.parametrize('field',['start_year','death_year','first_roth_year'])
def test_fractional_calendar_year_rejected(inputs,field):
    s,t,r=inputs
    with pytest.raises(ValueError,match='integer calendar'):
        replace(s,**{field:2030.5}).validate(t,r)


def test_all_rmd_table_entries_match_independent_irs_extract(inputs):
    _,_,rules=inputs
    reference=json.loads((ROOT/'tests/fixtures/rmd_reference_2025.json').read_text())
    assert len(reference['single'])==121
    assert len(reference['uniform'])==49
    assert rules['single']==reference['single']
    assert rules['uniform']==reference['uniform']


@pytest.mark.parametrize('k',range(9))
def test_each_inherited_year_one_through_nine_is_required(inputs,k):
    s,t,r=inputs
    f=benchmark(s,t,r)
    w=f.heir_withdrawal[s.owner_years:].tolist()
    w[k]-=100
    with pytest.raises(ValueError,match='RMD'):
        simulate(s,t,r,f.conversion[:5],f.owner_withdrawal[:5],w)


def test_nonfinite_tax_projection_fails_explicitly(inputs):
    s,t,r=inputs
    with pytest.raises(ValueError,match='tax projection'):
        optimize(replace(s,bracket_indexing=1e100),t,r)


def test_exhaustive_grid_all_ten_inherited_years_and_owner_choices(inputs):
    from itertools import product
    s,t,r=inputs
    s=replace(s,death_year=s.start_year,traditional=1000,roth=100,taxable_cash=500,
              ira_return=0,roth_return=0,cash_return_net=0,owner_income=0,heir_income=0)
    t=copy.deepcopy(t)
    t['rates']=[.25]
    for p in t['statuses'].values():
        p.update(thresholds=[],standard_deduction=0,aged_additional=0)
    # Complete finite policy grid: owner distribution/conversion at 3 fractions each;
    # all 2^9 RMD-or-full choices, followed by mandatory year-ten liquidation.
    # Wealth and taxes are computed from scalar arithmetic, without production simulation/tax helpers.
    best=-np.inf
    count=0
    for d_fraction,c_fraction in product((0,.5,1),repeat=2):
        minimum=1000/25.5
        d=minimum+d_fraction*(1000-minimum)
        c=c_fraction*(1000-d)
        for choices in product((0,1),repeat=9):
            T=1000-d-c; C=500+d-.25*(d+c); R=100+c
            for k,fraction in enumerate(choices,1):
                minimum=T/(41-(k-1)) # heir age 45 in first inherited year
                w=minimum+fraction*(T-minimum)
                T-=w; C+=.75*w
            C+=.75*T+R
            best=max(best,C); count+=1
    assert count==4608
    assert best==pytest.approx(1350)
    assert optimize(s,t,r).wealth==pytest.approx(best,rel=0,abs=.02)


def test_csv_ledger_keeps_terminal_date_requirement(inputs):
    from io import StringIO
    s,t,r=inputs
    s=replace(s,traditional=0)
    f=benchmark(s,t,r)
    restored=pd.read_csv(StringIO(f.to_csv(index=False)))
    assert terminal_wealth(restored)==pytest.approx(terminal_wealth(f),abs=.02)
    with pytest.raises(ValueError,match='terminal evaluation'):
        terminal_wealth(restored.iloc[:-1])
