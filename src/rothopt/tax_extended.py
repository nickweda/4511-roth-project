"""Twelve-case projected tax extension; research assumptions are explicit."""
from dataclasses import dataclass
import math
from .tax_v2 import Taxes, progressive, FEDERAL
@dataclass(frozen=True)
class ExtendedTaxes(Taxes):
    ird_itemized: float = 0.
    def deduction(self,ordinary,gains,status,ages,year):
        standard=super().deduction(ordinary,gains,status,ages,year)
        if not self.ird_itemized:return standard
        f=self.factor(year);limit=FEDERAL['statuses'][status]['thresholds'][-1]*f
        itemized=self.ird_itemized-2/37*min(self.ird_itemized,max(0.,ordinary+gains-limit))
        basic=(FEDERAL['statuses'][status]['standard_deduction']+FEDERAL['statuses'][status]['aged_additional']*sum(a>=65 for a in ages))*f
        return max(standard,itemized+standard-basic)
    def state(self,ordinary,gains,status,ages,year,state,ny_exclusion=0.):
        if state=='PA':return .0307*max(0.,gains) if self.mode=='normal' else 0.
        if state=='NY' and status=='single':
            if self.mode!='normal':return 0.
            f=self.factor(year);agi=max(0.,ordinary+gains-ny_exclusion)/f;ti=max(0.,agi-8000)
            lower=[0,8500,11700,13900,80650,215400,1077550,5000000,25000000]
            base=[0,332,473,586,4191,12141,71198,449714,2509714]
            rates=[.039,.044,.0515,.054,.059,.0685,.0965,.103,.109]
            j=max(i for i,x in enumerate(lower) if i==0 or ti>x);regular=base[j]+(ti-lower[j])*rates[j]
            if agi<=107650:return regular*f
            if agi>25000000:return ti*.109*f
            if ti<=215400:return (regular+(.059*ti-regular)*round(min(1.,(agi-107650)/50000),4))*f
            starts=[215400,1077550,5000000];bases=[567,2614,32786];benefits=[2047,30172,32500]
            j=max(i for i,x in enumerate(starts) if ti>x)
            return (regular+bases[j]+benefits[j]*round(min(1.,max(0.,(agi-starts[j])/50000)),4))*f
        return super().state(ordinary,gains,status,ages,year,state,ny_exclusion)
    def ny_estate(self,gross,year):
        if self.mode!='normal' or not self.estate_enabled:return 0.
        f=self.factor(year) if self.index_state_fixed else 1.;x=gross/f;bea=7350000.
        bounds=[500000,1000000,1500000,2100000,2600000,3100000,3600000,4100000,5100000,6100000,7100000,8100000,9100000,10100000]
        rates=[.0306,.05,.055,.065,.08,.088,.096,.104,.112,.12,.128,.136,.144,.152,.16]
        calc=lambda v:progressive(v,bounds,rates)
        if x<=bea:return 0.
        credit=0. if x>1.05*bea else calc(bea*(1-(math.floor((x-bea)/(.05*bea)*10000)/10000)))
        return max(0.,calc(x)-credit)*f
    def estate(self,gross,taxable_gifts,gift_tax_paid,dsue,year,state):
        if state in ('MA','FL'):return super().estate(gross,taxable_gifts,gift_tax_paid,dsue,year,state)
        if self.mode!='normal' or not self.estate_enabled:return 0.,0.
        st=self.ny_estate(gross,year) if state=='NY' else .045*gross
        fed=max(0.,.4*max(0.,gross-st+taxable_gifts-15000000*self.factor(year)-dsue)-gift_tax_paid)
        return fed,st
