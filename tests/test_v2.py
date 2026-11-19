"""Employer's five required checks, plus tax and transition regression tests."""
from dataclasses import replace
import pytest
from rothopt.scope_v2 import load_workbook_scope
from rothopt.tax_v2 import Taxes, after_rbd, inherited_minimum
from rothopt.engine_v2 import simulate, Policy

@pytest.fixture
def sample():
    s=load_workbook_scope()
    return s.households['A'],s.heirs['H1']


def test_workbook_all_nine_sheets_and_twelve_cases():
    s=load_workbook_scope()
    assert len(s.sheets)==9 and len(s.cases)==12
    assert set(s.households)==set('ABCD') and set(s.heirs)=={'H1','H2','H3'}
    assert s.households['A'].people[1].birth==1963
    assert s.households['C'].people[0].ira==3000000
    assert s.heirs['H3'].income==750000


def test_check_1_household_a_independent_manual(sample):
    h,heirs=sample
    row=simulate(h,heirs).annual.iloc[0]
    # Independent 2026 calculation: neither spouse claims SS; both before RMD.
    # Growth: cash 1,272,000; basis 700,000. Sale S funds spending and MA tax.
    # S=160000+.05*(S*(572000/1272000)-9500).
    sale=(160000-.05*9500)/(1-.05*572000/1272000)
    gains=sale*572000/1272000
    # MFJ deduction = 32200 + 1650 (one age 65) + 6000 temporary.
    # 73,386.12 gains - 39,850 deduction = 33,536.12 taxable gains < 98,900.
    manual_federal=0.
    assert gains-39850 < 98900
    assert row.taxable_sales==pytest.approx(sale,abs=.00001)
    assert row.realized_gains==pytest.approx(gains,abs=.00001)
    assert row.state_income_tax==pytest.approx(sale-160000,abs=.00001)
    assert round(row.federal_income_tax)==manual_federal
    # Nonzero ordinary bracket slicing independently checks the same tax routine.
    assert Taxes().federal(150000,0,'mfj',[65,63],2026)==pytest.approx(
        24800*.10+76000*.12+(150000-39850-100800)*.22)


@pytest.mark.parametrize('pattern',['even','rmd_lump'])
def test_check_2_zero_tax_world(sample,pattern):
    h,heirs=sample
    results=[simulate(h,heirs,p,Taxes(mode='zero')) for p in (
        Policy(pattern=pattern),Policy('convert',pattern=pattern),
        Policy('gift',capped=True,pattern=pattern),Policy('gift',capped=False,fraction=.025,pattern=pattern))]
    assert max(r.nominal for r in results)-min(r.nominal for r in results)<.01
    # Output changes when return changes; this is a real transition simulation.
    assert results[0].nominal != simulate(h,heirs,tax=Taxes(mode='zero'),nominal_return=.05).nominal


def test_check_3_flat_tax_ira_funded(sample):
    h,heirs=sample
    # Owner dies BEFORE RMD age. No owner cash flows, taxable gain drag, estate
    # tax, IRMAA or early IRA distributions. Same nonzero return for all accounts.
    p=replace(h.people[0],death_age=65,ira=100000,ss=0)
    h=replace(h,people=(p,),status='single',roth=0,taxable=0,basis=0,other=0,spending=0)
    tax=Taxes(mode='flat',flat_rate=.25)
    hold=simulate(h,heirs,Policy(),tax,ira_tax_funding=True)
    convert=simulate(h,heirs,Policy('convert',bracket=.32),tax,ira_tax_funding=True)
    expected=100000*1.06**11*.75
    assert convert.annual.conversion.sum()>0
    assert hold.nominal==pytest.approx(expected,abs=.01)
    assert convert.nominal==pytest.approx(expected,abs=.01)
    assert abs(hold.nominal-convert.nominal)<.01


