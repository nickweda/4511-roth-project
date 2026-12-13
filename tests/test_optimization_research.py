from dataclasses import replace
import importlib.util
from pathlib import Path
import pytest
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_extended import simulate,Policy
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('research',ROOT/'scripts/overnight_research.py');research=importlib.util.module_from_spec(spec);spec.loader.exec_module(research)

def test_new_fraction_controls_and_default_age_guard():
 s=load_workbook_scope();h=s.households['A'];e=s.heirs['H1'];n=h.death_year-2026+1
 hold=simulate(h,e,hold_rmd_only=True)
 for p in [Policy('convert',conversion_fractions=(0.,)*n),Policy('gift',gift_fractions=(0.,)*n)]:
  assert simulate(h,e,p).real==pytest.approx(hold.real,abs=.01)
 with pytest.raises(ValueError):simulate(h,replace(e,age_gap=20))
 result=simulate(h,replace(e,age_gap=20),allow_age_gap=True)
 assert result.annual.reconciliation_residual.abs().max()<.02

def test_invalid_fraction_schedule_rejected():
 s=load_workbook_scope();h=s.households['A'];e=s.heirs['H1']
 with pytest.raises(ValueError):simulate(h,e,Policy('gift',gift_fractions=(2.,)*29))
 with pytest.raises(ValueError):simulate(h,e,Policy(conversion_fractions=(0.,)*29))

@pytest.mark.parametrize('method',['coordinate_pattern','sobol_local','differential_evolution'])
def test_search_budget_feasibility_and_reproducibility(method):
 s=load_workbook_scope();h=s.households['A'];e=s.heirs['H1'];p=Policy()
 a,x=research.optimize(h,e,p,method,321,40);b,y=research.optimize(h,e,p,method,321,40)
 assert x['evaluations']==40 and y['evaluations']==40
 assert x['best']>=x['initial'] and x['best']==y['best']
 assert a==b
 r=simulate(h,e,a,hold_rmd_only=True)
 assert (r.annual.query("phase=='owner'").withdrawal-r.annual.query("phase=='owner'").required_distribution).abs().max()<.01

def test_lp_surrogate_primal_dual_certificate():
 s=load_workbook_scope();c=research.certificate(s.households['A'],s.heirs['H1'])
 assert c['status']==0 and c['absolute_primal_dual_gap']<.01
 assert c['max_equality_error']<.01 and c['max_inequality_violation']<.01
 assert 'NOT bound' in c['scope']
