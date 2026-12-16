from dataclasses import replace
import pytest
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_extended import simulate,Policy,FundingError
from rothopt.tax_extended import ExtendedTaxes

@pytest.mark.parametrize('household',list('ABCD'))
@pytest.mark.parametrize('profile',['H1','H2','H3'])
def test_all_households_rmd_only_conservation(household,profile):
 s=load_workbook_scope();h=s.households[household];e=s.heirs[profile]
 r=simulate(h,e,hold_rmd_only=True);f=r.annual;o=f[f.phase=='owner']
 assert (o.withdrawal-o.required_distribution).abs().max()<.01
 assert f.reconciliation_residual.abs().max()<.02
 assert f.iloc[-1].traditional==pytest.approx(0,abs=.01)
 assert f.iloc[-1].roth==pytest.approx(0,abs=.01)
 if household=='B':assert f.ird_deduction.sum()>0
 if household=='C':assert o.state_estate_tax.sum()>0
 if household=='D':assert o.iloc[-1].status=='single'

@pytest.mark.parametrize('key',list('ABCD'))
def test_zero_tax_strategy_equivalence(key):
 s=load_workbook_scope();h=s.households[key];e=s.heirs['H1'];t=ExtendedTaxes(mode='zero')
 results=[simulate(h,e,p,t).real for p in [Policy(),Policy('convert'),Policy('gift',fraction=.025)]]
 assert max(results)-min(results)<.01

def test_pa_retirement_exclusion_and_gains():
 t=ExtendedTaxes()
 assert t.state(1000000,10000,'single',[74],2026,'PA')==pytest.approx(307)
 assert t.estate(1000000,0,0,0,2026,'PA')==(0.,45000.)

def test_ny_single_published_schedule_and_recapture():
 t=ExtendedTaxes()
 assert t.state(50000,0,'single',[72],2026,'NY')==pytest.approx(586+(42000-13900)*.054)
 assert t.state(300000,0,'single',[72],2026,'NY')==pytest.approx(12141+(292000-215400)*.0685+567+2047)
 assert t.state(50000,0,'single',[72],2026,'NY',ny_exclusion=20000)<t.state(50000,0,'single',[72],2026,'NY')

def test_ny_estate_cliff_and_published_credit_example():
 t=ExtendedTaxes()
 assert t.ny_estate(7350000,2026)==0
 assert t.ny_estate(7717501,2026)>700000
 # ET-706-I: estate 7,544,036 -> credit base 3,469,935 -> credit 226,314 rounded.
 credit=190800+(3469935-3100000)*.096
 assert credit==pytest.approx(226313.76)
 assert t.ny_estate(7544036,2026)==pytest.approx(650800+(7544036-7100000)*.136-credit)

def test_b_ird_not_added_to_standard_deduction_and_reduces_tax():
 t=ExtendedTaxes();with_ird=replace(t,ird_itemized=100000)
 assert with_ird.deduction(300000,0,'single',[60],2026)==pytest.approx(100000)
 s=load_workbook_scope();h=s.households['B'];e=s.heirs['H3']
 base=simulate(h,e);no=simulate(h,e,use_ird=False)
 assert base.real>no.real
 assert base.annual.ird_deduction.sum()<=base.annual.federal_estate_tax.sum()+.01

@pytest.mark.parametrize('p',[Policy(),Policy('convert'),Policy('gift',fraction=.025)])
def test_a_extension_does_not_change_same_policy(p):
 from rothopt.engine_v2 import simulate as original
 s=load_workbook_scope();h=s.households['A'];e=s.heirs['H1']
 assert simulate(h,e,p).real==pytest.approx(original(h,e,p).real,abs=.01)