@pytest.mark.parametrize('death_age,annual_required',[(74,False),(76,True)])
def test_check_4_rbd_logic(sample,death_age,annual_required):
    h,heirs=sample
    # Cohort 1961: RMD-age year 2036, RBD April 1 2037.
    p=replace(h.people[0],death_age=death_age,ira=250000,ss=0)
    h=replace(h,people=(p,),status='single',roth=0,taxable=1000000,basis=1000000,spending=0)
    r=simulate(h,heirs,Policy(),Taxes(mode='zero'))
    inherited=r.annual[r.annual.phase=='heir']
    assert ((inherited.required_distribution.iloc[:9]>0).all() if annual_required
            else (inherited.required_distribution.iloc[:9]==0).all())
    assert inherited.iloc[-1].traditional==pytest.approx(0,abs=.01)
    assert after_rbd(p.birth,p.death_year)==annual_required


def test_rbd_exact_age_year_is_still_before_april_1():
    assert not after_rbd(1961,2036)
    assert after_rbd(1961,2037)
    assert inherited_minimum(100000,1961,2036,1991,2037)==0
    assert inherited_minimum(100000,1961,2037,1991,2038)>0


def test_check_5_independent_every_year_reconciliation(sample):
    h,heirs=sample
    for p in (Policy(),Policy('convert'),Policy('gift'),Policy('gift',capped=False,fraction=.025)):
        f=simulate(h,heirs,p).annual
        previous=None
        for row in f.itertuples():
            opening=(row.opening_traditional+row.opening_roth+row.opening_taxable+
                     row.opening_other+row.opening_heir_taxable)
            growth=(row.opening_traditional+row.opening_roth+row.opening_taxable+
                    row.opening_heir_taxable)*.06+row.opening_other*.025
            taxes=sum(getattr(row,k) for k in ('federal_income_tax','state_income_tax','irmaa',
                      'gift_tax','federal_estate_tax','state_estate_tax'))
            ending=row.traditional+row.roth+row.taxable+row.other+row.heir_taxable
            assert abs(opening+growth+row.social_security-row.spending-taxes-ending)<.01
            if row.phase=='owner':
                owner_opening=opening-row.opening_heir_taxable
                owner_growth=growth-row.opening_heir_taxable*.06
                owner_end=row.traditional+row.roth+row.taxable+row.other
                assert abs(owner_opening+owner_growth+row.social_security-row.spending-taxes-row.gift-owner_end)<.01
            if previous is not None: assert opening==pytest.approx(previous,abs=.01)
            previous=ending
        assert (f.reconciliation_residual.abs()<.01).all()


def test_spouse_timing_basis_and_real_dollars(sample):
    h,heirs=sample
    r=simulate(h,heirs)
    f=r.annual.set_index('year')
    assert f.loc[2049,'status']=='mfj' and f.loc[2050,'status']=='single'
    assert f.loc[2049,'spouse_rollover']>0
    assert f.loc[2030,'social_security']==pytest.approx(30000*1.025**4)
    assert f.loc[2031,'social_security']==pytest.approx(78000*1.025**5)
    assert f.loc[2050,'social_security']==pytest.approx(48000*1.025**24)
    assert f.loc[2054,'taxable_basis']==pytest.approx(f.loc[2054,'taxable'])
    assert f.loc[2054,'state_estate_tax']>0
    assert r.real==pytest.approx(r.nominal/1.025**39)
    assert f.index[-1]==2064


def test_irmaa_cliffs_and_lag(sample):
    t=Taxes()
    assert t.irmaa(218000,'mfj',2,2026)==0
    assert t.irmaa(218001,'mfj',2,2026)==pytest.approx(2*12*(81.2+14.5))
    assert t.irmaa(750000,'mfj',1,2026)==pytest.approx(12*(487+91))
    h,heirs=sample
    f=simulate(h,heirs,Policy('convert',bracket=.32)).annual.set_index('year')
    assert f.loc[2026,'irmaa']==0 and f.loc[2027,'irmaa']==0
    assert f.loc[2028,'irmaa']>0
    assert f.loc[2055,'irmaa']==0  # owner MAGI must not carry over to heirs


