"""Isolated twelve-case baseline extension; V2 remains unchanged."""
from dataclasses import dataclass, replace
import math
import pandas as pd
from scipy.optimize import brentq
from .tax_v2 import FEDERAL, RMD, rmd_age, inherited_minimum
from .tax_extended import ExtendedTaxes as Taxes

class FundingError(ValueError):
    pass

@dataclass(frozen=True)
class Policy:
    strategy: str = 'hold'
    bracket: float = .22
    capped: bool = True
    fraction: float = .1
    pattern: str = 'rmd_lump'
    targets: tuple | None = None  # annual bracket choice; zero means no conversion

    owner_distribution_amounts: tuple | None = None  # optional extra IRA cash distributions, real 2026 dollars
    conversion_amounts: tuple | None = None  # annual real (2026-dollar) gross conversions
    withdrawal_fractions: tuple | None = None  # 9 fractions of available inherited IRA
    roth_fractions: tuple | None = None  # 10 fractions, terminal balance always cleared

    gift_fractions: tuple | None = None  # annual fractions of post-RMD IRA
    conversion_fractions: tuple | None = None  # annual fractions of post-RMD IRA

    @property
    def label(self):
        if self.strategy=='hold':
            return f'hold_{self.pattern}'+('_custom' if self.withdrawal_fractions else '')+('_elective_distributions' if self.owner_distribution_amounts else '')
        suffix = f'{self.bracket:.0%}' if self.strategy=='convert' else f'{"capped" if self.capped else "uncapped"}_{self.fraction:.1%}'
        return f'{self.strategy}_{suffix}_{self.pattern}'+('_annual_search' if self.targets else '')+('_custom' if self.conversion_amounts or self.withdrawal_fractions else '')

@dataclass
class Result:
    policy: Policy
    annual: pd.DataFrame
    nominal: float
    real: float


def _settle(tax, year, state, status, ages, ira, cash, basis, ordinary, cash_income,
            expenses, roth, dedicated_tax=0., funding_order='taxable_first', ny_exclusion_fn=None):
    """Fund spending/taxes by proportional-basis sales, then IRA, then Roth.

    Solve both sale/tax and withdrawal/tax circularities; no outside borrowing.
    dedicated_tax is withholding out of a gross conversion in the flat-tax test.
    """
    gain_ratio = max(0.,1-basis/cash) if cash else 0.
    def evaluate(extra, sale):
        gains = sale*gain_ratio
        federal,state_tax = tax.income(ordinary+extra,gains,status,ages,year,state,ny_exclusion=ny_exclusion_fn(extra) if ny_exclusion_fn else 0.)
        balance = cash_income+dedicated_tax+extra+sale-expenses-federal-state_tax
        return balance,federal,state_tax,gains
    extra = 0.
    if funding_order=='ira_first':
        if evaluate(0,0)[0]>=0:
            extra=0.
        elif evaluate(ira,0)[0]>=0:
            extra=brentq(lambda x:evaluate(x,0)[0],0.,ira,xtol=1e-7)
        else: extra=ira
    elif evaluate(0,cash)[0] < 0:
        if evaluate(ira,cash)[0] >= 0:
            extra=brentq(lambda x:evaluate(x,cash)[0],0.,ira,xtol=1e-7)
        else:
            extra=ira
    if evaluate(extra,0)[0] >= 0:
        sale=0.
    elif evaluate(extra,cash)[0] < 0:
        sale=cash
    else:
        sale=brentq(lambda x:evaluate(extra,x)[0],0.,cash,xtol=1e-7)
    balance,federal,state_tax,gains=evaluate(extra,sale)
    roth_used=max(0.,-balance)
    if roth_used > roth+1e-5:
        raise FundingError(f'{year}: insufficient assets for spending, gifts and tax')
    deposit=max(0.,balance)
    return dict(ira_extra=extra, cash=cash-sale+deposit,
                basis=basis-sale*(1-gain_ratio)+deposit, roth_used=roth_used,
                federal=federal, state_tax=state_tax, gains=gains, sale=sale)


