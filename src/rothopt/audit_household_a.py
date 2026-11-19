"""Independent replay for Household A, separate from the production simulator.

No production tax, RMD, funding, transition or terminal-value helpers are used.
Reference RMD values were freshly extracted from the official IRS HTML tables.
NY's published parameters are shared specifications, but the worksheet arithmetic
is reconstructed here using a different expression. This is an independent
implementation audit, not an independent human or tax-professional opinion.
"""
from pathlib import Path
import json
import math
from .scope_v2 import ROOT

REF=json.loads((ROOT/'data/household_a_audit_reference.json').read_text())
NY=json.loads((ROOT/'config/ny_heir_tax_2026.json').read_text())


def slice_tax(value, bounds, rates):
    # Integral as a sum of marginal-rate changes, unlike production slicing.
    return rates[0]*max(0.,value)+sum((rates[j+1]-rates[j])*max(0.,value-b)
                                   for j,b in enumerate(bounds))


def reference_federal(ordinary,gain,status,ages,year):
    f=1.025**(year-2026)
    spec=REF['federal'][status]
    count=sum(age>=65 for age in ages)
    deduction=(spec['deduction']+count*spec['aged'])*f
    if year<=2028:
        phase=max(0.,ordinary+gain-(150000 if status=='mfj' else 75000))
        deduction+=max(0.,6000-.06*phase)*count
    ot=max(0.,ordinary-deduction)
    gt=max(0.,ordinary+gain-deduction)-ot
    ordinary_tax=slice_tax(ot,[b*f for b in spec['bounds']],REF['federal']['rates'])
    first,second=(b*f for b in spec['cg'])
    zero_portion=min(gt,max(0.,first-ot))
    high_portion=min(gt,max(0.,ot+gt-max(ot,second)))
    return ordinary_tax+.15*(gt-zero_portion-high_portion)+.20*high_portion


def reference_ny(ordinary,gain,year,exclusion):
    f=1.025**(year-2026)
    agi=(ordinary+gain-exclusion)/f
    ti=max(0.,agi-16050)
    table=list(zip(NY['lower'],NY['base_tax'],NY['rates']))
    lower,base,rate=next(x for x in reversed(table) if x[0]==0 or ti>x[0])
    regular=base+(ti-lower)*rate
    if agi<=107650: answer=regular
    elif agi>25000000: answer=.109*ti
    elif ti<=161550:
        u=round(min(1.,(agi-107650)/50000),4)
        answer=(1-u)*regular+u*.054*ti
    else:
        # Explicit worksheets 2..5, not production's indexed selection.
        if ti<=323200: start,b0,delta=161550,333,807
        elif ti<=2155350: start,b0,delta=323200,1140,3071
        elif ti<=5000000: start,b0,delta=2155350,4211,60350
        else: start,b0,delta=5000000,64561,32500
        answer=regular+b0+delta*round(max(0.,min(1.,(agi-start)/50000)),4)
    return answer*f


def reference_irmaa(magi,status,count,year):
    f=1.025**(year-2026)
    thresholds=[109000,137000,171000,205000,500000] if status=='single' else [218000,274000,342000,410000,750000]
    annual=[0,1148.4,2884.8,4620,6355.2,6936]
    x=magi/f
    idx=5 if x>=thresholds[-1] else next(i for i,t in enumerate(thresholds) if x<=t)
    return count*annual[idx]*f


def reference_ma_estate(gross,year,index_state=True):
    f=1.025**(year-2026) if index_state else 1.
    if gross<=2000000*f:return 0.
    x=gross/f-60000
    table=[(0,0,0),(40000,0,.008),(90000,400,.016),(140000,1200,.024),
        (240000,3600,.032),(440000,10000,.04),(640000,18000,.048),
        (840000,27600,.056),(1040000,38800,.064),(1540000,70800,.072),
        (2040000,106800,.08),(2540000,146800,.088),(3040000,190800,.096),
        (3540000,238800,.104),(4040000,290800,.112),(5040000,402800,.12),
        (6040000,522800,.128),(7040000,650800,.136),(8040000,786800,.144),
        (9040000,930800,.152),(10040000,1082800,.16)]
    lo,credit,rate=next(r for r in reversed(table) if x>=r[0])
    return max(0.,credit+(x-lo)*rate-99600)*f


