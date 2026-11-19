"""Household A rules: federal, MA/FL and MFJ New York heirs.

Amounts are 2026 nominal dollars; projections index by the workbook assumption.
NY owner/death taxes and PA remain unsupported; no B/C/D implementation.
See docs/v2_sources.md for tax years, sources and limitations.
"""
from dataclasses import dataclass
import json
from .scope_v2 import ROOT

FEDERAL = json.loads((ROOT/'config/tax_2026.json').read_text())
NY = json.loads((ROOT/'config/ny_heir_tax_2026.json').read_text())
RMD = json.loads((ROOT/'config/rmd_tables.json').read_text())


def progressive(amount, thresholds, rates):
    total, lower = 0., 0.
    for upper, rate in zip([*thresholds, float('inf')], rates):
        total += max(0., min(amount, upper)-lower)*rate
        lower = upper
    return total


def rmd_age(birth):
    if birth < 1951:
        raise ValueError('V2 sample scope requires birth >= 1951')
    return 73 if birth < 1960 else 75


def after_rbd(birth, death_year):
    """Death assumed December 31; April 1 of the following year is the RBD."""
    return death_year >= birth + rmd_age(birth) + 1


def inherited_minimum(opening, birth, death_year, heir_birth, year):
    k = year-death_year
    if not 1 <= k <= 10:
        raise ValueError('Inherited year must be 1..10')
    if not after_rbd(birth, death_year) or k == 10:
        return 0.
    initial = max(RMD['single'][str(min(120, death_year+1-heir_birth))],
                  RMD['single'][str(min(120, death_year-birth))]-1)
    return opening/max(1., initial-(k-1))