def simulate(h, heirs, policy=Policy(), tax=None, nominal_return=.06,
             ira_tax_funding=False, funding_order='taxable_first',
             taxable_realization='terminal', keep_ledger=True, hold_rmd_only=False, use_ird=True, allow_age_gap=False):

    tax = tax or Taxes()
    if hold_rmd_only and (policy.strategy != 'hold' or
                         any(policy.owner_distribution_amounts or ())):
        raise ValueError('RMD-only control requires Hold without elective distributions')
    if h.key not in 'ABCD' and tax.mode=='normal':
        raise NotImplementedError('This checkpoint is restricted to Household A')
    if h.state not in ('MA','FL','PA','NY') or heirs.state not in ('FL','NY'):
        raise NotImplementedError('Household A supports MA/FL owners and FL/NY heirs only')
    if heirs.state=='NY' and heirs.status!='mfj':
        raise NotImplementedError('NY heirs must use the workbook MFJ profiles')
    if funding_order not in ('taxable_first','ira_first') or taxable_realization not in ('terminal','annual'):
        raise ValueError('Invalid funding/realization convention')
    if policy.strategy not in ('hold','convert','gift') or policy.pattern not in ('even','rmd_lump'):
        raise ValueError('Unknown strategy/withdrawal pattern')
    if not 0 <= policy.fraction <= 1 or not math.isfinite(nominal_return) or nominal_return <= -1:
        raise ValueError('Invalid policy/return')
    if policy.strategy=='convert' and policy.bracket not in (0,.12,.22,.24,.32):
        raise ValueError('Conversion bracket must be 0/12/22/24/32%')
    if ira_tax_funding and tax.mode != 'flat':
        raise ValueError('IRA conversion withholding is a flat-tax validation control')
    if heirs.count != 2 or (heirs.age_gap != 30 and not allow_age_gap):
        raise ValueError('Checkpoint requires two equal adult heirs with a 30-year age gap')
    if allow_age_gap and (not isinstance(heirs.age_gap,int) or not 15 <= heirs.age_gap <= 45):
        raise ValueError('Sensitivity age gap must be an integer from 15 to 45')
    if policy.gift_fractions is not None and policy.strategy!='gift':
        raise ValueError('Only gift strategy may supply gift fractions')
    if policy.conversion_fractions is not None and policy.strategy!='convert':
        raise ValueError('Only convert strategy may supply conversion fractions')
    if policy.conversion_fractions is not None and policy.conversion_amounts is not None:
        raise ValueError('Specify conversion amounts or fractions, not both')
    if policy.targets is not None and len(policy.targets)!=h.death_year-2026+1:
        raise ValueError('One conversion target required per owner year')
    for name,length in (('owner_distribution_amounts',h.death_year-2026+1),('conversion_amounts',h.death_year-2026+1),('withdrawal_fractions',9),('roth_fractions',10),('gift_fractions',h.death_year-2026+1),('conversion_fractions',h.death_year-2026+1)):
        values=getattr(policy,name)
        if values is not None and (len(values)!=length or any(not math.isfinite(x) or x<0 or ('fractions' in name and x>1) for x in values)):
            raise ValueError(f'Invalid {name} schedule')
    if policy.owner_distribution_amounts is not None and policy.strategy!='hold':
        raise ValueError('Extra non-gift lifetime distributions are a hold robustness control')
    if policy.conversion_amounts is not None and policy.strategy!='convert':
        raise ValueError('Only conversion strategy may supply conversions')
    people=h.people
    T=[float(p.ira) for p in people]
    R,C,B,P=float(h.roth),float(h.taxable),float(h.basis),float(h.other)
    G,GB=0.,0.   # aggregate heir taxable account and basis, includes lifetime gifts
    lifetime=[0.]*len(people)
    gift_taxes=[0.]*len(people)
    dsue=0.
    history={}
    ird_remaining=0.
    rows=[]
    last_person=max(range(len(people)),key=lambda j: people[j].death_year)
    decedent=people[last_person]
    heir_birth=people[0].birth+heirs.age_gap
    for year in range(2026,h.death_year+11):
        f=tax.factor(year)
        owner=year<=h.death_year
        opening_T=sum(T)
        opening_R,opening_C,opening_P,opening_G=R,C,P,G
        beginning=opening_T+R+C+P
        growth=(opening_T+R+C)*nominal_return+P*tax.inflation
        T=[x*(1+nominal_return) for x in T]
        R*=1+nominal_return
        C*=1+nominal_return
        P*=1+tax.inflation
        gift_growth=G*nominal_return
        G+=gift_growth
        ss=spending=conversion=gift=withdrawal=required=0.
        fed=state=estate_fed=estate_state=gift_tax=irmaa=realized=sale=roth_draw=0.
        rollover=stepup=0.
        ird_deduction=0.
        if owner:
            alive=[j for j,p in enumerate(people) if year<=p.death_year]
            status='mfj' if len(alive)==2 else 'single'
            ages=[year-people[j].birth for j in alive]
            ss=(sum(p.ss for j,p in enumerate(people) if j in alive and year-p.birth>=p.claim_age)
                if len(alive)==len(people) else max(p.ss for p in people)
                if year-people[alive[0]].birth>=people[alive[0]].claim_age else 0.)*f
            spending=h.spending*f
            lag_magi,lag_status=history.get(('owner',year-2),(0.,status))
            irmaa=tax.irmaa(lag_magi,lag_status,sum(a>=65 for a in ages),year)
            amounts=[]
            for j,p in enumerate(people):
                minimum=(T[j]/(1+nominal_return)/RMD['uniform'][str(min(120,year-p.birth))]
                         if j in alive and year-p.birth>=rmd_age(p.birth) else 0.)
                amounts.append(minimum)
            required=sum(amounts)
            ny_weights=[max(0.,T[j]-amounts[j]) for j in range(len(T))]
            def ny_exclusion(extra, moved=0.):
                total=sum(ny_weights)
                if h.state!='NY':return 0.
                return sum(min(20000*f,amounts[j]+(moved+extra)*ny_weights[j]/total)
                           for j in alive) if total else min(required,20000*f*len(alive))
            for j in alive: T[j]-=amounts[j]
            elective=min(sum(T),policy.owner_distribution_amounts[year-2026]*f) if policy.owner_distribution_amounts else 0.
            withdrawal=required+elective
            target=policy.targets[year-2026] if policy.targets is not None else policy.bracket
            if policy.strategy=='convert' and policy.conversion_fractions is not None:
                conversion=sum(T)*policy.conversion_fractions[year-2026]
            elif policy.strategy=='convert' and policy.conversion_amounts is not None:
                conversion=min(sum(T),policy.conversion_amounts[year-2026]*f)
            elif policy.strategy=='convert' and target:
                idx=FEDERAL['rates'].index(target)
                cap=FEDERAL['statuses'][status]['thresholds'][idx]*f
                # Solve the bracket ceiling jointly with taxable-sale gains,
                # senior phaseout and any tax-funding IRA withdrawals.
                def ceiling_error(amount):
                    withholding=amount*tax.flat_rate if ira_tax_funding else 0.
                    try:
                        trial=_settle(tax,year,h.state,status,ages,sum(T)-amount,C,B,
                            withdrawal+amount,withdrawal+ss,spending+irmaa,
                            R+amount-withholding,withholding,funding_order,lambda extra:ny_exclusion(extra,amount))
                        ordinary=withdrawal+amount+trial['ira_extra']
                        return max(0.,ordinary-tax.deduction(ordinary,trial['gains'],status,ages,year))-cap
                    except FundingError:
                        return 1e12
                if ceiling_error(0.)>=0: conversion=0.
                elif ceiling_error(sum(T))<=0: conversion=sum(T)
                else: conversion=brentq(ceiling_error,0.,sum(T),xtol=1e-7)
            if policy.strategy=='gift':
                gift_fraction=policy.gift_fractions[year-2026] if policy.gift_fractions is not None else policy.fraction
                gift=min(sum(T),sum(T)*gift_fraction)
                if policy.capped: gift=min(gift,19000*f*heirs.count*len(alive))
                withdrawal+=gift
                for j in alive:
                    lifetime[j]+=max(0.,gift/len(alive)-19000*f*heirs.count)
                    if tax.mode=='normal':
                        due=.4*max(0.,lifetime[j]-15000000*f-(dsue if len(alive)==1 else 0.))
                        gift_tax+=max(0.,due-gift_taxes[j])
                        gift_taxes[j]=max(gift_taxes[j],due)
            # Allocate voluntary distributions proportionally to current spouse balances.
            total=sum(T)
            removal=conversion+gift+elective
            if total: T=[x*(1-removal/total) for x in T]
            conversion_withholding=conversion*tax.flat_rate if ira_tax_funding else 0.
            trial_roth=R+conversion-conversion_withholding
            try:
                settlement=_settle(tax,year,h.state,status,ages,0. if hold_rmd_only else sum(T),C,B,
                    withdrawal+conversion,withdrawal+ss,spending+gift+irmaa+gift_tax,
                    trial_roth,conversion_withholding,funding_order,lambda extra:ny_exclusion(extra,conversion+gift+elective))
            except FundingError:
                raise FundingError(f'{year}: policy cannot fund identical owner spending')
            extra=settlement['ira_extra']
            if sum(T): T=[x*(1-extra/sum(T)) for x in T]
            withdrawal+=extra
            R=trial_roth-settlement['roth_used']
            C,B=settlement['cash'],settlement['basis']
            fed,state,realized,sale,roth_draw=(settlement[k] for k in ('federal','state_tax','gains','sale','roth_used'))
            history['owner',year]=(withdrawal+conversion+realized,status)
            G+=gift
            GB+=gift
            dead=[j for j in alive if people[j].death_year==year]
            if dead and year<h.death_year:
                j=dead[0]
                survivor=next(k for k in alive if k!=j)
                rollover=T[j]
                T[survivor]+=T[j]; T[j]=0.
                # Equal joint ownership of taxable assets, all pass to US-citizen spouse.
                stepup=(C-B)/2
                B+=stepup
                dsue=max(0.,15000000*f-lifetime[j])
            if year==h.death_year:
                if gift_tax or sum(gift_taxes):
                    raise NotImplementedError('Gift-tax-paid estates require three-year inclusion verification')
                estate_fed,estate_state=tax.estate(sum(T)+R+C+P,lifetime[last_person],
                    gift_taxes[last_person],dsue,year,h.state)
                if h.state=='PA' and tax.mode=='normal' and tax.estate_enabled:
                    extra_pa=.045*max(0.,gift-3000*heirs.count)
                    estate_state+=extra_pa
                    estate_fed=max(0.,estate_fed-.4*extra_pa) if estate_fed else 0.
                if use_ird and sum(T)>0 and estate_fed>0:
                    without_ira=tax.estate(R+C+P,lifetime[last_person],gift_taxes[last_person],dsue,year,h.state)[0]
                    ird_remaining=max(0.,estate_fed-without_ira)
                estate_cost=estate_fed+estate_state
                # Estate taxes paid from liquid taxable assets; reject a liquidity shortfall.
                if estate_cost>C+P+1e-5:
                    raise FundingError('Estate requires IRA tax gross-up; not supported by checkpoint')
                C+=P-estate_cost
                P=0.
                stepup+=C-B
                B=C
        else:
            status=heirs.status
            ages=[year-heir_birth]
            k=year-h.death_year
            # Estate taxable assets enter the heir investment account once, year 1.
            G+=C; GB+=B; C=B=0.
            required=inherited_minimum(opening_T,decedent.birth,h.death_year,heir_birth,year)
            available=sum(T)
            withdrawal=(available if k==10 else max(required,available/(11-k))
                        if policy.pattern=='even' else required)
            if policy.withdrawal_fractions is not None and k<10:
                withdrawal=max(required,available*policy.withdrawal_fractions[k-1])
            withdrawal=min(available,withdrawal)
            total=sum(T)
            if total: T=[x*(1-withdrawal/total) for x in T]
            roth_draw=R if k==10 else R*policy.roth_fractions[k-1] if policy.roth_fractions else 0.
            R-=roth_draw
            base=heirs.income*f
            lag_magi,lag_status=history.get(('heir',year-2),(heirs.income*tax.factor(year-2),status))
            irmaa=heirs.count*(tax.irmaa(lag_magi,lag_status,int(ages[0]>=65),year)
                -tax.irmaa(heirs.income*tax.factor(year-2),status,int(ages[0]>=65),year))
            exclusion=min(withdrawal/heirs.count,20000*f/heirs.count) if heirs.state=='NY' else 0.
            ird_deduction=ird_remaining*withdrawal/available if available else 0.
            ird_remaining-=ird_deduction
            def heir_tax(gains):
                full_f,full_s=tax.income(base+withdrawal/heirs.count,gains/heirs.count,
                    status,ages,year,heirs.state,ny_exclusion=exclusion)
                if use_ird and ird_deduction:
                    full_f=replace(tax,ird_itemized=ird_deduction/heirs.count).federal(
                        base+withdrawal/heirs.count,gains/heirs.count,status,ages,year)
                base_f,base_s=tax.income(base,0,status,ages,year,heirs.state)
                return (full_f-base_f)*heirs.count,(full_s-base_s)*heirs.count
            gain_ratio=max(0.,1-GB/G) if G else 0.
            if k==10 or taxable_realization=='annual':
                sale=G
            else:
                # If distribution cash cannot pay tax/premiums, securities must
                # be sold. Realization itself creates incremental tax.
                sale=0.
                if sum(heir_tax(0))+irmaa>withdrawal+roth_draw:
                    def net_sale(x):
                        tf,ts=heir_tax(x*gain_ratio)
                        return withdrawal+roth_draw+x-tf-ts-irmaa
                    if net_sale(G)<0:
                        raise FundingError(f'{year}: heir liquidity shortfall')
                    sale=brentq(net_sale,0.,G,xtol=1e-7)
            realized=sale*gain_ratio
            fed,state=heir_tax(realized)
            G-=sale
            GB-=sale*(1-gain_ratio)
            deposit=withdrawal+roth_draw+sale-fed-state-irmaa
            if deposit < -1e-5:
                raise FundingError(f'{year}: heirs cannot fund distribution taxes')
            G+=deposit
            GB+=deposit
            history['heir',year]=(base+(withdrawal+realized)/heirs.count,status)
        if owner and taxable_realization=='annual' and G>GB:
            gains=G-GB
            base=heirs.income*f
            tf,ts=tax.income(base,gains/heirs.count,heirs.status,[year-heir_birth],year,heirs.state)
            bf,bs=tax.income(base,0,heirs.status,[year-heir_birth],year,heirs.state)
            gift_fed,gift_state=(tf-bf)*heirs.count,(ts-bs)*heirs.count
            lag,lag_status=history.get(('heir',year-2),(heirs.income*tax.factor(year-2),heirs.status))
            gift_premium=heirs.count*(tax.irmaa(lag,lag_status,int(year-heir_birth>=65),year)-
                tax.irmaa(heirs.income*tax.factor(year-2),heirs.status,int(year-heir_birth>=65),year))
            G-=gift_fed+gift_state+gift_premium
            GB=G
            history['heir',year]=(base+gains/heirs.count,heirs.status)
        else:
            gift_fed=gift_state=gift_premium=0.
        ending=sum(T)+R+C+P
        taxes=fed+state+irmaa+gift_tax+estate_fed+estate_state
        # Household-only identity includes gifts leaving; family identity cancels gifts.
        owner_expected=beginning+growth+ss-spending-taxes-gift
        # After death, G absorbs household assets and account distributions.
        family_beginning=beginning+opening_G
        family_end=ending+G
        family_expected=family_beginning+growth+gift_growth+ss-spending-taxes-gift_fed-gift_state-gift_premium
        if owner:
            owner_residual=ending-owner_expected
        else:
            owner_residual=0.
        residual=family_end-family_expected
        if abs(residual)>.02 or abs(owner_residual)>.02 or min(*T,R,C,P,G,B,GB)<-.02:
            raise ValueError(f'{year}: reconciliation/funding failure {residual}, {owner_residual}')
        if keep_ledger:
            rows.append(dict(ird_deduction=ird_deduction,year=year,phase='owner' if owner else 'heir',status=status,
                opening_traditional=opening_T,opening_roth=opening_R,opening_taxable=opening_C,
                opening_other=opening_P,opening_heir_taxable=opening_G,
                beginning_family=family_beginning,investment_growth=growth+gift_growth,
                social_security=ss,spending=spending,required_distribution=required,
                withdrawal=withdrawal,conversion=conversion,gift=gift,federal_income_tax=fed,
                state_income_tax=state,irmaa=irmaa,gift_tax=gift_tax,federal_estate_tax=estate_fed,
                state_estate_tax=estate_state,realized_gains=realized,taxable_sales=sale,
                roth_distribution=roth_draw,spouse_rollover=rollover,basis_adjustment=stepup,
                traditional=sum(T),roth=R,taxable=C,taxable_basis=B,other=P,
                heir_taxable=G,heir_basis=GB,ending_family=family_end,
                owner_residual=owner_residual,reconciliation_residual=residual,
                lifetime_heir_federal_tax=gift_fed,lifetime_heir_state_tax=gift_state,lifetime_heir_irmaa=gift_premium))
    annual=pd.DataFrame(rows)
    if abs(sum(T))+abs(R)>.02:
        raise ValueError('Inherited IRAs not emptied at year ten')
    # End-year cash converted to January 1, 2026 purchasing power.
    nominal=G+C+P
    return Result(policy,annual,nominal,nominal/(1+tax.inflation)**(h.death_year+10-2026+1))