def audit(h,heirs,frame,tolerance=.02):
    """Replay recorded decisions from original workbook balances; fail with evidence."""
    T=[float(p.ira) for p in h.people]
    R,C,B,P=h.roth,h.taxable,h.basis,h.other
    G,GB=0.,0.
    past_owner={};past_heir={}
    lifetime=[0.]*len(h.people);dsue=0.
    errors=[];maxima={}
    def check(name,actual,expected,year):
        difference=abs(float(actual)-float(expected))
        maxima[name]=max(maxima.get(name,0.),difference)
        if not math.isfinite(difference) or difference>tolerance:
            errors.append(dict(year=int(year),field=name,actual=float(actual),expected=float(expected),difference=difference))
    expected_years=list(range(2026,h.death_year+11))
    if list(frame.year)!=expected_years:
        return dict(status='FAIL',errors=[dict(field='calendar',expected=expected_years)])
    decedent=max(h.people,key=lambda p:p.death_year)
    heir_birth=h.people[0].birth+30
    for row in frame.itertuples():
        y=int(row.year);f=1.025**(y-2026);owner=y<=h.death_year
        check('opening_traditional',row.opening_traditional,sum(T),y)
        for name,value in [('opening_roth',R),('opening_taxable',C),('opening_other',P),('opening_heir_taxable',G)]:check(name,getattr(row,name),value,y)
        old_T=T.copy();T=[v*1.06 for v in T];R*=1.06;C*=1.06;P*=1.025;G*=1.06
        if owner:
            live=[j for j,p in enumerate(h.people) if y<=p.death_year]
            status='mfj' if len(live)==2 else 'single'
            ages=[y-h.people[j].birth for j in live]
            if len(live)==2:
                ss=sum(p.ss for j,p in enumerate(h.people) if j in live and y-p.birth>=p.claim_age)*f
            else:ss=max(p.ss for p in h.people)*f if y-h.people[live[0]].birth>=h.people[live[0]].claim_age else 0.
            check('ss',row.social_security,ss,y);check('spending',row.spending,h.spending*f,y)
            if row.status!=status:errors.append(dict(year=y,field='status'))
            mins=[]
            for j,p in enumerate(h.people):
                start=75 if p.birth>=1960 else 73
                mins.append(old_T[j]/REF['uniform'][str(y-p.birth)] if j in live and y-p.birth>=start else 0.)
            check('rmd',row.required_distribution,sum(mins),y)
            if row.withdrawal<sum(mins)-tolerance:errors.append(dict(year=y,field='RMD floor'))
            for j in live:T[j]-=mins[j]
            available=sum(T)
            removal=row.conversion+row.withdrawal-sum(mins)
            if removal>available+tolerance:errors.append(dict(year=y,field='IRA availability'))
            if available:T=[v*(1-removal/available) for v in T]
            R+=row.conversion-row.roth_distribution
            ratio=max(0.,1-B/C) if C else 0.
            gain=row.taxable_sales*ratio
            check('realized_gains',row.realized_gains,gain,y)
            ordinary=row.withdrawal+row.conversion
            fed=reference_federal(ordinary,gain,status,ages,y)
            ma=max(0.,ordinary+gain-((8800 if status=='mfj' else 4400)+700*sum(a>=65 for a in ages))*f)
            state=.05*ma+.04*max(0.,ma-1107750*f)
            lag,filing=past_owner.get(y-2,(0.,status))
            irmaa=reference_irmaa(lag,filing,sum(a>=65 for a in ages),y)
            for name,expect in [('federal_income_tax',fed),('state_income_tax',state),('irmaa',irmaa)]:check(name,getattr(row,name),expect,y)
            past_owner[y]=(ordinary+gain,status)
            net=row.withdrawal+ss+row.taxable_sales+row.roth_distribution-h.spending*f-row.gift-fed-state-irmaa-row.gift_tax
            if net<-.02:errors.append(dict(year=y,field='owner cash funding',shortfall=-net))
            C=C-row.taxable_sales+net
            B=B-row.taxable_sales*(1-ratio)+net
            G+=row.gift;GB+=row.gift
            for j in live:lifetime[j]+=max(0.,row.gift/len(live)-38000*f)
            died=[j for j in live if h.people[j].death_year==y]
            if died and y<h.death_year:
                j=died[0];s=next(k for k in live if k!=j)
                check('rollover',row.spouse_rollover,T[j],y)
                T[s]+=T[j];T[j]=0.;B=(B+C)/2
                dsue=max(0.,15000000*f-lifetime[j])
            if y==h.death_year:
                gross=sum(T)+R+C+P
                st=reference_ma_estate(gross,y)
                survivor=max(range(len(h.people)),key=lambda j:h.people[j].death_year)
                ft=max(0.,gross-st+lifetime[survivor]-15000000*f-dsue)*.4
                check('state_estate_tax',row.state_estate_tax,st,y)
                check('federal_estate_tax',row.federal_estate_tax,ft,y)
                C+=P-st-ft;P=0.;B=C
        else:
            k=y-h.death_year;status=heirs.status;age=y-heir_birth
            G+=C;GB+=B;C=B=0.
            rbd_year=decedent.birth+(75 if decedent.birth>=1960 else 73)+1
            initial=max(REF['single'][str(h.death_year+1-heir_birth)],REF['single'][str(decedent.death_age)]-1)
            minimum=sum(old_T)/max(1.,initial-k+1) if h.death_year>=rbd_year and k<10 else 0.
            check('rmd',row.required_distribution,minimum,y)
            if row.withdrawal<minimum-tolerance or row.withdrawal>sum(T)+tolerance:errors.append(dict(year=y,field='heir IRA feasibility'))
            remaining=sum(T)-row.withdrawal
            total=sum(T)
            T=[v*remaining/total for v in T] if total else T
            R-=row.roth_distribution
            if row.roth_distribution>R+row.roth_distribution+tolerance:errors.append(dict(year=y,field='Roth availability'))
            base=heirs.income*f
            sale=row.taxable_sales
            ratio=max(0.,1-GB/G) if G else 0.
            gain=sale*ratio
            check('realized_gains',row.realized_gains,gain,y)
            if k==10:check('terminal liquidation',sale,G,y)
            fed=heirs.count*(reference_federal(base+row.withdrawal/heirs.count,gain/heirs.count,status,[age],y)-reference_federal(base,0,status,[age],y))
            exclusion=min(row.withdrawal/heirs.count,20000*f/heirs.count)
            state=0. if heirs.state=='FL' else heirs.count*(reference_ny(base+row.withdrawal/heirs.count,gain/heirs.count,y,exclusion)-reference_ny(base,0,y,0))
            lag,filing=past_heir.get(y-2,(heirs.income*1.025**(y-2028),status))
            irmaa=heirs.count*(reference_irmaa(lag,filing,int(age>=65),y)-reference_irmaa(heirs.income*1.025**(y-2028),status,int(age>=65),y))
            for name,expect in [('federal_income_tax',fed),('state_income_tax',state),('irmaa',irmaa)]:check(name,getattr(row,name),expect,y)
            deposit=row.withdrawal+row.roth_distribution+sale-fed-state-irmaa
            if deposit<-.02:errors.append(dict(year=y,field='heir cash funding',shortfall=-deposit))
            G=G-sale+deposit;GB=GB-sale*(1-ratio)+deposit
            past_heir[y]=(base+(row.withdrawal+gain)/heirs.count,status)
        for name,value in [('traditional',sum(T)),('roth',R),('taxable',C),('taxable_basis',B),('other',P),('heir_taxable',G),('heir_basis',GB)]:
            check(name,getattr(row,name),value,y)
        if min(*T,R,C,G,B,GB)<-.02:errors.append(dict(year=y,field='negative reconstructed assets'))
    terminal=G+C+P
    return dict(status='PASS' if not errors else 'FAIL',years=len(frame),
        max_error_dollars=max(maxima.values(),default=0.),field_maxima=maxima,
        errors=errors,reference_terminal_nominal=terminal,
        reference_terminal_real=terminal/1.025**(h.death_year+10-2026+1),
        implementation='Separate replay, independently sliced federal tax / explicit NY worksheets / MA table-base formula / fresh IRS RMD tables',
        professional_review=False)
