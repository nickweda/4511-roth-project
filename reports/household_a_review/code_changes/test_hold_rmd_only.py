from dataclasses import replace
import pytest
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_v2 import simulate, Policy, FundingError


def test_rmd_only_rejects_unfunded_spending_instead_of_extra_ira():
    s=load_workbook_scope(); h=s.households['A']; heir=s.heirs['H1']
    h=replace(h,taxable=0,basis=0,roth=0)
    unrestricted=simulate(h,heir)
    assert unrestricted.annual.iloc[0].withdrawal>0
    with pytest.raises(FundingError):
        simulate(h,heir,hold_rmd_only=True)


def test_rmd_only_rejects_elective_controls():
    s=load_workbook_scope();h=s.households['A']
    with pytest.raises(ValueError,match='without elective'):
        simulate(h,s.heirs['H1'],Policy(owner_distribution_amounts=(1.,)*29),hold_rmd_only=True)


@pytest.mark.parametrize('profile',['H1','H2','H3'])
def test_household_a_default_hold_needs_no_extra_ira(profile):
    s=load_workbook_scope();h=s.households['A'];heir=s.heirs[profile]
    normal=simulate(h,heir);strict=simulate(h,heir,hold_rmd_only=True)
    owner=strict.annual.query("phase == 'owner'")
    assert (owner.withdrawal-owner.required_distribution).abs().max()<.01
    assert strict.real==pytest.approx(normal.real,abs=.01)