def compare(h, heirs, tax=None, refine=True):
    """Search explicit annual policies; no claim of continuous global optimality."""
    candidates=[]
    failures=[]
    for pattern in ('even','rmd_lump'):
        policies=[Policy(pattern=pattern)]
        policies += [Policy('convert',bracket=b,pattern=pattern) for b in (.12,.22,.24,.32)]
        policies += [Policy('gift',capped=c,fraction=x,pattern=pattern)
                     for c in (True,False) for x in (.025,.05,.1,.2,.5,1.)]
        for p in policies:
            try: candidates.append(simulate(h,heirs,p,tax))
            except FundingError as e: failures.append(dict(policy=p.label,reason=str(e)))
    best={s:max((r for r in candidates if r.policy.strategy==s),key=lambda r:r.real)
          for s in ('hold','convert','gift')}
    if refine:
        current=best['convert']
        targets=[current.policy.bracket]*(h.death_year-2026+1)
        # One coordinate sweep over annual bracket choices, keeping every improvement.
        for i in range(len(targets)):
            for b in (0.,.12,.22,.24,.32):
                if b==targets[i]: continue
                trial=targets.copy(); trial[i]=b
                p=replace(current.policy,targets=tuple(trial))
                try: result=simulate(h,heirs,p,tax)
                except FundingError: continue
                if result.real>current.real+.01:
                    current=result; targets=trial
        candidates.append(current)
        best['convert']=current
    return best,candidates,failures
