from dataclasses import replace
from pathlib import Path
import copy
import json
import numpy as np
import pytest
from rothopt.model import load_scenario, simulate, inherited_divisor, terminal_wealth
from rothopt.tax import income_tax, incremental_tax, bracket_room
from rothopt.optimize import optimize
from rothopt.benchmarks import benchmark

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def inputs():
    return load_scenario(ROOT/'config/example.json')

@pytest.mark.parametrize('taxable,expected', [(0,0),(12400,1240),(50400,5800),(105700,17966),(201775,41024),(256225,58448),(640600,192979.25),(740600,229979.25)])
def test_published_single_tax_table(inputs, taxable, expected):
    _, t, _ = inputs
    assert income_tax(taxable+16100, t) == pytest.approx(expected)


def test_deduction_and_incremental_tax(inputs):
    _, t, _ = inputs
    assert income_tax(18150, t, age=74) == 0
    assert incremental_tax(60000, 1000, t, 'single', 74, 2026) == pytest.approx(120)
    assert bracket_room(60000, t, 'single', 74, 2026) == pytest.approx(8550)
    # Indexing changes deductions and boundaries together.
    assert income_tax(18150*1.1, t, age=74, year=2027, indexing=.1) == pytest.approx(0)


def test_registry_preserves_workbook():
    import pandas as pd
    original = pd.read_excel(ROOT/'data/Columbia_Roth_Project_Model_Variables.xlsx', sheet_name='Variables').fillna('')
    registry = json.loads((ROOT/'data/variable_registry.json').read_text())
    assert len(registry['variables']) == 90
    assert registry['variables'] == json.loads(original.to_json(orient='records'))
    assert registry['priority_counts'] == {'Core':67,'Phase 2':12,'Optional':11}


def test_rmd_and_death_year(inputs):
    s,t,r = inputs
    f = benchmark(s,t,r)
    assert f.iloc[0].owner_withdrawal == pytest.approx(s.traditional/25.5)
    assert f[f.year == s.death_year].iloc[0].phase == 'owner'
    heir = f[f.phase=='heir']
    assert heir.year.tolist() == list(range(s.death_year+1, s.death_year+11))
    assert inherited_divisor(s,r,1) == 37.1  # heir age 49 in 2035
    assert inherited_divisor(s,r,2) == 36.1
    assert np.allclose(heir.iloc[:9].heir_withdrawal, heir.iloc[:9].required_distribution)
    assert abs(f.iloc[-1].traditional) < .01
    assert f.iloc[-1].roth == 0
    assert f.iloc[-1].roth_distribution > 0


def test_global_optimum_beats_heuristics_and_replays(inputs):
    s,t,r = inputs
    result = optimize(s,t,r)
    assert result.diagnostics['success']
    assert result.diagnostics['max_constraint_violation_dollars'] < .02
    for policy in ('no_conversion','bracket_fill','equal_conversion'):
        assert result.wealth >= terminal_wealth(benchmark(s,t,r,policy))-.02
    f = result.annual
    replay = simulate(s,t,r,f.conversion[:s.owner_years], f.owner_withdrawal[:s.owner_years], f.heir_withdrawal[s.owner_years:])
    assert terminal_wealth(replay) == pytest.approx(result.wealth)


def test_no_outside_tax_money(inputs):
    s,t,r = inputs
    s = replace(s, taxable_cash=0)
    result = optimize(s,t,r)
    f = result.annual
    assert f.taxable_cash.min() >= -.02
    # In year 1 every dollar of incremental tax must be funded from cash distributions.
    assert f.iloc[0].incremental_tax <= f.iloc[0].owner_withdrawal + .02
    with pytest.raises(ValueError, match='Negative funded'):
        simulate(s,t,r,[1000000]+[0]*4,[s.traditional/25.5]+[0]*4,[0]*10)