@pytest.mark.parametrize('estate,expected',[(2000000,0),(2100000,7200),(3000000,82400),(5000000,292000),(10000000,968000)])
def test_ma_estate_table(estate,expected):
    assert Taxes().ma_estate(estate,2026)==pytest.approx(expected)


def test_state_federal_and_senior_tax_boundaries():
    t=Taxes()
    assert t.state(100000,0,'mfj',[65,63],2026,'MA')==pytest.approx(4525)
    assert t.state(0,100000,'mfj',[65,63],2026,'MA')==pytest.approx(4525)
    assert t.state(5000000,0,'single',[50],2026,'FL')==0
    assert t.federal(0,39850+98900,'mfj',[65,63],2026)==0
    assert t.federal(0,39850+98900+1000,'mfj',[65,63],2026)==pytest.approx(150)
    assert t.deduction(150000,0,'mfj',[65,65],2026)==47500
    assert t.deduction(250000,0,'mfj',[65,65],2026)==35500
    assert t.deduction(0,0,'mfj',[65,65],2029)==pytest.approx(35500*1.025**3)


def test_unverified_states_are_rejected(sample):
    h,heirs=sample
    with pytest.raises(NotImplementedError): simulate(h,replace(heirs,state='NY'))
    with pytest.raises(NotImplementedError): simulate(replace(h,state='PA'),heirs)


@pytest.mark.parametrize('bracket,ceiling',[(.12,100800),(.22,211400),(.24,403550),(.32,512450)])
def test_conversion_fill_includes_sale_gain_senior_phaseout(sample,bracket,ceiling):
    h,heirs=sample
    row=simulate(h,heirs,Policy('convert',bracket=bracket)).annual.iloc[0]
    ordinary=row.conversion+row.withdrawal
    taxable=ordinary-Taxes().deduction(ordinary,row.realized_gains,'mfj',[65,63],2026)
    assert taxable==pytest.approx(ceiling,abs=.01)


def test_terminal_tax_opportunity_cost_reconciles_independently(sample):
    h,heirs=sample
    zero=simulate(h,heirs,tax=Taxes(mode='zero'))
    for policy in (Policy(),Policy('convert'),Policy('gift')):
        r=simulate(h,heirs,policy)
        taxes=r.annual[['federal_income_tax','state_income_tax','irmaa','gift_tax',
                        'federal_estate_tax','state_estate_tax']].sum(axis=1)
        lost_growth=sum(tax*1.06**(h.death_year+10-year)
                        for tax,year in zip(taxes,r.annual.year))
        assert r.nominal+lost_growth==pytest.approx(zero.nominal,abs=.01)


@pytest.mark.parametrize('key',['H1','H2','H3'])
def test_independent_a_replay_and_corruption_detection(sample,key):
    from rothopt.audit_household_a import audit
    h,_=sample;heirs=load_workbook_scope().heirs[key]
    r=simulate(h,heirs,Policy('convert',bracket=.12))
    result=audit(h,heirs,r.annual)
    assert result['status']=='PASS'
    assert result['reference_terminal_real']==pytest.approx(r.real,abs=.01)
    corrupt=r.annual.copy()
    corrupt.loc[4,'federal_income_tax']+=100
    assert audit(h,heirs,corrupt)['status']=='FAIL'


def test_ny_2026_mfj_manual_worksheets():
    t=Taxes()
    # Worksheet 2: 203,950 taxable, regular 8,391+.059*42,400;
    # full recapture 333+807 (AGI 220,000 > 211,550).
    expected=8391+.059*(203950-161550)+333+807
    assert t.state(220000,0,'mfj',[64],2026,'NY')==pytest.approx(expected)
    # Worksheet 3: 733,950 taxable, full recapture 1,140+3,071.
    assert t.state(750000,0,'mfj',[64],2026,'NY')==pytest.approx(17928+.0685*(733950-323200)+1140+3071)
    assert t.state(320000,0,'mfj',[64],2026,'NY',ny_exclusion=10000)-expected==pytest.approx(5310)
    base=t.state(750000,0,'mfj',[64],2026,'NY')
    assert t.state(850000,0,'mfj',[64],2026,'NY',ny_exclusion=10000)-base==pytest.approx(6165)
    assert t.state(220000*1.025,0,'mfj',[65],2027,'NY')==pytest.approx(expected*1.025)