@dataclass(frozen=True)
class Taxes:
    inflation: float = .025
    mode: str = 'normal'   # zero / flat are controlled validation environments
    flat_rate: float = .25
    index_state_fixed: bool = True
    estate_enabled: bool = True
    irmaa_enabled: bool = True

    def __post_init__(self):
        if self.mode not in ('normal','zero','flat') or not 0 <= self.flat_rate < 1:
            raise ValueError('Invalid tax mode/rate')
        if not 0 <= self.inflation < 1:
            raise ValueError('Invalid inflation')

    def factor(self, year):
        return (1+self.inflation)**(year-2026)

    def deduction(self, ordinary, gains, status, ages, year):
        p = FEDERAL['statuses'][status]
        senior_count = sum(a >= 65 for a in ages)
        result = (p['standard_deduction'] + p['aged_additional']*senior_count)*self.factor(year)
        # Temporary deduction and phaseout amounts are statutory, not indexed.
        if 2025 <= year <= 2028:
            result += senior_count*max(0.,6000-.06*max(0.,ordinary+gains-(150000 if status=='mfj' else 75000)))
        return result

    def federal(self, ordinary, gains, status, ages, year):
        if min(ordinary,gains) < -1e-6:
            raise ValueError('Negative modeled income')
        if self.mode == 'zero':
            return 0.
        if self.mode == 'flat':
            return self.flat_rate*(ordinary+gains)
        deduction = self.deduction(ordinary,gains,status,ages,year)
        taxable_ordinary = max(0., ordinary-deduction)
        taxable_gains = max(0., gains-max(0.,deduction-ordinary))
        f = self.factor(year)
        thresholds = [x*f for x in FEDERAL['statuses'][status]['thresholds']]
        ordinary_tax = progressive(taxable_ordinary, thresholds, FEDERAL['rates'])
        cg = (49450,545500) if status=='single' else (98900,613700)
        gain_tax = (progressive(taxable_ordinary+taxable_gains, [x*f for x in cg], [0,.15,.20])
                    - progressive(taxable_ordinary, [x*f for x in cg], [0,.15,.20]))
        return ordinary_tax+gain_tax

    def state(self, ordinary, gains, status, ages, year, state, ny_exclusion=0.):
        if state not in ('FL','MA','NY'):
            raise NotImplementedError(f'{state} income tax is outside the validated checkpoint')
        if self.mode != 'normal' or state == 'FL':
            return 0.
        if state == 'NY':
            return self.ny_heir(ordinary,gains,status,year,ny_exclusion)
        f = self.factor(year) if self.index_state_fixed else 1.
        taxable = max(0.,ordinary+gains-((8800 if status=='mfj' else 4400)+700*sum(a>=65 for a in ages))*f)
        return .05*taxable + .04*max(0.,taxable-1107750*self.factor(year))

    def ny_heir(self, ordinary, gains, status, year, exclusion=0.):
        """NYS 2026 MFJ schedule plus tax-benefit recapture (IT-2105-I)."""
        if status != 'mfj':
            raise NotImplementedError('NY heir checkpoint implements MFJ profiles H2/H3 only')
        f=self.factor(year)
        agi=max(0.,ordinary+gains-exclusion)/f
        taxable=max(0.,agi-NY['standard_deduction'])
        j=max(i for i,x in enumerate(NY['lower']) if i==0 or taxable>x)
        regular=NY['base_tax'][j]+(taxable-NY['lower'][j])*NY['rates'][j]
        if agi<=NY['first_phase_start']:
            return regular*f
        if agi>NY['flat_top_agi']:
            return taxable*.109*f
        if taxable<=161550:
            ratio=round(min(1.,(agi-107650)/50000),4)
            return (regular+(.054*taxable-regular)*ratio)*f
        k=max(i for i,x in enumerate(NY['recapture_starts']) if taxable>x)
        ratio=round(min(1.,max(0.,(agi-NY['recapture_starts'][k])/50000)),4)
        return (regular+NY['recapture_base'][k]+NY['incremental_benefit'][k]*ratio)*f

    def income(self, ordinary, gains, status, ages, year, state, ny_exclusion=0.):
        return (self.federal(ordinary,gains,status,ages,year),
                self.state(ordinary,gains,status,ages,year,state,ny_exclusion))

    def irmaa(self, magi, status, count, year):
        if self.mode != 'normal' or not self.irmaa_enabled:
            return 0.
        thresholds = [109000,137000,171000,205000,500000] if status=='single' else [218000,274000,342000,410000,750000]
        f = self.factor(year)
        tier = sum(magi > x*f for x in thresholds[:-1])
        if magi >= thresholds[-1]*f:
            tier = 5
        return count*12*f*([0,81.2,202.9,324.6,446.3,487][tier]+[0,14.5,37.5,60.4,83.3,91][tier])

    def ma_estate(self, estate, year):
        if self.mode != 'normal':
            return 0.
        f = self.factor(year) if self.index_state_fixed else 1.
        if estate <= 2000000*f:
            return 0.
        # Table B applies to estate less $60,000, then $99,600 credit.
        bounds = [40000,90000,140000,240000,440000,640000,840000,1040000,1540000,
                  2040000,2540000,3040000,3540000,4040000,5040000,6040000,7040000,
                  8040000,9040000,10040000]
        rates = [0,.008,.016,.024,.032,.04,.048,.056,.064,.072,.08,.088,.096,.104,.112,.12,.128,.136,.144,.152,.16]
        return max(0.,progressive(max(0.,estate-60000*f),[x*f for x in bounds],rates)-99600*f)

    def estate(self, gross, taxable_gifts, gift_tax_paid, dsue, year, state):
        if state not in ('MA','FL'):
            raise NotImplementedError('State estate/inheritance tax not verified')
        if self.mode != 'normal' or not self.estate_enabled:
            return 0.,0.
        state_tax = self.ma_estate(gross,year) if state=='MA' else 0.
        federal = max(0.,.4*max(0.,gross-state_tax+taxable_gifts-15000000*self.factor(year)-dsue)-gift_tax_paid)
        return federal,state_tax
