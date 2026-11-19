"""Five employer checks with numeric diagnostics, using production transitions."""
from dataclasses import replace
from .engine_v2 import simulate, Policy
from .tax_v2 import Taxes


def validate_checkpoint(h, heirs):
    checks=[]
    def record(number, name, passed, **details):
        checks.append(dict(check=number,name=name,status='PASS' if passed else 'FAIL',**details))
    # Independent algebra, no call to production tax helpers for expected result.
    row=simulate(h,heirs).annual.iloc[0]
    sale=(160000-.05*9500)/(1-.05*572000/1272000)
    gains=sale*572000/1272000
    expected_federal=0.  # 73,386.12 - 39,850 = 33,536.12 < 98,900 CG threshold
    record(1,'Household A 2026 hand calculation',
        round(row.federal_income_tax)==expected_federal and abs(row.taxable_sales-sale)<.01,
        federal_actual=float(row.federal_income_tax),federal_manual=expected_federal,
        manual_sale=sale,manual_realized_gains=gains,
        manual_taxable_gains=max(0.,gains-39850),zero_rate_gains_ceiling=98900,
        state_actual=float(row.state_income_tax),state_manual=sale-160000)
    zero=[]
    for pattern in ('even','rmd_lump'):
        for p in (Policy(pattern=pattern),Policy('convert',pattern=pattern),
                  Policy('gift',pattern=pattern),Policy('gift',capped=False,fraction=.025,pattern=pattern)):
            r=simulate(h,heirs,p,Taxes(mode='zero'))
            zero.append(dict(policy=p.label,nominal=r.nominal))
    spread=max(x['nominal'] for x in zero)-min(x['nominal'] for x in zero)
    record(2,'Zero-tax equivalence',spread<.01,max_difference_dollars=spread,results=zero,
           controls='All income/capital-gain/estate/gift/IRMAA taxes zero; identical 6% account returns; same spending; feasible gift schedules; no transaction costs.')
    p=replace(h.people[0],death_age=65,ira=100000,ss=0)
    flat_h=replace(h,people=(p,),status='single',roth=0,taxable=0,basis=0,other=0,spending=0)
    flat=Taxes(mode='flat',flat_rate=.25)
    hold=simulate(flat_h,heirs,Policy(),flat,ira_tax_funding=True)
    cv=simulate(flat_h,heirs,Policy('convert',bracket=.32),flat,ira_tax_funding=True)
    expected=100000*1.06**11*.75
    record(3,'Flat-tax equivalence',max(abs(cv.nominal-expected),abs(hold.nominal-expected))<.01,
           hold=hold.nominal,convert=cv.nominal,independent_formula=expected,
           gross_conversion=float(cv.annual.conversion.sum()),
           controls='25% owner/heir tax; conversion withholding from gross IRA; no spending, SS, RMDs, estate, gift, gains tax or IRMAA; death before RBD; 6% common return. Flat validation taxes ordinary income only; gains are zero in this experiment.')
    rbd=[]
    for death_age,required in ((74,False),(75,False),(76,True)):
        p=replace(h.people[0],death_age=death_age,ira=250000,ss=0)
        fixture=replace(h,people=(p,),status='single',roth=0,taxable=1000000,basis=1000000,spending=0)
        r=simulate(fixture,heirs,Policy(),Taxes(mode='zero'))
        f=r.annual[r.annual.phase=='heir']
        minimums=f.required_distribution.iloc[:9].tolist()
        passed=(all(x>0 for x in minimums) if required else all(x==0 for x in minimums)) and abs(f.iloc[-1].traditional)<.01
        rbd.append(dict(death_age=death_age,death_year=p.death_year,after_rbd=required,
            years_1_to_9_required=minimums,terminal_ira=float(f.iloc[-1].traditional),passed=bool(passed)))
    record(4,'Required beginning date and ten-year liquidation',all(x['passed'] for x in rbd),results=rbd)
    maximum=continuity=owner_max=0.
    count=0
    for policy in (Policy(),Policy('convert'),Policy('gift'),Policy('gift',capped=False,fraction=.025)):
        f=simulate(h,heirs,policy).annual
        previous=None
        for row in f.itertuples():
            opening=sum(getattr(row,k) for k in ('opening_traditional','opening_roth',
                'opening_taxable','opening_other','opening_heir_taxable'))
            growth=(row.opening_traditional+row.opening_roth+row.opening_taxable+row.opening_heir_taxable)*.06+row.opening_other*.025
            taxes=sum(getattr(row,k) for k in ('federal_income_tax','state_income_tax','irmaa','gift_tax','federal_estate_tax','state_estate_tax'))
            ending=sum(getattr(row,k) for k in ('traditional','roth','taxable','other','heir_taxable'))
            residual=opening+growth+row.social_security-row.spending-taxes-ending
            maximum=max(maximum,abs(residual))
            if row.phase=='owner':
                residual=(opening-row.opening_heir_taxable+growth-row.opening_heir_taxable*.06+
                    row.social_security-row.spending-taxes-row.gift-(ending-row.heir_taxable))
                owner_max=max(owner_max,abs(residual))
            if previous is not None: continuity=max(continuity,abs(opening-previous))
            previous=ending
            count+=1
    record(5,'Independent annual balance reconciliation',max(maximum,continuity,owner_max)<.01,
           ledger_years=count,max_family_residual=maximum,max_owner_residual=owner_max,
           max_continuity_error=continuity,tolerance_dollars=.01)
    return checks