def test_heir_premium_shortfall_realizes_gains_and_preserves_basis(sample):
    h,heirs=sample
    fractions=(1.,0.,0.,0.,0.,0.,0.,0.,0.)
    r=simulate(h,heirs,Policy(withdrawal_fractions=fractions))
    # A large first inherited withdrawal causes delayed premiums; sales needed
    # for any net funding shortfall must realize proportional capital gains.
    f=r.annual[r.annual.phase=='heir']
    shortfall=f[(f.taxable_sales>0)&(f.year<h.death_year+10)]
    assert not shortfall.empty
    assert (shortfall.realized_gains>0).all()
    from rothopt.audit_household_a import audit
    assert audit(h,heirs,r.annual)['status']=='PASS'


def test_explicit_zero_conversions_reproduce_hold_and_ira_funding_counts(sample):
    h,heirs=sample
    hold=simulate(h,heirs)
    c=simulate(h,heirs,Policy('convert',conversion_amounts=(0.,)*29))
    assert c.real==pytest.approx(hold.real,abs=.01)
    r=simulate(h,heirs,Policy('convert',conversion_amounts=(100000.,)*29),funding_order='ira_first')
    assert (r.annual.ending_family>0).all()
    assert r.annual.federal_income_tax.sum()>0
    assert r.real!=c.real


def test_roth_early_distribution_and_annual_gain_realization_are_funded(sample):
    h,heirs=sample
    policy=Policy('convert',bracket=.12)
    late=simulate(h,heirs,policy)
    early=simulate(h,heirs,replace(policy,roth_fractions=tuple(1/(10-i) for i in range(10))))
    assert late.real>=early.real-.01
    annual=simulate(h,heirs,Policy('gift',fraction=.025),taxable_realization='annual')
    assert annual.annual.lifetime_heir_federal_tax.sum()>0
    assert annual.annual.reconciliation_residual.abs().max()<.01


def test_elective_hold_distributions_are_taxed_retained_and_independently_replayed(sample):
    from rothopt.audit_household_a import audit
    h,heirs=sample
    p=Policy(owner_distribution_amounts=(50000.,)*29)
    normal=simulate(h,heirs,p)
    assert normal.annual.conversion.sum()==0 and normal.annual.gift.sum()==0
    assert normal.annual.iloc[0].withdrawal==pytest.approx(50000)
    assert audit(h,heirs,normal.annual)['status']=='PASS'
    # Moving IRA cash into owner taxable investments cannot create wealth.
    zero=simulate(h,heirs,p,Taxes(mode='zero'))
    baseline=simulate(h,heirs,tax=Taxes(mode='zero'))
    assert zero.real==pytest.approx(baseline.real,abs=.01)


def test_ira_first_does_not_withdraw_when_rmd_and_ss_cover_expenses(sample):
    h,heirs=sample
    h=replace(h,spending=0)
    r=simulate(h,heirs,funding_order='ira_first')
    assert r.annual.iloc[0].withdrawal==0
    assert (r.annual.traditional>=0).all()


def test_ny_high_income_recapture_worksheet_boundary_is_disclosed():
    # Published MFJ worksheet choice depends on taxable income; phase numerator
    # uses NYAGI. With a $16,050 deduction, crossing this boundary can jump tax.
    t=Taxes()
    agi=2155350+16050
    low=t.state(agi,0,'mfj',[73],2026,'NY')
    high=t.state(agi+1,0,'mfj',[73],2026,'NY')
    manual_low=17928+.0685*(2155350-323200)+1140+3071
    manual_high=143430+.0965+4211+60350*round((16051/50000),4)
    assert low==pytest.approx(manual_low)
    assert high==pytest.approx(manual_high)
    assert high-low>19000