def test_independent_flat_tax_identity(inputs):
    s,t,r = inputs
    s = replace(s, ira_return=0, roth_return=0, cash_return_net=0, owner_income=0, heir_income=0)
    t = copy.deepcopy(t)
    t['rates'] = [.25]
    for p in t['statuses'].values():
        p.update(thresholds=[],standard_deduction=0,aged_additional=0)
    expected = s.taxable_cash+s.roth+.75*s.traditional
    assert optimize(s,t,r).wealth == pytest.approx(expected,abs=.02)
    assert terminal_wealth(benchmark(s,t,r)) == pytest.approx(expected)


def test_small_exhaustive_joint_case(inputs):
    s,t,r = inputs
    # One owner year and progressive tax; enumerate conversions and year 9/10 withdrawals.
    s = replace(s, death_year=s.start_year, traditional=1000, roth=0, taxable_cash=500,
                owner_income=0, heir_income=100, ira_return=0, roth_return=0, cash_return_net=0)
    t = copy.deepcopy(t)
    t['rates'] = [.1,.4]
    for p in t['statuses'].values():
        p.update(thresholds=[300], standard_deduction=0, aged_additional=0)
    d = s.traditional/25.5
    best = -np.inf
    # First eight heir withdrawals follow annual RMDs for each conversion choice.
    for c in np.linspace(0, s.traditional-d, 21):
        T = s.traditional-d-c
        ws = []
        for k in range(1,9):
            w = T/inherited_divisor(s,r,k); ws.append(w); T -= w
        low = T/inherited_divisor(s,r,9)
        local = optimize(s,t,r,fixed_conversions=[c],fixed_owner_withdrawals=[d])
        for w9 in np.linspace(low,T,21):
            f = simulate(s,t,r,[c],[d],ws+[w9,T-w9])
            best = max(best,terminal_wealth(f))
            assert local.wealth >= terminal_wealth(f)-.02
    result = optimize(s,t,r)
    assert result.wealth >= best-.02
    # Every incremental dollar costs at least 10%; smoothing achieves this bound.
    assert result.wealth == pytest.approx(500+.9*1000,abs=.02)


@pytest.mark.parametrize('changes', [dict(start_year=2026),dict(heir_birth_year=1960),dict(first_roth_year=2030),dict(taxable_cash=-1),dict(owner_income=[1]),dict(ira_return=-1),dict(owner_status='mfj')])
def test_reject_unsupported_or_invalid(inputs,changes):
    s,t,r = inputs
    with pytest.raises(ValueError):
        replace(s,**changes).validate(t,r)


def test_reject_infeasible_rmd_and_solver_failure(inputs):
    s,t,r = inputs
    with pytest.raises(RuntimeError, match='Optimization failed'):
        optimize(s,t,r,fixed_conversions=[s.traditional]*s.owner_years)
    f = benchmark(s,t,r)
    with pytest.raises(ValueError,match='RMD'):
        simulate(s,t,r,[0]*5,[0]*5,f.heir_withdrawal[5:])


def test_income_and_return_paths(inputs):
    s,t,r = inputs
    s = replace(s,owner_income=[60000]*5,heir_income=[180000]*10,
                ira_return=[.05]*15,roth_return=[.05]*15,cash_return_net=[.035]*15)
    assert optimize(s,t,r).wealth == pytest.approx(optimize(*inputs).wealth)


def test_policy_guards_and_later_rmd_cohort(inputs):
    s,t,r = inputs
    with pytest.raises(ValueError,match='unverified'):
        replace(s,owner_birth_year=1959,start_year=2034).validate(t,r)
    later = replace(s,start_year=2036,death_year=2040,owner_birth_year=1960)
    assert optimize(later,t,r).wealth > 0
    bad = copy.deepcopy(t)
    bad['rates'][1] = .05
    with pytest.raises(ValueError,match='nondecreasing'):
        optimize(s,bad,r)


def test_zero_ira_and_roth_growth_timing(inputs):
    s,t,r = inputs
    s = replace(s,traditional=0)
    result = optimize(s,t,r)
    expected = s.roth*1.05**15 + s.taxable_cash*1.035**15
    assert result.wealth == pytest.approx(expected)
    assert result.annual.iloc[0].roth == pytest.approx(s.roth*1.05)
